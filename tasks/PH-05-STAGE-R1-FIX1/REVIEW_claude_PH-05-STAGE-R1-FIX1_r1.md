# Review — PH-05-STAGE-R1-FIX1 — deliverables (fix round of the PH-05 stage review R1) — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061), 2026-12-18 |
| Reviewed branch / commit | `task/PH-05-STAGE-R1-FIX1` at `a2b2623`; base `dev/PH-05` at `c73f0bc` (diff `dev/PH-05...task/PH-05-STAGE-R1-FIX1`, 39 files, +1579 / -71) |
| Inputs read | The change set and every changed file. The files the changes touch: `src/peep/revision/trace.py` (`TRACKED_KINDS`, `authors`, `copy_rows`; changed module), `src/peep/revision/state_port.py` (`require_author`, M23 site), `src/peep/revision/service.py` (lines 225-235 child copy of assumptions, 430-450 RELEASE freeze calls `vmodel.release_blockers`; callers of the gate), `src/peep/identity/local.py` (`bootstrap`: what the `app2` `--prepare` step runs, N-01), `src/peep/db/deploy.py` (`prepare`), `src/peep/api/__main__.py`, `src/peep/api/settings.py` (environment the second process reads), `migrations/sql/0001_platform_ws_wp2_baseline.sql` (`tr3_mutability`, `tr2_delete_registry_row`, `tr4_lifecycle`: triggers that fire on the 0031 backfill; REJECTED state), `migrations/sql/0029_ph05_a1_core.sql` (`revision_variant_ever_mode_b`, `account_is_person`; M14 / M18 sites), the live definitions of `wp2.tr_author_check` and the triggers on `wp2.work_product_author` (fire on every 0031 insert), `docker-compose.yml` (the override's base), `tools/install/new_env.py`, `ui/playwright.config.ts`, `ui/src/components/ph05/StageBoard.tsx` and `ui/src/pages/Reviews.tsx` (readers of `asil_basis`), the PH-05 test modules the new tests import (`tests/db/test_wp05_001_wt1_core.py`, `test_wp05_001_core_fix1.py`, `tests/db/conftest.py`, `tests/db/test_api.py::structure`). The brief, `tasks/PH-05/STAGE-REVIEW-R1.md` rows M02, M03, M14, M18, M21, M23 (cited by the brief), `CLAUDE.md`, `tasks/README.md` (probe types). `RESULT_r1.md` read only after my runs and probes below were written down. Nothing else. |
| Outcome | **REWORK_REQUIRED** (one MAJOR: migration 0031 fails on a database that holds a tag change in a REJECTED design; small fix) |

Test policy: per ADR-091 and the coordinator's instruction the full suite was **not** run here (CI runs it on the pull
request). In its place: this task's tests, the PH-05 DB/API test files, `tests/contracts`, `tests/golden`, the ui unit
tests, ruff, openapi check, register duplicate check, migration chain; and the PH-05 browser test against two real API
processes (Docker Hub is blocked here). Own PostgreSQL 16 cluster on port 55491; a fresh detached worktree of `a2b2623`.

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | full suite | Not run (ADR-091; CI). Targeted instead: `pytest -n 6` over `tests/db/test_ph05_stage_r1_fix1.py tests/db/test_ph05_api.py tests/db/test_ph05_contract.py tests/db/test_wp05_001_core_fix1.py tests/db/test_wp05_001_wt1_core.py tests/db/test_wp05_002_standards_api.py tests/api/test_ph05_a1_contract.py tests/api/test_ph05_stage_r1_fix1_contract.py tests/api/test_wp05_001_core_fix1_cli.py tests/contracts tests/golden` → `1246 passed, 9 skipped, 6 warnings in 113.82s (0:01:53)`. This task's two files alone: `24 passed, 1 warning in 19.13s` |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates (all row tuples of `register_data.py`) | `rows 509 duplicates []`; OI-219 … OI-222 and RC-205 each once |
| 5 | migration chain, one head | `heads ['0031']` (ScriptDirectory); `test_the_migration_chain_has_exactly_one_head` passed |
| 6 | ui: `npx vitest run`, `tsc --noEmit`, `eslint .` | `Test Files 8 passed (8)`, `Tests 194 passed (194)`; tsc exit 0; eslint no output |
| 7 | e2e `ui/e2e/ph05.spec.ts` (+ `design.spec.ts`), Chrome channel, against two local API processes on a fresh database, set up with the CI step's exact install commands (`administrator --account-kind PERSON`, `roles …five…`, second process `PEEP_LOCAL_USER_ID=0e2e…0002`, `account-kind … PERSON`) | fresh stack: `3 passed (13.3s)`; second run on the same (non-fresh) stack with design.spec: `7 passed (1.1m)` |

## Known bug types (from the brief)

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| K1 | `test_k1_*` (3) in `tests/db/test_ph05_stage_r1_fix1.py` | passed | 0031: `CREATE TRIGGER tr_change_author …` removed (no author row for a tag change) | Yes — `2 failed`: `test_k1_the_writer_of_an_asil_change_…`, `test_n04_a_child_draft_…` |
| K2 | `test_k2_a_mode_b_release_is_blocked_…` | passed | `vmodel._blockers`: `for kind, n in ():` | Yes — `test_k2_…` failed |
| K3 | `test_k3_the_sign_in_mode_…` | passed | 0031: `IF false THEN` in `tr_auth_mode_once` | Yes — `test_k3_…` failed |
| K4 | `test_k4_…` (API) + `tests/api/test_ph05_stage_r1_fix1_contract.py` | passed | `asil_basis`: `if asil is None:` | Yes — `test_k4_asil_basis_is_not_reported_…` failed |
| K5 | `ui/src/wt3.ph05.test.tsx` K5 cases + `ui/e2e/ph05.spec.ts` | passed | (a) `Assumptions.tsx` `if (!seooc) return null;` (b) `VModel.tsx` back to `b.asil_level === "SEooC" &&` | Yes, both by vitest and by the e2e SEooC test (`toBeVisible() failed`) |
| K6 | the six M-tests | passed | M02, M03, M14, M18, M21, M23 re-planted by me, each alone (my own lines, see the stage review rows) | Yes — all six KILLED, each by its own test (`test_m02_…`, `test_m03_…`, `test_m14_…`, `test_m18_…`, `test_m21_and_fnd_008_…`, `test_m23_…`) |

## Probes (P1…P8, `tasks/README.md`)

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P1 UNKNOWN | **Mode A** variant, design made pre-0029 (profile and level NULL, superuser, FIXTURE); tag QM through the route; board | `MODE A UNKNOWN None None []` (tag response `asil_basis` null, board item null, no blockers) | No (UNKNOWN not defaulted). Wording of N-05 "Mode A stays ASSIGNED" holds only for a known GENERAL_PE profile — PR-…-005 |
| P2 invalid | `UPDATE platform.user_account SET auth_mode='OIDC' …` as the **database superuser** on the second person's account | `ERROR:  RECORD_IMMUTABLE: user account 0e2e0000-…-000000000002: auth_mode LOCAL_SINGLE_USER is recorded once (A-56)` | No |
| P3 change after the fact | Mode B ASIL_D, item ASIL_B; reviewer R (REVIEWER+AUTHOR+APPROVER) reviews, another person signs APPROVER and SAFETY_MANAGER; **then R raises the ASIL to ASIL_C and lowers it back to ASIL_B** (round not stale) | `BEFORE []`; `AFTER blockers ['NO_INDEPENDENT_APPROVAL: V-REQ REQ-RV-001: the reviewer of round 1 is now among the authors (A-53)', 'NO_SAFETY_APPROVAL: … needs a current APPROVED sign-off by a SAFETY_MANAGER who is not an author']`; board item `review_state 'APPROVED'`; `GET /reviews [(1, True, False)]` (independent true, reviewer not in stored author_ids); R's round 2 `REVIEW_INDEPENDENCE_VIOLATION` | Gate correct. Display disagrees with the gate on a round recorded **after** 0031 — contradicts RESULT §6 — PR-…-002 |
| P4 freeze and replay | Not re-run: the change writes no lockfile or hash content. Seam checked instead: `service.py:440-450` applies the gate only to the RELEASE freeze; the e2e SEooC test's WORKING freeze of a Mode B design with structure passed | `3 passed` | No |
| P5 old data and upgrade | Database at 0030 holding one tag-change record (FIXTURE, written as 0030 stored it) in a design of state **DRAFT** / **REJECTED**, then `alembic upgrade head` | `DRAFT UPGRADE OK [('ASIL_CHANGED',)]`; `REJECTED UPGRADE FAILED: RaiseException REVISION_NOT_EDITABLE: revision is REJECTED` (from `tr3_mutability() line 25`, during `cur.execute(SQL…)` of 0031) | **Yes — PR-…-001 (MAJOR)** |
| P6 API boundaries | Second writer PUTs the tag with the **same** ASIL; then reviews | authors after: only the creator's `CREATED` and `ASIL_CHANGED` rows; the second writer's review `201` | No (no ASIL change, no tag-change record, A-53 not triggered) |
| P7 hand re-derivation | Mode B design with the test structure **plus a DESIGN_WIDE context**; gate lines against an independent SQL count of CONTENT registry entities minus the two tracked kinds; and the registry's CONTENT kind list | gate `DESIGN_OBJECT 13, NET_INSTANCE 19, OPERATING_CONTEXT 1, PORT_BINDING 1, PORT_INSTANCE 16, STAGE_CONFIGURATION 3`; SQL `[('DESIGN_OBJECT', 13), ('NET_INSTANCE', 19), ('OPERATING_CONTEXT', 1), ('PORT_BINDING', 1), ('PORT_INSTANCE', 16), ('STAGE_CONFIGURATION', 3)]`; `platform.entity_kind` CONTENT = 16 kinds, minus `REQUIREMENT_REVISION`, `ASSUMPTION_OF_USE` = 14 (A-54) | No |
| P8 cross-feature seam | (a) Child draft of a former SEooC in the browser against the real server (assumptions copy, A-32); (b) a server-side plant in the copy (`flagged_for_review` not set for a non-SEooC child) run through the e2e; (c) the browser set-up path of N-01 read in `identity/local.py::bootstrap` | (a) pass; (b) e2e SEooC test `✘ … toHaveURL failed` — KILLED (the child could not be created); (c) `bootstrap` inserts a second `user_account` with `home_tenant_id` = the existing tenant whenever `PEEP_LOCAL_USER_ID` differs; its docstring says a different configuration for an existing tenant is refused | (c) PR-…-003 |

## Planted defects (reviewer's own, each alone, restored after the run)

Python plants ran `pytest -q -x -n 4` over this task's two files, `test_wp05_001_wt1_core.py`,
`test_wp05_001_core_fix1.py`, `test_ph05_api.py`, `tests/api/test_wp05_001_core_fix1_cli.py`. UI plants ran
`npx vitest run src/wt3.ph05.test.tsx`; R20 also the e2e on the rebuilt page.

| # | Defect planted (one line) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| R01 | 0031 author trigger writes basis `CHANGED` instead of `ASIL_CHANGED` | PH-05 set | KILLED | `test_n04_a_child_draft_keeps_…` |
| R02 | 0031 `tr_review_check`: any author row counts as a content author | PH-05 set | KILLED | `test_n04_an_asil_writer_alone_…` |
| R03 | 0031 backfill `WHERE false AND NOT EXISTS …` | PH-05 set | KILLED | `test_p5_an_upgrade_from_0030_…` |
| R04 | 0031 trigger `BEFORE UPDATE OF display_name` | PH-05 set | KILLED | `test_k3_…` |
| R05 | `trace.content_author_known`: `basis <> 'X'` | PH-05 set | KILLED | `test_n04_an_asil_writer_alone_…` |
| R06 | `trace.copy_rows`: always `INHERITED` | PH-05 set | KILLED | `test_n04_a_child_draft_keeps_…` |
| R07 | `trace.copy_rows`: `bool_or` for `bool_and` | PH-05 set | KILLED | `test_tc_plt_545_a_child_draft_copies_…` |
| R08 | `_untracked_content`: `mutability_class = 'RECORD'` | PH-05 set | KILLED | `test_tc_plt_531_…`, `test_k2_…` |
| R09 | `_untracked_content`: tracked kinds counted too (`(e.kind = ANY(%s)) IS NOT NULL`) | PH-05 set | KILLED | `test_p5_…`, `test_m03_…`, `test_k1_one_person_…` |
| R10 | `independent_now` without `rv.reviewer_id not in self.authors` | PH-05 set | KILLED | `test_p5_an_upgrade_from_0030_…` only (see PR-…-002) |
| R11 | `install_administrator` without its `_audit` line | PH-05 set | KILLED | `test_fnd_012_…` |
| R12 | FND-008 branch `user[2] is not None` | PH-05 set | KILLED | `test_m21_and_fnd_008_…` |
| R13 | `put_work_product_tag` passes profile `'X'` to `asil_basis` | PH-05 set | KILLED | `test_k4_asil_basis_is_not_reported_…` |
| R14 | `_blockers`: reviewer-now-author reason `if False` | PH-05 set | KILLED | `test_p5_…` |
| R15 | `create_review`: back to `if not authors:` | PH-05 set | KILLED | `test_n04_an_asil_writer_alone_…` (service `details`) |
| R16 | `asil_basis`: `level is None` for `profile is None` (blanks Mode A) | PH-05 set | KILLED | `test_k4_asil_basis_follows_a_known_profile_only[QM]` |
| R17 | `_blockers`: link-from-untracked-kind line disabled | PH-05 set | KILLED | `test_tc_plt_534_…` |
| R18 | `Assumptions.tsx`: Edit offered for a flagged row on a SEooC design | vitest | KILLED | `Failed Tests 1` |
| R19 | `Assumptions.tsx`: Add form offered on a non-SEooC design | vitest | KILLED | `Failed Tests 1` |
| R20 | `Assumptions.tsx`: flag badge `false &&` | vitest + e2e | KILLED | vitest `Failed Tests 2`; e2e SEooC `toContainText failed` |
| R21 | `service.py` child copy: `flagged_for_review` not set for a non-SEooC child (server, servers restarted) | e2e on a fresh stack | KILLED | e2e SEooC test (`toHaveURL failed`) |

21 plants, 21 KILLED.

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| Planted K1b (`trace.authors` leaves out `ASIL_CHANGED` rows) KILLED on `306d5c1` | `KILLED \| 1 failed, 9 passed` — `test_k1_the_writer_of_an_asil_change_is_an_author_…` | Yes |
| Probe P2 (`auth_mode` → OIDC refused for the superuser) | `ERROR:  RECORD_IMMUTABLE: … auth_mode LOCAL_SINGLE_USER is recorded once (A-56)` | Yes |
| Probe P6 (`administrator` a second time; `roles` with two accounts) | `refused: ROLE_CHANGE_REFUSED: … only while the tenant has no APPROVER or ADMINISTRATOR` rc=1; `refused: ROLE_CHANGE_REFUSED: … exactly one user account …; the tenant has 2` rc=1 | Yes |
| (extra) Probe P7 counts 13 / 19 / 16 / 3 | the same four counts in my own P7 (plus the two kinds I added) | Yes |
| (extra) RESULT §6 "only rounds stored before 0031 can show the difference" | P3 above: a round recorded after 0031 shows it | **No** — PR-…-002 |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-PH-05-STAGE-R1-FIX1-001 | MAJOR | `migrations/sql/0031_ph05_stage_r1_fix1.sql`, last statement (backfill) | The backfill inserts an author row for **every** existing tag-change record. `wp2.work_product_author` is a RECORD table whose `tr3_mutability` refuses any insert into a **REJECTED** design (`REVISION_NOT_EDITABLE`). A database at 0030 holding one tag change in a design that was then rejected (reachable: tag in DRAFT, `:submit`, `:reject`) cannot upgrade: 0031 aborts, so `--prepare` fails and the app does not start; the migration is forward-only. The author's P5 test covers a DRAFT design only. Impact is limited to databases that ran 0029/0030 (dev/PH-05 builds; nothing of PH-05 is on `main`), which is why the fix is cheap now. | P5 probe: `REJECTED UPGRADE FAILED: RaiseException REVISION_NOT_EDITABLE: revision is REJECTED` (`tr3_mutability() line 25`); `DRAFT UPGRADE OK [('ASIL_CHANGED',)]` | Skip REJECTED designs in the backfill (join `wp2.design_revision` and `state <> 'REJECTED'`; a REJECTED design is terminal — no transition out, no child from it, no review row can be written in it, so no author row is needed there), or state another choice as an N-row. Add the REJECTED case to `test_p5_…`. | — | NEW |
| PR-PH-05-STAGE-R1-FIX1-002 | MINOR | `src/peep/workflow/review.py` `independent_now` (N-03); `RESULT_r1.md` §3.2 P5 and §6 | (a) RESULT says only rounds stored before 0031 can show `independent: true` in `GET /reviews` while the gate counts them out. Not so: after 0031 a reviewer who holds AUTHOR and APPROVER can raise and lower back the ASIL (or change and restore the content) after reviewing; the round stays current, the gate reports `NO_INDEPENDENT_APPROVAL … now among the authors`, while `GET /reviews` says `independent: true` and the board item `review_state: APPROVED` (the review page badge reads the same field). (b) The only test that kills R10 (`independent_now` emptied) is the upgrade test; the post-0031 real path is not tested. The gate behaviour itself is right. | P3 probe output above; R10 killed only by `test_p5_…` | Correct the claim in RESULT. Add a route-level test of the P3 sequence. Whether the review list / board should show the "independent now" state is a contract question — see owner question 2. | — | NEW |
| PR-PH-05-STAGE-R1-FIX1-003 | MINOR | `src/peep/identity/local.py::bootstrap` (not changed by this task, but now load-bearing for N-01); `docs/install/WINDOWS_DOCKER_DESKTOP.md` A-58 sentence | The CI second person (N-01) works because `bootstrap` creates a **new** account in an **existing** tenant whenever `PEEP_LOCAL_USER_ID` differs. Its docstring says the opposite ("A run with a different configuration for an existing tenant is refused"). The same step is open to any operator who starts a second container, or edits `PEEP_LOCAL_USER_ID` in `.env`. That qualifies the new guide sentence "No install that PEEP can set up today can use Mode B". N-01 is not a back door in the sense of the brief (no product code, no SQL rows; every write goes through `bootstrap`, the install commands and the members route). But it rests on behaviour that is not documented and may not be intended. | `local.py` lines ~76-93 read; the local stack: `0e2e0000-…-0002: account kind PERSON`, then the Mode B e2e test passes | Owner decides (question 1). Then either correct the `bootstrap` docstring and say in N-01 that it is the path used, or refuse a second account in an existing tenant in `bootstrap` and use a CI-only route for the e2e set-up. | — | NEW |
| PR-PH-05-STAGE-R1-FIX1-004 | OBSERVATION | `tasks/PH-05-STAGE-R1-FIX1/DECISIONS.md` N-05 | "Mode A … stays ASSIGNED" is true for a known GENERAL_PE profile only. A pre-0029 design of a Mode A variant (profile UNKNOWN) now reports `asil_basis` null. That is consistent with "UNKNOWN is never defaulted", but the row could say it. | P1 probe `MODE A UNKNOWN None None []` | Add one clause to N-05. | — | NEW |
| PR-PH-05-STAGE-R1-FIX1-005 | OBSERVATION | `.github/workflows/ci.yml` stack job, `tools/ci/e2e-second-person.compose.yml` | The container path of the browser test (compose override, `app2`, `--wait`) could not run here (Docker Hub blocked). The same commands against two local API processes pass (fresh and non-fresh stack). The first real proof of the CI step is the PR's `stack` job. | runs 7 above | Check the `stack` job result on the pull request before merge. | — | NEW |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1 FND-001 browser test against the real server | MET (locally) / NOT_VERIFIABLE (CI container) | 3 tests pass against two real API processes; they catch UI and server plants (K5, R20, R21); CI path see PR-005; N-01 needs the owner |
| 2 FND-002 ASIL writer is an author | MET, with PR-001 | service + database + child copy; upgrade fails for REJECTED designs |
| 3 FND-003 Mode B gate, 14 kinds | MET | data-driven from `platform.entity_kind` (16 CONTENT − 2 tracked = 14); P7 counts agree |
| 4 FND-004 record + docstring | MET | OI-219; docstring corrected |
| 5 FND-007 auth_mode once | MET | also refused for the superuser |
| 6 FND-005 UI `flagged_for_review` | MET | unit + e2e |
| 7 FND-006 test + N-06 / ADR-095 correction | MET | `test_fnd_006_…`; struck-through and dated |
| 8 FND-008 message | MET | `test_m21_and_fnd_008_…` |
| 9 FND-009 dated ADR-092 notes | MET | |
| 10 FND-010 N-row, bytes unchanged | MET | N-09; package file not in the diff |
| 11 FND-011 asil_basis UNKNOWN | MET | OpenAPI description only; RC-205 |
| 12 FND-012 code and guide agree | MET | N-06 (task) |
| 13 FND-013 records | MET | A-52 recorded; A-57 statuses set (WP-05-003-UI N-03/04/06/07, FIX1 N-01…N-05 APPROVED; FIX1 N-06 PROPOSED with corrected reason) |
| 14 FND-014…017 planted M-defects killed | MET | all six re-planted by me and KILLED |

## Validation-claims check

The claims I re-ran reproduce: K1b, P2, P6, P7, the targeted test counts (in kind), ruff, openapi and register. One
claim does not: RESULT §6 / §3.2 P5 says "only rounds stored before 0031 can show the difference" (PR-002). The report
states openly that the CI container path was not run.

## Items the reviewer could not verify

- The CI `stack` job with the compose override (Docker Hub blocked); only its commands against local processes.
- The full suite (ADR-091: CI). The 9 skips in `tests/contracts` / `tests/golden` come from the shallow clone.
- Probe P4 tamper: not run, because the change touches no frozen or lockfile content.

## Decisions the reviewer believes need the owner

1. **N-01: how the browser test gets its second person.** The test starts a second copy of the PEEP server on the CI
   machine with a second test identity. That copy's normal start step creates the second account in the same tenant.
   Then the test makes the account a member through the normal Members route. No product code was added and no rows were
   written by hand. But this works only because the start step accepts a new account for an existing tenant, which its
   own description says it refuses. It also means an operator who changes one setting could add a second person today,
   which softens the new install-guide sentence "No install that PEEP can set up today can use Mode B".
   Options:
   (a) accept N-01 as is, and have the start-step description and the guide sentence corrected to say this is possible
   but not supported (recommended: small, honest, keeps the browser test real);
   (b) make the start step refuse a second account in an existing tenant, and give CI another set-up path (that path
   would be test-only, which the brief wanted to avoid);
   (c) drop the two-person browser steps and leave them to the database tests.
2. **What the review list shows when a reviewer later becomes an author.** If a reviewer later changes the item, or its
   ASIL, and then changes it back, the release gate no longer counts their review. That is correct. But the review
   list still says "Independent" and the board still says "Approved".
   Options:
   (a) keep the stored meaning of `independent`, and add an "independent now" indication (one new response field, a
   contract change; the gate's blocker text already explains) (recommended);
   (b) leave it as is and rely on the release-blocker text;
   (c) change `independent` to mean "independent now" (changes the meaning of an existing field).
3. **N-09** (author's question, which I support): leave the published ISO 26262 package's line pointer as it is and fix
   it in the next package version (recommended), or publish 1.0.1 now.
4. The remaining author proposals N-02 … N-08, N-10, N-11 are consistent with the owner's answers as far as I tested.
   N-03 and N-04 change behaviour (an old round no longer counts; an item whose only recorded author wrote its ASIL
   cannot be reviewed), so the owner should look at them, not just file them.
