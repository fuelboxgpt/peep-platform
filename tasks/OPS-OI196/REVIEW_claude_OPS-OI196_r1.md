# Review — OPS-OI196 — change-set contract tests ignore merge commits (OI-196) — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061, DR-074), 2026-12-15 |
| Reviewed branch / commit | `task/OPS-OI196` @ `5f1c5e3` (one commit on `main` @ `a2166f7`); reviewed in a detached worktree `/tmp/rev-OPS-OI196` at `5f1c5e3` (the branch itself is checked out in the author's tree). Full history: `git rev-parse --is-shallow-repository` = `false` |
| Inputs read | `git diff --stat` / `git diff main...5f1c5e3`; the brief `tasks/OPS-OI196/TASK_BRIEF.md`; the nine changed files around the changed call (the change-set test and its `_git` helper and constants `NEW`/`KERNELS`/`NEW_KERNEL(S)`/`ALLOWED_SRC*`) in `tests/contracts/test_s4{bat,dcdc,fix,ldr,np,npcw,rec,topo,var}_packages.py`; `CLAUDE.md`; `tasks/README.md` (P1…P8); `tasks/templates/REVIEW_TEMPLATE.md`; `.github/workflows/ci.yml` (checkout depth of the test job — decides whether the shared test ever runs in CI); `tools/ci/run_tests.sh` and `tools/ci/change_scope.sh` (to rule out the same git-history weakness, check (4)); `tests/` grepped for `git log` / `diff-tree` / `rev-list` / `subprocess` (check (4)); `git log` of `main` (merge commits matching each task prefix). No author result report exists in `tasks/OPS-OI196/` at review time |
| Outcome | **ACCEPT_WITH_OBSERVATIONS**, on condition that the author's full-suite log (1d) ends with `exit=0` |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1a | the nine change-set tests, full history: `pytest -q -k "change_set or commits_touch" tests/contracts/test_s4*_packages.py` | `9 passed, 261 deselected in 0.92s` |
| 1b | same S4-FIX test with the `main` version of the file (fix removed), full history | fails: `AssertionError: cf442ae92019304f4541fa68ed8b3e1fba078ef1` at `assert not [p for _, p in changed if p.startswith("src/")], c` |
| 1c | `PEEP_TEST_DSN="host=/tmp/pg port=5544 …" pytest -q tests/contracts tests/golden` (reviewer; full suite deliberately not re-run, shared 2-CPU host, see scope note) | `822 passed in 64.15s (0:01:04)` |
| 1d | **author's** full suite (not the reviewer's), `PEEP_REQUIRE_DB=1 nice bash tools/ci/run_tests.sh 2` on `5f1c5e3` with the records edits stashed, log `/tmp/oi196_suite.log` (ends with `exit=N`) | **not finished when this review was closed.** The author's first run was stopped at ~63% by a session time limit (not a test failure) and restarted at ~02:20; at 02:50 the parallel part was at `[ 72%]` with only `.` (no `F`/`E`) and no summary line, serial part not started. The reviewer polled for about 75 minutes in total across both runs. No counts to quote |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` (`ruff format --check` reports the nine files as "would be reformatted" on `main` too — the repo does not use ruff format; not a finding) |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates | not applicable: no file under `docs/architecture/registers/` in the change set; `test_registers_in_sync` passed in 1c |
| 5 | migration chain, one head | not applicable: no file under `migrations/` in the change set (`git diff --name-only main...5f1c5e3` lists none under `src/`, `migrations/`, `contracts/`) |

## Known bug types (from the brief)

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| A history-reading test also reads merge commits | the nine change-set tests, full-history checkout | 9 passed (1a); without the fix the S4-FIX one fails on merge `cf442ae` (1b) | brief's plant: non-merge commit `S4-FIX: plant mixed` adding `packages/fixtures/plant.txt` and changing `src/peep/__init__.py` | yes — `AssertionError: 379adcd…` (the packages-only/src assertion). Also caught for eight other tasks, see D4–D11 |

## Probes (P1…P8, `tasks/README.md`)

Most probe types (UNKNOWN inputs, ranges, freeze/replay, API) have no surface in a test-only change. The applicable ones:

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P1 Missing input (zero commits selected) | Counted commits per prefix with and without `--no-merges` on full-history `main`+task: BAT 1/1, DCDC 1/1, FIX 7/6, LDR 10/10, NP 2/2, NPCW 3/3, REC 2/2, TOPO 5/5, VAR 1/1. The only merge removed by the fix is `cf442ae`; every test still selects ≥ 1 commit | no test becomes empty | No (but see PR-OPS-OI196-002: six of nine tests would *skip* rather than fail if it ever were empty) |
| P3 Change after the fact (shallow depths) | `git clone --depth N --no-local` of the branch, N = 2, 3, 5, 10, 30, 60; the nine tests | depth 2/3/5: `9 skipped`; 10: `1 passed, 8 skipped`; 30: `8 passed, 1 skipped` (LDR); 60: `9 passed`. No failure at any depth; skips only where the task's commits are cut | No |
| P8 Cross-feature seam (CI) | `.github/workflows/ci.yml` test job uses `actions/checkout@v4` with no `fetch-depth` (depth 1); depth-2 clone above | all nine skip in CI, before and after the fix | pre-existing, PR-OPS-OI196-001 |
| P8 merge shapes | M1: "evil" merge with subject `S4-REC: evil merge` whose own resolution edits `src/peep/__init__.py`; M2: non-merge `S4-REC: side src` touching `src/` on a side branch, brought in by a non-matching `Merge pull request #999` | M1: `1 passed` (no longer seen; the pre-fix `-m` diff would have flagged it, but would also flag every legitimate merge); M2: `1 failed` (still caught) | M1: OBSERVATION PR-OPS-OI196-003 |
| P8 subject vs body | non-merge commit with subject `Records: plant` and a body line `S4-FIX: body line only`, touching packages + `src/` | `1 failed` — `--grep=^S4-FIX:` matches any line of the message, not only the subject (this is how `cf442ae` was picked up: the PR title is in the merge body) | OBSERVATION PR-OPS-OI196-004 (latent: today no selected non-merge commit has a non-matching subject) |

## Planted defects (reviewer's own, each alone, as a throwaway commit on detached HEAD in the worktree, reset after each)

| # | Defect planted (one commit, alone) | Tests run | KILLED / SURVIVED | First failing assertion |
|---|---|---|---|---|
| D1 | `S4-FIX:` adds `packages/fixtures/plant.txt` and edits `src/peep/__init__.py` | S4-FIX change-set test | KILLED | `AssertionError: 379adcd…` (src in packages commit) |
| D2 | `S4-FIX:` adds `migrations/plant.txt` | S4-FIX | KILLED | `('ded3f29…', 'migrations/plant.txt')` |
| D3 | `S4-FIX:` modifies published `packages/fixtures/methods.ac@1.0.0.json` | S4-FIX | KILLED | `('2e95ba3…', 'M', 'packages/fixtures/methods.ac@1.0.0.json')` |
| D4 | `S4-BAT:` edits `src/peep/__init__.py` | S4-BAT | KILLED | `('380bcbf…', 'src/peep/__init__.py')` |
| D5 | `S4-DCDC:` adds `contracts/plant.txt` | S4-DCDC | KILLED | `('3ed1379…', 'contracts/plant.txt')` |
| D6 | `S4-LDR:` edits `src/peep/__init__.py` | S4-LDR | KILLED | `AssertionError: ['docs/adr/DR-084.md', …]` (src set not ⊆ ALLOWED_SRC) |
| D7 | `S4-NP:` edits `src/peep/__init__.py` | S4-NP | KILLED | `('ee8da7b…', 'M', 'src/peep/__init__.py')` |
| D8 | `S4-NPCW:` adds `migrations/plant.txt` | S4-NPCW | KILLED | `('92f1735…', 'migrations/plant.txt')` |
| D9 | `S4-REC:` edits `src/peep/__init__.py` | S4-REC | KILLED | `('2d65203…', 'src/peep/__init__.py')` |
| D10 | `S4-TOPO:` edits `src/peep/__init__.py` | S4-TOPO | KILLED | `('b12a7a6…', ['src/peep/__init__.py'])` |
| D11 | `S4-VAR:` edits `src/peep/__init__.py` | S4-VAR | KILLED | `('c9326cf…', 'M\tsrc/peep/__init__.py')` |
| D12 | subject `Records: plant`, body line `S4-FIX: …`, packages + `src/` | S4-FIX | KILLED | `AssertionError: 11bcf5a…` (see PR-004) |
| M2 | task commit touching `src/` reached only through a merge | S4-REC | KILLED | (non-merge commit still selected) |
| M1 | evil merge, subject `S4-REC:`, resolution edits `src/` | S4-REC | SURVIVED (by design of the fix) | — see PR-003 |

All nine tests catch a planted out-of-scope non-merge commit for their task: the fix does not hide real mixed commits.
Afterwards the worktree was back at `5f1c5e3`, clean; no plant touched `task/OPS-OI196` or `main`.

## Author's pre-hand-over check re-run

No author result report is in `tasks/OPS-OI196/` at review time, so the brief's own claims were re-run instead.

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| "S4-FIX change-set test fails in a full-history checkout on merge `cf442ae`" | 1b: fails on `cf442ae…` without the fix; passes with it | Yes |
| "planted mixed non-merge `S4-FIX:` commit still fails" | D1 KILLED | Yes |
| "the eight others pass today only because their merge commits happen not to break their assertions" | no merge commit on `main` matches `^S4-{BAT,DCDC,LDR,NP,NPCW,REC,TOPO,VAR}:` in any line (their PR merges are titled `Task/s4 …`); `cf442ae` is the only merge any of the nine selects | No — the eight select no merge at all; the change there is preventive. Wording only, PR-OPS-OI196-005 |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-OPS-OI196-001 | OBSERVATION (pre-existing, outside the brief) | `.github/workflows/ci.yml` test job (`actions/checkout@v4`, default depth 1) | The nine change-set tests skip in every CI run, so the guard never runs on the PR it is meant to guard; only local full-history runs exercise it. The fix neither causes nor cures this | depth-2 clone: `9 skipped … shallow checkout without the complete S4-… history` | Owner decision (below): `fetch-depth: 0` in the test job, or keep local-only and state it | — | NEW |
| PR-OPS-OI196-002 | OBSERVATION (pre-existing) | `test_s4{bat,dcdc,fix,np,npcw,rec}_packages.py`, `if not commits: pytest.skip(...)` | In a full-history checkout, zero selected commits makes six tests skip silently, while LDR, TOPO and VAR `pytest.fail("full history but no commit …")`. `--no-merges` would make a test empty only if all of a task's matching commits were merges; today none is (P1), so the fix does not make any test vacuous | P1 counts; code read | Use the LDR/TOPO/VAR form (`pytest.fail`) in the other six, in a later small task | — | NEW |
| PR-OPS-OI196-003 | OBSERVATION | all nine, `--no-merges` | A merge whose own conflict resolution changes `src/` under a task subject is no longer inspected (M1 survives). Accepted cost: the old `-m` diff reported the whole other side of every merge, which is the OI-196 false failure | M1 `1 passed` | None now; if wanted later, inspect merges with `git show --cc` (only resolution hunks) instead of dropping them | — | NEW |
| PR-OPS-OI196-004 | OBSERVATION (pre-existing) | all nine, `--grep=^S4-…:` | `--grep` matches any line of the message, not only the subject the docstrings speak of; a records or merge commit quoting a task title in its body is swept in (root of OI-196). `--no-merges` removes the merge case; a non-merge body line still selects | D12 `1 failed` on subject `Records: plant` | Optional: filter on `%s` (e.g. `--format=%H %s` and keep lines whose subject starts with the prefix) | — | NEW |
| PR-OPS-OI196-005 | OBSERVATION | `tasks/OPS-OI196/TASK_BRIEF.md` §Change | "the eight others pass today only because their merge commits happen not to break their assertions" — none of the eight selects any merge; the change there is preventive | see re-run table | Reword in the records when closing OI-196 | — | NEW |

No CRITICAL, MAJOR or MINOR finding.

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| The nine tests pass in a full-history checkout | MET | 1a, `is-shallow-repository` = false |
| The planted mixed commit still fails | MET | D1; also D2–D11 for all nine tasks |
| Full suite passes (`tools/ci/run_tests.sh`) | NOT_VERIFIABLE at review time | author's run (1d) still going, no failure up to 72% of the parallel part. Before merging, the owner should check that the log ends with both summary lines and `exit=0`. Low risk: only the nine test files changed, and they plus all of `tests/contracts` and `tests/golden` pass (1a, 1c) |
| No code, package, contract, migration or register change | MET | diff: nine one-word test edits + the brief |
| Independent task-reviewer ACCEPT; OI-196 row marked fixed, owner approves | owner | this review; the OI-196 register edit is uncommitted in the author's tree, not on the branch |

## Validation-claims check

The commit and brief claim no test results beyond what was re-run here; nothing claimed without evidence. The full-suite
result quoted in 1d is the author's run (log `/tmp/oi196_suite.log`), read by the reviewer, not re-run.

## Items the reviewer could not verify

- A full-suite run of the reviewer's own (not started on purpose: shared 2-CPU host, author's run in progress).
- The author's full-suite result: unfinished when the review was closed (1d).
- The OI-196 register row update (not on the branch; in the author's uncommitted working tree).

## Decisions the reviewer believes need the owner

1. **Should the change-set tests run in CI?** Today the CI test job checks out one commit deep, so these nine tests always
   skip there (PR-001).
   - (a, recommended) Set `fetch-depth: 0` on the test job's checkout in a small OPS task: the guard then runs on every
     PR; cost a few seconds of clone time.
   - (b) Keep them local-only and write that down in `tasks/README.md` (full-history run required before hand-over).
   - (c) Leave as is: the guard depends on whoever runs the suite locally having full history.
2. **Tighten the six silent skips (PR-002) and subject-only matching (PR-004)?** (a, recommended) one later small task for
   both; (b) leave as is.
