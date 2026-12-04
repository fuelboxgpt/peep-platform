# Part J — MCU/DSP and firmware engineering

Firmware is a first-class product artefact (ACCEPTED, v2.3 §9, §15.7). PEEP authors, allocates, builds, analyses, tests and traces it. It never executes in the converter's control path (C-9). Product firmware timing and PEEP platform timing are separate domains and are never conflated (v2.3 §12.14).

## J.1 MOD-10 MCU/DSP & Firmware — module specification

| Field | Specification |
|---|---|
| Purpose | Connect MCU/DSP selection, resource allocation, firmware architecture, source, builds and tests to the electrical design, the control models and the requirements |
| Responsibilities | MCU/DSP capability knowledge; candidate evaluation and selection decision; resource allocation solver; firmware requirements; software architecture model (components, interfaces, tasks/ISRs, state machines); timing and memory budgets; control and protection parameter sets linked to methods; BSP configuration generation (reviewed); toolchain registry; build configurations; build and test evidence; release manifests; secure boot/update policy model |
| Internal components | MM-10.01 Device capability catalogue (knowledge) · MM-10.02 Candidate evaluator · MM-10.03 Allocation solver · MM-10.04 Firmware requirement service · MM-10.05 Architecture model · MM-10.06 Timing/memory budget service · MM-10.07 Control parameter set service · MM-10.08 Config generator · MM-10.09 Toolchain registry · MM-10.10 Build & test evidence ingestion · MM-10.11 Firmware release manifest |
| Inputs | Requirements (MOD-03), control methods G-14 (MOD-06), schematic MCU pins (MOD-09), component data (MOD-07), source repository events (Git), CI results (MOD-16) |
| Outputs | Allocations, generated configuration headers (GENERATED until reviewed), timing budgets, build records, firmware artefacts with manifests, impact reports |
| Data owned | `fw.*` (J.12) |
| Dependencies | MOD-05, MOD-06, MOD-07, MOD-09, MOD-16, MOD-14 |
| Interfaces | I-16 (new) (J.13) |
| Error handling | `TARGET_CAPABILITY_MISMATCH`, `RESOURCE_CONFLICT`, `TIMING_BUDGET_EXCEEDED`, `MEMORY_BUDGET_EXCEEDED`, `BUILD_NOT_REPRODUCIBLE`, `STATIC_ANALYSIS_BLOCKED`, `REQ_TRACE_GAP`, `TEST_COVERAGE_GAP` (v2.3 §9.14) |
| Lifecycle | Firmware model is CONTENT of the design revision; builds and tests are RECORD kind; firmware releases are evidence referenced by release records |
| Security | No signing keys in PEEP or CI workers; signing through an isolated service for approved releases only (Q.6) |
| Verification | T-FW-01…14 (J.15) |

## J.2 MCU/DSP knowledge database

Device capability is knowledge, owned by MOD-10 and stored as packages of type MCU_CATALOGUE. It is versioned by device and **silicon revision**, because errata change usable capability.

| Entity | Attributes |
|---|---|
| `mcu_device` | vendor, part number, family, core(s) (type, FPU single/double, DSP extensions, max clock), temperature grade, package options, safety/security features (lockstep, ECC, crypto, secure boot ROM, TrustZone) |
| `mcu_silicon_revision` | device, revision id, errata list (each erratum: affected peripheral, condition, workaround, severity) |
| `mcu_package_pin` | device, package, pin number/ball, pad name, power/ground flag, 5V-tolerance, analog-capable flag |
| `mcu_pin_function` | pin, alternate function index, peripheral instance, signal (e.g. `TIM1_CH1N`, `ADC1_IN3`, `FDCAN1_TX`) |
| `mcu_peripheral` | type (ADV_TIMER, GP_TIMER, ADC, DAC, COMP, OPAMP, DMA, FDCAN, ETH, SPI, I2C, UART, QSPI, CRYPTO), instance, capabilities (JSON validated per type, e.g. ADC resolution, max rate, simultaneous sampling pairs, injected channels; timer: complementary outputs, dead-time generator resolution, break inputs, centre-aligned mode, trigger outputs) |
| `mcu_clock_tree` | sources, PLL constraints, peripheral clock domains and maxima |
| `mcu_memory` | regions (flash banks, SRAM, TCM, CCM), sizes, wait states, ECC |
| `mcu_interconnect` | timer→ADC trigger matrix, comparator→break routing, DMA request mapping |

Device data comes from vendor reference manuals and datasheets with provenance (document, revision, section), following the spec-fact review lifecycle of Part H. Machine-readable vendor descriptions (for example CMSIS-SVD and vendor pin databases) are imported where licences allow, and reviewed.

## J.3 Resource demands derived from the design

Resource demands are not typed in by hand. They are derived from the electrical design and the control model:

| Demand | Derived from |
|---|---|
| PWM channels: 3 complementary pairs, dead-time ≥ t_dead,min, centre-aligned, break input | Topology switching cells (6 controllable positions for 2L; 12 for NPC), TC-11 dead time, protection requirement |
| PWM frequency and resolution | f_sw (design variable), required duty resolution (control requirement), timer clock |
| ADC channels and timing: I_a, I_b (I_c computed or measured), V_dc, output voltages; simultaneous sampling of current pairs | Sensor objects in the topology (`CS[p]`, `VS_DC`), control method G-14 |
| ADC trigger synchronised to PWM | Sampling strategy (J.8) |
| Fast trip: comparator or external fault input → PWM break | Protection coordination (G-15), gate-driver fault outputs |
| Communications: CAN-FD to BMS, Ethernet for service | System requirements (OI-015) |
| GPIO: contactor drive, precharge relay, fan, status | Schematic symbols with driver role |
| Memory: code size, RAM (buffers, logs), NVM (parameters, fault log) | Firmware architecture estimates, refined by build map files |
| CPU load: ISR WCET × rate + tasks | Timing budget (J.9) |

## J.4 Resource allocation and conflict resolution

![D16 — MCU/DSP resource allocation: demands and capabilities feed a constraint solver whose outputs are pin and peripheral allocations or a minimal conflict set.](../img/D16_mcu_alloc.png){width=17.0cm}

**Formulation.** Allocation is a constraint satisfaction problem.

* **Variables:** each demand d is assigned a (peripheral instance, channel, pin) triple.
* **Hard constraints:**
  1. a pin carries at most one function;
  2. a peripheral channel serves one demand;
  3. complementary PWM pairs come from the same advanced timer, so all three phases share one counter (synchronisation);
  4. the ADC trigger source of current sampling is a trigger output of the PWM timer (interconnect matrix);
  5. simultaneously sampled pairs map to ADC pairs that support simultaneous sampling;
  6. break inputs route from the comparators or fault pins that the protection design names;
  7. DMA request lines do not collide on one stream;
  8. clock tree: the timer clock gives a PWM period count ≥ the required resolution, and peripheral clocks stay within maxima;
  9. no affected erratum without a recorded workaround;
  10. pins respect schematic electrical constraints (5 V tolerance, analog-capable).
* **Soft objectives:** minimise pin crossings between functional groups (a layout hint from Part K), keep the same peripheral instances across variants, and leave spare channels.

**Algorithm.** Backtracking search with forward checking and the most-constrained-variable heuristic: timers first, then ADC, then comms, then GPIO. On failure, it extracts a minimal unsatisfiable subset by deletion filtering so the engineer sees *why*. For example: "TIM1 has only one break input but two independent trip groups were required." The scale is a few hundred variables, well within exact search. An OR-tools CP-SAT backend is an option if the scale grows (DR-026, PROPOSED).

**Outputs.**

* `fw.peripheral_allocation` and `fw.pin_allocation` rows (CONTENT);
* a generated BSP configuration header (artefact GENERATED, reviewed before use);
* schematic pin assignments, pushed to MOD-09 as candidate changes and synced by the 3-way process (I.8).

## J.5 MCU/DSP selection

Candidate devices are screened like components (Part H): hard capability screen, then allocation feasibility, then timing and memory budget feasibility, then ranking. Ranking considers spare capacity, cost snapshot, lifecycle, toolchain support and security features. Selection is a design decision. Changing the selected MCU is a high-impact change (P.6.2): no silent substitution is permitted (v2.3 §15.10).

## J.6 Firmware requirements

A firmware requirement is a requirement object (MOD-03) with firmware-specific attributes (v2.3 §9.6):

* operating mode;
* timing (deadline, period, latency);
* safety relevance;
* acceptance criterion and verification method;
* allocation to a software component or interface.

Firmware requirements are *derived* from system requirements, protection coordination, control methods and interface contracts. The derivation link is a trace edge, and an orphaned firmware behaviour is reported as REQ_TRACE_GAP.

**Interface contracts** (v2.3 §9.6) are first-class entities:

| Category | Fields |
|---|---|
| ADC / sensor input | signal ID, units, range, accuracy, bandwidth, sample rate, scaling, calibration, plausibility limits |
| PWM / gate drive | carrier frequency, resolution, dead time, polarity, update point, interlock, trip behaviour, safe default |
| Digital I/O | direction, active level, debounce, timing, isolation domain, safe state |
| BMS / CAN | message ID, signal encoding, units, timeout, counter/CRC, validity, fault reaction, protocol version |
| Ethernet / service | protocol, authentication, rate limits, update permissions |
| Inter-processor | ownership, atomicity, data age, synchronisation, timeout behaviour |

## J.7 Software architecture, HAL/BSP and drivers

![D17 — Firmware layered architecture. The protection path has an independent hardware trip that does not depend on software.](../img/D17_fw_layers.png){width=11.9cm}

**Layer rules.**

* Application and control code depend only on PEEP-defined HAL interfaces, never on vendor HAL types (v2.3 §9.8).
* The BSP implements the HAL for one MCU and board revision, and is partly generated from the allocation.
* Vendor SDKs are wrapped.

**Example HAL interface (illustrative C, part of the firmware architecture model).**

```c
/* hal_pwm.h — PEEP firmware HAL contract (version 1.0). Units in names; no vendor types. */
#include <stdint.h>
#include <stdbool.h>

typedef enum { HAL_PWM_OK = 0, HAL_PWM_ERR_RANGE, HAL_PWM_ERR_STATE, HAL_PWM_ERR_TRIPPED } hal_pwm_status_t;

typedef struct {
    uint32_t carrier_hz;          /* derived from inv.vsi2l.stage.f_sw */
    uint32_t deadtime_ns;         /* >= TC-11 requirement; hardware dead-time generator */
    bool     centre_aligned;      /* true: up-down counting */
    uint8_t  update_mode;         /* 0 = single update at counter max, 1 = double update */
    uint8_t  break_source_mask;   /* comparators / fault pins routed to break input */
} hal_pwm_config_t;

hal_pwm_status_t hal_pwm_init(const hal_pwm_config_t *cfg);
/* Write duty for 3 legs as Q15 (0..32767 = 0..100 %), latched at next update event.
   Must be called before t_latch - t_setup (timing budget TB-05). */
hal_pwm_status_t hal_pwm_set_duty_q15(const uint16_t duty_q15[3]);
hal_pwm_status_t hal_pwm_enable_outputs(void);         /* only from state READY->RUN transition */
void             hal_pwm_force_safe_state(void);        /* all gates OFF; callable from any context */
bool             hal_pwm_is_tripped(void);              /* hardware break latched */
hal_pwm_status_t hal_pwm_clear_trip(void);              /* only by fault manager after reset conditions */
```

```c
/* hal_adc.h — synchronised sampling contract */
typedef struct {
    int16_t i_a_raw, i_b_raw, i_c_raw;   /* simultaneous pairs per allocation */
    int16_t v_dc_raw;
    uint32_t timestamp_ticks;            /* PWM counter snapshot at trigger */
} hal_adc_frame_t;

typedef void (*hal_adc_frame_cb_t)(const hal_adc_frame_t *frame);   /* called from EOC ISR */
int  hal_adc_init_sync_to_pwm(uint32_t trigger_offset_ticks, hal_adc_frame_cb_t cb);
```

**Control function contract (v2.3 §9.5).** Each control function declares:

* inputs and outputs with units and scaling (Q-format or float);
* sample time;
* the update context (ISR or task);
* saturation and anti-windup behaviour;
* initialisation;
* fault response;
* the method or plant model it was designed from (a link to a G-14 run).

Its parameter set is a **control parameter set** entity: gains, limits and filter coefficients, each with units, the source run ID and approval. It is versioned with the design revision.

## J.8 Task and ISR model, ADC/PWM synchronisation and timing

**Execution classes (v2.3 §9.4).**

| Class | Priority | Responsibility | Timing evidence |
|---|---|---|---|
| Hardware trip path | none (hardware) | Comparator / DESAT / fault pin → PWM break | Measured propagation (bench), < 1 µs class (data requirement) |
| ADC EOC ISR (inner loop) | highest maskable | Read frame, plausibility, fast software protection, current control, compute duties | WCET (static + measured), jitter, sample-to-update delay |
| PWM update ISR (if used) | high | Shadow-register management, update scheduling | WCET |
| Outer-loop task | RTOS high | Voltage loop, power/energy management, limits | Period, deadline, response |
| Communication task | RTOS medium | CAN-FD BMS, Ethernet service | Timeout, bus load |
| Background | lowest | Logging, diagnostics, NVM | Bounded CPU, no interference |

RTOS API calls are never made from interrupts above the RTOS syscall priority (v2.3 §9.4).

![D19 — ADC/PWM synchronisation timing: sampling at the carrier peak, computing in the EOC ISR, and writing the shadow register before the next update event (values illustrative).](../img/D19_adc_pwm_timing.png){width=17.0cm}

**Sampling instant.** With centre-aligned PWM, sampling at the carrier peak or valley falls at the centre of a switching state. There the inductor current equals its switching-period average (the ripple midpoint) and switching transients are furthest away. The trigger offset accounts for the ADC sample-and-hold time and the sensor delay: t_trigger = t_peak − t_SH/2 − t_sensor (data from sensor and ADC). A non-zero sensor delay that is not compensated biases the measured current.

![D18 — Firmware task/ISR timing over one outer-loop period (illustrative budgets).](../img/D18_fw_timing.png){width=17.0cm}

## J.9 Timing and memory budgets

**Timing budget (illustrative for f_sw = 16 kHz single-update; the real values are derived after MCU selection: OD-009, v2.3 §12.14).**

| ID | Item | Definition | Budget (illustrative) | Evidence |
|---|---|---|---|---|
| TB-01 | PWM period | T_PWM = 1/f_sw | 62.5 µs | Configuration |
| TB-02 | ADC conversion | t_SH + t_conv for the slowest simultaneous pair | ≤ 1.5 µs | Datasheet + measurement |
| TB-03 | EOC → ISR entry | interrupt latency under worst-case competing interrupts | ≤ 0.5 µs | Static analysis + trace |
| TB-04 | Inner-loop ISR WCET | read, plausibility, control, duty compute | ≤ 18 µs (29 % CPU at 16 kHz) | Static WCET + measured max |
| TB-05 | Shadow write deadline | t_write < t_update − t_setup | slack ≥ 20 µs | Trace |
| TB-06 | Fast software trip | detect (sample) → safe state | ≤ 1 T_PWM + TB-04 | Fault injection |
| TB-07 | Hardware trip | comparator → gates off | < 1 µs (data requirement) | Bench measurement |
| TB-08 | Outer loop | period 1 ms; response | deadline 1 ms | RTOS trace |
| TB-09 | CAN-FD BMS timeout handling | message timeout → derating action | per BMS contract | Protocol test |
| TB-10 | CPU load total | Σ WCET·rate + tasks | ≤ 70 % (margin policy) | Measured |

The control delay of G-14 (T_d = 1.5·T_s) is consistent with TB-04/TB-05. Sampling at k, computing within the period and updating at k+1 gives one period of computation delay plus half a period of PWM hold delay.

**Memory budget.** Flash (code, constants, two image slots for A/B update), RAM (stacks per task with measured high-water marks, buffers, logs) and NVM (parameters, fault log ring, counters). Each is tracked with the build map file as evidence. Exceeding the margin raises MEMORY_BUDGET_EXCEEDED.

## J.10 State machines, control and protection partitions

**System state machine (from v2.3 §9.7, retained).**

| State | Entry condition | Allowed transitions |
|---|---|---|
| POWER_OFF | — | → SELF_TEST (aux power good) |
| SELF_TEST | aux power | → PRECHARGE (tests pass) · → FAULT_LATCHED |
| PRECHARGE | self-test OK, input present | → READY (V_dc ≥ threshold within t_pc) · → FAULT_LATCHED (timeout) |
| READY | precharge done | → NORMAL_AC · → BATTERY_MODE · → SHUTDOWN |
| NORMAL_AC | input OK, start command | → BATTERY_MODE (input lost) · → DERATED · → SHUTDOWN · → FAULT_LATCHED |
| BATTERY_MODE | input lost, battery OK | → RECHARGE (input back) · → DERATED (BMS limit) · → SHUTDOWN (end of discharge) |
| RECHARGE | input back | → NORMAL_AC |
| DERATED | limit active | → previous mode (limit cleared) · → SHUTDOWN |
| SHUTDOWN | command / end of discharge | → POWER_OFF |
| FAULT_LATCHED | protection trip | → SELF_TEST (reset conditions met + authorised reset) |

Every transition records guard, action, timeout, source and destination states, and the requirement references (v2.3 §9.7). Fault records include detection source, threshold, filter, response deadline, latching policy, reset conditions and diagnostic code. **Severity classes** are warning, controlled derating, controlled shutdown and immediate hardware trip. They are assigned from hazard analysis, not convenience.

**Partitioning.** Protection functions with fast deadlines are implemented in hardware, with software protection complementary. Control and protection share ADC data but run in separate software components, and protection has precedence through the fault manager. The NPC fault-shutdown sequence (outer devices off first, then inner after t_seq; WP4A §12.3) is a firmware requirement derived automatically from the topology's sequence constraint.

## J.11 Build configurations, toolchains, source control and static analysis

| Entity | Content |
|---|---|
| `fw.toolchain` | compiler, version, target flags, linker, SDK version, analyzer versions, container image digest, licence status |
| `fw.build_configuration` | target MCU and silicon revision, board revision (electrical design revision), product variant, feature flags, compiler options, linker script ref, memory map, optimisation level, calibration/config data ref |
| `fw.source_revision` | repository URL, commit SHA, submodule SHAs, dependency lock file hash, tag |
| `fw.build_run` (RECORD) | build configuration, source revision, toolchain, environment manifest, logs, outputs (ELF/HEX/BIN, map), hashes, reproducibility check result |
| `fw.analysis_run` (RECORD) | tool, rule set version, findings summary, deviations with approval |
| `fw.test_run` (RECORD) | level (UNIT, INTEGRATION, SIL, PIL, HIL), scenario, coverage, results, evidence |

**Builds.** Builds run in hermetic containers pinned by digest on remote agents. PEEP generates CMake-based builds where vendor IDE projects are not headless (REV §9.1). Reproducibility check: rebuilding the same inputs must give the identical binary hash, or the build is flagged BUILD_NOT_REPRODUCIBLE with a diff of environment manifests.

**Static analysis.** Cppcheck and clang-tidy run in CI. Coverity and VectorCAST run only where licence terms permit (REV §9.1). Rule-set versions are recorded. A required analysis that does not run blocks the pipeline (STATIC_ANALYSIS_BLOCKED, never a silent skip).

## J.12 Verification levels, artefacts, release, secure boot and update

| Level | PEEP role | Evidence |
|---|---|---|
| Unit (host) | Ingest results and coverage | test report, coverage (statement/branch; MC/DC where justified by risk) |
| Integration | Ingest | interface tests, timing traces |
| SIL | Run control code against a plant model (method or simulation template) | numeric comparison with control-method predictions |
| PIL | Target processor, no power hardware | WCET, numeric equivalence (fixed-point quantisation tests) |
| HIL | Through the lab agent: scenario sequencing and result capture only (RT Box JSON-RPC is non-deterministic and unfit for closed-loop control: REV §9.1) | scenario results, latency, fault response |
| Lab / system | MOD-13 test management | calibrated measurements |

**Firmware artefact and release.** A `fw.artifact` holds the image (ELF/HEX/BIN), map, symbols and an SBOM. Its manifest records source, toolchain, configuration, hashes, the unsigned image hash, the signing request reference and the signed image hash. A firmware release is an evidence package referencing approved build, analysis and test runs. It is cited by the design revision's release record.

**Secure boot and update (policy model; v2.3 §9.9).** The policy model records:

* the root of trust (MCU capability);
* image authentication (signature algorithm, key IDs: public keys only in PEEP);
* anti-rollback counter policy;
* A/B slots and health confirmation;
* rollback and power-loss recovery;
* debug lock policy with an authorised recovery procedure.

Signing happens only in the isolated signing service (HSM) after release approval (Q.6). CI never sees private keys.

## J.13 Interface definitions (I-16)

| Operation | Input | Output | Errors |
|---|---|---|---|
| `evaluate_mcu_candidates(rev, demands_ref)` | demands from J.3 | ranked feasible devices with allocation and budget results | `TARGET_CAPABILITY_MISMATCH` |
| `allocate_resources(rev, device@silicon_rev)` | demands | allocations or minimal conflict set | `RESOURCE_CONFLICT` |
| `generate_bsp_config(rev, allocation)` | allocation | header artefact (GENERATED) | — |
| `set_timing_budget(rev, budget)` / `check_timing(rev, trace_artifact)` | budget, measured trace | pass/fail per TB | `TIMING_BUDGET_EXCEEDED` |
| `register_build(rev, build_manifest)` | manifest from CI agent | build_run | `BUILD_NOT_REPRODUCIBLE` |
| `register_test_run(rev, results)` | results | test_run, evidence | `TEST_COVERAGE_GAP` |
| `prepare_firmware_release(rev, build_run, tests)` | approved runs | release evidence package (unsigned) | `REQ_TRACE_GAP` |
| `request_signing(release_pkg, approval)` | approval record | signing job reference | `APPROVAL_POLICY_VIOLATION` |

## J.14 Hardware ⇄ firmware change propagation

**Hardware → firmware.**

| Hardware change | Firmware impact (computed from trace links and instance graph) |
|---|---|
| Gate driver component changed | Driver propagation delay and skew change → TC-11 dead time → `hal_pwm_config_t.deadtime_ns` parameter → rebuild → timing and PWM tests stale |
| Current sensor changed | Gain and offset → scaling constants and plausibility limits → control parameter set → SIL/HIL tests stale |
| Schematic MCU pin moved | `pin_allocation` mismatch → allocation re-solve → BSP config regenerated → rebuild → driver integration tests stale |
| MCU device or silicon revision changed | Full allocation re-solve, errata review, toolchain, clock tree, timing budget, memory budget, BSP, all builds and tests (P.6.2) |
| f_sw changed | PWM period register, dead-time count, control delay and gains (G-14), ADC trigger offset, CPU load budget |
| Output frequency (variant) | Reference generator, filter-dependent control gains, protection thresholds; a separate variant build configuration |

**Firmware → hardware and verification.**

| Firmware change | Impact |
|---|---|
| Control gains changed | Stability evidence (G-14 run), SIL/HIL regression, possibly thermal (overshoot currents) |
| Protection threshold changed | Protection coordination (G-15), fault-injection tests, safety review (approval required) |
| PWM update mode single → double | Control delay halves (G-14), CPU load doubles (TB-04 × 2) → timing budget re-check |
| ADC sampling instant changed | Measurement-validity review, control tests |

## J.15 Firmware acceptance tests

| ID | Test | Expected |
|---|---|---|
| T-FW-01 | Allocate 2L demands on FIXTURE device catalogue | Feasible allocation; all PWM pairs on one advanced timer; ADC trigger from that timer |
| T-FW-02 | Require two independent trip groups on a device with one break input | RESOURCE_CONFLICT with minimal conflict set naming the break input |
| T-FW-03 | Erratum affecting ADC injected trigger without workaround | Allocation blocked |
| T-FW-04 | Move MCU pin in schematic | PIN_ALLOCATION_MISMATCH; re-solve proposed |
| T-FW-05 | Build twice from same inputs | Identical binary hash |
| T-FW-06 | Build with different compiler patch version | BUILD_NOT_REPRODUCIBLE with environment diff |
| T-FW-07 | Required static analysis unavailable | STATIC_ANALYSIS_BLOCKED; pipeline fails |
| T-FW-08 | Firmware behaviour without requirement trace | REQ_TRACE_GAP blocks release |
| T-FW-09 | Measured ISR WCET 21 µs vs budget 18 µs | TIMING_BUDGET_EXCEEDED |
| T-FW-10 | Change gate driver component | Impact report lists dead-time parameter, rebuild, PWM tests |
| T-FW-11 | CI job attempts to access signing key | Denied; security event |
| T-FW-12 | Signing request without release approval | APPROVAL_POLICY_VIOLATION |
| T-FW-13 | NPC topology instantiated | Fault-shutdown sequence requirement generated (outer before inner) |
| T-FW-14 | AI drafts a driver | Stored as proposal; cannot be built as release configuration without review |
