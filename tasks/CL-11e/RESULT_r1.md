# CL-11e — Result r1

| Field | Value |
|---|---|
| Branch | `task/CL-11e`, stacked on `task/CL-11d` (`5775c01`) |
| Tests (local, PostgreSQL 16) | `pytest -q`: 635 passed after merging CL-11d r2 (`e3328c4`) into this branch. New: 24 in `tests/db/test_revision.py` |
| Lint | `ruff check src tests migrations`: clean |
| Step 6a (independent pre-review) | Not run: usage limit until Mon 7 Dec 2026, 20:30 IST |

## Deliverables

| File | Content |
|---|---|
| `migrations/sql/0005_wp2_revision_lifecycle.sql`, `migrations/versions/0005_wp2_revision_lifecycle.py` | `wp2.freeze_evaluation` gains `idempotency_key` (unique per revision), `assessment`, `assessment_basis`, `content_hash`, `lockfile_hash`; new RECORD table `wp2.revision_transition` (TR-3/TR-6, RLS); WP2 may read `wp4a.structure_operation` |
| `src/peep/revision/lockfile.py` | Section A refresh for every referenced package, sections A–D, `lockfile_hash`, header write, stored document |
| `src/peep/revision/content.py` | Revision `content_hash`: every CONTENT table by path or key, no UUIDs |
| `src/peep/revision/service.py` | `RevisionServiceImpl`: create_draft (plain and copy), submit, return_to_draft, reject, request_freeze (P1–P6; RELEASE P7–P9), get_lockfile, verify_lockfile (with re-instantiation replay); `record_rejected_frozen_write` (TR-5) |
| `src/peep/db/session.py` | `scratch_unit_of_work`: a savepoint inside a caller-owned, always rolled-back transaction |
| `src/peep/design_model/structure.py` | `StructureServiceImpl(…, scratch=True)` runs inside the scratch transaction (used only by the replay) |

## Requirement checklist

| Req | Implementation | Tests | Status |
|---|---|---|---|
| R-01 | `create_draft` | `test_r01_plain_draft_and_audit`, `test_r06_copy_needs_frozen_parent_and_one_draft_per_variant` (REVISION_CONFLICT) | Met |
| R-02 | `submit`, `return_to_draft`, `reject`, `revision_transition` | `test_r02_draft_cannot_skip_review` (3 cases), `test_r02_reject_is_terminal`, `test_r02_reject_and_return_need_text`, `test_r02_in_review_refuses_content_but_accepts_records` (T1-30), `test_r03_return_to_draft_removes_header_and_resubmit_regenerates` | Met |
| R-03 | `lockfile.write_header`, `sections`, `lockfile_hash` | `test_r03_submit_generates_header_a_b_c_d` (schema-valid; A with params.core, vocab, cells, inverters, dclinks, sys.roots; B two stages; C, D empty; E absent), `test_r03_b_pin_without_a_pin_is_rejected_by_fk` (T1-29) | Met |
| R-04 | `content.serialise`, `content_hash` | `test_r04_frozen_writes_are_rejected_and_content_hash_unchanged` (T1-32), `test_r04_content_hash_is_uuid_free` (two tenants, same structure) | Met |
| R-05 | `request_freeze`, `_p1`…`_p5`, P6 | `test_r05_working_freeze_stores_evaluation_hashes_assessment_and_audit` (T1-31, T1-34), `…defective_draft_freezes_with_p6_reported` (T1-31), `…stale_validation_refuses_freeze_and_stores_the_evaluation` (P3), `…tampered_header_fails_p1`, `…selectable_option_must_resolve` (P4), `…idempotent_freeze_and_key_reuse`, `…release_freeze_needs_another_approver_and_p7_p9` | Met for WORKING; RELEASE refused (N-78) |
| R-06 | `_copy`, `_copy_table`, `_verify_copy` | `test_r06_copy_of_frozen_revision` (T1-39: new UUIDs, same paths, RECORD rows and header absent, B hashes equal, parent unchanged, copy edited, submitted and frozen), `…copy_needs_frozen_parent…`, `…copy_refuses_adopted_values` | Met, with N-81 |
| R-07 | `get_lockfile` | `test_r03_*` | Met |
| R-08 | `verify_lockfile`, `_replay_hashes` | `test_r08_verify_lockfile_in_a_fresh_connection_reinstantiates` (T1-35; scratch rows rolled back), `test_r08_verify_detects_a_tampered_instantiated_hash` | Met |
| R-09 | `record_rejected_frozen_write` | `test_r04_frozen_writes_are_rejected_and_content_hash_unchanged` (3 audit events) | Helper met; wiring into writers is a gap |

## Gaps (not claimed)

| Gap | Where it goes |
|---|---|
| TR-5 is a helper; the structure and parameter services do not call it themselves | CL-07b (the API layer sees actor and error together) |
| RELEASE freeze (P7–P9) | S3+ (N-78) |
| `record_milestone`, lock stages | S2 |
| DERIVED values copied from a parent run (Q-18) and adopted values (N-81): the copy refuses with COPY_VERIFICATION_FAILED | Owner decision, then S2 |
| Deadline and cancellation are checked between phases only | Unchanged |
| The replay creates a scratch variant and revision inside a rolled-back transaction; it holds row locks on the parent product for the duration | Acceptable for S1 sizes |

## NEW items for the owner

| ID | Item |
|---|---|
| N-75 | The lockfile header is CONTENT, so `submit` generates it while the revision is still DRAFT, in the same transaction as DRAFT → IN_REVIEW; `return_to_draft` deletes it and the next `submit` regenerates it. Section A is refreshed at submit with every package referenced by object types and parameter definitions (with dependency closure) |
| N-76 | P3 means: the stored system-scope validation report equals a fresh `run_checks` of the whole system (stored and current). A missing or stale report refuses the freeze; ERROR findings do not (T1-31) |
| N-77 | `wp2.revision_transition` (RECORD) stores every transition with the return comments and the rejection reason (required, non-blank); written before the state changes |
| N-78 | RELEASE freeze in S1: P1–P6 all blocking, P7–P9 stored as not passed ("not defined in S1"), so a RELEASE freeze is always refused; GC-06 author check first (APPROVAL_POLICY_VIOLATION) |
| N-79 | The assessment (UNKNOWN, with basis) is stored on `wp2.freeze_evaluation` until WP5 owns an assessment record; the evaluation also stores the content and lockfile hashes it froze |
| N-80 | `verify_lockfile` re-instantiates every stage in a scratch revision (scratch variant, rolled back) and replays bindings in the order of their smaller port path; if a net is touched by several bindings and the original order differed, the unified net name can differ and verification reports a mismatch |
| N-81 | A copy refuses a parent with adopted values (they reference proposals, which are RECORD rows not copied) and with DERIVED values from runs (Q-18), with COPY_VERIFICATION_FAILED. Options: copy the referenced proposals; drop the link and keep provenance text; or keep refusing |
| N-82 | TR-5 audit action is `REJECTED_FROZEN_WRITE:<operation>`, written by `record_rejected_frozen_write` in its own transaction |
| N-83 | The copy maps old ids to new ids in sorted order, so ordering CHECKs between ids (`port_a_id < port_b_id`) hold without rewriting rows |
| N-84 | Content hash scope in detail: objects (with configuration and index domains), ports, port terminals, nets, memberships, aliases, bindings, endpoints, NC declarations (reason, not actor), structure findings, structure operations (without the revision id), envelopes, contexts, parameters (bindable by path, definition by `key@package@version`, context by key; numbers normalised), A and B pins; plus `lockfile_hash` |
| N-85 | `generator_version` is `peep <package version>`; `generated_at` is UTC with microseconds and is part of the hashed header, so each submit yields a new `lockfile_hash` |
