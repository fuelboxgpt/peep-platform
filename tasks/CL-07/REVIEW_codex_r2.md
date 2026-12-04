# Review — CL-07 — DELIVERABLES — round 2

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6, 2026-12-05) |
| Reviewed branch / commit | task/CL-07 / c4d5b4e38fd135137765dd4df9ba8409932b082f |
| Inputs read | tasks/CL-07/RESPONSE_r1.md; tasks/CL-07/RESULT_r2.md; tasks/CL-07/RESULT_r1.md; tasks/CL-07/REVIEW_codex_r1.md; tasks/templates/REVIEW_TEMPLATE.md; src/peep/shared/canonical.py; contracts/fixtures/jcs_number_vectors.json; tests/contracts/test_canonical.py; contracts/errors/error_codes.json; tests/contracts/test_catalogue_and_ports.py; contracts/schemas/events/envelope.schema.json; src/peep/design_model/ports.py; contracts/schemas/domain/stage_instance.schema.json; src/peep/shared/context.py; src/peep/revision/ports.py; src/peep/knowledge/ports.py; src/peep/analysis/ports.py; GitHub Actions run 47436746302 |
| Outcome | **REWORK_REQUIRED** |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-07-D-001 | MAJOR | src/peep/shared/canonical.py (number formatting); tests/contracts/test_canonical.py lines 16–68; contracts/fixtures/jcs_number_vectors.json | The JCS/ECMAScript number-formatting defect is closed. | The implementation applies decimal/exponent thresholds, normalizes negative zero, and rejects integer values outside the safe I-JSON range. Tests include 1e-6 → 0.000001, 1e-7, 1e21 → 1e+21 and out-of-range integers. The 338 bit-pattern vectors are checked against Node.js-generated strings. | None for this finding. | CX-CL-07-D-001 | VERIFIED_CLOSED |
| CX-CL-07-D-002 | MAJOR | contracts/errors/error_codes.json entries; tests/contracts/test_catalogue_and_ports.py lines 25–44, 111–119 | The catalogue metadata and HTTP-surface classification defect is closed. | Entries now include severity, user_message and surface. The integrity test checks all codes and requires an HTTP status only for REQUEST; other surfaces require null. A second test rejects result/finding/job status codes from port-raised error lists. | None for this finding. | CX-CL-07-D-002 | VERIFIED_CLOSED |
| CX-CL-07-D-003 | MAJOR | contracts/schemas/events/envelope.schema.json lines 51–66 | The event actor boundary is closed. | The envelope intersects the shared Actor schema with a USER/SERVICE kind constraint; AI remains usable by proposal operations without being valid as an S1 event actor. | None for this finding. | CX-CL-07-D-003 | VERIFIED_CLOSED |
| CX-CL-07-D-004 | MAJOR | src/peep/design_model/ports.py lines 19–76; contracts/schemas/domain/stage_instance.schema.json lines 8–11, 144–224; contracts/errors/error_codes.json STRUCTURE_UNDETERMINED entry | The contradictory error/write semantics for undetermined structure are resolved in the contract. | instantiate now returns an explicit UNDETERMINED outcome rather than raising STRUCTURE_UNDETERMINED; its docstring says no structural, registry or lockfile rows are written and findings are persisted. The schema requires zero counts/no ports/no instantiated hash plus a STRUCTURE_UNDETERMINED finding. The catalogue classifies the code as FINDING, and tests prevent result/finding codes from being declared as port errors. | None for this finding. | CX-CL-07-D-004 | VERIFIED_CLOSED |
| CX-CL-07-D-005 | MAJOR | src/peep/shared/context.py lines 1–28, 44–71; src/peep/revision/ports.py lines 52–64; tests/contracts/test_catalogue_and_ports.py lines 135–149 | Shared context now carries cancellation and the contract documents cooperative rollback, but cancellation is not consistently declared in each operation’s port error contract. For example, RevisionService.submit, return_to_draft and reject list DEADLINE_EXCEEDED but omit OPERATION_CANCELLED; similar omissions occur on read operations in the other port modules. The test requires each operation to declare a timeout and DEADLINE_EXCEEDED, but never checks OPERATION_CANCELLED declarations. Implementers can therefore follow the per-operation contract without documenting the cancellation error promised by CallContext. | CallContext documents cancellation checking and OPERATION_CANCELLED at module level. RESPONSE_r1.md claims all port operations gained context and timeout/deadline definitions; the added test’s assertions at lines 145–149 verify context, timeout and deadline only. | Declare OPERATION_CANCELLED wherever cooperative cancellation can be reported (or make the common contract explicitly bind it to every port operation) and add a test that enforces the chosen rule across every protocol method. | CX-CL-07-D-005 | STILL_OPEN |
| CX-CL-07-D-006 | MINOR | tasks/CL-07/RESULT_r1.md line 11; tasks/CL-07/RESULT_r2.md lines 8–16 | The schema inventory count is corrected. | RESULT_r1 now says 13 schema files and gives the 4 + 5 + 4 breakdown; RESULT_r2 records the correction. | None for this finding. | CX-CL-07-D-006 | VERIFIED_CLOSED |

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| Close the six round 1 findings | PARTIAL | D-001, D-002, D-003, D-004 and D-006 are verified closed; D-005 remains open as documented above. |
| Keep the catalogue, schemas and port contracts internally consistent | PARTIAL | Catalogue metadata/surfaces and event actor scope are corrected. Cancellation behavior is not declared consistently by every operation. |
| Validate the deliverable with the reported checks | MET (CI evidence) | GitHub Actions run 47436746302 completed successfully; its test job shows ruff check src tests and pytest -q succeeded. |

## Validation-claims check

RESULT_r2.md reports pytest -q: 236 passed and ruff check src tests: clean. GitHub Actions run 47436746302 for commit c4d5b4e completed successfully, and its test job lists both commands as completed successfully. I did not run the tests locally. Passing tests do not close the cancellation-contract gap: the new test does not assert that every port operation declares OPERATION_CANCELLED.

## Items the reviewer could not verify

- The protocol modules define contracts only; no providers are in scope here to verify actual runtime polling/rollback behavior for every operation.
- N-13 and N-14 remain proposals recorded in RESULT_r2 for owner review; this closure review checks the implementation artifacts against the prior findings.

## Decisions the reviewer believes need the owner

- Approve or revise the proposed N-13 and N-14 contract additions.
- Resolve D-005 by specifying and enforcing cancellation-error behavior on every port operation.
