# S8-SIM — Simulation templates, scenarios, one adapter + manual import, correlation

| Field | Value |
|---|---|
| Stage / stream | S8 / D |
| Branch | `task/S8-SIM` from `dev/S8` (cut from `dev/S7`, which carries S6-INTEG) |
| Risk / build / review | high / `builder` (Opus) / `task-reviewer` (Opus) · 1.8 d |
| Reserved | ADR-120–121 · OI-286–290 · RC-245–247 · migrations 0050–0051 |
| Brief status | DRAFT — needs card D-2 (first automated adapter) |

## Goal
MOD-12 (L.1): prepare, run, normalise and evaluate simulations through a tool adapter while PEEP's data stay
tool-independent; correlation records that can raise validation-matrix rows (S8 exit: "Simulated Tj correlates with
G-08 within the matrix tolerance").

## Scope in (sources)
- MM-12.01 / MM-04.08 template registry: package type SIM_TEMPLATE (template@version, tool version range, probe map).
- MM-12.02 scenarios (`sim.scenario`); MM-12.03 parameter binder from the I-3 snapshot (snapshot hash on the run).
- Adapter per card D-2 on the S6-INTEG SDK, plus manual import (expected-file manifest, T-SIM-04).
- `sim.run` (RECORD) states incl. `BLOCKED_TOOL_UNAVAILABLE` with no partial evidence (T-SIM-01);
  `ADAPTER_CAPABILITY_MISSING` (T-SIM-02); `SIM_NOT_CONVERGED`, `RESULT_SCHEMA_INVALID`, `MODEL_NOT_APPLICABLE`.
- MM-12.04 normaliser (probe map → `sim.result_quantity` with units); MM-12.05 validator: energy balance > ε →
  `ENERGY_BALANCE_VIOLATION` (T-SIM-03); ε is a declared template value, never a silent default.
- MM-12.06 correlation (L.7): per-quantity error vs agreed tolerance, pass/fail, assumption differences; correlation
  native-method ⇄ simulation (T-SIM-05) recorded as a validation case. MM-12.07 regression: suite of
  (template@ver, scenario, revision) with baselines, rerun compares against tolerance.

## Scope out
Measurements (S8-VV); a second automated adapter; HIL.

## Files
`src/peep/simulation/**`, `src/peep/knowledge/sim_template.py`, `src/peep/integration/adapters/<tool>/**`,
`packages/simulation/*` (FIXTURE templates), routes `simulation.py`, migrations 0050–0051, `tests/db/test_s8sim_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 tool missing yields partial evidence | LS-14 | `tests/db/test_s8sim_api.py::test_tool_unavailable_blocks_without_evidence` | submit with adapter off | `BLOCKED_TOOL_UNAVAILABLE`; no evidence row |
| KB-2 energy balance at ε boundary | LS-02 | `...::test_energy_balance_edge` | ingest results at ε, ε+δ, NaN | pass / violation / refused |
| KB-3 unit lost in normalisation | LS-02 | `...::test_probe_map_units_converted` | ingest mW vs W | values in SI, unit recorded |
| KB-4 run not tied to snapshot | LS-03 | `...::test_parameter_change_makes_sim_run_stale` | change parameter after run | run stale |
| KB-5 correlation passes without tolerance | LS-10 | `...::test_correlation_without_agreed_tolerance_is_unknown` | correlate | UNKNOWN, not PASS |
| KB-6 malformed result file → 500 | LS-12 | `...::test_bad_result_schema_is_coded` | manual import | `RESULT_SCHEMA_INVALID` |
| KB-7 tenant leak on runs | LS-04 | `...::test_second_tenant_cannot_read_sim_run` | GET | 404 |

## Probes
P1, P2, P3, P4 (replay a run's inputs), P7 (one loss value hand-checked against G-07), P8 (correlation ⇄ matrix).

## Done when
1. T-SIM-01…05 pass (T-SIM-05 on FIXTURE data, labelled; VALIDATED only with real data).
2. Seven shared tests pass; planted defects KILLED; OD-SIM-1 row from the owner answer.
