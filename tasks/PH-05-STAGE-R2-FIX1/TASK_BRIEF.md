# PH-05-STAGE-R2-FIX1 — task brief (follow-up after PH-05 stage review R2)

Branch `task/PH-05-STAGE-R2-FIX1` from `main` `0725bd3` (PR #104: `dev/PH-05` merged into `main`, 2026-12-18 15:50 IST;
`dev/PH-05` head `2962f4f` is contained in it). Pull request into `main` (the owner merges `main` pull requests).
ADR-094 naming rule A (fix of a stage review after merge). Brief written by the coordinator (cloud session,
2026-12-18) from `tasks/PH-05/STAGE-REVIEW-R2.md` §6, §9, §10 and the owner's answers to its card.

## Owner decisions (all answered; no new question before building)

| # | Question | Answer (owner, 2026-12-18, cloud chat) |
|---|---|---|
| Q-1 (FND-018) | A-53 "tag writer" vs built "writer of an ASIL change" | **(a) as built**; records only (ADR-092 note, row A-53). Recorded as A-60. |
| Q-2 (FND-023) | Approve as built fix-round N-02, N-05 … N-08, N-10 … N-14 and WP-05-001-CORE-FIX1 N-06 | **(a) approved as built**. Recorded as A-61. |
| Q-3 | Merge now, Minors as one follow-up task | **(a)**; PR #104 merged. Recorded as A-62. |

## Scope

| Item | Finding | What to do |
|---|---|---|
| 1 | FND-019 | Tests: `auth_mode` cannot be changed **to** `LOCAL_SINGLE_USER` (plant N04); the 0031 backfill covers an `IN_REVIEW` design (plant N05). |
| 2 | FND-020 | Test: the blocker lines name exactly the design's untracked CONTENT kinds (plant N07), also in a Mode B design with a structure and no tag and no requirement (plant N08). |
| 3 | FND-021 | Tests: `needed_for_release` on an untagged requirement (plant N33); the service's `details` on the approval refusal (plant N30); a vitest case: a round that never was independent gets no "Not independent now" mark (plant UG). |
| 4 | FND-018 | ADR-092 dated note; A-53 row clarified (A-60). |
| 5 | FND-022 | (a) an independent task review of `PH-05-TESTGAP` written into its folder; (b) stale PROPOSED words (OI-220, OI-222, RC-205, RC-208, ADR-095 row and file, `ci.yml`, `e2e-second-person.compose.yml`); (c) register row for N-09 (OI-224); (d) ADR-092 note on the 0031 head comment (the merged migration stays); (e) A-60 … A-62 and a pointer line in `OWNER-ANSWERS-R1.md`; (f) `tasks/PH-05-STAGE-R1-FIX1/STATUS.md`. |
| 6 | FND-023 | Statuses APPROVED (A-61) in the three `DECISIONS.md` files (WP-05-003-UI N-05 closed by N-08). |
| 7 | FND-024 | Nothing to do (observation); CI vitest is watched. |

Not in scope: no product-code or migration change (Q-1 (a)) — except the child-draft copy retry the owner asked for
after PR #105's CI (`DECISIONS.md` N-01); the browser test's Mode B design with a structure
(FND-020 last sentence) is left as an observation — the per-kind lines are pinned in the database test against the real
server routes and in vitest.

## Known bug types (shared tests)

The planted defects of the stage review that survived (N04, N05, N07, N08, N30, N33, UG) are the bug types; each new
test is checked by re-planting its defect (RESULT_r1.md).

## IDs

Register: OI-224 (used). Next free after this task: migration 0032, OI-225, RC-209, ADR-096.

## Tests (ADR-091)

ruff; `tests/db/test_ph05_stage_r1_fix1.py`; `ui/src/wt3.ph05.test.tsx`, tsc; `tests/contracts tests/golden`;
`python3 tools/dashboard/status.py <tmp>`. Full suite in CI on the pull request.
