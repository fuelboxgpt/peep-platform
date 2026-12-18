# Review — PH-05-STAGE-R2-FIX1 — commit 464b7ca (child-draft copy retry with backoff, N-01, OI-225) — round 4

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (task-reviewer, Opus), no part in the authoring (DR-061), 2026-12-18 |
| Reviewed branch / commit | `task/PH-05-STAGE-R2-FIX1` at `464b7ca`; this round reviews only `git diff 5784e92 464b7ca` (worktree `/tmp/rev-r4`, PostgreSQL `/tmp/pg` port 5544) |
| Inputs read | the diff 5784e92..464b7ca and every changed file: `src/peep/revision/service.py` (full `create_draft`, `_copy`, `_audit`), `tests/db/test_s1_rework.py` (test_013 and the new backoff test, fixture `r`), `tasks/PH-05-STAGE-R2-FIX1/DECISIONS.md`, `STATUS.md`, `RESULT_r1.md` §6 (read after my runs), register row OI-225 (`register_data.py`, `Open_issues.csv`, `T_governance.md`). Touched files: `src/peep/db/session.py` (`unit_of_work`, `as_module`, `CONSTRAINT_CODES`: what the retry loop runs in and which errors it maps), `src/peep/shared/context.py` (`with_budget`, `check`: time budget of the call), `src/peep/api/routes/revisions.py` (`create_draft` route: the only caller), `src/peep/api/deps.py` / `app.py` (one connection per request: does an isolation leak outlive the call), `migrations/sql/0001_platform_ws_wp2_baseline.sql` `tr_audit_chain` (the `audit_chain_head` row lock that conflicts), `tests/db/conftest.py` (`database` DSN for the probe's second connection), `tests/db/test_revision.py` (`R`, test set of the area). Also `TASK_BRIEF.md`, `CLAUDE.md`, `tasks/README.md` (probe types), the review template. |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | full suite | not run (2 CPUs; the coordinator's instruction: CI runs it). Instead: `pytest -q tests/db/test_s1_rework.py tests/db/test_revision.py` → `94 passed in 41.85s`; `pytest -q -n 2 tests/contracts tests/golden` → `1092 passed, 2 skipped, 2 warnings in 47.87s`; `-k test_013` → `4 passed, 59 deselected` |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates (all upper-case lists of `register_data.py`) | `515 ids; dups: []`; OI-225 once in the CSV and once in `T_governance.md` |
| 5 | migration chain | no migration in this commit; last file `0031_ph05_stage_r1_fix1.sql` unchanged |

## Known bug types (from the brief and this round)

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| copy gives up too early under concurrent writes (this round, N-01) | `test_013_a_serialization_conflict_in_the_copy_is_retried_then_refused[1/5/6]` | 3 passed | `COPY_ATTEMPTS = 3` (M3) | yes, 3 failed |
| wait formula wrong | `test_013_the_copy_backoff_grows_and_is_jittered` | passed | no jitter (M4), linear growth (M7) | yes, 1 failed each |

## Probes (P1…P8)

Throwaway probe `tests/db/test_zz_probe_r4.py` in the worktree only (deleted afterwards): a frozen parent from the
`R` fixture, then `RevisionServiceImpl.create_draft(parent=…)` on the test connection while a second thread on its own
connection (same database, same tenant) commits `platform.audit_event` rows through `RevisionServiceImpl._audit` in
`unit_of_work` — the same `audit_chain_head` row lock as in CI. "old" = `COPY_ATTEMPTS` 3 and `_copy_backoff` patched to
a no-op (the code before 464b7ca), "new" = the commit. One `create_draft` per test (one draft per variant:
`ux_one_draft_per_variant`); each test's writer starts at a different phase.

| Probe type | What was tried | Real output | Defect? |
|---|---|---|---|
| P8 seam (audit chain) — no writer | 6 × old, 6 × new | `none old ok=6/6 mean_secs=0.16`, `none new ok=6/6 mean_secs=0.17`; one try each (`tries=1 secs=0.17`): the copy of this fixture takes about 0.1–0.17 s | no |
| P8 — bursty writer (commits every ~20 ms for 1.5 s, then 1.5 s quiet) | 12 × old, 12 × new | `burst1.5on1.5off old ok=2/12 mean_secs=0.45`; `burst1.5on1.5off new ok=12/12 mean_secs=1.13` | no — this is the case the fix addresses, and it works |
| P8 — bursty writer, 0.6 s on / 0.6 s off | 6 × old, 6 × new | `old ok=6/6 mean_secs=0.54`, `new ok=6/6 mean_secs=0.48` | no |
| P8 — steady writer, one commit every ~0.1 s (period ≈ the copy time) | 6 × old, 6 × new | `steady0.1 old ok=0/6 mean_secs=0.35`; `steady0.1 new ok=0/6 mean_secs=2.77` (each `REVISION_CONFLICT tries=6`) | limitation, see PR-…-002 |
| P8 — steady writer, one commit every ~0.3 s | two runs of 12+12 (mode order swapped between runs) | run A: `old ok=12/12`, `new ok=7/12`; run B: `new ok=11/12` (one `REVISION_CONFLICT tries=6 secs=2.84`), `old ok=9/12` (three `tries=3`) | no reliable gain either way; per-try copy time grew from ~0.10 s to ~0.24 s with the test order in the run, which confounds the A/B. See PR-…-002 |
| P6 boundaries — state after a refusal / after success following failures | in every probe trial: `conn.isolation_level` after the call; a success after 5 failed tries | `iso_after=None` in 48/48 lines of the last two runs; `new ok tries=6 secs=2.91` (the reused `rid` inserted cleanly after five rolled-back tries; no unique violation) | no |
| P7 hand re-derivation of the wait totals | Σ 0.05·2^a, a = 0…4, times U(0.5, 1.5) | `mean total 1.55 max 2.325 min 0.775` | records: DECISIONS says "about 0.8 s on average" — that is the minimum (PR-…-001) |
| P1–P5 | not applicable: no input, range, staleness, freeze/replay or migration behaviour changed | — | — |

Code reading of the retry (by the points asked):
- **Transaction state after `SerializationFailure`**: the failure leaves `conn.transaction()` inside `unit_of_work`,
  which rolls back; `unit_of_work` maps only `RaiseException` and `IntegrityError`, so `SerializationFailure` (a
  `TransactionRollback`) reaches the loop unchanged, also when raised at COMMIT. `as_module` does not issue a statement
  on an `INERROR` transaction. The next try starts on an idle connection (the probe's "ok tries=6" confirms).
- **Isolation level**: set once before the loop, restored in `finally` (also on `PortError` and the final
  `REVISION_CONFLICT`). Correct, but no test pins it (M5 survived, PR-…-003). One connection per request
  (`deps.py:59`), so a leak would only affect later calls in the same request.
- **Same `rid` on every try**: safe — each failed try rolls back the revision row, its copied rows and its audit event
  together; nothing of a failed try survives, and test_013[6] asserts no child is left.
- **No wait after the last try**: correct (`raise` before `_copy_backoff`); pinned (M2 killed).
- **Budget**: `with_budget(60)`; worst case 6 tries + ≤ 2.33 s of waits. There is no `ctx.check` at the start of a try
  or after a wait, so a cancelled or expired call still sleeps and starts a new try until `_copy`'s first
  `ctx.check` (after the WP4A copy) — PR-…-004.
- **Idempotency of the route**: unchanged. The server-side retry is atomic per try; a client that repeats the POST after
  a success gets `REVISION_CONFLICT` from `ux_one_draft_per_variant` (pre-existing, same code as the conflict).

## Planted defects (reviewer's own, each alone, restored with `git checkout -- src/peep/revision/service.py`)

Tests run for each: `tests/db/test_s1_rework.py tests/db/test_revision.py` (94 tests).

| # | Defect planted | KILLED / SURVIVED | Result |
|---|---|---|---|
| M1 | `_copy_backoff(attempt)` call removed | KILLED | 3 failed, 91 passed |
| M2 | wait also after the last try (backoff before the `if attempt == COPY_ATTEMPTS - 1` check) | KILLED | 3 failed |
| M3 | `COPY_ATTEMPTS = 3` | KILLED | 3 failed |
| M4 | no jitter (`* random.uniform(0.5, 1.5)` removed) | KILLED | 1 failed |
| M5 | isolation not restored (`self.conn.isolation_level = old_iso` → `pass`) | **SURVIVED** | 94 passed (PR-…-003) |
| M6 | `COPY_BACKOFF_S = 0.5` | KILLED | 1 failed |
| M7 | linear growth `(2 * attempt)` | KILLED | 1 failed |
| M8 | jitter range `uniform(0.5, 2.0)` | KILLED | 1 failed |
| M9 | `_copy_backoff(attempt + 1)` | KILLED | 3 failed |
| M10 | never refuses: `if attempt == COPY_ATTEMPTS:` (loop ends, returns the id of a revision that does not exist) | KILLED | 1 failed |
| M11 | `break` removed after a successful try | KILLED | 3 failed |
| M12 | retry widened to `except psycopg.OperationalError` | **SURVIVED** | 94 passed (PR-…-003; widening, no test of a non-serialization error) |

## Author's pre-hand-over check re-run (RESULT_r1.md §6, read after the runs above)

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| "ruff … pass" | `All checks passed!` | yes |
| "`tests/db/test_s1_rework.py tests/db/test_revision.py tests/db/test_ph05_stage_r1_fix1.py` 121 passed" | `121 passed, 1 warning in 65.89s` | yes |
| test_013 "1 and 5 failures succeed, one wait per failed try; 6 failures REVISION_CONFLICT, five waits, no child" and the formula test | `-k test_013` 4 passed; M1/M2/M3/M4/M9 killed | yes |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-PH-05-STAGE-R2-FIX1-r4-001 | MINOR | `tasks/PH-05-STAGE-R2-FIX1/DECISIONS.md` N-01 | "about 0.8 s on average in all" is wrong: 0.775 s is the **minimum** of the five waits; the expected total is 1.55 s (max 2.33 s, which is right). The owner reads this number when judging the PROPOSED values. | P7: `mean total 1.55 max 2.325 min 0.775` | Write "about 1.6 s on average, 0.8–2.3 s in all (only when all six tries fail)". | — | NEW |
| PR-PH-05-STAGE-R2-FIX1-r4-002 | OBSERVATION | `service.py` `create_draft`; DECISIONS N-01 option (c); OI-225 | The backoff rides out bursts of other writes in the tenant up to about 2 s (probe: 12/12 vs 2/12), but not a sustained writer whose commit interval is close to the copy time (0/6 in both, the new code now fails after ~2.8 s instead of ~0.35 s). The cause is structural: the audit row, and so the `FOR UPDATE` on `audit_chain_head`, comes **last** in the SERIALIZABLE transaction, so any commit of an audited write in the tenant during the whole copy makes the try fail. Whether CI's pattern is bursty is not known from here; the CI `stack` job is the only evidence that the fix removes the failure, and OI-225 already makes "CI stack job green" its closure. Option (c) is smaller than "a larger change to the audit design" suggests: writing the `CREATE_DRAFT` audit row (or locking the chain head) at the start of the transaction would shrink the window to milliseconds, at the cost of making the tenant's other audited writes wait for the copy. | probe table, rows "bursty" and "steady" | None required for this PR. If CI stays red, or as a follow-up, see "Decisions" below. | — | NEW |
| PR-PH-05-STAGE-R2-FIX1-r4-003 | MINOR | `tests/db/test_s1_rework.py` test_013 | No test pins that `create_draft` restores the connection's isolation level after the copy (success and `REVISION_CONFLICT`), nor that only serialization failures are retried. The restore predates this commit but sits in the loop the commit changed, and the reviewer was asked to plant it. | M5, M12 SURVIVED | In test_013, assert `r.conn.isolation_level` equals its value before the call in both branches; optionally one case where `_copy` raises another `OperationalError` once and the call fails at once with one try. | — | NEW |
| PR-PH-05-STAGE-R2-FIX1-r4-004 | OBSERVATION | `service.py` `create_draft` loop | No `ctx.check("create_draft")` at the start of a retry: a cancelled or expired call waits and starts another try until `_copy` checks after the WP4A copy. Bounded (≤ 2.33 s of waits within the 60 s budget). | code reading | Optional: `ctx.check("create_draft")` as the first line of each try. | — | NEW |
| PR-PH-05-STAGE-R2-FIX1-r4-005 | OBSERVATION | `STATUS.md`; `TASK_BRIEF.md` "Not in scope" | STATUS's "Tests run (this commit)" line still lists the previous commit's runs (test_wp05_001_wt1_core + test_ph05_stage_r1_fix1 75 passed, plants T1 T2 T4 P09), not this commit's (RESULT §6: 121 passed). The brief still says "no product-code … change"; the owner's later answer supersedes it and DECISIONS records it, but the brief has no pointer. | diff of STATUS.md; TASK_BRIEF.md | Update the STATUS line; add a one-line dated note to the brief pointing to DECISIONS N-01. | — | NEW |

Records check (owner's answer vs. claims): DECISIONS, OI-225 (register_data, CSV, T_governance) and RESULT §6 say the
fix was approved ("Fix it in this PR", 2026-12-18, cloud chat) and that the numbers N-01 are PROPOSED. Nothing claims
more than that. The DECISIONS text also paraphrases what the recommended option contained ("a short random wait between
tries and a few more tries, a test, one independent review round"); I could not see the card (below).

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| Owner: fix the child-draft failure in this PR | PARTIAL / NOT_VERIFIABLE here | the retry is correct and pinned; whether it removes the CI failure is shown only by the CI `stack` job (PR-…-002) |
| No contract or migration change | MET | openapi up to date; no migration |
| Records: fix APPROVED, numbers PROPOSED | MET | apart from the average in PR-…-001 |

## Validation-claims check

No claim without evidence. RESULT §6 says "The browser test runs in CI (`stack`), where it failed before" — it does
not claim the browser test now passes. The three re-run entries reproduce.

## Items the reviewer could not verify

- The CI logs of PR #105 (the `could not serialize access due to concurrent update` on `platform.audit_chain_head`) and
  the exact wording of the owner's card; taken from DECISIONS and the coordinator's prompt.
- The write pattern of the other Playwright tests in the CI tenant (bursty or steady), which decides whether 6 tries
  with ≤ 2.3 s of waits are enough (PR-…-002). The browser test was not run here.
- The probe's per-try copy time drifted from ~0.10 s to ~0.24 s with the order of tests in a run, so the steady-0.3 s
  A/B numbers are noisy; the burst and the steady-0.1 s results are clear-cut.

## Decisions the reviewer believes need the owner

1. **If the CI browser test still fails with the new retry (or as a later hardening):** how should a child draft avoid
   the audit-chain conflict?
   - (a, recommended only if CI stays red) Write the draft's audit row first in the copy transaction, so the
     tenant's audit chain is locked at the start: the conflict window becomes milliseconds; other audited writes of
     the same tenant wait while a copy runs (about 0.1–1 s for today's designs).
   - (b) Keep the backoff as built and accept an occasional `REVISION_CONFLICT` ("try again") under steady load.
   - (c) Raise the number of tries further: longer worst-case wait, same structural limit.
2. **N-01 numbers** (6 tries, 50 ms base, jitter 0.5–1.5): approve as built, with the average corrected to about 1.6 s
   (PR-…-001), or set others.
