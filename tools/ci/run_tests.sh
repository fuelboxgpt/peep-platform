#!/usr/bin/env bash
# The full test suite in two parts (OPS-CI-FAST, DR-087, owner answer Q2 a of 2026-12-13):
#   1. every test not marked `serial`, in parallel (pytest-xdist, one fresh database per worker);
#   2. the tests marked `serial` (they change cluster-wide roles or depend on the order of the tests before them), in
#      one session of their own, after the parallel part.
# Both parts must pass. The two summary lines together are the suite's count (KB-3: equal to a serial `pytest -q`).
#
# Each part lists its 20 slowest tests (OPS-CI-TIMEOUT, DR-088, owner answer Q3 a), the evidence for any later split
# of the suite across runners. The per-test limit (300 s) is set in pyproject.toml.
#
# OPS-CI-SHARD (owner request 2026-12-14): with PEEP_SHARD=k/N the parallel part runs only every N-th collected test
# file, starting at file k (round-robin, tests/conftest.py), so CI can split it over N runners; the serial part runs
# on shard 1 only. Without PEEP_SHARD (or with 1/1) both parts run everything, as before.
#
# Usage: [PEEP_SHARD=k/N] run_tests.sh [workers] [extra pytest options]   (workers: a number or "auto"; default auto)
set -u
workers="${1:-auto}"
shift || true
shard="${PEEP_SHARD:-1/1}"
echo "== parallel part (shard $shard): pytest -q -n $workers -m 'not serial' $*"
PEEP_SHARD="$shard" pytest -q --durations=20 -n "$workers" -m "not serial" "$@"
first=$?
if [ "${shard%%/*}" = "1" ]; then
  echo "== serial part: pytest -q -m serial $*"
  PEEP_SHARD= pytest -q --durations=20 -m serial "$@"
  second=$?
else
  echo "== serial part: runs on shard 1 only (this is shard $shard)"
  second=5
fi
# 5 = no test selected in that part (for example a subset that holds only serial tests, or none). A part with nothing
# to run is not a failure, but a run in which neither part selected a test is (PR-OPSCIF-001).
if [ "$first" -eq 5 ] && [ "$second" -eq 5 ]; then
  echo "run_tests.sh: no test selected in either part" >&2
  exit 1
fi
[ "$first" -eq 5 ] && first=0
[ "$second" -eq 5 ] && second=0
if [ "$first" -ne 0 ] || [ "$second" -ne 0 ]; then
  echo "run_tests.sh: parallel part exit $first, serial part exit $second" >&2
  exit 1
fi
