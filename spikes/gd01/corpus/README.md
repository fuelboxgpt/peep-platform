# GD-01 comparison corpus (OD-01c)

Status: **corpus committed before any candidate code** (packet AC 4). The expected results are fixed by
`SHA256SUMS`. Changing an expected result after a candidate has run needs a recorded finding (S1 Rev 0.2 §4.8
"Oracle independence": "later changes need a recorded review").

- `build_corpus.py` is both the corpus and the oracle. Regenerate with `python3 spikes/gd01/corpus/build_corpus.py`.
  The test `tests/spikes/gd01/test_gd01_corpus.py` checks that the regeneration is byte-identical.
- `cases/*.json`: one file per group. `fixtures.json`: the in-memory FIXTURE design models (owner answer Q4).

## Sources

All sources are in `fuelboxgpt/engineering-workflow-orchestrator`, `projects/PEEP/source/baseline/`. They are read
only and are **not** committed here.

| Short | Document | Sections used |
|---|---|---|
| S1 | PEEP — S1 Implementation Readiness and Execution Specification, Rev 0.2 | §4.8 pp. 53–54 (truth table, quantifiers and aggregation, intervals, result mapping, margin, vector amendments, tolerance, oracle independence, fixture packaging) |
| CP | PEEP Rev 1.1 — Architecture Decision Closure Pack | §2.3–2.5 (options; plain CEL rejected), §2.6 pp. 6–8 (fixed function list, fixtures, vectors V1–V6 per TC, interlock vectors, gates G1–G7), §2.9 p. 9 (OD01-P1…P3, N1…N5) |
| WP4A | PEEP WP4A — Topology Knowledge Structure Specification | §11.1, §11.4 p. 46 (TC-01…TC-12), §11.5, §12.2–12.3 pp. 48–49 (interlocks, gate patterns) |
| AIB | PEEP Architecture Integration Baseline — Revision 1.1 | §12.3 p. 37 (result states; OUT_OF_MODEL_RANGE contributes ERROR), §12.5 pp. 38–39 |
| Rev 3.0 | `docs/architecture/src/F_topology.md` F.8 | exact k_mod (RC-031, PROPOSED) |

## Source map: rule → cases

| Rule (source) | Cases | Label |
|---|---|---|
| Truth table NOT/AND/OR/IMPLIES with T, F, U, E; "E absorbs" (S1 p. 53) | `K3-NOT-*` (4), `K3-BIN-*` (48). The test checks equality with `contracts/fixtures/k3_truth_table.json` | SRC |
| n-ary and/or, comparisons with U/E | `K3-NARY-*`, `K3-CMP-*` | DERIVED |
| forall = AND fold, exists = OR fold; empty known set → T / F; undetermined membership → U (TC-06 V3); count over an undefined role → E (TC-06 V4) (S1 p. 53) | `QF-*` | SRC / DERIVED (folds) |
| max_over/min_over: any E → E, else any U → U; governing context = arg-max/arg-min; ties by canonical context key (S1 p. 53) | `AG-*` | SRC + FIXTURE |
| Interval: unknown endpoint → U; lo > hi → E (S1 p. 53) | `IV-*` | SRC + FIXTURE |
| Result mapping: applicability F → NOT_APPLICABLE; U → on_unknown (ACTIVATE evaluates, otherwise UNKNOWN); T/F/U/E → PASS/FAIL/UNKNOWN/ERROR; margin = slack in the declared unit; margin 0 is PASS "added as a V1 variant" (S1 pp. 53–54) | `RM-*`, every `TC-*` V1/V2/V3/V4/V5, `TC-03-V1b`, `TC-10-V3` | SRC |
| Vector amendments: TC-12 V4 = CPU-time limit → ERROR EXPR_RESOURCE_LIMIT; V7 unit conversion for TC-01, 02, 03, 04, 05, 08, 11, 12 in kV, mA, µs, kHz; TC-11 affine case; 94 vectors in total; G1 counts 12 TCs + 5 interlocks (S1 p. 54) | `TC-12-V4`, `TC-*-V7` (8), `UN-affine-*` | SRC / FIXTURE |
| Vectors per TC: V1 PASS, V2 FAIL with margin, V3 UNKNOWN, V4 ERROR, V5 NOT_APPLICABLE, V6 dimension mutant rejected at type-check; triggers per TC as in the CP §2.6 table (CP pp. 6–8) | `TC-01-V1` … `TC-12-V6` (72) | FIXTURE (numbers), SRC (expected state) |
| Interlock vectors: 4 half-bridge gate combinations, 10 NPC patterns (6 valid or transitional, 4 prohibited) (CP p. 7; WP4A §12.2–12.3) | `IL-HB-*`, `IL-NPC-*` | SRC; the 4 prohibited NPC patterns set the table's "—" gates to one concrete value (DERIVED) |
| OD01-N1 dimension error A vs V at type-check; N2 unknown function; N3 CPU limit; N4 Kleene AND/OR; N5 upstream SOLVER_NOT_CONVERGED → ERROR (CP p. 9) | `TC-N1-*`, `TC-N2-*`, `ER-N2-*`, `TC-12-V4`, `ER-N4-*`, `ER-N5-*` | SRC |
| OD01-P3: TC-03 over 1,000 contexts reports the governing context (CP p. 9) | `TC-03-P3` | FIXTURE |
| ERROR for MODEL_NOT_APPLICABLE / OUT_OF_MODEL_RANGE contributors, run-time type and dimension faults, division by zero (AIB §12.3, §12.5 (5); CP V4) | `ER-*` | SRC |
| UNKNOWN never defaulted (AIB §12.3; WP4A §16.5) | `UK-*` | SRC |
| V7 conversion, affine temperature (S1 p. 54; D.4) | `UN-*` | FIXTURE |
| Structural functions from the CP §2.6 fixed list on the FIXTURE model (owner Q4) | `ST-*` | FIXTURE |
| Safety: depth/size limits, injection, unknown call (CP §2.6 G6; S.4 MM-06.05 row 18) | `SB-*` | DERIVED |

## Evaluation conventions shared by both candidates (NEW, PROPOSED)

The schema fixes node shapes but not every evaluation detail. Both candidates implement these conventions. They are
listed in RESULT_r1.md as NEW items.

- **Bindings.** For a `param` node with a string `bind`, the key is `"<param>@<bind>"` (as in evaluator v0). For a
  `bind` that is a lambda variable `{"var": v}`, the key is `"<param>@<object path bound to v>"`. Reserved keys are
  `__structure__` (the FIXTURE model), `__contexts__` (context key → bindings of that context) and `__scope__` (path
  of the scope element). Inside a `max_over`/`min_over` over contexts, each context's bindings overlay the base
  bindings.
- **Binding values.** These forms are accepted:
  - a number (dimensionless), a boolean, or an enum string;
  - a list of enum strings (an enum set);
  - `{"qty": {"value", "unit"}}`;
  - `{"interval": {"lo", "hi"}}`;
  - `{"unknown": true}`, or no key at all, for UNKNOWN;
  - `{"status": S}` for an upstream result. It gives ERROR with code S when S is a catalogue code (SOLVER_NOT_CONVERGED, MODEL_NOT_APPLICABLE). OUT_OF_MODEL_RANGE and ERROR are accepted as statuses too.
- **Structural functions.**
  - `objects(filter role, within stage|parent)` and `children(filter role)` return sets of object paths. A role listed in `undetermined_roles` gives an UNKNOWN set. A role not in `defined_roles` gives ERROR.
  - `port(filter name)` and `net(filter name)` return a set with zero or one path.
  - `assigned_type()` reads `assigned_type@<scope>`.
  - `path_crosses_barrier(filter from, to)` reads `paths["<from>-><to>"]` (true / false / `INCONSISTENT` → ERROR).
- **Aggregation calls.**
  - `max_over`/`min_over` with one lambda argument run over the envelope contexts. With a set and a lambda, they run over the set.
  - `exists` with only a set is true when the set is non-empty.
- **k_mod.** SPWM = √3/(2√2); SVPWM and SPWM_3H = 1/√2 (Rev 3.0 F.8, RC-031 PROPOSED; WP4A §11.4 groups SPWM_3H with SVPWM). Any other enum gives ERROR.
- **Constraint result** (harness, shared by both candidates):
  - type-check the applicability, the comparator expression and the margin against the declared units. A rejection gives state `REJECTED` with the code; nothing is evaluated.
  - Then apply the S1 §4.8 result mapping.
  - Margin: for GE, lhs − rhs; for LE, rhs − lhs; in the declared unit.
  - Governing context: reported in the evaluation trace as `governing=<key>`. The I-6 `Evaluation` has no field for it (recorded as a discrepancy).

## Gaps: status after reading the original text

| Gap | Status |
|---|---|
| G-1 "vector amendments" undefined | **Closed**: S1 §4.8 p. 54 table (TC-12 V4, V7, G1 count, tolerance, oracle independence, fixture packaging) |
| G-2 quantifier semantics beyond four rows | **Closed** for forall/exists (AND/OR folds) and max_over/min_over (S1 p. 53). Still open: `count` with UNKNOWN or ERROR elements, and max_over/min_over over an empty envelope |
| G-3 margin for RELATIVE_TO_LIMIT and `safe_sign` | **Open**: S1 defines only "slack in the declared unit". No margin is defined for set comparators (SUBSET_OF, IN), so TC-01 V2 is checked on state only |
| G-4 affine misuse outcome | **Partly closed**: S1 p. 54 defines the two positive cases (°C vs K; difference without offset). The outcome of adding two absolute temperatures is still not stated |
| G-5 error code for arithmetic faults | **Partly closed**: CP V4 and AIB §12.5 (5) fix the state (ERROR). No catalogue code is named; both candidates use EXPR_TYPE_ERROR |
| G-6 OUT_OF_MODEL_RANGE feeding a constraint | **Closed**: AIB §12.3 p. 37, a contributing method that ended OUT_OF_MODEL_RANGE gives ERROR |
| G-7 AST sufficiency for TC-01…TC-12 | Answered by the corpus. 11 TCs and both interlock sets are expressed. **TC-04 is expressed with reduced scope**: its CP §2.6 special check "role union (switch + clamp)" cannot be written, because a scope selector `filter` takes one role string. So TC-04 is checked on CONTROLLED_SWITCH positions only, clamps are never checked, and CP G1 is not fully met for TC-04 (PR-GD01-001; owner decision 2026-12-07: role-union selector in the S2 evaluator task, with TC-04 tested on clamps too). Other deviations from the WP4A sketches are in each case's `note`. TC-02 uses the per-context output of the rated-current curve method (no curve function in the CP list). TC-10 splits IMPLIES into applicability with `on_unknown: ACTIVATE` plus a predicate. **TC-03 and TC-04 are rewritten** as `v_block_rated ≥ (stress + v_overshoot) / k_v` instead of the WP4A form `v_block_rated · k_v ≥ stress + v_overshoot`, so that the CP V4 "k_v = 0" fault becomes a division by zero. The rewrite scales the margin by 1/k_v: with k_v = 0.5, TC-03-V1 has margin 40 V where the WP4A form gives 20 V, and TC-04-V1/V2 have 200 V / −100 V where the WP4A form gives 100 V / −50 V. The PASS/FAIL state is unchanged. The margin meaning is NEW item GD01-N-14, settled with the S2 margin definitions (PR-GD01-002) |

## What this corpus does not satisfy from CP §2.6 (recorded, not hidden)

- The oracle was written by the author of the candidates, not by "a second engineer … reviewed by the power-electronics engineer" (CP §2.6). It shares no code with the candidates (checked by test).
- The fixtures are in-memory FIXTURE models, not instantiated packages. F-NPC and F-ISO packages do not exist in the repository (S1 §4.8: "NPC therefore does not enter S1").
- There are 3 named contexts per vector, not 12. The 1,000-context run is `TC-03-P3` plus the performance harness.
- The blind readability review by two power-electronics engineers (CP weighted comparison) needs people. It is not part of this task (owner answer Q3 sets the judging rule).
