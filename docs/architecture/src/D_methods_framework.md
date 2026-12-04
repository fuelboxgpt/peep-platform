# Part D — Engineering knowledge and model framework

## D.1 Why a formula registry is not enough (evaluation of the Review's criticism)

The Independent Review argues that the scalar formula is too small a knowledge unit (REV §1, §7.1). Revision 3.0 tests the argument against the physics of the reference product and **accepts it** (DR-007, PROPOSED).

| Engineering reality | Consequence for a formula + DAG model | Consequence for the framework |
|---|---|---|
| Semiconductor loss depends on T_j, and T_j depends on loss | A cycle, which a DAG forbids or hides | Solver groups (strongly connected components) with declared convergence |
| Device stress depends on switching-cycle-resolved current over the fundamental, which depends on modulation, PF and m | A line-current formula (139 A) does not size a device | Waveform models as intermediate products (REV §7.4) |
| Every result is needed across many operating points | One node per (formula, point) gives graphs of 10⁵ nodes | Methods vectorise over a context axis; graph nodes are per method binding |
| Applicability changes graph shape (a diode bridge has no f_sw; NPC has two device roles per leg) | Hand-authored edges become wrong when topology changes | The instance graph is derived from bindings and applicability |
| Discrete choices (MPN, parallel count, core size) | Root-finding does not apply | Enumeration with hard-constraint pruning, then Pareto |
| Coefficients valid only in a domain (Steinmetz, curves) | Silent extrapolation | Validity domain checked per context, giving OUT_OF_MODEL_RANGE |

The governance machinery of v2.3 is retained: versioning, test vectors, provenance and approval. What changes is the unit it governs, now the method package.

## D.2 Model taxonomy

The framework must carry every model kind the assignment lists, under one contract.

| Kind | Representation | Execution | Typical fidelity | Example (method key) |
|---|---|---|---|---|
| Scalar equation | Pure function over typed quantities | Direct, vectorised | L1 | `ac.three_phase_current` |
| Equation system | Residual function F(x; p) = 0 | Newton / Broyden (`scipy.optimize.root`) | L1–L2 | `rec.six_pulse_with_overlap` |
| Iterative design procedure | Procedure with an internal loop and a stopping rule | Inside method; iterations reported | L1–L2 | `mag.inductor_design` (core search, D.14.3) |
| Multi-operating-point calculation | Function vectorised over a context axis | NumPy broadcasting | any | every method declares `axis: context` |
| Waveform-based model | Produces sampled waveforms over one fundamental period (N samples) as an artefact plus derived statistics | Vectorised | L2–L3 | `wave.2l_carrier_based` (G-07) |
| Coupled electro-thermal model | A solver group formed from two or more methods in a cycle | Fixed point with relaxation, fallback Broyden | L3 | SG-ET (G-08) |
| Optimisation procedure | Design variables, objectives, hard constraints | Enumeration + pruning + Pareto (continuous optimisers later) | depends on inner models | `search.device_selection` |
| Constraint evaluation | Neutral AST → three-valued result + margin | Evaluator library (OD-01) | — | TC-01…TC-12 |
| Lookup table / datasheet curve | Curve artefact with typed axes, units, interpolation and extrapolation policy | Interpolator | L3 (datasheet) | `E_on(I, V, T_j, R_g)` |
| Numerical solver (ODE / transient) | State-space or thermal network ODE | `solve_ivp` with tolerances | L4 | `thermal.foster_transient` |
| Simulation-backed model | Simulation template + probe map; executed by an external tool | Job via MOD-16 | L5 | `sim.plecs_2l_thermal` |
| Empirical / measured model | Fitted coefficients with fit data, residuals and validity domain | Direct | L3/L6-derived | `cap.esr_vs_f_T` fit |
| Surrogate model (later) | Trained on simulation sweeps; valid only inside the training envelope | Direct | marked SURROGATE | REV §13.3 |

## D.3 The Method/Model Package

A **method package** is one versioned unit of executable engineering knowledge. A **knowledge package** of type METHODS (for example `methods.losses@1.1.0`) contains one or more method packages, each with its own semantic version (`loss.conduction_generic@1.3.0`). The design revision pins both: the package in lockfile section A and the resolved method in section C (AIB §7.1).

### D.3.1 Manifest (normative structure)

```yaml
method: loss.conduction_generic          # key: <domain>.<name>
version: 1.3.0                            # SemVer, behavioural change class (D.9)
package: methods.losses@1.1.0
owner: WP5 / power-electronics domain owner
status: PUBLISHED                         # DRAFT | PUBLISHED | DEPRECATED | RETIRED
kind: WAVEFORM_DERIVED                    # D.2 taxonomy
fidelity: L3
applies_to:                               # structural binding (WP4A §13.2)
  object_type: pos.switch
  roles: [CONTROLLED_SWITCH]
axis: context                             # vectorised over operating contexts
inputs:
  - name: i_dev                           # waveform artefact from wave.2l_carrier_based
    definition: pos.switch.i_waveform
    bind: self
    form: SERIES
    required: true
  - name: duty
    definition: pos.switch.conduction_duty_waveform
    bind: self
    form: SERIES
  - name: v_ce0
    source: component_curve               # read-through from lockfile D
    curve: vce_vs_ic_tj
    axes: {I: A, T_j: degC}
  - name: t_j
    definition: pos.switch.t_j
    bind: self
    form: SCALAR
    coupling: SG-ET                       # declares participation in a solver group
outputs:
  - name: p_cond
    definition: pos.switch.p_cond
    unit: W
    form: SCALAR
    behaviour: DERIVED
dimensional_signature: "p_cond[W] = f(i[A], v[V], T[K])"
applicability: '{"op":"eq","args":[{"param":"reverse_path_impl","bind":"self"},{"enum":"CO_PACKED_DIODE"}]}'  # neutral AST (OD-01)
assumptions:
  - Switching-cycle-averaged conduction (f_sw >> f1)
  - Device on-state characteristic from curve at T_j (no dynamic saturation)
validity_domain:
  i_dev: {max_curve_axis: true}           # beyond curve range -> OUT_OF_MODEL_RANGE
  t_j: {min: -40 degC, max: curve_max}
numerical_policy:
  dtype: float64
  waveform_samples: {min: 360, default: 720}
  interpolation: {method: LINEAR, extrapolation: FORBIDDEN}
  reproducibility_class: DETERMINISTIC
  tolerance: {rel: 1.0e-9, abs: 1.0e-6 W}
uncertainty: {method: CORNERS, corners_from: [curve.min_typ_max]}
preconditions: [i_dev.samples == duty.samples]
postconditions: [p_cond >= 0]
evidence_requirements:
  validation_cases: [VC-LOSS-001 PLECS thermal cross-check, VC-LOSS-002 vendor calculator]
test_vectors: tests/vectors/loss_conduction_generic_1.3.0.json
implementation:
  module: peep_methods.losses.conduction:compute
  wheel_sha256: "…"
  signature: "…"
```

### D.3.2 Required fields and their semantics

| Field | Rule |
|---|---|
| Identity and version | `method@semver` is immutable once PUBLISHED; the wheel hash binds the implementation |
| Inputs / outputs | Each one is typed by parameter definition, binding (`self`, `parent`, `port:NAME`, `net:NAME`, `child:slot[*]`) and value form. Global keys are not allowed (C-4) |
| Typed parameter definitions | Units and dimensions come from the definition; the method declares only a compatible unit (checked at load, D.4) |
| Operating-context requirements | Context kinds accepted, and context variables read (for example `t_amb`, `mode`) |
| Dependencies | Implicit through inputs and outputs. Explicit dependencies are allowed only for non-value relations (applicability) |
| Pre- and postconditions | Expressions in the evaluator language; a violation gives `PRECONDITION_FAILED` or `POSTCONDITION_FAILED` and the result ERROR |
| Constraints | Methods may emit constraint definitions (for example a curve-range check); they are evaluated by MOD-06 |
| Solver requirements | For coupled methods: unknowns, residual definition, initial guess policy, tolerance, iteration budget, relaxation |
| Convergence criteria | ‖x_{k+1} − x_k‖_∞ ≤ tol_abs + tol_rel·‖x_k‖_∞ AND ‖F(x)‖_∞ ≤ tol_res, both per context |
| Numerical tolerances | Used for vector comparison and reproducibility claims |
| Units and dimensions | SI internally; the dimensional signature is verified at publication |
| Uncertainty and sensitivity | Declared method (NONE, INTERVAL, CORNERS, MONTE_CARLO) and outputs (bounds, governing corner) |
| Validity domain | Per-input ranges; checked per context; violations flagged OUT_OF_MODEL_RANGE (result kept but marked, never silently clamped) |
| Model fidelity | L0–L6 label carried by every output |
| Evidence requirements | Validation cases required before PUBLISHED for safety- or rating-critical methods |
| Test vectors | Normal, boundary, negative, dimensional-mutant and singular cases, with independent reference results |
| Reproducibility and provenance | Reproducibility class: DETERMINISTIC, DETERMINISTIC_PLATFORM (BLAS-dependent within tolerance), or STOCHASTIC (seed recorded). Source references with editions |

## D.4 Typed signatures, units and vectorisation

**Quantities.** Values cross module boundaries as typed quantities: SI magnitude, unit and dimension vector. Inside a method kernel they are plain float64 NumPy arrays in SI, for speed (REV §7.3). Dimensional checking happens once, at publication and load: the method's declared dimensional signature is checked against the parameter definitions it binds. A mismatch blocks publication with `EXPR_DIMENSION_ERROR`. Values entered in non-SI units (kV, µs, °C) are converted at the boundary by the unit library chosen under OD-02 (TBD; Pint is the candidate, AIB §19).

**Affine units.** Temperature is the only affine quantity in scope. Absolute temperatures convert with an offset (°C ↔ K); temperature differences do not. Definitions declare `quantity_kind: temperature` or `temperature_difference` to prevent the classic error (CP §2.6 amendment V7, S1 §4.8).

**Vectorisation.** A method receives arrays shaped `(n_contexts, …)` and must not loop over contexts in Python. Outputs carry a per-context status vector:

| Status | Meaning |
|---|---|
| OK | Computed |
| UNKNOWN_INPUT | At least one required input UNKNOWN in this context |
| NOT_APPLICABLE | Applicability FALSE in this context |
| OUT_OF_MODEL_RANGE | Computed outside the declared validity domain; value kept, flagged |
| NOT_CONVERGED | Solver group did not converge in this context |
| ERROR | Precondition, postcondition or numerical fault |

Non-convergence at one context never hides convergence at another (REV §7.2).

## D.5 Applicability, validity and three-valued logic

**Applicability** decides whether a method or constraint applies at all. It is a predicate in the neutral AST. **Validity** decides whether a computed value can be trusted in a context. Both are evaluated by the single evaluator library (C-5) with three-valued logic plus ERROR (S1 §4.8, PROPOSED amendment to CP §2.6):

| a | b | NOT a | a AND b | a OR b | a IMPLIES b |
|---|---|---|---|---|---|
| T | T | F | T | T | T |
| T | F | F | F | T | F |
| T | U | F | U | T | U |
| F | T | T | F | T | T |
| F | F | T | F | F | T |
| F | U | T | F | U | T |
| U | T | U | U | T | T |
| U | F | U | F | U | U |
| U | U | U | U | U | U |
| E | any | E | E | E | E |

An UNKNOWN applicability blocks execution and gives `STRUCTURE_UNDETERMINED` or `APPLICABILITY_UNKNOWN`, unless the definition declares `on_unknown: ACTIVATE` (conservative branch, for example TC-10 isolation). ERROR absorbs everything, so a fault is never masked as FAIL or UNKNOWN (G5).

## D.6 Numerical solvers and convergence

| Solver | Use | Parameters recorded | Failure states |
|---|---|---|---|
| Direct evaluation | Explicit methods | — | ERROR on non-finite |
| Fixed-point with relaxation | Weakly coupled loops (SG-ET) | relaxation ω ∈ (0,1], tol_abs, tol_rel, max_iter, initial guess policy | NOT_CONVERGED, DIVERGED |
| Broyden / Newton (`scipy.optimize.root`, `hybr`) | Stiff coupling or slow fixed-point convergence | Jacobian policy, tolerances, max_fev | NOT_CONVERGED |
| Bracketing root (`brentq`) | Scalar design equations (for example time to battery cut-off) | bracket, xtol | NO_BRACKET |
| ODE (`solve_ivp`, BDF/Radau for stiff) | Transient thermal, precharge, battery discharge | rtol, atol, max_step, events | INTEGRATION_FAILED |
| Enumeration + pruning | Discrete design choices | candidate set hash, pruning rules | EMPTY_FEASIBLE_SET |

**Fixed-point iteration for a solver group.** For unknowns x (for example the junction temperatures of a position) and a map Φ built from the group's methods:

$$x_{k+1} = x_k + \omega\,\big(\Phi(x_k) - x_k\big), \qquad 0 < \omega \le 1$$

Convergence is declared when

$$\lVert \Phi(x_k) - x_k \rVert_\infty \le \tau_{abs} + \tau_{rel}\lVert x_k \rVert_\infty .$$

Local convergence requires the spectral radius of the relaxed Jacobian to be below 1:

$$\rho\big((1-\omega)I + \omega J_\Phi(x^{*})\big) < 1 .$$

For the electrothermal loop this means ω·R_th·∂P/∂T_j < 1 approximately. Physically, the incremental loss rise per kelvin, multiplied by the thermal resistance, must stay below one, or the device is in **thermal runaway**. Non-convergence is then a real engineering finding, not a numerical nuisance. The runner reports the residual history so that an engineer can tell runaway (residual growing) from slow convergence (residual decaying slowly) (Figure D29; TV-G08-N1).

**Fallback.** After `k_fp` fixed-point iterations without monotone residual decrease, the runner switches to Broyden on the residual function F(x) = Φ(x) − x and records the switch.

## D.7 Constraint evaluation

Constraint expressions are typed ASTs evaluated per context. Their result mapping follows S1 §4.8 (PROPOSED):

| Condition | Result |
|---|---|
| Applicability F | NOT_APPLICABLE |
| Applicability U and `on_unknown` ≠ ACTIVATE | UNKNOWN |
| Expression T | PASS, with margin = slack in the declared unit (margin 0 is PASS) |
| Expression F | FAIL, with margin < 0 |
| Expression U | UNKNOWN |
| Expression E, or an upstream NOT_CONVERGED or ERROR | ERROR |

The aggregation to assessment follows AIB §6.2: INFEASIBLE > INCOMPLETE > FEASIBLE. The **governing context** of an ENVELOPE_AGGREGATE result is the arg-max or arg-min, with ties broken by canonical context key.

## D.8 Lookup tables and datasheet curves

Curves are artefacts (Parquet) with:

* typed axes and units, for example E_on(I_C [A], V_CE [V], T_j [°C], R_g [Ω]);
* the source datasheet revision, page and figure;
* digitisation method and uncertainty;
* the interpolation method per axis (LINEAR, LOG, SPLINE);
* the extrapolation policy: FORBIDDEN by default, CLAMP or LINEAR only by declaration (AIB §8.4).

Test conditions are typed (T_j, V_dc, I_c, R_g, V_GE), never free text, so a method can select the right curve (REV §8.1).

**Scaling rule for switching energy.** When a datasheet gives E_sw at (I_ref, V_ref, T_ref, R_g,ref), the default linear scaling used by `loss.switching_generic` is

$$E_{sw}(i, V, T_j) = E_{sw,ref}\,\frac{i}{I_{ref}}\left(\frac{V}{V_{ref}}\right)^{k_v}\big(1 + \alpha_E (T_j - T_{ref})\big)$$

Here k_v (often near 1–1.4) and α_E are device-specific and must come from data. They are validity-limited assumptions, and the method marks contexts outside the curve's (i, V) range as OUT_OF_MODEL_RANGE.

## D.9 Versioning, change classes and reuse

| Class | Allowed change | Proof required | Auto-adoption by a new draft? |
|---|---|---|---|
| PATCH | No numerical change beyond declared tolerance (bug fix with identical vectors, documentation) | All previous vectors pass within tolerance | Yes (lockfile diff still recorded) |
| MINOR | New optional outputs or inputs with defaults that reproduce old behaviour; wider validity domain | Old vectors pass; new vectors added | Only with an impact report |
| MAJOR | Any change of results, required inputs or semantics | New vectors; validation cases re-run | Requires change request and re-evaluation |

The publication pipeline runs the previous version's vectors against the new implementation and rejects an under-declared class (REV §7.3; consistent with WP4A §15.2 for topologies). **Reuse.** Methods bind to object types and roles, so `loss.conduction_generic` serves 2L VSI positions, NPC positions, AFE positions and DC–DC switches unchanged (WP4A §8.7, §9.8).

## D.10 Verification and validation of methods

Each method version has two kinds of evidence:

* **Verification (did we implement the equations right?).** Golden vectors computed independently; property tests (dimensional invariance, monotonicity, symmetry); negative tests; independent-oracle comparison. Example: the closed-form DC-link ripple-current and conduction-loss expressions are checked against waveform integration (Appendix B, TV-G03-003, TV-G07-001/002).
* **Validation (is the model right for the physics?).** Cross-tool validation cases (PLECS thermal model, vendor loss calculator, FEMM for magnetics) and correlation with measured data from the calibration product, each recorded as a validation case on the method version with its tolerance agreed in advance.

The model validation matrix (Part T) lists every method, its fidelity, vectors, validation cases and status.

## D.11 Resolution, planning and execution

### D.11.1 Method resolution

For each analysis key bound by a topology (WP4A §13.1), the resolver finds candidate methods whose `applies_to` matches and whose applicability is not F. The resolution mode follows AIB §13.2:

| Mode | When | Record |
|---|---|---|
| FIXED_BY_TOPOLOGY | The topology names exactly one method | `method_resolution(mode=FIXED_BY_TOPOLOGY)` |
| AUTO_SINGLE_CANDIDATE | Exactly one candidate qualifies | Recorded with the candidate set hash |
| ENGINEER_SELECTED | Several candidates qualify | Requires an engineer's selection record; otherwise METHOD_BINDING_UNRESOLVED (N-11) |

Resolutions are CONTENT of the design revision and are pinned in lockfile C. They are created only in DRAFT (S1 §7.2).

### D.11.2 Planning algorithm

```text
function plan(revision R, requested_outputs O, envelope E):
    snapshot  = load_snapshot(R)                       # immutable, hashed
    bindings  = resolved_method_bindings(R)            # lockfile C
    nodes, edges = {}, {}
    queue = O
    while queue not empty:
        q = queue.pop()                                # (definition, bindable)
        m = producer_of(q, bindings)                   # method binding producing q
        if m is None:
            if q.behaviour in {INPUT, DESIGN_VARIABLE, CONSTRAINT}: continue   # leaf
            raise METHOD_BINDING_UNRESOLVED(q)
        app = evaluate_applicability(m, snapshot)      # K3
        if app == F: mark NOT_APPLICABLE(q); continue
        if app == U and not m.on_unknown_activate: mark APPLICABILITY_UNKNOWN(q); continue
        nodes.add(m)
        for i in m.inputs_bound(snapshot):
            edges.add(i -> m); queue.push(i)
        for o in m.outputs_bound(snapshot): edges.add(m -> o)
    sccs = tarjan(nodes, edges)
    for c in sccs where |c| > 1 or has_self_loop(c):
        if not all(n.coupling_declared(c.group_id) for n in c): raise DEPENDENCY_CYCLE(c)
        replace c by SolverGroup(c, policy=merge_policies(c))
    order = topological_sort(condensed_graph)
    return Plan(order, contexts=generate_contexts(E), hash=H(snapshot, bindings, E))
```

**Complexity.** Tarjan's algorithm is O(V + E). V scales with method bindings times design objects, not with contexts: about 40 methods × 30 objects gives roughly 10³ nodes for a three-stage converter. The NFR-005 target is therefore met with margin.

### D.11.3 Execution algorithm

```text
function execute(plan P):
    ctx = P.contexts                                   # arrays (n_ctx,)
    for node in P.order:
        inputs = gather(node, ctx)                     # arrays + status vectors
        if node is SolverGroup:
            x = initial_guess(node, inputs)
            status = full(n_ctx, RUNNING)
            for k in 1..node.max_iter:
                phi = evaluate_members(node, x, inputs)        # vectorised
                r = max_abs(phi - x, axis=members)
                x = where(status == RUNNING, x + w*(phi - x), x)
                status = where(r <= tol(x), CONVERGED, status)
                if all(status != RUNNING): break
                if diverging(r_history): switch_to_broyden(node, unconverged contexts)
            status = where(status == RUNNING, NOT_CONVERGED, status)
            write(node.outputs, x, status, residual=r, iterations=k)
        else:
            out, status = node.method.compute(inputs)  # vectorised kernel
            status = combine(status, inputs.status)    # UNKNOWN/ERROR propagation
            write(node.outputs, out, status)
        check_validity_domain(node, ctx)
    evaluate_constraints(P)                            # D.7
    persist_run(P)                                     # manifest, Parquet outputs, hashes
```

**Status propagation.** An output is UNKNOWN_INPUT if any required input is UNKNOWN in that context. It is ERROR if any input is ERROR or NOT_CONVERGED. It is OUT_OF_MODEL_RANGE if computed outside the validity domain: the value is kept, and the flag propagates to dependents as a warning.

![D08 — Method/Model Package execution architecture. The planner derives the instance graph from lockfile-pinned bindings. SCCs become solver groups. Results are RECORD kind.](../img/D08_method_exec.png){width=17.0cm}

![D13 — Engineering calculation execution flowchart with explicit failure exits.](../img/D13_calc_flow.png){width=17.0cm}

## D.12 Simulation-backed, empirical and measured models

* **Simulation-backed.** A simulation template (knowledge, MOD-04/MOD-12) declares the tool, a version range, parameter bindings, a probe map from tool signals to (object, definition, context) quantities, and a reproducibility class. Execution is a job (Part L). Results enter the design model as SIMULATED values at fidelity L5 with their run IDs.
* **Empirical fits.** These carry the fit dataset (artefact), fit method, residual statistics and validity domain. A fit never extrapolates silently.
* **Measured values.** Behaviour MEASURED, status MEASURED or VERIFIED. They require evidence with instrument and calibration context (AIB §8.3). Measured values never overwrite calculated ones; both coexist as separate instances or evidence, and correlation is a validation case.

## D.13 Optimisation procedures

**Phase 1–3 scope (PROPOSED; REV §7.2, §13.4).** Discrete design-space search:

1. Enumerate candidates: device MPN × parallel count × f_sw grid.
2. Prune with HARD constraints that can be evaluated cheaply (voltage class, current, package).
3. Evaluate the survivors over the envelope with the full method chain.
4. Compute the Pareto front over the declared objectives, for example loss at a weighted operating profile, cost snapshot and T_j margin.

Every candidate, including the rejected ones with their violated constraint IDs, is recorded in the decision record. Gradient, genetic and Bayesian optimisers are deferred until evaluations are expensive (simulation in the loop). An optimiser's output is a **proposal**, never a SPECIFIED value (AIB §8.6).

## D.14 Worked mathematical examples

### D.14.1 Vectorised execution over an envelope

ENV-INV-001 includes the named points OP-001…OP-010 with UNKNOWN ambient. A FIXTURE sweep for engineering study generates 5 load levels × 3 PF × 2 ambient = 30 contexts. `ac.three_phase_current` runs once on arrays of length 30:

$$I_L[k] = \frac{P[k]}{\sqrt{3}\,V_{LL}\,PF[k]}$$

With P = 100 kW and V_LL = 415 V, I_L = 139.12 A at PF 1.00, 146.44 A at 0.95, 154.58 A at 0.90 and 163.67 A at 0.85. At the review's 125 kVA apparent-power case, I_L = 173.90 A. All values are generated by the worksheet (TV-G01-001…004).

### D.14.2 Electrothermal solver group SG-ET (FIXTURE device)

Unknowns per switch position: x = (T_j,T, T_j,D). The map Φ is:

$$P_T = P_{cond,T}(T_{j,T}) + P_{sw,T}(T_{j,T}),\quad P_D = P_{cond,D}(T_{j,D}) + P_{rr,D}(T_{j,D})$$

$$T_h = T_{amb} + R_{th,ha}\, n_{pos}\,(P_T + P_D),\quad T_c = T_h + R_{th,ch}(P_T+P_D)$$

$$\Phi_T = T_c + R_{th,jc,T} P_T,\qquad \Phi_D = T_c + R_{th,jc,D} P_D$$

With the FIXTURE IGBT/diode data of Appendix B and R_th,jc,T = 0.09 K/W, R_th,jc,D = 0.15 K/W, R_th,ch = 0.03 K/W, R_th,ha = 0.015 K/W for 6 positions on one heatsink, T_amb = 40 °C, 100 kW at PF 0.95, V_dc = 750 V and f_sw = 16 kHz:

| k | T_j,T [°C] | P_T [W] | residual [K] |
|---|---|---|---|
| 1 | 80.00 | 294.1 | 30.92 |
| 2 | 101.64 | 311.8 | 13.40 |
| 3 | 111.03 | 319.4 | 5.83 |
| 5 | 116.89 | 324.2 | 1.12 |
| 8 | 118.16 | 325.3 | 0.094 |
| 11 | 118.28 | 325.4 | < 0.01 (converged) |

The converged result is T_j,T = 118.3 °C, T_j,D = 101.4 °C and T_h = 76.8 °C. The geometric convergence (residual ratio ≈ 0.44 per iteration) shows the loop is far from runaway. With a weak heatsink (R_th,ha = 0.25 K/W) and a strong positive temperature coefficient, the same group exceeds the model range, and the runner returns OUT_OF_MODEL_RANGE instead of a number (TV-G08-N1).

![D29 — Convergence trace of SG-ET (FIXTURE data).](../img/D29_electrothermal.png){width=13.6cm}

### D.14.3 Iterative design procedure — inductor core search

`mag.inductor_design` is an iterative procedure over a core catalogue (G-09, Part G). Each candidate core is checked in turn:

1. turns from the flux limit;
2. gap from reluctance;
3. window fill against a manufacturability limit;
4. core loss by iGSE on the actual ripple waveform;
5. copper loss;
6. temperature rise.

The procedure stops at the first core meeting all hard limits and records every rejected core. In the worksheet example: CORE-A fails window fill (2.98 > 0.85). CORE-B passes the geometric 100 % limit but fails the 0.85 manufacturability margin (0.994). CORE-C is chosen with N = 29 and ΔT = 27.7 K (FIXTURE).
