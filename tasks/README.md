# Task workflow (EWO-lite, trial)

**Status:** PROPOSED by Claude on 2026-12-04 for trial on tasks CL-01 and CL-02. Not an approved replacement for the EWO design (`fuelboxgpt/engineering-workflow-orchestrator`, `orchestration/ORCHESTRATOR_MVP_DESIGN.md`). It reuses EWO's task-packet, author-report and review contracts, and carries them on GitHub instead of a local file watcher.

## Roles

| Role | Who | Authority |
|---|---|---|
| Owner | Parvez | Approves task packets, takes decisions, merges to `main`. The only role that can mark anything APPROVED. |
| Author | Claude | Writes deliverables on the task branch; writes the result report; responds to every review finding. |
| Independent reviewer | ~~ChatGPT / Codex~~ A separate independent Claude agent that has not seen the authoring work, per task and per whole stage (DR-061, owner decision of 2026-12-09) | Reviews the packet before work starts and the deliverables after; writes review records; never edits deliverables. |

## Lifecycle of one task

| Step | Who | Action | Record |
|---|---|---|---|
| 1 | Author | Drafts the task packet on branch `task/<ID>` | `tasks/<ID>/TASK_PACKET.md` |
| 2 | Reviewer | Reviews the packet (scope, inputs, acceptance criteria) | `tasks/<ID>/REVIEW_PACKET_<reviewer>_r<n>.md` |
| 2a | Author | Answers each packet finding | `tasks/<ID>/RESPONSE_PACKET_r<n>.md` |
| 3 | Author | Revises the packet if needed | Packet revision history |
| 4 | Owner | Approves the packet (`Packet status: APPROVED`, name, date) | Packet header |
| 5 | Author | Produces the deliverables on the same branch; runs the tests ("Running tests" below) | Commits on `task/<ID>` |
| 6 | Author | Writes the result report (claims, not approval), including a **requirement checklist**: every rule in the cited source sections maps to an implementing file and a test, or is listed as a gap | `tasks/<ID>/RESULT_r<n>.md` |
| 6a | Pre-reviewer | An independent Claude agent that has not seen the authoring work reviews the deliverables against the same sources and writes findings. The author fixes or answers each finding before step 7 | `tasks/<ID>/PREREVIEW_claude_r<n>.md` |
| 7 | Reviewer | Reviews the deliverables against the acceptance criteria | `tasks/<ID>/REVIEW_<reviewer>_r<n>.md` |
| 8 | Author | Accepts or rejects each finding with justification; corrects | `tasks/<ID>/RESPONSE_r<n>.md`, new commits |
| 9 | — | Steps 6–8 repeat, at most 3 rounds; then the owner decides | — |
| 10 | Owner | Takes the listed decisions | `tasks/<ID>/DECISIONS.md` and the registers |
| 11 | Owner | Merges the branch into `main` (pull request) | Merge commit |

## Rules

- Nothing reaches `main` without the owner's merge.
- Status words: PROPOSED until the owner records APPROVED. An AI review never approves.
- Review contract: outcomes, severities, coverage statuses and closure values follow the EWO design §8.3 (see the task packet §0). Finding IDs: `CX-<task>-P-<nnn>` (packet review), `CX-<task>-D-<nnn>` (deliverable review), `CL-<task>-<nnn>` (author self-findings); reviews by an independent Claude agent use `PR-<task>-<nnn>` (as in use since CL-07), the S2 stage review `PR-S2ST-<nnn>` (DR-061). Every finding gets a response: ACCEPTED, REJECTED (with justification) or DEFERRED (with owner and gate).
- The reviewer writes only `REVIEW_*` files; the author never edits them.
- CI must be green on the branch before the result report is written.
- Reports are claims. Evidence (files, test output, commit hashes) must be referenced.
- No conformance claim without outside evidence: a statement that something "conforms to", "was executed" or "matches" a reference needs a reference check (vectors from another implementation, an executed run, published examples); otherwise write "intended to follow".
- Tests come from the source text and include one negative test per rule. When fixing a finding, sweep for every instance of the same class and say so in the response.
- Process additions approved by the owner on 2026-12-05 (`tasks/CL-07/DECISIONS.md`): step 6a, the requirement checklist and the two rules above.
- No credentials, tokens or raw agent logs in the repository.
- Owner decisions of 2026-12-05, about 16:30 IST (30-day goal: S0–S9 by 4 Jan 2027):
  - **Stacked branches.** The next task branches from the previous task's branch while it is under review. Merges stay one task per pull request, in order. A finding is fixed on its own branch and carried forward by rebasing the later branches.
  - ~~**Codex reviews every task**~~ — replaced by the owner decision of 2026-12-05, before 23:52 IST, below.
  - **A working web UI** is built within the 30 days, from S2 on, alongside the API.
  - **Parallel agents** may author independent tasks (for example CL-04b, the OD-01 engine comparison, CL-09) on their own branches under the same rules, including step 6a.
- Owner decisions of 2026-12-05, answered before 23:52 IST (question card in the Claude session; git time of commit `fede301`; Codex budget limited until its monthly reset):
  - **Review strategy.** Every task gets an independent Claude review (step 6a, an agent that has not seen the authoring work, on its own worktree) as its review gate before the owner merges. ~~Codex reviews once per phase: one full review of S1 now, one full review of S2 at the end of S2.~~ (Replaced by DR-061, 2026-12-09: the review of a whole stage is done by a separate independent Claude agent, review only; the S1 stage review by Codex stands as history.) The author still gives the owner complete, paste-ready prompts. An AI review never approves (V.4); the owner merges.
  - **Author self-check before any review (mandatory).** Before handing a task to any reviewer the author records in the result report that:
    1. every requirement in the task packet was checked against its source text (quote the clause or decision ID); a requirement that cannot be met is put to the owner as a question before the review, never listed as a "gap" or deferred by a scope note;
    2. every claim and every NEW item in the result report was checked line by line against the code and tests;
    3. every test goes through the real public path (service, database, API), not a helper called by hand; a fix is proved by a test that fails without it;
    4. owner decisions (GA…GF items, OD-…, N-…) are applied word for word;
    5. each defect class found is swept across the codebase, and the sweep is reported.
- ~~Owner decision of 2026-12-06 (question card in the Claude session, after the S1-R merge) — **stage-end Codex review loop:**~~
  ~~when the once-per-stage Codex review finds defects, the author fixes them on a fix branch (`task/<stage>-CX`) with the~~
  ~~self-check, an independent Claude agent checks the fixes (step 6a), the owner merges, then Codex re-checks only the~~
  ~~fixed findings. At most 3 rounds, then the owner decides. The checkpoint passes when Codex accepts or the owner decides.~~
  (Replaced by the next item.)
- Owner decision of 2026-12-09 (chat instruction; **DR-061**, APPROVED) — **stage reviews by an independent Claude agent:**
  from S2 on, the review of a whole stage is done by a separate independent Claude agent (review only, no memory of the
  authoring), not by Codex. Per-task reviews stay as they are (independent Claude agent until ACCEPT). The stage-review
  loop is unchanged in form: findings → fix branch → author self-check → owner merge → the stage
  reviewer re-checks the fixed findings; at most 3 rounds, then the owner decides. Findings are numbered
  `PR-S2ST-nnn`. The S1 stage review by Codex (accepted, PR #17) stands as history. The
  checkpoint passes when the stage reviewer accepts or the owner decides.

## Process from S4 (DR-074, owner decisions of 2026-12-10)

This section governs every task from S4 on. Where it differs from the lifecycle table above, this section wins.

**Who does what.** Agent definitions in `.claude/agents/`: `stage-planner` (Fable) writes the stage plan and the task
briefs; `builder` (Opus) builds one task; `task-reviewer` (Opus) reviews one task independently and reads only the
task's change set plus the files the changes touch; `stage-reviewer` (Fable) reviews the whole stage (DR-061). The lead
chat runs on Opus. One new chat per task, started from the handoff and ended when the task is handed over; the
dashboard is refreshed only when a task finishes.

**Lifecycle of one S4+ task.**

| Step | Who | Action | Record |
|---|---|---|---|
| 1 | stage-planner | Writes the task brief, with known bug types (one shared test each) and the owner-decision questions | `tasks/<ID>/TASK_BRIEF.md` (`templates/TASK_BRIEF_TEMPLATE.md`) |
| 2 | Lead → owner | **Asks every owner decision of the brief on one question card before the task is built** (plain words, options with the recommended one first, impact of each) | answers in `tasks/<ID>/DECISIONS.md` and the brief |
| 3 | builder | Writes each known bug type's shared test first (it fails or skips), then builds | commits on `task/<ID>` |
| 4 | builder | **Pre-hand-over checks**: author self-check items 1–5 above; the probe types below that apply; the planted-bug check; the full suite once | `RESULT_rN.md` §"Pre-hand-over checks" |
| 5 | task-reviewer | Independent review: validation runs, shared tests with their bug types planted, own probes, own planted defects (≥ 10), three author entries re-run | `REVIEW_claude_<ID>_rN.md` (`templates/REVIEW_TEMPLATE.md`) |
| 6 | builder | Answers and fixes every finding; steps 4–5 repeat until ACCEPT (at most 3 rounds, then the owner decides) | `RESPONSE_rN.md` |
| 7 | Owner | Answers any N-xx rows (card), merges ("Create a merge commit") | `DECISIONS.md`, merge commit |
| 8 | Lead | Dashboard refresh once, handoff update, chat ends | — |

**Probe types** (used by the builder before hand-over and by both reviewers). Each probe goes through the real public
path (HTTP API, service, database) and its real output is quoted.

| Probe | What it does |
|---|---|
| P1 Missing or UNKNOWN input | Remove, blank or set UNKNOWN each input the change reads; expect UNKNOWN / INCOMPLETE with the reason, never a default or a pass |
| P2 Out of range / invalid | Values at, just outside and far outside validity ranges, NaN, wrong units, wrong types; expect the stated refusal or OUT_OF_MODEL_RANGE, never extrapolation |
| P3 Change after the fact | Change an input, component, topology version or operating point after a run; expect the right results stale (and only those), and a new run to agree |
| P4 Freeze and replay | Freeze, replay, then tamper the stored data (superuser, as the existing replay tests do); expect REPRODUCED or the stated NOT_REPRODUCED / integrity failure |
| P5 Old data and upgrade | Data built with `main` before the task, upgraded with the task's migration and code; expect old designs and runs to read and replay unchanged |
| P6 Boundaries of the API | Wrong tenant, wrong state (frozen, in review), repeated request, missing If-Match / Idempotency-Key, duplicate names; expect the documented error code |
| P7 Hand re-derivation | Recompute one result of the change by hand or with an independent script from the source formula; expect agreement within the stated tolerance |
| P8 Cross-feature seam | Use the change together with the neighbouring features it touches (envelopes, selection, solver groups, impact, lockfile); expect the combined behaviour the sources state |

**Planted-bug check.** A planted defect is a single-line change in a fresh copy of the branch
(`git archive HEAD | tar -x -C /tmp/plant-<n>`), run against the named tests. The builder plants at least one per known
bug type and five more in the changed code; the task reviewer at least ten of its own; the stage reviewer at least
twenty across features. Results are tabled KILLED / SURVIVED with the first failing test. A surviving defect that a test
should catch gets a test (builder) or a finding (reviewer).

## Running tests (DR-087, owner answers OPS-CI-FAST Q1–Q3 a, 2026-12-13)

**Records list** (`tools/ci/change_scope.sh`): files under `tasks/`, `docs/` or `tools/dashboard/`, and any `*.md`
(so `*.svg` drawings under `tasks/` and `docs/` too). Everything else is code.

| Commit or pull request | Local check before the commit | CI on the pull request |
|---|---|---|
| Touches anything outside the records list | The full suite: `pytest -q`, or in parallel `bash tools/ci/run_tests.sh [workers]` | `ci / test`: ruff, openapi check, `bash tools/ci/run_tests.sh auto`, the GD-01 spike; `ci / ui`; `ci / stack` |
| Records only | `pytest -q tests/contracts tests/golden` and `python3 tools/dashboard/status.py <tmp-dir>` (about 5 s); the commit message says so | `ci / test`: ruff, openapi check, the same two commands; `ui`, `stack` and the GD-01 spike are skipped |
| Push to `main` | — | everything |

**Parallel runs.** `tools/ci/run_tests.sh [workers]` runs every test not marked `serial` with pytest-xdist (`-n`,
default `auto`; each worker gets its own fresh database, and every change the tests make to the cluster-wide roles —
`alembic upgrade head`, the `peep_app` login — runs under one PostgreSQL advisory lock, `cluster_role_lock` in
`tests/db/conftest.py`), then the tests marked `serial` in a session of their own.
A new test that changes cluster-wide state (roles, logins, cluster settings) takes that lock, or is marked `serial`
when it must not overlap other tests at all (for example a role made unsafe for a moment), as is a test that depends on
the order of the tests before it; a serial test selected inside an xdist worker stops the run with a usage error, so plain
`pytest -n …` over the database tests needs `-m "not serial"` and a second `-m serial` run. The two summary lines
together are the suite's count; they must equal a serial `pytest -q`.

**Time limits (DR-088, OPS-CI-TIMEOUT Q1–Q3 a, 2026-12-14).** Every test fails after 300 s (setup, call and
teardown together; `pytest-timeout`, `timeout` in `pyproject.toml`) with the stack of every thread, and the run goes on.
A test that truly needs longer carries `@pytest.mark.timeout(seconds)`. Every CI job has `timeout-minutes` (scope 5,
test 45, ui 20, stack 30); a new job needs one too. `run_tests.sh` prints the 20 slowest tests of each part. On a shared machine use `nice` and a worker
count that leaves room for others (`-n 2` on 4 CPUs).

## Model routing and fast reviews (owner, 18 Dec 2026)

Each work package in `tools/dashboard/plan.json` carries `risk`, `build_model` and `review_model`.

| Risk | Typical work | Builder | Task reviewer |
|---|---|---|---|
| low | loaders, catalogues, CRUD, exports, benchmarks, records | `builder-light` (Sonnet) | `task-reviewer-light` (Sonnet) |
| medium | BOM, V&V workflow, release service, security hardening | `builder-light` (Sonnet) | `task-reviewer` (Opus) |
| high | calculation kernels, solvers, migrations, 3-way sync, compliance gates | `builder` (Opus) | `task-reviewer` (Opus) |
| stage | stage review at each stage end | — | `stage-reviewer` (Fable; Opus if Fable is at its limit) |

- Stage planning S5–S9: one `stage-planner` pass on Opus (model override), briefs for all four streams.
- One review round; a second only after a MAJOR or CRITICAL finding. MINOR findings are fixed and listed in the PR.
- `tasks/LESSONS.md`: builders self-check it before hand-over; reviewers check it first and add new defect types.
- Records go in the task's own PR. Dashboard: `tools/dashboard/REFRESH.md` (in each task PR + daily refresh on Haiku).
- Parallel streams A–D each run in their own chat and worktree/branch into the stage integration branch.
