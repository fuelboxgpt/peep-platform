# S4-LDR — owner decisions

To be asked on one question card before the build (`tasks/README.md` §"Process from S4" step 2). Questions as written in `TASK_BRIEF.md` §3. Brief status: OWNER DECISIONS ANSWERED (2026-12-13): all options (a).

Already decided, not asked again: two-pass loading with a test that publishes a package in both orders (OI-155 option (a), owner 2026-12-11, S4-LOUT end-of-task card; S4-TOPO Q3 (a), owner 2026-12-12).

| Q | Owner answer (date) | What is built (filled from the answer; shown: the recommended option (a)) |
|---|---|---|
| Q1 | **(a)** — owner, 2026-12-13 01:33 IST (chat: "I accept all recommended (a) options on both cards … S4-LDR: Q1 = a, Q2 = a, Q3 = a") | (a) S4-LDR uses DR-084, OI-192…193, RC-192…193, no migration; S4-FIX gets DR-086 and keeps OI-194…196, RC-194…196, migration 0029 (`S4_PLAN.md` §4 corrected when its brief is written) |
| Q2 | **(a)** — owner, 2026-12-13 01:33 IST (chat: "I accept all recommended (a) options on both cards … S4-LDR: Q1 = a, Q2 = a, Q3 = a") | (a) a member terminal with no stored row is refused with PACKAGE_SCHEMA_INVALID and a JSON path, never a TypeError; one test with tampered stored content |
| Q3 | **(a)** — owner, 2026-12-13 01:33 IST (chat: "I accept all recommended (a) options on both cards … S4-LDR: Q1 = a, Q2 = a, Q3 = a") | (a) the S4-LOUT file-order guard test stays, docstring corrected; the any-order test is added beside it |

Proposals the builder makes while building (N-xx) are added below and asked on a card at the end of the task.

| N | Proposal (PROPOSED, builder 2026-12-13) | Options (recommended first) | Impact |
|---|---|---|---|
| S4LDR-N-01 | How the "only the loader changed" check of KB-4 (AC-5) stays true after merge. The brief names `git diff --name-only 28a630b..HEAD`; once later tasks are merged that diff also holds their changes, and the CI checkout is only two commits deep, so the commit `28a630b` is not there. Built: (1) the byte check of every package file, every migration file and the S4-LOUT build script, recorded from `28a630b`, runs everywhere (later tasks may add files, never change these); (2) the commit check reads only the commits whose subject starts with `S4-LDR:` and is skipped, with its reason, where that history is not in the checkout. The full `28a630b..HEAD` diff is quoted once in `RESULT_r1.md`. | (a) as built; (b) a test on the literal `28a630b..HEAD` diff (fails on the first later task that changes `src/`, and cannot run in CI); (c) the byte check only | (a) a lasting guard, the commit half runs locally and in a full clone only; (b) breaks later tasks; (c) a changed `src/` file outside the loader would only be visible in the review |

## Owner answers on the builder proposals

| N | Owner answer (2026-12-13) | What is built |
|---|---|---|
| S4LDR-N-01 | **(a)** — owner, 2026-12-13 17:57 IST (Duet chat: "`S4-LDR`: `S4LDR-N-01 = (a)` (as built).") | (a) as built: the byte check of package files, migration files and the S4-LOUT build script runs everywhere; the commit check reads only `S4-LDR:` commits and skips only where git history is missing (tightened in round 1, PR-S4LDR-002) |
