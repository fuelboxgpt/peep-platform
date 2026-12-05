# Review — CL-11b — deliverables — round 2

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6; 5 Dec 2026) |
| Reviewed branch / commit | `task/CL-11b` / `8bf55461c368ce23b97df388fbe7dcf0dc83404b` |
| Inputs read | `tasks/CL-11b/REVIEW_codex_r1.md`; `tasks/CL-11b/RESPONSE_r1.md`; `tasks/CL-11b/RESULT_r3.md`; `tasks/CL-11b/DECISIONS.md`; `tasks/CL-11b/TASK_PACKET.md`; `tasks/templates/REVIEW_TEMPLATE.md`; scoped comparison `897aead..8bf5546`; `src/peep/knowledge/loader.py`; `contracts/schemas/domain/topology_package.schema.json`; `tests/db/test_knowledge.py`; `packages/fixtures/HASHES.json` at both comparison endpoints; all 32 Python files under `src/` for the N-39 sweep; CI run 47510450804. |
| Outcome | ACCEPT_WITH_OBSERVATIONS |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-11b-D-001 | MAJOR | `src/peep/knowledge/loader.py:255-283`; `tests/db/test_knowledge.py:306-313` | Closed. Transition validation now derives the required on/off commands from the source and destination gate vectors and rejects missing, extra/opposite-direction, and repeated commands with the transition sequence path. | The `MUTATIONS` cases cover wrong command, opposite command, no command, extra command, and repeated command; the semantic validator asserts all returned paths start with `$`. | — | CX-CL-11b-D-001 | VERIFIED_CLOSED |
| CX-CL-11b-D-002 | MAJOR | `contracts/schemas/domain/topology_package.schema.json:482-507`; `tests/db/test_knowledge.py:580-591` | Closed. VALID and TRANSITIONAL switching states require `output` in the package schema, so the malformed package is rejected as PACKAGE_SCHEMA_INVALID before projection. | Both VALID and TRANSITIONAL missing-output mutations are in `MUTATIONS`; the publication regression asserts the error code, a `switching_states[0]` path, and no object or switching-state rows. | — | CX-CL-11b-D-002 | VERIFIED_CLOSED |
| CX-CL-11b-D-003 | MAJOR | `tasks/CL-11b/DECISIONS.md:12-16`; `migrations/sql/0002_wp4a_knowledge.sql` terminal direction/domain columns | Closed by owner decision. N-40’s NULL behavior is approved as an explicit deviation from WP4A §16.3 NOT NULL, with a commitment to record it in the WP4A change sheet. The implementation preserves unstated values as NULL, consistent with that recorded choice. | Decision record names the source rule, rationale, status, and change-sheet destination; the existing test verifies NULL values are preserved. | Carry the approved deviation into CL-04b register D-07 as recorded. | CX-CL-11b-D-003 | VERIFIED_CLOSED |
| CX-CL-11b-D-004 | OBSERVATION | `tasks/CL-11b/DECISIONS.md:17`; `src/peep/knowledge/loader.py:686-702` | Closed by owner decision. N-41’s policy that a tenant publishing the same topology key creates its own definition, rather than extending a SYSTEM definition, is approved and matches the scope-local lookup and strict-scope reference checks. | The decision is explicit; the existing tenant/SYSTEM isolation tests cover the behavior. | — | CX-CL-11b-D-004 | VERIFIED_CLOSED |

No new finding (D-005) was identified in the scoped diff. For N-39, the loader now restores the caller role after projection only when the transaction is not INERROR; on an aborted transaction it re-raises the original exception and lets rollback reset the local role. The savepoint regression expects PACKAGE_IMMUTABLE and verifies that no package projection row remains. I scanned all 32 Python files under `src/`: there are no other occurrences of `finally`, so the claimed sweep found no other matching cleanup block.

The owner decision commit adds only `tasks/CL-11b/DECISIONS.md` beyond the implementation commit. `packages/fixtures/HASHES.json` is byte-for-byte unchanged between `897aead` and `8bf5546`.

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| R-01 | MET | Schema validation and neutral AST references remain as reviewed. |
| R-02 | MET WITH APPROVED DEVIATION | Knowledge tables and projections remain consistent; N-40’s nullable direction/domain policy is an explicit owner-approved deviation from WP4A §16.3 and is to be added to the WP4A change sheet. |
| R-03 | MET | Scope, tenant, RLS and writer-role controls are unchanged by this diff. |
| R-04 | MET | Same-tenant/SYSTEM knowledge references and strict-scope topology policy remain implemented; N-41 is approved. |
| R-05 | MET | Published knowledge immutability controls are unchanged. |
| R-06 | MET | Publication stays inside the caller’s transaction; the savepoint regression verifies error preservation and rollback. |
| R-07 | MET | Transition actions now match the state-vector change; required outputs are rejected at schema validation with a path. |
| R-08 | MET | Golden fixture hashes match the base exactly; this diff does not alter fixtures or hash-generation code. |
| R-09 | MET | Compatibility and conformance behavior are unchanged. |
| R-10 | MET | The PROHIBITED/hazard schema and database rule are unchanged. |
| R-11 | MET | Fixture projection and tenant-scoped golden tests are unchanged. |

## Validation-claims check

RESULT_r3 reports `pytest -q`: 459 passed and Ruff clean. I verified GitHub Actions run 47510450804 completed successfully for implementation commit `e8662389aed71a0fea5e4d0bc20ce97bbfc8e589`. The reviewed head `8bf5546` adds the owner decision record; no implementation changes follow that tested commit. I did not rerun the test suite locally.

## Items the reviewer could not verify

- I did not independently run the PostgreSQL suite or lint locally; the CI run is the execution evidence.
- The N-40 deviation’s future entry in the CL-04b WP4A change sheet is not part of this branch and cannot yet be verified.
- This review rechecks only the requested scoped changes and closed findings; the earlier round-one source-access limitations for full WP4A source text remain.

## Decisions the reviewer believes need the owner

No additional owner decision is needed for this round’s closure items. The already-approved N-40 deviation still needs the promised CL-04b register D-07 entry.
