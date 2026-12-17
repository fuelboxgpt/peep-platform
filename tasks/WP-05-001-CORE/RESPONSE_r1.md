# WP-05-001-CORE — response to review round 1 (fix round 1)

| Field | Value |
|---|---|
| Review | `tasks/WP-05-001-CORE/REV-WP-05-001-CORE-R1.md` (was `tasks/WT-1/REV-WT-1-R1.md`; REWORK_REQUIRED: 3 Blocker, 7 Major, 3 Minor) |
| Work package | `WP-05-001-CORE` (was WT-1; OWNER-ANSWERS-R1 A-08) |
| Contract built to | ADR-092 (PH-05 contract amendment A1) and OWNER-ANSWERS-R1 A-01 … A-06, A-17 … A-19, A-21 … A-24 |
| Branch | `task/WT-1-CORE` (pushed, pull request #90 — corrected in fix round 2, review R2 FND-020 c; worktree `C:\PEEP\worktrees\wt-1`); merged `origin/dev/PH-05` first (`6005a36`) |
| Author | Claude (Opus 5.5, fix-round author session; the round-0 author was Fable 5.2) |
| Date | 2026-12-17 |
| Status | Everything new is **PROPOSED**; decisions in `DECISIONS.md` (N-01 … N-13). Nothing approved, nothing merged. |

Every command in this report ran with `PYTHONPATH=src` from the worktree root and the interpreter
`C:\PEEP\peep-platform\.venv\Scripts\python.exe` (FND-012), against an own `postgres:16` container on 127.0.0.1:55471
with `PEEP_REQUIRE_DB=1`.

## 1. Findings

| Finding | Severity | Response | Where (code; tests) |
|---|---|---|---|
| FND-001 | Blocker | **Fixed (A-01, A-17, A-21; N-01, N-03, N-12).** (a) `wp2.design_revision` gets `compliance_profile` and `asil_level`, copied from the variant when the draft is created and never changed (`COMPLIANCE_PROFILE_CHANGE_REFUSED`). Revisions created before 0029 keep NULL = UNKNOWN; nothing is backfilled. Submit writes `peep-lockfile/0.3` with the pin in the header (hashed), or `peep-lockfile/0.2` without a pin when the profile is UNKNOWN. `platform.revision_profile_of` reads the lockfile pin for FROZEN / SUPERSEDED revisions, else the draft-creation value, else the explicit setting, else UNKNOWN. The freeze check P1 compares the pin with the revision's values. A later variant change no longer reaches an existing revision (probe P8). (b) A child draft copies trace links, tags, authors (`INHERITED`), the change records that keep a suspect link suspect, and assumptions of use. | `migrations/sql/0029_ph05_a1_core.sql` §1–2; `src/peep/revision/lockfile.py`, `service.py` (`_p1`, `_copy`), `trace.py` (`copy_rows`), `vmodel.py` (`copy_rows`); tests `test_tc_plt_541`, `_542`, `_544`, `_545`; `test_revision.py`, `test_s2rel_api.py` expect 0.3 |
| FND-002 | Blocker | **Fixed in the service (N-07); a database rule or table is an open owner point (ADR-092 §5 item 1).** In Mode B a suspect link is deleted, directly or by deleting a requirement at one of its ends, only by a REVIEWER or SAFETY_MANAGER who is not the changer. The changer is refused even when they hold REVIEWER. Each re-trace writes an `audit_event` `RETRACE_SUSPECT_LINK` (append-only). Mode A is unchanged. | `trace.py` (`check_retrace`, `audit_retrace`), `requirements.py` (delete); `test_tc_plt_514` (probe P1) |
| FND-003 | Blocker | **Fixed (A-02, A-18).** `ReviewRoundIn.author_id` is refused with 422. The authors are derived from `wp2.work_product_author`: `CREATED` by the producer, `CHANGED` by a trigger on each recorded change, `INHERITED` on a copy. The replaced 0028 triggers store `author_ids` and set `author_id` NULL. In Mode B a reviewer or approver among the authors gets 403 `REVIEW_INDEPENDENCE_VIOLATION`, and a subject with no recorded author gets 409 `REVIEW_AUTHOR_UNKNOWN`. This is checked in the service and again in the database. A round with a declared author (stored before 0029) is `DECLARED` and never independent, so it does not satisfy the gate. | 0029 §3; `src/peep/workflow/review.py`; tests `test_tc_plt_521` (probe P4), `_522`, `_523`; `test_ph05_contract.py::test_mode_b_review_and_approval_enforce_i3_independence` |
| FND-004 | Major | **Fixed (A-03, A-19; N-04, N-05).** Only a member holding APPROVER or ADMINISTRATOR changes roles. Nobody changes their own roles, an AI actor never does, and the tenant is never left without an APPROVER or ADMINISTRATOR (403 `ROLE_CHANGE_REFUSED`). Every change writes `platform.role_change`. The database refuses a membership change without its record, by a non-holder, or of one's own roles. The first ADMINISTRATOR is granted only by the install command `python -m peep.identity.install administrator`, and only while the tenant has no holder. | 0029 §1; `src/peep/identity/rbac.py`, `install.py`; tests `test_tc_plt_503` (probe P2, M12), `_504` (M15); `test_ph05_contract.py::test_the_database_refuses_a_role_change_by_a_non_holder_or_of_ones_own_roles` |
| FND-005 | Major | **Fixed (A-04; N-06).** The Mode B gate covers every requirement of the revision. An untagged one is `UNTAGGED`, and each must be reviewed and independently approved. `release_blockers` entries are single lines `CODE: text`, with codes from `ReleaseBlockerCode`. Trace gaps are reported per gate in `VModelBoardOut.trace_gaps` and do not block. Which link types close a gap is an open point (ADR-092 §5 item 4). | `vmodel.py` (`_blockers`, `_gaps`); `test_tc_plt_531` (probe P3), `_534` |
| FND-006 | Major | **Fixed (A-04).** In Mode B a tag without an ASIL is `ASIL_MISSING`; QM must be stated to waive the safety sign-off. UNKNOWN is never defaulted. On a SEooC revision the tag's ASIL is the assumed ASIL (`asil_basis` `ASSUMED`). | `vmodel.py`; `test_tc_plt_531` (probe P6), `_550` |
| FND-007 | Major | **Fixed as reported, not built for every kind (N-02).** Change producers exist for requirements and assumptions of use. In Mode B a link from, or a work product of, any other kind is `CHANGE_TRACKING_MISSING` and blocks. The producers for the other 14 CONTENT kinds (16 in the registry; corrected in fix round 2, R2 FND-020 a) are deferred to the work packages that own them. | `trace.py` (`TRACKED_KINDS`), `vmodel.py`; `test_tc_plt_534` (probe P10) |
| FND-008 | Major | **Fixed.** The newest record of each approval role on the latest round counts. A newest `REJECTED` of any role is `APPROVAL_REJECTED`, and that role is not approved. | `review.py` (`SubjectState.approved_by`, `rejected_roles`); `test_tc_plt_533` (probe P9) |
| FND-009 | Major | **Built (A-05).** CONTENT kind `ASSUMPTION_OF_USE` (`wp2.assumption_of_use`, key `AOU-…`, typed FK to the requirement it supports, deleted with it). Routes `GET/POST/PUT/DELETE /revisions/{id}/assumptions-of-use`; the writes are revision edits (If-Match, ETag). 409 `SEOOC_ASSUMPTION_REFUSED` when the revision is not SEooC or the requirement is not in it, checked by the service and the trigger. A change is tracked: it makes links suspect and is recorded as a `CHANGED` author. Whether each SEooC safety requirement needs at least one assumption to pass the gate is open (ADR-092 §5 item 3); it is not a blocker now. | 0029 §5; `src/peep/revision/assumptions.py`; `routes/compliance.py`; `test_tc_plt_550`; `test_ph05_contract.py::test_the_database_refuses_an_assumption_of_use_outside_a_seooc_revision` |
| FND-010 | Major | **Closed by the owner's answer (ADR-091): the full suite runs in CI on the pull request.** It has not run locally. Section 3 lists the area files that ran, including golden vectors and the 404 sweep. | — |
| FND-011 | Minor | **Fixed.** New tests for M08 (`_520`: a Mode A self-review is not independent), M09 and P7 (`_533`: STALE blocks), M12 (`_503`), M15 (`_504`), M16 (`_531`: `REWORK_REQUIRED` is `REVIEW_NOT_ACCEPTED`). `_531` asserts the blockers through `POST …:freeze` with RELEASE (409, P1 failed, `MODE_B_GATE: SUSPECT_LINK` in the detail) as well as through `release-check`. | `tests/db/test_wp05_001_wt1_core.py` |
| FND-012 | Minor | **Fixed in this report.** Every command names `PYTHONPATH=src`. The pytest setting `pythonpath = ["src"]` would be a change on `main`, outside this task, so it is not made. | this file |
| FND-013 | Minor | **Fixed (A-08).** The ID is `WP-05-001-CORE`. Records moved with `git mv`: the review is now `tasks/WP-05-001-CORE/REV-WP-05-001-CORE-R1.md` and the round-0 result is `RESULT_r0.md`, with `DECISIONS.md` added. Files edited outside the round-0 "Owns" list are listed in §5. The REQ / TC IDs stay `REQ-PLT-5xx` / `TC-PLT-5xx` until a range is given (N-13). | `tasks/WP-05-001-CORE/` |

Reviewer's section 6 items 1–5 and 7 are answered by the owner (A-01 … A-06). Item 6 (gate findings under P1) is kept
under P1, as OWNER-ANSWERS-R1 records.

## 2. ADR-092 items marked "Proposal" that this round builds as drafted, or changes: owner confirmation needed

1. `platform.user_account.account_kind` (PERSON / SERVICE / AI, recorded once; UNKNOWN never counts) and how it is set (install command). N-04.
2. **Deviation:** the explicit profile setting is stored in the table `wp2.revision_profile_set`, not in ADR-092's proposed columns `profile_set_rationale` / `profile_decision_ref` on `wp2.design_revision`, because those columns would need an exception in lifecycle trigger TR-4. N-01.
3. The review-time check "the derived author holds AUTHOR" is dropped; A-24 refuses the write instead. N-08.
4. What counts as a content write for A-24 (create or change of a requirement or assumption of use). N-09.
5. Install command name and form (ADR-092 §5 item 7). N-05.
6. Which RELEASE freezes PROFILE_UNKNOWN blocks: the variant is or has been Mode B. N-12.
7. Codes `APPROVAL_REJECTED` and `CHANGE_TRACKING_MISSING` (ADR-092 §5 item 2), as built.

## 3. Pre-hand-over checks

### 3.1 Author self-check (`tasks/README.md` items 1–5)

1. **Scope:** only WT-1's modules, migration 0029 and the tests named. Extra files are listed in §5.
2. **No invented data:** no manufacturer data and no standard clause value. Users, requirements, rationales and decision references (`ADR-999`) in the tests are FIXTURE.
3. **UNKNOWN never defaulted:** a pre-0029 revision's profile is NULL and shown as `None`; it is never replaced by the variant's value. A missing ASIL blocks. An account whose kind is not recorded is not a person.
4. **Module ownership:** `peep_identity` owns `role_change` and `user_account.account_kind`. `peep_wp2` owns the revision, lockfile, author, assumption and profile-set tables. The workspace service asks `platform.person_member_count` and the revision services ask `rbac.has_role` / `platform.has_role`; neither reads another module's tables.
5. **Records:** `DECISIONS.md` N-01 … N-13 PROPOSED. No register row was added (ADR-092 is already registered). `openapi --check`: up to date, so no locked artefact changed.

### 3.2 Tests (real output)

| Command (all with `PYTHONPATH=src PEEP_REQUIRE_DB=1 PEEP_TEST_DSN=…55471`) | Result |
|---|---|
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| `alembic heads` | `0029 (head)` (one head; `tests/contracts/test_migration_heads.py` passed) |
| `pytest -q -n 4 -m "not serial" tests/db/test_wp05_001_wt1_core.py tests/db/test_ph05_contract.py tests/db/test_ph05_api.py tests/db/test_wp05_002_standards_api.py tests/api/test_api_contract.py tests/api/test_ph05_a1_contract.py tests/contracts/test_migration_heads.py tests/golden "tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id"` (final code, `e5758be`) | `446 passed, 4 warnings in 171.40s` |
| `pytest -q -n 4 -m "not serial" tests/db/test_revision.py tests/db/test_s2rel_api.py tests/db/test_s2meth_api.py tests/db/test_s2st_api.py tests/db/test_s2runa_api.py tests/db/test_api.py tests/db/test_baseline.py tests/db/test_hardening.py`, then `-m serial` on the same files | `4 failed, 326 passed in 2709.85s`; serial `3 passed`. The 4 failures were the old `peep-lockfile/0.2` expectations; the run had collected the files before they were updated to 0.3. |
| The 4 updated tests (`test_r03_submit_generates_header_a_b_c_d`, both `test_xs2_requirement_run_evidence_…` cases, `test_a_lockfile_without_section_e_stays_valid_for_working_and_is_refused_for_release`) | `4 passed in 220.36s` |
| Full suite | Not run locally (ADR-091); CI on the pull request. Known local-only failures: two `test_ops_ci_timeout` cases (HANDOFF 0-now). |

**Test-first, stated honestly.** In this round the service and migration code came before the new tests, so no
failing-first run exists for the new tests. The evidence that the tests can fail instead comes from two sources. First, the
reviewer's probes P1–P10, which passed on the round-0 head `d5a0d08` and showed each defect; each probe is now a test
that asserts the opposite. Second, the planted-defect check in §3.4, where every defect that first survived got a test
and was planted again until it was KILLED.

### 3.3 Probes (the reviewer's, re-run as tests on the final code)

| Probe | Now | Test |
|---|---|---|
| P1 changer deletes and re-creates a suspect link | 403 `APPROVAL_POLICY_VIOLATION` (also when the changer holds REVIEWER); an independent REVIEWER may re-trace, audited | `_514` |
| P2 a user grants themself roles | 403 `ROLE_CHANGE_REFUSED`, details `{"rule": "a member never changes their own roles (A-03)"}` | `_503` |
| P3 untagged Mode B revision | blockers `UNTAGGED`, `NOT_REVIEWED` for each requirement | `_531` |
| P4 reviewer names another member as author | 422 (`author_id` refused); creator or changer as reviewer: 403 `REVIEW_INDEPENDENCE_VIOLATION` | `_521` |
| P6 tag without ASIL on ASIL_D | `ASIL_MISSING` | `_531` |
| P7 change after approval | `REVIEW_STALE`, state `STALE` | `_533` |
| P8 variant switched to GENERAL_PE | the existing revision stays Mode B, ASIL_D, still blocked; lockfile 0.3 pin | `_541` |
| P9 SAFETY_MANAGER REJECTED, then APPROVER APPROVED | `NO_SAFETY_APPROVAL`, `APPROVAL_REJECTED`; state `REJECTED` | `_533` |
| P10 kinds without a producer | `CHANGE_TRACKING_MISSING` | `_534` |

### 3.4 Planted defects

One single-line defect per fresh `git archive` of the staged tree, run against the named tests
(`scratchpad/wp05001/plant.py`). The first pass used the staged tree `0fefcd5` (tree id); re-plants used later staged
trees whose code equals commit `e5758be` (`git diff e5758be -- . ':!tasks'` is empty).

| # | Finding / answer | Defect | First result | After new test |
|---|---|---|---|---|
| D01 | A-19 / A-22 | 0029 `tr_mode_b_people`: `n < 2` → `n < 1` | SURVIVED (the service refuses first) | KILLED by `test_the_database_refuses_mode_b_without_two_people` |
| D02 | FND-004 | service own-roles refusal removed | SURVIVED (the database refuses with the same code) | KILLED by `_503` (asserts the service's `details.rule`) |
| D03 | A-18 | `independent` ignores `author_basis` | KILLED `_523` | — |
| D04 | FND-005 | `UNTAGGED` never reported | KILLED `_531` | — |
| D05 | FND-006 | `ASIL_MISSING` never reported | KILLED `_531` | — |
| D06 | FND-008 | `rejected_roles` always empty | KILLED `_533` | — |
| D07 | FND-002 | changer check removed in `check_retrace` | SURVIVED (the changer lacked REVIEWER, so the role check refused) | KILLED by `_514` (changer now holds REVIEWER) |
| D08 | A-21 | lockfile always 0.2 | KILLED `_541` | — |
| D09 | A-23 | 0029 decision_ref check removed | SURVIVED (the service refuses first) | KILLED by `test_the_database_sets_an_unknown_revision_profile_once_by_an_approver` |
| D10 | FND-001 b | `trace.copy_rows` not called | KILLED `_545` | — |
| D11 | A-05 | 0029 SEooC check removed | SURVIVED (the service refuses first) | KILLED by `test_the_database_refuses_an_assumption_of_use_outside_a_seooc_revision` |
| D12 | A-24 | service AUTHOR check removed | SURVIVED (the database refuses with the same code) | KILLED by `_515` (asserts the service's `details.required_roles`) |
| D13 | FND-003 | `approved_by` ignores whether the approver is an author | SURVIVED | **Cannot be caught through a public path.** The 0029 approval trigger refuses an author's approval, and a later change by the approver makes the round STALE. The check is a second guard and is kept. |
| D14 | FND-004 (database) | 0029 own-roles refusal removed | KILLED `test_the_database_refuses_a_role_change_…` | — |
| D15 | A-17 | `PROFILE_UNKNOWN` never reported | KILLED `_542` | — |
| D16 | A-02 (database) | 0029 `REVIEW_AUTHOR_UNKNOWN` removed | KILLED `test_mode_b_review_and_approval_enforce_i3_independence` | — |
| D17 | A-04 trace gaps | SOURCE gap test inverted | KILLED `_534` | — |

Result: 17 planted. 10 were KILLED at once and 6 more after a new or stronger test. 1 (D13) cannot be caught, for
the reason given.

## 4. Open points and owner decisions needed

1. **ADR-092 Proposals built here** (§2 items 1–7): confirm or correct. Item 2 is a deviation from the proposed
   column names.
2. **FND-002 database rule** (ADR-092 §5 item 1): the re-trace rule is in the service only and recorded as an audit
   event. Options: (a) keep it as built; (b) a re-trace RECORD table and a trigger in a later migration. (b) is more
   robust against a direct SQL delete by the module role.
3. **Trace-gap link types** (ADR-092 §5 item 4; N-06): confirm the sets.
4. **At least one assumption of use per SEooC safety requirement** (ADR-092 §5 item 3): not a blocker now.
5. **Assumptions of use in the content hash** (N-11): not hashed now. Adding them changes the content serialisation,
   which is a contract change.
6. **Change producers for the other 14 CONTENT kinds** (corrected in fix round 2) (N-02): deferred to the owning work packages; until then
   `CHANGE_TRACKING_MISSING` blocks Mode B releases that trace them.
7. **Stale references after the move**: `docs/adr/ADR-092-…md`, `docs/architecture/src/T_governance.md`, the
   ADR-092 row of `register_data.py`, `tasks/HANDOFF.md`, `tasks/PH-05/OWNER-ANSWERS-R1.md` and two other review files
   still name `tasks/WT-1/REV-WT-1-R1.md` or `tasks/PH-05/WT-1-RESULT.md`. They are not edited here, because they are
   owned by other tasks and the register needs a rebuild. The lead updates them, or they stay as history. (Fix round
   2: ADR-092, its register row, `T_governance.md` and OWNER-ANSWERS-R1 are updated; `tasks/HANDOFF.md` and the
   review files stay as they are: the lead's and the reviewers' records.)
8. **A one-person install cannot use Mode B** until the install command records two PERSON accounts (A-19, A-22).
   `tests/db/api_support.two_people` shows the steps (FIXTURE).

## 5. Files edited outside the round-0 "Owns" list

`migrations/sql/0029_ph05_a1_core.sql`, `migrations/versions/0029_ph05_a1_core.py` (ADR-092 §3 assigns 0029 to WT-1);
`src/peep/identity/install.py`, `src/peep/revision/assumptions.py`, `src/peep/revision/profile.py` (new);
`src/peep/revision/lockfile.py`, `src/peep/workspace/service.py` (A-21, A-19 refusal);
`tests/contracts/test_migration_heads.py` (head 0029); `tests/db/api_support.py` (`two_people`);
`tests/db/test_ph05_contract.py`, `tests/db/test_ph05_api.py`, `tests/db/test_wp05_002_standards_api.py`
(Mode B needs two people; derived authors; revision pin); `tests/db/test_revision.py`, `tests/db/test_s2rel_api.py`
(lockfile 0.3).

## 6. Commits

| Commit | Content | Tests run |
|---|---|---|
| `6005a36` | merge `origin/dev/PH-05` (A1, ADR-092) | ruff; `test_api_contract`, `test_ph05_a1_contract`, `test_ph05_api`: 321 passed |
| `e5758be` | migration 0029, services, routes, tests | §3.2 |
| (this commit) | records: `git mv` to `tasks/WP-05-001-CORE/`, `DECISIONS.md`, this response | `pytest -q -n 4 -m "not serial" tests/contracts tests/golden`: `2 failed, 1083 passed, 1 skipped in 405.06s` (the 2 are the local-only `test_ops_ci_timeout` cases, `worker 'gw0' crashed` instead of a `Timeout` text); `-m serial`: none selected; `python tools/dashboard/status.py <tmp>`: exit 0 |
