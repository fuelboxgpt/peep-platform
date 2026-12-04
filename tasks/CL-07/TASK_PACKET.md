# CL-07 — S0/S1 machine contracts

| Field | Value |
|---|---|
| Task | CL-07 (register item D-17: machine-readable contracts absent) |
| Branch | `task/CL-07` |
| Author | Claude |
| Reviewer | Codex (milestone review, manual) |
| Approver | Owner |
| Baseline | DCP-001 rev 0.2, approved 2026-12-05 except GC-07 |

## Objective

Write the machine contracts that S1 code (task CL-11) is built against, and test them. N.1 makes machine contracts the implementation authority, so each contract cites its source. Anything the sources do not fix is labelled NEW and stays PROPOSED until the owner approves it.

## Deliverables

| # | Item | Path | Source |
|---|---|---|---|
| 1 | Common types: UUID, entity kinds, typed references, canonical path, quantity, error object | `contracts/schemas/common/` | S1 §6.2, §7.1; AIB §5.3; N.2 |
| 2 | Error-code catalogue (code, HTTP status, retryable flag, owner, source) | `contracts/errors/error_codes.json` | N.7; S1 §7.2 |
| 3 | Neutral expression AST (OD-01a, approved) and constraint definition | `contracts/schemas/domain/expression_ast.schema.json`, `constraint_definition.schema.json` | CP §2.6; WP4A §11.1; S1 §4.8 |
| 4 | Parameter instance, with the S1 §6.4 CHECK rules expressed in the schema | `contracts/schemas/domain/parameter_instance.schema.json` | S1 §4.5, §6.4; GB-03 |
| 5 | Lockfile (header and sections A–E) and its canonical-JSON hash | `contracts/schemas/domain/lockfile.schema.json`, `src/peep/shared/canonical.py` | S1 §4.6; GC-01 |
| 6 | Stage instance summary, plus the inv.vsi2l/3w structure oracle as golden data | `contracts/schemas/domain/stage_instance.schema.json`, `contracts/fixtures/s1_inv_vsi2l_3w_oracle.json` | S1 §4.3; GC-04, GC-05 |
| 7 | Event envelope plus three S1 events | `contracts/schemas/events/` | N.5 |
| 8 | K3 truth table as golden data for the evaluator | `contracts/fixtures/k3_truth_table.json` | S1 §4.8; D.5 |
| 9 | Typed Python ports for I-1, I-2, I-8, WP3 and I-6 (protocols only, no implementation) | `src/peep/{revision,knowledge,design_model,analysis}/ports.py` | S1 §7.2; N.4 |
| 10 | Shared value types: path parser, typed IDs, canonical JSON | `src/peep/shared/` | AIB §5.3; S1 §7.1, §4.6 |
| 11 | Tests: schema validity, valid and invalid examples, path corpus, canonical-hash vectors, consistency between the error catalogue and the ports | `tests/contracts/` | — |

## Out of scope

- The external REST API (OpenAPI). S1 has no UI; it is deferred to CL-07b.
- The `dcl.2w` oracle (GC-07 is not approved).
- Evaluator implementation (OD-01b, gate GD).
- Database migrations (CL-11).

## Acceptance

- Every schema is valid JSON Schema 2020-12, and every cross-file `$ref` resolves.
- Every schema has at least one valid and one invalid example, and the tests check both.
- Every error code named in a port docstring exists in the catalogue.
- `pytest -q` and `ruff check src tests` pass.
- Every NEW item is listed in `RESULT_r1.md`.
