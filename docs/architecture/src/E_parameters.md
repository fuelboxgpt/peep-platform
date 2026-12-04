# Part E — Engineering parameter and operating-context model

## E.1 Definition versus instance

| Aspect | ParameterDefinition (knowledge, WP3) | ParameterInstance (design, WP3) |
|---|---|---|
| Identity | `<bindable_type_key>.<name>@<version>`, e.g. `port.dc_bus.v_dc@1.0.0` (AIB §5.2) | (design_revision, bindable, definition_version, context) (AIB ID-5) |
| Content | Quantity kind, canonical unit, value form, allowed range or enum, default behaviour and configurability, quantity identity, applicability, documentation, source | Value (typed by form), unit as entered, the five attributes, uncertainty, provenance, derivation run, missing-data reason |
| Lifecycle | Package lifecycle (DRAFT → PUBLISHED → DEPRECATED → RETIRED) | Follows its design revision (CONTENT kind) |
| Change | A new version; instances keep pointing at the old version until migrated | Edited only in DRAFT; frozen revisions immutable |

**Superseded v2.3 contracts (SUPERSEDED, with reason).** v2.3 §12.6 defines parameter identity by global keys such as `PE.INV.V_LL_RMS`, with a `scope` object and a per-value `revision_state` (DRAFT/REVIEW/APPROVED/SUPERSEDED/REJECTED). WP13 §13.3 uses `PARDEF:{domain}:{name}` and a status enum containing DERIVED and TBD. Both are superseded by AIB §8:

* object binding removes product semantics from identity;
* status values merge into the authoritative epistemic enum (AIB-D20);
* value-level revision state is recommended for deprecation, because values inherit their revision's lifecycle (OD-04, TBD with WP3 owner; gate GB).

## E.2 Value forms and data types

Value forms (AIB §8.4, AIB-D23, SOURCE-DERIVED):

| Form | Storage | Semantics | Power-converter example |
|---|---|---|---|
| SCALAR | `num` + unit | Single value | V_LL = 415 V |
| BOOLEAN | `bool_val` | Flag | `isolation_required` |
| ENUM | `enum_val` from definition option set | Selection | modulation ∈ {SPWM, SPWM_3H, SVPWM, DPWM60} |
| INTERVAL | `lo`, `hi`, inclusivity, unit | Range | V_dc ∈ [650, 800] V across envelope |
| TOLERANCED | nominal + asymmetric tolerance + kind (WORST_CASE, K_SIGMA) | Component values | C = 3.0 mF −10 %/+10 % |
| MIN_TYP_MAX | three values + test-condition reference | Datasheet values | V_CE(sat) at 25 °C / 150 °C |
| VECTOR | ordered list + index meaning | Harmonic spectrum, per-phase values | current harmonics h = 1…50 |
| CURVE | artefact reference with axes, interpolation, extrapolation policy | Characteristics | E_on(I, V, T_j) |
| STRUCTURED | JSON validated against a referenced schema | Bounded settings | overload profile table |
| SERIES | waveform artefact reference + channel metadata | Waveforms | i_A(θ), 720 samples |

**Numeric policy (ACCEPTED, v2.3 §13.3.2, §14.3).** Source values entered by humans are stored exactly as NUMERIC with the unit they were entered in, alongside the SI-normalised value. Computation uses float64. Acceptance comparisons always use a declared tolerance rule, never float equality. Rounding happens only at presentation.

## E.3 Dimensions, SI units and conversions

Every definition references a quantity kind with an SI dimension vector (L, M, T, I, Θ, N, J), a canonical unit and an optional display unit. For example voltage is M·L²·T⁻³·I⁻¹ with canonical unit V; temperature is Θ with canonical unit K, and an absolute-temperature display in °C needs an affine conversion.

| Rule | Behaviour |
|---|---|
| Entry with a compatible unit | Converted exactly where rational (kV → V); the conversion path is recorded where non-trivial |
| Entry with an incompatible unit | Rejected, `UNIT_DIMENSION_MISMATCH` (P-09) |
| Entry without a unit for a dimensional quantity | Rejected, `UNIT_REQUIRED`; dimensionless quantities declare unit "1" |
| Affine units | Absolute temperatures only; temperature differences use K and convert without offset |
| Per-unit or ratio quantities | Dimensionless with a declared base (e.g. `pu_base: port.ac_3ph.v_ll_rms`) |

The unit library is decision OD-02 (TBD, owner WP3, gate GB). The candidate is Pint at the boundary with plain SI floats in kernels (REV §7.3).

## E.4 Tolerance, uncertainty and nominal/minimum/maximum values

Three distinct concepts are kept apart.

1. **Range of operation.** An INTERVAL or an envelope variable describes conditions the product must handle, for example input voltage −10 %/+10 %. This is not uncertainty.
2. **Tolerance.** A TOLERANCED or MIN_TYP_MAX value describes manufacturing or datasheet spread of a part, for example a capacitor ±10 % or R_DS(on) max at 150 °C.
3. **Uncertainty.** An uncertainty object on a value describes knowledge limits: measurement uncertainty, model error or digitisation error, with its kind (interval, standard uncertainty with coverage factor, distribution).

**Propagation policy (PROPOSED, REV §7.3, R-13).** The first phases use interval and worst-case corner analysis. It is deterministic, explainable and standard for derating. A method declaring `uncertainty: CORNERS` is evaluated at the combinations of input bounds selected by the method's monotonicity declaration (for example maximum R_DS(on) and maximum current for maximum loss). Monte Carlo comes later for tolerance-stack questions. Linearised (GUM-style) propagation is never the default, because it misleads on non-linear models such as thermal runaway.

## E.5 Operating-point vectors and contexts

An OperatingContext of kind OPERATING_POINT is a vector of operating-variable values. The variables are themselves parameter definitions with bindable type `context` (AIB §9.3):

| Variable | Definition key | Unit | Notes |
|---|---|---|---|
| Load (active) | `context.load_p` | 1 (fraction of rated) | Separate from apparent load |
| Load (apparent) | `context.load_s` | 1 | |
| Power factor | `context.pf` | 1, signed | Sign convention: leading negative (declared in definition) |
| Input voltage | `context.v_in_ll` | V | |
| Input frequency | `context.f_in` | Hz | |
| Output voltage set-point | `context.v_out_set` | V | Only where adjustable |
| Ambient temperature | `context.t_amb` | °C (affine) | |
| Coolant temperature | `context.t_coolant` | °C | Where applicable |
| Battery SOC | `context.soc` | 1 | |
| Battery terminal voltage | `context.v_bat` | V | Derived from SOC by the battery method where a model exists |
| Battery temperature | `context.t_bat` | °C | |
| Operating mode | `context.mode` | enum | NORMAL_AC, BATTERY, RECHARGE, BATTERY_LIMITED, FAULT (v2.3 §1.3) |
| Overload phase | `context.overload_phase` | enum/STRUCTURED | Per overload profile |
| Altitude | `context.altitude` | m | Where applicable |

**OP-001…OP-010 (PROPOSED, AIB §9.4, AIB-D13).** The ten WP3 §3.2 points are retained as named points of ENV-INV-001 with legacy keys. OP-008 is defined by its source as "full load, battery mode" (load 100 %, mode BATTERY; battery voltage/SOC, ambient and PF TBD). Revision 3.0 does not equate "full load" with WP1 §1.2's "rated load" (OI-009; S1 Q-14).

## E.6 Envelopes and context generation

An envelope holds variable ranges, generators and named points. The generators are:

* CORNERS: the 2^n combinations of range bounds, filtered by declared exclusions such as "mode BATTERY ⇒ V_in irrelevant";
* SWEEP: a grid over selected variables;
* NAMED: explicit points;
* PROFILE: a weighted mission profile for energy efficiency.

Each generated context records its generator and parent envelope version. Re-generation with the same envelope version and generator settings gives identical context keys, so results stay comparable across runs.

## E.7 Time-dependent and waveform data

Time series, waveforms and spectra are SERIES or VECTOR values stored as artefacts:

* Parquet for computed waveforms, HDF5 for large simulation or measurement data;
* channel metadata: quantity, unit, time base, sample rate, window, processing method (v2.3 §7.6);
* a summary row in PostgreSQL: RMS, average, peak, the governing sample and the hash.

Method outputs above about 1,000 values go to columnar artefacts, while summary metrics stay in rows (REV §8.1).

## E.8 Derived and measured parameters; source and evidence

The attribute relationship matrix (AIB §8.3, SOURCE-DERIVED from WP2 §2.3 and WP12 §12.6) is enforced by WP3 on every write. It is partly expressed as database CHECKs (S1 §6.4).

| Behaviour | Configurability | Permitted status | Additional rule |
|---|---|---|---|
| INPUT | FIXED, SELECTABLE, ENTERED | UNKNOWN, ASSUMED, SPECIFIED, VERIFIED | SPECIFIED requires a requirement, standard or accountable user as source |
| DERIVED | NOT_SETTABLE | UNKNOWN, CALCULATED, SIMULATED, VERIFIED; ASSUMED only as a recorded override | Non-UNKNOWN requires `derivation_run_id` |
| DESIGN_VARIABLE | ENTERED, SELECTABLE | UNKNOWN, ASSUMED, SPECIFIED | Optimiser output arrives only as a proposal |
| CONSTRAINT (limit value) | FIXED, ENTERED, NOT_SETTABLE (read-through) | ASSUMED, SPECIFIED, VERIFIED | Must be referenced by a constraint, else warning |
| MEASURED | NOT_SETTABLE | UNKNOWN (planned), MEASURED, VERIFIED | Requires evidence with instrument and calibration context |

**Provenance kinds:** REQUIREMENT, USER_ENTRY, STANDARD, DATASHEET, ENGINEERING_RULE, PACKAGE_DEFAULT, CALCULATION, SIMULATION, MEASUREMENT, ADOPTED_PROPOSAL, each with a `source_ref`. VERIFIED requires linked evidence that passed its acceptance criterion.

## E.9 Parameter binding

**Canonical binding policy (AIB §8.5, PROPOSED):**

| Quantity class | Binds to | Examples |
|---|---|---|
| Interface quantities | PortInstance | `port.dc_bus.v_dc` at `sys/inverter[1]:DC_IN`; AC voltage, current, PF, frequency at `:AC_OUT`; rated product power at `sys:AC_OUT` (root ports: OI-031, S1 Q-05) |
| Node quantities | NetInstance | dv/dt of `#MID[A]`; potential of a floating gate net |
| Element quantities | DesignObject | Losses, T_j, ratings, leg RMS current, stage settings f_sw, t_dead, modulation |

**Duplicate-quantity rule.** A write is rejected with `DUPLICATE_QUANTITY_BINDING` if another instance in the same revision and context binds a definition with the same `quantity_identity` to an overlapping electrical location under a different bindable type (N-05). Two ports on the same nets, such as the DC link's `:DC_2W` and the inverter's `:DC_IN`, may both carry `port.dc_bus.v_dc`. Their consistency is an equality constraint, not a duplicate.

**Override precedence.** v2.3 §12.6 defines family default < product default < variant override < revision value < operating-point value. In the snapshot model this becomes:

* package default (PACKAGE_DEFAULT provenance);
* then the design revision value (DESIGN_WIDE context);
* then the context-specific value (OPERATING_POINT).

Variant-level defaults are realised by copying the variant's base revision. The refinement is recorded in DR-012. Conflicting SPECIFIED values for the same key are impossible by the unique key. Conflicting *sources* (two requirements implying different values) raise `REQUIREMENT_CONFLICT` for resolution. Last-write-wins is prohibited (v2.3 §12.6).

## E.10 Conditional applicability

A definition may declare an applicability predicate, for example `rec.pwm.f_sw` applies only when the rectifier topology is active (v2.3 §3.1: "do not require PWM frequency for a passive diode bridge"). Applicability is evaluated with K3 logic (D.5):

| Applicability | Effect |
|---|---|
| F | Instances are not created and requests are rejected with `PARAM_NOT_APPLICABLE` |
| U | Requests are allowed but dependent evaluations return UNKNOWN |
| T | The parameter is required wherever a consuming method or constraint needs it |

## E.11 Dependency and invalidation

A parameter's dependents are:

* the method bindings that consume it (instance graph);
* the constraint instances that reference it;
* trace links (requirement allocations, decisions, schematic or firmware references).

Changing a value in DRAFT does three things:

1. It records the change.
2. It computes impact: re-derives the instance graph if applicability or structure changed, takes the downstream closure and adds trace-graph successors.
3. It marks dependents stale by content hash, all in one transaction with the outbox event (v2.3 §13.7).

Staleness is content-based: a result is current if and only if its input snapshot hash, method version and runtime pins equal those of the current state.

## E.12 Validation and status lifecycle

Validation layers V1–V9 (v2.3 §3.4) map to owners:

| Layer | Check | Owner |
|---|---|---|
| V1 | Data type | WP3 |
| V2 | Unit | WP3 |
| V3 | Range or enum | WP3 |
| V4 | Formula/method precondition | WP5 |
| V5 | Engineering rule | WP5 evaluator |
| V6 | Cross-domain | WP5 + domain modules |
| V7 | Simulation | MOD-12 |
| V8 | Physical | MOD-13 |
| V9 | Compliance | MOD-13 + compliance authority |

An epistemic status changes only by an explicit command with provenance. CALCULATED becomes VERIFIED only through evidence acceptance, never automatically.

## E.13 Legacy key mapping (OD-05) and the backup-time pair

The OD-05 legacy key register (CP §4, PROPOSED) is retained as knowledge-level data with grammar-validated path-pattern selectors. Resolved typed references live in a revision-scoped import resolution table (S1 §6.6, which corrects CP §6).

`BACKUP_T` and `PE.BAT.AUTONOMY` are **not merged**:

| Quantity | Mapped to | Behaviour / status |
|---|---|---|
| System backup duration (the requirement) | `system.backup_duration` on `sys` | INPUT, SPECIFIED, 3,600 s |
| Battery autonomy (the capability) | `battery.autonomy` on `sys/battery[1]` | DERIVED, UNKNOWN until a battery method and data exist |

They are linked by the HARD DERIVED-allocation constraint autonomy ≥ backup_duration, with INV-TST-011 as the verification allocation. The context for the requirement (OP-008 or another kind) and the load basis remain OPEN (OI-009).

## E.14 Worked example — parameters of a 2L VSI stage

Values are illustrative unless sourced. FIXTURE marks study values for this example only.

| Path | Definition | Context | Behaviour / config / status | Value | Provenance |
|---|---|---|---|---|---|
| `sys/inverter[1]:AC_OUT` | `port.ac_3ph.v_ll_rms` | DESIGN_WIDE | INPUT / ENTERED / SPECIFIED | 415 V | REQUIREMENT (WP3 §3.1) |
| `sys/inverter[1]:AC_OUT` | `port.ac_3ph.f_out` | DESIGN_WIDE | DERIVED / NOT_SETTABLE / CALCULATED | 50 Hz | from `config.output_frequency` (SPLIT mapping, CP §4.6) |
| `sys/inverter[1]:AC_OUT` | `port.ac_3ph.pf` | OP-005 | INPUT / ENTERED / UNKNOWN | — | missing-data reason: OI-002 |
| `sys/inverter[1]:AC_OUT` | `port.ac_3ph.pf` | STUDY-OP-005-PF095 (separate study context) | INPUT / ENTERED / ASSUMED | 0.95 | FIXTURE, USER_ENTRY |
| `sys/inverter[1]:DC_IN` | `port.dc_bus.v_dc` | OP-005 | DERIVED / NOT_SETTABLE / UNKNOWN | — | needs DC-link source method (S1 Q-12) |
| `sys/inverter[1]` | `inv.vsi2l.stage.f_sw` | DESIGN_WIDE | DESIGN_VARIABLE / ENTERED / ASSUMED | 16 kHz | FIXTURE |
| `sys/inverter[1]` | `inv.vsi2l.stage.modulation` | DESIGN_WIDE | INPUT / SELECTABLE / SPECIFIED | SVPWM | USER_ENTRY |
| `sys/inverter[1]` | `inv.vsi2l.stage.m_a` | OP-005 | DERIVED / NOT_SETTABLE / CALCULATED | 0.904 | run `dc.min_voltage_2l` |
| `…/leg[A]/S_hi` | `pos.switch.v_block_rated` | DESIGN_WIDE | CONSTRAINT / NOT_SETTABLE / SPECIFIED | read-through | DATASHEET (lockfile D) |
| `…/leg[A]/S_hi` | `pos.switch.t_j` | OP-005 (SOLVER_RESULT) | DERIVED / NOT_SETTABLE / CALCULATED | 118.3 °C | run SG-ET (FIXTURE device) |
| `sys/inverter[1]#MID[A]` | `net.switching.dv_dt_max` | ENVELOPE_AGGREGATE | DERIVED / NOT_SETTABLE / UNKNOWN | — | needs device switching data |

The PF row shows the pattern for exploring an UNKNOWN requirement without corrupting it. The product value at OP-005 stays UNKNOWN. A separately keyed study context (same operating variables plus PF = 0.95) carries an ASSUMED value with FIXTURE provenance, so the unique parameter key is respected. Freeze precondition P5 lists every ASSUMED value.
