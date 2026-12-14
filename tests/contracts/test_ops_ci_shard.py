"""OPS-CI-SHARD (owner request 2026-12-14 18:10 IST): ``ci / test`` runs on three matrix runners.

The parallel suite is split round-robin by test file with ``PEEP_SHARD=k/3`` (tests/conftest.py); the serial tests,
the records check, ruff, the OpenAPI check and the GD-01 spike run on shard 1 only; each shard keeps the 45-minute
limit of OPS-CI-TIMEOUT (DR-088).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
RUN_TESTS = ROOT / "tools" / "ci" / "run_tests.sh"
sys.path.insert(0, str(ROOT / "tests"))
from conftest import shard_files, shard_spec


def _test_job():
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["test"]


def test_the_test_job_is_a_three_shard_matrix_with_45_minutes_each():
    job = _test_job()
    assert job["strategy"]["matrix"]["shard"] == [1, 2, 3]
    assert job["strategy"]["fail-fast"] is False                # one failing shard does not cancel the others
    assert job["timeout-minutes"] == 45


def test_only_shard_1_runs_the_one_off_steps():
    steps = _test_job()["steps"]
    for s in steps:
        run = s.get("run", "")
        if any(x in run for x in ("ruff check", "openapi --check", "tests/spikes/gd01", "tests/contracts tests/golden")):
            assert "matrix.shard == 1" in s.get("if", ""), run


def test_shard_spec_reads_k_of_n_and_refuses_anything_else():
    assert shard_spec(None) == (1, 1) and shard_spec("") == (1, 1)
    assert shard_spec("2/3") == (2, 3)
    for bad in ("0/3", "4/3", "3", "a/b", "1/0"):
        with pytest.raises(pytest.UsageError):
            shard_spec(bad)


def test_the_shards_split_the_files_round_robin_without_overlap():
    files = [f"tests/x/test_{i:02d}.py" for i in range(10)]
    parts = [shard_files(files, k, 3) for k in (1, 2, 3)]
    assert parts[0] == {files[i] for i in (0, 3, 6, 9)} and parts[1] == {files[i] for i in (1, 4, 7)}
    assert set().union(*parts) == set(files) and sum(map(len, parts)) == len(files)


def _clean_env(**extra):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("PYTEST_XDIST", "PYTEST_CURRENT")) and k not in ("PEEP_TEST_DSN", "PEEP_REQUIRE_DB",
                                                                                 "PEEP_SHARD")}
    env["PYTHONPATH"] = str(ROOT / "src")
    env.update(extra)
    return env


def _collected(shard: str | None) -> list[str]:
    env = _clean_env(**({"PEEP_SHARD": shard} if shard else {}))
    r = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--collect-only", "-q",
                        "tests/contracts", "tests/golden"], cwd=ROOT, env=env, capture_output=True, text=True,
                       check=False, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    return [ln for ln in r.stdout.splitlines() if "::" in ln]


def test_the_real_suite_splits_into_three_disjoint_shards_that_cover_it():
    """Through pytest itself, on the contract and golden tests (no database)."""
    everything = _collected(None)
    shards = [_collected(f"{k}/3") for k in (1, 2, 3)]
    assert all(shards)
    assert sorted(n for s in shards for n in s) == sorted(everything)   # every test once, in exactly one shard
    files = [{n.split("::", 1)[0] for n in s} for s in shards]
    assert not (files[0] & files[1] or files[0] & files[2] or files[1] & files[2])


def _project(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\nmarkers = ["serial: runs after the parallel part"]\n')
    (tmp_path / "conftest.py").write_text((ROOT / "tests" / "conftest.py").read_text(encoding="utf-8"))
    for i in range(3):
        (tmp_path / f"test_p{i}.py").write_text("def test_a():\n    pass\n")
    (tmp_path / "test_s.py").write_text("import pytest\n\n@pytest.mark.serial\ndef test_serial():\n    pass\n")
    return tmp_path


@pytest.mark.parametrize("shard,parallel,serial", [("1/3", "1 passed", True), ("2/3", "1 passed", False),
                                                   ("3/3", "1 passed", False)])
def test_run_tests_runs_its_shard_and_the_serial_part_on_shard_1_only(tmp_path, shard, parallel, serial):
    pytest.importorskip("xdist")
    env = _clean_env(PEEP_SHARD=shard)
    env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")
    r = subprocess.run(["bash", str(RUN_TESTS), "2", "-p", "no:cacheprovider"], cwd=_project(tmp_path), env=env,
                       capture_output=True, text=True, check=False, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    par, ser = r.stdout.split("== serial part")
    assert parallel in par, r.stdout
    assert ("1 passed" in ser) is serial, r.stdout
    assert ("runs on shard 1 only" in ser) is not serial, r.stdout
