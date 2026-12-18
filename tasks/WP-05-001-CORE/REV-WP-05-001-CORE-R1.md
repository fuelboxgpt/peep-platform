# REV-WT-1-R1 — independent (I3) review of work package WT-1 (PH-05 core), round 1

| Field | Value |
|---|---|
| Work package | `WT-1` (`tasks/PH-05/STAGE_PLAN.md` §2). No `WP-05-<NNN>-<TOPIC>` ID was assigned, so this file cannot carry the ADR-089 §2 review name `REV-WP-…-R1` (FND-013). |
| Branch / commit reviewed | `task/WT-1-CORE` at `d5a0d08` (one build commit); change set `git diff 01b7597..d5a0d08`, 11 files, +1397 / −42 |
| Mode | The work package builds the Mode B (`AUTOMOTIVE_ISO26262_ASPICE`) rules of the platform and keeps Mode A (`GENERAL_PE`); reviewed against both checklists |
| Reviewer | Claude, model `claude-fable-5-2` (tier fable), fresh session, no authoring context. Read-only review; nothing fixed, nothing approved. |
| Author (as recorded) | Claude (Fable 5.2) per `tasks/PH-05/WT-1-RESULT.md`; git identity `Fuelbox GPT` |
| Author sessions seen | `GET http://127.0.0.1:8090/api/sessions?worktree=wt-1` returned `[]` — the orchestrator lists no session for this worktree, so the session check of skill §0 could not be made through it |
| Date | 2026-12-16 |

**Independence (skill §0).** (1) This session took no part in planning, authoring or fixing WT-1; it received only the
review brief. (2) Reviewer tier fable ≥ author tier (fable; stage plan asks opus or higher). (3) `git log
main..task/WT-1-CORE` shows one identity, `Fuelbox GPT`, which is the shared git identity of every agent session on
this computer; it cannot tell author and reviewer apart. No sign-off or approval is in the change set. Independence
therefore rests on the session separation, not on git.

The author's result report was read only after the reviewer's own probes had run.

## 1. Inputs read

| File | Reason |
|---|---|
| `CLAUDE.md`, `tasks/PH-05/STAGE_PLAN.md` | Rules; scope, "Owns" list and "Done when" of WT-1 (no `TASK_BRIEF.md` exists) |
| `docs/adr/ADR-089-NAMING-AND-DUAL-MODE.md`, `docs/adr/ADR-090-PH05-CONTRACT-LOCK.md` | Decisions the task implements |
| `migrations/sql/0026_ph05_profile_rbac.sql` (role and profile helpers), `0027_ph05_trace_suspect.sql`, `0028_ph05_review_i3.sql` | Locked schema and database rules the services sit on |
| `src/peep/identity/rbac.py`, `src/peep/revision/trace.py`, `src/peep/revision/vmodel.py`, `src/peep/workflow/review.py` | New files, in full |
| `src/peep/api/routes/compliance.py`, `src/peep/revision/requirements.py`, `src/peep/revision/service.py` (diff; `create_draft`, `_copy`, `_evaluate`, `WP2_COPY_TABLES`) | Changed files and the code they touch |
| `src/peep/api/models_ph05.py` (parts), `src/peep/identity/local.py`, `src/peep/api/settings.py` (auth mode), `src/peep/revision/lockfile.py` (search), `contracts/schemas/domain/lockfile.schema.json` (search) | Locked bodies; who a caller is; lockfile profile pin |
| `tests/db/test_wp05_001_wt1_core.py`, diffs of `tests/api/test_api_contract.py`, `tests/db/test_ph05_api.py`; `tests/db/test_s2st_api.py` (404 sweep), `tests/db/conftest.py` | The task's tests and their fixtures |
| `tools/orchestrator/server.py` (review file lookup) | Where a review file must be for the orchestrator to read it |
| `tasks/PH-05/WT-1-RESULT.md` | Author's claims, read last |

## 2. Runs

Fresh export of `d5a0d08` (`git archive`) for probes and planted defects; own throwaway `postgres:16` container
(`rev-wt1-pg`, port 55441); Python 3.15.2 from `C:\PEEP\peep-platform\.venv`; `PYTHONDONTWRITEBYTECODE=1`,
`PEEP_REQUIRE_DB=1`.

| # | Command | Real output | Result |
|---|---|---|---|
| 1 | `ruff check src tests migrations tools` | `All checks passed!` | pass |
| 2 | `PYTHONPATH=src python -m peep.api.openapi --check` | `openapi: up to date` | pass |
| 3 | `PYTHONPATH=src pytest -q tests/db/test_wp05_001_wt1_core.py tests/db/test_ph05_api.py tests/db/test_ph05_contract.py tests/api/test_api_contract.py` | `313 passed, 1 warning in 575.68s (0:09:35)` | pass |
| 4 | `PYTHONPATH=src pytest -q "tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id" tests/golden tests/contracts/test_migration_heads.py tests/contracts/test_registers_in_sync.py` | `201 passed, 1 warning in 115.59s (0:01:55)` | pass |
| 5 | `PYTHONPATH=src pytest -q tests/contracts tests/golden` (first attempt, 580 s limit) | stopped by the time limit after about 118 tests, no failure printed until then | **unfinished — not a pass** |
| 6 | `PYTHONPATH=src pytest -q tests/contracts` (second attempt, no limit) | `2 failed, 947 passed, 1 skipped, 1 warning in 841.90s (0:14:01)`; failed: `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]` (`worker 'gw0' crashed` instead of a `Timeout` text) | **2 failures** — in a file the change set does not touch (pytest-timeout behaviour on Windows); not reproduced on the base commit by this review, so CI must confirm they are local only |
| 7 | Reviewer probes, 9 tests through HTTP in the exported copy (section 2a) | `9 passed, 1 warning in 52.84s` — each passing probe confirms the finding it names | findings confirmed |
| 8 | Full suite `pytest -q` / `bash tools/ci/run_tests.sh` | **not run** (not practical on this computer; the branch is not pushed, so CI has not run it either) | **not run** |
| 9 | `alembic upgrade head` on an empty database | not run on its own; the change adds no migration, every test database of runs 3 and 4 is migrated to head 0028, `test_migration_heads.py` passed in run 4 | covered indirectly |

**Void runs (reported for honesty).** The first attempts of runs 3 and 7 were made without `PYTHONPATH=src`. The
virtual environment has an editable install of `peep` that points at `C:\PEEP\peep-platform\src` (branch `dev/PH-05`),
so those runs tested the main checkout, not this worktree (the probes got `501 NOT_IMPLEMENTED`). They were stopped or
discarded; every result above is from a run where `import peep` resolved to the reviewed tree. See FND-012.

### 2a. Probes (each written to pass when the suspected defect is real)

All through the public routes, FIXTURE data, Mode B variant `ASIL_D` unless stated.

| Probe | Steps | Observed |
|---|---|---|
| P1 | Link a→b; change a (link suspect, board names a blocker); the **changer**, holding no role, `DELETE`s the link and `POST`s the same link again | New link `is_suspect: false`; `release_blockers == []`; 0 rows in `wp2.trace_link_confirmation` |
| P2 | A second user with no role is refused a confirmation (403); the same user then `PUT /memberships/{own id}/roles` with `SAFETY_MANAGER, APPROVER, REVIEWER` | 200; the confirmation then succeeds (201) |
| P3 | Two requirements, no tag, no review, no approval; submit | `release_blockers == []`; `release-check` carries no `MODE_B_GATE` finding |
| P4 | User A writes a requirement, tags it `ASIL_D`; A (roles REVIEWER, APPROVER, SAFETY_MANAGER) posts the review naming user S (role AUTHOR, never touched the item) as `author_id`; A approves as APPROVER and as SAFETY_MANAGER | Review 201 with `independent: true`; both approvals 201; `release_blockers == []` |
| P6 | Tag without `asil` on the `ASIL_D` variant; independent review; one approval as APPROVER, none as SAFETY_MANAGER | `release_blockers == []` |
| P7 | After review and approval, change the requirement | One blocker with `STALE` (correct behaviour; no test of the task covers it) |
| P8 | Mode B revision with a suspect link (blocked); `PUT /variants/{id}/compliance-profile` to `GENERAL_PE` with `decision_ref: "ADR-999"` (no such record) | 200; the **existing** revision's board shows `GENERAL_PE` and `release_blockers == []` |
| P9 | `ASIL_D` item: SAFETY_MANAGER approves, then the same SAFETY_MANAGER records `REJECTED` (blocker appears), then a plain APPROVER records `APPROVED` | `release_blockers == []` — the withdrawn safety sign-off still counts |
| P10 | List `platform.entity_kind` with class CONTENT | 15 kinds; only `REQUIREMENT_REVISION` has a content fingerprint in `trace.py` |

## 3. Planted defects

One single-line defect at a time in the exported copy; `PYTHONPATH=src pytest -q -x tests/db/test_wp05_001_wt1_core.py`.

| # | Location | Defect | Result |
|---|---|---|---|
| M01 | `src/peep/revision/trace.py:114` | `source_fingerprint <> %s` → `= %s` in `record_item_change` | KILLED (`test_tc_plt_512`) |
| M02 | `src/peep/revision/requirements.py:200` | change producer call removed | KILLED (`test_tc_plt_512`) |
| M03 | `src/peep/revision/trace.py:233` | changer-may-not-confirm check removed (service) | SURVIVED — the 0027 trigger gives the same refusal; the service check is not tested on its own (acceptable, noted) |
| M04 | `src/peep/workflow/review.py:219` | author = reviewer check removed (service) | SURVIVED — as M03, trigger of 0028 |
| M05 | `src/peep/revision/vmodel.py:92` | "no independent approval" blocker removed | KILLED (`test_tc_plt_531`) |
| M06 | `src/peep/revision/vmodel.py:94` | `"SAFETY_MANAGER" not in` → `in` | KILLED (`test_tc_plt_531`) |
| M07 | `src/peep/revision/vmodel.py:102` | Mode test inverted in `release_blockers` | KILLED (`test_tc_plt_531`) |
| M08 | `src/peep/workflow/review.py:163` | `if rv.independent` → `if True` | SURVIVED |
| M09 | `src/peep/workflow/review.py:155` | STALE review state never reported | SURVIVED |
| M10 | `src/peep/workflow/review.py:126` | stale test of an approval inverted | KILLED (`test_tc_plt_520`) |
| M11 | `src/peep/revision/service.py:439` | Mode B gate findings never added to P1 | KILLED (`test_tc_plt_531`) |
| M12 | `src/peep/identity/rbac.py:72` | "changing roles needs APPROVER" check removed | SURVIVED — the branch cannot run under LOCAL_SINGLE_USER (FND-004) |
| M13 | `src/peep/revision/trace.py:160` | `item_id` filter `OR` → `AND` | KILLED (`test_tc_plt_510`) |
| M14 | `src/peep/revision/trace.py:183` | DRAFT / If-Match check removed from link create | KILLED (`test_tc_plt_511`) |
| M15 | `src/peep/identity/rbac.py:66` | AI-actor refusal removed from `set_roles` | SURVIVED |
| M16 | `src/peep/revision/vmodel.py:90` | `IN_REWORK` removed from the blocking review states | SURVIVED |

16 planted, 9 KILLED, 7 SURVIVED. M03 and M04 are covered by the database rule; M08, M09, M12, M15 and M16 are test
gaps (FND-011; M12 also FND-004).

## 4. Findings

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-001 | Blocker | `src/peep/revision/service.py:71-75`, `:196-228`; `src/peep/revision/lockfile.py` | Two "Done when" criteria of the stage plan are not built: (a) the compliance profile is not written into the lockfile at freeze (ADR-089 §4 "Pinning"); (b) a child draft does not copy trace links and work-product tags. Consequence of (a): the profile in force is always the variant's current one, so a later profile change also governs existing revisions, against ADR-089 §4 ("affects only revisions created afterwards"). | No occurrence of `profile` in `lockfile.py` or in `lockfile.schema.json`; `WP2_COPY_TABLES` and `_copy` name neither `wp2.trace_link` nor `wp2.work_product_tag`; probe P8. The author states both as not built (`WT-1-RESULT.md` §4 item 4). | Build both with tests. (a) needs a contract amendment on `main` (lockfile schema, a column or section-A field) and migration 0029 — owner decision 1. (b) copy links and tags through the id map in `_copy`, and decide what a copied suspect mark and its change reference become. | Open |
| FND-002 | Blocker | `src/peep/revision/trace.py:200-208`, `:167-198` | Mode B independence rule broken: the user who changed the source can clear the suspect mark by deleting the link and creating it again. No role is needed, no confirmation record is written, and the RELEASE blocker disappears. ADR-089 §4: a suspect link blocks "until a reviewer other than the changer re-confirms or re-traces it". | Probe P1. The 0027 guard trigger allows any DRAFT delete, so the database does not refuse it either. | In Mode B refuse the delete of a suspect link (and the re-creation that hides it) unless the caller is a REVIEWER or SAFETY_MANAGER who is not the changer, and keep an append-only record of the re-trace. If the rule has to be in the database, it is a contract amendment (0029). Add a test through the public route. | Open |
| FND-003 | Blocker | `src/peep/workflow/review.py:194-228`, `:258-274` | Mode B independence rule can be bypassed: `author_id` of a review round is whatever the reviewer writes. Nothing ties it to the user who wrote or changed the subject, so one person can write an ASIL D work product, review it naming another member as author, and sign both approvals. `Author != Reviewer` and `Author != Safety approver` are then checked against a name the reviewer chose. | Probe P4 (review 201, `independent: true`, both approvals 201, no blocker). | Derive or verify the author from recorded facts (who created or last changed the subject; `wp2.trace_item_change.changed_by`, the audit trail) and refuse a round whose reviewer or approver is among them; or record the owner's decision that a declared author is accepted. The body `ReviewRoundIn.author_id` and trigger `tr_review_check` are locked — owner decision 2. | Open |
| FND-004 | Major | `src/peep/identity/rbac.py:72` | Every signed-in user can change every member's roles, their own included. Only `LOCAL_SINGLE_USER` exists (`src/peep/api/settings.py:73-74`), so the "needs APPROVER" branch can never run and is untested. The Mode B role rules (confirmer, reviewer, approver hold the role) therefore refuse nobody who first grants themself the role. ADR-090 item 2 says a LOCAL_SINGLE_USER install "works in Mode A"; it does not say such an account administers Mode B roles. | Probe P2; planted defect M12. Author's note N-01 marks the rule NEW, PROPOSED. | Owner decision 3 (who may change roles; whether a user may change their own). Then build and test that rule, including the refusal. | Open |
| FND-005 | Major | `src/peep/revision/vmodel.py:85-105` | The Mode B RELEASE gate looks only at entities that carry a tag. A Mode B revision whose requirements are not tagged has no blocker at all: no review, no approval, no trace is asked for. ADR-089 §4 asks for every gate of the revision's scope to be closed and for trace gaps (requirement → source, → design, → at least one test case, → evidence) to be reported per gate; no trace-gap check exists. | Probe P3. Author's note N-03 ("work product = an entity with a tag") is PROPOSED, not decided. | Owner decision 4 (what the gate must cover). At least: in Mode B report every requirement without a tag as a blocker, and report trace gaps per gate or record that this part of ADR-089 §4 is deferred, with the phase. | Open |
| FND-006 | Major | `src/peep/revision/vmodel.py:36`, `:94` | UNKNOWN is defaulted: a work product whose tag has no ASIL is treated as not safety-related, also on a variant whose level is `ASIL_D`, so no SAFETY_MANAGER sign-off is asked for. CLAUDE.md: "UNKNOWN is never defaulted"; ADR-090 item 1 (never defaulted). | Probe P6. | In Mode B a missing ASIL on a tagged work product is a blocker (or the tag is refused); `QM` must be stated to waive the safety sign-off. Add the test. | Open |
| FND-007 | Major | `src/peep/revision/trace.py:81`, `:89-96` | Only `REQUIREMENT_REVISION` has a content fingerprint. For the other 14 CONTENT kinds the fingerprint is a constant of kind and id, so a link from such an item is never marked suspect and a review of such an item never becomes STALE. In Mode B an approved work product of these kinds can change and the gate stays open, silently. Stage plan scope names "MOD-03 change producers" (built for requirement update only). | Probe P10; `trace.py:96`. Author's note N-02. | Until the other kinds have a producer, do not report "confirmed": in Mode B refuse or flag a link source / review subject of a kind without a fingerprint function (a blocker text that says the change tracking is missing), and test it. Record which kinds are deferred and to which work package. | Open |
| FND-008 | Major | `src/peep/workflow/review.py:161-163` | A sign-off that was later withdrawn still satisfies the gate: the set of approval roles is built from every APPROVED record on the round, while the state is taken from the newest record only. After a SAFETY_MANAGER records REJECTED, one APPROVED by a plain APPROVER reopens the gate for a safety work product. | Probe P9. | Decide per role: the newest record of each approval role counts (a REJECTED cancels that role's earlier APPROVED), and a newest REJECTED of any role blocks. Add the test. | Open |
| FND-009 | Major | (not built) `src/peep/revision/requirements.py`, `src/peep/revision/vmodel.py` | ADR-090 Q-2 (APPROVED): "the SEooC's assumed ASIL and assumptions of use are recorded per safety requirement by WT-1"; ADR-089 §4: an item developed out of context carries its assumptions of use, each traced to the requirement it supports. Nothing of this is built, and the result report does not list it among the items not built. | No occurrence of `seooc` or assumptions of use in the change set; the tag's ASIL value set (0027) has no place for it. | Build it (needs a table or columns → migration 0029, a contract amendment), or record the owner's decision to defer it and where to — owner decision 5. | Open |
| FND-010 | Major | commit `d5a0d08`; `tasks/PH-05/WT-1-RESULT.md` §2, §4 item 3 | The code commit was made without the full suite (CLAUDE.md, DR-087), and the branch is not pushed, so no CI run exists either. The criterion "Mode A golden vectors unchanged" had no evidence from the author. This review ran the golden vectors, the 404 sweep and the PH-05 files (runs 3, 4: pass) but not the full suite. | Result report "Not run"; commit message. | One full-suite run on this branch before the merge into `dev/PH-05` (CI on the pull request, or `bash tools/ci/run_tests.sh` with `PYTHONPATH=src`), result quoted in the fix-round report. | Open |
| FND-011 | Minor | `tests/db/test_wp05_001_wt1_core.py` | Test gaps shown by the planted defects and probes: no test that a changed, already approved subject is STALE and blocks (M09, P7); none that a round with REWORK_REQUIRED blocks (M16); none for a non-independent round in `subject_states` (M08); none for the role-administration refusal (M12) or the AI-actor refusals (M15); the Mode B test asserts the blockers through `release-check` and the board, never through `POST …:freeze` with `RELEASE`. | Section 3; `test_tc_plt_531` lines 303-338. | Add the missing tests with the fixes above. | Open |
| FND-012 | Minor | `tasks/PH-05/WT-1-RESULT.md` §2; `pyproject.toml:34-35` | Without `PYTHONPATH=src` the tests of a worktree run against the main checkout's code (editable install of the shared virtual environment) and can pass or fail for the wrong tree. The author's table names `PYTHONPATH=src` for one of two test commands only. | Void runs of section 2. | State `PYTHONPATH=src` for every command in the result report; consider `pythonpath = ["src"]` in the pytest settings (a change on `main`, outside this task). | Open |
| FND-013 | Minor | `tasks/PH-05/`; `tests/db/test_ph05_api.py` | Records: (a) no ADR-089 work-package ID, no task folder, no brief with `model_tier`, no `DECISIONS.md` — the review name cannot match `^REV-WP-…-R\d+$`, and the REQ / TC IDs (`REQ-PLT-501`…, `TC-PLT-501`…) are PROPOSED without a brief that gives a range; (b) `tests/db/test_ph05_api.py` was edited although it is not in WT-1's "Owns" list (the edit itself is needed: six built routes leave the 501 test). | Stage plan §2 "Owns"; result report §3. | Assign the ID (owner or lead) and move or alias the records; note the extra file in the result report. | Open |

Counts: Blocker 3, Major 7, Minor 3 — all open.

**Checked and found in order.** Raw SQL with psycopg 3 only; no new table, so RLS and `tr3_mutability` are those of
the locked migrations; no migration added, one Alembic head (0028); no locked artefact edited (`openapi --check` up to
date, bodies from `models_ph05`); `req.requirement` is read under its owner role `peep_wp2`; the variant's ASIL level is
read through the workspace service; FIXTURE labels present in the tests; no manufacturer data and no standard clause
value in the change set; V-model stages written `V-REQ`…`V-SYS`, `PH-<NN>` only for the phase; test-case IDs
`TC-PLT-<NNN>`; commit on `task/WT-1-CORE` only, not pushed; Mode A: self-approval recorded as `SELF_APPROVED` and
listed among the blocking states, golden vectors pass (run 4); Mode B through the public routes: author = reviewer,
author = approver, `SELF_APPROVED`, approval without a round and missing roles are refused in the database
(`test_tc_plt_521`, `_522` and M03, M04, where the trigger alone still refuses). Safety arithmetic: none in this
change set (no HARA / FMEDA value), so nothing to recompute.

## 5. Gate status

Gate status: REWORK_REQUIRED

Three open Blockers and seven open Majors. The full suite has not run on this commit (run 8); run 6 has two failures outside the change set that CI must confirm as local only.

## 6. Decisions the reviewer believes need the owner

1. **Where is the compliance profile pinned at freeze?** (FND-001) Options: (a) *recommended* — a contract amendment
   on `main`: a profile (and ASIL level) field in lockfile section A plus migration 0029, and the gate reads the pinned
   value for frozen revisions and the value at draft creation otherwise; (b) defer the pin to a later work package and
   accept that a profile change also governs existing revisions. Impact of (b): switching a variant to Mode A removes
   the Mode B gate from revisions already in review (probe P8); the decision reference is only checked for its form.
2. **Who is the author of a reviewed work product?** (FND-003) Options: (a) *recommended* — the system derives it from
   who created or changed the item, and refuses reviewer or approver among them (needs an amendment of the locked
   review body or trigger); (b) keep the declared `author_id`. Impact of (b): author ≠ reviewer is a statement by the
   reviewer, not a checked fact.
3. **Who may change roles?** (FND-004) Options: (a) *recommended* — only a member holding APPROVER (or a new
   administrator role), never one's own roles, with the first holder set at install; (b) as built: on a local install
   everyone may change every role. Impact of (b): the Mode B role rules refuse no one who grants themself the role.
4. **What must the Mode B RELEASE gate cover?** (FND-005, FND-006) Options: (a) *recommended* — every requirement of
   the revision must be tagged, reviewed and independently approved, a missing ASIL blocks, and trace gaps are
   reported; (b) only tagged items, as built. Impact of (b): an untagged Mode B revision passes the gate unchecked.
5. **SEooC assumptions of use** (FND-009): (a) *recommended* — build in WT-1's fix round with migration 0029, as ADR-090
   Q-2 says; (b) defer to a named later work package and record it in the stage plan.
6. **Gate findings under P1 or a precondition of their own** (author's item 5): (a) keep under P1 for PH-05 —
   recommended by the author and acceptable to this review; (b) add P10 with migration 0029.
7. **`RequirementOut` carries no entity id** (author's item 10): a client cannot name a requirement as a trace end or
   review subject, so WT-3 cannot use the built routes for requirements. A contract amendment on `main` is needed
   before WT-3's end-to-end tests; recorded here, not resolved.
8. **Work-package ID** (FND-013): assign `WP-05-<NNN>-<TOPIC>` IDs to WT-1, WT-2 and WT-3 so reviews and the Human Gate
   can use the ADR-089 names.
