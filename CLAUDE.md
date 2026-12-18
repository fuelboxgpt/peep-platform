# Working rules for this repository

- The architecture authority is `docs/architecture/src/` (Rev 3.0). Machine contracts in `contracts/` are the implementation authority. A conflict between them is a discrepancy to record, not to resolve silently.
- Status words matter: nothing is APPROVED unless the owner approved it. Record new decisions in `docs/architecture/registers/register_data.py` and as `docs/adr/DR-nnn.md`.
- Never invent manufacturer data or standard clause values. Test data are labelled FIXTURE.
- UNKNOWN is never defaulted; out-of-validity results are reported, never extrapolated silently.
- Each module (`src/peep/<module>`) owns its tables; other modules use its ports, never its tables.
- Tests before every commit (DR-087 as amended by ADR-091, owner 2026-12-16): before each commit run ruff and the test
  files of the task's own area; the full suite, `pytest -q` or in parallel `bash tools/ci/run_tests.sh [workers]`
  (pytest-xdist, then the tests marked `serial`), runs in CI on the pull request into the integration branch (and
  again on `dev/PH-05` into `main`). Say in the commit message which tests ran. The records list (`tools/ci/change_scope.sh`): files under `tasks/`, `docs/` or
  `tools/dashboard/`, and any `*.md`. A records-only commit runs `pytest -q tests/contracts tests/golden` and
  `python3 tools/dashboard/status.py <tmp-dir>` instead, and says so in the commit message. The worksheets in
  `worksheets/` are golden vectors.
- Before the first commit in any clone or worktree: `git config core.hooksPath .githooks`. The pre-commit hook runs
  `ruff check src tests migrations tools` with the CI-pinned ruff (pyproject.toml) and blocks the commit on any finding.
  Never commit with `--no-verify`. This applies to records-only commits too when they touch any `.py` file.
- Commit messages: imperative, reference the increment and IDs (e.g. `S1: entity registry (DR-010)`).
