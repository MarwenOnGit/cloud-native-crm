#!/usr/bin/env bash
# Phase 3 exit check, from a clean state. Uses its own project, volume, passwords and port, so the
# normal "crm" project and its data are never touched.
set -euo pipefail
cd "$(dirname "$0")/.."
url=http://127.0.0.1:18080
env_file=$(mktemp)
echo HTTP_PORT=18080 >"$env_file"
for name in POSTGRES CUSTOMER_DB CONTACT_DB DEAL_DB ACTIVITY_DB; do
  echo "${name}_PASSWORD=$(openssl rand -hex 16)" >>"$env_file"
done

dc() { docker compose -p crm-check --env-file "$env_file" --progress quiet "$@"; }
finish() {
  status=$?
  [ $status = 0 ] || { echo "FAILED"; dc ps -a; dc logs --tail 20; }
  dc down --volumes --timeout 5
  rm -f "$env_file"
  exit $status
}
trap finish EXIT
dashboard() { curl -sS "$url/api/dashboard"; }
wait_for() { # what, command
  for _ in $(seq 60); do
    if eval "$2" >/dev/null 2>&1; then echo "PASS $1"; return; fi
    sleep 0.5
  done
  echo "FAIL $1"; return 1
}

dc down --volumes --timeout 5
dc up --build --detach --wait --wait-timeout 120
dc ps --format 'table {{.Service}}\t{{.Status}}'
echo "PASS all containers healthy from a clean state"

scripts/smoke-test.sh $url

if output=$(dc exec -T postgres psql -h 127.0.0.1 -U customer deal_db -c 'SELECT 1' 2>&1); then
  echo "FAIL the customer user can open deal_db"; exit 1
fi
grep -q 'permission denied for database' <<<"$output"
echo "PASS a service user cannot open another service's database"

dc run --rm seed
before=$(dashboard)
dc down --timeout 5
dc up --detach --wait --wait-timeout 120
[ "$(dashboard)" = "$before" ]
echo "PASS data survives removing and recreating every container"

text_lines=$(dc logs --no-log-prefix gateway customer-service deal-service | grep -v '^{' | grep -c . || true)
[ "$text_lines" = 0 ]
echo "PASS backend logs are JSON"

dc stop --timeout 5 customer-service
wait_for "a stopped service is reported, the rest still works" \
  "dashboard | grep -q '\"unavailable\":\[\"customers\"\]'"
dc start customer-service
wait_for "it comes back without restarting anything else" "[ \"\$(dashboard)\" = '$before' ]"

dc restart --timeout 5 postgres
wait_for "services reconnect after a database restart" "[ \"\$(dashboard)\" = '$before' ]"

mapfile -t containers < <(dc ps -q)
docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}' "${containers[@]}"
