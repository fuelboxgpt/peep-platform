# PEEP machine contracts

Rev 3.0 N.1: the machine contracts here are the **implementation authority**. The architecture master is the design authority. A conflict between them is a discrepancy to record, not to resolve silently.

Status of everything here: **DRAFT 0.1.0**. Items labelled NEW are proposals by task CL-07 (see `tasks/CL-07/RESULT_r1.md`). They stay PROPOSED until the owner approves them.

| Path | Content | Source |
|---|---|---|
| `schemas/common/ids.schema.json` | UUID, entity kinds, typed references, semver, package and topology references, SHA-256, actor | S1 §6.2, §7.1 |
| `schemas/common/path.schema.json` | Canonical element path (pattern shared with `src/peep/shared/paths.py`) | AIB §5.3 |
| `schemas/common/quantity.schema.json` | `{value, unit}` | N.2 |
| `schemas/common/error.schema.json` | Port error `{code, message, element_path?, details}` | S1 §7.1 |
| `errors/error_codes.json` | Error-code catalogue: surface, HTTP status, retryable flag, severity, user-message template, owner, source | N.7, S1 §7.2 |
| `schemas/domain/expression_ast.schema.json` | Neutral expression AST (OD-01a, APPROVED); selector `role` may be a role-union list (S2-EVAL, GD-01 decision 3) | CP §2.6, S1 §4.8 |
| `schemas/domain/method_package.schema.json` | METHOD package: method manifests (D.3.1 subset), fidelity L0–L6 (DR-015), golden vectors, kernel entry + source hash (S2-METH, DR-055) | Part D D.3; G-04 |
| `schemas/domain/evaluation_result.schema.json` | I-6 evaluation result and constraint check result, incl. `governing_context` and margins (S2-EVAL, DR-053) | S1 §4.8; RC-072 |
| `schemas/domain/constraint_definition.schema.json` | Constraint definition | WP4A §11.1 |
| `schemas/domain/parameter_instance.schema.json` | Parameter instance with the S1 single-row CHECK rules | S1 §4.5, §6.4, GB-03 |
| `schemas/domain/lockfile.schema.json` | Lockfile header and sections A–E | S1 §4.6, GC-01 |
| `schemas/domain/stage_instance.schema.json` | Result summary of `instantiate` | S1 §7.2 |
| `schemas/domain/block_manifest`, `applicability_result`, `reuse_recommendation` | Reuse library (CL-01) | Part U |
| `schemas/events/` | Event envelope; StructureChanged.v1, ParameterValuesChanged.v1, RevisionFrozen.v1 | N.5 |
| `fixtures/jcs_number_vectors.json` | 338 canonical-number vectors generated with Node.js (RFC 8785 / ECMAScript) | RFC 8785 |
| `fixtures/k3_truth_table.json` | Golden K3 + ERROR truth table and result mapping | S1 §4.8, D.5 |
| `fixtures/s1_inv_vsi2l_3w_oracle.json` | Golden structure oracle for `inv.vsi2l/3w` | S1 §4.3, GC-04, GC-05 |
| `fixtures/examples/<schema>/{valid,invalid}/` | One or more examples per schema; every invalid example has a `.why.txt` | — |

**Python side.**
- Typed ports (protocols) are in `src/peep/{knowledge,revision,design_model,analysis}/ports.py`.
- Shared value types (path parser, typed IDs, canonical JSON, port error, actor, call context) are in `src/peep/shared/`.
- Every port operation takes a `CallContext`: actor, correlation, causation, deadline and cancellation (N.4). Each operation declares a default `Timeout:`.

**Tests.** `tests/contracts/` checks:
- that every schema is valid JSON Schema 2020-12;
- that every `$ref` resolves;
- that each example passes or fails as labelled;
- the path corpus and the canonical-hash vectors;
- that every error code a port declares exists in the catalogue;
- the internal consistency of the oracle.

**Not here yet.** The external REST API (OpenAPI) is CL-07b; S1 has no UI. The `dcl.2w` oracle waits on GC-07 (not approved).
