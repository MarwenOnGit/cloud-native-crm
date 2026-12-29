#!/usr/bin/env bash
# Test a running deployment. Usage: scripts/smoke-test.sh [http://127.0.0.1:8080]
set -euo pipefail
cd "$(dirname "$0")/.."
url=${1:-http://127.0.0.1:8080}

grep -q 'id="root"' <<<"$(curl -fsS "$url/customers/some-page")"
asset=$(curl -fsS "$url/" | grep -o '/assets/[^"]*\.js')
curl -fsS -o /dev/null "$url$asset"
echo "PASS frontend: pages and assets are served"

BASE_URL=$url uv run --all-packages pytest tests
