#!/bin/sh
# Every Python test file; stops at the first failure.
cd "$(dirname "$0")/.." || exit 1
for f in tests/test_*.py; do
  printf '%s: ' "$f"; ${PYTHON:-python3} "$f" | tail -1 || exit 1
  ${PYTHON:-python3} "$f" >/dev/null 2>&1 || { echo "FAILED: $f"; exit 1; }
done
