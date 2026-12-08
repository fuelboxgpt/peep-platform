# S2-REL — result, round 2 (response to REVIEW_claude_S2REL_r1)

| Field | Value |
|---|---|
| Review answered | `REVIEW_claude_S2REL_r1.md` (REWORK_REQUIRED: 0 BLOCKER, 1 MAJOR, 6 MINOR, 5 OBS) |
| Tests | 2,277 passed + 267 skipped locally (after round 2); 9 new tests for the findings; UI 30 unit tests; ruff clean; OpenAPI regenerated |

## 1. Findings and fixes

| ID | Severity | Fix | Test |
|---|---|---|---|
| PR-S2REL-001 | MAJOR | Lockfile verification now checks section C: every pinned method's stored manifest must still give the pinned and the registered `method_hash`, and the plan's resolutions must name exactly the pinned method versions (WP5 port `method_pin_findings`, called by WP2 under WP5's role). New flag `method_hashes_ok` in the verification report, the API and both screens; a mismatch is LOCKFILE_INTEGRITY_FAILURE with quarantine and security event. Replay keeps running the methods the resolutions name — now verified equal to section C before any re-run. The packet's integrity list had left method hashes out: recorded in RC-086 | `test_a_tampered_method_manifest_fails_integrity_before_replay`, `test_a_resolution_that_differs_from_section_c_fails_integrity` |
| PR-S2REL-002 | MINOR | An integrity error raised inside the verification (for example a deleted header) now takes the same quarantine + report + `SECURITY:` audit path | `test_a_missing_lockfile_header_quarantines_and_audits` |
| PR-S2REL-003 | MINOR | New outcome **PARTLY_REPLAYED**: when a run cannot be compared (plan not in the frozen content, or a FAILED run with no stored output), the outcome is never plain REPRODUCED; the screen says so. The AIB §7.2 item 4 difference is recorded as RC-085 | `test_a_run_with_another_plan_makes_the_replay_partly_replayed` |
| PR-S2REL-004 | MINOR | A FAILED run reproduces only by failing again for the same reason (stored failure text compared); otherwise it is NO_STORED_OUTPUT (listed, outcome PARTLY_REPLAYED), no longer NOT_REPRODUCED. Each run entry says whether the passing freeze named it (`named_by_freeze`) | `test_an_old_failed_run_does_not_make_the_replay_not_reproduced` |
| PR-S2REL-005 | MINOR | Differences are appended, so a kernel note survives the tolerance path | `test_a_kernel_note_is_kept_on_the_tolerance_path` |
| PR-S2REL-006 | MINOR | Both missing tests added | `test_p7_fails_when_the_run_ran_on_other_software_than_section_e`, `test_the_release_check_stores_nothing` |
| PR-S2REL-007 | MINOR | Registers: RC-083 (replay writes a report, not replay runs; WP2 operation vs WP5 I-12/I-9; new tables not in M_data), RC-084 (section E table: FK to the header, BLAS not pinned, added columns), RC-085, RC-086 — all open for the owner. The DR-058 citation is corrected in the replay docstring and in N-09 below (DR-058 allows replay on FROZEN; the build writes no run rows by choice) | registers-in-sync tests |
| PR-S2REL-008 | OBS | The refusal panel says "already quarantined; nothing new was recorded" for a revision quarantined before, and "now quarantined, security event recorded" otherwise | — |
| PR-S2REL-009 | OBS | Recorded in RC-086 (verification on load reports but does not quarantine, as since S1) | — |
| PR-S2REL-010 | OBS | A within-tolerance run states "output hash differs; method outputs within tolerance, rule results and assessment identical" | updated `test_a_difference_within_the_method_tolerance…` |
| PR-S2REL-011 | OBS | The re-runs now happen in a savepoint that is rolled back, as the packet says | XS2 test still counts one run |
| PR-S2REL-012 | OBS | `INSTANTIATION_ENGINE_VERSION` moved below the imports | — |

## 2. Proposals changed since round 1

| ID | Now |
|---|---|
| S2REL-N-08 | Replay inputs as before; a run that cannot be re-run from the frozen content (PLAN_NOT_IN_FROZEN_CONTENT) or a FAILED run that does not fail again for the same reason (NO_STORED_OUTPUT) makes the outcome PARTLY_REPLAYED (RC-085) |
| S2REL-N-09 | Comparison as before, differences appended. DR-058 allows replay on a FROZEN revision; the build chooses to write no run rows (re-runs in a rolled-back savepoint) and stores one replay report (RC-083) |
| S2REL-N-15 (new) | Verification checks section C method hashes and resolutions (AIB §7.2 item 3); flag `method_hashes_ok` added to the verification report (API field, default true for compatibility) |

All other proposals S2REL-N-01…07, -10…14 stand as in `RESULT_r1.md` §4.

## 3. Round 2 (`REVIEW_claude_S2REL_r2.md`: ACCEPT; 1 MINOR, 2 OBS) — all fixed before the owner card

| ID | Fix | Test |
|---|---|---|
| PR-S2REL-013 | A FAILED run without stored evidence whose inputs differ from the frozen content is NO_STORED_OUTPUT (outcome PARTLY_REPLAYED), no longer NOT_REPRODUCED | `test_a_failed_run_before_an_input_change_is_not_compared` |
| PR-S2REL-014 | PARTLY_REPLAYED wording: "at least one calculation could not be compared; every calculation that was compared reproduced" | — |
| PR-S2REL-015 | When the verification stops with an error, the failed part is false and the parts not reached are null ("not checked") in the report and the screen; the code choice reads only a false structure flag | `test_a_missing_lockfile_header_quarantines_and_audits` (null flags) |
