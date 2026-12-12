#!/usr/bin/env bash
# The full test suite in two parts (OPS-CI-FAST, DR-087, owner answer Q2 a of 2026-12-13):
#   1. every test not marked `serial`, in parallel (pytest-xdist, one fresh database per worker);
#   2. the tests marked `serial` (they change cluster-wide roles or depend on the order of the tests before them), in
#      one session of their own, after the parallel part.
# Both parts must pass. The two summary lines together are the suite's count (KB-3: equal to a serial `pytest -q`).
#
# Usage: run_tests.sh [workers] [extra pytest options]   (workers: a number or "auto"; default auto)
set -u
workers="${1:-auto}"
shift || true
echo "== parallel part: pytest -q -n $workers -m 'not serial' $*"
pytest -q -n "$workers" -m "not serial" "$@"
first=$?
echo "== serial part: pytest -q -m serial $*"
pytest -q -m serial "$@"
second=$?
[ "$second" -eq 5 ] && second=0          # 5 = no test selected (for example a subset of the suite)
if [ "$first" -ne 0 ] || [ "$second" -ne 0 ]; then
  echo "run_tests.sh: parallel part exit $first, serial part exit $second" >&2
  exit 1
fi
