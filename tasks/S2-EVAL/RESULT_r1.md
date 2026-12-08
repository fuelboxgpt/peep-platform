# S2-EVAL — result report r1

| Field | Value |
|---|---|
| Task | S2-EVAL production evaluator (`TASK_PACKET.md` rev 0.2, APPROVED; DR-053) |
| Branch | `task/S2-EVAL` |
| Tests | `pytest -q` with DB: 1941 passed, 267 skipped (optional GD-01 engine-B spike); ruff clean |
| Status | Ready for independent review |

## 1. What was built

| Part | Where |
|---|---|
| Value model and semantics (from `spikes/gd01/common/semantics.py`) | `src/peep/analysis/evaluator/values.py` |
| Type and dimension pre-pass (from `spikes/gd01/common/typecheck.py`) | `src/peep/analysis/evaluator/typecheck.py` |
| Engine: AST compiled once to closures; total `evaluate`; `EVALUATOR_VERSION` | `src/peep/analysis/evaluator/engine.py` |
| Constraint layer: S1 §4.8 result mapping, margins, governing context, scope expansion | `src/peep/analysis/evaluator/constraint.py` |
| I-6 port: `Evaluation.governing_context` | `src/peep/analysis/ports.py` |
| Result contract (evaluation and constraint result) | `contracts/schemas/domain/evaluation_result.schema.json` (NEW) |
| Role-union selector in the AST schema | `contracts/schemas/domain/expression_ast.schema.json` (`filter.role`: string or list of distinct strings) |
| Error codes `EXPR_ARITHMETIC_ERROR`, `OUT_OF_MODEL_RANGE` | `contracts/errors/error_codes.json` (catalogue 0.3.7-draft) |
| Tests (351) | `tests/analysis/evaluator/` (standalone corpus loader; no spike imports) |
| Speed report | `tools/evaluator/speed.py`; result `SPEED_r1.json` |
| Records | DR-053; register rows DR-053, RC-070 (note), RC-072 (resolved); OI-062 (passkey item renumbered from the duplicate OI-061) |

## 2. Acceptance

| # | Criterion | Result |
|---|---|---|
| 1 | GD-01 corpus (245 cases, 94 CP §2.6 vectors) through the production evaluator; K3 table 100 %; identical results on every run | Met: 245/245; K3 binary × 3 ops and NOT; identical across repeat, prepared bindings and two hash seeds |
| 2 | Fuzz 10,000 ASTs: no escape; no file/network access; limits with codes | Met: 10,000 ASTs (seed 20261208), every ERROR code catalogued, no "internal fault" in any trace; audit hook sees no file, network, subprocess or import event; TC-12-V4 → EXPR_RESOURCE_LIMIT within 1.5 s; depth 32 / 2,000 nodes |
| 3 | TC-01…TC-05 pass; TC-04 on clamps via role-union | Met: corpus TC vectors; TC-04 (WP4A form) checked by `check_scope` for all switches and clamp paths of the NPC fixture, a weak clamp fails alone |
| 4 | Governing context in `contracts/` and `ports.py` with a test; codes in the catalogue; NEW items listed | Met (§4 lists the NEW items) |
| 5 | Speed on the 13 GD-01 expressions | Reported: median **111,615 checks/s** with bindings prepared once per run; 64,476/s with a fresh raw mapping per call (spike engine A: ~40,000/s on the same machine). Target 100,000/s (not a gate) |
| 6 | Suite, ruff, CI; independent review | Suite and ruff green locally; CI and review follow |

## 3. Conventions applied (DR-053)

GD01-N-01…N-14 as approved. Notable: empty aggregation → ERROR (N-09); type-check failure → REJECTED before evaluation
(N-06); `k_mod(SPWM_3H)` = 1/√2 (N-10); clock read every 256 steps, depth 32, 2,000 nodes (N-12); margins GE lhs − rhs,
LE rhs − lhs, relative margin for `margin_definition.form = RELATIVE_TO_LIMIT` (margin ÷ |rhs|, not reported when
rhs = 0), none for set rules (N-05, DR-053 item 4); TC-03/TC-04 tested in the WP4A form (N-14, margins = GD-01 margin
× k_v).

## 4. NEW items needing an owner answer

| ID | What | Proposal |
|---|---|---|
| S2E-N-01 | A rule with two envelope aggregations (e.g. `min_over(...) ≥ max_over(...)`) has two candidate governing contexts; the field holds one | The first aggregation in evaluation order (left to right); every aggregation's governing context is in the trace |
| S2E-N-02 | Arithmetic overflow (a non-finite result, e.g. 1e200 × 1e200) | `EXPR_ARITHMETIC_ERROR`, the same family as division by zero (the spike gave the generic type error) |
| S2E-N-03 | `evaluate(..., context_key)` with a key that is not among the bound contexts | ERROR `EXPR_TYPE_ERROR` ("context … is not bound") instead of silently reading design-wide values; the spike ignored `context_key` |
| S2E-N-04 | **The WP4A form changes one state.** TC-03-V4 reaches ERROR through k_v = 0, i.e. a division by zero in the GD-01 form. In the WP4A form k_v multiplies, so k_v = 0 gives FAIL (no allowed device voltage), not ERROR. The GD-01 round-2 note "states are unchanged" holds for every other vector | Accept FAIL for k_v = 0 in the WP4A form; an out-of-range k_v is for parameter validation (`PARAM_RANGE_VIOLATION`) upstream; V4 in the WP4A form uses an upstream status on k_v (tested) |
| S2E-N-05 | Scope expansion (`check_scope`): selector UNKNOWN → one UNKNOWN result; selector ERROR → one ERROR result; empty selection → no results; a bind of `self` reads the scope object's path (`__self__`) | As stated; S2-RUN decides how "no results" is shown |
| S2E-N-06 | Comparators EXISTS and COUNT_EQ have no defined semantics in the sources available to S2-EVAL; METHOD belongs to S2-METH | REJECTED with a stated reason, not guessed; defined when a task needs them |

## 5. Discrepancies and follow-ups (recorded, not resolved here)

- **Lockfile section E.** DR-050 says section E pins the evaluator version; the lockfile code and M_data say section E
  exists only once OD-06 is approved (RC-008, planned S5). S2-EVAL provides `EVALUATOR_VERSION = "1.0.0"`, which E will
  pin; section E itself is not built. Packet scope row "Lockfile section E" is therefore narrowed to the version constant.
- **Evaluator v0 stays** for S1 structure instantiation (`design_model/structure.py`), which uses v0's own UNKNOWN
  convention and helpers (`binding_key`, `params_of`). Moving it to the production evaluator is a follow-up
  (PR-S2EVAL-001), best done with S2-METH, which touches applicability anyway.
- **Packet wording.** Rev 0.1 named a result state UNDETERMINED; S1 §4.8 and the corpus call it UNKNOWN. Corrected in
  rev 0.2 (no behaviour change).
- `safe_sign` of `margin_definition` is carried in the rule but not interpreted (the sources fix the margin by the
  comparator, GD01-N-05).
