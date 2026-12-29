#!/usr/bin/env bash
# Phase 4 exit check on the cluster created by k8s-up.sh. It changes nothing permanently.
set -euo pipefail
cd "$(dirname "$0")/.."
url=http://127.0.0.1:8081
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
k() { kubectl --context kind-crm -n crm "$@"; }
title() { printf '\n== %s\n' "$*"; }
load() { uv run --all-packages python scripts/load.py $url --rps "$1" --seconds "$2"; }
no_failure() { cat "$1"; grep -q '"failed": 0,' "$1"; }
customers() { curl -fsS "$url/api/customers" | grep -o '"total":[0-9]*'; }
ready() { k get deployment "$1" -o jsonpath='{.status.readyReplicas}'; }

# A second version, for the rolling update
VERSION=0.1.1 docker compose --env-file .env.example --progress quiet build deal-service
kind load docker-image --name crm crm/deal-service:0.1.1 2>/dev/null

title "Pods, services and storage"
k rollout status deployment --timeout 60s >/dev/null
k get pods,services,ingress,pvc
echo "PASS every pod is ready"

title "Application through the Ingress"
scripts/smoke-test.sh $url
k exec -i deploy/gateway -- python - <<'PY' | tee "$work/names"
import socket
for name in ("customer-service", "deal-service.crm.svc.cluster.local", "postgres"):
    print(f"  {name} -> {socket.gethostbyname(name)}")
PY
[ "$(wc -l <"$work/names")" = 3 ]
echo "PASS services find each other by name"

title "Autoscaling"
replicas() { k get hpa "$1" -o jsonpath='{.status.currentReplicas}'; }
# Earlier load may still count: wait until both are back to their minimum
for _ in $(seq 150); do
  [ "$(replicas gateway)$(replicas deal-service)" = 22 ] && break
  sleep 1
done
k get hpa
[ "$(replicas gateway)$(replicas deal-service)" = 22 ]
load 150 60 >"$work/hpa"
k get hpa
cat "$work/hpa"
[ "$(replicas gateway)" -gt 2 ] && [ "$(replicas deal-service)" -gt 2 ]
echo "PASS gateway and deal-service went from 2 replicas to more under load"

title "Network policies"
if k exec deploy/frontend -- timeout 3 nc -z postgres 5432 2>/dev/null; then
  echo "FAIL the frontend can reach PostgreSQL"; exit 1
fi
k exec deploy/deal-service -c deal-service -- python -c \
  "import socket; socket.create_connection(('postgres', 5432), 3)"
echo "PASS deal-service reaches PostgreSQL, the frontend does not"

title "Scaling"
k scale deployment contact-service --replicas 4
k rollout status deployment/contact-service --timeout 60s | tail -1
k get endpointslices -l kubernetes.io/service-name=contact-service \
  -o jsonpath='{range .items[*].endpoints[*]}{"  "}{.addresses[0]}{"\n"}{end}'
[ "$(ready contact-service)" = 4 ]
echo "PASS 4 replicas, all behind the same service"
k scale deployment contact-service --replicas 2

title "Rolling update to 0.1.1, then rollback, under load"
load 30 35 >"$work/rolling" &
sleep 2
k set image deployment/deal-service "*=crm/deal-service:0.1.1"
k rollout status deployment/deal-service --timeout 60s | tail -1
k exec deploy/deal-service -c deal-service -- python -c \
  "import urllib.request as u; print(' ', u.urlopen('http://127.0.0.1:8003/health/live').read().decode())"
k rollout undo deployment/deal-service
k rollout status deployment/deal-service --timeout 60s | tail -1
k rollout history deployment/deal-service | tail -4
wait %1
no_failure "$work/rolling"
echo "PASS no failed request during the update and the rollback"

title "Recovery after deleting pods"
load 30 15 >"$work/recovery" &
sleep 2
victim=$(k get pods -l app=customer-service -o name | head -1)
k delete "$victim" --wait=false
start=$SECONDS
sleep 1
k rollout status deployment/customer-service --timeout 60s | tail -1
echo "  replaced in about $((SECONDS - start)) s"
wait %1
no_failure "$work/recovery"
echo "PASS a deleted service pod is replaced, no failed request"

before=$(customers)
k delete pod postgres-0
k rollout status statefulset/postgres --timeout 60s | tail -1
for _ in $(seq 60); do [ "$(customers 2>/dev/null)" = "$before" ] && break; sleep 0.5; done
[ "$(customers)" = "$before" ]
echo "PASS the database pod was deleted, its data is still there ($before)"

title "Resources used"
k top pods
