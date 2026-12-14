"""OPS-CI-FAST (DR-087): which changes CI treats as records only (owner answer Q1 a, 2026-12-13).

The scope script is run as CI runs it: on two real commits of a throwaway git repository. A record is a file under
`tasks/`, `docs/` or `tools/dashboard/`, or any Markdown file (`*.md`); an `*.svg` under `tasks/` or `docs/` is a record
too. Everything else, a list that cannot be read and an empty list run the full suite (KB-1).
"""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "ci" / "change_scope.sh"
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def _scope(repo, *args):
    r = subprocess.run(["bash", str(SCRIPT), *args], cwd=repo, capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


@pytest.fixture
def repo(tmp_path):
    """A repository with one base commit that already holds a code file and a record."""
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "fixture@example.invalid")
    _git(tmp_path, "config", "user.name", "FIXTURE")
    for f in ("src/peep/x.py", "docs/a.md"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text("base\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


def _commit(repo, *paths):
    base = _git(repo, "rev-parse", "HEAD")
    for f in paths:
        p = repo / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("changed\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "change")
    return base, _git(repo, "rev-parse", "HEAD")


FULL = ["src/peep/api/app.py", "migrations/versions/0099_x.py", "migrations/sql/0099_x.sql",
        "packages/fixtures/topo.inverters@9.9.9.json", "tools/packages/build.py", "ui/src/App.tsx",
        ".github/workflows/ci.yml", "tools/ci/change_scope.sh", "tests/db/test_x.py", "pyproject.toml",
        "contracts/schemas/x.schema.json", "worksheets/w.xlsx", "Dockerfile", "docker-compose.yml",
        "tools/dashboardx/status.py", "tools/install/new_env.py", "src/peep/logo.svg", "ui/public/icon.svg",
        "alembic.ini", "README.MD", "tasks.py", "docs.txt"]
RECORDS = ["tasks/S4-X/RESULT_r1.md", "docs/architecture/registers/register_data.py", "docs/adr/DR-999.md",
           "tools/dashboard/status.py", "tools/dashboard/sub/extra.json", "README.md", "CLAUDE.md",
           ".claude/agents/builder.md", "src/peep/NOTES.md", "ui/README.md", "tasks/x/y.svg", "docs/z/diagram.svg",
           "tasks/S4-X/a file with spaces.md"]


@pytest.mark.parametrize("path", FULL)
def test_change_scope_classifies_paths_full(repo, path):
    base, head = _commit(repo, path)
    assert _scope(repo, base, head) == "full", path


@pytest.mark.parametrize("path", RECORDS)
def test_change_scope_classifies_paths_records(repo, path):
    base, head = _commit(repo, path)
    assert _scope(repo, base, head) == "records", path


def test_change_scope_classifies_paths(repo):
    """KB-1, the shared test: one code file among records makes the whole change full; records alone stay records."""
    base, head = _commit(repo, "tasks/T/RESULT_r1.md", "tools/dashboard/status.py", "README.md", "tasks/x/y.svg")
    assert _scope(repo, base, head) == "records"
    base, head = _commit(repo, "tasks/T/RESULT_r2.md", "src/peep/api/app.py")
    assert _scope(repo, base, head) == "full"
    # an empty list (no change between the two commits) and an unreadable list run the full suite
    assert _scope(repo, head, head) == "full"
    assert _scope(repo, "no-such-ref", head) == "full"
    assert _scope(repo) == "full"
    assert _scope(repo, "") == "full"


def test_change_scope_refuses_option_like_refs(repo, tmp_path):
    """A ref that starts with "-" is an option to git (for example --output=<file> writes a file): full, no side effect."""
    base, head = _commit(repo, "tasks/T/RESULT_r1.md")
    target = tmp_path / "written"
    assert _scope(repo, f"--output={target}", head) == "full"
    assert _scope(repo, base, f"--output={target}") == "full"
    assert _scope(repo, "--cached") == "full"
    assert not target.exists()


def test_change_scope_counts_both_sides_of_a_rename(repo):
    """Moving a code file into docs/ deletes code: git's rename detection would list only the new docs/ path."""
    base = _git(repo, "rev-parse", "HEAD")
    _git(repo, "mv", "src/peep/x.py", "docs/x.py")
    _git(repo, "commit", "-q", "-m", "move")
    assert _scope(repo, base, _git(repo, "rev-parse", "HEAD")) == "full"


def test_change_scope_counts_a_deleted_code_file(repo):
    base = _git(repo, "rev-parse", "HEAD")
    _git(repo, "rm", "-q", "src/peep/x.py")
    _git(repo, "commit", "-q", "-m", "delete")
    assert _scope(repo, base, _git(repo, "rev-parse", "HEAD")) == "full"


def test_change_scope_handles_quoted_and_odd_file_names(repo):
    """Non-ASCII file names: git quotes them by default; a record stays a record, code stays code (every OS)."""
    base, head = _commit(repo, "tasks/T/Résumé.md")
    assert _scope(repo, base, head) == "records"
    base, head = _commit(repo, "src/peep/é.py")
    assert _scope(repo, base, head) == "full"


@pytest.mark.skipif(os.name == "nt", reason='Windows does not allow a newline, a tab or " in a file name (OPS-CI-HIST)')
def test_change_scope_handles_newline_tab_and_quote_file_names(repo):
    """Newline, tab and '"' in file names: git quotes them; a record stays a record, code stays code (not on Windows)."""
    base, head = _commit(repo, "tasks/T/two\nlines.md")
    assert _scope(repo, base, head) == "records"
    base, head = _commit(repo, "tasks/T/three\nsrc/peep/x.py")      # a record whose name only looks like code
    assert _scope(repo, base, head) == "records"
    base, head = _commit(repo, "src/peep/a.md\nb.py")              # code whose name only looks like a record
    assert _scope(repo, base, head) == "full"
    base, head = _commit(repo, 'tasks/T/"quoted".md', "docs/tab\there.md")
    assert _scope(repo, base, head) == "records"


def test_change_scope_ignores_the_callers_git_configuration(repo):
    """A relative diff or rename detection in the user's configuration, run from a subdirectory, must not hide a code
    path: the list is always taken over the whole repository."""
    _git(repo, "config", "diff.relative", "true")
    _git(repo, "config", "diff.renames", "copies")
    base, head = _commit(repo, "src/peep/x.py", "docs/a.md")
    r = subprocess.run(["bash", str(SCRIPT), base, head], cwd=repo / "docs", capture_output=True, text=True, check=False)
    assert r.stdout.strip() == "full"
    base = head
    _git(repo, "mv", "src/peep/x.py", "docs/x.py")
    _git(repo, "commit", "-q", "-m", "move")
    r = subprocess.run(["bash", str(SCRIPT), base, "HEAD"], cwd=repo / "docs", capture_output=True, text=True, check=False)
    assert r.stdout.strip() == "full"


# ------------------------------------------------------------------ the workflow uses the scope as decided (Q1, Q2)
def _workflow():
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def test_workflow_skips_ui_and_stack_only_on_records_and_runs_everything_on_main():
    wf = _workflow()
    jobs = wf["jobs"]
    scope_run = "\n".join(s.get("run", "") for s in jobs["scope"]["steps"])
    assert "change_scope.sh" in scope_run and 'github.event_name }}" = "pull_request"' in scope_run
    assert "scope=full" in scope_run                         # anything but a pull request (a push to main) is full
    assert jobs["scope"]["outputs"]["scope"] == "${{ steps.scope.outputs.scope }}"
    for name in ("test", "ui", "stack"):
        assert "scope" in jobs[name]["needs"], name
    for name in ("ui", "stack"):
        assert jobs[name]["if"] == "needs.scope.outputs.scope != 'records'", name
    assert "if" not in jobs["test"]                         # the test job always runs (records run the quick check)


def test_workflow_test_job_runs_the_parallel_suite_or_the_records_check():
    steps = _workflow()["jobs"]["test"]["steps"]
    by_name = {s.get("name"): s for s in steps}
    full = by_name["Full test suite (parallel part, then the tests marked serial)"]
    assert full["if"] == "needs.scope.outputs.scope != 'records'"
    assert full["run"].strip() == "bash tools/ci/run_tests.sh auto"
    assert full["env"]["PEEP_SHARD"] == "${{ matrix.shard }}/3"          # OPS-CI-SHARD: one third per runner
    rec = by_name["Records-only change - contract tests, golden vectors and the dashboard generator"]
    assert rec["if"] == "needs.scope.outputs.scope == 'records' && matrix.shard == 1"
    assert "pytest -q tests/contracts tests/golden" in rec["run"]
    assert 'python tools/dashboard/status.py "$RUNNER_TEMP/dash"' in rec["run"]
    spike = by_name["GD-01 spike tests (optional extra spike-gd01)"]
    assert spike["if"] == "needs.scope.outputs.scope != 'records' && matrix.shard == 1"


def test_workflow_test_job_checks_out_full_history_and_requires_it():
    """OPS-CI-HIST (owner answer Q1 a, PR-OPS-CI-HIST-001): the change-set tests run in CI and can never skip there."""
    job = _workflow()["jobs"]["test"]
    assert job["env"]["PEEP_REQUIRE_HISTORY"] == "1"
    checkout = [s for s in job["steps"] if str(s.get("uses", "")).startswith("actions/checkout@")]
    assert len(checkout) == 1 and checkout[0]["with"]["fetch-depth"] == 0
    helper = (ROOT / "tests" / "contracts" / "_history.py").read_text(encoding="utf-8")
    assert 'os.environ.get("PEEP_REQUIRE_HISTORY") == "1"' in helper       # the same name and value as in ci.yml


CHANGE_SET_TESTS = {"bat": "test_change_set_", "dcdc": "test_change_set_", "fix": "test_change_set_",
                    "ldr": "test_s4ldr_commits_touch_only_the_loader_under_src", "np": "test_change_set_",
                    "npcw": "test_change_set_", "rec": "test_change_set_", "topo": "test_change_set_",
                    "var": "test_change_set_"}


@pytest.mark.parametrize("task", sorted(CHANGE_SET_TESTS))
def test_change_set_tests_skip_only_through_the_history_helper(task):
    """OPS-CI-HIST (PR-OPS-CI-HIST-002, -007): the nine change-set tests skip only through skip_without_history."""
    import ast

    tree = ast.parse((ROOT / "tests" / "contracts" / f"test_s4{task}_packages.py").read_text(encoding="utf-8"))
    funcs = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name.startswith(CHANGE_SET_TESTS[task])]
    assert len(funcs) == 1, [f.name for f in funcs]
    names = [ast.unparse(n) for n in ast.walk(funcs[0]) if isinstance(n, (ast.Name, ast.Attribute))]
    assert "skip_without_history" in names
    # any other skip or xfail route, decorators included (pytest.skip, importorskip, mark.skip/skipif, xfail): PR-007
    assert not [n for n in names if ("skip" in n or "xfail" in n) and n != "skip_without_history"], names
    marks = [ast.unparse(a) for a in tree.body
             if isinstance(a, (ast.Assign, ast.AnnAssign)) and "pytestmark" in ast.unparse(a).split("=")[0]]
    assert not [m for m in marks if "skip" in m or "xfail" in m], marks


def test_dev_extra_has_pytest_xdist_and_the_serial_marker_is_registered():
    import tomllib

    py = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert any(d.startswith("pytest-xdist") for d in py["project"]["optional-dependencies"]["dev"])
    assert any(m.startswith("serial:") for m in py["tool"]["pytest"]["ini_options"]["markers"])


# ------------------------------------------------------------------ the two-part run and the serial tests (Q2 a, KB-3)
RUN_TESTS = ROOT / "tools" / "ci" / "run_tests.sh"
SERIAL = {
    "tests/db/test_hardening.py::test_001_app_role_without_set_role_has_no_access",
    "tests/db/test_hardening.py::test_001_app_role_can_switch_to_a_module_role",
    "tests/db/test_hardening.py::test_019_migration_refuses_unsafe_existing_roles",
}   # S4-FIX (OI-202, owner answer Q5 a): the three order-dependent knowledge tests are independent and not serial


def _clean_env():
    """The environment of a fresh pytest run: no xdist worker variables inherited, no database."""
    import os

    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("PYTEST_XDIST", "PYTEST_CURRENT")) and k not in ("PEEP_TEST_DSN", "PEEP_REQUIRE_DB", "PEEP_SHARD")}   # never inherit the CI shard (OPS-CI-SHARD)
    env["PYTHONPATH"] = str(ROOT / "src")
    return env


def _pytest(*args, cwd=ROOT):
    import sys

    return subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", *args], cwd=cwd,
                          env=_clean_env(), capture_output=True, text=True, check=False)


def test_exactly_the_three_serial_tests_are_marked():
    r = _pytest("--collect-only", "-q", "-m", "serial", "tests/db")
    collected = {line for line in r.stdout.splitlines() if "::" in line}
    assert collected == SERIAL, r.stdout + r.stderr


def test_a_serial_test_in_an_xdist_worker_stops_the_run():
    r = _pytest("-q", "-n", "1", "tests/db/test_hardening.py::test_019_migration_refuses_unsafe_existing_roles")
    assert r.returncode != 0
    assert "marked 'serial' were selected in a pytest-xdist worker" in r.stdout + r.stderr
    r = _pytest("-q", "-n", "1", "-m", "not serial", "tests/db/test_hardening.py::test_unused_imports_guard")
    assert r.returncode == 0, r.stdout + r.stderr
    r = _pytest("-q", "-m", "serial", "--collect-only", "tests/db/test_hardening.py")
    assert r.returncode == 0, r.stdout + r.stderr                      # without -n the serial tests run


def test_the_serial_guard_runs_after_marker_deselection():
    # PR-OPSCIF-002: the guard must see the items left after `-m` / `-k` deselection (trylast). Here a serial test is
    # collected and then removed by `-m "not serial"`; a guard that ran first would stop this run, and so every CI run.
    r = _pytest("-q", "-n", "1", "-m", "not serial", "-k", "test_019 or test_unused_imports_guard",
                "tests/db/test_hardening.py")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "marked 'serial' were selected" not in r.stdout + r.stderr, r.stdout + r.stderr


def _project(tmp_path, serial_body="pass", parallel_body="pass"):
    (tmp_path / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\nmarkers = ["serial: runs after the parallel part"]\n')
    (tmp_path / "test_fixture.py").write_text(
        "import os, pytest\n\n"
        f"def test_parallel_1():\n    {parallel_body}\n\n"
        "def test_parallel_2():\n    assert os.environ.get('PYTEST_XDIST_WORKER')\n\n"
        "@pytest.mark.serial\n"
        f"def test_serial():\n    assert not os.environ.get('PYTEST_XDIST_WORKER')\n    {serial_body}\n")
    return tmp_path


def _run_tests(project, *extra):
    import os
    import sys

    env = _clean_env()
    env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")
    return subprocess.run(["bash", str(RUN_TESTS), "2", "-p", "no:cacheprovider", *extra], cwd=project, env=env,
                          capture_output=True, text=True, check=False)


def test_run_tests_runs_the_parallel_part_then_the_serial_part(tmp_path):
    r = _run_tests(_project(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    parts = r.stdout.split("== serial part")
    assert len(parts) == 2 and "2 passed" in parts[0] and "1 passed, 2 deselected" in parts[1], r.stdout


@pytest.mark.parametrize("which", ["serial", "parallel"])
def test_run_tests_fails_when_either_part_fails(tmp_path, which):
    project = _project(tmp_path, **{f"{which}_body": "assert False"})
    r = _run_tests(project)
    assert r.returncode != 0, r.stdout
    assert "== serial part" in r.stdout                                # the serial part still runs and reports


def test_run_tests_accepts_a_selection_with_only_serial_tests(tmp_path):
    # PR-OPSCIF-001: the parallel part selects nothing (exit 5) and the serial part passes: the run passes.
    r = _run_tests(_project(tmp_path), "-k", "test_serial")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "1 passed, 2 deselected" in r.stdout.split("== serial part")[1], r.stdout


def test_run_tests_fails_when_neither_part_selects_a_test(tmp_path):
    r = _run_tests(_project(tmp_path), "-k", "no_such_test")
    assert r.returncode != 0, r.stdout
    assert "no test selected in either part" in r.stderr, r.stderr
