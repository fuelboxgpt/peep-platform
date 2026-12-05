# CL-11d — Parameters and operating contexts (WP3)

| Field | Value |
|---|---|
| Task | CL-11 part d |
| Branch | `task/CL-11d` from `main` at `8795b1d` (CL-11b and CL-11c merged) |
| Author / pre-reviewer / reviewer / approver | Claude / independent Claude agent (6a, when the usage limit allows) / Codex / Owner |
| Baseline | Migrations 0001–0003; contracts CL-07 (`parameter_instance.schema.json`, I-3 `ParameterService`); DCP-001 GB-01…GB-04 (APPROVED); N-01…N-59 |
| Rest of CL-11 | 11e: revision lifecycle, copy, freeze evaluation, TR-5, lockfile verification |

## Objective

Bind the S1 parameter set (S1 §4.5) to design objects, ports and nets of a structure, under typed operating contexts (DESIGN_WIDE and the ENV-INV-001 points OP-001…OP-010), with the five value attributes and the rules of Rev 1.1 §8.3. AI actors can only propose values; a human adopts them.

## Requirement checklist

| Req | Rule | Source |
|---|---|---|
| R-01 | Parameter definitions are published knowledge: a PARAMETER package (`params.core`) projects into `wp3.parameter_definition_version`: key, bindable kind, the element kinds it applies to, quantity identity, canonical unit, value form, enum values, allowed context types, default behaviour and configurability. Immutable, SYSTEM or tenant scope, sealed to the publishing transaction | S1 §5.2 step 1, §6.4 (FK to definition version); Rev 1.1 §17.3; WP4A §8.5 |
| R-02 | `wp3.operating_context` and envelope (S1 §6.4 DDL plus tenancy): context types; DESIGN_WIDE as an explicit context row (GB-03); ENV-INV-001 with OP-001…OP-010, key `ENV-INV-001/OP-nnn`, legacy key `OP-nnn`; undefined variables UNKNOWN; revision-scoped; context variables must be operating variables (CONTEXT_VARIABLE_NOT_OPERATING) | S1 §4.5, §6.4; GB-03; N-12 |
| R-03 | `wp3.parameter_instance` per S1 §6.4 DDL plus tenancy: identity `uq_param_key` (revision, bindable, definition version, context); typed bindable and context FKs to the registry; the single-row CHECKs (UNKNOWN has no value and a reason; DERIVED/MEASURED are NOT_SETTABLE; FIXED needs a level; ADOPTED_PROPOSAL needs its source) | S1 §6.4; Rev 1.1 ID-5, §8.3 |
| R-04 | `set_parameter`: bindable kind and element kind must match the definition (BINDABLE_TYPE_MISMATCH; a terminal is not bindable); value form and enum values match; unit dimension checked with Pint, never auto-cast (UNIT_DIMENSION_MISMATCH, GB-01); SPECIFIED INPUT needs a source reference; a value on a NOT_SETTABLE parameter needs an override reason (CONFIGURABILITY_VIOLATION); context type allowed by the definition; legacy keys are not identities (LEGACY_KEY_NOT_IDENTITY) | S1 §4.5; Rev 1.1 §8.3; N-13; GB-01 |
| R-05 | DUPLICATE_QUANTITY_BINDING: the same quantity identity at an overlapping electrical location (a port and a net of its terminals) under another bindable kind in the same context is rejected; checked under an advisory transaction lock on (revision, context, quantity identity) | S1 §4.5, §6.4; N-05 |
| R-06 | Reads return UNKNOWN as UNKNOWN (never 0); values of different bindables, contexts and revisions are independent | S1 P-06…P-10 |
| R-07 | AI: `peep_ai` cannot write `parameter_instance` (grants); an AI actor gets STATUS_NOT_PERMITTED from `set_parameter` and `adopt`; `propose` stores a proposal record; a human `adopt`s it; SPECIFIED adoption without backing is STATUS_NOT_PERMITTED; ASSUMED adoption sets provenance ADOPTED_PROPOSAL, `adopted_from`, `adopting_actor_id` | N-01; S1 T1-26 |
| R-08 | Every context, envelope, parameter instance and proposal is registered; CONTENT rows change only in DRAFT (TR-3); RLS; only `peep_wp3` writes WP3 tables (proposals: `peep_ai` too) | S1 §6.2–6.3 |
| R-09 | GB-01 performance check: unit checking and conversion of a batch of 1,000 values ≤ 500 ms | DCP-001 GB-01 |
| R-10 | The S1 parameter set of §4.5 can be bound on the F-S1 structure, with the stated contexts, behaviours and statuses | S1 §4.5, step 7; T1-15…T1-27 |

## Scope boundary

| In | Out (later task) |
|---|---|
| Migration 0004 (WP3 schema), PARAMETER package format and loader projection, `params.core` fixture | Lock stages and LOCK_STAGE_PASSED (S2, N-14) |
| `ParameterServiceImpl`: set/get, contexts, envelopes, propose, adopt | Derivation runs and DERIVED values (S2) |
| Pint unit checks | Moving net-bound values when nets unify (needs a policy; reported as a gap if not covered) |

## Acceptance

Every requirement maps to an implementing file and to positive and negative tests that run in CI against PostgreSQL. `pytest -q` and ruff are clean. The result report lists every gap and every NEW item.
