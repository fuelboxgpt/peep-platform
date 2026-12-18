# PH-05-STAGE-R2-FIX1 — response to task review r1 (REWORK_REQUIRED)

Review: `REVIEW_claude_PH-05-STAGE-R2-FIX1_r1.md` (independent, on `dd5fddb`). Author: coordinator, 2026-12-18.
No product code or migration changed in this round either.

| Finding | Response | Evidence |
|---|---|---|
| 001 MAJOR (N30 as worded in stage review §5.3 survives) | FIXED. New test `test_k1_an_approver_who_writes_the_asil_after_the_round_is_refused_by_the_service`: the approver writes the ASIL **after** the round, so is not in the round's `author_ids` but is an author now; the refusal must carry the service's `details`. | Plant "service checks only the round's stored authors" (`authors = set()` before the round union in `create_approval`): KILLED. The author's coarser N30 form: still KILLED. |
| 002 MINOR (UG on the V-model board alone survives) | FIXED. Vitest "FND-021: the board gives no 'not independent now' mark to a latest round that never was independent" (VModel page). | Reviewer's plant U01 in `StageBoard.tsx`: KILLED. Full vitest 218 passed; tsc 0. |
| 003 MINOR (PROPOSED sweep incomplete) | FIXED. ADR-095 §4 heading and a dated note (N-06 approved, A-61; the old sentence kept); ADR-095 register decision text; RC-206 (N-13, A-61); the pointer in `OWNER-ANSWERS-R1.md` now names RC-206 and says RC-208 rests on N-16 and OI-222 on N-01. Registers rebuilt. | `tests/contracts tests/golden` 1092 passed, 2 skipped. |
| 004 MINOR (no SUPERSEDED design in the upgrade test) | FIXED. `test_p5_…` adds a SUPERSEDED design (superseded by the FROZEN one) with a tag change; it gets its `ASIL_CHANGED` row (N-12). | Plant "backfill skips SUPERSEDED" (R02): KILLED. |
| 005 OBSERVATION (union with the round's stored authors) | No change (older code; pre-0029 rounds only), as the review says. | — |
| 006 OBSERVATION | Noted. | — |

PH-05-TESTGAP review 001 (MINOR: the type, time and writer conditions of the trace-link copy check are not pinned) is an
owner question in that review; not built until the owner answers.

Tests run: ruff check `src tests migrations tools` pass; `tests/db/test_ph05_stage_r1_fix1.py` 27 passed;
`tests/contracts tests/golden` 1092 passed, 2 skipped; vitest full 218 passed; tsc 0; dashboard generator ran.

## Round 2 (review r2 ACCEPT_WITH_OBSERVATIONS) and the owner's answer A-63

| Finding | Response | Evidence |
|---|---|---|
| r2 008 MINOR (one ASIL writer per item in the upgrade test) | FIXED (same class as PH-05-TESTGAP 001, which the owner chose to close now): `test_p5_…` adds an earlier ASIL change by the author on the same item; both writers get `ASIL_CHANGED`. | Plant P09 (`DISTINCT ON (x.entity_id)` in the 0031 backfill): KILLED. |
| r2 007 OBSERVATION | ADR-095 §4 sentence now past tense ("These stayed PROPOSED …"). | — |
| PH-05-TESTGAP 001 (A-63) | `test_tc_plt_579_…`, see `tasks/PH-05-TESTGAP/RESPONSE_r1.md`. | T1, T2, T4: KILLED. |

## Round 3 (review r3 ACCEPT_WITH_OBSERVATIONS)

| Finding | Response |
|---|---|
| 009 OBSERVATION (time compared one way survives) | `test_tc_plt_579_…` adds an "earlier time" case (−1 µs). |
| 010 OBSERVATION (r2 008 taken as option (a) without an owner answer) | Owner confirmed (A-64, 2026-12-18). |
| 011 OBSERVATION (STATUS "Next" line; test name in the A-63 answer cell) | STATUS updated; the A-63 cell now holds the owner's words only, the test name moved to "Where recorded". |

## Round 4 (review r4 ACCEPT_WITH_OBSERVATIONS, commit 464b7ca)

| Finding | Response |
|---|---|
| r4-001 MINOR (average wait misstated) | FIXED in `DECISIONS.md` N-01: at least ~0.78 s, average ~1.55 s, at most ~2.3 s when every try fails. |
| r4-002 OBSERVATION (steady writers still win; audit row last) | Recorded in `DECISIONS.md`; writing the audit row first is the next option if CI stays red, for the owner to decide. |
| r4-003 MINOR (isolation restore, retry only on serialization failure not pinned) | FIXED: the refusal case asserts the isolation level is restored; new `test_013_only_a_serialization_conflict_is_retried`. Plants M5 (isolation not restored) and M12 (retry any `OperationalError`): KILLED. |
| r4-004 OBSERVATION (no deadline check between tries) | No change: at most ~2.3 s of waits inside the call's 60 s budget; `_copy` checks the deadline on the next try. |
| r4-005 OBSERVATION (STATUS tests line; brief scope sentence) | FIXED. |
