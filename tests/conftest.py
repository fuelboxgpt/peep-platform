"""Shared pytest hooks for the whole test tree.

OPS-CI-SHARD (owner request 2026-12-14 18:10 IST): ``PEEP_SHARD=k/N`` keeps only the test files whose position in the
sorted list of collected files, counted from 0, is k-1 modulo N (round-robin by file). Unset, or ``1/1``, keeps every
test. CI runs the parallel part on three runners with 1/3, 2/3 and 3/3; the serial part runs on shard 1 only
(tools/ci/run_tests.sh). The selection is deterministic, so every pytest-xdist worker of a runner keeps the same tests.
"""

from __future__ import annotations

import os

import pytest


def shard_spec(value: str | None) -> tuple[int, int]:
    """``"k/N"`` → (k, N); unset or empty → (1, 1). Refuses anything else, so a typo cannot silently run everything."""
    if not value:
        return 1, 1
    try:
        k, n = (int(x) for x in value.split("/"))
    except ValueError:
        raise pytest.UsageError(f"PEEP_SHARD must be k/N, got {value!r}") from None
    if n < 1 or not 1 <= k <= n:
        raise pytest.UsageError(f"PEEP_SHARD must be k/N with 1 <= k <= N, got {value!r}")
    return k, n


def shard_files(files: list[str], k: int, n: int) -> set[str]:
    """The files of shard k of n: sorted, then every n-th one starting at position k-1."""
    return {f for i, f in enumerate(sorted(set(files))) if i % n == k - 1}


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config, items):
    k, n = shard_spec(os.environ.get("PEEP_SHARD"))
    if n == 1:
        return
    keep = shard_files([it.nodeid.split("::", 1)[0] for it in items], k, n)
    kept = [it for it in items if it.nodeid.split("::", 1)[0] in keep]
    dropped = [it for it in items if it.nodeid.split("::", 1)[0] not in keep]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
        items[:] = kept
