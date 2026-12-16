# WP-05-001-CORE — response to review round 2 (fix round 2)

| Field | Value |
|---|---|
| Review | `tasks/WP-05-001-CORE/REV-WP-05-001-CORE-R2.md` (REWORK_REQUIRED: FND-014 Blocker; FND-015, -016, -017 Major; FND-018 … -021 Minor) |
| Work package | `WP-05-001-CORE`, pull request #90 into `dev/PH-05` |
| Contract built to | ADR-092 as amended by OWNER-ANSWERS-R1 A-25 … A-36 (owner, in chat, 2026-12-17) |
| Branch | `task/WT-1-CORE` (worktree `C:\PEEP\worktrees\wt-1`), on `0df5338` (review commit); merged `origin/dev/PH-05` first (`9cc6547`). Not pushed by this session. |
| Author | Claude (Opus 5.5), fix-round author session |
| Date | 2026-12-17 |
| Status | Owner answers A-25 … A-36 recorded and built. New shapes are PROPOSED (`DECISIONS.md` N-14 … N-20). Nothing approved, nothing merged. |

Every command ran from the worktree root with `PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 PEEP_REQUIRE_DB=1`, the
interpreter `C:\PEEP\peep-platform\.venv\Scripts\python.exe`, and an own `postgres:16` container (`wp001-r2-pg`,
127.0.0.1:55481, removed afterwards). Registers were rebuilt with `C:\Program Files\Python39\python`.

Migration 0029 is amended in place (N-20): it is not merged into `dev/PH-05` or `main`.

## 1. Owner answers of 2026-12-17

Recorded in `tasks/PH-05/OWNER-ANSWERS-R1.md` as A-25 … A-36, only what the owner said. A-36 cut rows A-21 … A-24 to the
answer as given; the moved wording (ADR section pointers, "(service or AI accounts)", where values are stored) is now in
ADR-092 §2.1 … §2.3, each marked "moved here from A-2x by A-36".

| Answer | Built | Where (code; tests) |
|---|---|---|
| A-25 (FND-015) | Only an APPROVER lowers an ASIL (Mode B); every ASIL change is a RECORD; a round stores the ASIL it judged and a different ASIL makes it and its sign-offs STALE. | 0029 `wp2.work_product_tag_change`, `tr_tag_change_check`, `tr_tag_asil_guard`, `wp2.review.subject_asil`; `vmodel.put_tag`, `review.subject_states`, `_approvals`; `test_tc_plt_535` |
| A-26 (FND-016) | In a tenant with a Mode B variant, REVIEWER / APPROVER / SAFETY_MANAGER go only to PERSON accounts; in a Mode B revision a non-person never reviews, signs off, confirms, re-traces or sets a revision profile. | 0029 `platform.account_is_person`, `tenant_has_mode_b`, `require_person`, the replaced review, approval, confirmation and role-change triggers, `tr_revision_profile_set_check`; `rbac.set_roles`, `rbac.require_person`; `test_tc_plt_517` |
| A-27 (FND-014) | Database rule: a BEFORE DELETE trigger on `wp2.trace_link` refuses any Mode B delete of a suspect link (direct, or by any cascade) without a re-trace record of the same transaction by an independent REVIEWER / SAFETY_MANAGER; the record also writes the audit event. The requirement delete re-traces the links of the assumptions of use that go with it. | 0029 `wp2.trace_link_retrace`, `tr_retrace_check`, `tr_trace_link_retrace_guard`; `trace.check_retrace`, `record_retrace`; `requirements.delete`; `test_tc_plt_518`, `_519`, `_514` |
| A-28 (O-1, N-01) | Table `wp2.revision_profile_set` kept; ADR-092 §2.1, §3 item 1, §5 item 5 and the register row amended; no TR-4 exception. | ADR-092; `register_data.py`; registers rebuilt |
| A-29 (FND-018) | P1 accepts `peep-lockfile/0.2` only while the revision's profile is UNKNOWN; otherwise the finding asks for a re-submit. `lockfile.created_before_0029` removed. | `service._p1`; `test_tc_plt_546` |
| A-30 (O-4, N-09) | Mode B: create, edit, tag, link and delete all need AUTHOR (service); the database checks the rows that name their writer (N-18). | `trace.create`, `delete`, `vmodel.put_tag`, `requirements.delete`, `assumptions.delete`; 0029 record triggers; `test_tc_plt_516` |
| A-31 (O-5) | A new member is an account of the tenant: `platform.user_account.home_tenant_id`, written by the local bootstrap, recorded once (N-17). | 0029, `local.bootstrap`, `rbac.set_roles`, `tr_role_change_check`; `test_tc_plt_517` |
| A-32 (O-2, N-03) | The child of a former SEooC is created; its assumptions of use are copied as records with `flagged_for_review` (immutable, returned in `AssumptionOfUseOut`), never changed there, only deleted. `SEOOC_ASSUMPTION_REFUSED` stays for a create or change outside a SEooC. | 0029 `assumption_of_use.flagged_for_review`, `tr_assumption_of_use_check`; `service._copy`; `models_ph05.AssumptionOfUseOut`; OpenAPI regenerated; `test_tc_plt_551` |
| A-33 … A-35 | Recorded as owner-confirmed in ADR-092 and `DECISIONS.md` (N-02, N-04, N-05, N-08, N-12; `decision_ref` form only). | records |
| A-36 | A-21 … A-24 trimmed; wording moved into ADR-092. | records |

## 2. Findings

| Finding | Severity | Response | Where |
|---|---|---|---|
| FND-014 | Blocker | **Fixed (A-27).** (a) The requirement delete now re-traces every suspect link that ends at the requirement or at one of its assumptions of use; the changer is refused (403), an independent REVIEWER who holds AUTHOR (A-30) and is a person (A-26) deletes, with a `wp2.trace_link_retrace` row and an audit event written before the delete. (b) The database refuses every Mode B delete of a suspect link without a re-trace record of its own transaction, also by a cascade from deleting an end of any kind (probe P11 repeated with a FIXTURE `DESIGN_OBJECT` registry row). | `test_tc_plt_518` (route, P1), `_519` (database, P11) |
| FND-015 | Major | **Fixed (A-25, A-30).** P2 repeated: a member with no role is refused (A-30), an AUTHOR without APPROVER is refused for QM, ASIL_C and "no ASIL" (403, `required_roles` APPROVER), the database refuses the update without its record and a lowering record by a non-APPROVER; an APPROVER lowers to QM, the change is recorded with old and new ASIL and its writer, the round and both sign-offs are STALE (`REVIEW_STALE`). | `test_tc_plt_535`, `_516` |
| FND-016 | Major | **Fixed (A-26).** P6 repeated: grants of the three roles to SERVICE and unrecorded accounts are refused in a Mode B tenant; accounts that got them while the tenant was Mode A cannot review, sign off, confirm or re-trace (service), and the database refuses the review, approval, confirmation and role-change rows. | `test_tc_plt_517` |
| FND-017 | Major | **Fixed in the test (another package's test; minimal change).** `test_standard_publication_is_idempotent_immutable_and_checked` (WP-05-002-STANDARDS) now runs on a database of its own (`private_database`, through a new `private_stack` fixture that shares the setup with `stack`). Both exact-list assertions stay as they were. Before / after on the same worker: see §3.3. | `tests/db/test_wp05_002_standards_api.py` (only this test and the fixture) |
| FND-018 | Minor | **Fixed (A-29).** P13 repeated: after the APPROVER sets the profile while IN_REVIEW, P1 says "a peep-lockfile/0.2 lockfile carries no compliance pin, but the revision's profile is known … return and re-submit it … (A-29)"; after return and re-submit the lockfile is 0.3 with the pin and the finding is gone. | `test_tc_plt_546` |
| FND-019 | Minor | **Fixed.** New tests: profile immutability (M05) `_547`; both `_p1` findings (M11, M12) `_546`; assumptions of use copied into a child draft (M17) `_551`; the declared author as approver, service and database (M19) `_524`; `CHANGE_TRACKING_MISSING` through the route `_536`; the assumption deleted with its requirement `_518`; upgrade 0028 → 0029 with rows `_560`. | §3.4 planted defects |
| FND-020 | Minor | **Fixed.** (a) 16 CONTENT kinds, 14 without a producer: `RESPONSE_r1.md` FND-007 and §4 item 6, `DECISIONS.md` N-02. (b) N-01's TR-4 sentence corrected. (c) `RESPONSE_r1.md` header: pushed, pull request #90. (d) The stale `tasks/WT-1/…` references are updated in ADR-092 (source line, §7), its register row (rebuilt: `ADR.csv`, `PEEP_Registers.xlsx`, `T_governance.md`) and `OWNER-ANSWERS-R1.md`. `tasks/HANDOFF.md` and the review files are the lead's and the reviewers' records and keep their wording. | records |
| FND-021 | Minor | **Fixed.** The insert trigger refuses the revision when it finds no variant row ("RESOURCE_NOT_FOUND: variant … not found …: the revision cannot take its profile"). It raises it with SQLSTATE `foreign_key_violation`, the class the composite foreign key gives and S1 test `test_baseline::test_r03_cross_tenant_reference_rejected` expects: the first version (`raise_code`) failed that test, because the trigger now runs before the foreign key. | 0029 `tr_revision_profile`; `test_tc_plt_547` |

## 3. Pre-hand-over checks

### 3.1 Author self-check (`tasks/README.md` items 1–5)

1. **Scope.** Only what the review findings and owner answers A-25 … A-36 ask. One other package's file changed:
   `tests/db/test_wp05_002_standards_api.py` (FND-017, one fixture added, one test moved onto it; no assertion
   changed). No `main` edit, no force-push, nothing pushed.
2. **No invented data.** Every row the tests write is FIXTURE. No ASIL, profile or account kind is defaulted: an
   account with no recorded kind is not a person (A-33), an account with no recorded home tenant is no tenant's
   (N-17), a pre-0029 revision stays UNKNOWN (A-17, A-29).
3. **Records.** A-25 … A-36 in `tasks/PH-05/OWNER-ANSWERS-R1.md`, only as the owner said them. ADR-092 amended
   (status, source path, §2.1 … §2.5, new §2.4a and §2.4b, §3, §5, §6, §7). Register row ADR-092 changed by a script;
   registers rebuilt with Python 3.9 (`build_registers.py`: "recon 118 adr 92 decisions 33 issues 109"); duplicate
   check: none. `DECISIONS.md`: rows decided or confirmed by the owner are marked; N-14 … N-20 added, PROPOSED.
4. **Tests.** The new tests were written together with the code in this round, not run red first against the old
   code; what they catch is shown by the planted defects (§3.4), where every rule has at least one defect KILLED.
   The changed TC-PLT-514 fails on the round-1 behaviour (a REVIEWER without AUTHOR deleting, A-30).
5. **Contract.** `AssumptionOfUseOut.flagged_for_review` added (A-32); OpenAPI regenerated, `--check` up to date.
   No other route or model changed shape. Error codes: no new code (existing APPROVAL_POLICY_VIOLATION,
   ROLE_CHANGE_REFUSED, SEOOC_ASSUMPTION_REFUSED, RECORD_IMMUTABLE, REVIEW_STALE).

### 3.2 Probes (repeated from the review, through the public path)

| Probe | Review finding | Result now (test) |
|---|---|---|
| P1 requirement delete with a suspect link of its assumption | FND-014 a | changer 403 APPROVAL_POLICY_VIOLATION; an independent REVIEWER+AUTHOR deletes; the link, its re-trace row and the audit event are there (`_518`) |
| P11 cascade from deleting another entity | FND-014 b | superuser delete of the FIXTURE `DESIGN_OBJECT` registry row raises "APPROVAL_POLICY_VIOLATION: … suspect trace link … has no re-trace record" (`_519`); the link stays |
| P2 ASIL lowering | FND-015 | member without role 403 AUTHOR; AUTHOR 403 APPROVER for QM, ASIL_C, null; database refuses the update without record (APPROVAL_POLICY_VIOLATION) and the lowering record by an AUTHOR; APPROVER lowers; review and both sign-offs STALE (`_535`) |
| P6 service account signs | FND-016 | grant 403 ROLE_CHANGE_REFUSED; review, sign-off, confirmation, re-trace 403 APPROVAL_POLICY_VIOLATION with `{"rule": "account_kind PERSON (A-26)"}`; database refuses review, approval and role rows (`_517`) |
| P13 0.2 lockfile after a late profile | FND-018 | P1 finding "… peep-lockfile/0.2 lockfile carries no compliance pin, but the revision's profile is known … re-submit … (A-29)"; after return and re-submit: 0.3, finding gone (`_546`) |
| FND-017 interleaving | FND-017 | old test, run after `test_s2meth_api::test_a_tenant_and_a_system_method_with_different_content_are_both_withheld` on one database: `FAILED … Left contains 2 more items, first extra item: ('params.core', '1.1.0', 'PARAMETER', 'SYSTEM', None)`; new test, same order: `2 passed` |

### 3.3 Test runs

| Run | Result |
|---|---|
| `ruff check src tests migrations tools` | All checks passed! |
| `python -m peep.api.openapi --check` | openapi: up to date |
| area set before commit (`-n 6 -m "not serial"`: test_wp05_001_wt1_core, test_ph05_contract, test_ph05_api, test_wp05_002_standards_api, tests/api/test_api_contract, test_ph05_a1_contract, test_migration_heads, test_revision, test_s2rel_api, test_hardening, test_baseline, test_api, test_s2st 404 sweep) | 1 failed, 609 passed (`test_baseline::test_r03_cross_tenant_reference_rejected`: fixed, FND-021 row) |
| test_baseline + test_wp05_001_wt1_core after the fix | 126 passed |
| final set on `015ae8d` (`-n 6 -m "not serial"`: test_wp05_001_wt1_core, test_ph05_contract, test_ph05_api, test_wp05_002_standards_api, test_baseline, test_hardening, test_revision, tests/api, tests/contracts, tests/golden) | 2 failed, 1642 passed, 1 skipped: the two failures are `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]`, the known Windows-only failures (the worker crashes instead of printing the timeout traceback); they pass on Linux CI |
| records commit: tests/contracts and tests/golden (in the final set above, same two Windows-only failures); `python tools/dashboard/status.py <tmp>` | exit 0, seven JSON files written |
| register ID duplicate check (`register_data.py`) | duplicates: none |
| migration heads (`tests/contracts/test_migration_heads.py`, in the final set) | one head, 0029 |

The full suite runs in CI on the pull request (ADR-091).

### 3.4 Planted defects (one single-line defect per fresh `git archive HEAD` copy of `bee7c92`, named tests only)

| # | Defect | Rule | Result | First failing test |
|---|---|---|---|---|
| Q01 | delete guard on `wp2.trace_link` never fires | A-27 db | KILLED | `_519` |
| Q02 | requirement delete re-traces only links of the requirement, not of its assumptions | A-27 service | KILLED | `_518` |
| Q03 | re-trace record accepts the changer | A-27 db | KILLED | `_519` |
| Q04 | `vmodel.lowers` always False | A-25 service | KILLED | `_535` |
| Q05 | tag-change record accepts a lowering without APPROVER | A-25 db | KILLED | `_535` |
| Q06 | `ReviewRound.asil_changed` always False | A-25 staleness | KILLED | `_535` |
| Q07 | sign-off not stale on an ASIL change | A-25 staleness | KILLED | `_535` |
| Q08 | `set_roles` skips the person check | A-26 service | KILLED | `_517` |
| Q09 | review route skips `require_person` | A-26 service | SURVIVED, then KILLED after `5253497` | `_517` |
| Q10 | review trigger skips `require_person` | A-26 db | KILLED | `_517` |
| Q11 | P1 accepts a 0.2 lockfile of a known profile | A-29 | KILLED | `_546` |
| Q12 | role-change trigger skips the home-tenant check | A-31 db | KILLED | `_517` |
| Q13 | `set_roles` skips the home-tenant check | A-31 service | KILLED | `_517` |
| Q14 | tag write skips AUTHOR | A-30 | KILLED | `_516` |
| Q15 | child copy does not flag assumptions | A-32 | KILLED | `_551` |
| Q16 | insert trigger stores a revision without its variant | FND-021 | KILLED | `_547` |
| Q17 | link delete skips AUTHOR | A-30 | KILLED | `_516` |
| Q18 | tag ASIL guard never fires | A-25 db | KILLED | `_535` |
| Q19 | approval trigger skips `require_person` | A-26 db | KILLED | `_517` |
| Q20 | review round does not store the ASIL it judged | A-25 db | KILLED | `_535` |
| Q21 | bootstrap writes no home tenant | A-31 | KILLED | `_501` (setup) |
| Q22 | assumption trigger accepts an unflagged copy into a non-SEooC child | A-32 db | SURVIVED, then KILLED after `015ae8d` | `_551` |
| Q23 | approval trigger forgets the declared author | FND-019 M19 | KILLED | `_524` |
| Q24 | gate renames CHANGE_TRACKING_MISSING | FND-019 | KILLED | `_536` |
| Q25 | P1 never compares the pin | FND-019 M11 | KILLED | `_546` |
| Q26 | revision profile may change | FND-019 M05 | KILLED | `_547` |

Q09 survived because the database trigger gives the same code; TC-PLT-517 now also checks the service's details. Q22
survived because no test wrote an unflagged copy directly; TC-PLT-551 now does. Both re-plants KILLED (Q09 on
`5253497`, Q22 on `015ae8d`). The upgrade test `_560` has no single-line defect planted: it checks the migration as a
whole (0028 rows stay UNKNOWN, all constraints validated).

## 4. Open points (not decided here)

PROPOSED rows in `DECISIONS.md` for the owner: N-03 (the copy itself), N-06 (trace-gap link types), N-10 (0.1
lockfile not flagged), N-11 (assumptions not hashed), N-13 (test IDs), N-14 (re-trace record shape), N-15 (ASIL rule
shape; APPROVER rule Mode B only, staleness in both modes), N-16 ("Mode B tenant" = a variant with the Mode B profile
now), N-17 (home tenant column; pre-0029 accounts without it cannot be added and no command records it yet), N-18 (the
database checks A-30 only where a row names its writer), N-19 (flagged assumption does not block the gate), N-20 (0029
amended in place). ADR-092 field names, codes and table shapes stay PROPOSED unless A-33 … A-35 confirmed them.

Limits: A-30 for a plain link create, an unsuspect link delete and a requirement or assumption delete is enforced by
the service only (N-18). The 14 CONTENT kinds without change producers block a Mode B release (A-34) until their
work packages build them.
