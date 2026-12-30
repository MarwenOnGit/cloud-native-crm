#!/usr/bin/env bash
# Demonstration: a faulty version cancels itself, the corrected one is promoted.
# Needs the cluster of k8s-up.sh with the demo data. Ends on the version it started with.
set -euo pipefail
cd "$(dirname "$0")/.."
k() { kubectl --context kind-crm -n crm "$@"; }
running() { k get deployment deal-service -o jsonpath='{.spec.template.spec.containers[0].image}'; }
initial=$(running)
finish() {
  status=$?
  kill "$load" 2>/dev/null || true
  if [ "$(running)" != "$initial" ]; then
    k set image deployment/deal-service "*=$initial" >/dev/null
    k rollout status deployment/deal-service --timeout 90s >/dev/null
    echo "Back to $initial"
  fi
  exit $status
}

for fixed in 0 1; do
  docker build -q -t "crm/deal-service:0.2.$fixed" --build-arg "VERSION=0.2.$fixed" \
    --build-arg "FIXED=$fixed" demo/releases >/dev/null
done
kind load docker-image --name crm crm/deal-service:0.2.0 crm/deal-service:0.2.1 2>/dev/null

uv run --all-packages python scripts/load.py --rps 30 --seconds 600 >/dev/null &
load=$!
trap finish EXIT
sleep 10

echo "== 0.2.0 sorts deals by closing date, and forgets that a deal may have none"
if uv run --all-packages python scripts/release.py deal-service 0.2.0 --record docs/evidence/releases; then
  echo "FAIL the faulty version was promoted"; exit 1
fi
[ "$(running)" = "$initial" ]
[ -z "$(k get deployments -l track=canary -o name)" ]
echo "PASS cancelled, every user is back on $initial"

echo
echo "== 0.2.1 corrects it"
cancelled=$SECONDS
# The exposure covers the last minute: do not charge the first version's failures to the second
until grep -q '"0"\]' <<<"$(curl -fsS 'http://127.0.0.1:9090/api/v1/query?query=crm:exposed_tnd')"; do
  [ $((SECONDS - cancelled)) -lt 120 ] || { echo "FAIL the exposure did not return to zero"; exit 1; }
  sleep 2
done
uv run --all-packages python scripts/release.py deal-service 0.2.1 --record docs/evidence/releases
[ "$(running)" = crm/deal-service:0.2.1 ]
echo "PASS promoted"
