# S3 — plan and first task packet (coupled engineering model)

| Field | Value |
|---|---|
| Task | S3-entry: the S3 task breakdown, the decisions S3 needs from the owner, and the packet for the first S3 build (S3-PLAN: several methods in one run, in dependency order; first method packages without device data) |
| Packet status | Revision 0.1 **PROPOSED** (Claude, 2026-12-09). Not approved. The owner asked on 9 Dec for all questions at once and for work to continue; every choice below is built to the recommended option and stays PROPOSED until the owner answers (`DECISIONS.md`) |
| Branch | `task/S3-entry`, stacked on `task/S2-ST` (the S2 stage-review fixes) |
| Author / reviewer / approver | Claude / independent Claude agent per task and per stage (DR-061) / Owner |
| Sources | S_roadmap S.3 "S3" (scope, micro-modules, DB changes, interfaces, tests, acceptance, exit gate); D_methods_framework D.6 (solvers), D.8 (curves), D.11.2–D.11.3 (planning, execution); G_methods G-01…G-03, G-07…G-12, G-17; H_components_bom H.2–H.6; E_parameters (envelope generators); P_traceability P.2 (staleness); T_governance DR-014, DR-033, OD-08, OD-13; worksheets (36 golden vectors); DR-058 item 1 (Q-12: `port.dc_bus.v_dc` gets its method in S3); tasks/S2/REVIEW_claude_S2ST_r1.md and tasks/S2/DECISIONS.md (items moved to S3) |

## 1. Purpose (plain English)

S2 proved one calculation end to end: one requirement, one method, one rule, one run, evidence, freeze, replay.
S3 turns that single calculation into a **coupled engineering model** of the two-level inverter: currents, DC-link
ripple, device losses, junction temperatures and efficiency, each computed by a versioned method package, chained in
the right order, with device data read from a component library and pinned in the lockfile (section D), over a
generated set of operating points, and with an impact engine that says which results a change makes stale.

## 2. What cannot be finished without the owner (real-world inputs)

| Input | Why Claude cannot supply it | Effect if missing |
|---|---|---|
| **Calibration product (OD-13)**: one real product with measured losses and junction temperatures | Measured data; must never be invented | The S3 acceptance line "loss and Tj within the validation-matrix tolerance against calibration data" cannot be met. Everything else can be built and checked against the worksheet vectors with FIXTURE devices |
| **Datasheets for about 20 devices** (IGBT modules / SiC MOSFETs, diodes, DC-link capacitors, cores) | Manufacturer data; must never be invented | The component library is built and tested with FIXTURE devices only; no real device can be selected |
| **Tolerance for Gate 2** (native loss/Tj vs an independent tool, "agreed before testing", A_product PML-1) | An owner agreement | Gate 2 cannot be declared |

## 3. S3 task breakdown and order

Each row is one branch and one pull request, stacked in this order. "FIXTURE" means illustrative data that exercises
the mathematics only.

| # | Task | What it delivers | Needs | Roadmap items |
|---|---|---|---|---|
| 0 | **UI-02** S2 screens | Requirements, allocations, analysis plan and method resolution, run with results and assessment, evidence, release check, operating points (stage review PR-S2ST-011, D-6) | S2-ST | Owner instruction 5 Dec: UI alongside the API |
| 1 | **S3-PLAN** Planner | Run executes every resolved method in dependency order (D.11.2 without solver groups): producer lookup by output definition, Tarjan SCC, `DEPENDENCY_CYCLE` for an undeclared cycle, topological order in the plan document and plan hash; status propagation D.11.3; deferred S2 items OI-064, OI-066 | S2-ST | MM-06.02/06.03 completion; D.11.2 |
| 2 | **S3-METH-A** Scalar methods | Method packages without device data, each with frozen kernel and worksheet vectors: G-01 `ac.three_phase_current`, `ac.three_phase_power`; G-04 `mod.index`; G-03 `dc.holdup`, `ripple.dc_current_2l`, `cap.esr_loss`, `dc.precharge`; G-02 `rec.six_pulse_diode`, `rec.six_pulse_with_overlap` (gives `port.dc_bus.v_dc`, closing Q-12); G-12 `eff.stage`, `eff.chain` | S3-PLAN | G-01…G-04, G-12; TV-G01…G03 |
| 3 | **S3-COMP** Component library | `comp.*` tables: manufacturer, component, component revision, datasheet record, spec facts with typed test conditions and status lifecycle (H.3), curves (D.8: typed axes, interpolation, extrapolation FORBIDDEN by default); assignment service (MM-05.09) on design positions with multiplicity (OD-08 a); lockfile **section D** pins; read-through of spec facts as parameter values with provenance DATASHEET; integrity check of D in replay; FIXTURE devices | S3-PLAN | MM-07.01–07.04, MM-05.09; I-10; P-16 (TC-03 on six switches, moved from S2) |
| 4 | **S3-LOSS** Losses | G-07 `wave.2l_carrier_based`, `loss.conduction_generic`, `loss.switching_generic` reading device curves from lockfile D; `OUT_OF_MODEL_RANGE`, `MISSING_COMPONENT_DATA`; closed forms as oracles within 0.5 % | S3-COMP | G-07; TV-G07-001…004 |
| 5 | **S3-THERM** Solver groups + thermal | Solver-group runner (MM-06.04, DR-014): fixed point with relaxation, residual history, Broyden fallback, per-context status; G-08 `thermal.foster_network` and group SG-ET; Tj-limit rule (N-09 second half, moved from S2); `SOLVER_NOT_CONVERGED`, `SOLVER_DIVERGED` | S3-LOSS | G-08; TV-G08-001, -N1, -N2 |
| 6 | **S3-MAG** Magnetics and filter | G-09 `mag.core_loss_igse`, `mag.winding_loss`; G-10 `mag.inductor_design`; G-11 `filter.lc_standalone` (FIXTURE core data) | S3-PLAN | G-09…G-11; TV-G09, TV-G11 |
| 7 | **S3-ENV** Generated operating points | Envelope generators (E_parameters: corners, grid, named points) with stable context keys; runs over the generated set; governing context | S3-PLAN | "generated envelope points"; MM-05.06 |
| 8 | **S3-IMP** Impact engine v1 | `wp5.run_input`, `wp5.stale_index`; staleness by input fingerprints (DR-033); per-result `CALC_STALE` (P-21, moved from S2); impact summary on a parameter save (PR-S2ST-007) | S3-PLAN | MM-06.08; I-12 (impact) |
| 9 | **S3-SEL** Selection | Selection service (H.5): hard screen with recorded rejections, candidate evaluation in a scratch scope, Pareto front, selection report; benchmark B-02 (NFR-005) | S3-THERM, S3-ENV | MM-07.06; I-13 |
| 10 | **S3-REVIEW** | Whole-stage review by an independent Claude agent; S3 exit | all | Review Gate 2 |

Not in S3 (stay where the roadmap puts them): G-05 battery, G-06 DC–DC, 3-level methods (S4); G-13…G-16; datasheet
ingestion by AI (MM-07.02 is built as manual, reviewed entry only — see question S3-Q5).

## 4. Owner questions (all at once; answer with the letters)

> **Owner answers 2026-12-10:** S3-Q1…Q7 APPROVED as built (S3-Q4 approves DR-014 and DR-033; S3-Q3 option a closes OD-08; S3-Q1: Review Gate 2 stays open until calibration data exist). Recorded on `task/S3-records` (DR-074).

**S3-Q1. Calibration product (OD-13).** S3's acceptance needs one real product with measured losses and junction
temperatures.
- (a) **Build S3 on FIXTURE data now; S3 exits "conditionally"; the calibration check is done when you supply the data, at the latest in S8 (Recommended).** Impact: keeps the 4 Jan plan; no loss/Tj number from PEEP may be called validated until then.
- (b) You name the product and supply the measurements now; S3 waits for them.
- Steps for you under (a): nothing now. Later: a spreadsheet with operating point (V_dc, I_out, PF, f_sw, T_amb), measured device losses and case/junction temperatures, and the device part numbers.

**S3-Q2. Real devices.** The library is planned for about 20 real devices.
- (a) **FIXTURE devices only in S3; real devices are entered by you (or by me from PDFs you upload) later (Recommended).**
- (b) You upload the datasheet PDFs of the devices you want now; I enter the values with page references and you verify each (status VERIFIED_FROM_DATASHEET needs an engineer, H.3).

**S3-Q3. Parallel devices (OD-08).**
- (a) **A multiplicity number on the assignment ("3 × this module in parallel"), currents shared equally, with optional expansion later (Recommended, the register's own recommendation).**
- (b) Each parallel device is its own object (allows asymmetry; many more objects).

**S3-Q4. Two proposed design decisions waiting at "S3 entry".**
- DR-014 solver groups: Tarjan grouping, fixed point with relaxation, Broyden fallback, status per operating point. **Approve (Recommended)** / change.
- DR-033 stale results found by comparing input fingerprints, not timestamps or flags. **Approve (Recommended)** / change.

**S3-Q5. Datasheet entry.** H.3 asks for dual extraction (AI + parser) of critical fields.
- (a) **S3: manual, reviewed entry through API/UI only; AI extraction stays in S9 with the other AI use cases (Recommended).**
- (b) Build AI extraction in S3.

**S3-Q6. Order.** UI-02 first (so you can click through the S2 chain), then tasks 1–9 as listed. **OK (Recommended)** / UI-02 later / another order.

**S3-Q7. Fast Fourier or sampling size.** No decision needed: G-07 fixes N = 720 samples (≥ 360). Listed only so you know it is a source value, not my choice.

## 5. First build packet: S3-PLAN + S3-METH-A

### Scope

| In | Out |
|---|---|
| Planner: build the method graph of a revision from the resolved analyses (lockfile C): an input whose definition is produced by another resolved method on the same bindable is an edge; order by Tarjan + topological sort; ties by binding key | Solver groups (S3-THERM): a cycle is refused with `DEPENDENCY_CYCLE` naming its members |
| Plan document and plan hash include the order | Capability-based candidate matching |
| Status propagation per D.11.3: UNKNOWN_INPUT; ERROR for upstream ERROR / NOT_CONVERGED; OUT_OF_MODEL_RANGE keeps the value and passes on as a warning (OI-066) | Component data (S3-COMP) |
| Deciding-branch record for the governing context (OI-064) | UI screens (UI-02 shows whatever the API returns) |
| Method packages of task 2, each: manifest per D.3, frozen standard-library kernel, vectors from `worksheets/` (SRC) plus DERIVED negative vectors; new parameter definitions in a new `params.core` version; analysis bindings in a new `topo.inverters` / `topo.dclinks` version | G-05, G-06, 3-level |

### Acceptance criteria

1. A run of the reference design with `ac.three_phase_current` → `mod.index` → `ripple.dc_current_2l` → `cap.esr_loss` resolved executes in dependency order whatever the binding-key order is (test with keys that sort against the dependency).
2. An undeclared cycle between two FIXTURE methods is refused with `DEPENDENCY_CYCLE`; no output is written.
3. Every worksheet vector TV-G01-001…005, -N1…N3, TV-G02-001…004, TV-G03-001…004, TV-G04 (mod.index 0.9036) passes through the kernel, through package load and through an API run.
4. Chained example equals the worksheet: 100 kW, 415 V, PF 0.95 → 146.44 A; V_dc 750 V → m 0.9036; I_C,rms 82.75 A; FIXTURE ESR 15 mΩ → 102.7 W.
5. UNKNOWN PF gives UNKNOWN_INPUT down the whole chain (never defaulted to 1.0, G-01 item 10); `m > 1` gives MODEL_NOT_APPLICABLE for the ripple closed form (G-03 item 10).
6. Replay of a frozen revision with the chain gives identical output hashes; the S2-ST integrity checks cover the new rows.
7. `PEEP_REQUIRE_DB=1 pytest -q` and ruff pass; OpenAPI file equals the served schema.
8. RESULT report with requirement checklist and the 5-point self-check; independent review until ACCEPT.

### Risks

- The plan hash changes for existing runs' format: existing frozen revisions must still replay (version the plan document; the planner version is a runtime pin in section E, DR-062).
- New `params.core` / topology package versions must not disturb revisions pinned to the old ones.
