# Part L — Simulation and verification architecture

## L.1 MOD-12 Simulation Integration — module specification

| Field | Specification |
|---|---|
| Purpose | Prepare, run, normalise and evaluate simulations through tool adapters while keeping PEEP's data tool-independent (v2.3 §7) |
| Responsibilities | Simulation template registry (knowledge); scenario management; solver configuration; job submission through MOD-16; result normalisation by probe map; result validation; correlation records; regression suites |
| Internal components | MM-12.01 Template registry · MM-12.02 Scenario manager · MM-12.03 Parameter binder (I-3 snapshot) · MM-12.04 Result normaliser · MM-12.05 Result validator · MM-12.06 Correlation service · MM-12.07 Regression runner |
| Data owned | `sim.scenario`, `sim.run` (RECORD), `sim.result_quantity` (RECORD), `sim.correlation` (RECORD); templates in MOD-04 |
| Interfaces | I-18 (new): `submit_simulation(rev, template@ver, scenario)`, `ingest_manual_result(package)`, `compare_runs(a, b)`, `correlate(sim_run, measurement)` |
| Error handling | `MODEL_NOT_APPLICABLE`, `BLOCKED_TOOL_UNAVAILABLE`, `SIM_NOT_CONVERGED`, `RESULT_SCHEMA_INVALID`, `ENERGY_BALANCE_VIOLATION` |

## L.2 Simulation model registry (templates as knowledge)

The expensive asset is the simulation model template, not the adapter (REV §9.2). A template is a knowledge package element:

| Field | Content |
|---|---|
| Identity | `sim.plecs_2l_thermal@2.1.0`; tool PLECS Standalone; supported tool versions ">= 4.8, < 5.1" |
| Model file | Native file artefact (hash) |
| Applicability | Topology key/variant, modulation set, fidelity (L4 averaged / L5 switching) |
| Parameter bindings | Map from model parameters to (design path pattern, parameter definition), e.g. `Vdc ← sys/inverter[1]:DC_IN port.dc_bus.v_dc` |
| Component model bindings | Device thermal and loss tables from component revisions (lockfile D) |
| Probe map | Map from tool signals to PEEP quantities (path, definition, context), with units and processing (RMS over window, average, FFT) |
| Solver settings | Solver type, max step, relative tolerance, refine factor |
| Initial conditions | Declared (e.g. thermal initial state from the native SG-ET result, or a steady-state search) |
| Parasitics | Declared included parasitics and their sources (e.g. L_loop from layout extraction, ESL from the capacitor data); none invented |
| Validity and limitations | Statement and known limitations |
| Reproducibility class | DETERMINISTIC (fixed settings, same version) or VERSION_SENSITIVE |

## L.3 Scenario management

A scenario defines:

* operating context(s) or envelope generator;
* mode;
* stimulus (load step, input interruption, fault);
* duration and output window;
* sample rate;
* acceptance metrics with limits and decision rules;
* required plots.

The reference scenario catalogue of v2.3 §7.5 is retained: nominal AC operation, input min/max, load sweep, battery discharge, recharge, output-frequency alternatives, load step, input interruption, DC-link transient, overload, short-circuit/fault response, thermal steady state, startup/precharge, shutdown/discharge.

## L.4 Tool adapters, execution lifecycle and the manual path

![D20 — Simulation execution sequence. Licence unavailability is a runtime outcome (BLOCKED_TOOL_UNAVAILABLE), not a pre-check PEEP can rely on.](../img/D20_sim_seq.png){width=17.0cm}

**Lifecycle states:** DRAFT → VALIDATED → QUEUED → PREPARING → RUNNING → INGESTING → REVIEW_REQUIRED → ACCEPTED / REJECTED. FAILED, CANCELLED and BLOCKED_TOOL_UNAVAILABLE are terminal side states (v2.3 §12.10).

**Integration tiers (REV §9.1).**

| Tier | Tools | Path |
|---|---|---|
| Full automation | PLECS Standalone (XML/JSON-RPC), PSIM (Python API) | Local agent |
| Batch file exchange | LTspice (`-b`, raw files; version-pinned) | Local or remote agent |
| Licence-constrained | MATLAB/Simulink (engine on the engineer's own licence; server use only with appropriate licences) | Local agent |
| Governed manual | Any tool without automation | Input package → engineer runs → output package validated → IMPORTED_MANUAL |

## L.5 Solver configuration, initial conditions, timestep and convergence

Each run records:

* solver type and settings (max step, tolerances);
* initial conditions;
* the steady-state detection method, e.g. cycle-to-cycle change of state variables below ε for n consecutive fundamental cycles;
* the measurement window (an integer number of fundamental periods after steady state);
* the event log;
* convergence or failure status from the tool.

The fidelity label (L4/L5) and simulation success are separate statuses (v2.3 §7.3).

## L.6 Results, validation and evidence

**Normalisation.** Results map to (path, definition, context) quantities through the probe map. Waveforms are stored as HDF5 with channel metadata, and the native output file is kept for replay.

**Automatic result checks.**

1. Numerical completion.
2. Expected signals present.
3. Energy balance closure within ε: input energy = output + losses + Δstored (G-16).
4. Quantities within plausibility limits.
5. Comparison with the native method results where both exist. A difference beyond the template's declared tolerance raises a correlation finding, not an automatic "pass".

**Evidence.** Simulation evidence has fidelity L5 (or L4), status SIMULATED, then REVIEW_REQUIRED and finally ACCEPTED by a reviewer. A completed simulation can still fail engineering constraints (v2.3 §7.6).

## L.7 Simulation-to-measurement correlation and regression

A **correlation record** links a simulation run (or native method run) to a measurement execution at matching contexts. It holds:

* per-quantity error and the agreed tolerance;
* a pass or fail decision;
* differences in assumptions: parasitics, timestep, initial conditions, instrument uncertainty (v2.3 §5.12).

Correlations become validation cases on method and template versions (D.10).

**Regression.** A regression suite is a set of (template@ver, scenario, revision) triples with baseline results. Rerunning after a model, tool or design change compares results against tolerance. Tool-version changes run the suite before the new version is allowed in released work.

## L.8 MOD-13 Verification & Test — module specification

| Field | Specification |
|---|---|
| Purpose | Plan, execute, evaluate and record verification across all fidelity levels (v2.3 §10) |
| Responsibilities | Verification plans; test suites, cases and procedures (revisioned); benches and equipment with calibration; test configurations; readiness gates; execution dispatch (calculation, simulation, firmware CI, SIL/PIL/HIL, lab agent, manual import); measurement ingestion; acceptance evaluation with uncertainty decision rules; defects and deviations; coverage; evidence packages |
| Internal components | MM-13.01 Plan/case/procedure repository · MM-13.02 Bench & equipment registry · MM-13.03 Configuration builder · MM-13.04 Readiness gate · MM-13.05 Execution dispatcher · MM-13.06 Measurement ingestion · MM-13.07 Acceptance evaluator · MM-13.08 Defect & deviation · MM-13.09 Coverage & reporting |
| Data owned | `vv.verification_plan`, `test_suite`, `test_case_revision`, `test_procedure_revision`, `test_bench`, `test_equipment`, `calibration_record`, `test_configuration`, `test_execution` (RECORD), `measurement_channel`, `measurement_record` (RECORD), `test_result` (RECORD), `defect_deviation`, `standards_clause` |
| Interfaces | I-19 (new) (v2.3 §10.15 operations retained with typed refs): `create_verification_plan`, `link_requirement`, `validate_test_readiness`, `approve_test_execution`, `submit_test_execution`, `ingest_measurements`, `evaluate_acceptance`, `record_deviation`, `generate_coverage_report`, `build_evidence_package` |
| Error handling | `TEST_READINESS_BLOCKED`, `ACCEPTANCE_INCONCLUSIVE`, `CALIBRATION_EXPIRED`, `CONFIGURATION_MISMATCH` |
| Security | Physical execution requires readiness approval and an authorised operator. PEEP is never the safety system (C-9, v2.3 §10.9) |

## L.9 SIL, PIL, HIL, lab and system verification

| Level (v2.3 §10.3) | Executor | PEEP responsibilities |
|---|---|---|
| L0 data/requirement checks | MOD-03/MOD-05 | Completeness, units, ranges |
| L1 formula/method tests | MOD-06 | Golden vectors, property tests |
| L2 model verification | MOD-06/MOD-12 | Cross-checks with independent tools |
| L3 simulation verification | MOD-12 | Scenario evidence |
| L4 software verification | MOD-10 + CI | Build/analysis/test ingestion |
| L5 SIL/PIL/HIL | MOD-10/MOD-13 via agents | Scenario sequencing, result capture; never closed-loop control |
| L6 component/subassembly lab | MOD-13 lab agent / manual | Calibrated measurement records |
| L7 power-stage/system lab | MOD-13 | Readiness, high-energy governance (v2.3 §10.9) |
| L8 qualification/compliance | External labs | Report import with accreditation scope, sample identity |
| L9 production/field | MOD-13 | EOL records, serial traceability, FRACAS |

**Reference test campaign.** INV-TST-001…018 of v2.3 §10.10 is retained as the campaign template. Its numerical acceptance limits stay TBD until OI-001…OI-015 close. INV-TST-011 is the verification allocation of the backup requirement (E.13).

## L.10 Calibration, test configuration and acceptance semantics

**Test configuration.** An immutable manifest:

* design revision, hardware and PCB revision, BOM (with lots where required);
* firmware hash and bootloader, calibration data, control parameter set;
* model and template revisions, tool versions.

**Readiness gate.** Execution is blocked (TEST_READINESS_BLOCKED) unless:

* configuration matches the requested baseline;
* the bench is assembled per the procedure revision;
* every instrument's calibration is valid on the execution date;
* the hazard assessment and procedure are approved for hazardous tests;
* operator authorisation is present;
* interlocks are verified (v2.3 §10.9).

**Acceptance.** Criteria are defined before execution, with measurement uncertainty and a decision rule (guard band) where uncertainty affects a limit (v2.3 §10.8). Results: PASS, FAIL, BLOCKED, INCONCLUSIVE, NOT_APPLICABLE, plus the disposition WAIVED/DEVIATION_ACCEPTED, which keeps the original failure visible (v2.3 §10.7). Per-context results are kept, and aggregation uses an explicit rule.

![D25 — Verification and evidence lifecycle. ACCEPTED evidence becomes STALE when any upstream input, model, configuration or criterion is superseded.](../img/D25_evidence_lc.png){width=11.9cm}

## L.11 Simulation and verification acceptance tests

| ID | Test | Expected |
|---|---|---|
| T-SIM-01 | Submit PLECS run with licence unavailable at runtime | BLOCKED_TOOL_UNAVAILABLE; no partial evidence |
| T-SIM-02 | Template version range excludes installed tool | ADAPTER_CAPABILITY_MISSING |
| T-SIM-03 | Result with energy imbalance > ε | ENERGY_BALANCE_VIOLATION finding |
| T-SIM-04 | Manual import missing expected file | Rejected |
| T-SIM-05 | Native loss vs PLECS within agreed tolerance across envelope | Correlation PASS recorded as validation case (Gate 2) |
| T-VV-01 | Execute hazardous test with expired calibration | TEST_READINESS_BLOCKED (CALIBRATION_EXPIRED) |
| T-VV-02 | Change acceptance criteria after execution | Old result keeps old criteria; re-evaluation creates a new result |
| T-VV-03 | Measurement uncertainty straddles limit | INCONCLUSIVE under guard-band rule |
| T-VV-04 | Firmware hash in configuration ≠ hash on DUT | CONFIGURATION_MISMATCH |
| T-VV-05 | Upstream parameter change after evidence ACCEPTED | Evidence STALE; release gate blocked |
