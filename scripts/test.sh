#!/bin/bash
# Run the backend test files in parallel, each against its own server.
cd "$(dirname "$0")/../backend" || exit 1
out=$(mktemp -d); fail=0; pids=()
for f in tests/test_*.py; do
  n=$(basename "$f" .py); timeout 100 .venv/bin/python -m pytest -q -W ignore "$f" >"$out/$n" 2>&1 & pids+=("$!:$n")
done
for p in "${pids[@]}"; do
  if wait "${p%%:*}"; then echo "PASS ${p##*:}: $(tail -1 "$out/${p##*:}")"; else fail=1; echo "FAIL ${p##*:}"; tail -40 "$out/${p##*:}"; fi
done
rm -r "$out"; exit $fail
