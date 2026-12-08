# S2-RUN-a — independent Claude review r2

Reviewer: independent Claude agent (review only), 2026-12-08. Diff `63f806c..4261cb2` (fixes `dc9efa9..4261cb2`), PR #29.
Verdict: **ACCEPT**. All r1 findings PR-S2RUNA-001…010 closed (failure scenarios re-run). Reviewer runs: new tests 34
passed; full suite 2180 passed, 267 skipped; probes for huge numbers, binds, PUT keys, stale + UNKNOWN freeze.

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| PR-S2RUNA-011 | NOTE | DIRECT bind check resolved `self` against the stage root even for OBJECT-scoped rules; docstring overstated | Fixed: DIRECT only to STAGE-scoped rules (ALLOCATION_TARGET_INVALID otherwise; test with TC-06); docstring corrected |
| PR-S2RUNA-012 | NOTE | WP5 prefers pinned definition versions, WP3 does not | Recorded as discrepancy with S2R-N-13 (RESULT_a_r2 §3); WP3 alignment before the run reads inputs (PR b) |
| PR-S2RUNA-013 | NOTE | Blocking flag lost in the API and in stored P1 findings | Fixed: `blocking` list in AllocationOut; non-blocking notes start with `NOTE: ` |
| PR-S2RUNA-014 | NOTE | PUT body-key check before the existence lookup (422 before 404) | Kept as is (harmless, reviewer agrees) |
