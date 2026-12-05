# Review — CL-11c — deliverables — round 2

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6; 5 Dec 2026) |
| Reviewed branch / commit | `task/CL-11c` / `ff8b582b83a5ebf4ac236c6409d3c97e97dac022` |
| Inputs read | `tasks/CL-11c/REVIEW_codex_r1.md`; `tasks/CL-11c/RESPONSE_r1.md`; `tasks/CL-11c/RESULT_r2.md`; `tasks/templates/REVIEW_TEMPLATE.md`; scoped comparison `cd2a56b..ff8b582`; changed migration, structure, validation, lockfile, DB-session files and relevant tests; CI run 47515210804. |
| Outcome | REWORK_REQUIRED |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-11c-D-001 | MAJOR | `src/peep/design_model/validation.py:189-206` | Closed. CV-12 now reports a direct same-net NEUTRAL/PROTECTIVE_EARTH join and reports a leaf spanning distinct such nets unless its containing slot role is BONDING_OBJECT. | The new fixture test covers a permitted bonding object, an ordinary leaf in the spanning role, and a direct join. | — | CX-CL-11c-D-001 | VERIFIED_CLOSED |
| CX-CL-11c-D-002 | MAJOR | `src/peep/design_model/structure.py:256-294, 486-489, 575-590`; `src/peep/revision/lockfile.py:36-39` | Closed. The structure hash is read from stored objects, ports, relevant nets/memberships and bindings, and binding updates re-pin the touched stage hashes in the same unit of work. | The new test verifies a changed section-B hash after binding, equality to recomputation, and equal hashes across tenants with different UUIDs. | — | CX-CL-11c-D-002 | VERIFIED_CLOSED |
| CX-CL-11c-D-003 | MAJOR | `src/peep/design_model/structure.py:544-546, 569-575, 605-608` | Closed. Storage order remains UUID-based for the database CHECK, but the naming anchor is selected by the smaller port path and the path separators are normalized. | The new test binds in reversed argument order in a second tenant and asserts identical inter-stage names and hashes. | — | CX-CL-11c-D-003 | VERIFIED_CLOSED |
| CX-CL-11c-D-004 | MAJOR | `migrations/sql/0003_wp4a_structure.sql:167-190, 337-339`; `src/peep/design_model/structure.py:548-555, 581-585`; `src/peep/db/session.py:30-38` | Closed for the binding API and concurrent same-port attempts. The primary key on endpoint rows enforces one binding per port; the service locks both port rows in stable order; the four-session test expects one success and three BINDING_EXISTS responses. | The DDL creates the endpoint key and deferred binding-row check; the service adds endpoint rows inside the same transaction; constraint errors are mapped to BINDING_EXISTS. The concurrency test exercises the serialized API path. | — | CX-CL-11c-D-004 | VERIFIED_CLOSED |
| CX-CL-11c-D-005 | MAJOR | `migrations/sql/0003_wp4a_structure.sql:169-190, 337-339` | The endpoint cardinality invariant can be bypassed after commit. `peep_wp4a` has DELETE and UPDATE privileges on `port_binding_endpoint`, but the deferred constraint trigger runs only after INSERT or UPDATE of `port_binding`. Deleting an endpoint row, or changing its port/binding association, does not recheck the parent binding. The binding remains with fewer than two endpoint rows and the freed port can then be bound again. | The trigger attachment at lines 337-339 is only on `wp4a.port_binding`; no constraint trigger is attached to endpoint INSERT/UPDATE/DELETE. The endpoint table has no cascade/immutability rule that prevents endpoint mutation after the binding call. | Make endpoint membership non-bypassable: trigger and validate endpoint mutations at commit (including DELETE/UPDATE and the affected old/new bindings), or remove direct endpoint mutation privileges and provide a constrained database operation. Add tests that attempt to remove or reassign a committed endpoint and confirm the invariant and stable BINDING_EXISTS behavior. | — | NEW |

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| R-01 | MET | Composite instance FKs and indexed terminal identity remain intact in the scoped diff. |
| R-02 | MET | The expanded registry test now checks all five required entity kinds, including bindings and NC declarations. |
| R-03 | MET | New endpoint table is included in the tenant RLS/mutability loop and writer/read grants. |
| R-04 | MET | No evaluator regression found in the scoped changes; K3 fixture coverage remains unchanged. |
| R-05 | MET | ERROR applicability is added to the same no-structure UNDETERMINED path as UNKNOWN; a targeted test asserts the evaluator error code is the finding. |
| R-06 | MET | No change to union-find net grouping or hierarchy-based template naming. |
| R-07 | MET | No port member resolution regression found. |
| R-08 | MET | Existing oracle cases are unchanged; CI for the round-two head passed. |
| R-09 | PARTIAL | API binding now serializes overlapping binds and keeps endpoint rows; D-005 leaves the database endpoint invariant mutable after a successful bind. |
| R-10 | MET | CV-12 bonding and direct-join cases are now tested. CV-09 INFO identifies the delegated CL-11b semantic-validation test and cases. |
| R-11 | MET | NC behavior is unchanged in the scoped diff. |
| R-12 | MET | Hash input includes bindings and relevant net members, and binding updates touched stage pins; D-005 remains an integrity gap in the binding record. |
| R-13 | PARTIAL | The fixture remains marked PROPOSED; the previously recorded DC_OUT/DC_2W discrepancy and N-47/N-54 owner questions remain open. |

## Validation-claims check

RESULT_r2 reports `pytest -q`: 556 passed and Ruff clean. I verified GitHub Actions run 47515210804 completed successfully with head SHA `ff8b582b83a5ebf4ac236c6409d3c97e97dac022`. I did not rerun `pytest -q` locally; this review used GitHub repository access and had no PostgreSQL test checkout.

## Items the reviewer could not verify

- Independent Claude pre-review step 6a is still reported as not run. This review does not substitute for it.
- I did not independently inspect the controlled WP4A source text (§7.5, §16.3, §16.5) or standalone DR-018/DR-019 documents; see the round-one review’s source-access limitation. The round-two changes were checked against their implementation, tests, response, result, and DCP-001 material available in the repository.
- No live PostgreSQL session was used to independently execute the endpoint deletion/update bypass described in D-005. The bypass follows from the reviewed trigger attachments and granted table privileges; CI passing does not cover this mutation case.

## Decisions the reviewer believes need the owner

- N-47 package-default index-domain fallback, N-54 same-direction port-flow refusal, and N-56 DC_OUT/DC_2W fixture naming remain owner decisions, as acknowledged in RESPONSE_r1. The fixture still labels GC-07 as PROPOSED.
