# Review — CL-11d — deliverables — round 1

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6; 5 Dec 2026) |
| Reviewed branch / commit | task/CL-11d / 5775c01da688d2d89e7efb5c93e60acf03dee056 |
| Inputs read | CLAUDE.md; tasks/README.md; tasks/templates/REVIEW_TEMPLATE.md; tasks/CL-11d/TASK_PACKET.md; tasks/CL-11d/RESULT_r1.md; docs/decisions/DCP-001_S1_Decision_Closure_Pack.md (GB-01…GB-04); docs/architecture/src/E_parameters.md (§§E.2–E.3, E.8–E.9); migrations/sql/0004_wp3_parameters.sql; contracts/schemas/domain/parameter_package.schema.json; contracts/schemas/domain/parameter_instance.schema.json; src/peep/parameters/definitions.py; src/peep/parameters/units.py; src/peep/parameters/service.py; src/peep/design_model/ports.py; src/peep/design_model/structure.py; src/peep/knowledge/loader.py; packages/fixtures/params.core@1.0.0.json; tests/db/test_parameters.py; pyproject.toml; comparison 8795b1d..5775c01; CI run 47541566699. |
| Outcome | REWORK_REQUIRED |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-11d-D-001 | CRITICAL | tasks/CL-11d/TASK_PACKET.md:26; migrations/sql/0004_wp3_parameters.sql:92-109; src/peep/parameters/service.py:229-252; RESULT N-62 | R-08 requires every envelope to have a registry row. operating_envelope has no entity kind, registry FK, or registry-triggered registration; create_envelope inserts the envelope directly and registers only the generated contexts. N-62 explicitly chooses registry-less envelopes, so the implementation and its stated NEW item conflict with the packet acceptance criterion. | The envelope table has only its own UUID primary key and revision FK. Unlike operating_context, it has no platform.entity FK; the create path has no _register call for the envelope. The test suite also does not assert an envelope registry row. | Resolve the R-08/N-62 discrepancy with the owner. Either satisfy R-08 with an approved registry kind and tests, or record an approved requirement deviation and update the packet before acceptance. | — | NEW |
| CX-CL-11d-D-002 | CRITICAL | migrations/sql/0004_wp3_parameters.sql:171-203; contracts/schemas/domain/parameter_instance.schema.json (value-form checks); tasks/CL-11d/RESULT_r1.md:66 | The claimed N-73 per-form CHECK coverage is incomplete. The database requires num, lo/hi, enum_val, or bool_val for four forms, but has no corresponding requirement that a non-UNKNOWN STRUCTURED value has structured, or an ARTIFACT value has artifact_ref. Because the generic non-UNKNOWN check accepts any one non-null value column, a STRUCTURED/ARTIFACT row can satisfy the database checks using the wrong column while its form’s column is NULL. The JSON Schema repeats the omission. | The value_form CHECK accepts STRUCTURED and ARTIFACT at SQL line 171; the last form-specific checks at lines 200-203 cover only four other forms. The tests directly exercise UNKNOWN checks but have no negative test for each N-73 form-column rule. | Add form-specific constraints (and any required exclusivity rules) for all accepted forms in SQL and JSON Schema; add direct database negative tests for each form and UNKNOWN boundary. | — | NEW |
| CX-CL-11d-D-003 | MAJOR | contracts/schemas/domain/parameter_package.schema.json:34-48; src/peep/design_model/ports.py:126-137; src/peep/parameters/service.py:182-193,264-305 | The published definition format accepts STRUCTURED and ARTIFACT values, but the service value type has no structured or artifact_ref field. _write detects a value only through num/lo/hi/bool_val/enum_val and serializes only those fields. A definition may therefore be published with a form that callers cannot set or propose through the service. | The schema enumerates six value forms; ParameterValue exposes fields for only SCALAR, INTERVAL, BOOLEAN and ENUM, and _write has no columns for the other two. | Either implement the missing value fields end-to-end (including reads, writes, proposals, units/schema validation and tests), or reject unsupported forms in the package schema/semantic validator and explicitly document the reduced S1 scope. | — | NEW |
| CX-CL-11d-D-004 | MAJOR | docs/architecture/src/E_parameters.md:107-115; src/peep/parameters/definitions.py:19-42; src/peep/parameters/service.py:264-292; RESULT N-66 | The attribute relationship matrix is not enforced completely, and N-66 discloses an unapproved status deviation. For example, a CONSTRAINT value with UNKNOWN status is accepted although the documented matrix permits only ASSUMED, SPECIFIED or VERIFIED; conversely, the service rejects VERIFIED for every behavior, although the matrix permits it for INPUT, DERIVED, CONSTRAINT and MEASURED. N-66 says these statuses are deferred, but the task packet requires the Rev 1.1 §8.3 rules and no owner approval for this deviation is present. | Definition validation checks DERIVED/MEASURED configurability and rejects FIXED definitions, but does not validate the other behavior/configurability pairs. _write rejects CALCULATED, SIMULATED, MEASURED and VERIFIED unconditionally, without enforcing each behavior’s allowed statuses. | Enforce the approved behavior/configurability/status matrix and add positive/negative tests, or obtain and record an owner-approved S1 deviation that reconciles the packet and cited source. | — | NEW |
| CX-CL-11d-D-005 | MAJOR | src/peep/parameters/service.py:182-193,343-368; migrations/sql/0004_wp3_parameters.sql:126-148; tests/db/test_parameters.py:275-300 | propose can persist a proposal with an allowed value form but no value payload. _check_value validates the form, enum membership when an enum value is present, and numeric units when a number is present; it does not require the form’s payload. The proposal table has no value-form CHECKs. Such a record cannot be adopted because _write rejects the missing value, leaving an unusable proposal. | The proposal test checks AI proposal/adoption and a bad unit, but not a missing or wrong-form payload. | Validate proposal payload presence and shape with the same complete form validation as writes; add negative tests for each malformed proposal form. | — | NEW |
| CX-CL-11d-D-006 | MINOR | tasks/CL-11d/TASK_PACKET.md:24; tests/db/test_parameters.py:117-160,318-332 | R-06’s evidence does not demonstrate independence across revisions. The tests show separate values across bindables and contexts, and reject a cross-revision reference, but do not create two valid revisions and show that their parameter values are independently readable/writable. | The test suite has no dedicated R-06 test; the existing cross-revision FK case tests invalid references, not independent values in two revisions. | Add a two-revision test that writes different values under the same bindable/definition/context identity and verifies each read remains isolated. | — | NEW |

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| R-01 | MET | PARAMETER packages are schema/semantically checked and projected by WP3; package scope is copied and the projection is sealed to the publishing transaction. |
| R-02 | MET | Context types, named points, legacy-key behavior, operating-variable checks, UNKNOWN variables, and explicit DESIGN_WIDE rows are implemented and tested. |
| R-03 | PARTIAL | Typed references, uq_param_key, and several single-row checks exist; the STRUCTURED/ARTIFACT form checks claimed by N-73 are absent and not tested. |
| R-04 | PARTIAL | Target, context, unit, enum, UNKNOWN, source, legacy-key, and N-13 checks exist. STRUCTURED/ARTIFACT values cannot be represented by the service, and the documented attribute matrix is incomplete. |
| R-05 | MET | The service takes the required advisory transaction lock and checks overlapping electrical locations. Tests cover direct and post-binding collisions. |
| R-06 | PARTIAL | UNKNOWN and independence across bindables/contexts are exercised; independence across valid revisions is not. |
| R-07 | PARTIAL | AI value writes are refused; proposal/adoption, SPECIFIED backing, and RECORD immutability are tested. Malformed proposals can nevertheless be persisted. |
| R-08 | NOT_MET | Contexts, instances and proposals are registered, but envelopes are not; this contradicts the explicit R-08 acceptance rule. RLS and grants are present in the migration. |
| R-09 | MET | The 1,000-value dimension-check/SI-conversion benchmark is present and CI passed. Timing remains machine-dependent as the result notes. |
| R-10 | PARTIAL | The test binds 20 values over DESIGN_WIDE and OP contexts on the F-S1 structure. The exact T1-15…T1-27 row-by-row positive/negative mapping cannot be confirmed from the source text available in this repository. |

## Validation-claims check

CI run 47541566699 completed successfully on 5775c01; its job shows both ruff check src tests migrations and pytest -q completed successfully. I did not rerun pytest -q locally. RESULT_r1 reports 594 local PostgreSQL tests passed and Ruff clean; those local claims were not independently reproduced.

## NEW items and gaps

N-60…N-74 are generally disclosed as implementation choices, fixtures, or limitations. N-62 is not reconciled with R-08; N-66 is a deliberate but unapproved departure from the documented status matrix; and N-73 claims checks the migration does not fully implement. The FIXED-definition limitation and LOCK_STAGE_PASSED deferral are explicitly listed as gaps. The report does not map each S1 T1 row to its positive and negative test, and that mapping could not be independently checked without the S1 row text.

## Items the reviewer could not verify

- The repository tree does not contain the cited S1 Rev 0.2 source document or its T1-14…T1-27 row text. I used the task packet, the in-repository DCP-001, and available architecture source text; I cannot certify row-by-row S1 conformance.
- The independent Claude pre-review step 6a has not run, as RESULT_r1 states.
- I did not execute the tests locally or inspect a PostgreSQL test database; CI is the verification evidence for this review.

## Decisions the reviewer believes need the owner

- Resolve the explicit R-08 versus N-62 envelope-registration conflict.
- Decide whether N-66’s S1 status deferral is approved, or require the cited status matrix to be implemented.
- Review/approve the remaining NEW items N-60…N-74 under the task workflow; in particular, do not treat N-62, N-66 or N-73 as accepted merely because they are recorded in RESULT_r1.
