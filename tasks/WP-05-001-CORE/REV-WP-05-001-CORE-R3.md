# REV-WP-05-001-CORE-R3 — independent review of work package WP-05-001-CORE (PH-05 core), round 3

| Field | Value |
|---|---|
| Work package | `WP-05-001-CORE` (was WT-1; OWNER-ANSWERS-R1 A-08), pull request #90 into `dev/PH-05` |
| Branch / commit reviewed | `task/WT-1-CORE` at `1ce687a` (= `origin/task/WT-1-CORE`, the pull request head). Fix round 2 = `bee7c92`, `5253497`, `015ae8d`, `06bbbf3`, then the merge of `dev/PH-05` (`1ce687a`). Change set `git diff origin/dev/PH-05...1ce687a` (merge base `416f8f1`): 38 files, +5106 / −181. Round-2 delta read as `git diff 0df5338..1ce687a`. |
| Mode | Mode B rules (`AUTOMOTIVE_ISO26262_ASPICE`), Mode A (`GENERAL_PE`) kept; reviewed against both |
| Reviewer | Claude, model `claude-fable-5-2`, fresh session, no authoring context. Read-only: nothing fixed, nothing approved. |
| Author (as recorded) | Fix round 2: Claude (Opus 5.5), `RESPONSE_r2.md`. Same tier as the reviewer (A-15). |
| Authority | ADR-092 as amended, `contracts/`, `tasks/PH-05/OWNER-ANSWERS-R1.md` A-01 … A-36, ADR-091 (round 3 is the last review round) |
| Date | 2026-12-17 |
| Review branch | `rev/WP-05-001-CORE-R3` (this file only; not pushed to the task branch, not merged) |

`RESPONSE_r2.md` and `DECISIONS.md` were opened at the start to learn what to verify (the launching session named
them). Every claim in them that this file relies on was re-run here; nothing is taken from them unchecked.

## 1. Inputs read

| File | Reason |
|---|---|
| `CLAUDE.md`, `tasks/README.md` (probe types), `tasks/templates/REVIEW_TEMPLATE.md` | Rules and the review form |
| `tasks/WP-05-001-CORE/REV-WP-05-001-CORE-R2.md` | Round-2 findings to verify |
| `tasks/PH-05/OWNER-ANSWERS-R1.md`, `docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md` (round-2 diff) | Owner answers A-25 … A-36 and the amended contract |
| `tasks/WP-05-001-CORE/RESPONSE_r2.md`, `DECISIONS.md`, diff of `RESPONSE_r1.md` | Author's claims, PROPOSED decisions, FND-020 corrections |
| `migrations/sql/0029_ph05_a1_core.sql` (full), `migrations/versions/0029_ph05_a1_core.py` | The migration amended in place (N-20) |
| `src/peep/revision/trace.py`, `vmodel.py`, `assumptions.py`, `src/peep/workflow/review.py`, `src/peep/identity/rbac.py` (full); `requirements.py` (service part); diffs of `service.py`, `lockfile.py`, `profile.py`, `identity/local.py`, `api/models_ph05.py` | Changed code |
| `migrations/sql/0027_ph05_trace_suspect.sql` (links, `tr_mark_suspect`, confirmation) | The rule the re-trace check sits on; basis of FND-022 |
| `src/peep/db/copying.py` (`copy_table`, `rewrite`) | Called by the child-draft copy (A-32) |
| `src/peep/api/routes/*.py` (list of write routes on a revision only) | Which content writes exist (A-30) |
| `tests/db/test_wp05_001_wt1_core.py` (helpers and the fix-round-2 tests in full; diff of the rest), diffs of `tests/db/test_ph05_contract.py`, `tests/db/test_wp05_002_standards_api.py`; `tests/db/api_support.py`, `tests/db/conftest.py` (`private_database`) | The tests, the fixtures, the one-line change in another package's test |
| `docs/architecture/registers/register_data.py` (diff) | Register row ADR-092; duplicate IDs |

No task brief exists for this work package (`tasks/WP-05-001-CORE/` has none; `tasks/PH-05/STAGE_PLAN.md` names no
known bug type), so the "known bug types" step of the template has no entry.

## 2. Runs

Worktree `C:\PEEP\worktrees\rev-wp001-r3` at `1ce687a`; planted defects in `git archive` copies; own throwaway
`postgres:16` container (`rev-wp001-r3-pg`, 127.0.0.1:55493, removed afterwards); Python
`C:\PEEP\peep-platform\.venv\Scripts\python.exe`; every command with `PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
PEEP_REQUIRE_DB=1`. `import peep` resolved to `C:\PEEP\worktrees\rev-wp001-r3\src\peep\__init__.py`.

| # | Command | Real output | Result |
|---|---|---|---|
| 1 | `ruff check src tests migrations tools` | `All checks passed!` | pass |
| 2 | `python -m peep.api.openapi --check` | `openapi: up to date` | pass |
| 3 | Area tests: `pytest -q -n 5 -m "not serial" tests/db/test_wp05_001_wt1_core.py tests/db/test_ph05_contract.py tests/db/test_ph05_api.py tests/db/test_wp05_002_standards_api.py tests/api/test_api_contract.py tests/api/test_ph05_a1_contract.py tests/db/test_revision.py tests/db/test_s2rel_api.py tests/db/test_baseline.py tests/contracts/test_migration_heads.py tests/contracts/test_registers_in_sync.py` | `676 passed, 5 warnings in 3512.66s (0:58:32)` (slow because the planted-defect runs shared the database server) | pass |
| 4 | Migration chain: one head `0029`, `down_revision = "0028"` (`test_migration_heads.py`, in run 3); upgrade 0028 → head with rows (`test_tc_plt_560`, in run 3) | passed | pass |
| 5 | Register IDs, duplicates (own script over `register_data.py`) | `225 leading ids; duplicates: none` | pass |
| 6 | Reviewer probes, 9 tests through HTTP and the module roles (section 3) | `7 passed`, `2 passed`; printed output quoted in section 3 | findings below |
| 7 | Planted defects, 22 + 1 double + 2 author re-runs (section 4) | 11 KILLED, 11 SURVIVED; double SURVIVED; author's two KILLED | FND-024 |
| 8 | CI on pull request #90, run 49929217168, head `1ce687a` (`gh pr checks 90`) | `scope pass 4s`, `stack pass 2m21s`, `ui pass 26s`, `test (1) pass 13m1s`, `test (2) pass 19m45s`, `test (3) pass 23m46s`; run conclusion `success` | **green** |
| 9 | Full suite locally | not run (ADR-091: the full suite is CI on the pull request) | not run |
| 10 | Records-only checks for this review commit: `pytest -q -n 7 tests/contracts tests/golden`; `python tools/dashboard/status.py <tmp>` | `2 failed, 1089 passed, 1 skipped, 4 warnings in 453.10s`; `status.py exit 0`, seven files | the 2 failures are `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]` (`worker 'gw0' crashed` instead of the `Timeout` text): the known cases of this Windows computer (round 2 run 9); the file is not in the change set and passes in CI (run 8) |

## 3. Probes (public routes unless marked "db"; FIXTURE data; inputs differ from the author's)

"stack" is the install's first ADMINISTRATOR. "db" = a statement as the module role `peep_wp2` / `peep_identity`,
around the services.

| Probe | Type | Steps | Real output | Defect? |
|---|---|---|---|---|
| R3-P1 | P8 seam, P3 change after the fact (A-27) | Mode B `ASIL_C`. stack (AUTHOR, REVIEWER) changes the source of a link; a second AUTHOR then changes the same source again (one character); stack then confirms, and in a second revision deletes, the link. | `stack confirms own change (403, 'APPROVAL_POLICY_VIOLATION')`; `change id moved True`; `stack (first changer) confirms after other's change (201, None)`; `stack (first changer) deletes after other's change (204, None)`; blockers afterwards hold no `SUSPECT_LINK`; `retrace rows (1,)` naming stack | **Yes — FND-022** |
| R3-P2 | P5 bypass, P6 (A-27, A-30) | Mode B SEooC. Two suspect links from a changed requirement, one ending at an assumption of use, one at a requirement. The changer tries every delete route; then reviewers with one role each; then db statements. | changer: target requirement `403`, requirement supported by the assumption `403`, assumption `403`, source `403`, both links `403`; `independent REVIEWER without AUTHOR … (403)`; `independent AUTHOR without REVIEWER … (403)`; `links left 2`. db: assumption delete, requirement delete `REFUSED APPROVAL_POLICY_VIOLATION`; update of the suspect columns and TRUNCATE `permission denied`; re-trace record by AUTHOR-only and by REVIEWER-only `REFUSED`; a record of an earlier transaction, then `db delete link in a later tx REFUSED APPROVAL_POLICY_VIOLATION`; update of the record `permission denied`. `independent AUTHOR+REVIEWER deletes r3 (204)`; one audit event | No — FND-014 is closed |
| R3-P3 | P2, P5 (A-25) | Mode B `ASIL_B`; requirement tagged `ASIL_B`, reviewed, APPROVER sign-off. | `no-role member lowers to QM (403)`; `AUTHOR lowers B->A (403)`; `APPROVER without AUTHOR lowers to QM (403)`; `SAFETY_MANAGER … lowers (403)`; same ASIL, other stage `200`, review still current; `AUTHOR raises B->C (200) ['REVIEW_STALE']`; `AUTHOR back C->B (403)`. db: `db delete tag ACCEPTED`, `db insert tag QM after delete ACCEPTED`, `tag now [('QM',)] records [(None, 'ASIL_B'), ('ASIL_B', 'ASIL_C')]`; board `REVIEW_STALE …`, `approvals stale [True]`. Mode A: no-role member lowers `200`, review `STALE` | Route: no — FND-015 closed. db: FND-025 (Minor) |
| R3-P4 | P5 RBAC (A-26, A-31) | Account of kind AI; SERVICE account holding APPROVER from the Mode A time; foreign account. | AI-kind: REVIEWER, APPROVER, SAFETY_MANAGER `403 ROLE_CHANGE_REFUSED`; AUTHOR `200`; ADMINISTRATOR `200`. `SERVICE approver sets Mode B profile (403)`, `… GENERAL_PE with ref (403)`, `db profile set by SERVICE REFUSED`. `APPROVER (not administrator) adds foreign account (403, 'ROLE_CHANGE_REFUSED')`; `db home tenant rewrite REFUSED RECORD_IMMUTABLE`; `install grant of a foreign account in a tenant with no administrator ('ADMINISTRATOR',)` | No — FND-016 closed. Owner points O-3, O-4 |
| R3-P5 | P8 seam lockfile (A-29) | Pre-0029 revision (FIXTURE), submit, APPROVER sets Mode B / `ASIL_A` while IN_REVIEW; a second one set while DRAFT, then submitted. | `lockfile while UNKNOWN peep-lockfile/0.2`; P1: `a peep-lockfile/0.2 lockfile carries no compliance pin, but the revision's profile is known (AUTOMOTIVE_ISO26262_ASPICE); return and re-submit it … (A-29)`; `set while DRAFT then submit peep-lockfile/0.3 AUTOMOTIVE_ISO26262_ASPICE ASIL_A []` | No — FND-018 closed |
| R3-P6 / P8 | P5 (A-30) | Mode B. A member with no role: requirement create and edit; then, on a full install, `POST /revisions/{id}/system-root`. | requirement create `403`, edit `403`; `no-role: system root (structure content) (201, None)`; `entities of the revision by kind [('DESIGN_OBJECT', 'CONTENT', 1), ('PORT_INSTANCE', 'CONTENT', 1), ('STAGE_CONFIGURATION', 'CONTENT', 1)]` | Owner discrepancy — FND-023 |
| R3-P7 | P8 seam child draft (A-32) | SEooC parent with an assumption that is the source of a suspect link; variant to Mode B `QM`; child draft. | `child 201`; `child AoU [('AOU-741', True)]`; `child links suspect [True]`; `changer deletes flagged AoU that is an end of a suspect link (403)`; `create new AoU in child (409, 'SEOOC_ASSUMPTION_REFUSED')`; `db flag cleared REFUSED` | No |
| R3-P9 | P7 lifecycle (A-32, A-26 / N-16) | SEooC revision; variant to `GENERAL_PE` with `decision_ref`; then a SERVICE account gets the signing roles; child draft. | `variant to GENERAL_PE (200)`; `SERVICE gets REVIEWER+APPROVER+SAFETY_MANAGER (200)`; `SERVICE reviews in the revision pinned Mode B (403, 'APPROVAL_POLICY_VIOLATION')`; `child in Mode A 201`; `child AoU [('AOU-761', True)] profile GENERAL_PE None blockers []` | No; owner point O-3 |

## 4. Planted defects

One single-line defect at a time in a `git archive` copy of `1ce687a`; each run is
`pytest -q -x -n 6 tests/db/test_wp05_001_wt1_core.py tests/db/test_ph05_contract.py` (66 tests).

| # | Location | Defect | Result | First failing test / why it survives |
|---|---|---|---|---|
| R01 | 0029 `tr_trace_link_retrace_guard` | "record of the same transaction" removed (any earlier record licenses the delete) | **SURVIVED** | no test; no second guard (probe R3-P2 shows the rule works) |
| R02 | 0029 `tr_retrace_check` | AUTHOR check (A-30) removed | SURVIVED | service refuses first (`require_author`); db rule untested |
| R03 | 0029 `tr_retrace_check` | `require_person` (A-26) removed | SURVIVED | service refuses first; db rule untested |
| R04 | 0029 `tr_tag_change_check` | removing an ASIL no longer counts as lowering | SURVIVED | service refuses first; the db test tries `QM` only |
| R05 | `vmodel.lowers` | removing an ASIL no longer counts as lowering | KILLED | `test_tc_plt_535` |
| R06 | 0029 `tr_role_change_check` | APPROVER dropped from the A-26 role list | SURVIVED | service refuses first; the db test tries REVIEWER only |
| R07 | `service._copy` | an already flagged assumption loses its flag in a SEooC child | **SURVIVED** | no test; no second guard |
| R08 | `profile.set_unknown` | `require_person` (A-26) removed | SURVIVED | db trigger refuses with the same code — but see R08+R13 |
| R09 | 0029 `tr_assumption_of_use_check` | "same statement as the parent's" removed | KILLED | `test_tc_plt_551` |
| R10 | 0029 `tr_role_change_check` | home tenant "is recorded" instead of "is this tenant" | KILLED | `test_tc_plt_517` |
| R11 | `vmodel.put_tag` | first ASIL of a tag not recorded | KILLED | `test_tc_plt_535` |
| R12 | 0029 `tr_confirmation_check` | `require_person` removed | KILLED | `test_tc_plt_517` |
| R13 | 0029 `tr_revision_profile_set_check` | `require_person` removed | SURVIVED | service refuses first — but see R08+R13 |
| R14 | 0029 `tr_tag_asil_guard` | the record need not name the new ASIL | SURVIVED | service writes the right record; db rule untested |
| R15 | `requirements.delete` | `require_author` removed | KILLED | `test_tc_plt_516` |
| R16 | `trace.create` | `require_author` removed | KILLED | `test_tc_plt_516` |
| R17 | `service._p1` | 0.2 lockfile of a known profile accepted (= author's Q11) | KILLED | `test_tc_plt_546` |
| R18 | `rbac.set_roles` | an account with no recorded home tenant passes | SURVIVED | db trigger refuses with the same code (second guard; acceptable) |
| R19 | 0029 `tr_retrace_check` | changer accepted | KILLED | `test_tc_plt_519` |
| R20 | `trace.check_retrace` | changer accepted | SURVIVED | db trigger refuses with the same code (second guard; acceptable) |
| R21 | 0029 `tr_tag_change_check` | AUTHOR check removed | KILLED | `test_tc_plt_516` |
| R22 | `review._approvals` | sign-off not stale on an ASIL change | KILLED | `test_tc_plt_535` |
| R08+R13 | both, in one copy (not a single-line defect; shown as evidence) | A-26 for the revision-profile setting removed in service and database | **SURVIVED** | `66 passed`: no test sets a revision profile as a non-person |

22 planted: 11 KILLED, 11 SURVIVED. R18 and R20 are covered by the database rule. R01, R07 and R08+R13 have no test and
no second guard; R02, R03, R04, R06 and R14 are database rules that no test exercises (FND-024).

**Author's pre-hand-over table, re-run (RESPONSE_r2 §3.4).** Q01 (delete guard never fires): KILLED by `test_tc_plt_519`
— reproduces. Q04 (`vmodel.lowers` always False): KILLED by `test_tc_plt_535` — reproduces. Q11 (= R17): KILLED by
`test_tc_plt_546` — reproduces. The author's probes P1, P2, P6, P11, P13 reproduce in R3-P2 … R3-P5 with other inputs.

## 5. Status of the round-2 findings

| R2 finding | Severity | Status now | Evidence |
|---|---|---|---|
| FND-014 suspect link cleared by a cascading delete | Blocker | **Closed.** Service: the requirement delete re-traces the links of the requirement and of its assumptions of use. Database: `tr_retrace_guard` refuses every Mode B delete of a suspect link without a re-trace record of its transaction; the record needs an independent REVIEWER or SAFETY_MANAGER, AUTHOR and a person. A neighbouring hole is new: FND-022. | R3-P2; `_518`, `_519`; R19, Q01 |
| FND-015 ASIL lowered after the review | Major | **Closed (A-25).** Lowering needs APPROVER (and AUTHOR); every ASIL change is recorded; a round stores the ASIL it judged; a different ASIL makes the round and its sign-offs STALE. | R3-P3; `_535`; R05, R11, R22 |
| FND-016 non-person reviewers and approvers | Major | **Closed (A-26).** Role grant refused in a tenant with a Mode B variant; review, sign-off, confirmation, re-trace and profile setting by a non-person refused in a Mode B revision (service and database). | R3-P4, R3-P9; `_517`; R12 |
| FND-017 CI `test (3)` red | Major | **Closed.** The test runs on a database of its own (`private_stack`); both exact-list assertions are unchanged; CI is green on the head. | run 8; diff of `test_wp05_002_standards_api.py` |
| FND-018 0.2 lockfile after a late profile | Minor | **Closed (A-29).** | R3-P5; `_546`; R17 |
| FND-019 test gaps | Minor | **Closed** for the named gaps (`_524`, `_536`, `_546`, `_547`, `_551`, `_518`, `_560` exist and pass). New gaps: FND-024. | run 3; section 4 |
| FND-020 record errors | Minor | **Closed** (16 / 14 kinds; TR-4 sentence; "pushed"; ADR-092 source path). | diffs of `RESPONSE_r1.md`, `DECISIONS.md`, ADR-092 |
| FND-021 insert trigger without a variant | Minor | **Closed.** The trigger raises (`foreign_key_violation`, text "cannot take its profile"). | `_547`; `test_baseline` in run 3 |

## 6. Findings of round 3

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-022 | Major | `migrations/sql/0027_ph05_trace_suspect.sql:138-147` (`tr_mark_suspect`: "a link already suspect takes the newest change"); `migrations/sql/0029_ph05_a1_core.sql:339-343` (`tr_confirmation_check`), `:389-394` (`tr_retrace_check`); `src/peep/revision/trace.py:186-198` (`check_retrace`), `:365-369` (`confirm`) | In Mode B "the changer" of a suspect link is only the user of the **newest** change record. When the source was changed by A and afterwards by B, A — who made a change no independent reviewer has looked at — may confirm the link or delete it; the re-trace record then names A as the independent re-tracer. B's change may be one character and needs no intent. ADR-089 §4: suspect "until a reviewer other than the changer re-confirms or re-traces it"; A-27: no clearing "without an independent reviewer (not the changer)". The newest-change rule is from 0027 (already in `dev/PH-05`), but the checks that apply it are written or replaced by this change set, and it defeats the rule A-27 was given to close. | R3-P1: `stack confirms own change (403)`; after the second author's change `(201, None)` and, in a second revision, `(204, None)` with `retrace rows (1,)`; no `SUSPECT_LINK` blocker left. | Treat as changers every user with a change record of the source item since the link was last confirmed (or created): in `check_retrace`, `confirm`, `tr_confirmation_check` and `tr_retrace_check`. Add the test through the routes and one database test. Owner decision 1 (it changes a rule 0027 states in a comment). | Open |
| FND-023 | Minor (owner discrepancy) | `src/peep/revision/trace.py:165-170` (`require_author`, called from requirements, assumptions, tags, links only); `docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md:158-165`; `RESPONSE_r2.md` §4 "Limits"; `DECISIONS.md` N-18 | A-30: "In Mode B all content writes need AUTHOR: create, edit, tag, link, delete." Built for requirements, assumptions of use, tags and trace links. CONTENT of the other modules in a Mode B revision (structure, parameters, component assignments, allocations …) is written by a member with no role. ADR-092 says "Today: requirements and assumptions of use …" but neither the response's "Limits" nor N-18 states this as a limit of A-30. Such content is under the Mode B gate only when it is tagged or linked. Whether A-30 means every CONTENT kind is the owner's to say (the question was about N-09). | R3-P6 / P8: requirement create `403`; `system root (201, None)`; three CONTENT entities written. | Record the limit in `DECISIONS.md` and ADR-092 §2.2 as an open owner point; build the check in the other modules' write paths (through a port, not their tables) if the owner means all kinds. Owner decision 2. | Open |
| FND-024 | Minor | `tests/db/test_wp05_001_wt1_core.py`, `tests/db/test_ph05_contract.py` | Test gaps shown by planted defects. No test and no second guard: the "same transaction" condition of the delete guard (R01); the flag kept when a flagged assumption is copied into a SEooC child (R07, DECISIONS N-19 "kept when already set"); A-26 for the revision-profile setting, service and database (R08+R13). Database rules that no test exercises (the service refuses first): AUTHOR and person in the re-trace record (R02, R03), removal of an ASIL by a non-APPROVER (R04), APPROVER and SAFETY_MANAGER in the A-26 role-change rule (R06), "the record names the new ASIL" (R14). RESPONSE §3.4 says "every rule has at least one defect KILLED": true per answer, not per database rule. | Section 4. | Add the tests (each is one `refused_in_db` line or one route call). | Open |
| FND-025 | Minor | `migrations/sql/0029_ph05_a1_core.sql:469-480, 775-776` (`tr_asil_guard` is BEFORE UPDATE only) | Around the service, the module role lowers an ASIL with no APPROVER and no record by deleting the tag row and inserting it again with `QM`. The staleness rule still catches it (`REVIEW_STALE`, sign-off stale), and no route deletes a tag, so the gate is not opened; what is lost is the record of who lowered it. A-25 does not name the database, so this is a limit of the PROPOSED shape N-15, not a breach of the answer. | R3-P3: `db delete tag ACCEPTED`, `db insert tag QM after delete ACCEPTED`, records unchanged, `REVIEW_STALE`. | Guard DELETE and INSERT of a tag in Mode B the same way (an insert whose entity had a tag-change record needs a record), or state the limit in N-15. | Open |
| FND-026 | Minor | `tasks/PH-05/OWNER-ANSWERS-R1.md` rows A-26, A-28, A-29, A-32, A-33, A-34 | The reviewer cannot check the rows against the chat; the launching session relayed each answer as one short sentence. Against that, these rows carry more: A-26 "(`account_kind` PERSON)"; A-28 "(and its register row) accordingly; no TR-4 exception"; A-29 "the freeze check accepts 0.2 only while …"; A-32 "`SEOOC_ASSUMPTION_REFUSED` no longer blocks that case (the code stays for its other use if ADR-092 still needs it)"; A-33 and A-34 list what was confirmed. A-36 asked for exactly this kind of wording to be moved out of A-21 … A-24 (done; those four rows are clean). None of the extra wording contradicts what was built. | The file, lines 82-93. | The coordinating session, which holds the chat, confirms each row or cuts it to the owner's words and moves the rest into ADR-092. | Open |

Counts: Blocker 0, Major 1, Minor 4.

**Checked and found in order.** A-28: table kept, ADR-092 §2.1 / §3 / §5 and the register row amended, registers in
sync (run 3), no TR-4 change. A-29: `_p1` tests "own profile is UNKNOWN"; `created_before_0029` is gone. A-31: service
and trigger, for APPROVER and ADMINISTRATOR alike; `home_tenant_id` is recorded once. A-32: child created, copy flagged,
flag immutable, change refused, delete allowed; also after a move to Mode A (R3-P9). A-33 … A-35: records only. A-36:
rows A-21 … A-24 cut, wording in ADR-092 §2.1–§2.3. Migration 0029 edited in place (N-20): one head, forward-only, the
new tables have RLS forced, tenant policy, `tr3_mutability` RECORD, truncate guards, owner `peep_integrity` for the new
and replaced functions, SELECT / INSERT only for `peep_wp2`; the upgrade test `_560` starts at 0028 with rows and
asserts the new columns (`home_tenant_id`, `subject_asil`) stay NULL — coherent with the amended file. The change in
`tests/db/test_wp05_002_standards_api.py` adds a fixture and moves one test onto a database of its own; no assertion
changed, nothing weakened (its exact-list assertions are stricter in isolation). `AssumptionOfUseOut.flagged_for_review`
is the only contract change; `openapi --check` up to date. No manufacturer data, no standard clause value; test data
are FIXTURE. UNKNOWN: an account of unrecorded kind is not a person, an unrecorded home tenant is no tenant's, a
pre-0029 revision stays UNKNOWN.

**Not verified.** A real RELEASE freeze of a Mode B revision to FROZEN was not driven end to end (the freeze route
answered `403 APPROVAL_POLICY_VIOLATION` to the probe's user before P1 was reached; the P1 finding was read from
`release-check`). Whether any database outside the tests already ran the earlier 0029 (N-20) was not checked: the
owner's local stack was not touched. The owner's words in chat (FND-026). The full suite ran in CI only.

## 7. For the owner

### 7.1 Discrepancies and PROPOSED decisions (observations; neither accepted nor rejected here)

| # | Decision | What was built | What the owner should know |
|---|---|---|---|
| O-1 | N-18 — A-30 in the database | The service checks every write; the database checks the rows that name their writer (author rows, tag-change and re-trace records). A plain link create, the delete of a link that is not suspect, and a requirement or assumption delete are service-only. | Not a contradiction of A-30 (it does not name the database; A-27 does, and is built there). A write around the service by the module role is not refused for those rows. |
| O-2 | N-15 — shape of A-25 | APPROVER rule in Mode B only; staleness in both modes; lowering also needs AUTHOR (A-30). | An APPROVER without AUTHOR cannot lower (`403`). After a raise, going back to the reviewed level is a lowering and needs an APPROVER. Going back makes the old round current again. |
| O-3 | N-16 — "in Mode B" for holding a role | The grant is refused only while a variant of the tenant is Mode B **now**. | After the only Mode B variant moved to Mode A, a SERVICE account received all three signing roles (`200`) although a revision pinned to Mode B exists; it still cannot sign there (`403`). An AI-kind account may hold AUTHOR and ADMINISTRATOR. |
| O-4 | N-17 — home tenant | Column written by the bootstrap; the install grant is not checked. | The install command made an account of another tenant the first ADMINISTRATOR (R3-P4). Accounts created before 0029 that are not yet members cannot be added; no command records their tenant. |
| O-5 | N-19 — flagged assumptions | Shown in the API; the gate does not look at the flag. | Nothing forces the review the flag asks for. |
| O-6 | N-20 — 0029 amended in place | As described. | Any database that ran the earlier 0029 (author's or CI-like local stacks) must be rebuilt, not upgraded. |
| O-7 | N-03, N-06, N-10, N-11, N-13, N-14 | As in `DECISIONS.md`. | No contradiction with an owner answer or the contract was found. |

### 7.2 Decisions the reviewer believes need the owner

1. **Who is "the changer" of a suspect link when its source was changed more than once?** (FND-022) Options:
   (a) *recommended* — everyone who changed the source since the link was last confirmed; none of them may confirm or
   re-trace it; (b) as built — only the user of the newest change. Impact of (b): the author of an unreviewed change
   clears the mark as soon as anyone else edits the same item.
2. **Does A-30 cover the content of every module, or the four kinds of write it lists?** (FND-023) Options:
   (a) every CONTENT write of a Mode B revision needs AUTHOR — the other modules' write paths get the check, in this
   work package or the ones that own them; (b) as built — requirements, assumptions of use, tags and links; recorded as
   the meaning of A-30. Impact of (b): a member with no role edits structure, parameters and assignments of a Mode B
   revision.
3. **Round 3 is the last review round (ADR-091).** FND-022 is the one open Major. Options: (a) fix it on this branch
   with its tests, then merge on the owner's word; (b) merge now and open a follow-up work package for FND-022 …
   FND-025 before any Mode B release.

## 8. Gate status

Gate status: **REWORK_REQUIRED**

All eight round-2 findings are closed and every owner answer A-25 … A-36 is built where the answer says (service, and
database for A-25 … A-27, A-31, A-32). CI on the pull request head is green. One Major is open: FND-022, an I3
independence gap of the suspect-link rule that A-27 was meant to close for good. Four Minors (FND-023 … FND-026). By the
review form an open Major is REWORK_REQUIRED; the owner decides (7.2 item 3).

Records-only checks for this review commit (CLAUDE.md): `pytest -q -n 7 tests/contracts tests/golden` →
`2 failed, 1089 passed, 1 skipped, 4 warnings in 453.10s (0:07:33)`, the two failures being the known local-only
`test_ops_ci_timeout` cases named in run 10; `python tools/dashboard/status.py <tmp>` → exit 0.
