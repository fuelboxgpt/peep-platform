# CL-11e — Response to Codex review r1

| Field | Value |
|---|---|
| Review answered | `REVIEW_codex_r1.md` (commit `ae54787`, reviewed `dc834c5`, outcome REWORK_REQUIRED) |
| Branch state | `task/CL-11d` r2 (`e3328c4`) was merged into this branch before the review was written (no history rewrite) |
| Sweep | Searched for every instance of each defect class (listed per finding) |

| Finding | Response | Fix | Sweep | Tests |
|---|---|---|---|---|
| CX-CL-11e-D-001 (CRITICAL) | **Agreed** | `artifact_ref` is serialised as stored: it names content outside the revision, the copy does not remap it, so it is stable | Compared every column of every copied table with the serialisation: no other content column was missing (`adopted_from`, `adopting_actor_id`, `actor_id` are UUIDs of RECORD rows or people and stay out; `derivation_run_id` is a flag) | `test_d001_content_hash_covers_artifact_ref`: setting and changing the reference changes the hash |
| CX-CL-11e-D-002 (CRITICAL) | **Agreed.** GC-06 (a) is "the author alone" for submit and WORKING freeze | `_gc06`: submit and WORKING freeze by anyone but the author → APPROVAL_POLICY_VIOLATION; RELEASE needs a different approver (N-89) | `return_to_draft` and `reject` are reviewer actions and stay open to others | `test_d002_gc06_author_alone_submits_and_freezes_working`; `test_r05_release_freeze_needs_another_approver_and_p7_p9` |
| CX-CL-11e-D-003 (MAJOR) | **Agreed** | The revision row is locked before the key lookup, so a concurrent retry waits and then returns the stored evaluation | `submit`, `return_to_draft`, `reject` lock before reading state already | `test_d003_concurrent_freezes_with_one_key_return_one_evaluation` (4 connections; one evaluation; equal results) |
| CX-CL-11e-D-004 (CRITICAL) | **Agreed.** The requirement wins over the scope note | `peep.revision.audit.audits_frozen_writes` wraps every public write of the structure and parameter services; on REVISION_FROZEN it audits in a separate transaction after the rollback and re-raises the original error. The packet's scope row is corrected | All 9 public write operations of the two services are wrapped; `propose` writes RECORD rows, which a frozen revision accepts | `test_r09_public_writes_to_a_frozen_revision_are_audited` (9 operations through the real services), `test_r09_rejected_writes_on_a_draft_are_not_audited` |
| CX-CL-11e-D-005 (MAJOR) | **For the owner (N-81).** The copy refuses rather than guess; Q-18 is open in S1 itself | No change until the owner decides | — | `test_r06_copy_refuses_adopted_values` keeps the refusal visible |
| CX-CL-11e-D-006 (MAJOR) | **Agreed** | The unified net name is now order-independent (N-88): the candidate with the highest owner, then the smallest string — a minimum under a total order | This changes CL-11c naming only when several bindings touch one net; every existing test still passes unchanged | `test_d006_unified_net_name_does_not_depend_on_binding_order` (all 24 orders of 4 candidates). No fixture package has two bindings on one net, so there is no database test of that case |
| CX-CL-11e-D-007 (MINOR) | **Agreed** | Removed the SELECT grants on `wp2.revision_transition` to other modules and on `wp4a.structure_operation` to WP3/WP5/integrity | — | Full suite passes with the reduced grants |
| Observation (copy invariance) | **Agreed** | N-84 and the `content.py` docstring now say: the serialisation is copy-invariant; the final hash differs through `lockfile_hash` | — | `test_r04_content_hash_is_uuid_free` |

Local result: `pytest -q` 641 passed (PostgreSQL 16); ruff clean.
