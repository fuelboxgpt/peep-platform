# REV-WP-05-001-CORE-R2 — independent review of work package WP-05-001-CORE (PH-05 core), round 2

| Field | Value |
|---|---|
| Work package | `WP-05-001-CORE` (was WT-1; OWNER-ANSWERS-R1 A-08), pull request #90 into `dev/PH-05` |
| Branch / commit reviewed | `task/WT-1-CORE` at `3426644`; change set `git diff 96b70b0...3426644` (merge base with `dev/PH-05`), 27 files, +3808 / −111 |
| Mode | Mode B rules (`AUTOMOTIVE_ISO26262_ASPICE`) and Mode A (`GENERAL_PE`) kept; reviewed against both |
| Reviewer | Claude, model `claude-fable-5-2`, fresh session, no authoring context. Read-only review: nothing fixed, nothing approved. |
| Author (as recorded) | Fix round 1: Claude (Opus 5.5) per `RESPONSE_r1.md`; round 0: Claude (Fable 5.2). Same tier as the reviewer (OWNER-ANSWERS-R1 A-15). Git identity `Fuelbox GPT` is shared by every agent session, so independence rests on the session separation. |
| Authority | ADR-092 (APPROVED answers, "Proposal" details), `contracts/`, `tasks/PH-05/OWNER-ANSWERS-R1.md` A-01 … A-24, ADR-091 |
| Date | 2026-12-17 |
| Review branch | `rev/WP-05-001-CORE-R2` (this file only; not pushed, not merged) |

The author's `RESPONSE_r1.md` and `DECISIONS.md` claims were checked only after the reviewer's own runs and probes were
written down. The file name follows round 1 and ADR-089 (`REV-<WP>-R<n>`), as the launching session asked.

## 1. Inputs read

| File | Reason |
|---|---|
| `CLAUDE.md`, `tasks/README.md` (probe types), `tasks/templates/REVIEW_TEMPLATE.md` | Rules and the review form |
| `tasks/WP-05-001-CORE/REV-WP-05-001-CORE-R1.md` | Round-1 findings to verify |
| `docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md`, `tasks/PH-05/OWNER-ANSWERS-R1.md` | The contract of this fix round and the owner answers |
| `migrations/sql/0029_ph05_a1_core.sql`, `migrations/versions/0029_ph05_a1_core.py` | New migration, in full |
| `src/peep/revision/trace.py`, `vmodel.py`, `profile.py`, `assumptions.py`, `src/peep/workflow/review.py`, `src/peep/identity/rbac.py`, `install.py` | New or rewritten files, in full |
| Diffs of `src/peep/revision/lockfile.py`, `service.py`, `requirements.py`, `src/peep/workspace/service.py`, `src/peep/api/routes/compliance.py` | Changed files |
| `migrations/sql/0026_ph05_profile_rbac.sql` (profile-change trigger, `has_role`), `0027_ph05_trace_suspect.sql` (link guard, suspect mark, foreign keys), `0028_ph05_review_i3.sql` (trigger list), `0001_platform_ws_wp2_baseline.sql` (TR-4 lifecycle) | Rules the changed code sits on; the basis of decision N-01 |
| `src/peep/db/copying.py` (`copy_table`), `src/peep/api/routes/requirements.py` (delete routes) | Called by the child-draft copy; other delete paths |
| `tests/db/test_wp05_001_wt1_core.py` (full), diffs of `tests/db/test_ph05_contract.py`, `test_ph05_api.py`, `test_revision.py`, `test_s2rel_api.py`, `test_wp05_002_standards_api.py`, `tests/api/test_api_contract.py`, `tests/db/api_support.py`, `tests/db/conftest.py` | The task's tests and fixtures; the failing CI test |
| `tasks/WP-05-001-CORE/RESPONSE_r1.md`, `DECISIONS.md` | Author's claims and PROPOSED decisions, read last |

## 2. Runs

Worktree `C:\PEEP\worktrees\rev-wp001-r2` at `3426644`; planted defects in a `git archive` copy; own throwaway
`postgres:16` container (`rev-wp001-r2-pg`, 127.0.0.1:55462, removed afterwards); Python from
`C:\PEEP\peep-platform\.venv`; every command with `PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 PEEP_REQUIRE_DB=1`.
`import peep` resolved to the reviewed tree (`C:\PEEP\worktrees\rev-wp001-r2\src\peep\__init__.py`).

| # | Command | Real output | Result |
|---|---|---|---|
| 1 | `ruff check src tests migrations tools` | `All checks passed!` | pass |
| 2 | `python -m peep.api.openapi --check` | `openapi: up to date` | pass |
| 3 | `pytest -q -n 4 tests/db/test_wp05_001_wt1_core.py tests/db/test_ph05_api.py tests/db/test_ph05_contract.py tests/api/test_api_contract.py tests/api/test_ph05_a1_contract.py tests/db/test_revision.py tests/db/test_s2rel_api.py tests/db/test_wp05_002_standards_api.py tests/contracts/test_migration_heads.py tests/contracts/test_registers_in_sync.py tests/golden` | `642 passed, 4 warnings in 2095.66s (0:34:55)` | pass |
| 4 | Migration chain: `tests/contracts/test_migration_heads.py` (in run 3); upgrade path, own script: fresh database to `0028`, FIXTURE rows (two revisions, two 0.2 lockfiles, one review with `author_id`, one membership), then `upgrade head` | revisions `[(None, None), (None, None)]`; Mode B variant: `profile_of [(None, None, 'UNKNOWN')] … mode_b True`; Mode A variant never B: `mode_b False`; lockfile `('peep-lockfile/0.2', None, None)`; review `[(True, None)]`; `people (0,)`; `profile_set rows (0,)` | pass — no backfill (A-17), old rows satisfy the new CHECKs |
| 5 | Reviewer probes, 15 tests through HTTP (section 3) | `10 passed`, `3 passed`, `1 passed`, `1 passed` (each probe prints what the route answered) | findings confirmed |
| 6 | Planted defects, 26 (section 4) | 19 KILLED, 7 SURVIVED | see FND-019 |
| 7 | CI on pull request #90, run 49888211775 (`gh pr checks 90`) | `scope pass`, `stack pass`, `ui pass`, `test (1) pass`, `test (2) pass`, **`test (3) fail`**: `FAILED tests/db/test_wp05_002_standards_api.py::test_standard_publication_is_idempotent_immutable_and_checked … 1 failed, 1346 passed, 4 warnings in 814.73s` | **red** — FND-017 |
| 8 | Full suite locally | not run (ADR-091: the full suite is CI on the pull request) | not run |
| 9 | Records-only checks for this review commit: `pytest -q -n 6 tests/contracts tests/golden`; `python tools/dashboard/status.py <tmp>` | `2 failed, 1083 passed, 1 skipped, 4 warnings in 392.68s`; `status.py` exit 0 | 2 known local-only failures (`test_ops_ci_timeout`), see section 8 |

## 3. Probes (through the public routes; FIXTURE data; inputs differ from the author's)

Mode B variant `ASIL_D` unless stated. "stack" is the install's first ADMINISTRATOR holding AUTHOR.

| Probe | Type | Steps | Real output | Defect? |
|---|---|---|---|---|
| P1 | P8 seam, P5 bypass | SEooC revision. Requirements 902, 903; assumption of use `AOU-901` supports 903; link `AOU-901 → 902`; stack changes the assumption (link suspect, changer = stack). Stack then deletes the link, the assumption, and **requirement 903** (not an end of the link). | `changer deletes link (403, 'APPROVAL_POLICY_VIOLATION')`; `changer deletes AoU (403, 'APPROVAL_POLICY_VIOLATION')`; `changer deletes the supported requirement REQ-PLT-903 (204, None)`; `links after []`; `blockers after ['UNTAGGED', 'NOT_REVIEWED']`; `retrace audit rows (0,)`; re-created link `is_suspect False` | **Yes — FND-014** |
| P11 | P8 seam | Link `REQ → DESIGN_OBJECT` (FIXTURE entity), source changed by stack; the target entity is then deleted at database level, as its owning module's delete does. | before `['SUSPECT_LINK', 'UNTAGGED', 'NOT_REVIEWED']`; `changer deletes link (403, …)`; after `['UNTAGGED', 'NOT_REVIEWED'] []` | **Yes — FND-014 (b)**; database level only, no public route of another kind was driven |
| P2 | P1 UNKNOWN / default, P5 | Requirement tagged `ASIL_D`, independent review, APPROVER sign-off. Then a member with **no role** sets the tag to `QM`. | before `['NO_SAFETY_APPROVAL: V-REQ REQ-PLT-921 (ASIL_D) needs a current APPROVED sign-off by a SAFETY_MANAGER …']`; `a member with no role re-tags to QM (200, None)`; after `[] review_state APPROVED` | **Yes — FND-015** |
| P6 | P5 RBAC | Accounts of kind SERVICE and of unrecorded kind get REVIEWER, APPROVER, SAFETY_MANAGER; the unrecorded one reviews and signs both approvals of stack's `ASIL_D` requirement. | grants `(200, None)` twice; `unrecorded account reviews (201, None)`; `approves (201, None) (201, None)`; `blockers []` | **Yes — FND-016** |
| P13 | P8 seam (lockfile) | Pre-0029 revision (FIXTURE: columns emptied), Mode B variant `QM`; submit; APPROVER sets Mode B / QM while IN_REVIEW; release-check. | `set while IN_REVIEW (200, None)`; `lockfile peep-lockfile/0.2 P1 findings that name the pin or the gate: []`; board `AUTOMOTIVE_ISO26262_ASPICE QM []` | **Yes — FND-018** |
| P3 | P8 seam (child draft) | SEooC parent with a requirement, an assumption of use and a link between them; FROZEN (fixture); child draft. | `child 201`; `child AoU remapped [('AOU-931', True, True)]`; `child link ends [(True, True)]`; parent's author reviews the copies: `(403, 'REVIEW_INDEPENDENCE_VIOLATION')` twice | No — works; but no test covers it (M17) |
| P3b | P6 boundary | Same parent; the variant's level changes to `ASIL_D`, later to `GENERAL_PE`; child draft of the SEooC parent. | `409 SEOOC_ASSUMPTION_REFUSED revision … is not developed as a SEooC` in both cases | Owner point O-2 (decision N-03) |
| P5 | P1 UNKNOWN | Pre-0029 revision submitted (0.2), FROZEN (fixture); APPROVER sets Mode B / `ASIL_C`. | header keys carry no pin; `Mode B without ASIL (422)`; `blank rationale (422)`; `bad decision_ref (422)`; `administrator without APPROVER (403, 'APPROVAL_POLICY_VIOLATION')`; set `200 … 'basis': 'SET_EXPLICITLY'`; board `… ASIL_C []`; lockfile still `0.2`; columns still `(None, None)` | No — as ADR-092 §2.1 |
| P7 | P5 RBAC | Roles for a user account of another tenant; deputy clears stack's roles; stack then tries to change the deputy; `peep_identity` deletes memberships. | `(200, None)` — the foreign account becomes a member; `deputy clears stack (200)`; `stack (no role) changes deputy (403, 'ROLE_CHANGE_REFUSED')`; `permission denied for table membership` | Owner point O-5 (any existing account can be made a member) |
| P8 | P5 database rule | `peep_ws` updates a variant to Mode B directly, no person recorded. | `MODE_B_NEEDS_TWO_MEMBERS: … has 0 member(s) recorded as people` | No |
| P9 | P5 RBAC (N-09) | A Mode B member with no role tags, links and deletes a requirement. | `(200, None)`, `(201, None)`, `(204, None)` | Owner point O-4 |
| P10 | P7 lifecycle | One member is reviewer and approver; then loses every role. | `reviewer also approves (201, None)`; `blockers []`; after the role loss `[]` | Owner point O-7 |
| P12 | P1, FND-007 through the route | FIXTURE `DESIGN_OBJECT` entity: link from it, tag, review. | two `CHANGE_TRACKING_MISSING` lines (link, work product); review `(409, 'REVIEW_AUTHOR_UNKNOWN')` | No — FND-007 holds through the route |
| P14 | P5 database rule | `peep_wp2` updates `compliance_profile` / `asil_level` of a DRAFT revision; inserts an `INHERITED` author row. | both updates `COMPLIANCE_PROFILE_CHANGE_REFUSED`; the author row is accepted | No (an extra author only tightens the rule) |
| P1b | — | CONTENT kinds in the registry. | 16 kinds; 2 have a change producer | Record error, FND-020 |

## 4. Planted defects

One single-line defect at a time in a `git archive` copy of `3426644`; `pytest -q -x -n 6` on
`tests/db/test_wp05_001_wt1_core.py` (CORE) and, where a database rule is touched, `tests/db/test_ph05_contract.py` (CON).

| # | Location | Defect | Result | First failing test |
|---|---|---|---|---|
| M01 | 0029 `tr_review_check` | reviewer-among-authors refusal removed | KILLED | CON `test_mode_b_review_and_approval_enforce_i3_independence` |
| M02 | 0029 `tr_approval_check` | approver-among-authors refusal (Mode B) removed | KILLED | same |
| M03 | 0029 `tr_author_check` | AUTHOR-role check removed | KILLED | `test_tc_plt_515` |
| M04 | 0029 `revision_mode_b` | UNKNOWN → never Mode B | KILLED | `test_tc_plt_542` |
| M05 | 0029 `tr_revision_profile` | immutability of the revision's profile removed | **SURVIVED** | — (no other guard: TR-4 does not cover these columns) |
| M06 | 0029 `tr_revision_profile_set_check` | A-23 `decision_ref` rule removed | KILLED | CON `test_the_database_sets_an_unknown_revision_profile_once_by_an_approver` |
| M07 | 0029 `person_member_count` | counts every account that is not AI | KILLED | `test_tc_plt_505` |
| M08 | 0029 `tr_role_change_check` | own-roles refusal removed | KILLED | CON `test_the_database_refuses_a_role_change_…` |
| M09 | 0029 `revision_profile_of` | lockfile pin never read | KILLED | `test_tc_plt_544` |
| M10 | `lockfile.write_header` | UNKNOWN profile defaulted to `GENERAL_PE` | KILLED | `test_tc_plt_542` |
| M11 | `service._p1` | "pin differs from the revision's profile" finding removed | **SURVIVED** | — (no test names this finding) |
| M12 | `service._p1` | "0.2 lockfile on a post-0029 revision" finding removed | **SURVIVED** | — (no test names this finding) |
| M13 | `review.ReviewRound.independent` | DECLARED rounds count | KILLED | `test_tc_plt_523` |
| M14 | `vmodel._blockers` | `PROFILE_UNKNOWN` never reported | KILLED | `test_tc_plt_542` |
| M15 | `trace.check_retrace` | changer check removed | KILLED | `test_tc_plt_514` |
| M16 | `trace.copy_rows` | change records not copied (suspect mark lost in the child) | KILLED | `test_tc_plt_545` |
| M17 | `service._copy` | assumptions of use not copied into the child draft | **SURVIVED** | — |
| M18 | `lockfile.stored_document` | pin left out of the stored header | KILLED | `test_tc_plt_541` |
| M19 | 0029 `tr_approval_check` | declared author of a pre-0029 round not counted as author | **SURVIVED** | — |
| M20 | 0029 `tr_assumption_of_use_check` | SEooC rule removed | KILLED | CON `test_the_database_refuses_an_assumption_of_use_outside_a_seooc_revision` |
| M21 | `trace.copy_rows` | authors not copied (`INHERITED`) | KILLED | `test_tc_plt_545` |
| M22 | `requirements.create` | `CREATED` author row not written | KILLED | `test_tc_plt_520` |
| M23 | `vmodel._blockers` | `ASIL_MISSING` never reported | KILLED | `test_tc_plt_531` |
| M24 | 0029 `tr_review_check` | `REVIEW_AUTHOR_UNKNOWN` removed | KILLED | CON `test_mode_b_review_and_approval_…` |
| M25 | `rbac.set_roles` | last-holder refusal removed (service) | SURVIVED | — the deferred database trigger refuses with the same code (second guard; acceptable) |
| M26 | `assumptions._writable` | A-24 check removed (service) | SURVIVED | — `tr_author_check` refuses with the same code (second guard; acceptable) |

26 planted, 19 KILLED, 7 SURVIVED. M25 and M26 are covered by the database rule. M05, M11, M12, M17 and M19 are test
gaps with no second guard (FND-019).

**Author's pre-hand-over table, re-run (RESPONSE §3.4).** D07 (= M15): KILLED by `_514` — reproduces. D09 (= M06):
KILLED by the named contract test — reproduces. D11 (= M20): KILLED by the named contract test — reproduces. Also
D03 (= M13), D14 (= M08), D15 (= M14), D16 (= M24) reproduce.

## 5. Status of the round-1 findings

| R1 finding | Severity | Status now | Evidence |
|---|---|---|---|
| FND-001 profile pin; child copy | Blocker | **Closed.** (a) revision columns from the variant at creation, immutable (P14); no backfill (run 4); 0.3 with pin / 0.2 without for UNKNOWN (`_541`, `_542`, M10, P5); helper reads the pin for FROZEN (`_544`, M09). (b) links, tags, authors, suspect marks and assumptions of use are copied (`_545`, P3). New, smaller points: FND-018, FND-019. | runs 3, 4; P3, P5, P14 |
| FND-002 suspect link cleared without a reviewer | Blocker | **Still open (partly fixed).** Deleting the link, an end requirement or an end assumption is refused for the changer (`_514`, M15). The mark is still cleared, with no record, by deleting a requirement whose assumption of use is an end (public route), and by any other entity delete that cascades. | P1, P11 — FND-014 |
| FND-003 declared author | Blocker | **Closed.** `author_id` refused (422); authors derived; reviewer or approver among them refused in service and database; DECLARED never independent. | `_521`, `_522`, `_523`; M01, M02, M13, M22, M24 |
| FND-004 everyone changes roles | Major | **Closed.** APPROVER or ADMINISTRATOR only, never own roles, install grant once, record required by the database. | `_503`, `_504`; M08, M25; P7 |
| FND-005 gate covers tagged items only | Major | **Closed.** Every requirement is covered (`UNTAGGED`, `NOT_REVIEWED` …); trace gaps reported (link types: N-06, owner). | `_531`, `_534` |
| FND-006 missing ASIL defaulted | Major | **Closed as written** (`ASIL_MISSING`, M23). A neighbouring hole is new: FND-015. | `_531`; P2 |
| FND-007 kinds without fingerprint | Major | **Closed as reported** (`CHANGE_TRACKING_MISSING`; P12 through the route). Producers for the other kinds are deferred (N-02, owner). | P12 |
| FND-008 withdrawn sign-off counts | Major | **Closed.** Newest record per role. | `_533` |
| FND-009 SEooC assumptions of use | Major | **Closed (built).** Table, routes, guard, change tracking, copy. The copy has no test (M17). | `_550`; M20; P3 |
| FND-010 full suite | Major | **Closed by the owner's answer (ADR-091)**; but CI on the pull request is red: FND-017. | run 7 |
| FND-011 test gaps | Minor | **Closed** for the five named gaps (tests exist; M13, M14, M15 killed). New gaps: FND-019. | section 4 |
| FND-012 `PYTHONPATH=src` | Minor | **Closed** (stated for every command). | RESPONSE §3 |
| FND-013 work-package ID, records | Minor | **Closed** (A-08; folder `tasks/WP-05-001-CORE/`). REQ / TC ID range still open (N-13). | — |

## 6. Findings of round 2

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-014 | Blocker | `src/peep/revision/requirements.py:224` (`check_retrace(… item_id=cur.id …)`), `src/peep/revision/trace.py:176-197`, `migrations/sql/0029_ph05_a1_core.sql:492-493` (assumption deleted with its requirement), `migrations/sql/0027_ph05_trace_suspect.sql:58-61` (link ends `ON DELETE CASCADE`) | R1 FND-002 is not fully fixed. In Mode B the user who changed the source can still remove a suspect link without an independent REVIEWER or SAFETY_MANAGER, and without the `RETRACE_SUSPECT_LINK` record: (a) by deleting the requirement that an assumption of use supports, when that assumption is an end of the suspect link — the requirement delete checks only links that end at the requirement itself, and the assumption and the link go by cascade; (b) by any delete of an entity of another kind that is an end of a suspect link (other modules' delete paths do not call the re-trace check, and the database has no rule). After the delete, the changer re-creates the items and the link; it starts confirmed. ADR-089 §4: a suspect link blocks "until a reviewer other than the changer re-confirms or re-traces it". | P1 (public routes: 403, 403, then 204; link gone; `SUSPECT_LINK` gone; 0 audit rows; re-created link not suspect). P11 (database level). | (a) In the requirement delete, apply the re-trace rule to every suspect link that the delete removes, including links that end at the requirement's assumptions of use; add the test through the route. (b) The service-only rule cannot cover other modules' deletes: a database rule on the delete of a suspect link in Mode B (for example, refused unless a re-trace record of the same transaction exists) closes every route at once. That is option (b)/(c) of decision N-07 and needs the owner (ADR-092 §5 item 1). | Open |
| FND-015 | Major | `src/peep/revision/vmodel.py:247-276` (`put_tag`), `:190` (safety sign-off only for `ASIL_A`…`ASIL_D`); `src/peep/revision/trace.py:83-87` (fingerprint has no tag) | The ASIL of a work-product tag decides whether a SAFETY_MANAGER must sign, but the tag is not part of what a review judged and is not protected: after an independent review and an APPROVER sign-off of an `ASIL_D` requirement, any member — also one with no role, also the author — sets the tag to `QM`; the review stays valid, `NO_SAFETY_APPROVAL` disappears and the gate is open. No record names who lowered the ASIL. A-04: every requirement "reviewed and independently approved … a missing ASIL blocks"; ADR-092 §2.4 lets `QM` waive the safety sign-off but does not say an unreviewed, later re-tag may. | P2 (blockers `['NO_SAFETY_APPROVAL …']` → re-tag by a member with no role `200` → `[]`, state `APPROVED`). P9 (no-role member tags: 200). | Owner decision 1. At least one of: a tag change after the latest review round makes the review STALE (tag in the reviewed fingerprint); in Mode B a tag write needs AUTHOR and is recorded as a change of the item; lowering an ASIL needs a SAFETY_MANAGER. Add the test. | Open |
| FND-016 | Major | `src/peep/identity/rbac.py:73-103` (`set_roles` does not look at the target's account kind); `src/peep/workflow/review.py:316-318`, `src/peep/revision/trace.py:368-370` (`_human` refuses only the AI actor kind of the request); 0029 `tr_review_check`, `tr_approval_check`, `tr_confirmation_check` | "Mode B needs two or more people" (A-19, A-22) is checked only when a variant is created as, or switched to, Mode B. Afterwards an account recorded as SERVICE, or whose kind is not recorded (UNKNOWN), can be given REVIEWER, APPROVER and SAFETY_MANAGER and can review, sign both approvals, confirm and re-trace. The independence rules are then met by an account that is not known to be a person. ADR-092 §2.3: "UNKNOWN is never defaulted to a person"; CLAUDE.md: UNKNOWN is never defaulted. No owner answer states the rule for reviewers and approvers in so many words, so the severity is the reviewer's reading. | P6 (grants 200; review 201; both approvals 201; `blockers []`). | Owner decision 2. Recommended: in Mode B the reviewer, approver, confirmer, re-tracer and the APPROVER who sets a revision profile must be an account recorded as PERSON (service and trigger), or a role is granted only to a PERSON account. Add the tests. | Open |
| FND-017 | Major | CI run 49888211775, job `test (3)`; `tests/db/test_wp05_002_standards_api.py:95-97` | CI on the pull request head is red. `test_standard_publication_is_idempotent_immutable_and_checked` asserts that `wp2.package_version` holds exactly the two standard packages, but it runs on the shared session database, where SYSTEM packages published by other tests of the same worker are visible ("Left contains 61 more items, first extra item: ('methods.ac', '1.0.0', 'METHOD', 'SYSTEM', None)"). The assertion is from WP-05-002; this change set adds a test file, which moves the files between the CI shards, and the pull request's CI now fails. Not a defect of the product code. ADR-091: CI is green before a merge into `dev/PH-05`. | Run 7. Locally the file passed in run 3 and in one two-test pairing (`2 passed`), so the failure was not reproduced here; the cause is from reading the test and `tests/db/conftest.py:110` (`private_database` exists for this case). | Make the test independent of its neighbours (`private_database`, or filter the rows on `scope = 'TENANT'`), in this branch or by the WP-05-002 owner as the lead decides; then a green CI run on the new head. | Open |
| FND-018 | Minor | `src/peep/revision/service.py:561-563` (`created_before_0029`), `src/peep/revision/lockfile.py:267-270` | A revision created before 0029 whose profile an APPROVER set **after** the submit (allowed while IN_REVIEW) keeps its `peep-lockfile/0.2` lockfile, and the freeze check accepts it because it tests "created before 0029", not "the profile is still UNKNOWN". A Mode B RELEASE can then be frozen with no pin in the hashed header. A-01: the profile and ASIL level are pinned at freeze; A-21 gives 0.2 for a revision whose values **are** UNKNOWN. The code follows ADR-092 §2.1's proposal wording ("accepted only for a revision created before 0029"), so this is also a point for the owner. The set value itself is kept in the append-only `wp2.revision_profile_set`. | P13 (`lockfile peep-lockfile/0.2`, no P1 finding, board Mode B / QM, no blocker). | At a freeze of a not-yet-frozen revision whose own profile is known, ask for 0.3 (a re-submit writes it): replace the test by "own profile is UNKNOWN". Add the test. Owner decision 3 if the proposal wording is to stay. | Open |
| FND-019 | Minor | `tests/db/test_wp05_001_wt1_core.py`, `tests/db/test_ph05_contract.py` | Test gaps shown by planted defects that no other guard catches: the revision's profile is immutable after creation (M05; the rule itself works, P14); the two new freeze findings of `_p1` — pin differs, 0.2 on a post-0029 revision (M11, M12; no test names either text); assumptions of use copied into a child draft (M17; `_550` is named "…and_copied" and RESPONSE FND-001 (b) claims the copy, but no assertion exists; the copy works, P3); the declared author of a pre-0029 round as approver (M19). Also: `CHANGE_TRACKING_MISSING` and the EVIDENCE gap are asserted on a hand-built `_Gate`, not through the route (`_534`; P12 shows the route works); "deleting the requirement takes its assumptions with it" is a comment at line 808 with no assertion; no test upgrades a database with rows from 0028 to 0029 (run 4 passes). | Section 4; run 4. | Add the tests with the fixes above. | Open |
| FND-020 | Minor | `tasks/WP-05-001-CORE/RESPONSE_r1.md`, `DECISIONS.md` | Records: (a) RESPONSE FND-007 and §4 item 6 say "the other 13 CONTENT kinds", N-02 says "all 15 CONTENT kinds"; the registry has 16 CONTENT kinds, 14 without a producer (P1b). (b) N-01's reason says TR-4 refuses "every change of most columns in other states"; TR-4 (`0001`, lines 444-463) guards the identity fields, the write-once freeze fields, and the whole row only for FROZEN, SUPERSEDED and REJECTED. The FROZEN part is true and is the part that matters (the set route works on FROZEN revisions). (c) RESPONSE header says the branch is "local only, not pushed"; it is pushed (pull request #90). (d) The stale references to `tasks/WT-1/…` of RESPONSE §4 item 7 are still there. | P1b output; `0001_platform_ws_wp2_baseline.sql:444-463`. | Correct in the next response. | Open |
| FND-021 | Minor | `migrations/sql/0029_ph05_a1_core.sql:153-156` | ADR-092 §2.1 (proposal): "a row inserted after 0029 has a profile, enforced by the insert trigger". The trigger copies the variant's values but does not refuse when it finds no variant row; the revision would then be stored as UNKNOWN without a word. Reachable only if the variant row cannot be seen by the trigger (the foreign key otherwise refuses), so the effect today is nil. | By reading; not run. | Raise an error when no variant row is found. | Open |

Counts: Blocker 1, Major 3, Minor 4 — all open.

**Checked and found in order.** Migration 0029: one head, forward-only, no backfill, old rows pass the new CHECKs
(run 4); new tables have RLS forced, tenant policy, `tr3_mutability` (RECORD for `revision_profile_set` and
`work_product_author`, CONTENT for `assumption_of_use`), truncate guards; `role_change` is append-only; replaced 0026–0028
functions keep their owner `peep_integrity`; table grants: `peep_identity` has no DELETE on `membership`, `peep_wp2` only
SELECT and INSERT on the RECORD tables (P7, grants listed from the catalogue). Module ownership: `workspace` asks
`platform.person_member_count`, the revision and workflow services ask `rbac.has_role`; no service reads another
module's table (`req.requirement` and the `wp2` tables are read as their owner `peep_wp2`). UNKNOWN: a pre-0029
revision shows `None`, is never filled from the variant, keeps the Mode B rules when the variant is or has been Mode B
(`_542`, M04, M10, M14, run 4), and a Mode A variant that never was Mode B keeps the Mode A rules (`_543`). DECLARED
rounds are never independent (`_523`, M13). A-24: service and database refuse a Mode B content write without AUTHOR
(`_515`, M03, M26). A-23: `GENERAL_PE` on a revision of a Mode B variant needs `decision_ref` (service and database; M06).
Lockfile: the pin is in the hashed header, `lockfile:verify` passes (`_541`), 0.2 keeps section E. Gate: codes and the
one-line form match `ReleaseBlockerCode`; the RELEASE freeze route refuses with the same entries under P1 (`_531`).
No manufacturer data and no standard clause value in the change set; test data are labelled FIXTURE. `openapi --check`
up to date: no locked artefact changed. Mode A golden vectors pass (run 3). Safety arithmetic: none in this change set.

**Not verified.** A real RELEASE freeze of a Mode B revision to FROZEN with a 0.3 lockfile was not driven end to end
(the tests and this review use a fixture that sets FROZEN around the triggers). FND-014 (b) was shown at database level
only. The CI failure was not reproduced locally. The full suite ran in CI only.

## 7. For the owner

### 7.1 Discrepancies and PROPOSED decisions (recorded, neither accepted nor rejected by this review)

| # | Decision | What was built | What the owner should know |
|---|---|---|---|
| O-1 | **N-01 — deviation from ADR-092.** ADR-092 §2.1 and §3 item 1 name columns on `wp2.design_revision` (`set_by`, `set_at`, `profile_set_rationale`, `profile_decision_ref`; "Proposal names"). | The explicit setting is a row of a new RECORD table `wp2.revision_profile_set`; the revision's own two columns stay NULL (P5: `(None, None)` after the set). | The API (`RevisionComplianceOut`) is the same either way. The table is append-only and set-once by its trigger; the columns would need an exception in TR-4 for FROZEN revisions. ADR-092's text "the value goes into the revision columns" and "otherwise the revision's columns" no longer describes the database: if the table is accepted, ADR-092 needs that line amended; if not, the migration changes. Options: (a) accept the table and amend ADR-092; (b) keep ADR-092 and move to columns with a TR-4 exception. |
| O-2 | N-03 — child-draft copy | A child draft of a SEooC parent that has assumptions of use is refused (409 `SEOOC_ASSUMPTION_REFUSED`) once the variant is no longer SEooC, also after a move to Mode A (P3b). | The parent is FROZEN, so its assumptions cannot be removed: no child draft of that revision can be made any more. Options: (a) keep the refusal; (b) create the child without the assumptions and say so; (c) keep them as inherited records. |
| O-3 | N-07 — re-trace rule in the service only, recorded as an audit event | As built. | FND-014 shows the service-only rule does not cover deletes that cascade. Recommended: the database rule. |
| O-4 | N-09 — what a "content write" is (A-24) | Only create and change of a requirement or assumption of use. A Mode B member with no role can tag, link and delete a requirement (P9). | Tied to FND-015 (the tag decides the safety sign-off). |
| O-5 | N-04, N-05 — `account_kind`, install command | As ADR-092's example. An ADMINISTRATOR can make any existing user account a member, also one of another tenant, whatever its kind (P7). | Tied to FND-016. |
| O-6 | N-02, N-06, N-08, N-10, N-11, N-12, N-13 | As described in `DECISIONS.md`. N-02: 14 CONTENT kinds have no change producer; a Mode B revision that traces or tags them cannot be released, and such an item cannot be reviewed (`REVIEW_AUTHOR_UNKNOWN`, P12). N-11: assumptions of use are not in the revision's content hash. | Confirm or correct each. |
| O-7 | Not in `DECISIONS.md` | One member may be reviewer, APPROVER and SAFETY_MANAGER of the same item; a sign-off keeps counting after the signer lost the role (P10). Items written before 0029 have no recorded author: they cannot be reviewed in Mode B until someone changes them, and then only the changer is an author. | Confirm that two people (author; reviewer and approver) are enough for I3, and that a sign-off is judged by the role held when signing. |

### 7.2 Decisions the reviewer believes need the owner

1. **Who may set or lower the ASIL of a work product, and does a tag change reopen the review?** (FND-015) Options:
   (a) *recommended* — a tag change after the latest review round makes the review STALE, and in Mode B a tag write
   needs AUTHOR; (b) lowering an ASIL needs a SAFETY_MANAGER; (c) as built. Impact of (c): the safety sign-off can be
   waived by anyone after the review.
2. **Must a Mode B reviewer, approver and confirmer be an account recorded as a person?** (FND-016) Options:
   (a) *recommended* — yes, checked in the service and the database; (b) as built: only the count at the switch to
   Mode B. Impact of (b): a service account or an account of unknown kind can provide the independence.
3. **A pre-0029 revision whose profile was set after its submit** (FND-018): (a) *recommended* — the freeze asks for a
   re-submit so the lockfile carries the pin (0.3); (b) as built and as ADR-092's proposal reads: frozen with 0.2, the
   value read from the record.
4. **The re-trace rule in the database** (FND-014, O-3; ADR-092 §5 item 1): (a) *recommended* — a database rule on the
   delete of a suspect link in Mode B, with a re-trace record; (b) service checks in every delete path of every module.
5. **N-01** (O-1) and the child-draft dead end (O-2).

## 8. Gate status

Gate status: **REWORK_REQUIRED**

One open Blocker (FND-014: round-1 FND-002 is only partly fixed) and three open Majors (FND-015, FND-016, FND-017).
CI on the pull request is red (`test (3)`). Ten of the thirteen round-1 findings are closed without reservation;
FND-002 stays open, FND-006 and FND-010 are closed as written with a new finding next to each.

Records-only checks for this review commit (CLAUDE.md): `pytest -q -n 6 tests/contracts tests/golden` → `2 failed, 1083 passed, 1 skipped, 4 warnings in 392.68s (0:06:32)`; the two failures are `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]` (`worker 'gw0' crashed` instead of a `Timeout` text), the known local-only cases on this Windows computer (round 1 run 6; RESPONSE §3.2); the file is not touched by this change set and passes in CI. `python tools/dashboard/status.py <tmp>` → exit 0.
