#!/usr/bin/env bash
# Phase 5 exit check: targets, dashboards, and an outage that is priced, alerted and repaired.
# shellcheck disable=SC2016  # wait_until evaluates its argument itself, again and again
set -euo pipefail
cd "$(dirname "$0")/.."
prometheus=http://127.0.0.1:9090
work=$(mktemp -d)
k() { kubectl --context kind-crm -n crm "$@"; }
title() { printf '\n== %s\n' "$*"; }
finish() {
  status=$?
  # Never leave the service stopped
  [ "$(k get deployment deal-service -o jsonpath='{.spec.replicas}')" != 0 ] ||
    k scale deployment deal-service --replicas 2
  rm -rf "$work"
  exit $status
}
trap finish EXIT
value() {
  curl -fsS "$prometheus/api/v1/query" --data-urlencode "query=$1" |
    python3 -c 'import json,sys; r=json.load(sys.stdin)["data"]["result"]; print(r[0]["value"][1] if r else "none")'
}
firing() {
  curl -fsS "$prometheus/api/v1/alerts" | python3 -c '
import json, sys
for a in json.load(sys.stdin)["data"]["alerts"]:
    if a["state"] == "firing":
        print(" ", a["labels"]["alertname"], "-", a["annotations"]["summary"])'
}
# The current targets, not the "up" figure: that one keeps pods that are gone for up to 5 minutes
targets() {
  curl -fsS "$prometheus/api/v1/targets?state=active" | python3 -c '
import collections, json, sys
targets = json.load(sys.stdin)["data"]["activeTargets"]
found = collections.Counter(t["labels"]["job"] for t in targets)
for job, n in sorted(found.items()):
    print(f"  {job}: {n}")
expected = {"crm", "containers", "kubernetes-objects", "postgres", "prometheus"}
sys.exit(set(found) != expected or any(t["health"] != "up" for t in targets))'
}
wait_until() { # seconds, command
  for _ in $(seq "$1"); do
    if eval "$2"; then return 0; fi
    sleep 1
  done
  echo "FAIL still not true after $1 s: $2"
  return 1
}

title "Prometheus targets"
wait_until 60 'targets >"$work/targets"'
cat "$work/targets"
echo "PASS every target is up"

title "Alert rules"
docker run --rm -v "$PWD/monitoring/prometheus:/rules:ro" -w /rules --entrypoint promtool \
  "$(grep -oP 'image: \Kprom/prometheus\S+' monitoring/k8s/prometheus.yaml)" test rules rules.test.yaml
echo "PASS unit tests of the rules"

uv run --all-packages python scripts/load.py --rps 20 --seconds 75 >"$work/load" &
load=$!

title "Dashboards"
sleep 15
python3 - $prometheus <<'PY'
import json, pathlib, sys, urllib.parse, urllib.request

empty = 0
for file in sorted(pathlib.Path("monitoring/grafana/dashboards").glob("*.json")):
    dashboard = json.loads(file.read_text())
    for panel in dashboard["panels"]:
        for target in panel.get("targets", []):
            query = urllib.parse.urlencode({"query": target["expr"]})
            with urllib.request.urlopen(f"{sys.argv[1]}/api/v1/query?{query}") as answer:
                series = len(json.load(answer)["data"]["result"])
            print(f"  {'ok   ' if series else 'EMPTY'} {dashboard['title']} / {panel['title']}: {series}")
            empty += not series
sys.exit(empty)
PY
curl -fsS http://127.0.0.1:3000/api/dashboards/uid/crm-services >/dev/null
curl -fsS http://127.0.0.1:3000/api/dashboards/uid/crm-infrastructure >/dev/null
echo "PASS every panel has data under load, both dashboards are in Grafana"

wait_until 90 '[ -z "$(firing)" ]'
echo "PASS no alert while everything works"

title "Outage: deal-service is stopped"
echo "  before: $(value crm:open_deals_tnd) TND of open deals, $(value crm:exposed_tnd) exposed"
k scale deployment deal-service --replicas 0
start=$SECONDS
wait_until 60 '[[ $(firing) == *DealsExposed* ]]'
echo "  alert after $((SECONDS - start)) s"
wait_until 30 '[[ $(firing) == *ServiceUnavailable* ]]'
firing
# The alert may come first, while the share of failures is still rising
wait_until 30 '[ "$(value crm:exposed_tnd)" = "$(value crm:open_deals_tnd)" ]'
echo "PASS the outage is priced from the last known value: $(value crm:exposed_tnd) TND"

title "Repair"
k scale deployment deal-service --replicas 2
k rollout status deployment/deal-service --timeout 60s | tail -1
wait "$load"
wait_until 90 '[ "$(value crm:exposed_tnd)" = 0 ] && [[ ! $(firing) =~ DealsExposed|ServiceUnavailable ]]'
echo "PASS nothing exposed any more, alerts resolved"
cat "$work/load"
