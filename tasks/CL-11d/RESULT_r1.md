# CL-11d — Result r1

| Field | Value |
|---|---|
| Branch | `task/CL-11d` from `main` (`8795b1d`) |
| Tests (local, PostgreSQL 16) | `pytest -q`: 594 passed. New: 29 in `tests/db/test_parameters.py`, 4 schema examples |
| Lint | `ruff check src tests migrations`: clean |
| Step 6a (independent pre-review) | Not run: usage limit until Mon 7 Dec 2026, 20:30 IST |

## Deliverables

| File | Content |
|---|---|
| `migrations/sql/0004_wp3_parameters.sql`, `migrations/versions/0004_wp3_parameters.py` | Schema `wp3`: `parameter_definition_version`, `operating_variable` (knowledge, sealed to the publishing transaction), `operating_envelope`, `operating_context`, `parameter_instance` (S1 §6.4 DDL plus tenancy), `parameter_proposal`; kinds OPERATING_CONTEXT, PARAMETER_INSTANCE, PARAMETER_PROPOSAL; TR-1/2/3/6, RLS, grants (no WP3 writes for `peep_ai`) |
| `contracts/schemas/domain/parameter_package.schema.json` (+ examples) | PARAMETER package format |
| `src/peep/knowledge/loader.py` | Selects the schema by package type; PARAMETER packages project through WP3 as `peep_wp3` |
| `src/peep/parameters/definitions.py`, `units.py`, `service.py` | Definition validation and projection; Pint units (GB-01); `ParameterServiceImpl` (contexts, envelopes, set/get, propose, adopt) and `move_net_parameters` (GC-03) |
| `src/peep/design_model/structure.py` | `bind_ports` moves net-bound values through WP3's port (GC-03) |
| `packages/fixtures/params.core@1.0.0.json` | The S1 definition set (§4.5) |
| `contracts/errors/error_codes.json` | 0.3.3-draft: CONTEXT_TYPE_NOT_ALLOWED, VALUE_FORM_MISMATCH, DEFINITION_NOT_FOUND, PROPOSAL_NOT_FOUND |
| `pyproject.toml` | `pint>=0.24` (GB-01) |

## Requirement checklist

| Req | Implementation | Tests | Status |
|---|---|---|---|
| R-01 | PARAMETER package, schema, semantic checks, projection, seal | `test_r01_params_core_projects_definitions_and_variables`, `test_r01_semantic_validation` (4 cases), `test_r01_definitions_are_sealed_and_typed` | Met |
| R-02 | `create_context`, `create_envelope`, DESIGN_WIDE row (GB-03), operating variables | `test_r02_env_inv_001_and_design_wide` (11 contexts, keys, legacy keys, UNKNOWN variables, one DESIGN_WIDE), `test_r02_context_variables_must_be_operating` | Met |
| R-03 | `wp3.parameter_instance` with `uq_param_key`, typed FKs, S1 CHECKs | `test_r10_p08_two_points_and_duplicate_key` (uq_param_key), `test_r04_p10_…` (CHECKs), `test_r03_t1_21_t1_22_t1_23_typed_references` | Met |
| R-04 | `_check_target`, `_check_value`, attribute rules in `_write` | `test_r04_p09_unit_dimension`, `…p10_unknown_rules…`, `…bindable_type_and_element_kind` (terminal, wrong kind, wrong object type), `…context_type_value_form_legacy_key`, `…specified_input_needs_a_source`, `…n13_derived_value_needs_an_override` | Met |
| R-05 | Advisory lock and location overlap in `_write` | `test_r05_n05_duplicate_quantity_at_an_overlapping_location`, `test_r05_n05_after_binding_through_the_unified_net` | Met |
| R-06 | `get_parameter` returns `value=None` for UNKNOWN | `test_r10_s1_parameter_set_binds` (P-06, P-07, P-10) | Met |
| R-07 | AI refused by the service and by grants; proposals are RECORD rows; `adopt` | `test_r07_ai_cannot_write_values`, `test_r07_t1_26_propose_and_adopt`, `test_r07_proposals_are_records` | Met |
| R-08 | Registry, TR-3, RLS, grants | `test_r08_t1_14_wp3_cannot_register_wp4a_kinds`, `test_r08_frozen_revision_refuses_values`, `test_r08_other_tenant_sees_nothing`; registry count in `test_r10_s1_…` | Met |
| R-09 | Pint at the boundary | `test_r09_gb01_one_thousand_values_within_500_ms` (1,000 dimension checks plus SI conversions) | Met on this machine; the timing is environment-dependent |
| R-10 | — | `test_r10_s1_parameter_set_binds` binds every §4.5 row (20 instances) | Met |
| GC-03 (approved, now implementable) | `move_net_parameters` called by `bind_ports` | `test_gc03_net_bound_value_moves_to_the_unified_net`, `…same_value_on_both_nets_refuses_the_binding`, `…port_and_net_quantity_meeting_at_the_merged_net_refuses_the_binding` | Met. This closes the CL-11c gap "net-bound parameters moved on unification" |

## Gaps (not claimed)

| Gap | Where it goes |
|---|---|
| LOCK_STAGE_PASSED (lock stages are stored but not enforced) | S2 (N-14) |
| DERIVED values from calculation runs; statuses CALCULATED/SIMULATED/MEASURED/VERIFIED | S2 |
| WP3-owned configuration record (GB-04 makes the configuration WP3's; CL-11c stores it on the stage root) | CL-11e or by owner decision |
| FIXED parameters (definitions cannot declare a fixed level yet; refused at publication) | When a FIXED parameter is needed |
| Deadline and cancellation are checked at the start of each call only | Unchanged from CL-11c |

## NEW items for the owner

| ID | Item |
|---|---|
| N-60 | PARAMETER package format (`parameter_package.schema.json`). Definitions come only from PARAMETER packages such as `params.core`; the `parameters` lists inside topology object types stay descriptive content |
| N-61 | A definition reference is `key` or `key@version`: own tenant before SYSTEM, then the highest version. The PARAMETER package is pinned in lockfile section A at the first write |
| N-62 | (Revised in r2 after CX-CL-11d-D-001.) Envelopes are registered CONTENT rows of the NEW kind OPERATING_ENVELOPE (WP3). Context key `ENV-INV-001/OP-005`; the legacy key `OP-005` is unique per revision and never an identity |
| N-63 | Operating variables are declared in the PARAMETER package; a context may carry only those; a variable without a value is stored as "UNKNOWN" |
| N-64 | An instance's behaviour must equal its definition's behaviour, and a NOT_SETTABLE definition makes the instance NOT_SETTABLE (CONFIGURABILITY_VIOLATION) |
| N-65 | Additions to the I-3 signatures (keyword-only): `set_parameter(…, override_reason=)`, `adopt(…, source_ref=)`, `propose(…, context=)` (default DESIGN_WIDE); `get_parameter` added |
| N-66 | CALCULATED, SIMULATED, MEASURED and VERIFIED are refused in S1 (STATUS_NOT_PERMITTED): they need run or evidence records |
| N-67 | "Overlapping location" for DUPLICATE_QUANTITY_BINDING: a port overlaps the nets of its member terminals, an object the nets of its own terminals; only across bindable kinds |
| N-68 | Proposals are RECORD rows owned by WP3, written through WP3's port for any actor; `peep_ai` has no write grant on WP3 tables (N-01 enforced by grants) |
| N-69 | A proposal is adopted only as ASSUMED, or as SPECIFIED with a source reference; adopting a NOT_SETTABLE value records the override reason "adopted proposal: <rationale>" |
| N-70 | Catalogue codes CONTEXT_TYPE_NOT_ALLOWED, VALUE_FORM_MISMATCH, DEFINITION_NOT_FOUND, PROPOSAL_NOT_FOUND |
| N-71 | `params.core` content (units, quantity identities, applies_to lists, default attributes, variable names) is FIXTURE where the sources are silent; `net.dc_rail.v_dc` and `test.ac_3ph.i_out` are FIXTURE test definitions |
| N-72 | Values are stored in the unit given (no conversion); `units.to_si` gives kernels the SI magnitude |
| N-73 | (Revised in r2 after CX-CL-11d-D-002.) CHECKs beyond the S1 DDL: a non-UNKNOWN value has a value; each of the six value forms has its column; only the form's own columns hold a value; an interval has lo ≤ hi; proposals carry a complete value |
| N-74 | GC-03 collision rules at binding: the same definition and context on both nets, or a net value meeting a port value of the same quantity at the merged net, refuses the binding with DUPLICATE_QUANTITY_BINDING |
| N-86 | (r2, CX-CL-11d-D-003) STRUCTURED and ARTIFACT value forms are refused at publication and by the service in S1; they need the artefact store (E.7) |
| N-87 | (r2, CX-CL-11d-D-004) The E.8 attribute relationship matrix (behaviour → configurability, behaviour → status) is enforced at publication and on every write; N-66 still refuses the statuses that need run or evidence records |
