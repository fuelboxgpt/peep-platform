# REV-PH-05-STAGE-R1 — PH-05 stage review, round 1 (DR-061)

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`stage-reviewer`, Fable 5.2), no part in building or reviewing any PH-05 task; 2026-12-17 |
| Reviewed branch / commit | `rev/PH-05-STAGE-R1` at `dev/PH-05` `52fc5d0`; stage start `main` `01b7597` (merge of `task/PH-05-CONTRACT`); change set `git diff 01b7597..52fc5d0` (151 files outside and inside `tasks/`) |
| Worktree / database | `C:\PEEP\worktrees\wt-stage-r1`; throwaway container `peep-stage-r1-pg` (postgres:16, port 55461). Probes and planted defects ran in copies under the session scratchpad, never in the worktree. Nothing pushed |
| Inputs read | `CLAUDE.md`; `tasks/PH-05/STAGE_PLAN.md`; `tasks/HANDOFF.md` 0-now; `tasks/PH-05/OWNER-ANSWERS-R1.md` (A-01 … A-51, D-6, D-7); ADR-089 §4, ADR-090, ADR-092 (whole), ADR-094, ADR-095; migrations 0029, 0030 (whole); `src/peep/identity/{rbac,install,local}.py`, `src/peep/revision/{vmodel,profile,trace,assumptions,state_port}.py`, the stage diff of `lockfile.py` and `service.py`, `src/peep/workflow/review.py`, `src/peep/knowledge/standards.py` (head), the PH-05 part of `ui/src/api.ts`, `ui/src/components/ph05/shared.tsx`, parts of `Assumptions.tsx`, `VModel.tsx`; the PH-05 test files; `register_data.py` rows ADR-089 … 095 and OI-208 … 218. After the reviewer's own runs: the last task review of each work package (open items only), `tasks/WP-05-003-UI/RESPONSE_r3.md`, `tasks/WP-05-001-CORE-FIX1/DECISIONS.md` |
| Verdict | **REWORK** — 1 Blocker (FND-001), 3 Major (FND-002 … FND-004), 13 Minor. The Blocker and the Majors each need an owner answer first (section 9); two of them may be closed by an answer alone |

File name: the lead asked for `tasks/PH-05/STAGE-REVIEW-R1.md` with `FND-nnn` ids (ADR-089 §2). The stage-reviewer agent
definition names `REVIEW_claude_<STAGE>ST_rN.md` and `PR-<STAGE>ST-nnn`. One file was written, under the lead's name.

## 1. Summary in plain words

- The database and service rules of Mode B that the owner decided (A-01 … A-40, A-48, A-50) are built and hold under
  probing: 419 PH-05 tests pass, the upgrade of a database built with `main` works, old frozen designs verify and
  replay unchanged, a tampered profile pin is detected, and 20 of 26 planted single-line defects are caught.
- Migrations 0029 and 0030 are forward-only, one chain, one head; 0001 … 0028 are untouched. 0029 was last changed
  before its merge into `dev/PH-05`.
- Not met: the stage plan's exit condition "end-to-end test once WT-1 merges" for the web pages (FND-001). The PH-05
  pages have run only against mocked answers. One mismatch with the built server was found by reading (FND-005).
- Three rule questions sit between tasks and need the owner (FND-002, FND-003, FND-004): who may sign after changing
  an ASIL; what the Mode B release check really covers; standard packages are not pinned for a Mode B design.
- No RELEASE freeze can pass today in either mode: condition P9 (verification plan) is not built yet. So nothing found
  here lets a wrong Mode B release through now.

## 2. Validation runs (quoted)

| # | Command (worktree, `PYTHONPATH=…/wt-stage-r1/src`) | Real output |
|---|---|---|
| 1 | Full suite | Not run locally (lead's instruction; ADR-091: CI runs it). The coordinator states that CI is green on every merged PR, last PR #97 at `52fc5d0`, all shards. Cited, not verified by the reviewer |
| 2 | `python -m ruff check src tests migrations tools` (CI scope) | `All checks passed!` (`ruff check .` over the whole tree: 49 errors, all in `worksheets/`, `docs/architecture/` and `tasks/S3-entry/`, outside the CI scope and outside the stage's change set) |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | Register IDs, duplicates (script over every table of `register_data.py`) | ADR 94, OPEN 153, LEGACY_MAP 10, RECON 118 …: `duplicates: []` for all 12 tables |
| 5 | Migration chain | `tests/contracts/test_migration_heads.py` passed (head `0030`, chain 0030 → 0029 → 0028 …); `git diff 01b7597..52fc5d0 --name-status -- migrations/` = four added files (0029, 0030), nothing modified |
| 6 | `pytest -q tests/db/test_wp05_001_wt1_core.py tests/db/test_wp05_001_core_fix1.py tests/db/test_ph05_api.py tests/db/test_ph05_contract.py tests/db/test_wp05_002_standards_api.py tests/api/test_wp05_001_core_fix1_cli.py tests/api/test_ph05_a1_contract.py tests/api/test_api_contract.py` | all 419 collected tests passed (the run went on into `tests/contracts` with `-x` and stopped at the first Windows-only failure of run 7) |
| 7 | `pytest -q tests/contracts tests/golden` | `2 failed, 1091 passed, 1 skipped, 1 warning in 834.24s`; failed: `test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]` (the two known Windows-only cases; confirmed, not caused by the stage) |
| 8 | `python tools/dashboard/status.py <scratch>` | ran, no error (OPS-001-DASHBOARD does not break PH-05; `tests/contracts/test_orchestrator.py` is inside run 7) |
| 9 | Golden vectors | `git diff 01b7597..52fc5d0 --name-only -- worksheets tests/golden packages/fixtures`: no file |
| 10 | Upgrade from `main` with real data (probe U, section 4) | passed; details there |
| 11 | UI tests (`npm test`) | Not run: Node 20.11 on this computer, the screen tests need Node 22 (A-12: CI only). Not verified by the reviewer |

## 3. Stage exit criteria (`STAGE_PLAN.md` §2 "Done when", §3)

| Criterion | Status | Note |
|---|---|---|
| WT-1: every route returns its locked body | MET | no `NOT_IMPLEMENTED` left in `routes/compliance.py`; 404 sweep covers the routes |
| WT-1: a changed requirement marks downstream links suspect | MET | `_512` |
| WT-1: Mode B RELEASE freeze refused while a link is suspect or a work product lacks an accepted latest review and an independent approval | MET for requirements and tagged items | `_531`; scope question FND-003 |
| WT-1: Mode A golden vectors unchanged | MET | run 9, run 7 |
| WT-1: profile written into the lockfile; child draft copies links and tags | MET | `_541`, `_545`; probe U (0.3 header on a real freeze) |
| WT-2: files validate, `source_ref` everywhere, `OWNER_STATED` values, loader, both routes | MET | per-task review R3; run 6; one stale `source_ref` (FND-010); an install lists no standard until a command runs (FND-013) |
| WT-3: mode selector, board, review and sign-off forms, vitest against mocked bodies | MET per CI (not re-run here) | fix round 3 changed tests only (`RESPONSE_r3.md`: "No product code changed") |
| WT-3: **end-to-end once WT-1 merges** | **NOT MET** | FND-001 |
| Standard packages "pinned in lockfile section A like any other package" (ADR-089 §4) | NOT MET, not recorded as open | FND-004 |
| Stage review after the merges | this file | |

## 4. Cross-task probes (real output; FIXTURE data; scratch copies of `52fc5d0`)

| # | Probe type | What was tried | Real output | Defect? |
|---|---|---|---|---|
| U | P5 old data, P4 freeze and replay, P8 | Database built with `main` (`01b7597`, head 0028) through `main`'s API: a WORKING-frozen Mode A design with a run (FA); a design frozen while its variant was Mode B (FB); a Mode B variant's design left in review (RC) and one in draft on a SEooC variant (RD). Then `alembic upgrade head` and the head API | `version ('0030',)`; all four revisions `(None, None)` profile, three `peep-lockfile/0.2` lockfiles without pin; account `('LOCAL_SINGLE_USER', None, None)`. FA board `None None []`; FB / RC / RD boards start with `PROFILE_UNKNOWN`. `lockfile:verify` FA and FB: all `…_ok: True`, `mismatches: []`. `:replay` FA and FB: `201 … 'outcome': 'REPRODUCED'`. Child of FA: run 201, submit, WORKING freeze 200, header `'lockfile_schema': 'peep-lockfile/0.3' … 'compliance_profile': 'GENERAL_PE', 'asil_level': None`, verify ok, replay `REPRODUCED` | No |
| U2 | P5, P6 | The same database: Mode B rules on the old designs before any role exists; the install commands; set profile; A-29 | write to RD: `APPROVAL_POLICY_VIOLATION … needs the AUTHOR role`; `roles` first: `refused: ROLE_CHANGE_REFUSED: … exactly one user account …; the tenant has 0, not including this one` (FND-008); `administrator` → 0; `roles` with signing roles: `refused: … held only by an account recorded as a person (A-26)` (FND-006); `account-kind PERSON` → 0; `roles` all five → 0. Set RC profile: `200 ('SET_EXPLICITLY', …)`; release check: `a peep-lockfile/0.2 lockfile carries no compliance pin … return and re-submit … (A-29)`; return 200, submit, header `peep-lockfile/0.3 … 'AUTOMOTIVE_ISO26262_ASPICE', 'asil_level': 'ASIL_D'`. FB (frozen): GENERAL_PE without `decision_ref` → `409 COMPLIANCE_PROFILE_CHANGE_REFUSED … (A-23 …)`; Mode B set → `SET_EXPLICITLY`, verify still all ok. Another variant to Mode B: `409 MODE_B_NEEDS_TWO_MEMBERS` | Rules hold; two message / record items (FND-006, FND-008) |
| T | P4 tamper | Superuser changes the pin of the really frozen 0.3 lockfile to Mode B / QM | verify: `'lockfile_hash_ok': False … 'mismatches': ['lockfile_hash differs from a recomputation']`; replay `409` | No |
| S1 | P8 seam A-25 × A-02 × A-30 | Mode B, ASIL_D requirement written by user 1. User X (AUTHOR, REVIEWER, APPROVER; not the writer) lowers the tag to QM, then reviews, then approves | `X lowers ASIL_D -> QM: 200`; `X (the tagger) reviews: 201 True` (independent); `X … approves as APPROVER: 201`; `blockers: []` | **FND-002** |
| S2 | P8 | One person holds REVIEWER, APPROVER and SAFETY_MANAGER and signs an ASIL_D item of another author alone | `201 201 blockers: []` | By the rules as written (two people, A-19); asked with FND-002 |
| S3 | P8 seam A-34 × gate | Mode B design with a real structure (13 design objects, 16 port instances, 19 nets, 3 stage configurations, none tagged) and one approved requirement | `gate blockers: []`; release check: no `MODE_B_GATE` finding; failed conditions P6, P7, P8, P9 (`… a RELEASE freeze cannot pass P9 in S2`) | **FND-003** |
| S4 | P3, P8 | Approved Mode B parent frozen (fixture freeze); child draft; then the variant leaves Mode B with `decision_ref`; child of the Mode B parent | child board `AUTOMOTIVE_ISO26262_ASPICE ASIL_D ['NOT_REVIEWED: …']` (reviews are not copied, a child is reviewed again); frozen parent after the variant change still `AUTOMOTIVE_ISO26262_ASPICE ASIL_D`; child on the now Mode A variant `GENERAL_PE None []`, a member without AUTHOR edits it: 200 | No (ADR-089 §4: a profile change affects revisions created afterwards) |
| S5 | P8 seam FIX1 × CORE | Fresh single-user install: `roles` before `administrator`; all five roles; Mode B variant; a second account appears | `roles` first → 0 (works on a fresh install: the account's tenant is recorded); `administrator` → 1 (a holder exists); single-user Mode B variant `409 MODE_B_NEEDS_TWO_MEMBERS`; `roles` after a second account exists → 1; with two people the first signs review and both sign-offs of the second's item: `blockers: []` | No |
| S6 | P6 authority (FIX1 FND-002) | As module role `peep_identity`: set the only account's `auth_mode` to OIDC and back, then write `INSTALL_ROLES` | `peep_identity wrote auth_mode OIDC`; `INSTALL_ROLES on OIDC refused`; `after flipping auth_mode back in the same transaction: INSTALL_ROLES accepted`. In a two-account tenant: `INSTALL_ROLES needs a tenant with exactly one user account` | **FND-007** (confirmed) |
| S7 | P1 UNKNOWN | Tag on RD (profile and ASIL level UNKNOWN, variant SEooC) | `('ASIL_B', 'ASSIGNED')`; after an APPROVER sets SEooC: `('ASIL_B', 'ASSUMED')`; assumption of use while UNKNOWN: `409 SEOOC_ASSUMPTION_REFUSED … (ASIL level UNKNOWN)` | **FND-011** |
| S9 | P6 | Mode B: a member with REVIEWER and APPROVER but not the author submits; then returns the submitted design | `403 APPROVAL_POLICY_VIOLATION only the author submits (GC-06)`; Mode A the same `403`; return by the member `200` | No |
| S10 | P1, P8 | A revision of unknown profile on a variant that was Mode B and is now Mode A with a decision reference | board `None ['PROFILE_UNKNOWN', 'UNTAGGED', 'NOT_REVIEWED']`; write by a member without AUTHOR `403 APPROVAL_POLICY_VIOLATION` | No (as ADR-092 §2.1) |
| S8 | P6 sweep A-38 | Every `POST` / `PUT` / `DELETE` under `/revisions/{id}` of the OpenAPI document, called by a Mode B member without AUTHOR with an empty body | deletes and submit: `403 APPROVAL_POLICY_VIOLATION`; bodies: `422` before the role check (not conclusive for those; `_572` and `_578` cover them with valid bodies); `runs` 201 and `structure:validate` 200 (not content writes, N-22 approved by A-44) | No new write path found; limit stated |

## 5. Known bug types and planted defects

Only `WP-05-001-CORE-FIX1` names known bug types (K1 … K5, brief §"Known bug types"); their shared tests are in run 6
and passed. Planted again on the merged code: K1 = M21, K2 = M19 and M20, K3 = M22, K4 = M36, K5 = M37 (not run, see below). For the other
work packages the Mode B rules of ADR-092 are the bug types; M01 … M25 plant them across the seams.

Each defect is one text replacement that matched exactly once, alone in a copy of `52fc5d0`, run with `pytest -x` over
`tests/db/test_wp05_001_wt1_core.py`, `test_wp05_001_core_fix1.py`, `test_ph05_contract.py`, `test_ph05_api.py`,
`tests/api/test_wp05_001_core_fix1_cli.py`, `test_ph05_a1_contract.py`, `tests/contracts/test_schemas.py`. Control run without a defect:
`276 passed, 1 warning in 510.42s`.

| # | Planted defect (one line) | Result | Caught by / note |
|---|---|---|---|
| M01 | vmodel.py: gate never reports PROFILE_UNKNOWN | KILLED | `_542` |
| M02 | review.py `approved_by`: a stale approval still counts | SURVIVED | the stale round is still reported at `vmodel.py:186`, so the gate stays blocked; not decided whether a case exists where only this clause blocks (FND-017) |
| M03 | review.py `approved_by`: approver may be among the item's authors now | SURVIVED | test gap, FND-014 |
| M04 | review.py: a round with a declared author counts as independent | KILLED | `_523` |
| M05 | review.py: an ASIL change never makes a review stale | KILLED | `_535` |
| M06 | review.py: an ASIL change never makes an approval stale | KILLED | `_535` |
| M07 | lockfile.py: the pin ignores an explicitly set revision profile | KILLED | `_542` |
| M08 | service.py: freeze check skips the A-29 rule (0.2 lockfile of a known profile) | KILLED | `_546` |
| M09 | service.py: freeze check accepts a differing pin | KILLED | `_546` |
| M10 | service.py: child draft does not flag copied assumptions of use (A-32) | KILLED | `_551` |
| M11 | trace.py: child draft does not copy inherited authors | KILLED | `_545` |
| M12 | 0029: only the first changer of a suspect link is kept | KILLED | `_571` |
| M13 | 0029 `revision_mode_b`: an UNKNOWN revision is never treated as Mode B | KILLED | `_542` |
| M14 | 0029 `revision_variant_ever_mode_b`: a variant that left Mode B with a decision reference no longer counts | SURVIVED | test gap, FND-016 (real code checked by probe S10) |
| M15 | 0029 `revision_profile_of`: a frozen revision does not read its lockfile pin | KILLED | `_544` |
| M16 | 0029: Mode B accepted with one person | KILLED | `test_the_database_refuses_mode_b_without_two_people` |
| M17 | 0029: an account of unrecorded kind counts as a person member | KILLED | `_505` |
| M18 | 0029 `account_is_person`: every kind except SERVICE is a person (an AI account passes) | SURVIVED | test gap, FND-015 |
| M19 | 0030: INSTALL_ROLES accepted for an account not signing in locally (K2) | KILLED | K2 shared test |
| M20 | 0030: INSTALL_ROLES refused only above one account (K2) | KILLED | K2 shared test |
| M21 | rbac.py `install_roles`: service refuses only above one account (K1) | SURVIVED | the database rule of 0030 still refuses; the K1 shared test cannot tell the service check from the database check (FND-017) |
| M22 | install.py: the command runs under another sign-in mode (K3) | KILLED | K3 shared test |
| M23 | state_port.py `require_author`: AUTHOR asked only for a revision with a known Mode B profile, not for an UNKNOWN one of a Mode B variant | SURVIVED | test gap, FND-016 (real code checked by probe U2) |
| M24 | vmodel.py `asil_basis`: ASSUMED for QM instead of SEooC | KILLED | `_550` |
| M25 | 0029: approval accepted from an account that is not a person | KILLED | `_517` |
| M36 | rbac.py: a role set without APPROVER or ADMINISTRATOR accepted (K4) | KILLED | K4 test |

26 valid plants: **20 KILLED, 6 SURVIVED**. Not counted: M28 (run stopped, RUN ERROR). Prepared but not run: M26, M27, M29 … M35, M37 (K5), M38, M39. The coordinator passed on the owner's instruction to stop local database runs (too slow on this computer); the reviewer stopped its own runs and removed its container. K5 was therefore not planted again; its shared test passed in run 6.

UI defects were not planted: the screen tests do not start on this computer (Node 20; A-12). The author's 12 plants of
fix round 3 ran in CI run 49999965806 (`RESPONSE_r3.md`); not re-run here.

## 6. Findings

Severity (ADR-089 §2): Blocker = acceptance criterion failed, engineering error, or a Mode B independence / trace rule
broken; Major = material gap or inconsistency; Minor = local defect or record error.

| ID | Severity | Location | Finding | Evidence | Recommended correction |
|---|---|---|---|---|---|
| FND-001 | Blocker (exit criterion) | `tasks/PH-05/STAGE_PLAN.md:34` (WT-3 "Done when": "e2e once WT-1 merges"); `ui/e2e/` (only `design.spec.ts`, `workspace.spec.ts`); `tasks/WP-05-003-UI/DECISIONS.md` N-05 (still PROPOSED) | The PH-05 pages (mode selector, V-model board, reviews and sign-off, members, revision profile, assumptions of use) have no end-to-end test against the built server. WT-1 merged (`b3bee3a`) before WT-3 (`48f3180`), so the test was due. The pages were tested only against mocked bodies, fix round 3 had no third review, and the gap is not listed as open in `HANDOFF.md` 0-now or the session report. FND-005 is a mismatch of exactly the kind such a test finds | `ls ui/e2e`; `grep -i "vmodel\|compliance\|member" ui/e2e/*.ts` → no PH-05 page; `RESPONSE_r3.md` §4 "e2e (waits for WP-05-001-CORE, N-05)" | Owner question Q-1: build one Playwright spec in a fix task (`PH-05-STAGE-R1-FIX1`), or waive it for PH-05 with a register row |
| FND-002 | Major (owner decision; Mode B independence between A-25, A-02, A-30) | `src/peep/revision/vmodel.py:255-300` (`put_tag` records the ASIL change, names no author); `migrations/sql/0029_ph05_a1_core.sql` `wp2.tr_review_check`, `wp2.tr_approval_check` (check `wp2.work_product_author` only) | The person who sets or lowers the ASIL of a work product is not counted among its authors. With AUTHOR, REVIEWER and APPROVER, one person can lower another author's ASIL_D item to QM, then review and approve it; the release check then asks for no safety sign-off and shows no blocker. A-25 was applied as written (an APPROVER lowers; the review reopens); nothing says who may give the new review. No written rule is broken; the three answers together leave the gap | Probe S1 | Owner question Q-2. If "no": count the writer of a tag's ASIL change as an author of the item (or refuse the reviewer / approver who wrote its latest ASIL change), in a forward migration 0031 and the service, with a test |
| FND-003 | Major (records and owner's understanding against the code) | `src/peep/revision/vmodel.py:160-180` (`_blockers`: `CHANGE_TRACKING_MISSING` only for the source of a link and for a tagged item); `OWNER-ANSWERS-R1.md` A-34, A-45; `HANDOFF.md` 0-now ("PH-05 closes with Mode B release blocked (A-34)"); `tasks/WP-05-001-CORE/DECISIONS.md` N-02 | The records say the 14 content kinds without a change producer block a Mode B release. The gate blocks only when an item of such a kind is tagged or is the source of a trace link (as N-02 says in full). A Mode B design with a real, untagged structure and approved requirements has no gate blocker. The gate covers every requirement (A-04) and nothing else unless someone tags it. Today P9 blocks every RELEASE in both modes, so no release slips through now | Probe S3 | Owner question Q-3. Either block a Mode B RELEASE while the revision holds any entity of a CONTENT kind without change producer (one condition in `_blockers`, a test), or correct A-45 / the handoff wording to what is built |
| FND-004 | Major (APPROVED rule not built, not recorded as open) | `docs/adr/ADR-089-NAMING-AND-DUAL-MODE.md` §4 "Standard packages … pinned in lockfile section A like any other package"; `src/peep/knowledge/standards.py:10-12` ("WT-1 calls it at freeze"); `src/peep/revision/lockfile.py` (no reference to standard packages) | No code pins `iso26262` / `aspice` for a Mode B design: `StandardCatalogueImpl.resolve` has no caller outside tests, and no route or freeze step chooses a version. WP-05-002 handed it to WT-1 (`RESULT_r1.md` OP-4); WT-1 did not build it; no register row or decision records it. A frozen Mode B design therefore does not say which edition of the standards it was developed against, and a tag's `base_practice` is free text, not checked against the `aspice` package (ADR-090 item 4) | `grep -rn "StandardCatalogueImpl\|standards" src/peep --include=*.py` → routes and the module itself only | Owner question Q-4: record it for the next-phase package (register row; correct the docstring) or build it in the fix task |
| FND-005 | Minor | `ui/src/api.ts:246` (`AssumptionOfUse` has no `flagged_for_review`); `ui/src/pages/VModel.tsx:72` (assumptions shown only when the design's ASIL level is SEooC) | A-32: a child draft of a former SEooC copies the assumptions of use "flagged for review". The page never reads the flag and hides the assumptions card when the design is not SEooC, so the flagged copies are invisible there and cannot be deleted from the page. WT-3 was built before A-32 reached the contract | `grep -rn flagged ui/src` → nothing; `AssumptionOfUseOut.flagged_for_review` in `models_ph05.py:364` | Show the card when the design has assumptions (or is SEooC), mark flagged rows, offer delete only; one screen case. With FND-001's fix task |
| FND-006 | Minor (confirms FIX1 FND-001) | `src/peep/identity/rbac.py:194`; `tasks/WP-05-001-CORE-FIX1/DECISIONS.md` N-06; `docs/adr/ADR-095-INSTALL-ROLES-SINGLE-USER.md:50` | N-06 says the A-26 check in `install_roles` "cannot be reached on a single-user install". It is reached on an install upgraded from `main` that already has a Mode B variant (the variant route was open before 0029) and an account whose kind is not recorded. No test covers it | Probe U2: `refused: … held only by an account recorded as a person (A-26)` | Correct N-06 and ADR-095 §4; add the test (0028 fixture with a Mode B variant, as `_560`) |
| FND-007 | Minor (confirms FIX1 FND-002; owner decision pending) | `migrations/sql/0001_platform_ws_wp2_baseline.sql:717` (UPDATE on `platform.user_account` for `peep_identity`); `migrations/sql/0030_install_roles.sql` (rule reads `auth_mode`) | The module role can change an account's `auth_mode` in either direction; no trigger keeps it. The `LOCAL_SINGLE_USER` condition of `INSTALL_ROLES` is therefore not a database guarantee against the identity module's own role. The "exactly one account" condition still holds. Only `LOCAL_SINGLE_USER` is implemented today, so no real account has another mode | Probe S6 | Owner question Q-5 |
| FND-008 | Minor (confirms FIX1 FND-003) | `src/peep/identity/rbac.py:186-192` | On an install created before 0029, `roles` before `administrator` is refused with "the tenant has exactly one user account …; the tenant has 0, not including this one". The account has no recorded tenant and no membership yet; the message does not say "run `administrator` first". The install guide gives the right order | Probe U2 | Say so in the message when the account is not a member and has no recorded tenant |
| FND-009 | Minor (records) | `docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md:231` ("`changed_by` (NULL only for `basis = INSTALL`)"), `:220` ("LOCAL_SINGLE_USER has no membership row"); `docs/adr/ADR-090-PH05-CONTRACT-LOCK.md` item 2 | After 0030 `changed_by` is NULL for `INSTALL_ROLES` too (the note at line 237 says so, the sentence at 231 still does not), and a single-user account gets a membership row from the install commands | 0030 `role_change_changer_check` | Amend the two ADR-092 sentences; leave ADR-090 as history with a pointer |
| FND-010 | Minor | `packages/standards/iso26262.v2018.json:188` | The ASIL D row's `source_ref` cites `tasks/PH-05/STAGE_PLAN.md:32`. The owner's values are on line 34 now (amendment A1 added a paragraph); line 32 is the "Owns" row. The file is hash-pinned and immutable once published. This is what WP-05-002 R3 FND-017 warned of. The values themselves are unchanged and stay `OWNER_STATED` | `sed -n 32p`, `grep -n SPFM tasks/PH-05/STAGE_PLAN.md` → 34 | Next package version: cite the section ("§2, WT-2 Done when") or OWNER-ANSWERS, not a line number |
| FND-011 | Minor (rule class "UNKNOWN is never defaulted"; the contract text allows it) | `src/peep/revision/vmodel.py:101-106` (`asil_basis`) | For a revision whose ASIL level is UNKNOWN the API reports `asil_basis` `ASSIGNED`; it turns to `ASSUMED` once an APPROVER sets SEooC. Whether the ASIL is assigned or assumed is not known while the level is UNKNOWN. Display only: nothing stored, no gate reads it | Probe S7 | Return `null` while the level is UNKNOWN; amend the field text in `models_ph05.py` (contract amendment) |
| FND-012 | Minor | `docs/install/WINDOWS_DOCKER_DESKTOP.md:94`; `src/peep/identity/rbac.py:147-161` | The guide says of both commands "Every change is recorded (role change record and audit event)". `administrator` writes the role-change record but no audit event (`roles` writes both; the FIX1 test expects exactly one event after both commands) | `test_the_roles_command_replaces_…`: `audits(...) == [(u, "USER", "SET_MEMBERSHIP_ROLES", "MEMBERSHIP")]` after two changes | Write the audit event in `install_administrator` too, or correct the sentence |
| FND-013 | Minor (records) | `tasks/WP-05-001-CORE-FIX1/`, `tasks/PH-05-TESTGAP/`; ADR-091 status line and its register row; `tasks/WP-05-003-UI/DECISIONS.md` N-03 … N-07; `docs/install/WINDOWS_DOCKER_DESKTOP.md` | (a) The task review of FIX1 ("PASS with Minors") is in no branch of this repository (`git log --all -- 'tasks/WP-05-001-CORE-FIX1/REV*'` is empty); TESTGAP has no review file. (b) ADR-091 still says "whether this record states them correctly is for the owner to confirm", though A-13 confirmed it. (c) WP-05-003-UI N-03 … N-07 and FIX1 N-01 … N-06 are still PROPOSED at stage exit. (d) The install guide does not say that `GET /standards` is empty until `python -m peep.knowledge.standards` runs | as cited | Records task: carry the review file, update ADR-091, put the PROPOSED rows on the owner card (Q-6), add the standards step to the guide |
| FND-014 | Minor (test gap) | `src/peep/workflow/review.py:116-122` | Planted M03 survives: `approved_by` no longer asks "the approver is not among the item's authors now". The case it guards (an approver who changes the item after signing and the content comes back to the reviewed text, so the round is not stale) has no test | section 5 | One case in `test_wp05_001_wt1_core.py` |
| FND-015 | Minor (test gap on a Mode B rule) | `migrations/sql/0029_ph05_a1_core.sql:61-63` (`platform.account_is_person`); `:41` (kinds PERSON, SERVICE, AI) | Planted M18 survives: with "every kind except SERVICE is a person" an account recorded as AI could hold signing roles, review and approve in Mode B. The built code is right (`= 'PERSON'`); no test uses an AI account, so a later change could open it unnoticed. "An AI never approves" is a standing rule of this project | section 5 | One case with `account_kind = 'AI'` beside the SERVICE case of `_517` |
| FND-016 | Minor (test gap) | `src/peep/revision/state_port.py` (`require_author`); `0029` `platform.revision_variant_ever_mode_b` | Planted M14 and M23 survive: no shared test covers (a) the AUTHOR rule on a revision whose profile is UNKNOWN while its variant is Mode B, (b) a revision of unknown profile whose variant left Mode B with a decision reference. The built code does both right (probes U2, S10) | section 5 | Two cases in `test_wp05_001_wt1_core.py` |
| FND-017 | Minor (test gap) | `src/peep/identity/rbac.py:186`; `src/peep/workflow/review.py:121` | Planted M21 survives because the database rule refuses behind the service check; the K1 shared test accepts either refusal. M02 (a stale approval counts in `approved_by`) survives; the stale round is still reported by the gate, and whether any case depends on this clause alone was not decided | section 5 | K1 test: assert the service message; M02: a test or remove the clause with a reason |

Known open items the lead listed, confirmed or rejected:

| Item | Result |
|---|---|
| FIX1 FND-001 (A-26 check reachable, N-06 rationale wrong, needs a test) | Confirmed: FND-006 |
| FIX1 FND-002 (`peep_identity` can change `auth_mode`) | Confirmed: FND-007 |
| FIX1 FND-003 (message of `roles` before `administrator` on an install from before 0029) | Confirmed: FND-008. On a fresh install the order does not matter (probe S5) |
| ADR-092 line 231, `changed_by` NULL only for INSTALL | Confirmed: FND-009 |
| No database AUTHOR rule behind `POST /selections/{id}:apply` | Confirmed as designed (ADR-092 §2.2: tables of the other modules are checked in the service only). One test guards it (`_578`) |
| 14 content kinds without change producer keep a Mode B release blocked | **Not as stated**: FND-003 |
| A single-user install cannot use Mode B | Confirmed (`MODE_B_NEEDS_TWO_MEMBERS`). Wider than recorded: only `LOCAL_SINGLE_USER` is implemented (`settings.py:73`) and only the configured identity gets an account, so no install the product can create today reaches Mode B; all Mode B tests add FIXTURE accounts. An install that set a variant to Mode B before 0029 keeps it (probe U2). Put to the owner as Q-7 |
| Two `test_ops_ci_timeout` cases fail only on Windows | Confirmed on this computer (run 7); CI is the authority |

## 7. DRs and register rows against the code

| Record | Check | Result |
|---|---|---|
| ADR-089 … ADR-095 status words | ADR file against `register_data.ADR` | Agree; ADR-091 wording stale (FND-013 b) |
| ADR-092 §2.1 (pin, UNKNOWN, A-21, A-23, A-29) | probes U, U2, T; M07 … M09, M13 … M15 | As built |
| ADR-092 §2.2 (derived authors, A-18, A-24, A-30, A-38) | `_521` … `_524`, `_572`, `_578`; M04, M11, M23 | As built |
| ADR-092 §2.3 (roles, A-19, A-22, A-26, A-31), ADR-095 | probes U2, S5, S6; M16 … M22, M36 | As built; FND-006 … FND-009 |
| ADR-092 §2.4, §2.4a, §2.4b (gate, A-25, A-27, A-37) | probes S1 … S3; M01 … M06, M12 | As built to the text; FND-002, FND-003 |
| ADR-092 §2.5 (SEooC, A-32) | `_550`, `_551`, `_576`; M10, M24 | Server as built; page FND-005; FND-011 |
| ADR-089 §4 standard packages pinned | code search | Not built: FND-004 |
| OI-208 … OI-218 | status words against OWNER-ANSWERS-R1 | Agree. OI-213 (next phase) does not name the pin of FND-004 |
| Owner answers applied word for word | A-17, A-21, A-23, A-29 (probe U2), A-19 / A-22 (S5), A-25 (S1, `_535`), A-48 / A-50 (U2, S5, S6) | Applied. A-34 / A-45 wording wider than the code (FND-003) |

## 8. Items the reviewer could not verify

- The full suite and the UI jobs (CI only on this computer).
- The owner's chat answers themselves; the records in `OWNER-ANSWERS-R1.md` were taken as given.
- Standard package content against the licensed ISO 26262 text or the published PAM (per-task reviews; values stay
  `OWNER_STATED` where the owner stated them).
- A real multi-user install: none can exist yet (Q-7).

## 9. Owner card (plain words; recommended answer first)

| # | Question | Options | Impact |
|---|---|---|---|
| Q-1 (FND-001) | The PH-05 pages were never run against the real server, although the stage plan asked for it. Build that test before PH-05 goes to `main`? | **(a) Yes, now**, as fix task `PH-05-STAGE-R1-FIX1`: one browser test (Mode A design: board, review, self-approval; Mode B with a second FIXTURE person: refusal texts, sign-off), with FND-005. (b) Waive it for PH-05; register row for the next phase | (a) one small task and a re-check of this review. (b) PH-05 reaches `main` with pages tested only against mocked answers; one mismatch is already known (FND-005) |
| Q-2 (FND-002) | May the person who set or lowered the ASIL of a work product review or approve that same work product? | **(a) No**: whoever wrote the item's ASIL counts as one of its authors. (b) Yes, keep as built and say so in ADR-092. Also: may one person be reviewer, approver and safety manager of the same item (today yes, two people are enough)? **(a) keep**, (b) require different people | (a) a forward migration 0031 and a service change; closes the path "lower to QM, then sign alone". (b) no change; the path stays and must be accepted in writing |
| Q-3 (FND-003) | What must block a Mode B release for design content that PEEP cannot yet track for changes? | **(a) Block every Mode B release while the design holds such content** (what A-34 / A-45 say). (b) Keep as built: only requirements, and items someone tagged or linked from; correct the records | (a) one condition and a test; no Mode B release until the next-phase package. (b) once P9 exists, a Mode B design can be released with its structure never tagged or reviewed |
| Q-4 (FND-004) | Standard packages are not pinned for Mode B designs. When? | **(a) Next-phase package**, with a register row now and the wrong sentence in `standards.py` corrected. (b) In the fix task: pin the newest `iso26262` and `aspice` at submit for a Mode B design | (a) records only now. (b) needs a decision how a variant chooses the edition |
| Q-5 (FND-007) | Should the database stop any change of an account's sign-in mode after creation? | **(a) Yes, in the next migration** (a small trigger). (b) Accept: the identity module is trusted code and the one-account rule still holds | (a) closes FIX1 FND-002. (b) nothing changes |
| Q-6 (FND-013 c) | Approve as built: WP-05-003-UI N-03, N-04, N-06, N-07; FIX1 N-01 … N-05? (N-05 of the UI falls with Q-1; N-06 of FIX1 needs its reason corrected, FND-006) | **(a) Approve as built**, (b) name the ones to change | records only |
| Q-7 | No install the product can create today can use Mode B (one account only; a second sign-in method is a later step). Is that the intended state at PH-05 exit? | **(a) Yes, by design (A-19, A-22)**; say so in the handoff and the install guide. (b) No: plan how a second person is added | (a) records only. (b) a new work package |

## 10. What closes this round

Owner answers Q-1 … Q-4. If the owner chooses the fixes: one fix task `PH-05-STAGE-R1-FIX1` (ADR-094) for FND-001,
FND-005 and whatever Q-2 … Q-4 decide, plus a records task for FND-006, FND-009, FND-012, FND-013; then round 2 of this
review re-checks only those findings. If the owner waives Q-1 and answers Q-2 … Q-4 with "keep as built" (records
corrected), the remaining findings are Minor and the stage can pass with Minors. An AI review never approves; the owner
decides and merges.
