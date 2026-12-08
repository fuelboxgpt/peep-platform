# S2-EVAL — result report r2 (response to REVIEW_claude_S2EVAL_r1)

| Field | Value |
|---|---|
| Review answered | `REVIEW_claude_S2EVAL_r1.md` (ACCEPT_WITH_CHANGES; 4 MAJOR, 8 MINOR, 6 NOTE) |
| Tests | `pytest -q` with DB: 1959 passed, 267 skipped (optional engine-B spike); evaluator tests 357 (r1 said 351 — it was 349; corrected, PR-S2EVAL-017); ruff clean |
| Speed | `SPEED_r2.json`: median 105,758 checks/s prepared, 60,525/s fresh (r1: 111,615 / 64,476; the extra linearity and depth bookkeeping cost ~5 %) |

## 1. Findings

| ID | Sev. | Disposition | Change |
|---|---|---|---|
| PR-S2EVAL-002 | MAJOR | **Fixed** | Margins convert as a difference (`values.to_unit(..., difference=True)`): 125 degC ≤ 150 degC → margin 25 degC (45 degF, 25 K). Logarithmic units (dB, dBm) are not linear, so no scale/offset can describe them even for plain values: `unit_info` now refuses any unit that is not linear (UnitError → `EXPR_TYPE_ERROR` at type-check and at evaluation). New item S2E-N-07. Tests: `test_margin_in_affine_units_is_a_difference`, `test_logarithmic_units_are_refused_not_converted` |
| PR-S2EVAL-003 | MAJOR | **Fixed** | Contexts, context layers, structure and barrier paths accept any `Mapping`. Test with `MappingProxyType` |
| PR-S2EVAL-004 | MAJOR | **Fixed; S2E-N-01 widened** | Only an envelope aggregation outside every lambda over objects sets `governing_context`; inside a per-object lambda each object has its own governing context, so none is "the" one: they stay in the trace, and `check_scope` reports one per scope object. Test: `test_governing_context_not_taken_from_inside_a_per_object_lambda` |
| PR-S2EVAL-005 | MAJOR | **Listed for the owner** (S2E-N-08) | Each behaviour change against the spike kept, with reason, in §2 |
| PR-S2EVAL-006 | MINOR | **Listed** (S2E-N-09) | Relative margin = margin ÷ \|rhs\| so its sign follows the margin's sign |
| PR-S2EVAL-007 | MINOR | **S2E-N-05 widened** | In a scoped rule, `port(...)`/`net(...)`/`children` read the scope object (its own ports); stage-level ports are reached by an explicit bind (`stage:DC_IN`), as TC rules already do |
| PR-S2EVAL-008 | MINOR | **Listed** (S2E-N-10) | `safe_sign` kept in the rule, not interpreted |
| PR-S2EVAL-009 | MINOR | **Fixed** | Non-string operator/function names → `EXPR_UNKNOWN_FUNCTION` as a value (engine) or PortError (type-check); `compile_ast` no longer raises |
| PR-S2EVAL-010 | MINOR | **Fixed** | Only catalogued statuses (SOLVER_NOT_CONVERGED, MODEL_NOT_APPLICABLE, OUT_OF_MODEL_RANGE) pass through; any other status → `EXPR_TYPE_ERROR`; a `code` field is no longer copied |
| PR-S2EVAL-011 | MINOR | **Fixed** | `$id` = `https://peep.local/contracts/schemas/domain/evaluation_result.schema.json`, so the repo id and example checks apply; 3 valid + 3 invalid examples; role-union valid + 2 invalid AST examples; `contracts/README.md` rows |
| PR-S2EVAL-012 | MINOR | **Fixed** | The audit hook now also covers the 10,000-AST fuzz, the TC-04 scope check and the scope edge cases (warmed up outside the hook) |
| PR-S2EVAL-013 | MINOR | **Fixed** | `test_k3_quantifier_and_result_mapping_rows_of_the_fixture` covers every quantifier and result-mapping row |
| PR-S2EVAL-014 | NOTE | Recorded | The depth limit counts JSON nesting (as evaluator v0, CL-11c), so 32 levels ≈ 16 nested operators; unchanged (GD01-N-12 as approved); stated in the S2E card |
| PR-S2EVAL-015 | NOTE | **Fixed** | An UNKNOWN evaluation carries no governing context |
| PR-S2EVAL-016 | NOTE | Recorded | `context_mode` (EACH_CONTEXT / WORST_CASE / NAMED / DESIGN_ONLY) is interpreted by S2-RUN, which calls `check_constraint` per context or once; a rule check runs up to 4 evaluations (applicability, expression, margin, limit), each with its own 1 s budget — S2-RUN's run budget caps the whole |
| PR-S2EVAL-017 | NOTE | **Fixed** | Counts corrected (357 now) |
| PR-S2EVAL-018 | NOTE | **To the owner** (S2E-N-11) | Lockfile section E scope narrowed to the version constant |
| PR-S2EVAL-019 | NOTE | Done | S2E-N-04 card shows both margins |

## 2. NEW items for the owner (card after ACCEPT)

S2E-N-01…06 as in RESULT_r1 §4, with N-01 and N-05 widened as above, plus:

| ID | What | Proposal |
|---|---|---|
| S2E-N-07 | Logarithmic units (dB, dBm) | Refused with a type error until a task needs them (a correct dB model is its own piece of work) |
| S2E-N-08 | Behaviour changes against the spike that DR-053 did not name: (a) an infinite/NaN number literal or binding → ERROR (the spike compared it and gave T/F); (b) `abs`/`min`/`max` with no arguments → type error (spike: dimension error); (c) aggregation over mixed dimensions → dimension error (spike: type error); (d) a `bind` that is neither a path string nor a variable → type error (spike: looked up a nonsense key, UNKNOWN); (e) a malformed `paths` table in the structure → `EXPR_ARITHMETIC_ERROR` (the inconsistent-structure case of DR-053 item 2); (f) trace label `governing=` → `governing_context=` / `governing_object=` | Keep all six: each turns a silent or mislabelled result into the matching catalogue code |
| S2E-N-09 | Relative margin divides by \|rhs\| (DR-053 says "÷ right side") | \|rhs\|, so a negative limit does not flip the sign: a safe result always has a positive relative margin |
| S2E-N-10 | `margin_definition.safe_sign` | Carried, not interpreted: the margin's sign is fixed by the comparator (GD01-N-05) |
| S2E-N-11 | Lockfile section E (DR-050) is gated by OD-06 (RC-008, S5) | Provide only `EVALUATOR_VERSION` now; build section E with OD-06 |

S2E-N-04 numbers: TC-03-V1 margin 40 V in the GD-01 form = 20 V in the WP4A form (k_v 0.5); TC-04-V1 200 V = 100 V;
TC-03-V4 (k_v = 0): ERROR in the GD-01 form, FAIL in the WP4A form.
