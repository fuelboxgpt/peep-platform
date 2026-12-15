"""Shared skip rule of the change-set tests that read git history (OPS-CI-HIST, owner answer Q1 a of 2026-12-15).

Where the history is not there (no git, not a checkout, a shallow clone that cuts the task's commits, no task commit
yet) the change-set tests skip. CI checks out the full history and sets PEEP_REQUIRE_HISTORY=1: there each of these
cases fails instead, so a change-set test can never skip silently in CI (PR-OPS-OI196-001).
"""
from __future__ import annotations

import os

import pytest


def skip_without_history(reason: str) -> None:
    if os.environ.get("PEEP_REQUIRE_HISTORY") == "1":
        pytest.fail(f"PEEP_REQUIRE_HISTORY=1 but {reason}")
    pytest.skip(reason)
