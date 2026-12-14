# OPS-OI196 — result r1 (author)

Commit `5f1c5e3` on `task/OPS-OI196` (base main `a2166f7`). Owner answer 2026-12-15: fix OI-196 before S4-REVIEW.

## Change
`--no-merges` added to the `git log --grep=^S4-<TASK>:` call of the change-set test in all nine S4 package test files
(`tests/contracts/test_s4{bat,dcdc,fix,ldr,np,npcw,rec,topo,var}_packages.py`). Nothing else in code, packages,
contracts, migrations. Records: this file, the brief, the review, OI-196 row (FIXED, PROPOSED closed), dashboard rows,
handoff.

## Checks (author)
| Check | Result |
|---|---|
| Nine change-set tests, full-history checkout (`is-shallow-repository` = false) | 10 passed (`-k change`) |
| Same on main without the fix | S4-FIX fails on merge commit `cf442ae` (OI-196 reproduced) |
| Planted non-merge `S4-FIX:` commit adding a package file and editing `src/` | still FAILS (fix does not hide real mixed commits) |
| Full suite `tools/ci/run_tests.sh 2` on `5f1c5e3` | 3614 passed, 267 skipped (44 min 37 s) + serial 3 passed, exit 0 |

The first full-suite attempt was stopped at ~63 % by the session's background time limit (not a test failure); the
second run above is complete.

## Independent review
`REVIEW_claude_OPS-OI196_r1.md`: **ACCEPT_WITH_OBSERVATIONS** (no CRITICAL/MAJOR/MINOR; observations PR-OPS-OI196-001…005;
12 planted defects across all nine tasks, all killed; contracts+golden 822 passed). PR-005 corrects the brief: none of
the other eight tests selects a merge today, so the change there is preventive. Two owner questions (CI fetch depth;
a later task for silent skips and subject-only matching) are put to the owner with the merge.
