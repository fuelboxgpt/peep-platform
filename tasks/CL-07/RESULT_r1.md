# CL-07 — Result r1

| Field | Value |
|---|---|
| Outcome claimed | Deliverables 1–11 complete; ready for Codex milestone review and owner decision on the NEW items |
| Tests | `pytest -q`: 218 passed (66 earlier tests plus 152 contract tests). `ruff check src tests`: clean |

## Delivered

See `tasks/CL-07/TASK_PACKET.md` and `contracts/README.md`.
- 13 new schema files: 4 common, 5 domain, and 4 event files (1 envelope plus 3 events). *(Count corrected in r2, CX-CL-07-D-006; r1 said 10.)*
- An error catalogue of 49 codes.
- 2 golden fixtures and 60 examples.
- 4 port modules and 5 shared modules.

## NEW items for owner approval (not fixed by the sources)

| ID | Item | Where | Why it is needed |
|---|---|---|---|
| N-01 | Shared kernel package `peep.shared` (no tables) for value types used by every module | `src/peep/shared/` | Paths, typed IDs and canonical JSON are needed by all modules; putting them in one owner module would force cross-module imports |
| N-02 | Canonical-JSON number rules aligned with RFC 8785 (JCS); keys outside the BMP rejected | `shared/canonical.py` | S1 §4.6 says "normalised numbers" without defining them |
| N-03 | `lockfile_hash` covers the header except `lockfile_hash` and `generated_at` | `shared/canonical.py` | S1 says "all sections except the hash" and leaves the header open. Including `generated_at` would make regeneration change the hash |
| N-04 | HTTP mappings for the 27 S1 codes that N.7 does not list, plus `APPLICABILITY_UNKNOWN` | `errors/error_codes.json` (`http_mapping: NEW`) | S1 §7.2 names the codes without HTTP mappings |
| N-05 | AST node shapes: `bool`, `num`, `qty`, `enum`, `interval`, `param`/`bind`, `var`, `op`, `call`, `lambda` | `expression_ast.schema.json` | CP §2.6 fixes the function list, not the node shapes. The shapes follow the Rev 3.0 D.3.1 example |
| N-06 | `predicate` form for boolean-only constraints (structural constraints, interlocks), alongside lhs/comparator/rhs | `constraint_definition.schema.json` | WP4A §11.1 assumes a comparator; interlocks have none |
| N-07 | `value_form` enum: SCALAR, INTERVAL, BOOLEAN, ENUM, STRUCTURED, ARTIFACT | `parameter_instance.schema.json` | S1 §6.4 leaves `value_form` as free text |
| N-08 | Lockfile section C entry fields: `binding_key`, `method_package`, `resolution_mode`, `plan_hash` | `lockfile.schema.json` | S2 fills it; S1 only needs the empty list (GC-01) |
| N-09 | `StageInstance` field set | `stage_instance.schema.json`, `design_model/ports.py` | S1 §7.2 names the type only |
| N-10 | Port type name `GATE_DRIVE` for GATE_HI/GATE_LO | oracle fixture | S1 §4.3 names the members only |
| N-11 | Port and terminal names follow the slot-name rule; quoted index content may be any character except an unescaped quote or backslash | `shared/paths.py` | AIB §5.3 ABNF leaves `port-name`, `terminal-name`, `net-name` and `safe-char` undefined |
| N-12 | Actor kind `AI` | `ids.schema.json`, `shared/actors.py` | N-01 forbids AI writes to `parameter_instance`, so the kind must be visible in the contract |

## Self-findings

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| CL-07-001 | MINOR | `jsonschema` (and its `referencing` dependency) is a dev dependency only. Runtime validation in services will need it as a runtime dependency | Decide in CL-11 (PROC-2 covers dev use only) |
| CL-07-002 | MINOR | The oracle gives counts and port names, not every path. A path-level oracle would be stronger | Generate with WP4A at S1 step 4 |
| CL-07-003 | INFO | The AST schema checks shape only; type and dimension checks belong to `typecheck` (I-6) | By design |
| CL-07-004 | INFO | `M_data.md` still shows pre-tenancy keys (from CL-03-06) | CL-04b |

## Not done

- OpenAPI (CL-07b).
- The `dcl.2w` oracle (GC-07).
- Freeze-evaluation and constraint-result schemas (S2).
