# Part P — Cross-domain traceability and change impact

## P.1 Three kinds of dependency

PEEP records engineering dependency in three forms. Each has its own source of truth, so an edge is never stored twice.

| Kind | Source of truth | Examples | Derived or stored |
|---|---|---|---|
| **Computational** | The execution plan of a run: method bindings + parameter snapshot + plan hash (D.7) | `pos.switch.t_j` depends on `port.dc_bus.v_dc`, `f_sw`, component curves | Derived; persisted per run as `wp5.run_input` rows (RECORD) |
| **Structural** | The design model: containment, port bindings, net membership, component assignment, schematic realisation | Inverter leg contains S_TOP; `sys#DC1_P` joins DC_OUT and DC_IN; refdes Q3 realises `leg[1]/S_TOP` | Derived from domain tables; no separate edge table |
| **Authored trace** | `wp2.trace_link` (stored, typed, triple FK) | Requirement allocated to TC-05; decision DR-x rests on evidence E-y; test case verifies REQ-AC-001; firmware module implements FW-REQ-12 | Stored; created by engineers or by workflow steps |

The impact engine (MOD-06, I-12) **joins** the three. It does not copy them into one graph store. This is the Review's position (REV §8.3), and it agrees with DA-1: no graph database before there is a measured need.

**Trace link types (PROPOSED vocabulary).**

| Link type | From → to | Created by |
|---|---|---|
| DERIVES_FROM | Requirement → source document / parent requirement | WF-02 |
| ALLOCATED_TO | Requirement → constraint instance / design object | WF-02 step 7 |
| SATISFIED_BY | Constraint instance → assessment (constraint result) | Automatic on run |
| REALISES | Schematic net / symbol → topology net / design object | WF-08 |
| IMPLEMENTS | Firmware module / build → firmware requirement | WF-10 |
| ALLOCATES | MCU pin allocation → schematic pin / signal | WF-09 |
| VERIFIED_BY | Requirement → test case; test case → execution | WF-12 |
| EVIDENCED_BY | Decision / gate approval → evidence | Gate approval |
| SUPERSEDES | Any revisioned record → predecessor | Lifecycle |

![D09 — Propagation: a parameter change marks computational dependants stale; structural and trace joins extend the impact set into BOM, schematic, firmware, PCB, simulation and verification.](../img/D09_propagation.png){width=17.0cm}

## P.2 Staleness and invalidation semantics

**Definition.** A derived record R (run output, constraint result, simulation result, evidence or approval) is **stale** with respect to the current DRAFT state S when the inputs R was computed from differ from the inputs S would supply.

Each derived record stores an **input fingerprint**: the hashes of the parameter snapshot subset it read, the structure hash scope (DR-020), the lockfile entries of the methods and components used, and the plan hash. Staleness is evaluated by comparing fingerprints. Timestamps are not used.

| Rule | Statement |
|---|---|
| ST-1 | Staleness is computed, never stored as a mutable flag on RECORD rows. A materialised view `wp5.stale_index` caches it and is rebuilt on change events. |
| ST-2 | A value change marks stale every run output whose `wp5.run_input` contains the changed (bindable, definition, context). It also marks stale, transitively, every downstream output in the same plan. |
| ST-3 | A structural change (an added or removed object, a changed binding, a changed net) marks stale every run whose structure scope hash includes the changed scope. |
| ST-4 | A component assignment change marks stale every run that read that component's revision. It also marks stale the BOM lines, schematic symbol bindings and footprint links that reference the assignment. |
| ST-5 | A lockfile change (method, package, runtime version) marks stale every run that pinned the old entry. A PATCH change class may be declared *result-preserving* only by a re-run with identical outputs within the declared tolerance (D.9). It is never assumed. |
| ST-6 | Evidence is stale when any record it references is stale. An approval resting on stale evidence becomes **APPROVAL_STALE**: it is not deleted, and it no longer satisfies a gate. |
| ST-7 | Staleness is per context. A change to OP-008 data does not stale OP-001 results unless they share inputs. |
| ST-8 | Frozen and released revisions are never staled by DRAFT edits. Staleness is always relative to a revision. A child DRAFT inherits records from its parent by reference, and those records start fresh relative to the copied state. |

**Invalidation is not deletion.** Stale records stay readable and auditable. They appear in the impact report and in gate evaluation. They are replaced only by new recorwp4a.

## P.3 Cross-domain consistency gates

| Gate ID | Consistency condition | Evaluated by | Blocking for |
|---|---|---|---|
| XG-1 | Every topology net that the policy requires has a schematic net with a REALISES link, and vice versa for power nets | MOD-09 SC-01 | Freeze PROTOTYPE |
| XG-2 | BOM lines ⇄ schematic symbol instances (refdes, component revision, footprint) agree | MOD-08 T-BOM | Freeze PROTOTYPE |
| XG-3 | MCU pin allocation ⇄ schematic MCU symbol pin nets agree | MOD-10 / MOD-09 SC-05 | PCB release, firmware release |
| XG-4 | Firmware configuration (PWM frequency, dead time, ADC trigger, protection thresholds) equals the design parameters it is generated from (hash match) | MOD-10 BSP drift check | Firmware release |
| XG-5 | PCB constraint set compiled from the current design revision; PCB report references the same revision | MOD-11 | Manufacturing release |
| XG-6 | Verification evidence references the same hardware revision, firmware build and BOM revision as the release scope | MOD-13 / MOD-14 | Release |

## P.4 Impact report

`preview_impact(revision, changes)` evaluates a hypothetical change without writing (read-only). Accepted changes produce a stored `chg.impact_report` (RECORD).

```json
{ "report_id": "uuid", "revision": "uuid", "changes": [ {"kind": "PARAMETER", "path": "sys/inverter[1]", "definition": "pos.switch.f_sw", "context": "DESIGN_WIDE", "old": 16000, "new": 12000, "unit": "Hz"} ],
  "computational": { "stale_outputs": 214, "stale_constraint_results": 31,
                     "by_definition": [ {"definition": "pos.switch.t_j", "count": 120} ] },
  "structural": { "objects": [], "nets": [] },
  "cross_domain": [
     {"domain": "FIRMWARE", "items": ["fw.pwm_config TIM1.ARR", "TB-01 control-ISR budget"], "action": "REGENERATE_BSP + REBUILD"},
     {"domain": "MAGNETICS", "items": ["sys/filter[1]/L_A …"], "action": "RERUN G-09"},
     {"domain": "VERIFICATION", "items": ["TC-THERM-003 (executed)"], "action": "EVIDENCE_STALE → RETEST_OR_JUSTIFY"} ],
  "approvals_stale": [ {"gate": "G-DES", "approval": "uuid"} ],
  "unresolved": [], "completeness": "COMPLETE" }
```

`completeness` = INCOMPLETE when a dependency cannot be traced (for example an artefact with no input fingerprint, or an imported manual result with no parameter links). An incomplete report blocks CR closure (WF-13).

![D21 — Change-impact sequence: preview, CCB triage, child revision, re-execution and gate re-evaluation.](../img/D21_change_impact.png){width=17.0cm}

## P.5 Change classes and approval consequences

| Change class | Typical trigger | Freeze/approval consequence |
|---|---|---|
| CC-0 Editorial | Description text, non-engineering metadata | No approval re-run; audit only |
| CC-1 Analysis-local | Study-context parameters, new outputs requested | No gate impact unless the outputs are referenced by a gate |
| CC-2 Design | A design parameter, a component assignment within the same footprint | Affected G-DES/G-CMP approvals become stale; re-approval required |
| CC-3 Interface | Pin allocation, connector pinout, net topology, footprint | Plus G-SCH, G-FWA, G-PCB stale; XG-1…XG-5 re-evaluated |
| CC-4 Product-level | Requirement, envelope, product identity, topology | New ARCHITECTURE-class review; all downstream gates re-evaluated |

The change class is **proposed by the impact engine** from the impact set (the highest class touched) and **confirmed by the CCB**. The CCB may raise the class. Lowering it requires a recorded justification.

## P.6 Worked change-impact examples

All numbers come from `worksheets/change_impact.py`. The device, core and battery data in that script are FIXTURES, not manufacturer data. The design limit Tj ≤ 150 °C is a FIXTURE policy value, not a datasheet value.

### P.6.1 Semiconductor change (IGBT-A → IGBT-B, same package)

**Change.** The component assignment for `sys/inverter[1]/leg[*]/S_*` changes from FIXTURE IGBT-A to FIXTURE IGBT-B. IGBT-B has lower conduction drop and 30 % higher switching energy.

| Quantity (OP-005, 16 kHz, 750 V, PF 0.95) | IGBT-A | IGBT-B | Δ |
|---|---|---|---|
| P_T per position | 325.4 W | 415.0 W | +27.5 % |
| P_D per position | 82.9 W | 86.5 W | +4.3 % |
| Tj_T | 118.28 °C | 137.53 °C | +19.3 K |
| Tj_D | 101.44 °C | 113.16 °C | +11.7 K |
| Inverter semiconductor loss (6 positions) | 2450 W | 3009 W | +559 W |
| SG-ET iterations | 11 | 13 | — |
| TC Tj ≤ 150 °C | TRUE | TRUE (margin 12.5 K) | margin reduced |

**Propagation.**

| Domain | Effect | Rule / action |
|---|---|---|
| Computation | G-07 and G-08 for all contexts; G-12 efficiency; heatsink sizing | ST-4 → re-run |
| Requirements | Efficiency requirement (if allocated) re-assessed: +559 W ≈ −0.5 % at 100 kW | TC re-evaluated |
| BOM | Line MPN changes; alternate group re-validated | MOD-08 new BOM revision |
| Schematic | Symbol binding changes; the pin map must be identical (same package) or the change escalates to CC-3 | MOD-09 SC-05; pin-map diff |
| Gate driver | Gate resistor and dead-time values depend on device switching characteristics. Dead-time parameter stale | G-13 re-run; firmware dead-time configuration stale (XG-4) |
| Firmware | Dead-time register value; protection thresholds (desaturation) | BSP regeneration, rebuild |
| PCB | None if the footprint is identical; otherwise CC-3 | Footprint hash compare |
| Verification | Thermal test evidence for IGBT-A stale (ST-6); double-pulse characterisation required for IGBT-B | Retest or justify |
| Approvals | G-CMP for IGBT-B required; G-DES stale | Re-approval |

Change class: **CC-2**, or CC-3 if the pinout or footprint differs.

### P.6.2 MCU change (same family, different package)

**Change.** The MCU assignment changes, for example from a 100-pin to a 64-pin package of the same family. Peripheral capability is equal, but the pinout differs.

| Step | Effect |
|---|---|
| Resource re-allocation (CSP, J.3) | Re-run; with 64 pins the 12-PWM NPC demand is checked against the available complementary outputs. If unsatisfiable, the minimal unsatisfiable set lists, for example, "TIM8 CH3N not bonded out in 64-pin package" |
| Schematic | All MCU symbol pins re-netted; the sync session lists every pin change (CC-3) |
| PCB | Footprint changes, so layout is stale (XG-5); placement and routing are manual |
| Firmware | Pin mux, clock tree and linker script (memory size) regenerated; errata set for the new silicon revision applied; full rebuild; HIL timing tests TB-01…10 stale |
| BOM | MPN line changes |
| Verification | Firmware unit tests remain valid if the HAL interface is unchanged (the hash of `hal_*.h` is unchanged); integration and HIL tests stale |

Change class: **CC-3**.

### P.6.3 Connector pin change

**Change.** An external control connector (X10, for example 2×10 pins) swaps pin 7 (EPO input) and pin 9 (dry-contact common).

| Domain | Effect |
|---|---|
| Schematic | Two net-to-pin assignments change on the X10 symbol; SC-check for the safety-function net class (EPO is a safety-relevant input, OI-015) |
| Harness / mating side | The interface control document (ICD) record for X10 is stale; the external harness drawing is stale (an artefact, not owned by PEEP: an IMPACT_EXTERNAL item) |
| PCB | Routing stale for two nets; creepage/clearance class of the dry-contact (possibly an external-circuit voltage class) re-checked (K.4) |
| Firmware | No change if the MCU pin is unchanged. If the MCU-side net moves, XG-3 is re-evaluated |
| Verification | Interface test TC-IF-010 (EPO function) evidence stale; the safety-function test is mandatory before release |
| Documentation | The user/installation manual pinout table is stale (artefact dependency) |

Change class: **CC-3**, flagged *safety-relevant*. The gate requires a safety/compliance reviewer in G-SCH and G-PCB.

### P.6.4 Switching frequency change (16 kHz → 12 kHz, and 16 kHz → 20 kHz)

| Quantity | 12 kHz | 16 kHz (baseline) | 20 kHz | Method |
|---|---|---|---|---|
| Tj_T / Tj_D (°C) | 99.75 / 86.56 | 118.28 / 101.44 | 139.25 / 118.34 | G-08 |
| Inverter semiconductor loss (W) | 1866 | 2450 | 3112 | G-07 |
| Max ripple ΔI_pp = V_dc/(4 L f_sw) (A) | 52.08 | 39.06 | 31.25 | G-09 |
| Inductor (first feasible core) | CORE-C, N = 30, ΔT 28.4 K | CORE-C, N = 29, ΔT 27.7 K | CORE-C, N = 28, ΔT 27.1 K | G-09/G-10 |
| Filter attenuation at f_sw (dB) | −38.5 | −43.6 | −47.5 | G-11 |
| f_sw / f_res | 9.23 | 12.31 | 15.39 | G-11 |
| Control delay T_d = 1.5 T_s (µs) | 125.0 | 93.75 | 75.0 | G-14 |
| Phase lag at 1 kHz crossover (°) | 45.0 | 33.75 | 27.0 | G-14 |
| ISR budget at 70 % of T_s (µs) | 58.33 | 43.75 | 35.0 | TB-01 |

**Interpretation.**

* At 12 kHz the semiconductor loss falls by 584 W. The penalties are a 1.33× ripple current (higher inductor peak current), 5.1 dB less filter attenuation (output THD constraint re-assessment), and 11.25° more phase lag. That much extra lag can make a 1 kHz current-loop crossover infeasible with the existing phase margin, so the controller design (G-14) is stale and a reduction of the bandwidth target may be needed.
* At 20 kHz the margin to the FIXTURE 150 °C limit shrinks to 10.75 K, and the ISR budget shrinks to 35 µs. The firmware timing budget TB-01 must be re-verified against the measured WCET.
* The core choice does not change here because the core loss is nearly invariant over this range (larger B swing at lower frequency). This is a result of the FIXTURE data, and the engine must re-run it, not assume it.

**Propagation.**

* Computation: G-07, G-08, G-09/G-10, G-11, G-12, G-14 for all contexts (ST-2).
* Firmware: the PWM period register, ADC trigger timing and control gains are regenerated (XG-4).
* Magnetics and filter: re-run.
* EMC: the conducted-emission pre-compliance evidence is stale, because the f_sw harmonics move relative to the 150 kHz band edge.
* Verification: thermal, THD and EMC test evidence stale.

Change class: **CC-2**.

### P.6.5 Battery voltage range change (480–700 V → 400–700 V)

FIXTURE battery windows. Boost to 750 V at 20 kHz with 30 % current ripple; P_bat = 100 kW / 0.96.

| Quantity | 480–700 V | 400–700 V | Δ |
|---|---|---|---|
| I_bat at V_min | 217.0 A | 260.4 A | +20 % |
| Conduction-loss scaling (I²) | 1 | 1.44 | +44 % |
| Boost duty at V_min | 0.36 | 0.4667 | — |
| Boost L for 30 % ripple | 132.7 µH | 119.5 µH | — |
| Boost inductor stored energy ½ L I_pk² (I_pk = 1.15 I) | 4.13 J | 5.36 J | +30 % (core size ∝ energy) |
| Switch voltage stress | 750 V | 750 V | unchanged |

**Propagation.**

* G-05 battery sizing: with lower end-of-discharge voltage, the usable energy changes with chemistry. The string design is stale.
* G-06 boost design (L, devices, losses, thermal) re-run. The DC-input protection (fuse I²t, G-15) re-checked at the higher current.
* The busbar and cable cross-section, and the connector current rating, are re-checked: the component assignment constraint TC on the rated current.
* BOM: possibly a different inductor, fuse and cable lugs.
* Firmware: the battery under-voltage threshold and the current limits are regenerated.
* Requirements: OI-008/OI-009 (backup-time basis) re-assessed.
* Verification: battery-mode tests at the new V_min are added. Old evidence covers only ≥ 480 V and is not stale but **insufficient** (a coverage gap, not staleness).

Change class: **CC-4** if driven by a requirement change, **CC-2** if it is a design-internal choice.

### P.6.6 Output frequency change (50 Hz → 60 Hz variant)

| Quantity (L_f 300 µH, C_f 50 µF, 146.44 A, PF 0.95) | 50 Hz | 60 Hz |
|---|---|---|
| X_L | 0.0942 Ω | 0.1131 Ω |
| Inductor voltage drop | 13.80 V | 16.56 V |
| Inverter-side phase voltage required | 244.26 V | 245.28 V |
| Required SPWM modulation index at 750 V | 0.9212 | 0.9250 |
| Filter capacitor current | 3.764 A | 4.516 A (+20 %) |
| No-load LC voltage gain | 1.00148 | 1.00214 |

**Engineering finding.** Including the filter drop raises the SPWM DC-link requirement from 677.69 V (G-04, which ignores the filter) to 2√2 × 244.26 = 690.9 V at 50 Hz, and to 693.8 V at 60 Hz. TC-05 must therefore be evaluated with the filter drop, or with a declared headroom allowance. This is recorded as a model-scope refinement of G-04 (AS-12: G-04 is valid only with an explicit headroom term).

Average semiconductor losses do not depend on the fundamental frequency in the averaged model. The thermal ripple at the fundamental does, but that needs the Foster dynamic model (G-08 L3), which is not run here.

**Propagation.**

* Variant configuration: output frequency is a configuration option, so this is a variant, not an edit of the 50 Hz design (WF-01).
* Filter capacitor RMS rating and losses re-run.
* Firmware: the reference generator and PLL/synchronisation range change, and the bypass-synchronisation limits change if a UPS (OI-001).
* Protection: fuse coordination at the new frequency.
* Compliance: market standards may differ (OI-013).
* Verification: the full output-performance test set is required for the 60 Hz variant. The evidence does not transfer automatically between variants.

Change class: **CC-4** (new variant).

## P.7 Requirement traceability matrix (RTM) structure

The RTM is a **view**, not a table. It joins requirement → allocation → constraint instance → latest assessment per context → evidence → verification case → execution result. Its states per requirement are:

* NOT_ALLOCATED;
* ALLOCATED_NOT_ASSESSED;
* ASSESSED_PASS / FAIL / UNKNOWN (per context);
* VERIFIED / VERIFICATION_FAILED / NOT_VERIFIED;
* STALE (any link stale).

The delivered RTM workbook (`PEEP_Registers.xlsx`, sheet RTM) traces the *architecture requirements* of this document (A.4 FR, A.5 NFR) to Parts, modules, interfaces, tests and gates. The product RTM is a runtime artefact of PEEP itself.
