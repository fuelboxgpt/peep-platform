"""OPS-CI-TIMEOUT (DR-088, owner answers Q1-Q5 a of 2026-12-14): CI fails fast instead of hanging.

Q1 a: a 300 s per-test limit (pytest-timeout) in pyproject.toml, with no method set so Windows works.
Q2 a: every CI job has timeout-minutes (scope 5, test 45, ui 20, stack 30).
Q3 a: tools/ci/run_tests.sh lists the 20 slowest tests of each part.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
RUN_TESTS = ROOT / "tools" / "ci" / "run_tests.sh"
JOB_LIMITS = {"scope": 5, "test": 45, "ui": 20, "stack": 30}


def _pyproject():
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_every_ci_job_has_its_time_limit():
    yaml = pytest.importorskip("yaml")
    jobs = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    assert set(jobs) == set(JOB_LIMITS)                         # a new job must get a limit here too
    for name, minutes in JOB_LIMITS.items():
        assert jobs[name].get("timeout-minutes") == minutes, name   # for "test": per shard (OPS-CI-SHARD)


def test_the_per_test_limit_is_300_seconds_with_no_method_pinned():
    py = _pyproject()
    ini = py["tool"]["pytest"]["ini_options"]
    assert int(ini["timeout"]) == 300
    assert "timeout_method" not in ini                          # SIGALRM on Linux, a thread on Windows
    assert any(d.startswith("pytest-timeout") for d in py["project"]["optional-dependencies"]["dev"])


def test_both_parts_of_run_tests_list_the_slowest_tests():
    lines = [ln for ln in RUN_TESTS.read_text(encoding="utf-8").splitlines()
             if " pytest -q" in f" {ln.strip()}" and not ln.lstrip().startswith(("#", "echo"))]
    assert len(lines) == 2 and all("--durations=20" in ln for ln in lines), lines


def _clean_env():
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("PYTEST_XDIST", "PYTEST_CURRENT")) and k not in ("PEEP_TEST_DSN", "PEEP_REQUIRE_DB", "PEEP_SHARD")}   # never inherit the CI shard (OPS-CI-SHARD)
    env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")
    return env


@pytest.mark.parametrize("workers", [None, "2"])
def test_a_hung_test_fails_with_a_traceback_instead_of_hanging(tmp_path, workers):
    pytest.importorskip("pytest_timeout")
    if workers:
        pytest.importorskip("xdist")
    (tmp_path / "pyproject.toml").write_text('[tool.pytest.ini_options]\ntimeout = 1\n')
    (tmp_path / "test_hang.py").write_text(
        "import time\n\n"
        "def test_hangs():\n    time.sleep(30)\n\n"
        "def test_quick():\n    pass\n")
    args = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"] + (["-n", workers] if workers else [])
    r = subprocess.run(args, cwd=tmp_path, env=_clean_env(), capture_output=True, text=True, check=False, timeout=60)
    out = r.stdout + r.stderr
    assert r.returncode == 1, out
    assert "Timeout" in out and "test_hangs" in out and "time.sleep" in out, out   # the hung test, with its stack
    assert "1 failed, 1 passed" in out, out                                       # the run went on to the next test
