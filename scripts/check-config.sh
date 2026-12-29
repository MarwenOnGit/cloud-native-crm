#!/usr/bin/env bash
# Check everything that is not application code. Needs Docker and kubectl only.
set -euo pipefail
cd "$(dirname "$0")/.."
in_docker() { docker run --rm -i -v "$PWD:/repo:ro" -w /repo "$@"; }
prometheus=$(grep -oP 'image: \Kprom/prometheus\S+' monitoring/k8s/prometheus.yaml)

in_docker koalaman/shellcheck:v0.12.0 scripts/*.sh docker/postgres/*.sh
echo "PASS shell scripts"
mapfile -t dockerfiles < <(git ls-files --cached --others --exclude-standard '*Dockerfile')
in_docker hadolint/hadolint:v2.19.0 hadolint "${dockerfiles[@]}"
echo "PASS ${#dockerfiles[@]} Dockerfiles"
in_docker rhysd/actionlint:1.7.12 -color
echo "PASS GitHub Actions workflow"
docker compose --env-file .env.example config --quiet
echo "PASS Compose file"
{
  for file in k8s/namespace.yaml k8s/secrets.example.yaml k8s/traefik/traefik.yaml monitoring/namespace.yaml; do
    cat "$file"; echo "---"
  done
  for folder in k8s/app k8s/metrics-server monitoring; do
    kubectl kustomize "$folder"; echo "---"
  done
} | in_docker ghcr.io/yannh/kubeconform:v0.8.0 -strict -summary -kubernetes-version 1.36.1 -
echo "PASS Kubernetes manifests"
in_docker --entrypoint promtool "$prometheus" check config --syntax-only monitoring/prometheus/prometheus.yaml
in_docker --entrypoint promtool "$prometheus" test rules monitoring/prometheus/rules.test.yaml
echo "PASS Prometheus configuration and alert rules"
