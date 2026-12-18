# PH-05-STAGE-R2-FIX1 — result, round 1

Author: Claude (coordinator, cloud session, 2026-12-18). No product code, no migration changed.

## 1. Tests added (FND-019 … FND-021)

| Finding | Test | What it pins |
|---|---|---|
| FND-019 (N04) | `tests/db/test_ph05_stage_r1_fix1.py::test_k3_an_account_stored_with_another_sign_in_mode_cannot_be_set_to_local` | An account stored with `OIDC` (FIXTURE row) cannot be switched to `LOCAL_SINGLE_USER` by `peep_identity` (`RECORD_IMMUTABLE`). |
| FND-019 (N05) | `test_p5_an_upgrade_from_0030_…` (extended) | A tag change in a design then submitted (`IN_REVIEW`) gets its `ASIL_CHANGED` author row at the upgrade, like FROZEN; REJECTED none. |
| FND-020 (N07, N08) | `test_k2_every_untracked_kind_blocks_also_in_a_design_without_tags_or_requirements` | The `CHANGE_TRACKING_MISSING` lines name exactly the design's CONTENT kinds outside `trace.TRACKED_KINDS`, read from the registry tables by the test (at least two kinds), once with a tagged requirement and once in a Mode B design with a structure only. |
| FND-021 (N33) | `test_pr007_the_sign_off_of_an_untagged_requirement_is_needed_for_release` | The APPROVER sign-off of an untagged requirement is `needed_for_release` (create response and list); after its signer edits the requirement and back it stops counting, stays needed, and `NO_INDEPENDENT_APPROVAL` names it. |
| FND-021 (N30) | `test_k1_the_writer_of_an_asil_change_is_an_author_and_never_its_reviewer_or_approver` (one assertion) | The approval refusal carries the service's `details {"user", "subject"}` (the database refuses with the same code but no details). |
| FND-021 (UG) | `ui/src/wt3.ph05.test.tsx` "FND-021: a round that never was independent gets no 'not independent now' mark …" | `independent: false, independent_now: false` shows neither "Not independent now" nor "Independent when recorded". |

## 2. Planted defects (each re-planted alone, then the file restored)

| Plant | Defect | Result |
|---|---|---|
| N04 | `tr_auth_mode_once` lets a change **to** `LOCAL_SINGLE_USER` through | KILLED (`test_k3_an_account_stored_with_another_sign_in_mode_…`) |
| N05 | 0031 backfill skips `IN_REVIEW` designs | KILLED (`test_p5_…`) |
| N07 | `_untracked_content` leaves out `NET_INSTANCE` | KILLED (`test_k2_every_untracked_kind_…`) |
| N08 | per-kind lines only when the design has a tag | KILLED (`test_k2_every_untracked_kind_…`) |
| N30 | service-side "approver is an author" check of `create_approval` removed | KILLED (`test_k1_the_writer_of_an_asil_change_…`) |
| N33 | `sign_offs_needed` passes no requirements | KILLED (`test_pr007_the_sign_off_of_an_untagged_requirement_…`) |
| UG | `notIndependentNow` marks every round with `independent_now` false | KILLED (vitest FND-021 case) |

## 3. Records (FND-018, FND-022, FND-023)

- A-60 … A-62 and a pointer to the fix round's own owner-answer sections in `tasks/PH-05/OWNER-ANSWERS-R1.md`; row A-53
  gets one clarifying sentence (A-60).
- ADR-092: two notes dated 2026-12-18 (A-60 wording; the 0031 head comment against `trace.copy_rows`, N-04).
- APPROVED (A-61): fix-round N-02, N-05, N-06, N-07, N-08, N-10 … N-14; WP-05-001-CORE-FIX1 N-06; WP-05-003-UI N-05
  CLOSED (overtaken by A-52, closed by N-08).
- Stale PROPOSED words corrected: register RC-205, RC-208, OI-220, OI-222, ADR-095 (row and file status line);
  comments in `.github/workflows/ci.yml` and `tools/ci/e2e-second-person.compose.yml`.
- New register row OI-224 (N-09: correct the `source_ref` line in the next iso26262 package version).
- `tasks/PH-05-STAGE-R1-FIX1/STATUS.md` says DONE.
- FND-022 a: the independent task review of `PH-05-TESTGAP` is written by this task's reviewer into
  `tasks/PH-05-TESTGAP/` (see `STATUS.md`).

## 4. Tests run

ruff check `src tests migrations tools`: pass. `pytest -q tests/db/test_ph05_stage_r1_fix1.py`: 26 passed.
`pytest -q -n 2 tests/contracts tests/golden`: 1092 passed, 2 skipped. vitest `src/wt3.ph05.test.tsx`: 70 passed;
`tsc --noEmit`: 0 errors. `python3 tools/dashboard/status.py <tmp>`: ran. Full suite: CI on the pull request.

## 5. Observations

- FND-024 (one vitest failure under load) not seen here; nothing changed.
- The browser test's Mode B design still has no structure (FND-020 last sentence); not changed, see the brief.

## 6. Round 2 of the build: CI browser test (owner answer "Fix it in this PR", decision N-01, register OI-225)

- `src/peep/revision/service.py`: `COPY_ATTEMPTS` 3 → 6; `_copy_backoff(attempt)` waits 50 ms × 2^attempt × U(0.5, 1.5)
  after each failed try but the last. Nothing else in `create_draft` changed.
- `tests/db/test_s1_rework.py`: `test_013_a_serialization_conflict_in_the_copy_is_retried_then_refused` now runs 1 and 5
  failures (succeeds, one wait per failed try) and 6 failures (`REVISION_CONFLICT`, five waits, no child left); new
  `test_013_the_copy_backoff_grows_and_is_jittered` pins the wait formula and the longest total.
- Tests run: ruff; `tests/db/test_s1_rework.py tests/db/test_revision.py tests/db/test_ph05_stage_r1_fix1.py` 121 passed;
  `tests/contracts tests/golden`. The browser test runs in CI (`stack`), where it failed before.
