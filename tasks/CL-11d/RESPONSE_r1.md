# CL-11d — Response to Codex review r1

| Field | Value |
|---|---|
| Review answered | `REVIEW_codex_r1.md` (commit `7e1beb5`, reviewed `5775c01`, outcome REWORK_REQUIRED) |
| Sweep | Searched for every instance of each defect class (listed per finding) |

| Finding | Response | Fix | Sweep | Tests |
|---|---|---|---|---|
| CX-CL-11d-D-001 (CRITICAL) | **Agreed.** R-08 says every envelope is registered; N-62 contradicted it | New CONTENT kind `OPERATING_ENVELOPE` (WP3): `kind` column, registry foreign key, TR-2 delete trigger; `create_envelope` registers the envelope. Added to `EntityKind`, `KIND_INFO` and `ids.schema.json`. N-62 is revised (registered; still no S1 kind name in the source, so the kind name is NEW, N-62) | Every other WP3 table with its own id is registered (contexts, instances, proposals). The CL-11e copy no longer treats envelopes as registry-less | `test_d001_envelopes_are_registered` |
| CX-CL-11d-D-002 (CRITICAL) | **Agreed.** STRUCTURED and ARTIFACT had no column check, and no form excluded the other columns | `wp3.value_columns_match(form, …)` and constraint `param_value_columns_match_form`: only the form's own columns may hold a value; CHECKs that non-UNKNOWN STRUCTURED has `structured` and ARTIFACT has `artifact_ref`. Same rules in `parameter_instance.schema.json` (two new invalid examples) | The proposal table had the same gap: it now has the same exclusivity constraint and complete-payload CHECKs (see D-005) | `test_d002_database_checks_every_value_form` (4 cases, direct SQL); contract examples `structured_wrong_column`, `scalar_with_enum` |
| CX-CL-11d-D-003 (MAJOR) | **Agreed.** A definition could be published with a form no caller can set | STRUCTURED and ARTIFACT are refused at publication ("not supported in S1", N-86) and by the service (VALUE_FORM_MISMATCH). They need the artefact store of E.7; S1 needs neither. The contract schemas keep the six forms for later | `params.core` uses only the four supported forms | `test_d003_unsupported_value_forms_are_refused_at_publication` (2 cases) |
| CX-CL-11d-D-004 (MAJOR) | **Agreed** that the E.8 matrix was enforced only in part. The refusal of CALCULATED, SIMULATED, MEASURED and VERIFIED stays, as an owner decision (N-66): those statuses need run or evidence records that do not exist in S1 | The full E.8 matrix is enforced: behaviour → configurability at publication and on every write (CONFIGURABILITY_VIOLATION); behaviour → status on every write (STATUS_NOT_PERMITTED), so CONSTRAINT UNKNOWN and DESIGN_VARIABLE VERIFIED are refused. The run/evidence refusal is applied after the matrix and says so | The adopt path writes through the same `_write`, so it is covered | `test_d004_definition_configurability_matrix`, `test_d004_instance_attribute_matrix` (2 cases), `test_d004_design_variable_may_be_specified` |
| CX-CL-11d-D-005 (MAJOR) | **Agreed** | `propose` requires the complete payload of its form and no stray fields; an interval needs lo ≤ hi. Database CHECKs on `wp3.parameter_proposal` say the same | Writes use the same check (`complete=True` unless UNKNOWN) | `test_d005_malformed_proposals_are_refused` (3 cases) |
| CX-CL-11d-D-006 (MINOR) | **Agreed** | — | — | `test_d006_values_in_two_revisions_are_independent`: same bindable path, definition and context in two revisions; different values; a rewrite in one leaves the other unchanged |
| Owner decisions | N-62 (revised), N-66, N-73 (revised), N-86, N-87 go on the decision card with N-60…N-74 | — | — | — |

Local result: `pytest -q` 611 passed (PostgreSQL 16); ruff clean.
