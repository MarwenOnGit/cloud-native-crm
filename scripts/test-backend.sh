#!/usr/bin/env bash
# Lint, then run every backend suite in parallel. Each suite has its own database.
set -uo pipefail
cd "$(dirname "$0")/.." || exit
logs=$(mktemp -d)
trap 'rm -rf "$logs"' EXIT
status=0

uv run --all-packages ruff check . && uv run --all-packages ruff format --check . || status=1

suites=(libs/common gateway scripts services/customer services/contact services/deal services/activity tests)
declare -A pids
for suite in "${suites[@]}"; do
  path=$suite
  [ "$suite" = tests ] || path=$suite/tests
  uv run --all-packages pytest "$path" >"$logs/${suite//\//-}" 2>&1 &
  pids[$suite]=$!
done
for suite in "${suites[@]}"; do
  if wait "${pids[$suite]}"; then
    echo "PASS $suite: $(tail -1 "$logs/${suite//\//-}")"
  else
    echo "FAIL $suite"
    cat "$logs/${suite//\//-}"
    status=1
  fi
done
exit $status
