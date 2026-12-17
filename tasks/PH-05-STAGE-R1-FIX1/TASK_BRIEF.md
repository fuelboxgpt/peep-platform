# PH-05-STAGE-R1-FIX1 — task brief (fix round after PH-05 stage review R1)

Branch `task/PH-05-STAGE-R1-FIX1` from `dev/PH-05` `c73f0bc` (after PR #100). Pull request into `dev/PH-05`.
Brief written by the coordinator (cloud session, 2026-12-18) from `tasks/PH-05/STAGE-REVIEW-R1.md` and the owner's
answers A-52 … A-59 (`tasks/PH-05/OWNER-ANSWERS-R1.md`). ADR-094 naming rule A (fix round of a stage review).

## Sources

- `tasks/PH-05/STAGE-REVIEW-R1.md` — findings FND-001 … FND-017 (read each finding row in full; file and line refs
  there are authoritative for where to change).
- `tasks/PH-05/OWNER-ANSWERS-R1.md` rows A-52 … A-59; ADR-089, ADR-090, ADR-092, ADR-095.
- `tasks/PH-05/STAGE_PLAN.md` (WT-3 "Done when").
- `CLAUDE.md`, `tasks/README.md` (process from S4), ADR-091 (test policy).

## Owner decisions (all answered)

| # | Question | Answer |
|---|---|---|
| A-52 (FND-001, Blocker) | Build the PH-05 browser test against the real server before PH-05 goes to `main`, or waive? | **Build it** (owner, 2026-12-18, cloud chat, option "Build it"). Not yet in `OWNER-ANSWERS-R1.md`: record it there in this task. |
| A-53 (FND-002) | May the person who sets or lowers an ASIL review or approve that item? | **No; one person may hold several roles.** The tag writer counts as an author (migration 0031 + service change); one person may still be reviewer, approver and safety manager of one item. |
| A-54 (FND-003) | What blocks a Mode B release? | **Every Mode B release is blocked while content of the 14 kinds without a change producer exists in the design** (A-34 / A-45): one gate condition + test. |
| A-55 (FND-004) | Standard packages not pinned in lockfile section A | **Next phase; record now**: register row now, `standards.py` docstring corrected now. |
| A-56 (FND-007) | Should the database refuse a change of `auth_mode` after creation? | **Yes**: record `auth_mode` once (trigger in migration 0031) + test. |
| A-57 | UI N-03, N-04, N-06, N-07 (WP-05-003-UI) and FIX1 N-01 … N-05 | **APPROVED as built**: set them APPROVED (owner, 2026-12-17, A-57) in the two `DECISIONS.md` files; FIX1 N-06 rationale corrected (item 7). |
| A-58 | "No creatable install can use Mode B" at PH-05 exit | **Yes, by design** (A-19, A-22): one sentence in the install guide (HANDOFF is updated by the coordinator). |
| A-59 | Which Minors? | **All Minors FND-005 … FND-017 in this fix round.** |

## Scope

| Item | Finding | What to build |
|---|---|---|
| 1 | FND-001 | A PH-05 browser spec under `ui/e2e/` (e.g. `ph05.spec.ts`) that runs in the CI `stack` job against the real container, like `design.spec.ts`. Stage review Q-1 (a): Mode A design — V-model board, review, self-approval refusal or allowed path as built; Mode B with a **second FIXTURE person** — refusal texts and sign-off. Set up the second person and roles through the real public paths (install commands / API); if a path the test needs does not exist, write an `N-xx` row (PROPOSED) and stop to ask instead of adding a test-only backdoor. Then decide WP-05-003-UI N-05 as an `N-xx` proposal. Must run locally here too (see "Tests"). |
| 2 | FND-002 | Writer of an ASIL set / lowering (tag-change record) counts as an author of the item: cannot be its independent reviewer or approver. Migration **0031** + service change + tests. |
| 3 | FND-003 | Mode B gate (`vmodel.py` `_blockers`, ~160-180): block release while any content of the 14 kinds without a change producer exists in the design, not only tagged items / link sources. One condition + test. |
| 4 | FND-004 | Not built: register **OI** row (next phase: pin standard packages in lockfile section A; check `base_practice`). Correct the `src/peep/knowledge/standards.py:12` docstring ("WT-1 calls it at freeze" is untrue). |
| 5 | FND-007 | `platform.user_account.auth_mode` recorded once: trigger in migration 0031 + test. |
| 6 | FND-005 | UI reads `flagged_for_review` (A-32) (`ui/src/api.ts:246`); assumptions card not hidden wrongly (`ui/src/pages/VModel.tsx:72`). Unit test + covered by item 1. |
| 7 | FND-006 | Test for the reachable A-26 check in `install_roles` (`rbac.py:194`; pre-0029 Mode B variant, TC-PLT-517 setup); correct FIX1 N-06 rationale and ADR-095 line ~50. |
| 8 | FND-008 | Clearer message when `roles` runs before `administrator` on a pre-0029 install (preferred), or one sentence in the install guide. |
| 9 | FND-009 | ADR-092 lines ~220 and ~231 stale after 0030: add a dated note (do not rewrite history). |
| 10 | FND-010 | `packages/standards/iso26262.v2018.json:188` cites `STAGE_PLAN.md:32` (now :34). The package is hash-pinned: prefer **not** republishing — write an `N-xx` row with options (note vs republish as a new version) and the recommended one; do not change the published bytes without owner approval. |
| 11 | FND-011 | `asil_basis` reported ASSIGNED while ASIL level is UNKNOWN (`vmodel.py:101-106`): UNKNOWN is never defaulted — report it as UNKNOWN / not assigned; check the contract text and OpenAPI; test. |
| 12 | FND-012 | Install guide line ~94 vs `install_administrator` (audit event): make code and guide agree (say which you chose in `N-xx`). |
| 13 | FND-013 | Records: ADR-091 status text after A-13 (and its register row); install guide adds the `python -m peep.knowledge.standards` step; A-58 sentence in the install guide; A-52 answer in `OWNER-ANSWERS-R1.md`; A-57 statuses (above). |
| 14 | FND-014 … FND-017 | Tests that kill the surviving planted defects M02, M03, M14, M18 (an `account_kind = 'AI'` account), M21, M23, as described in those finding rows. |

## Known bug types (shared tests written first, through the real public path)

| # | Bug type | Shared test (file — the builder names the test functions) |
|---|---|---|
| K1 | The ASIL tag writer can still review or approve the item (service or database) | `tests/db/test_ph05_stage_r1_fix1.py` |
| K2 | A Mode B release passes while untracked content of one of the 14 kinds exists in the design | `tests/db/test_ph05_stage_r1_fix1.py` (or the existing vmodel gate test file) |
| K3 | `auth_mode` of a user account can be changed after creation | `tests/db/test_ph05_stage_r1_fix1.py` |
| K4 | `asil_basis` reports ASSIGNED for an UNKNOWN level | API test in `tests/api/` |
| K5 | UI hides the assumptions card or ignores `flagged_for_review` | `ui/src` unit test + `ui/e2e/ph05.spec.ts` |
| K6 | Planted M02, M03, M14, M18, M21, M23 survive | the new tests of item 14 (re-plant each; all KILLED) |

## IDs you may use

Migration `0031` (one head after it). Register rows: **OI-219 … OI-225**, **RC-205 … RC-209**. Decisions in this task:
`N-01 …` in `tasks/PH-05-STAGE-R1-FIX1/DECISIONS.md`. No new ADR unless an `N-xx` needs one — then ask (next free
ADR-096). Check approved ADRs before offering an ID.

## Tests (ADR-091; cloud session)

- Before each commit: `ruff check src tests migrations tools` and the test files of this task's area, against a local
  PostgreSQL 16 here (the cloud workspace has `psql`, `pg_ctl` under `/usr/lib/postgresql/16`, and Docker). Quote the
  summary lines in the commit message and in `RESULT_r1.md`.
- Also run: `openapi --check` (if contracts change), register build + duplicate check, migration chain one head, the
  PH-05 DB/API test files, `tests/contracts`, `tests/golden`, `ui` unit tests, and the new e2e spec against a locally
  started stack if Docker allows (else say so, CI runs it in the `stack` job).
- The **full suite runs in CI on the pull request** (owner rule, ADR-091); do not try to run it here to completion
  unless it is quick.

## Cloud working rule (owner, 2026-12-17)

- Commit on `task/PH-05-STAGE-R1-FIX1` freely. Push (`git -c push.negotiate=true push -u origin task/PH-05-STAGE-R1-FIX1`)
  only at **step boundaries** (shared tests written; build done and tests pass; result written).
- Keep `tasks/PH-05-STAGE-R1-FIX1/STATUS.md` (5–10 lines: step, last update IST, tests run, blockers, next) and update
  it only inside those commits.
- **Do not open a pull request** and never merge; the coordinator opens it after the independent review.

## Hand-over

`RESULT_r1.md` with the pre-hand-over checks (self-check, probes, planted-bug table, test summaries). Hand back: branch,
head commit, result path, and any `N-xx` rows needing the owner.
