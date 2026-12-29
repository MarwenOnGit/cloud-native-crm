#!/usr/bin/env bash
# Create or update the local cluster and everything in it. Safe to run again.
# Usage: scripts/k8s-up.sh [version]
set -euo pipefail
cd "$(dirname "$0")/.."
export VERSION=${1:-0.1.0}
k() { kubectl --context kind-crm "$@"; }

if ! grep -qx crm <<<"$(kind get clusters 2>/dev/null)"; then
  previous=$(kubectl config current-context 2>/dev/null || true)
  kind create cluster --config k8s/kind.yaml --wait 120s
  # Leave the user's kubectl pointing where it was
  [ -z "$previous" ] || kubectl config use-context "$previous" >/dev/null
fi

docker compose --env-file .env.example --progress quiet build
# Third-party images come from Docker's cache too: recreating the cluster needs no download
mapfile -t images < <(grep -rhoP '^\s*(- )?image: \K\S+' k8s monitoring --include='*.yaml' 2>/dev/null |
  grep -v -e '^crm/' -e '^kindest/' | sort -u)
for image in "${images[@]}"; do
  docker image inspect "$image" >/dev/null 2>&1 || docker pull -q "$image" &
done
wait
kind load docker-image --name crm "${images[@]}" \
  crm/{gateway,frontend,customer-service,contact-service,deal-service,activity-service}:"$VERSION"

k apply -f k8s/namespace.yaml
for name in postgres-admin customer-db contact-db deal-db activity-db monitoring-db; do
  # Never replaced: PostgreSQL only reads the passwords when its volume is created
  k -n crm get secret $name >/dev/null 2>&1 ||
    k -n crm create secret generic $name --from-literal=password="$(openssl rand -hex 16)"
done

k apply -k k8s/metrics-server
k apply -f k8s/traefik
k apply -k k8s/app -l app=postgres
k -n crm rollout status statefulset/postgres --timeout 180s
kubectl kustomize k8s/app | sed -E "s#(image: crm/[a-z-]+):0\.1\.0#\1:$VERSION#" | k apply -f -

# Monitoring. The exporter needs the same password as PostgreSQL, in its own namespace.
k apply -f monitoring/namespace.yaml
k -n monitoring get secret grafana-admin >/dev/null 2>&1 ||
  k -n monitoring create secret generic grafana-admin --from-literal=password="$(openssl rand -hex 16)"
k -n monitoring get secret monitoring-db >/dev/null 2>&1 ||
  k -n monitoring create secret generic monitoring-db --from-literal=password="$(
    k -n crm get secret monitoring-db -o jsonpath='{.data.password}' | base64 -d)"
k apply -k monitoring

k -n traefik rollout status deployment --timeout 180s
k -n crm rollout status deployment --timeout 180s
k -n kube-system rollout status deployment/metrics-server --timeout 180s
k -n monitoring rollout status statefulset/prometheus --timeout 180s
k -n monitoring rollout status deployment --timeout 180s
echo "Application: http://localhost:8081   Grafana: http://localhost:3000   Prometheus: http://localhost:9090"
