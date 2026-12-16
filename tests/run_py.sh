#!/bin/sh
# Every Python test file, each run once; stops at the first failure and shows what it printed.
cd "$(dirname "$0")/.." || exit 1
for f in tests/test_*.py; do
  printf '%s: ' "$f"
  out=$(${PYTHON:-python3} "$f" 2>&1) || { echo "FAILED"; printf '%s\n' "$out"; exit 1; }
  printf '%s\n' "$out" | tail -1
done
