# CL-07 — Result r2

| Field | Value |
|---|---|
| Outcome claimed | All six review findings fixed; ready for re-review and merge |
| Tests | `pytest -q`: 236 passed. `ruff check src tests`: clean |

## Changes since r1

- `shared/canonical.py`: ECMAScript number algorithm and I-JSON integer range. Fixture `jcs_number_vectors.json` (338 vectors from Node.js).
- `errors/error_codes.json` 0.2.0: `surface`, `severity` and `user_message` on all 51 codes. New codes DEADLINE_EXCEEDED and OPERATION_CANCELLED.
- Event envelope: actor kind is USER or SERVICE.
- `stage_instance.schema.json`: `outcome` field, with rules for UNDETERMINED versus INSTANTIATED.
- `shared/context.py`: `CallContext`. All port operations take `ctx` and declare `Timeout:`.
- README and RESULT_r1 count corrected.

## NEW items (in addition to N-01…N-12 in RESULT_r1; N-04 restated)

| ID | Item | Why |
|---|---|---|
| N-04 (restated) | HTTP mappings for the S1 codes that are request errors. Codes that appear only inside results, jobs or findings (APPLICABILITY_UNKNOWN, EXPR_RESOURCE_LIMIT, STRUCTURE_UNDETERMINED, SOLVER_NOT_CONVERGED, BLOCKED_TOOL_UNAVAILABLE) or only in-process (OPERATION_CANCELLED) have no HTTP status | N.7 gives every code an HTTP mapping; this classification states where a mapping does not apply |
| N-13 | `instantiate` returns outcome UNDETERMINED: it writes no structure and persists the findings. It does not raise | S1 §7.2 requires the finding to be persisted, while §7.1 says nothing is written on error |
| N-14 | `CallContext` semantics and the default timeout per operation (reads 5–10 s, mutations 10–30 s, instantiate/publish/copy 60 s, freeze/verify 120 s, expressions 1 s) | N.4 requires timeout, cancellation and observability per port; no source gives values |

## Self-findings

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| CL-07-005 | INFO | The timeout values are first estimates | Review against S1 measurements (CL-11) |
| CL-07-006 | INFO | The Node.js vectors fix today's ECMAScript behaviour, which is stable by specification (ECMA-262) | — |
