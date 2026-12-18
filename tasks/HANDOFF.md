# PEEP handoff — start a new chat from here

Last updated: 2026-12-19 ~01:30 IST. S6-INTEG, S6-BOM (stage 6) and S7-CAT (stage 7) are merged into their stage
branches; S6-SCH is in its pull request #112. Start at section 0-now. Paste this file's link into a new chat and say
"continue from the handoff".

## 0-now. State at 2026-12-19 ~01:30 IST: day-0 packages done; next = S6-SCH merge, then the next wave

### A. Where everything is
| What | State |
|---|---|
| `main` | PR #108 merged (plan S5-S9, 18 briefs, owner answers A-66…A-86, LEGACY_MAP plan names). Records PR #113 (`task/PLAN-S5-S9-RECORDS-1`: answers A-87…A-96, LESSONS LS-23…25, plan.json, this handoff) waits for the owner's merge |
| `dev/S6` | PR #110 S6-INTEG (migration 0032) and PR #111 S6-BOM (0038, 0039) merged. PR #112 S6-SCH (0041, 0042, rechained onto 0039; merges S6-BOM in) waits for CI + owner merge |
| `dev/S7` | PR #109 S7-CAT (migration 0045 on 0031) merged. **dev/S7 does not contain dev/S6 yet**: before S7-BUILD/S7-ALLOC, merge `dev/S6` forward into `dev/S7` (forward only, STAGE_PLAN §5) and rechain 0045 onto the S6 head (0042) + update `tests/contracts/test_migration_heads.py` |
| `dev/S5` | not created yet (needed for S5-REPLAY): create from `main` |
| Dashboard | https://claude.ai/artifact/VFLfcZ4Kb7UVQu3Aw6zmYn — refreshed 19 Dec ~01:30 (tools/dashboard/REFRESH.md). `ops/dashboard-board` branch was deleted after #108: plan.json changes now go through a records PR into `main` |

Reviews (all independent agents, `.claude/agents/`), verdicts in `tasks/<ID>/REV-<ID>-R<n>.md` on each task branch:
S7-CAT R1 REWORK → R2 ACCEPT_WITH_OBSERVATIONS; S6-INTEG R1 REWORK → R2 ACCEPT; S6-BOM R1, R2 REWORK → R3 ACCEPT;
S6-SCH R1, R2 REWORK → R3 ACCEPT. MINOR findings of the last round fixed by the builder and listed in each PR.

### B. Owner answers of this session (all in `tasks/PLAN-S5-S9/OWNER_CARD.md`; next free A-97)
A-74 keep plan task names; A-75 KiCad ERC uploaded from the owner PC; A-76 S7-CAT page built in the task; A-77 MCU
J.2 entities in the package JSON; A-78 superseded by A-84; A-79 waivers no end date; A-80 plan names are IDs
(LEGACY_MAP kind plan_task); A-81 N.6 job-state names; A-82 cancel before RUNNING allowed; A-83 extra integ routes +
python-multipart kept; A-84 Mode B alternate approved by an APPROVER who did not add it; A-85 Mode B waivers by
APPROVER; A-86 main-part change → alternates UNAPPROVED; A-87 XG-1 warns at WORKING, blocks at RELEASE (PROTOTYPE
freeze class open, OI-261); A-88 every power topology net realised once an electrical design exists; A-89 BOM CSV with
UTF-8 BOM; A-90 BLOCKED tool job final; A-91 copied approvals meet the child's mode rule; A-92 APPROVER alone approves an
alternate; A-93 "/" allowed in net names; A-94 separate task OPS-STRICT-TEXT; A-95 approver role judged at copy time;
A-96 SC-03 UNKNOWN for nets without a power domain.
Still open on the card (ask before the package starts, as selectable options, recommended first): A-1 (S5-MIG), A-3
(S5-BENCH), A-4 (S9-CC), B-1 + B-2 (S5-OPS), B-4 (S8-PCB), B-5 (S9-REL), C-3 (S7-ALLOC), D-2 (S8-SIM), D-3 (S9-AI).

### C. Next steps, in order (owner rule: finish current tasks first; ask before every push/PR)
1. Owner merges PR #112 (S6-SCH) into `dev/S6` and the records PR #113 into `main`.
2. Lead follow-up on `dev/S6` (small records commit/PR): owner answer A-90 is dated 2026-12-19 in
   `tasks/S6-INTEG/{DECISIONS,RESULT_r2}.md`, ADR-096 and RC-211 — correct to 2026-12-18 (wrong date in the lead's
   message to the builder). Not done in this session.
3. OPS-STRICT-TEXT (A-94, ~0.2 d, builder-light): shared request base `Strict` (`src/peep/api/models.py`) refuses NUL /
   unpaired surrogates and over-deep bodies with a catalogued 422 for every module (S6-SCH's iterative `SchIn` check in
   `models_schematic.py` is the model), plus one sweep test; path/query parameters too (LS-25). Branch from `dev/S6`.
4. Next wave (no open card question for these four): A S5-REPLAY (create `dev/S5`), B S6-BOMSCH (needs S6-SCH merged),
   C S6-KICAD (needs S6-SCH + S6-INTEG; ERC/KiCad files through `integration.ports.parse_sandboxed`; move the ERC parser
   into an S6-INTEG operation `kicad.erc_report` with a memory limit, S6-SCH N-22), D S7-BUILD (after the forward merge
   dev/S6 → dev/S7). Model routing and reserved ID/migration ranges: STAGE_PLAN.md §2, §7; `tasks/README.md`.
5. Real-world inputs due (pending list on the dashboard): MCU datasheets + errata and simulation tool choice 22 Dec;
   KiCad reference project 23 Dec; Fable free again 21 Dec 20:30 IST for the stage reviews.

### D. How this session ran it (repeat it)
- Coordinator chat in the cloud; one worktree per package under `/home/claude/wt/<ID>` (`git worktree add -b task/<ID>
  /home/claude/wt/<ID> dev/S<n>`), `git config core.hooksPath .githooks` in each.
- Builder prompts: a shared rules file (environment, owned paths, owner answers, "never push", report format) + the
  package specifics; agents `builder` (Opus) / `builder-light` (Sonnet) by risk; reviewers `task-reviewer` (Opus) /
  `task-reviewer-light` (Sonnet) with a shared review-rules file; fix rounds go back to the same builder (SendMessage).
- Every owner decision raised by a review is asked with AskUserQuestion (recommended first) and written to the owner card.
- Merge order inside a stage: the lead merges the previously merged package's branch into the next one, keeps both sides
  of shared files (error_codes.json by entry, registers rebuilt, openapi regenerated), rechains `down_revision`, updates
  the migration-head test, runs both packages' DB tests, then pushes and opens the PR.

### E. Known traps (new this session)
- Cloud test setup: `/usr/lib/postgresql/16/bin` cluster in `/home/claude/pg` (start with `pg_ctl -D /home/claude/pg
  start` as user postgres; password `postgres`), `PEEP_TEST_DSN=postgresql://postgres:postgres@localhost:5432/postgres`,
  `PYTHONPATH=<worktree>/src:<worktree>` (the editable install points at `/home/claude/peep-platform/src`; `:<worktree>`
  lets `tests.api` import), ruff 0.17.8 (`/root/.local/bin/ruff` was older; symlinked). 2 CPU cores: builders run only
  their own tests; CI runs the full suite.
- `tests/contracts/test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` fails only
  in the cloud clone (reads plan.json from the checkout's default ref); green in CI. Not a regression.
- Two shared tests broke PR #109's CI and every builder must run them: the 404 sweep in `tests/db/test_s2st_api.py`
  (add new path-param names; required query params) and the PH-05 upgrade test (now reads the alembic head) — LS-25.
- A DB test "passed" without `PEEP_TEST_DSN` was only skipped (S6-BOM R1).
- Builders wrote shared tests after the code in all four packages (process deviation, accepted because planted defects
  were killed); insist on tests-first in the next wave.

## 0-prev-day0. State at 2026-12-18 ~21:15 IST: four day-0 streams building (coordinator chat, cloud)

- PR #106 and #107 are merged into `ops/dashboard-board`; **`ops/dashboard-board` is not yet in `main`** (PR to main
  waits for the owner's approval). Stage branches `dev/S6` and `dev/S7` pushed at `3278c2f` (= `ops/dashboard-board`).
- Owner answers 18 Dec ~21:10 IST: A-74 (G-5) keep plan task names; A-75 (C-2) KiCad files read by PEEP, ERC uploaded
  from the owner's PC. Still open: A-1, A-3, A-4, B-1, B-2, B-4, B-5, C-3, D-2, D-3. Next free answer A-76.
- Building now (background builders, cloud worktrees `/home/claude/wt/<ID>`, not pushed): `task/S6-INTEG` (A, builder
  Opus), `task/S6-BOM` (B, builder-light Sonnet), `task/S6-SCH` (C, builder Opus), `task/S7-CAT` (D, builder-light
  Sonnet). Then one independent review each: task-reviewer (Opus) for INTEG, BOM, SCH; task-reviewer-light (Sonnet) for
  CAT. PRs: S6 tasks into `dev/S6`, S7-CAT into `dev/S7`; migrations rechained by the lead at merge time.
- Lead follow-ups: (1) after PR #110 merges, correct the date of owner answer A-90 from 2026-12-19 to 2026-12-18 in
  `tasks/S6-INTEG/{DECISIONS,RESULT_r2}.md`, ADR-096 and RC-211 (lead's message to the builder carried a wrong date);
  (2) OPS-STRICT-TEXT (A-94) after the S6 PRs; (3) LESSONS LS-23 (untrusted content under limits incl. error path;
  approvals name what they approve and lapse; LS-12 covers read routes) from the S6 reviews.
- Cloud test setup: local PostgreSQL 16 (`PEEP_TEST_DSN=postgresql://postgres:postgres@localhost:5432/postgres`),
  `PYTHONPATH=<worktree>/src`, ruff 0.17.8.

## 0-prev-start. State at 2026-12-18 ~19:50 IST: S5-S9 planned; start the four streams in a NEW coordinator chat

- **PR #106** (`ops/dashboard-board` → main): lean dashboard, model routing, `tasks/LESSONS.md`, answers A-65.
  **PR #107** (`task/PLAN-S5-S9` → `ops/dashboard-board`, stacked): `tasks/PLAN-S5-S9/` STAGE_PLAN.md, 18 briefs,
  OWNER_CARD.md with day-0 answers A-66…A-73 (all recommended). Owner merges #106, deletes its branch (so #107 retargets
  to main), then merges #107. Builders may start from `task/PLAN-S5-S9` before the merges.
- Owner answers 18 Dec: 4 parallel streams; carry-overs → backlog after S9; briefs replace 20-field specs; one read-only
  page per module; reference product = 2-level inverter on FIXTURE data (stages close CONDITIONAL); tool gateway on
  this PC only; DR-023 (CSV only), DR-021/022/024/025 APPROVED; MCU families STM32G4 + TI C2000 F28003x.
- Still open (ask as selectable options, recommended first, before each package starts): G-5, A-1, A-3, A-4, B-1, B-2,
  B-4, B-5, C-2, C-3, D-2, D-3. Next free answer A-74. Reserved ID ranges per stream: STAGE_PLAN.md.
- **How to run (coordinator chat):** create `dev/S6` (and `dev/S5` for stream A's S5 items) from main/plan branch;
  launch four background agents in separate git worktrees, one per stream, each with its brief: day 0 = S6-INTEG (A),
  S6-BOM (B), S6-SCH (C), S7-CAT (D). Builder agent by risk (`tasks/README.md` "Model routing"): high → `builder`
  (Opus), low/medium → `builder-light` (Sonnet); then an independent reviewer by risk (`task-reviewer` Opus /
  `task-reviewer-light` Sonnet), one round unless MAJOR/CRITICAL. Each task PR carries its records and the dashboard
  refresh (`tools/dashboard/REFRESH.md`). Owner approves pushes/PRs; owner merges.
- Real-world inputs due: WP3/WP13 export, MCU datasheets + errata, simulation tool choice (22 Dec); KiCad reference
  project (23 Dec); creepage values, AI data boundary (26 Dec); calibration/measurements, HIL or deferral (27 Dec);
  real product revision (30 Dec).
- Daily dashboard refresh 18:31 IST on Haiku (scheduled task "PEEP dashboard daily refresh").

## 0-prev-plan. State at 2026-12-18 ~18:40 IST: PH-05 fully on main; dashboard rebuilt; S5-S9 plan proposed

- PR #105 merged 18:13 IST (main `d8f97cd`). Nothing open.
- Dashboard rebuilt as a lean board (branch `ops/dashboard-board`, PR to open on owner approval): tabs Now /
  Roadmap and dependencies / Tasks, branches and reviews. Data `work` (from GitHub PRs, never typed), `plan` and
  `pending` (from `tools/dashboard/plan.json`). Refresh steps: `tools/dashboard/REFRESH.md`. Daily scheduled refresh
  18:31 IST (scheduled task "PEEP dashboard daily refresh"). Old 7-dataset `status.py` kept for history only.
- Remaining work S5-S9 estimated at ~34 working days (S4 pace); finish 25 Jan with 1 builder chat, 14 Jan with 2,
  3 Jan with 4 parallel streams (A hardening, B BOM/release, C schematic/allocation/PCB, D MCU/sim/V&V/AI), 31 Dec if
  stage planning runs on Opus before the Fable limit resets (21 Dec 20:30 IST).
- Open for the owner: plan on Fable (22 Dec) or Opus (now); N-01 retry numbers; drop OPS-002-CLOUD-RADAR (proposed);
  OD-05; real-world inputs (KiCad reference schematic, MCU datasheets, calibration/measurement data, HIL board).
- Owner answers 18 Dec 19:20 IST (card): **4 parallel chats**; **N-01 retry numbers APPROVED as built (A-65)**;
  **OPS-002-CLOUD-RADAR dropped**; push this branch, open its PR, start S5-S9 planning on Opus. Next free answer: A-66.
- Next: owner answers → `PLAN-S5-S9` (one stage-planner pass for S5-S9, briefs per stream) → parallel streams.

## 0-prev-fix2. State at 2026-12-18 ~19:00 IST: PH-05-STAGE-R2-FIX1 ready for its pull request into `main`

- Branch `task/PH-05-STAGE-R2-FIX1` (from `main` `0725bd3`), folder `tasks/PH-05-STAGE-R2-FIX1/` (TASK_BRIEF, RESULT_r1,
  RESPONSE_r1, REVIEW r1 REWORK_REQUIRED → r2 ACCEPT_WITH_OBSERVATIONS → r3 ACCEPT_WITH_OBSERVATIONS, STATUS).
  Tests only and records; no product code, no migration. Closes stage review R2 FND-018 … FND-023 (FND-024 observation).
- Also: late independent review of `PH-05-TESTGAP` (`tasks/PH-05-TESTGAP/REVIEW_claude_PH-05-TESTGAP_r1.md`,
  ACCEPT_WITH_OBSERVATIONS) and its response; owner answer **A-63 "Add now"**: `test_tc_plt_579_…` (copy check of a
  trace link: type, time, writer).
- Owner answers recorded: A-60 (Q-1 a), A-61 (Q-2 a), A-62 (Q-3 a), A-63 (TESTGAP 001). Register OI-224 (N-09).
- Owner 2026-12-18: open the PR (approved); review r2 008 handling confirmed (A-64).
- Next free IDs: migration 0032, OI-225, RC-209, ADR-096, owner answer A-65.
- Next: owner approves opening the PR → CI (full suite) → owner merges into `main` → refresh dashboard → then tooling
  task `OPS-002-CLOUD-RADAR` (section 0-prev-stage-r1) in a new chat.
- Cloud workspace notes as in 0-prev-fix-merged; PostgreSQL throwaway cluster at `/tmp/pg` port 5544.

## 0-prev-r2. State at 2026-12-18 ~15:00 IST: stage review R2 = PASS with Minors; owner answered Q-1 … Q-3

**Start here (new cloud session).** Work from `fuelboxgpt/peep-platform`, branch `dev/PH-05` (head `1694618` or later).
Cloud notes as in section 0-prev-fix-merged below.

- Stage review R2 (independent `stage-reviewer`, Fable 5.2, worktree at `1694618`): R1 findings 14 CLOSED, 2 CLOSED by
  owner decision (FND-004, FND-010), 1 PARTLY (FND-013 a: no review file in `tasks/PH-05-TESTGAP/`). Browser tests
  `8 passed` against two real API processes; upgrade from `main` with real data verifies and replays; 49 planted
  defects, 42 KILLED, 7 SURVIVED (built code right in every case; test gaps FND-019 … FND-021). Full suite not run to
  the end in the cloud (two cores); rests on CI of PR #101.
- New Minors: FND-018 (A-53 wording: built = writer of an ASIL **change**; record says "tag writer"), FND-019 … FND-021
  (missing tests), FND-022 (stale PROPOSED words, N-09 in no register row, 0031 head comment, answers after A-59 only
  in the fix round's DECISIONS.md, FIX1 STATUS.md), FND-023 (ten fix-round N-rows still PROPOSED), FND-024 (one vitest
  failure under load, not reproduced).
- The reviewer agent hit the Fable usage limit (resets 2026-12-21 20:30 IST) after writing the whole file; the file was
  checked complete (sections 1 … 10) by the coordinator. Fable stage reviews are not possible before that time.

Owner card (plain words in the review file, section 9):
- Q-1 (FND-018): only an **ASIL change** makes the tag writer an author (recommended (a), records only) — or every tag
  write (b: migration 0032 + service + tests).
- Q-2 (FND-023): approve the fix round's remaining author decisions N-02, N-05 … N-08, N-10 … N-14 and
  WP-05-001-CORE-FIX1 N-06 as built (recommended (a)).
- Q-3: merge `dev/PH-05` → `main` now and do the Minors as one small follow-up task `PH-05-STAGE-R2-FIX1`
  (recommended (a)), or that task first, then merge (b).

**Owner answers 2026-12-18 (cloud chat, card options):** Q-1 **(a)** only an ASIL change makes the tag writer an
author (as built; correct ADR-092 and row A-53 wording); Q-2 **(a)** approve as built N-02, N-05, N-06, N-07, N-08,
N-10, N-11, N-12, N-13, N-14 of `tasks/PH-05-STAGE-R1-FIX1/DECISIONS.md` and WP-05-001-CORE-FIX1 N-06 (set APPROVED in
the follow-up task); Q-3 **(a)** merge `dev/PH-05` → `main` now, Minors as one follow-up task. These go into
`OWNER-ANSWERS-R1.md` (e.g. as A-60 … A-62) in `PH-05-STAGE-R2-FIX1`. Owner also approved pushing and merging PR #102.

Next steps, in order:
1. Q-3 (a): open the pull request `dev/PH-05` → `main` (owner approves opening; **the owner merges it**). Then
   `PH-05-STAGE-R2-FIX1` (tests for FND-019 … FND-021, records FND-022, FND-023 statuses, Q-1 answer; plus 0032 if
   Q-1 (b)) with a task review; no third stage-review round needed.
   Q-3 (b): `PH-05-STAGE-R2-FIX1` on `dev/PH-05` first, then the `main` pull request.
2. Then tooling task `OPS-002-CLOUD-RADAR` (section 0-prev-stage-r1).

## 0-prev-fix-merged. State at 2026-12-18 ~05:15 IST: stage fix round merged; stage review R2 NOT started

**Start here (new cloud session).** Work from `fuelboxgpt/peep-platform`, branch `dev/PH-05` (head `1694618` or later).
Cloud working rule and test policy: section 0-prev-stage-r1 below (push at step boundaries, `STATUS.md`, one pull
request per task, full suite only in CI). Cloud workspace notes: clone shallow (`--depth`); make a venv and
`pip install -e '.[dev]'`; PostgreSQL 16 binaries in `/usr/lib/postgresql/16/bin` (throwaway cluster); Docker Hub is
blocked, so the container `stack` job runs only in CI; Node and Chrome work for vitest and Playwright against local
API processes (see `tasks/PH-05-STAGE-R1-FIX1/RESULT_r2.md` for the two-process e2e start). `gh` works through the REST
API only (`gh api repos/...`), not GraphQL (`gh pr view` fails).

Next steps, in order:
1. **Stage review R2** (`tasks/PH-05/STAGE-REVIEW-R2.md`): a fresh `stage-reviewer` agent on `dev/PH-05`, checking that
   R1's findings FND-001 … FND-017 are closed and the whole stage still holds. Owner rule for this phase: one fix round
   and one review; any further round is put to the owner as a decision.
2. If PASS (or PASS with Minors): open the pull request `dev/PH-05` → `main`. **The owner merges it.**
3. Then tooling task `OPS-002-CLOUD-RADAR` (section 0-prev-stage-r1; owner chose: after the fix round).

### What happened on 2026-12-18 (cloud session)

- Owner answers: **A-52 = build the browser test** (recorded in `tasks/PH-05/OWNER-ANSWERS-R1.md`); fix round before
  OPS-002. All further answers are in `tasks/PH-05-STAGE-R1-FIX1/DECISIONS.md` ("Owner answers" sections): N-01
  (second app container on CI only for the two-person e2e), N-03, N-04, N-09 (iso26262 `source_ref` fixed in the next
  package version), N-15 (`counts_now`), N-16 (`needed_for_release`), N-17 ("would not count for a Mode B release
  check" wording) — all APPROVED; review r2 PR-006 recorded as known limit **OI-223** (drafts copied before 0031 do not
  carry the parent's ASIL-change authorship; PH-05 test databases only).
- Built (`tasks/PH-05-STAGE-R1-FIX1/`, RESULT_r1 … r3): `ui/e2e/ph05.spec.ts` (Mode A, Mode B with a second FIXTURE
  person, SEooC); migration **0031** (ASIL writer is an author, `ASIL_CHANGED`; backfill skips REJECTED designs;
  `auth_mode` recorded once); Mode B gate blocks on all 14 untracked kinds (A-54); additive API fields
  `independent_now`, `counts_now`, `needed_for_release` sharing one rule with the release check, and UI marks;
  `asil_basis` null while UNKNOWN; install command and guide fixes. Register rows OI-219 … OI-223, RC-205 … RC-208.
- Independent task reviews: r1 REWORK (0031 backfill on REJECTED) → r2 ACCEPT_WITH_OBSERVATIONS → r3 (focused)
  ACCEPT_WITH_OBSERVATIONS; files `REVIEW_claude_PH-05-STAGE-R1-FIX1_r{1,2,3}.md`. Commit `e01eaeb` ("wip N-17") lacks
  its tests line (review r3 PR-012; history not rewritten).
- Owner's dev database: after `docker compose up -d --build` it migrates to `0031`.
- Next free IDs: migration 0032, OI-224, RC-209, ADR-096.
- Lesson: a server restart of the cloud session stops background agents; reviewers should write their file as soon as
  their validation runs are done.

## 0-prev-stage-r1. State at 2026-12-17 night: stage review R1 = REWORK, owner answered all but Q-1; fix round NOT started

**Start here (new session, cloud).** The owner continues in a new cloud chat, not on the Windows PC: "I want
everything to on cloud not locally." Work from the GitHub repository `fuelboxgpt/peep-platform`, branch `dev/PH-05`.
Run no test suite on the owner's PC; the full suite runs in CI on each pull request (about 10–25 minutes). In the
cloud, run ruff and the task's own test files only.

First steps of the new session, in order:
1. If the records PR `task/PH-05-RECORDS-7` → `dev/PH-05` is still open and its CI is green, merge it.
2. Ask the owner **Q-1 again** (A-52, not answered): build the PH-05 browser (e2e) test against the real server before
   PH-05 goes to `main` (recommended), or waive it with a register row?
3. Record A-53 … A-59 in the registers (`docs/architecture/registers/register_data.py`, then `build_registers.py`) and
   set UI N-03, N-04, N-06, N-07 and FIX1 N-01 … N-05 to APPROVED (owner, 2026-12-17, A-57) in
   `tasks/WP-05-003-UI/DECISIONS.md` and `tasks/WP-05-001-CORE-FIX1/DECISIONS.md`. Can go in the fix task's records.
4. Build the fix round `PH-05-STAGE-R1-FIX1` (branch `task/PH-05-STAGE-R1-FIX1`, folder
   `tasks/PH-05-STAGE-R1-FIX1/`, ADR-094 rule A) with the scope below; independent task review; merge on green CI.
5. Stage review round 2 (`tasks/PH-05/STAGE-REVIEW-R2.md`), a fresh reviewer, on `dev/PH-05` after the fix merges.
   Owner rule for this phase: one fix round and one review; any further round is put to the owner as a decision.
6. If PASS (or PASS with Minors): open the pull request `dev/PH-05` → `main`. **The owner merges it.**

### Working rule for cloud sessions (owner, 2026-12-17, in chat)

So the owner can follow cloud work on the Control Tower without extra CI runs:

1. Push the task branch `task/<ID>` at each **step boundary** (built, tests pass, review written), not on a timer.
   CI runs only on pull requests and on `main` (`.github/workflows/ci.yml`), so these pushes start no CI run.
2. Keep `tasks/<ID>/STATUS.md` (5–10 lines: current step, last update in IST, tests run, blockers, next step) and
   update it **only in the commits of those pushes**, never as commits of its own.
3. Open the pull request **once**, when the task is ready for review or merge; CI then runs once on the finished work.
   No draft pull requests at the start (each push to an open pull request costs a CI run of 10–25 minutes).

The owner's PC runs `git fetch` every 30 minutes (Windows scheduled task "PEEP git fetch"), which brings every pushed
branch in as `origin/task/<ID>`. The Control Tower does not show those branches yet; see `OPS-002-CLOUD-RADAR`.

### Tooling task `OPS-002-CLOUD-RADAR` (owner, 2026-12-17: do it; ADR-093 stream, cut from and merged into `main`)

Recommended as the first task of the cloud session, before or alongside `PH-05-STAGE-R1-FIX1` (no shared files).
Make the Control Tower (`tools/orchestrator/`) fit cloud work:

| Keep | Change | Drop or hide |
|---|---|---|
| Records from the integration branch (task list, roadmap, reviews, registers, recorded plan); Human Gate sign-offs | Live radar reads remote task branches `origin/task/*` with a commit in the last N hours: last commit time and message, and their `STATUS.md`; open pull requests and their CI checks through `gh` (one call per refresh) | Local-session parts (transcript tokens, uncommitted worktree changes): empty while work runs in the cloud; keep as an optional section for local work |

Rules of the page stay: read-only, never fetch / commit / push / merge. Branch `task/OPS-002-CLOUD-RADAR`, folder
`tasks/OPS-002-CLOUD-RADAR/`, pull request into `main` (the owner merges `main` pull requests, ADR-093 §2). Token and
cost figures of cloud sessions are not readable from the PC; the owner reads them on the claude.ai usage page.

### What happened on 2026-12-17 evening (this session)

- Merged into `dev/PH-05`: PR #95 (records), PR #96 `PH-05-TESTGAP` (S12 / S18 tests; both planted defects now
  killed), PR #98 `PH-05-RECORDS-6` (A-41 … A-51, ADR-094 naming rule, ADR-095 install roles), PR #97
  `WP-05-001-CORE-FIX1` (head `52fc5d0`; `python -m peep.identity.install roles --roles ...`, migration 0030 with
  `role_change` type `INSTALL_ROLES`; task review R1 PASS with Minors, file
  `tasks/WP-05-001-CORE-FIX1/REV-WP-05-001-CORE-FIX1-R1.md`, carried in RECORDS-7).
- Hands-on testing: the owner's local stack was current; `python -m peep.knowledge.standards` published
  `iso26262@1.0.0` and `aspice@1.0.0` into the owner's dev database (so `GET /standards` is no longer empty there). The
  coordinator ran `python -m peep.identity.install administrator --account-kind PERSON` on the owner's dev database:
  the local account holds ADMINISTRATOR. That showed the single-user role gap fixed by FIX1. The coordinator could not
  sign in to the app (the sign-in needs the owner's install key) and handed the owner a click-through checklist; **no
  UI flow was seen by the coordinator.** The app runs on port **8080**; 8090 is the Control Tower.
- To get migration 0030 on the owner's dev database: `docker compose up -d --build`, then
  `docker exec peep-platform-app-1 python -m peep.identity.install roles --roles ADMINISTRATOR,AUTHOR,REVIEWER,APPROVER`.
  Mode B still cannot be switched on locally (`MODE_B_NEEDS_TWO_MEMBERS`; A-58: by design at PH-05 exit).
- Stage review R1 (`tasks/PH-05/STAGE-REVIEW-R1.md`, review branch content carried in RECORDS-7): **REWORK** —
  1 Blocker, 3 Major, 13 Minor. Held: migrations 0029/0030 forward-only, one head `0030`; upgrade from `main` with real
  data verifies and replays; Mode A golden vectors unchanged; no RELEASE freeze can pass today (P9 not built).
  Probes and 26 planted defects (20 killed, 6 survived); 12 further plants not run (owner stopped local runs).

### Fix round `PH-05-STAGE-R1-FIX1` — scope from the owner's answers (A-53 … A-59)

| Item | Finding | What to build |
|---|---|---|
| 1 | FND-001 Blocker (Q-1 **open**) | Only if the owner says build: a PH-05 e2e spec under `ui/e2e/` against the real server (CI job `stack`/`ui`); WP-05-003-UI N-05 then decided. Otherwise a waiver register row. |
| 2 | FND-002 Major (A-53) | The writer of an ASIL set / lowering (tag-change record) counts as an author of the item: cannot be the independent reviewer or the approver. Migration 0031 + service change + tests. One person may still hold reviewer, approver and safety-manager roles. |
| 3 | FND-003 Major (A-54) | Mode B gate: block release while any content of the 14 kinds without a change producer exists in the design (not only tagged items / link sources, `vmodel.py:160-180`). One condition + test. |
| 4 | FND-004 Major (A-55) | Not built now: register row (next phase); correct the `standards.py:12` docstring ("WT-1 calls it at freeze" is untrue). |
| 5 | FND-007 Minor (A-56) | Record `platform.user_account.auth_mode` once (trigger in migration 0031) + test. |
| 6 | FND-005 | UI reads `flagged_for_review` (A-32); assumptions card not hidden wrongly (`ui/src/api.ts:246`, `VModel.tsx:72`). |
| 7 | FND-006 | Test for the reachable A-26 check in `install_roles` (`rbac.py:194`; pre-0029 Mode B variant, TC-PLT-517 setup); correct FIX1 N-06 and ADR-095:50 rationale. |
| 8 | FND-008 | Clearer message when `roles` runs before `administrator` on a pre-0029 install, or one sentence in the install guide. |
| 9 | FND-009 | ADR-092 :220 and :231 stale after 0030. |
| 10 | FND-010 | `packages/standards/iso26262.v2018.json:188` cites `STAGE_PLAN.md:32` (now :34); package is hash-pinned — decide whether to republish or note. |
| 11 | FND-011 | `asil_basis` ASSIGNED while ASIL level UNKNOWN (`vmodel.py:101-106`). |
| 12 | FND-012 | Install guide line 94 (audit event) vs `install_administrator`. |
| 13 | FND-013 | Records: ADR-091 status text after A-13; install guide adds the `python -m peep.knowledge.standards` step; A-58 sentence in the install guide. |
| 14 | FND-014 … FND-017 | Tests for surviving planted defects M02, M03, M14, M18 (an `account_kind = 'AI'` account), M21, M23. |

### Lessons of this session (add to `tasks/PH-05/SESSION-REPORT-2026-12-17.md` §6 if wanted)

- Local agents ran their tests on the owner's PC (throwaway postgres containers): a stage review took ~1.5 h and
  slowed the PC. The owner now wants all work in the cloud.
- The shared venv `C:\PEEP\peep-platform\.venv` imports `peep` from the main checkout, not from a worktree: worktree
  tests need `PYTHONPATH=<worktree>/src`. (Irrelevant in the cloud, where the checkout is the code under test.)
- Check approved ADRs before offering an ID: A-42 clashed with ADR-093 and was withdrawn (A-51).

### Local leftovers on the owner's PC (only for a later local session)

- Worktree `C:\PEEP\worktrees\wt-stage-r1` (branch `task/PH-05-RECORDS-7`): remove after RECORDS-7 merges
  (`git worktree remove C:\PEEP\worktrees\wt-stage-r1`).
- Scratch files of this session (probe scripts, planted-defect results) in the session scratchpad; safe to delete.

## 0-prev-records6. State at 2026-12-17 ~18:30 IST: all PH-05 task PRs merged into `dev/PH-05` (head `ad41fa8`); stage review NOT done

- Merged into `dev/PH-05`: PR 85 WP-05-002 standards, PR 87 dashboard fix, PR 84 amendment A1 (ADR-092), PR 92 and 94
  records, PR 90 WP-05-001 core (3 review rounds, owner answers A-01..A-40 built), PR 83 WP-05-003 UI (fix round 3, owner
  chose "merge now" without a third review). Dashboard shows WT-1, WT-2, WT-3 at 100%.
- Stage review R1 was started and then STOPPED by the owner (no review file written). Owner order (A-49): it runs
  after `WP-05-001-CORE-FIX1` and `PH-05-TESTGAP` are merged into `dev/PH-05`. Then run `stage-reviewer` (fable) on
  `dev/PH-05`, round 1, in a fresh worktree; fix rounds if REWORK (IDs `PH-05-STAGE-R1-FIX<n>`, ADR-094); then the pull
  request `dev/PH-05` to `main` (owner merges).
- Update 2026-12-17 evening (PH-05-RECORDS-6). Owner answers A-41 … A-51 are in `tasks/PH-05/OWNER-ANSWERS-R1.md`:
  - D-12 (A-41): the S5 items stay PLANNED under S5; PH-05 is its own phase.
  - WT-4 ID (A-42 withdrawn, A-51): WT-4 = `OPS-001-DASHBOARD` (ADR-093).
  - Naming rule A (A-43): recorded as ADR-094.
  - The PROPOSED N-decisions of WP-05-001 and WP-05-003 (A-44): APPROVED as built.
  - The 14 content kinds without a change producer, and UI Q-3 / Q-4 (A-45, A-46): a next-phase work package
    (`OI-213`). PH-05 closes with Mode B release blocked (A-34).
  - S12 / S18 tests (A-47): `PH-05-TESTGAP`, merged (PR #96).
  - Single-user install roles (A-48, A-50; ADR-095, migration 0030): `WP-05-001-CORE-FIX1`, PR #97, in review.
- Still open: `GET /standards` is empty until `python -m peep.knowledge.standards` runs; two `test_ops_ci_timeout`
  cases fail only on the Windows box; builder choices N-01 … N-06 of `WP-05-001-CORE-FIX1` are PROPOSED.
- Full findings, decisions, time breakdown and lessons: `tasks/PH-05/SESSION-REPORT-2026-12-17.md`. Owner answers:
  `tasks/PH-05/OWNER-ANSWERS-R1.md`. Decisions list: `tasks/WP-05-001-CORE/DECISIONS.md`, `tasks/WP-05-003-UI/DECISIONS.md`.
- Local app: the dev stack (`peep-platform-app-1`, `peep-platform-db-1`) is the owner's; after `git pull` it needs a
  rebuild/restart to serve the new code (port 8090). Migration 0029 was amended in place by the fix rounds.
- Cleanup done 2026-12-17: all task/review worktrees removed (the main checkout is the only one); merged local
  branches deleted; the review scratch containers removed.
- Traps: CI shard 1 once timed out on `tests/db/test_ui01b_api.py::test_tenant_and_system_copies_are_listed_once_and_page_fully`
  (shared standards table); a re-run passed. Regenerate `PEEP_Registers.xlsx` with `build_registers.py` on any binary conflict.

## 0-prev-wave2. State at 2026-12-16 night — round-1 reviews done, owner answered, fixes and amendment A1 in flight

**Start here.** New chat: "Read `tasks/HANDOFF.md` section 0-now and continue." First step of that chat: merge the
handoff pull request (`task/PH-05-HANDOFF-2` → `dev/PH-05`) if its CI is green and it is still open. Then check each
open pull request below with `gh pr checks <n>` and work through part D.

The rules in force are ADR-091: the agent merges a task branch into `dev/PH-05` after an independent review passes
and CI is green; the owner merges `dev/PH-05` into `main`. The owner's answers to the round-1 reviews are
`tasks/PH-05/OWNER-ANSWERS-R1.md` (A-01 … A-16).

A session can start another session only on the owner's own words in that chat. Anything started on an automated
event shows up as a card for the owner to click.

### A. Work packages and open pull requests

| WP (was) | Branch / worktree | Round-1 review | Now | Next |
|---|---|---|---|---|
| `WP-05-001-CORE` (WT-1) | `task/WT-1-CORE`, `C:\PEEP\worktrees\wt-1`, local only | `tasks/WT-1/REV-WT-1-R1.md` (`ee6637c`): REWORK, 3 Blocker / 7 Major / 3 Minor | waiting on amendment A1 | after A1 merges: fix round 1 (opus) with A-01…A-06, move records to `tasks/WP-05-001-CORE/`, PR, review R2 |
| `WP-05-002-STANDARDS` (WT-2) | `task/WT-2-STANDARDS`, `wt-2`, **PR #85** | `…/REV-WP-05-002-R1.md`: REWORK, 0 / 3 / 8 | fix round 1 done (`RESPONSE_r1.md`), PR #85 CI running | review R2 (card `task_7a99d3a7`); merge first of the three |
| `WP-05-003-UI` (WT-3) | `task/WT-3-UI`, `wt-3`, **PR #83** | `…/REV-WT-3-R1.md`: REWORK, 0 / 3 / 7 | fix round 1 done; CI `ui` job green (vitest 151/151 on Node 22); full suite was still running | a second fix pass for A-02 / A-06 once A1 merges, then review R2; merge last (its end-to-end tests need WP-05-001) |
| Contract amendment A1 (ADR-092 expected) | `task/PH-05-CONTRACT-A1`, **PR #84** | — | drafted (A-01…A-06), CI running | independent review (card `task_b13aace9`), then merge; this unblocks WP-05-001 |
| Dashboard / Control Tower (WT-4) | merged (#76, #77); review in `tasks/WT-4-DASHBOARD/REV-WT-4-DASHBOARD-R1.md` (PR #80, merged) | REWORK, 0 / 2 / 6 | fix not started | fix round 1 (card `task_2e5bb9ce`, sonnet): review filing per A-08, then review R2 (opus) |

Merged today: #78 (handoff), #80 (dashboard review), #81 (ADR-091), #82 (owner answers).

### B. Known traps

- **Use `PYTHONPATH=src`** for every pytest run in a worktree. Without it, the shared `.venv` has an editable install
  of `C:\PEEP\peep-platform\src` and tests the main checkout's code.
- **Use `.venv\Scripts\python.exe`.** The default Python has no pytest. Regenerating the registers needs `openpyxl`;
  the ADR-091 session used `C:\Program Files\Python39\python`.
- **Two cases fail only on this computer:** `tests/contracts/test_ops_ci_timeout.py`
  (`test_a_hung_test_fails_with_a_traceback_instead_of_hanging`). CI passes them. The local `tests/contracts` plus
  `tests/golden` run takes about 19 minutes.
- **`git push` from a sub-session can be refused** by the permission check. The coordinating session pushes after the
  owner's yes. The owner said yes for WT-2 on 2026-12-16.
- **Records-only scope is wider than the brief assumed:** `register_data.py` is under `docs/`, so CI classes it as
  records-only and runs no full suite.
- **The Control Tower still mis-files worktree reviews** (dashboard FND-001 and FND-002) until its fix round merges.

### C. Owner answers of 2026-12-16 (chat), beyond A-01 … A-12

- **A-13:** ADR-091 states the six working rules and the test policy as the owner meant them. It is merged.
- **A-14:** the WT-2 push was approved.
- **A-15:** Opus and Fable rank as the **same tier** for "reviewer tier ≥ author tier". ADR-089's model rule still
  needs this line: a records task.
- **A-16:** the dashboard fix runs now, in parallel.

### D. Next steps, in order

1. Start or check the three cards: the WP-05-002 R2 review, the A1 review and the dashboard fix.
2. **A1:** review passes and CI is green → merge #84. Then start the WP-05-001-CORE fix round (opus), in `wt-1`. First
   merge `origin/dev/PH-05` into it. The brief is findings FND-001 to FND-013 of the R1 review plus A-01 to A-06.
3. **WP-05-002:** R2 passes and CI is green → merge #85 (first of the three).
4. **WP-05-001:** fix round 1, then PR, then review R2, then merge (second).
5. **WP-05-003:** fix pass for A-02 / A-06, then review R2. The R2 reviewer runs the planted-defect check through a
   draft PR (see `tasks/WP-05-003-UI/RESPONSE_r1.md` §3). Then merge (third).
6. **Dashboard:** fix round 1, then review R2, then merge.
7. **Records, in parallel:**
   - add A-15 to ADR-089's model rule;
   - `LEGACY_MAP` and its contract test (ADR-089 (3));
   - bring `tools/dashboard/status.py` up to date for PH-05 (D-12 needs the owner's answer on which S5 items belong
     to PH-05).
8. Stage review of PH-05 (`stage-reviewer`), then the PR `dev/PH-05` → `main` for the owner.

## 0-prev-wave. State at 2026-12-16 evening — PH-05 wave built, reviews and merges into `dev/PH-05` pending

(Superseded by 0-now above; kept for its rules, test policy and model table, now registered as ADR-091.)

### A. Where everything is

| Item | State |
|---|---|
| `main` | `01b7597` — PH-05-GOV (#74) and PH-05-CONTRACT (#75) merged. Nothing else of PH-05 is on `main`. |
| `dev/PH-05` (integration branch) | `398aa58` — holds WT-4 dashboard, PR #76 and PR #77 (both merged by the owner, CI green, **no independent review**) |
| `C:\PEEP\peep-platform` | on `dev/PH-05`, clean, pulled to `398aa58` |
| WT-1 `C:\PEEP\worktrees\wt-1`, `task/WT-1-CORE` | built, result report `tasks/PH-05/WT-1-RESULT.md`; **local only (not pushed)**, 6 commits behind `dev/PH-05`, no review, no pull request |
| WT-2 `wt-2`, `task/WT-2-STANDARDS` | same: built, `tasks/WP-05-002-STANDARDS/RESULT_r1.md`, local only, no review, no pull request |
| WT-3 `wt-3`, `task/WT-3-UI` | same; its last commit records lint passing and vitest blocked by Node 20.11 |
| WT-4 `wt-4` | free: on `task/PH-05-HANDOFF` (this file). Dashboard work is finished and merged. |
| Control Tower | `python tools\orchestrator\server.py` from `C:\PEEP\peep-platform` → `http://127.0.0.1:8090`; restart it after a pull |

Open points carried forward (details in `tasks/PH-05/WT-4-RESULT.md`): D-8 no completed local full-suite run on
Windows (one run stopped at about 66 % after 55 minutes); D-11 two `tests/contracts/test_ops_ci_timeout.py` cases fail
on this Windows computer on unchanged code, CI passes them; D-9 `status.py` names `OD-06` without listing it; D-12
`tools/dashboard/status.py` still describes S5 as "Hardening and migration" and as not started.

### B. Working rules the owner stated on 2026-12-16 (in chat) — registered as ADR-091

These change `tasks/PH-05/STAGE_PLAN.md` (3) and ADR-089 (owner answer Q4 a: "owner approves PR and merge"). A
records task must register them as **ADR-091** (next free number) and as a row in `register_data.py`; until then this
section is the only record. Owner's words, condensed:

1. **One integration branch per phase** (`dev/PH-05`). It is merged into `main` only when the phase is complete,
   **by the owner**.
2. **One branch per task.** A task branch is merged into the integration branch **by the agent**, once the task is
   complete, independently reviewed and tested. No owner approval per task merge.
3. **Independent review and merge happen by default**, started by the agent in a fresh agent or session — the owner
   is not asked first. Author ≠ reviewer stays (DR-061, I3).
4. **Models** are chosen per task (ADR-089 (5)); the agent proposes or picks.
5. **Parallel wherever files do not overlap.**
6. **Sessions stay short:** one task per session. When a session grows long, the agent writes this section anew and
   suggests a new chat. Every session follows this.

What the owner still decides: merging `dev/PH-05` into `main`, decisions on scope, standards and safety content,
anything marked APPROVED, contract amendments, and every UNKNOWN.

### C. Test policy — owner answered **yes, CI is enough** (2026-12-16, in chat); amends DR-087, registered as ADR-091

Today DR-087 asks for the full suite locally before every code commit. On the owner's Windows computer that is not
practical (D-8). The owner accepted this on 2026-12-16; register it with section B in ADR-091 (DR-087 and the
"Tests before every commit" rule in `CLAUDE.md` then need the matching edit). Until that is registered, say in each
commit message which tests ran:

| When | What runs | Where |
|---|---|---|
| While building, before each commit | ruff, and the test files of the task's own area | local, minutes |
| Records-only commit | as today: `tests/contracts`, `tests/golden`, `status.py` | local / CI |
| Pull request into `dev/PH-05` | **the full suite** | CI on GitHub (about 10 minutes, in parallel, not on the owner's computer) |
| `dev/PH-05` into `main` at phase end | full suite again, plus the stage review | CI |

The integration branch does not remove tests; it moves the expensive run to one place per task (the pull request)
and keeps `main` always working. CI is not dropped: the three worktrees were built against mocks and
locked contracts, and the first real proof that they work together is the full suite on `dev/PH-05`.

### D. Next steps, in order (what can run in parallel is marked)

1. **Reviews, three sessions in parallel** — one per worktree, each a fresh session started inside that worktree
   folder, skill `peep-i3-reviewer`, model **fable** (each worktree carries Mode B rules; ADR-089 (5)). Output:
   `REV-<ID>-R1.md` with findings. A reviewer never fixes.
2. **Fix rounds, in parallel** — the author's tier fixes Blocker and Major findings in the same worktree, then a
   second review round by the reviewer (maximum 3 rounds, DR-061).
3. **Merges, one after another: WT-2 → WT-1 → WT-3.** For each: merge `dev/PH-05` into the task branch (it is 6
   commits behind; those commits touch only `tools/orchestrator/`, its test file and `tasks/`), push, pull request
   into `dev/PH-05`, CI green, agent merges. WT-1 after WT-2 is in; WT-3 after WT-1 is in (its end-to-end tests need
   WT-1's routes). When WT-1 or WT-2 builds a locked route, the 501 marker leaves `ROUTE_MAP` (stage plan (1)).
4. **Records, parallel to 1–3, no file overlap:** ADR-091 for sections B and C, with the DR-087 and `CLAUDE.md` edits; `LEGACY_MAP` and its
   contract test (ADR-089 (3)); `tools/dashboard/status.py` brought up to date for PH-05 (D-12 needs the owner's
   answer on which recorded S5 items still belong to PH-05).
5. **Independent review of the dashboard** (#76, #77, already merged) — owed; model opus (Mode A, tooling).
6. **Stage review** of PH-05 (`stage-reviewer`, fable) after the three merges, then the pull request
   `dev/PH-05` → `main` for the owner.

### E. Model per kind of work (ADR-089 (5); reviewer tier ≥ author tier)

| Work | Model |
|---|---|
| WT-1 fixes: database, RBAC, state machines | opus |
| WT-2 fixes: contract-bound JSON content and tests | sonnet |
| WT-3 fixes: UI | fable (owner assignment in the stage plan) |
| Every independent review that covers a Mode B rule (WT-1, WT-2, WT-3); stage planning; stage review | fable |
| Dashboard review, Mode A task reviews | opus |
| Records, registers, handoff, status.py | sonnet |

### F. Session practice

- One task per session, started in that task's worktree folder (the radar matches a session to its folder).
- At the end of a task, or when the chat is long: rewrite section 0-now here, commit it as records, and tell the
  owner to start a new chat from it.
- Never report a test run that did not finish as passed; never merge with a red check.

## 0-prev-contract. State at 2026-12-16 — PH-05 contract lock: ADR-090 APPROVED, PR #75 open (merge on green CI)

- **Owner, 2026-12-16** (`tasks/PH-05-CONTRACT/DECISIONS.md`): ADR-090 Q-1…Q-4 all **yes** → ADR-090 **APPROVED**
  (direct 1-hop suspect marking, no transitive cascade). PR #75 = `task/PH-05-CONTRACT`, Auto-fix on.
- **Closeout (owner instruction):** when PR #75 CI is green → merge, pull `main`, delete `task/PH-05-CONTRACT` →
  integration branch `dev/PH-05` from `main` (pushed) → worktrees off `dev/PH-05`: `C:\PEEP\worktrees\wt-1`
  `task/WT-1-CORE`, `wt-2` `task/WT-2-STANDARDS`, `wt-3` `task/WT-3-UI` (these names replace `task/WP-05-00n-*`).
  Worktree branches merge into `dev/PH-05`; `dev/PH-05` merges into `main` at PH-05 end.

### Earlier the same day — contract lock built

- **PR #74 (PH-05-GOV) merged cleanly** into `main` (merge commit `caedc5e`); working tree clean, `origin/main` =
  `caedc5e`. Review r2 of fix round r1 was not run (owner fast track); the two Windows-only `test_ops_ci_timeout.py`
  failures stay as accepted.
- **Stage plan** `tasks/PH-05/STAGE_PLAN.md` (PROPOSED): contract lock first, then three worktrees with zero file
  overlap — WT-1 `C:\PEEP\worktrees\wt-1` (opus, MOD-01/03/14/15 backend, only migration writer, 0029+), WT-2
  `wt-2` (sonnet, `packages/standards/iso26262.v2018.json`, `aspice.v4_1.json`, loader, standards routes), WT-3 `wt-3`
  (fable, UI: mode selector, V-model board, suspect badges, review/sign-off). Merge order WT-2 → WT-1 → WT-3.
- **Contract lock** on branch `task/PH-05-CONTRACT` (ADR-090 PROPOSED; `tasks/PH-05-CONTRACT/RESULT.md`): migrations
  0026 (variant `compliance_profile` + `asil_level` incl. SEooC, Mode B → A needs a new ADR/DR ref; membership roles
  AUTHOR/REVIEWER/SAFETY_MANAGER/APPROVER; package type STANDARD), 0027 (`wp2.trace_link` + change event → trigger
  marks direct downstream links `is_suspect`; confirmation clears, Mode B only by an independent REVIEWER /
  SAFETY_MANAGER; `wp2.work_product_tag`), 0028 (`wp2.review`, `review_item`, `approval_record`; I3 rules in the
  database). Variant profile API built; WT-1/WT-2 routes locked in OpenAPI as 501 `NOT_IMPLEMENTED`. Head 0028.
- **Discrepancies recorded** (RESULT §2): profile on the variant, not workspace/project (ADR-089 §4); SEooC as a level
  value; stored suspect mark vs P.2 ST-1; `membership.roles` already existed; "0020+" → 0026.
- **Checks:** ruff and `openapi --check` clean; targeted tests (PH-05 DB tests, baseline, knowledge, API,
  `tests/contracts`, `tests/golden`) — counts in the commit message. Full suite left to Linux CI (owner instruction).
- **Owner card (ADR-090 §4):** Q-1 variant as home of profile/ASIL; Q-2 SEooC as a level value; Q-3 direct suspect
  marking; Q-4 501 stubs on `main` until WT-1/WT-2 merge.
- **Next:** owner approves push + PR of `task/PH-05-CONTRACT` → CI green → merge → create worktrees from that `main`:
  `git worktree add C:\PEEP\worktrees\wt-1 -b task/WP-05-001-CORE` (and `wt-2` `task/WP-05-002-STD`, `wt-3`
  `task/WP-05-003-UI`) → one fresh session per worktree with its model tier. Next free IDs: decision 091 (ADR-091),
  OI-208, RC-204.

## 0-prev-gov-merge. State at 2026-12-16 ~00:50 IST — PH-05-GOV committed, pushed, pull request to main (merge approved)

- **Owner, 2026-12-16** (`tasks/PH-05-GOV/DECISIONS.md` §3, §4): builder notes PH05GOV-N-01 … N-06 **APPROVED** as
  built; the two Windows-only failures of `tests/contracts/test_ops_ci_timeout.py` stay untouched; **fast-track
  closeout**: no full suite on this computer, only the targeted tests; push and merge into `main` approved.
- **Checks at the closeout:** orchestrator + register tests **209 passed**; ruff (CI scope) and `openapi --check`
  clean. The 23 planted defects were all KILLED on 15 Dec (not repeated). **The full suite was not completed locally**
  (a 2-worker run was stopped by the owner at about 61 %, two `F` at 44 % without names in the log, consistent with the
  two known Windows failures but not proven). **Full-suite verification = Linux CI on the pull request** (owner's
  exception to DR-087 for this commit; `ci.yml` does not test a bare branch push).
- **Not done:** no independent review r2 of fix round r1 (review r1 was REWORK_REQUIRED). No open-issue row for the
  Windows `pytest-timeout` failures. `tools/dashboard/status.py` has no row for this task.
- Docker container `peep-test-pg-r2` removed; nothing of it is left on this computer.
- **Next:** check that CI on the PH-05-GOV pull request is green and that it is merged (if CI is red: fix on the
  branch, do not merge) → sync `main` → new chat → **S5 = PH-05 entry** (`stage-planner`). First PH-05 work packages
  per ADR-089 §8: `LEGACY_MAP`, `compliance_profile` migration + lockfile pin, Mode B independence and suspect-link
  rules. Next free IDs unchanged: decision 090 (ADR-090), OI-208, RC-204.

## 0-prev-r1fix. State at 2026-12-15 ~23:50 IST — PH-05-GOV fix round r1 in the working tree, NOT committed

- **Built (working tree of `task/PH-05-GOV`, head still `a7f5f7b`):** all r1 findings answered
  (`tasks/PH-05-GOV/RESULT.md` §2): escaping template tag and content-security policy (001); strict gate — latest
  round, accepting verdict, Mode B author and task folder (002, 004; owner answer 3a); duplicate-ID register checks (003);
  tests for plants 3, 4, 7, 8, 13, 15, 16, 17b, 18b (005); verified-response telemetry (006); quoted
  `wt.exe -d "<path>" cmd /k claude --model <model>` commands (007); skills aligned (008); `TASK_BRIEF.md`,
  `DECISIONS.md`, `RESULT.md` (009); ADR-089 §6a and §8 (owner answers 2a, 4a) with register row and generated files.
  `tools/orchestrator/index.html` is the four-tab Control Tower (Overview & V-Model; Worktrees & 1-Click Terminal
  Launcher; AI Benchmarks & Telemetry; Reviews, ADRs & Human Gates).
- **Checks:** ruff (CI scope) and `openapi --check` clean; orchestrator + register tests 209 passed; 23 planted defects
  (the nine r1 survivors and fourteen more) all KILLED; `pytest -q tests/contracts tests/golden`: 1007 passed,
  1 skipped, **2 failed**.
- **Why it is not committed (DR-087):**
  1. `bash tools/ci/run_tests.sh 4` was stopped at 63 % of the parallel part because the computer ran low on memory;
     it was not started again. The serial part did not run.
  2. The two failures are `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging`
     (`[None]`, `[2]`; task OPS-CI-FAST): on Windows `pytest-timeout` ends the whole process. This task does not touch
     that file.
- **Owner decisions needed** (`RESULT.md` §7): (1) run the full suite again (2 workers, other programs closed) or
  leave the full run to CI; (2) accept, fix separately, or fix here the two Windows-only failures. Then builder notes
  PH05GOV-N-01 … N-06 (`DECISIONS.md` §3, PROPOSED).
- **Next:** owner answers → full suite → local commit on `task/PH-05-GOV` (no push) → independent review r2
  (`task-reviewer`, fresh chat) → owner approves push + PR → merge → new chat → S5 = PH-05 entry.
  Next free IDs unchanged: decision 090 (ADR-090), OI-208, RC-204.
- Left on this computer: stopped Docker container `peep-test-pg-r2` (throwaway test database, port 5591; start it for
  the next run or remove it).

## 0-prev-r1. State at 2026-12-15 ~22:30 IST — PH-05-GOV review r1 done: REWORK_REQUIRED, owner answered

- **Review r1** of `task/PH-05-GOV` (independent `task-reviewer`, Opus, fresh context, brief = ADR-089 because there is no
  `TASK_BRIEF.md`): `tasks/PH-05-GOV/REVIEW_claude_PH-05-GOV_r1.md`. Outcome **REWORK_REQUIRED**: 0 CRITICAL, **3 MAJOR**,
  6 MINOR, 3 OBSERVATION. Full suite on `461d24a` (bytecode cache off): 3729 passed, 267 skipped + serial 3 passed;
  ruff (CI scope) and `openapi --check` clean; migration head 0025. Plants: 10 KILLED, 9 SURVIVED (3, 4, 7, 8, 13, 15, 16,
  17b, 18b). Register files consistent (rebuild identical; xlsx equal cell for cell).
  - **PR-PH-05-GOV-001 (MAJOR):** `tools/orchestrator/index.html` ~588–589 puts the review file name into `innerHTML`
    unescaped → script runs on the orchestrator page (can sign gates, create/remove worktrees). No escaping test.
  - **-002 (MAJOR):** `server.py` `sign_gate` lets the caller pick `review_file` (an older clean round passes while the
    latest has an open Blocker) and skips the Mode B author-cannot-sign rule when `worktree` is omitted.
  - **-003 (MAJOR):** `test_registers_in_sync.py` `_rows()` keys by ID, so an exact duplicate (`DR-002` twice, `ADR-089`
    twice) collapses and is not caught (DR/ADR number collisions are caught).
  - MINOR: -004 gate ignores the review verdict; -005 surviving plants (bind 0.0.0.0, worktree path match without `/`,
    CRITICAL→Minor mapping, idle gaps counted as active); -006 one message on the planned tier hides a tier mismatch;
    -007 unchecked `wt-*` folder name can run code in the copied PowerShell launch command; -008 skills say `ruff check .`
    (fails on main; CI scope is `src tests migrations tools`), migration rule omits the Alembic wrapper, author skill
    forbids commits; -009 no TASK_BRIEF/DECISIONS/RESULT, committed without a green full suite.
  - OBS: -010 "checked in the database" claim is a later WP, verdict parser takes the first verdict word; -011 no test
    compares `PEEP_Registers.xlsx` (pre-existing); -012 sign-off log append-only by convention only.
- **Owner answers 2026-12-15 22:25 IST: 1a 2a 3a 4a.**
  - **Q1 (a):** add `tasks/PH-05-GOV/DECISIONS.md` (ADR-089 approval 19:51 IST, Q-1…Q-5 all (a); these four answers with
    time) and a short `RESULT_r1.md`, as for every task.
  - **Q2 (a):** the orchestrator may create and remove worktrees and branches; add one sentence saying so to ADR-089 §8.
  - **Q3 (a):** strict sign-off: always judge the latest review round, require an ACCEPT/PASS verdict, and refuse a Mode B
    sign-off when the author cannot be established.
  - **Q4 (a):** the builder may commit on its own task branch without asking; push, PR and merge still need the owner.
    Fix the author skill accordingly.
- Review file and this handoff committed on `task/PH-05-GOV` (not pushed).
- **Next (new chat, "continue from the handoff, fix PH-05-GOV review r1"):** `builder` fix round r1 on `task/PH-05-GOV`:
  fix PR-PH-05-GOV-001…009 per the answers above, add tests that kill plants 3, 4, 7, 8, 13, 15, 16, 17b, 18b,
  `RESPONSE_r1.md`, full suite green → independent review r2 (`task-reviewer`) → owner approves push + PR → merge → new
  chat → S5 = PH-05 entry. Next free IDs unchanged: decision 090 (ADR-090), OI-208, RC-204.

## 0-prev-gov. State at 2026-12-15 ~20:30 IST — Phase 0 governance (ADR-089) committed locally

- **ADR-089 APPROVED** (owner 2026-12-15 19:51 IST; `docs/adr/ADR-089-NAMING-AND-DUAL-MODE.md`, register row `ADR-089`):
  IDs from PH-05 (`PH-<NN>` = roadmap phases only, S5 = PH-05; `WP-`, `REQ-`, `ADR-` in one number space with `DR-`,
  `REV-…-R<N>` / `FND-`, `TC-`, `EVD-`); V-model stages `V-REQ` … `V-SYS`; nothing of S0–S4 renamed (`legacy_id`);
  Mode A `GENERAL_PE` / Mode B `AUTOMOTIVE_ISO26262_ASPICE` on `ws.product_variant`; model routing opus / fable / sonnet.
  Drafted as "ADR-059", renumbered (DR-059 exists). Q-1…Q-5 all (a).
- Built: skills `.claude/skills/peep-vmodel-author`, `peep-i3-reviewer`; local orchestrator `tools/orchestrator/`
  (`python tools/orchestrator/server.py` → http://127.0.0.1:8090; `pip install radon` for complexity); tests
  `tests/contracts/test_orchestrator.py`, register sync test now covers `ADR-*.md` and the shared number space.
- Branch **`task/PH-05-GOV`** in `C:\PEEP\peep-platform`, one commit, **not pushed**. Full suite (DR-087, `tools/ci/run_tests.sh auto`, PostgreSQL 16):
  3727 passed, 267 skipped, 2 failed + serial 3 passed; the 2 failures were register tests reading a stale bytecode
  cache of a planted defect (cause shown in the failure text); re-run on a clean cache `tests/contracts tests/golden`
  926 passed. ruff (CI scope) and `openapi --check` clean.
- **Next:** independent review of `task/PH-05-GOV` (fresh session, `.claude/agents/task-reviewer.md`) → owner approves
  push + PR → merge → new chat → S5 = PH-05 entry (`stage-planner`). First PH-05 work packages per ADR-089 §8:
  `LEGACY_MAP`, `compliance_profile` migration + lockfile pin, Mode B independence and suspect-link rules. Next free
  IDs: decision 090 (ADR-090), OI-208, RC-204.

## 0-prev-s4closed. State at 2026-12-15 evening IST — S4 CLOSED; records PR open

- Owner answers to S4 stage review round 2 (`tasks/S4/DECISIONS.md` "Round 2 card"): **Q-1…Q-6 all (a)** (Q-5, Q-6 asked
  a second time). DR-079 and RC-203 **APPROVED**; OI-207 widened (PR-S4ST-014 clamp diodes at V_dc,hi, fix in S5);
  PR-S4ST-015 (switching-state path test) and PR-S4ST-017 in OI-195 (+ note in OI-177); OD-07, OD-09 re-gated to S5
  planning. **S4 closed 15 Dec** (all five exit criteria met on `ef0cfb3`).
- Records PR from `task/S4-REVIEW-r2` (review r2 report, answers, register, dashboard rows, handoff) — owner merges.
  Dashboard refreshed with S4 DONE.
- **Next:** owner merges the records PR → **new chat → S5 entry** (`stage-planner`, Fable): S5 stage plan and briefs,
  with OI-205 (run-engine guard, gate S5 entry) and OI-195 (test maintenance, gate S5 entry) first; the many "S5
  planning" issues (re-gated in S4) go on one owner card. Next free IDs: check the register (DR-089, OI-208, RC-204
  expected).

## 0-prev-r2done. State at 2026-12-15 ~14:10 IST — S4-REVIEW round 2 done, owner card open

- **S4-REVIEW round 2** report `tasks/S4/REVIEW_claude_S4ST_r2.md` (on `task/S4-REVIEW-r2`): **ACCEPT_WITH_OBSERVATIONS**
  on `ef0cfb3`; PR-S4ST-001 VERIFIED_CLOSED; new 0 CRITICAL, 0 MAJOR, 3 MINOR (PR-S4ST-014 clamp diodes at V_dc,lo only;
  -015 no test of switching-state conduction paths; -016 OD-07/OD-09 gate S4), 2 OBS (-017, -018). Full suite 3717
  passed / 267 skipped + 3 serial (third start; server restarted twice). 35 plants: 31 KILLED, 1 by byte pin, 3 SURVIVED
  (1 equivalent, 1 known OI-195, 1 = PR-S4ST-015). Exit criteria all met (1 via SR-1 a, 3 as reworded). DR-079 closure
  conditions met.
- **Owner card Q-1…Q-6** (report §"Decisions the reviewer believes need the owner"), all recommended (a). Answers go to
  `tasks/S4/DECISIONS.md` "Round 2" and the register (OI-207 widened, DR-079 sentence + APPROVED, RC-203, OD-07/OD-09
  re-gated, OI-195 line), then the records PR `task/S4-REVIEW-r2` → merge → S4 exit → S5 entry in a new chat.

## 0-prev-r2run. State at 2026-12-15 ~11:40 IST — S4-REVIEW round 2 running

- **PR #72 (S4-NPCW-FIX) merged** by the owner 11:28 IST (main `ef0cfb3`). Review r3 ACCEPT_WITH_OBSERVATIONS; owner
  11:21 IST: PR-S4NPCWFIX-011 (a) → added to OI-195 (`tasks/S4-NPCW-FIX/DECISIONS.md` "Card after review r3").
- Branch **`task/S4-REVIEW-r2`** (from `ef0cfb3`), commit `43a3476` (records only): OI-195 extended; dashboard generator
  rows for S4-REVIEW r1 (REJECT) and S4-NPCW-FIX (MERGED #72); dashboard refreshed 11:35 IST (all 7 datasets).
- **S4-REVIEW round 2** launched 11:40 IST: independent stage reviewer (general-purpose agent on Fable following
  `.claude/agents/stage-reviewer.md`), own worktree `/home/claude/s4st-r2-wt` at `ef0cfb3`, PostgreSQL port 5577,
  stage range `4fb213c..ef0cfb3`. Output: `tasks/S4/REVIEW_claude_S4ST_r2.md` (lead commits it on `task/S4-REVIEW-r2`).
  If this chat is lost: check whether that file exists; if not, relaunch the round in a new chat.
- **Next:** report → owner card (DR-079 decided here) → records PR → owner merge → S4 exit (or round 3).

## 0-prev-fix. State at 2026-12-15 (after review r2)

**S4-NPCW-FIX built and reviewed** on `task/S4-NPCW-FIX` (from `main` `0ce6a56`, PR #71; no PR opened yet).
- Code (`6b59302`): `loss.switching_npc3l` **2.0.0** (new frozen kernel `loss_switching_npc3l_v2_0_0.py`, commutated
  voltage V_dc,hi/2, operating point V_dc,lo) in `methods.npc` 1.3.0, bound by `inv.npc3l/diode_clamped` 1.3.0 in
  `topo.inverters` 2.20.0 (`^2.0`); revision 1.2.0 keeps 1.0.0 (owner answer A a); battery k-factor test (PR-S4ST-007);
  records of S4 stage review Q-2…Q-7 (`3b619e9`, answer B a). Full suite on `6b59302`: 3717 passed / 267 skipped +
  3 serial. Report `tasks/S4-NPCW-FIX/RESULT_r1.md`.
- **Review r1** (`tasks/S4-NPCW-FIX/REVIEW_claude_S4NPCWFIX_r1.md`, on `80512e6`): **ACCEPT_WITH_OBSERVATIONS**, 0 CRITICAL,
  0 MAJOR, 1 MINOR (PR-S4NPCWFIX-001: DR-079 only partly updated), 5 observations; 13/13 reviewer plants KILLED; plants
  42 and 43 KILLED.
- **Owner answers** (end-of-task card, 2026-12-15 ~10:40 IST, all (a); `tasks/S4-NPCW-FIX/DECISIONS.md`): N-01 (method
  2.0.0) and N-02 (V_dc,hi < V_dc,lo refused) APPROVED; R1: 1.2.0 stays selectable for new designs, recorded in OI-206
  (warning/hiding in S5); R2: OI-082, -086, -087, -099, -130, -131, -142, -145, -146 re-gated to S5 planning; R3: new
  OI-207 (gate S5) on which DC voltage(s) `ripple.dc_current_3l` must evaluate.
- **Records fix round r1 done** (records only, one commit; `tasks/S4-NPCW-FIX/RESPONSE_r1.md`): DR-079 file and register
  row aligned (closure gate S4-NPCW-FIX merge + S4-REVIEW round 2 approval; Source; items 1, 2, 5); DR-079 stays
  PROPOSED.
- **Review r2** (`tasks/S4-NPCW-FIX/REVIEW_claude_S4NPCWFIX_r2.md`, on `e9c2056`, records only):
  **ACCEPT_WITH_OBSERVATIONS**, 0 CRITICAL, 0 MAJOR, 1 MINOR (PR-S4NPCWFIX-007: DR-079 item 1 misstated `methods.npc`
  1.3.0), 3 observations (-008 OI-134 (b) still gated S4; -009 DR-079 waits for merge and S4-REVIEW round 2; -010
  `test_registers_in_sync.py` gaps); PR-S4NPCWFIX-001 VERIFIED_CLOSED.
- **Owner answers after r2** (2026-12-15, all (a); `DECISIONS.md` "Card after review r2"): -007 correct now; -008
  OI-134 (b) re-gated to S5 planning; -010 both register-test gaps added to OI-195.
- **Records fix round r2 done** (records only, one commit; `tasks/S4-NPCW-FIX/RESPONSE_r2.md`): DR-079 item 1 (file
  and register) and OI-207 now say `methods.npc` 1.3.0 holds only `loss.switching_npc3l` 2.0.0 (the other five methods
  stay in 1.1.0); OI-134 gate S5 planning; OI-195 extended. DR-079 stays PROPOSED.
- **Next:** short r3 records check (`task-reviewer`) → open the PR → owner merges → **S4-REVIEW round 2** in a new chat
  (`stage-reviewer`; DR-079 decided there).

## 0-prev-s4r1. State at 2026-12-15 ~07:30 IST

**S4-REVIEW round 1 done** (independent `stage-reviewer`, Fable, on `4fb213c..56df0fe`; PR #70 merged = `56df0fe`).
Report: `tasks/S4/REVIEW_claude_S4ST_r1.md` (records-only PR `task/S4-REVIEW-r1`). Outcome **REJECT**
(REWORK_REQUIRED): 0 CRITICAL, **1 MAJOR**, 6 MINOR, 6 OBSERVATION. Full suite 3625 passed / 267 skipped + 3 serial;
37 plants: 34 KILLED, 2 SURVIVED, 1 equivalent; upgrade 4fb213c → 56df0fe clean (5 designs, replay REPRODUCED).
- **PR-S4ST-001 (MAJOR):** NPC switching/recovery losses (so T_j and the HARD T_j rules) use only `port.dc_bus.v_dc_lo`
  (`tools/packages/build_s4npcw_packages.py:153`); V_dc,hi is ignored (+14.9 % loss at 800 V vs 700 V on the test design).
- Exit criteria: 1 FAIL as written (7 tasks reviewed in builder chat; SR-1 sections now cover them, S4-NPCW rework),
  2 PASS, 3 FAIL as written (two owner-approved core lines in S4-TOPO), 4 PASS, 5 FAIL in round 1.
- **Owner answered Q-1…Q-7 all (a)** 2026-12-15 ~07:55 IST → `tasks/S4/DECISIONS.md` (DR-077/078/080/081/082/086/084/087
  APPROVED; DR-079 after the Q-1 fix; register/DR/plan wording not applied yet).
- **Next:** owner merges the records PR #71 → **new chat → S4-NPCW-FIX** (`builder`: NPC methods read V_dc,hi for
  switching energy, new kernel + method + topology versions, packages only, hand-worked API test, plant 42 killed; also the
  battery k-factor test PR-S4ST-007; plus the records for Q-2…Q-7 and the approvals) → `task-reviewer` → merge →
  **S4-REVIEW round 2** (new chat, `stage-reviewer`).

## 0-prev-hist. State at 2026-12-15 ~06:30 IST

**PR #69 (OPS-CI-HIST) merged** by the owner. Merged without a fix round, so **PR-OPS-CI-HIST-011 carried to OI-195**
(answer (a); the OI-195 row lists it). Owner's Windows run after the merge: `pytest -q tests/contracts -k change` →
119 passed, 1 skipped, 0 failed. Dashboard refreshed 06:30 IST. Records on `task/status-ops-ci-hist` (records-only PR).
**Next:** owner merges the records PR → **new chat → S4-REVIEW** (`stage-reviewer` agent, Fable; SR-1 a, SR-2 a,
SR-3 a; five S4 exit criteria in `tasks/S4-entry/S4_PLAN.md`; max 3 rounds). DR-077…082 and DR-086 decided there.
After it: the OI-195 test-maintenance task (it now also carries PR-OPS-OI196-002/-004 and PR-OPS-CI-HIST-008/009/011/012).

## 0-prev-ci. State at 2026-12-15 ~08:00 IST (OPS-CI-HIST build)

**PR #68 (OPS-OI196) merged** (main `c817884`); OI-196 closed. Owner 03:29 IST on its review questions: **Q1 (a)** CI
checks out full history so the change-set tests run (PR-OPS-OI196-001); **Q2 (a)** silent skips and subject-only
matching into the OI-195 test-maintenance task. Owner's Windows run after the merge: the nine change-set tests pass;
3 older Windows-only failures (newline file name in `test_ops_ci_fast.py`; backslash path in
`test_wp4a_change_sheet_index.py`). Owner 03:37 IST: **build OPS-CI-HIST now, with the two Windows fixes**.
**OPS-CI-HIST** on `task/OPS-CI-HIST`, **PR #69** (draft until done): `ci.yml` test job `fetch-depth: 0` +
`PEEP_REQUIRE_HISTORY=1`; `tests/contracts/_history.py::skip_without_history` (skips locally, fails in CI) used by every
skip of the nine change-set tests; `.as_posix()` in the change-sheet index test; newline/tab/quote file-name cases
split into a test skipped on Windows. Code `b136663`: full suite 3615 passed / 267 skipped + 3 serial, exit 0; PR CI all
green (all nine change-set tests ran, none skipped). Review r1 ACCEPT_WITH_OBSERVATIONS, 1 MINOR (PR-OPS-CI-HIST-001:
no test pinned the new ci.yml lines) → fixed in `079c581` with PR-002 (AST check: change-set tests skip only via the
helper): suite 3625 passed, review r2 → new MINOR PR-007 (marker skips) → fixed in `45999a9`: suite 3625 passed /
267 skipped + 3 serial, exit 0, PR CI green; review r3 ACCEPT_WITH_OBSERVATIONS with one new MINOR **PR-011** (a skip marker
reached through a module variable, e.g. `@requires_git`, passes the name check). **Owner to decide PR-011:** (a) carry
to OI-195 (reviewer's recommendation; run-time marker check there) or (b) one more fix round now. OI-195 register row
now lists the carried items. PR #69 marked ready.
Open observation for the owner: PR-OPS-CI-HIST-004 — `tests/api/test_ui_files.py` symlink test may fail on Windows
without Developer Mode; `test_ops_ci_*` need Git Bash on PATH.
Dashboard: generator rows added (OPS-CI-HIST IN_REVIEW, MERGE-CIHIST PENDING); page refreshed at the merge.
**Next:** owner merges PR #69 → Windows check `pytest -q tests/contracts -k change` (0 failed) → new chat →
**S4-REVIEW** (`stage-reviewer` agent, SR-1…3 a, five S4 exit criteria).
PostgreSQL in the workspace dies with a session restart: check `pg_isready -h /tmp/pg -p 5544` before a suite.

## 0-prev-now. State (2026-12-15 ~04:10 IST, OPS-OI196)

Owner ~02:05 IST: fix OI-196 before S4-REVIEW. OPS-OI196: `--no-merges` in the change-set test of all nine S4
package test files (`5f1c5e3`); full suite 3614 passed / 267 skipped + 3 serial; independent review r1
ACCEPT_WITH_OBSERVATIONS (PR-OPS-OI196-001…005); PR #68 merged by the owner (main `c817884`); OI-196 closed.

## 0. State (2026-12-15 ~02:00 IST)

**15 Dec ~02:00 IST (claude.ai chat, records only):** **S4-FIX merged in PR #66** by the owner (merge commit, main
`cf442ae`, 01:31 IST). Owner ~01:55 IST: **S4FIX-N-01…08 all (a), as built** (`tasks/S4-FIX/DECISIONS.md`): OI-153
closed (R11 equivalent; settles PR-S4FIX-001); OI-194 and OI-195 stay OPEN (OI-195 → a later test-maintenance task,
each test on its own `private_database`). DR-086 stays PROPOSED until the stage review. Records-only commit on
`task/status-s4-fix` (contracts+golden and the dashboard generator run). **Nothing from S4 is waiting for the owner
except this records PR.** **Next:** owner merges the `task/status-s4-fix` PR; then **S4-REVIEW in a new chat**:
`stage-reviewer` agent (Fable), SR-1 a (a section per S4 task), SR-2 a (independent Claude, no Codex), SR-3 a (8 WP4A
IDs "not checkable"), against the five S4 exit criteria in `tasks/S4-entry/S4_PLAN.md`; max 3 rounds. DR-077…082 and
DR-086 are decided at that review. Recommended after it: the OI-195/OI-202 test-maintenance task.
**Found while running the records checks: OI-196 (OPEN).** `tests/contracts/test_s4fix_packages.py::test_change_set_…`
fails on main in any checkout with full history: `git log --grep=^S4-FIX:` also matches the PR #66 merge commit
`cf442ae` (its body is the PR title "S4-FIX: …"), and that merge shows packages and `src/` together. CI passes only
because its checkout is shallow (the test skips). Fix (a): `--no-merges` in that git log call — a code change, so its
own small task (full suite + independent review). Owner to decide: before S4-REVIEW, or with the test-maintenance
task. Until fixed, expect exactly this one failure in `pytest -q` on the Windows clone.

## 0-prev. State 2026-12-15 (S4-FIX build session)

**15 Dec (Claude Code session; builder and task-reviewer agents; pushes with git/gh directly, no bundles):** PR #65
merged (main `63d0751`). Owner 14 Dec 21:01 IST: **S4-FIX 1a–8a**, **SR-1 a, SR-2 a** (separate Claude reviewer,
no Codex), **SR-3 a** (8 WP4A IDs "not checkable"); **S4NPCW-N-01…05, S4REC-N-01…04, S4VAR-N-01, N-03…05 approved as
built** (DR-079…081 stay PROPOSED to the stage review). **S4-FIX** built on `task/S4-FIX` (DR-086): slot key in the
rule selector, `topo.inverters` 2.19.0 + `params.core` 1.14.0 (T-type TC-04 inner, `ttype.tc04_outer` outer;
packages-only commit), OI-152 run currency in the run port (freeze, P8, API), OI-156 PATH_NOT_FOUND, r03/r04/r06
independent (serial 6 → 3), no `vsi2l`/`npc3l`/`ttype3l` in `src/` outside frozen kernels. Full suite on `711ce10`:
3614 passed, 267 skipped + 3 serial passed. Independent task-reviewer r1 **ACCEPT_WITH_OBSERVATIONS** (1 MINOR
PR-S4FIX-001 on the R11 equivalence wording, 8 observations), `tasks/S4-FIX/REVIEW_claude_S4FIX_r1.md`. **Next:** owner
answers S4FIX-N-01…08 (N-03 = R11 accepted as equivalent with the unit/kind/applies_to condition), merges the S4-FIX
PR; then **S4-REVIEW** in a fresh session (stage-reviewer agent, SR-1…3 a, five exit criteria). OI-195: six more DB
tests are order-dependent on main too (CI can fail at random) — a test-maintenance task is recommended.

## 0a. Earlier state (2026-12-14 ~20:50 IST)

**14 Dec ~20:50 IST (Claude Code session on the owner's laptop, records only):** **S4-DCDC merged in PR #64** by the
owner (merge commit, main `e21a5ce`, 20:40 IST; PR #63 merged the S4-BAT records). Owner ~20:45 IST:
**S4DCDC-N-01…05 all (a), keep as built**, and **DR-083 ACCEPTED** at the owner's word (`tasks/S4-DCDC/DECISIONS.md`,
`docs/adr/DR-083.md`, registers rebuilt). DR-077…082 stay PROPOSED until the S4 stage review; the stage review still
covers DR-083. Clock note: the entry below stamped "~21:30 IST" was written before 20:40 IST (PR #64 contains it).
This handoff and `tools/dashboard/status.py` record S4-DCDC MERGED #64, MERGE-S4DCDC done, S4-FIX IN_PROGRESS
(pre-build card). Records-only commit on `task/status-s4-dcdc` (contracts+golden and the dashboard generator run).
**Next:** owner merges the `task/status-s4-dcdc` PR (records-only CI path); answers the **S4-FIX** pre-build card
(OI-152, OI-153, OI-156, OI-178, test isolation, `vsi2l` strings in `src/`); no S4-FIX code before the answers. Then
S4-FIX build, then a truly independent review of S4-FIX and the whole S4 stage (S4-REVIEW, DR-061) against the five S4
exit criteria. Owner answers S4NPCW-N-01…05, S4REC-N-01…04, S4VAR-N-01 and N-03…05 are still open.

**14 Dec ~21:30 IST (Duet channel "peep-platform", S4-DCDC built):** owner 20:13 IST: **Q1 b** (boost + buck; DAB to
an open issue), **Q2–Q8 a**. **S4-DCDC** (DR-083, G-06) built on `task/S4-DCDC` on the PR #62 records commit
`0505097`: `6012092` (code) and one records commit. `topo.dcdc` 1.0.0 (`pos.dc_inductor`, `dcdc.boost.stage` and
`dcdc.buck.stage` with a half-bridge cell, an inductor and DC_LO/DC_HI ports; topologies `dcdc/boost`, `dcdc/buck`
1.0.0, DC_DC, no rules), `params.core` 1.13.0 (+22 `dcdc.*`), `methods.dcdc` 1.0.0 (`dcdc.boost_ccm` from G-06 with
TV-G06-001 equal to the worksheet on all six outputs; `dcdc.buck_ccm` **FIXTURE**, standard CCM theory, not Rev 3.0).
Two new frozen kernels only. OI-186 (DAB), OI-187 (DC inductor component class) opened; RC-151 now has TV-G06-001
through the platform. Contracts+golden 806 passed (1 skipped), S4-DCDC + S4-BAT DB tests 15 passed. **Next:** owner
pushes `task/S4-DCDC` (bundle `S4-DCDC-r1`; it carries the PR #62 records commit too), PR, full CI, merge; answers
S4DCDC-N-01…05 (`tasks/S4-DCDC/DECISIONS.md`). Then S4-FIX brief, then S4-REVIEW.

**14 Dec ~20:30 IST (Duet channel "peep-platform", records after PR #62):** S4-BAT merged in **PR #62** (merge commit,
main `9674e30`) with the 3-way CI split (`ci / test` about 10 min) and both nested-run shard fixes. Correction: the
notes below that say "PR #61" for S4-BAT mean PR #62; PR #61 merged the PR #60 records (`task/status-opscit`). Owner
20:01 IST: S4BAT-N-01…05 approved as built (DR-082 stays PROPOSED until the stage review) and OPSCIT-N-01…03 approved
as built, so **DR-088 is ACCEPTED**. **Next:** the S4-DCDC pre-build card is out (`tasks/S4-DCDC/PREBUILD.md`,
Q1–Q8, recommended all (a)); no code before the owner answers. Left in S4 after it: S4-FIX, then S4-REVIEW; owner
answers S4NPCW-N-01…05, S4REC-N-01…04, S4VAR-N-01 and N-03…05 still open; exit criterion 1 needs independent
reviews or an owner decision.

**14 Dec ~19:05 IST (Duet channel "peep-platform", PR #61 second shard fix):** `test (3)` failed in
`test_wp4a_change_sheet_index.py` because its nested `--collect-only` run inherited `PEEP_SHARD` and saw a third of the
cited files. It now drops `PEEP_SHARD` and collects unsharded; no other collection check found in `tests/`
(`tasks/S4-BAT/CI_SHARD.md`). Contracts+golden 777 passed. **Next:** owner pushes `task/S4-BAT` (bundle S4-BAT-r4),
PR #61 all three shards green, merge.

**14 Dec ~18:50 IST (Duet channel "peep-platform", PR #61 shard fix):** the sharded CI ran in 9 min 55 s; `test (2)`
and `test (3)` failed only because `test_ops_ci_fast.py`'s nested runs inherited `PEEP_SHARD`. `_clean_env` in
`test_ops_ci_fast.py` and `test_ops_ci_timeout.py` now drops it (`tasks/S4-BAT/CI_SHARD.md`). Contracts+golden 777
passed. **Next:** owner pushes `task/S4-BAT` (PR #61), all three shards green, merge.

**14 Dec ~18:30 IST (Duet channel "peep-platform", CI split on task/S4-BAT):** the first CI run of S4-BAT stopped at
the 45-minute `test` limit while still running tests. Owner request 18:10 IST: `ci / test` is now a 3-shard matrix
(`PEEP_SHARD=k/3`, round-robin by test file in the new `tests/conftest.py`; serial tests, ruff, OpenAPI, records check
and GD-01 spike on shard 1 only; 45 min per shard). New `tests/contracts/test_ops_ci_shard.py`; `test_ops_ci_fast.py`
and `test_ops_ci_timeout.py` updated. Contracts+golden 777 passed. Details `tasks/S4-BAT/CI_SHARD.md`. **Next:** owner
fetches the updated `task/S4-BAT`, force-pushes it if the old one was pushed, CI on three runners, merge. If branch
protection requires `test`, switch it to `test (1)`, `test (2)`, `test (3)`.

**14 Dec ~17:45 IST (Duet channel "peep-platform", S4-BAT built):** owner pre-build card 17:01 IST: **Q1–Q8 all (a)**.
**S4-BAT** (DR-082, G-05; G-06 follows as S4-DCDC under DR-083) built on `task/S4-BAT` on the PR #60 records commit
`ad75b73`: `f1007f6` (code) and one records commit. `topo.storage` 1.0.0 (`pos.battery`, `bat.string.stage`, topology
`bat/string` 1.0.0, one DC_BUS_2W port, filed DC_LINK / family BATTERY; HARD rule `bat.autonomy_vs_backup` with the
backup time from a MIN requirement), `params.core` 1.12.0 (20 `bat.string.*` definitions), `methods.battery` 1.0.0
(`bat.energy_nominal`, `bat.autonomy`, `bat.cp_discharge_ecm` linear OCV) on three new frozen kernels, the only `src/`
files. Figures: 131.58 kWh, 164.47 kWh with k_rate 0.8, autonomy 1 h (PASS, margin 0) and 0.8 h (FAIL, −720 s), the
FIXTURE string 67.448 min (worksheet 67.5 at its 5 s step), the weak string MODEL_NOT_APPLICABLE. Records
`tasks/S4-BAT/` (TASK_BRIEF, DECISIONS with Q1–Q8 and S4BAT-N-01…05, RESULT_r1, REVIEW r1 not independent, five planted
defects caught), `docs/adr/DR-082.md`, OI-182…185 opened, registers. Targeted tests: contracts+golden 769 passed; S4-BAT,
S4-REC, S4-VAR, shipped, loader and UI-01b DB files 58 passed; ruff clean. **Next:** owner pushes `task/S4-BAT` (it
carries the PR #60 records commit), PR, full CI, merge; answers S4BAT-N-01…05, OPSCIT-N-01…03, S4VAR-N-01, N-03…05,
S4REC-N-01…04, S4NPCW-N-01…05; then the S4-DCDC pre-build check.

**14 Dec ~17:00 IST (Duet channel "peep-platform", records only):** main = `cbf152a` (**PR #60 OPS-CI-TIMEOUT merged** by
the owner, merge commit; it carried `baeaa55` and the records `b8aadaf`; **PR #59** merged the S4-VAR records `c2d6fe7`).
This handoff and `tools/dashboard/status.py` record OPS-CI-TIMEOUT MERGED #60 and MERGE-OPSCIT done; live dashboard
uploaded. DR-088 stays PROPOSED until the owner answers OPSCIT-N-01…03 (all recommended a); S4VAR-N-01, N-03…05,
S4REC-N-01…04 and S4NPCW-N-01…05 still open. **Next:** the **S4-BAT** pre-build check (S4_PLAN row 8); no code before
the owner's answers.

**14 Dec ~16:45 IST (Duet channel "peep-platform", OPS-CI-TIMEOUT built):** owner card 16:18 IST: **Q1–Q5 all (a)**.
Built on `task/OPS-CI-TIMEOUT` (on `task/status-s4-var`, the PR #57 records commit `c2d6fe7`): `baeaa55` (code) and one
records commit. `pyproject.toml`: `pytest-timeout>=2.3` in `dev`, `timeout = 300` (no method pinned); `ci.yml`:
`timeout-minutes` scope 5, test 45, ui 20, stack 30; `run_tests.sh`: `--durations=20` on both parts; no sharding; new
`tests/contracts/test_ops_ci_timeout.py` (5 tests, a real hung test plain and under xdist). Records: `docs/adr/DR-088.md`
PROPOSED, `tasks/OPS-CI-TIMEOUT/` (PROPOSAL, DECISIONS with OPSCIT-N-01…03, RESULT_r1, REVIEW r1 not independent),
registers, `tasks/README.md` "Running tests". Contracts+golden 740 passed; targeted DB run through `run_tests.sh` passed
with the durations lists. **Next:** owner pushes `task/OPS-CI-TIMEOUT` (it carries the PR #57 records commit, so
`task/status-s4-var` need not be merged first), PR, full CI inside 45 min, merge; answers OPSCIT-N-01…03, S4VAR-N-01,
N-03…05, S4REC-N-01…04, S4NPCW-N-01…05; then S4_PLAN row 8.

**14 Dec ~16:15 IST (Duet channel "peep-platform", records only):** main = `3a4879d` (**PR #57 S4-VAR merged** by the
owner, merge commit `6229777`; **PR #58** carried the S4VAR-N-02 records commit `0f85742`; PR #56 merged the PR #55
records). This handoff and `tools/dashboard/status.py` record S4-VAR MERGED #57 and MERGE-S4VAR done; live dashboard
uploaded. S4VAR-N-01, N-03…05 presented to the owner for sign-off (all recommended a); S4REC-N-01…04 and
S4NPCW-N-01…05 still open. **Next:** the **CI-timeout** pre-build check (owner asked 14 Dec: `pytest-timeout` and/or
sharding so `ci / test` fails fast with a traceback); no code before the owner's answers. After it, S4_PLAN row 8.

**14 Dec ~15:00 IST (Duet channel "peep-platform", S4-VAR built):** owner pre-build card 13:59 IST: **Q1–Q8 all (a)**,
"S4-VAR first" (the CI-timeout task comes after). **S4-VAR** built on `task/S4-VAR` (one `S4-VAR:` commit and one
records commit on the PR #55 records commit `4e687b5`, which is on `task/status-s4-rec`, not yet on main): `topo.cells`
1.6.0 (`cell.anpc3l`, `cell.ttype3l`), `topo.inverters` 2.18.0 (`inv.npc3l/active_npc` 1.0.0, `inv.ttype3l/common_emitter`
1.0.0), `params.core` 1.11.0 (16 stage definitions), `methods.npc` 1.2.0 (3L methods on both stages, frozen kernels;
`stress.blocking_ttype` 1.0.0 on one new frozen kernel, the only `src/` file). Counts equal T2-A and T2-B by hand and
through the API. Records `tasks/S4-VAR/` (TASK_BRIEF, DECISIONS with Q1–Q8 and S4VAR-N-01…05, RESULT_r1, REVIEW r1 not
independent), `docs/adr/DR-081.md`, OI-177…180 opened. Targeted tests passed (contracts, golden, S4 DB files,
shipped, ui01b); CI runs the full suite. **S4VAR-N-02 answered option 1** by the owner at 15:22 IST (TC-04 off the T-type,
OI-178 for S4-FIX), as built. **Next:** owner merges `task/status-s4-rec` (records
PR #55) first, then pushes `task/S4-VAR`, PR, merge; answers S4VAR-N-01, N-03…05, S4REC-N-01…04, S4NPCW-N-01…05; then the
small CI-timeout task (pytest-timeout and `timeout-minutes` in `ci.yml`; no sharding).

**14 Dec ~13:55 IST (Duet channel "peep-platform", records only):** main = `45a67f4` (**PR #55 S4-REC merged** by the
owner, merge commit, with CI fix 1 `916f842`). This handoff and `tools/dashboard/status.py` record S4-REC MERGED #55 and
MERGE-S4REC done; live dashboard uploaded. Owner answers **S4REC-N-01…04** and **S4NPCW-N-01…05** (all recommended a)
are still open. CI note: the PR #55 re-run sat on "bringing up nodes..." for a long time; a per-test timeout / job
limit in `.github/workflows/ci.yml` is offered to the owner as a small separate task. **Next:** the **S4-VAR**
pre-build check (S4_PLAN row 7: second NPC variant and T-type); no S4-VAR code before the owner's answers.

**14 Dec ~04:10 IST (S4-REC CI fix 1):** `ci / stack` on PR #55 failed in `tools/install/smoke_stack.py:60` because
the label of `methods.rectifier` 1.1.0 lacked the word FIXTURE (the page's `fixture` flag is read from the label).
Label fixed in the builder and the file; new contract check that every shipped manifest is labelled FIXTURE.
Contracts and golden 672 passed. Bundle `/mnt/project-files/S4-REC-ci-fix/S4-REC-ci-fix.bundle`. **Next:** owner
push, CI, merge PR #55.

**14 Dec ~04:15 IST (Duet channel "peep-platform", S4-REC built):** owner pre-build card 03:28 IST: **Q1–Q7 all (a)**.
**S4-REC** built on `task/S4-REC` (two commits on the PR #53 records commit `b60abc5`; that commit is on main through PR #54, main `cc19f42`):
`params.core` 1.10.0 (5 definitions: `port.ac_3ph.l_c`, `rec.afe.modulation`, `rec.afe.headroom`, `rec.afe.v_ll_in`,
`rec.afe.v_dc_min`), `methods.rectifier` 1.1.0 (`rec.six_pulse_diode` / `rec.six_pulse_with_overlap` 1.1.0 on
`rec.b6.stage` with the frozen kernels; `rec.afe_boost` 1.0.0 unbound), new `topo.rectifiers` 1.0.0 (`cell.diode_leg`,
`rec.b6.stage`, topology `rec.b6/diode` 1.0.0, HARD rule `rec.tc01_dc_out`). No `src/` change. Records `tasks/S4-REC/`
(TASK_BRIEF, DECISIONS with Q1–Q7 and S4REC-N-01…04, RESULT_r1, REVIEW r1 not independent), `docs/adr/DR-080.md`,
OI-172…175 opened. FIXTURE `params.core` copies in tests moved to 1.99.x. Targeted tests 900+ passed; CI runs the
full suite. Bundle `/mnt/project-files/S4-REC-r1/S4-REC-r1.bundle`. **Next:** owner push, PR, merge; answers
S4REC-N-01…04 and S4NPCW-N-01…05; then the next S4_PLAN task.

**14 Dec ~03:30 IST (Duet channel "peep-platform", records only):** main = `4713d19` (**PR #53 S4-NPCW merged** by the
owner, merge commit, with CI fix 1 `ac532bb`). This handoff and `tools/dashboard/status.py` record S4-NPCW MERGED #53;
live dashboard uploaded. Owner answers **S4NPCW-N-01…05** (all recommended a) are still open. **Next:** the
**S4-REC** pre-build check (S4_PLAN row 6: rectifier topology, `rec.afe_boost`; DR-080, OI-172…176, RC-172…176,
migration 0028 reserved). No S4-REC code before the owner's answers.

**14 Dec ~03:10 IST (S4-NPCW CI fix 1):** CI on `task/S4-NPCW` had 1 failure: `test_s3imp_api.py` published a FIXTURE
`params.core@1.9.0`, now shipped by S4-NPCW. The FIXTURE now takes the next unused minor after the newest shipped
`params.core`. Commit on `6899bdb`; bundle `/mnt/project-files/S4-NPCW-ci-fix/S4-NPCW-ci-fix.bundle`. Local
`test_s3imp_api.py` + contracts + golden 678 passed. Note: the other FIXTURE copies at 1.9.x will sit below a future
shipped `params.core` 1.10.0; a later task that ships 1.10.0 should check them. **Next:** owner push, CI, merge.

**14 Dec ~03:30 IST (Duet channel "peep-platform", S4-NPCW built):** main = `66fde26` (PR #52, the PR #51 records, merged).
Owner pre-build card 01:49 IST: **Q1–Q7 all (a)**. **S4-NPCW** built on `task/S4-NPCW` (two commits on `66fde26`):
`params.core` 1.9.0 (21 definitions), `methods.npc` 1.1.0 (six methods: NPC carrier-based waveforms, conduction,
switching, position totals, Foster thermal network with SG-ET, DC-link ripple 3L), `topo.inverters` 2.17.0
(`inv.npc3l/diode_clamped` 1.2.0 with T_j limits on switches, diodes and clamps, and TC-06). Six new frozen kernels in
`src/peep/analysis/methods/kernels/`, no other core change. Independent simulation `worksheets/npc3l_losses_check.py`
(TV-S4NPCW-01…05). Records: `tasks/S4-NPCW/` (TASK_BRIEF, DECISIONS with Q1–Q7 and S4NPCW-N-01…05, RESULT_r1,
REVIEW_claude_S4NPCW_r1 not independent ACCEPT_WITH_OBSERVATIONS), `docs/adr/DR-079.md` (PROPOSED), OI-159 closed
(binding by slot path), OI-167 (DISCRETE packaging) and OI-168 (TC-06 type-scoped STRUCTURAL rule cannot be
instantiated, as for 2L) opened. Targeted tests (contracts, golden, S4 DB tests, SG-ET, UI root types): 766 passed,
1 skipped; CI runs the full suite. Bundle `/mnt/project-files/S4-NPCW-r1/S4-NPCW-r1.bundle`. **Next:** owner push,
PR, merge; answers S4NPCW-N-01…05 (all recommended a); then the next S4 task per `tasks/S4-entry/S4_PLAN.md`.

**14 Dec ~01:50 IST (Duet channel "peep-platform", records only):** main = `2cf1211` (**PR #51 S4-NP merged** by the
owner, merge commit; it carried the PR #49 records commit `ee4692e`). Owner end-of-task card 01:41 IST: **S4TOPO-N-01…03
and S4NP-N-01…05 all APPROVED as built** (recorded in `tasks/S4-TOPO/DECISIONS.md`, `tasks/S4-NP/DECISIONS.md`). This
handoff and `tools/dashboard/status.py` record S4-NP MERGED #51; live dashboard uploaded. **Next:** the **S4-NPCW**
pre-build check (DR-079, OI-167…171 reserved; OI-159 position class is its input); no S4-NPCW code before the owner's
go-ahead. File transfer: Windows saves `.bundle` as `.bin` and `.patch` as `.txt`, so PowerShell commands match the
download by name prefix only (`Get-ChildItem "...\Downloads\<name>*" | Sort-Object LastWriteTime -Descending |
Select-Object -First 1`).

**14 Dec ~02:30 IST, S4-NP built (Duet channel "peep-platform", no Claude Code / Cowork, no sub-agents, no local full
suite):** `task/S4-NP` on the PR #49 records commit `ee4692e` (main `0ebe4ef`). Owner pre-build answers **1a 2a 3a 4a
5a** (14 Dec 00:39 IST, `tasks/S4-NP/DECISIONS.md`). New versions only: `params.core` 1.8.0 (12 definitions),
`methods.npc` 1.0.0 (`dc.min_voltage_3l`, `stress.blocking_npc`, `np.balance_3l`, DRAFT), `topo.inverters` 2.16.0
(inv.npc3l/diode_clamped **1.1.0**: TC-04 on 12 switches, `npc.tc04_clamp` on 6 clamps, TC-05, TC-08 HARD by
requirement allocation). Three new frozen kernels, no other `src/` change; independent worksheet
`worksheets/np_balance_3l_check.py`; builder `tools/packages/build_s4np_packages.py`; tests
`tests/contracts/test_s4np_packages.py`, `test_s4np_vectors.py`, `tests/db/test_s4np_api.py`. Older tests read the
newest params.core with `tests/db/api_support.newest()` (answer 5a). 681 targeted tests passed here. Records: DR-078
PROPOSED (`docs/adr/DR-078.md`, registers rebuilt), OI-159 moved to S4-NPCW, RESULT_r1, review r1 (not independent)
ACCEPT_WITH_OBSERVATIONS. **Next:** owner fetches the bundle `S4-NP-r1/S4-NP-r1.bundle`, pushes `task/S4-NP` (it
carries the records commit `ee4692e`, so push that first or open one PR for both), opens the PR, merges after CI;
then answers S4TOPO-N-01…03 and S4NP-N-01…05; next task S4-NPCW.

**14 Dec ~00:30 IST (Duet channel "peep-platform", records only):** main = `0ebe4ef` (**PR #49 S4-TOPO merged** by the
owner, merge commit, with CI fix 1 `760371b` test expectations and CI fix 2 `edbcf78` system-root list by key, owner
option 1). This handoff and `tools/dashboard/status.py` record S4-TOPO MERGED #49 and MERGE-S4TOPO done; live
dashboard data uploaded. **Next:** owner answers **S4TOPO-N-01…03** (builder proposals, recommended (a) as built),
then the **S4-NP** pre-build check (brief Q1–Q6 (a); N1 formula approved 13 Dec; name the NP model source first,
N1 a); no S4-NP code before the owner's go-ahead. OI-157 (NP_SENSE / ANALOG_SENSE), OI-158, OI-159 stay open. The
Duet chat still cannot push (git proxy 403).

**13 Dec ~23:55 IST, CI fix 2 (Duet channel "peep-platform"):** `ci / stack` on PR #49 failed in Playwright
(`design.spec.ts:168`, `:501`) because `/topologies` offered `cell.halfbridge (topo.cells@1.5.0)` as a system root
(first in the list, so the page built the design on it). Owner chose **option 1** (core fix, 23:49 IST):
`list_root_types` in `src/peep/design_model/catalogue.py` excludes slot children by key; guard allows that line; new
check in `tests/db/test_ui01b_api.py`. Records in `tasks/S4-TOPO/RESULT_r1.md` ("CI fix 2"). **Next:** owner applies
`S4-TOPO-ci-fix/S4-TOPO-ci-fix-2.patch` (one commit on `760371b`, CI fix 1 already pushed), pushes, CI re-runs PR #49,
merge after green → answers S4TOPO-N-01…03 → S4-NP.

**13 Dec ~22:30 IST, CI fix (Duet channel "peep-platform"):** PR #49 (`task/S4-TOPO`, head `f7e8b23`) failed
`ci / test` in four tests that assumed the pre-S4-TOPO shipped set: newest `params.core` hardcoded as 1.6.0 in
`tests/db/test_s2st_api.py` (two tests, incl. `NEWEST_CORE`) and `tests/db/test_s3comp_api.py`, and the exact count of
34 shipped packages in `tests/db/test_s4ldr_loader.py` (now 38; changed to "the 34 recorded still project as recorded").
Test expectations only, no `src/` change; noted in `tasks/S4-TOPO/RESULT_r1.md` ("CI fix after PR #49"). 623 targeted
tests passed locally. `ci / stack` not reproduced here (needs its log). **Next:** owner applies the patch
`S4-TOPO-ci-fix/S4-TOPO-ci-fix.patch` on `task/S4-TOPO`, pushes, CI re-runs on PR #49; send the `ci / stack` log if it
still fails; then merge → answers S4TOPO-N-01…03 → S4-NP.

**13 Dec ~22:30 IST (Duet channel "peep-platform", no Claude Code / Cowork, no sub-agents, no local full suite):**
main = `a327518` (PR #48, the PR #47 records, merged by the owner). **S4-TOPO built** on `task/S4-TOPO` (three commits on `a327518`). Owner answers:
brief Q1–Q8 (a) of 12 Dec, pre-build **1b 2a 3a 4a** of 13 Dec 21:08 IST (one core line `CLAMP_PATH -> DIODE` in
`src/peep/design_model/assignments.py`; NP_SENSE left out, OI-157; guard over `S4-TOPO:` commits; build and review in
the chat). New versions only: `topo.cells` 1.5.0, `topo.inverters` 2.15.0 (inv.npc3l/diode_clamped 1.0.0),
`topo.dclinks` 1.2.0 (dcl/split 1.0.0, DC_3W + DC_2W), `params.core` 1.7.0; builder
`tools/packages/build_s4topo_packages.py`; tests `tests/contracts/test_s4topo_packages.py`, `tests/db/test_s4topo_api.py`.
F.14 counts 22/114/12+24/102/12/14 confirmed by hand and through the API. Records: DR-077 PROPOSED (`docs/adr/DR-077.md`),
OI-157…159, `tasks/S4-TOPO/DECISIONS.md` (pre-build answers, builder proposals S4TOPO-N-01…03 for the end-of-task
card), `RESULT_r1.md`, `REVIEW_claude_S4TOPO_r1.md` (ACCEPT_WITH_OBSERVATIONS, **not independent**; 001 fixed).
Run here: contracts+golden, the new DB file, `test_s2rel_switching.py`, `test_s4lout_api.py` against local
PostgreSQL. **The full suite was not run here**; CI runs it on the PR. **Next:** owner pushes the bundle
(`S4-TOPO-r1/S4-TOPO-r1.bundle`), opens the S4-TOPO PR, merges
after CI; answers S4TOPO-N-01…03 → **S4-NP** (name the NP model source for the owner first, N1 a). The Duet chat
still cannot push (git proxy 403).

### Earlier state (2026-12-13 ~19:50 IST)

**13 Dec ~19:50 IST (Duet channel "peep-platform"):** main = `1dba409` (**PR #47 OPS-CI-FAST merged** by the owner,
merge commit). Records-only update in the Duet chat: this handoff and `tools/dashboard/status.py` (OPS-CI-FAST MERGED
#47, MERGE-47 done, S4-TOPO waits for the owner's go-ahead); live dashboard data uploaded. S4-TOPO pre-build check
done in the chat (brief and DECISIONS Q1–Q8 all (a) read; package files and schema outlined to the owner; open
points raised before code). **Next:** owner merges this records PR (CI should take the records-only path), then gives
the go-ahead for **S4-TOPO**. Open review observations PR-OPSCIF-003 (skipped jobs count as passing) and -004
(OI-202: three knowledge tests only serialized) stay open. The Duet chat still cannot push (git proxy 403).

### Earlier state (2026-12-13 ~19:30 IST)

**13 Dec ~19:30 IST (Duet channel "peep-platform"):** main = `1bb3191` (**PR #46 S4-LDR merged** by the owner,
merge commit). `task/OPS-CI-FAST`: owner pushed `2808b78` (owner answers N-01…N-07 (a), `RESULT_r1.md`, review r1
`REVIEW_claude_OPSCIF_r1.md` ACCEPT_WITH_FIXES — written in the Duet chat, no sub-agent, so not a separate agent;
fixes PR-OPSCIF-001 `run_tests.sh` empty part, -002 three contract tests, `RESPONSE_r1.md`). Then in the Duet chat:
main merged in, the four register files rebuilt keeping both DR-084 and DR-087 (+ OI-202), this handoff (§0, §6) and
`tools/dashboard/status.py` updated (S4-LDR MERGED #46, OPS-CI-FAST IN_REVIEW #47, MERGE-47 open), live dashboard
data uploaded. **Next:** owner pushes the final patch, opens **PR #47** `task/OPS-CI-FAST` → main, merges it after CI
(full suite runs in CI via `run_tests.sh auto`) → **S4-TOPO** (brief answered 12 Dec, packages only). The Duet chat
still cannot push (git proxy 403); the owner applies patches from the channel files.

### Earlier state (2026-12-13 ~18:10 IST)

**13 Dec ~18:00 IST (Claude Duet channel "peep-platform", no Claude Code / Cowork, no sub-agents, no local full
suite):** main = `5e485ec` (PR #45 merged). Branches built on 12–13 Dec by Claude Code session …AJew:
`task/S4-LDR` (head `e6a3bcb`, built, review r1 ACCEPT_WITH_OBSERVATIONS, PR-S4LDR-001 fixed, 002/004 tightened) and
`task/OPS-CI-FAST` (head `1e2066c`, built; no RESULT_r1 and no review yet). Owner answers 13 Dec 17:57 IST:
**S4LDR-N-01 = (a)**, **OPSCIF-N-01…N-07 = (a)**. Done on `task/S4-LDR`: main merged in, N-01 answer in
`tasks/S4-LDR/DECISIONS.md`, dashboard (`tools/dashboard/status.py`: S4-LDR IN_REVIEW / your merge, OPS-CI-FAST
IN_PROGRESS / review, decisions S4LDR-Q, S4LDR-N, OPSCIFAST-Q, OPSCIF-N approved, MERGE-S4LDR open, review row
S4-LDR r1), this handoff; PR `task/S4-LDR` → main. **Next:** owner merges the S4-LDR PR (merge commit) → OPS-CI-FAST:
`RESULT_r1.md` + review (sequential, in the Duet chat), N answers recorded, registers rebuilt on top of the S4-LDR merge
(`PEEP_Registers.xlsx`, `ADR.csv`, `register_data.py`, `T_governance.md` conflict: both add a DR row) → its PR →
S4-TOPO. Owner rule 13 Dec: do not run the 35-minute local PostgreSQL suite in the chat; GitHub CI runs it.

### Earlier state (2026-12-13 ~01:40 IST)

**Lead chat:** the owner's Claude Duet channel "peep-platform" wrote the S4 plan (12 Dec) but could not push. On
12 Dec the owner then started Claude Code session …AJew ("S4-PLAN state recreation") and asked it to recreate and push
`task/S4-PLAN`, open the PRs and show T2/N1. The owner pasted the Duet chat's diff, and the session applied it
unchanged on `789e54d`. Rule from the owner still holds: work only in `fuelboxgpt/peep-platform`; nothing committed,
pushed or opened as a PR without the owner's explicit OK. Before starting work in a new chat, run `git ls-remote --heads origin` and compare with the table
below; if heads are newer, another session is live — ask the owner which chat leads.

**main = `28a630b`** (merge of PR #44, 13 Dec 01:09 IST; PR #43 merged 12 Dec 21:39 IST). Open pull requests: the records PR of `task/S4-records` (T2/N1 approvals, S4-LDR brief, OPS-CI-FAST proposal, dashboard, this handoff) once opened. All other task branches are merged.

| Item | State |
|---|---|
| S0–S2 | done; S2 exit declared by the owner 10 Dec (checkpoint GE passed) |
| S3 | merged (PR #37) and records (PR #38, DR-065…074); **conditional exit** approved 10 Dec (Q-6 a): Review Gate 2 waits for calibration data (OD-13), an agreed tolerance and real datasheets |
| PR #39 S4-QC | merged — runs stop recording parameter packages (DR-075); new OI-152, OI-153 |
| PR #40 OPS-LF | merged — LF line endings (.gitattributes) |
| PR #41 S4-LOUT | merged — output inductor connected in inv.vsi2l/3w 1.14.0 (DR-076); new OI-154, OI-155, OI-156 |
| PR #42 OPS-CI | merged 11 Dec — one CI run per change; records-only PRs run contract tests and golden vectors |
| `status/s2-stage-review` | 22 dashboard-only commits after PR #34 (only `tools/dashboard/status.py`, +97 −55: phase S2/S3 DONE, S4 IN_PROGRESS, task rows to S4-LOUT, decisions closed). Merges cleanly into main. **Merged 12 Dec (PR #43)** |
| **S4 stage plan** | **PROPOSED, branch `task/S4-PLAN` (12 Dec)**: `tasks/S4-entry/S4_PLAN.md`, `tasks/S4-TOPO/TASK_BRIEF.md` (answered), `tasks/S4-NP/TASK_BRIEF.md` (answered). Owner card answered 12 Dec 20:28 IST: **all recommended options (a)** for S4-TOPO Q1–Q8, S4-NP Q1–Q6, S-1 (answers in each `DECISIONS.md`). **Merged 13 Dec (PR #44)** |
| **T2 / N1** | **APPROVED by the owner 13 Dec ~01:10 IST** (all of T2-1…T2-5, N1-1…N1-4 as written; `tasks/S4-entry/DECISIONS.md`) — `tasks/S4-entry/T2_N1_PROPOSAL.md` (+ `T2A_anpc.svg`, `T2B_ttype.svg`): T2 = active NPC (`cell.anpc3l`, S5/S6 active clamps) and T-type (`inv.ttype3l/common_emitter`) structure, counts and interlocks (interlocks checked by enumerating every gate combination); N1 = ΔV_np,pp = m·Î·K(φ)/(ω₁·C_NP), source Pou et al. IEEE TIE 2005, closed form derived by Claude and checked by an independent script (not yet against the paper text). T2 is used by S4-VAR, N1 by S4-NP (DR-081 / DR-078 cite them) |

**Carried open items (S4):** OI-152 (run shown current with a stale result), OI-153 (pin loop untested with two
parameter packages), OI-154 (TH_CASE in no net), OI-155 (loader type order — S4-TOPO Q3), OI-156 (NOT_CONNECTED
accepts an index outside the domain). Review observations for the S4 stage review: PR-S4LOUT-004 (RC-154: inductor
drop ~+2 % bridge voltage, m 0.904 → 0.921), PR-S4LOUT-005 (P1 gives UNKNOWN_INPUT, not MISSING_COMPONENT_DATA —
applied in the new briefs), PR-S4LOUT-006 (`test_knowledge.py` r03/r04/r06 order-dependent, also on main).

**Source gaps found by the S4 plan** (never invented; see `S4_PLAN.md` §2): 3W/2W port binding not built (S4-TOPO Q8); no structure for active NPC / T-type /
`dcl.split`; no formula for `np.balance_3l`; WP4A test text (AT-02, AT-06, AT-17, NT-04/05/09–11) not in the repo;
the string `vsi2l` in product code in four places (one in code: `selection.py` `inv.vsi2l.stage.l_f_a_cu`).

**Owner instructions 12 Dec 20:28 IST:** merge `status/s2-stage-review` into main; push `task/S4-PLAN` and open its PR; update this handoff after every step; show the T2 drawing (active NPC / T-type) and the N1 neutral-point formula for confirmation before any code. **Done 12 Dec (session …AJew):** status PR #43 opened; `task/S4-PLAN` pushed and PR #44 opened; T2/N1 written up for
confirmation. `task/S4-PLAN` contains a merge of `status/s2-stage-review` (`9b4acaf`, normal merge commit) and then the
dashboard update (`tools/dashboard/status.py`: S4-PLAN row, OPS-LF/OPS-CI rows, S4 task map S4-PLAN…S4-REVIEW,
decisions T2-N1 and MERGE-44 open, S4 card answers recorded). Merge order: **PR #43 first, then PR #44**; either order
merges without conflicts, because #44 already contains #43's commits.

**Owner instruction 12 Dec (this session):** after every task or stage update, update `tools/dashboard/status.py`; with
every PR or gate, give exact step-by-step merge instructions (PR title and URL, merge method, branch deletion,
post-merge sync commands).

**13 Dec (session …AJew):** owner merged #43 and #44, approved T2/N1 (recorded in `tasks/S4-entry/DECISIONS.md`,
`tasks/S4-NP/DECISIONS.md`), and asked for (1) the OPS-CI-FAST proposal, (2) the dashboard and handoff updated, (3) the
next task with its gate questions before any code. On `task/S4-records`: `tasks/S4-LDR/TASK_BRIEF.md` (written by
the stage-planner agent, DRAFT, owner card Q1–Q3 open) and `tasks/OPS-CI-FAST/PROPOSAL.md` (PROPOSED, card Q1–Q3
open; measured: full suite 35 min serial, 14 min with `pytest -n 4` on a fresh cluster, contract + golden check 4 s).

**Next step:** owner answers the S4-LDR card and the OPS-CI-FAST card, and merges the `task/S4-records` PR → S4-LDR
built by the `builder` agent on `task/S4-LDR` (OI-155 two-pass loader fix, `src/peep/knowledge/loader.py` only) →
task-reviewer → owner merge → S4-TOPO → S4-NP (N1 approved). OPS-CI-FAST can be built in parallel with S4-LDR if
approved. Register ranges reserved: S4-LDR per its Q1; S4-TOPO DR-077, OI-157…161, RC-157…161; S4-NP DR-078,
OI-162…166, RC-162…166 (rest in `S4_PLAN.md` §4).

**Session note (12 Dec):** the Duet chat could read but not push (git proxy 403, API "not enabled"). Claude Code
session …AJew has push access to `fuelboxgpt/peep-platform` and the REST API (GraphQL still blocked).

## 1. What PEEP is and who does what

- PEEP = Power Electronics Engineering Platform. Repo: `fuelboxgpt/peep-platform`.
- Goal: Stages S0–S9 done by 4 Jan 2027.
- **Claude (author)** writes code, tests and task records on a branch.
- **Independent Claude reviewer** (a separate agent with no memory of the authoring) reviews every task.
- **Stage review**: a separate independent Claude agent reviews each whole stage at its end (owner, 9 Dec, DR-061;
  Codex is no longer used — it did the S1 stage review).
- **Parvez (owner)** answers decisions and merges each GitHub pull request. Only the owner approves.

## 2. Plain labels (use these when talking to the owner)

| Code in files | Plain label | Meaning |
|---|---|---|
| S0 … S9 | Stage | A big step of the roadmap (S1 = data model and revisions, S2 = first web UI and one calculation end to end, S3 = coupled engineering model) |
| CL-xx, GD-xx, UI-xx, S3-xxx | Build task | One piece of work = one branch = one pull request |
| GA … GF | Checkpoint | A gate the project must pass before the next stage |
| OD-xx, D-x, S3-Qx | Your decision | An open design choice only the owner can settle |
| N-xx, S2ST-N-xx, UI02-N-xx | My proposal | Something Claude decided while building; needs owner OK |
| PR-<task>-xxx | Review finding | A defect an independent Claude reviewer found |
| PR-S2ST-xxx | Stage review finding | A defect the independent Claude stage reviewer found |
| DR-xxx | Decision record | The written decision (docs/adr/); PROPOSED until the owner approves |
| RC-xxx | Reconciliation row | How a source statement was treated, incl. corrections |
| OI-xxx | Open issue | Register row for something still to do |
| IN-xx | Real-world input | Data from outside (datasheets, standards) we must not invent |

## 3. Where to find reviews and fixes

For every build task there is a folder `tasks/<TASK>/`: `REVIEW_claude_*_rN.md` (reviewer findings, round N),
`RESULT_rN.md` / `RESPONSE_rN.md` (what Claude fixed, plus the 5-point self-check), `DECISIONS.md` (open choices and
the owner's answers word for word). Links: `https://github.com/fuelboxgpt/peep-platform/tree/<branch>/tasks/<TASK>`.

## 4. Earlier state (main)

main = S0 + S1 complete; S2-entry (#18); GD-01 (#19, DR-050); CL-04b (#20); CL-07b REST API + Docker stack (#21);
UI-01a (#25), UI-01b (#26), S2-EVAL (#27), S2-METH (#28), S2-RUN-a (#29), S2-RUN-b (#30), S2-REL (#32), status (#33).
Status branch `status/s2-stage-review` (dashboard generator) — PR #34 merged 9 Dec; 22 later commits in PR #43 (opened 12 Dec).
Checkpoint GE: 4 of 4 decided (Q-12, Q-13, Q-17 DR-058; OD-06 DR-062); passes at S2 exit.
Owner checks: PT-01, PT-02 passed (8 Dec); PT-03…PT-09 open. Carry-overs: PR-UI01A-007, -009, -013; PR-UI01B-009;
FV-01 (before S4); LC-01 (with CL-08); P-01/P-02; one-shot migrate service (N-109); OI-068…073 (S3).

## 5. Process per build task

1. Branch from the previous branch (stacked). 2. Build + tests (`pytest -q` must pass). 3. Author 5-point
self-check. 4. Independent Claude review → fix → re-review until ACCEPT. 5. Owner decisions → `DECISIONS.md`.
6. Owner merges the PR. Stage end: independent stage review, max 3 rounds, then the owner decides.

## 6. Running tests locally

```
mkdir -p /tmp/pg && chown postgres /tmp/pg
su postgres -c "/usr/lib/postgresql/16/bin/initdb -D /tmp/pg/data -A trust"   # fresh workspace only
su postgres -c "/usr/lib/postgresql/16/bin/pg_ctl -D /tmp/pg/data -o '-k /tmp/pg -p 5544' -l /tmp/pg/log start -w"
pip install --break-system-packages -e ".[dev]"
export PEEP_TEST_DSN="host=/tmp/pg port=5544 user=postgres dbname=postgres" PEEP_REQUIRE_DB=1
bash tools/ci/run_tests.sh 4        # full suite: parallel part (pytest -n 4 -m "not serial"), then the serial tests
pytest -q tests/contracts tests/golden && python3 tools/dashboard/status.py /tmp/dash   # records-only commit (DR-087)
```
Rule (DR-087, `CLAUDE.md`): a commit that touches anything outside the records list (`tasks/`, `docs/`,
`tools/dashboard/`, any `*.md`) passes the full suite first; a records-only commit runs the contract + golden check and
the dashboard generator instead and says so in its message. Times measured: serial `pytest -q` 35 min, `pytest -n 4`
on a fresh cluster 14 min (4 CPUs), contract + golden ~20 s. Plain `pytest -q` still works; `pytest -n N` without
`-m "not serial"` stops with a usage error (serial tests never run in a worker). Owner rule 13 Dec: the Duet chat does
not run the full suite; GitHub CI runs it. Registers: edit `docs/architecture/registers/register_data.py`, then run
`python3 registers/build_registers.py` from `docs/architecture` (the `.xlsx` is rewritten on every run; commit it only
when the data changed).

## 7. Dashboard

https://claude.ai/artifact/VFLfcZ4Kb7UVQu3Aw6zmYn (slug e4c06a29-fd19-4f31-ac44-bce4c84bcc9b); generator
`tools/dashboard/status.py`. Datasets `tasks, decisions, gates, graph, phases, reviews, blockers`; the page reads
`datasets/<id>.source.url` — upload new JSON, then set `source.url` after the upload returns.

## 8. Standing owner instructions

- Full prompts for other tools; full merge steps and links; decisions asked explicitly in plain words with impact.
- Never invent manufacturer/standard data (FIXTURE). UNKNOWN is never defaulted. Never force-push or rewrite history.
- Update this handoff after every major step. Suggest a new chat whenever it saves usage.
- No Codex: every review is done by a separate independent Claude agent (DR-061).
- Usage: parallel agents allowed where justified (9 Dec 06:17); avoid waste.

## 9. Notes

- GitHub GraphQL is blocked from Claude sessions; use `gh api repos/...` (REST).
- Migration 0006's data-present guard needs a migration login that bypasses RLS.
- Agents sharing a machine: never `pkill -f pytest` (kills other agents' runs).
