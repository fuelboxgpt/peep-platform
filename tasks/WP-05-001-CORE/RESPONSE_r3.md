# WP-05-001-CORE — response to review round 3 (fix round 3)

| Field | Value |
|---|---|
| Review | `tasks/WP-05-001-CORE/REV-WP-05-001-CORE-R3.md` (REWORK_REQUIRED: FND-022 Major; FND-023 … FND-026 Minor; the last review round) |
| Work package | `WP-05-001-CORE`, pull request #90 into `dev/PH-05` |
| Contract built to | ADR-092 as amended by OWNER-ANSWERS-R1 A-37 … A-40 (owner, in chat, 2026-12-17) |
| Branch | `task/WT-1-CORE` (worktree `C:\PEEP\worktrees\wt-1`), fast-forwarded to `origin/task/WT-1-CORE` = `d4ae091` (review commit on the merge `1ce687a`); `origin/dev/PH-05` had not moved. Not pushed by this session. |
| Author | Claude (Opus 5.5), fix-round author session |
| Date | 2026-12-17 |
| Status | A-37 … A-40 recorded and built. New shapes are PROPOSED (`DECISIONS.md` N-21 … N-24). Nothing approved, nothing merged. |

Every command ran from the worktree root with `PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 PEEP_REQUIRE_DB=1`, the
interpreter `C:\PEEP\peep-platform\.venv\Scripts\python.exe`, and an own `postgres:16` container (`wp001-r3-pg`,
127.0.0.1:55482, removed afterwards). Registers were rebuilt with `C:\Program Files\Python39\python`. Migration 0029
is amended in place again (N-20; still not merged).

## 1. Owner answers

Recorded in `tasks/PH-05/OWNER-ANSWERS-R1.md` as A-37 … A-40, in the owner's words as relayed (the instructions that
came with them, such as where to apply A-37 and which tests to add, are not in the rows; they are built and listed
here). A-40: rows A-26, A-28, A-29, A-32, A-33, A-34 and A-36 cut to the answer; the moved wording is ADR-092 §5
item 12. Rows A-01 … A-20 were written before this work package's rounds; this session cannot compare them with the
chat and left them unchanged (open point 1).

## 2. Findings

| Finding | Severity | Response | Where (code; tests) |
|---|---|---|---|
| FND-022 | Major | **Fixed (A-37).** "The changer" of a suspect link is every user with a change record of the source item since the link was last confirmed (or created), and the user of the change it is suspect for: `wp2.suspect_link_changers(link)`. Used by the service (`trace.check_retrace`, `trace.confirm`, refusal with `details.rule` "changer since the last confirmation (A-37)") and by both triggers (`wp2.tr_confirmation_check`, `wp2.tr_retrace_check`). A link copied into a child draft names the parent's link (`wp2.trace_link.copied_from_link`) and keeps its changers until confirmed in the child. Probe R3-P1 repeated: A changes, B edits; A and B are refused confirm and delete (route) and confirmation and re-trace record (database); C confirms; after that A's earlier change no longer counts. | 0029 §A-37; `trace.py`; `test_tc_plt_570`, `_571` |
| FND-023 | Minor | **Fixed (A-38).** WP2 port `state_port.require_author` is called in every content write path of the other modules (sweep in §3); route test: a member without AUTHOR gets 403 `required_roles` AUTHOR on 16 routes in a Mode B revision, and writes in Mode A. Database: a new trace link and a new assumption of use are checked by their writer (`created_by`); a child-draft copy is not a new write (validated against the parent's row). | `state_port.py`, `structure.py`, `parameters/service.py`, `assignments.py`, `selection.py`, `rule_instances.py`, `plan.py`, `allocations.py`; 0029 `tr_trace_link_writer_check`, `tr_assumption_of_use_check`; `_572`, `_571`, `test_ph05_contract` |
| FND-024 | Minor | **Fixed.** Tests for every gap the review named: the same-transaction condition of the delete guard (a committed re-trace record does not license a later delete); the flag kept on an already flagged assumption copied into a SEooC child; A-26 for setting a revision profile (service with `details.rule`, and database); the database-only rules written around the services as the module role: re-trace record without AUTHOR and by a SERVICE account, removal of an ASIL by a non-APPROVER, APPROVER and SAFETY_MANAGER in the A-26 role rule (without REVIEWER in the same row), a record naming another ASIL. TC-PLT-517 also checks the service's own A-31 refusal for an account whose tenant is not recorded (R18). | `_574`, `_575`, `_576`, `_573`, `_517` |
| FND-025 | Minor | **Fixed (scope below).** The ASIL guard on `wp2.work_product_tag` runs on INSERT, UPDATE and DELETE. In Mode B: deleting a tag that carries an ASIL, while its entity exists, needs a record of the same transaction with `new_asil` NULL (removal = lowering, so an APPROVER, A-25); inserting a tag for an entity whose ASIL changes were recorded before needs a record of the same transaction naming the inserted ASIL. **Scope:** the cascade of deleting the entity needs no record (the ASIL goes with its work product); the first tag of an entity and a child-draft copy need none (no earlier record in that revision); no route deletes a tag, so the guard only acts on writes around the service; Mode A has no rule. | 0029 `tr_tag_asil_guard`; `_573` |
| FND-026 | Minor | **Fixed (A-40)** as above. | `OWNER-ANSWERS-R1.md`; ADR-092 §5 item 12 |

## 3. A-38 sweep: content write routes of a revision

| Module | Routes | Check |
|---|---|---|
| WP2 (MOD-03, -14) | requirements POST/PUT/DELETE; assumptions of use POST/PUT/DELETE; trace links POST/DELETE; work-product tag PUT | `trace.require_author` (fix rounds 1–2); database: author rows, tag-change and re-trace records, and now new links and assumptions |
| WP4A structure | `POST /revisions/{id}/system-root`, `/stages`, `/port-bindings`, `/not-connected` | `structure._author` → `state_port.require_author` (not in the rolled-back verification replay) |
| WP3 parameters | `POST /revisions/{id}/contexts`, `/envelopes`, `PUT /parameters`, `POST /envelopes/{id}:generate` | `ParameterServiceImpl._editable` |
| WP4A assignments | `PUT`/`DELETE /revisions/{id}/component-assignments`; `POST /selections/{id}:apply` | `AssignmentServiceImpl.assign`, `._editable`; `SelectionServiceImpl.apply` |
| WP5 analysis | `POST`/`DELETE /revisions/{id}/rule-instances`; `PUT /analyses`, `POST /analyses:resolve`; `POST /allocations`, `DELETE /allocations/{id}` | `_editable` of rule instances, plan, allocations |
| Not content writes (N-22, PROPOSED) | `structure:validate`, runs, what-if selections, milestones, lifecycle transitions, reviews, approvals, confirmations, compliance-profile settings, component library routes, `dependency-edges` (always refused) | none |

Database (A-38 "where A-30 can be checked from the writer"): new trace link and new assumption of use (`created_by`);
other modules' tables carry no writer and are service-only (N-18).

## 4. Pre-hand-over checks

| Run | Result |
|---|---|
| `ruff check src tests migrations tools` | All checks passed! |
| `python -m peep.api.openapi --check` | openapi: up to date (regenerated: one description, `TraceConfirmationIn`) |
| `pytest -n 6 tests/db/test_wp05_001_wt1_core.py tests/db/test_ph05_contract.py tests/contracts/test_migration_heads.py` on `363d641` | 74 passed |
| earlier, before the last test edits: core + contract + `test_ph05_api.py` | 68 passed, 1 failed (the contract test's writer lacked AUTHOR; fixed, N-24) |
| wider run `tests/db tests/api tests/contracts tests/golden` | **not completed**: stopped after about 3 h on this shared computer (the coordinator asked to stop it); no result. CI runs the full suite on the pull request. |
| registers | rebuilt ("recon 118 adr 92 decisions 33 issues 114") |
| records commit | `tools/dashboard/status.py <tmp>`: exit 0; `pytest -q tests/contracts tests/golden` not run separately (time) |

### Planted defects (one per fresh `git archive` copy of `363d641`, the named test)

The reviewer's 11 survivors and R08+R13, re-planted, and 22 defects in the new code.

| # | Defect | Result | First failing test |
|---|---|---|---|
| R01 | delete guard without "same transaction" | KILLED | `_574` |
| R02 | re-trace record without AUTHOR check | KILLED | `_574` |
| R03 | re-trace record without person check | KILLED | `_574` |
| R04 | removing an ASIL is not a lowering (db) | KILLED | `_573` |
| R06 | APPROVER dropped from the A-26 role rule | KILLED | `_574` |
| R07 | flagged assumption loses its flag in a SEooC child | KILLED | `_576` |
| R08 | service skips A-26 for the profile setting | KILLED | `_575` |
| R13 | trigger skips A-26 for the profile setting | KILLED | `_575` |
| R08+R13 | both | KILLED | `_575` |
| R14 | the record need not name the new ASIL | KILLED | `_574` |
| R18 | service lets an unrecorded home tenant pass | KILLED | `_517` |
| R20 | service accepts the changer | KILLED | `_570` |
| S01 | changers: only the suspect change | KILLED | `_570` |
| S02 | changers ignore the last confirmation | KILLED | `_570` |
| S03 | copied link does not carry the parent's changers | KILLED | `_571` |
| S04 | copy does not record `copied_from_link` | KILLED | `_571` |
| S05 | confirmation trigger: newest changer only | KILLED | `_570` |
| S06 | re-trace trigger: newest changer only | KILLED | `_570` |
| S07 | service confirm: changer check removed | KILLED | `_570` |
| S08 | `state_port.require_author` never refuses | KILLED | `_572` |
| S09 | structure check skipped | KILLED | `_572` |
| S10 | assign check removed | KILLED | `_572` |
| S11 | link writer check off | KILLED | `_571` |
| S12 | copied link need not come from the parent revision | **SURVIVED** | the forged copy in `_571` is refused for another reason (other writer); a forgery with the same type, writer and time from a non-parent revision is not built. Open, not fixed for time. |
| S13 | assumption writer check off | KILLED | `test_ph05_contract` (assumption test) |
| S14 | tag delete guard off | KILLED | `_573` |
| S15 | tag insert guard off | KILLED | `_573` |
| S16 | tag delete guard also on the entity cascade | KILLED | `_573` |
| S17 | parameters check removed | KILLED | `_572` |
| S18 | selection apply check removed | **SURVIVED** | no test applies a selection in Mode B (needs a full component library and a selection); open. |
| S19–S22 | rule instances, plan, allocations, unassign checks removed | KILLED | `_572` |

## 5. Open points

1. A-40 "any other row with extra wording": rows A-01 … A-20 were not compared with the chat (this session does not have it).
2. Planted defects S12 and S18 survive (above): no test of a forged copy from a non-parent revision, and no Mode B test of `POST /selections/{id}:apply`.
3. The wide local run did not finish; the full suite is CI's.
4. PROPOSED for the owner: N-21 (changer window by `changed_at`, copied_from_link), N-22 (what is not a content write), N-23 (FND-025 shape), N-24 (contract test change), and the earlier N-03, N-06, N-10, N-11, N-13 … N-20.
