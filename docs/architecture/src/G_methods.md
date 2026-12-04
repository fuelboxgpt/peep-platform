# Part G — Engineering calculation and design methods

Each method family G-01…G-16 is specified to the thirteen-point structure of the assignment. Numerical examples come from the executable worksheets (Appendix B; `run_worksheets.py`, 36/36 checks passing). Values marked FIXTURE use illustrative device, core or battery data. They exercise the mathematics only and are not manufacturer data. Where a complete model needs manufacturer curves or standards, the method declares the **data requirement** instead of inventing values (C-10).

Common conventions:

* SI units throughout;
* RMS quantities without a hat, peaks with a hat (Î);
* φ is the displacement angle between the fundamental voltage and current;
* m is the modulation index defined as phase-voltage fundamental peak divided by V_dc/2.

## G-01 Three-phase power and current (`ac.three_phase_current`, `ac.three_phase_power`)

| Item | Specification |
|---|---|
| 1 Purpose | Line current and apparent/reactive power at a three-phase port; first-order sizing of conductors, filter and protection |
| 2 Principles | Instantaneous power of a balanced three-phase system with sinusoidal fundamentals |
| 3 Equations | Below |
| 4 Assumptions | Balanced, sinusoidal fundamental; PF = cos φ only if there are no harmonics. With distortion, true PF = P/(V_rms·I_rms) (v2.3 §5.3) |
| 5 Inputs / outputs | P [W], V_LL [V], PF [1] or S [VA] → I_L [A], S [VA], Q [var] |
| 6 Units | SI; PF dimensionless in (0, 1] |
| 7 Operating conditions | Per context; vectorised |
| 8 Procedure | Direct |
| 9 Constraints | PF > 0; V_LL > 0. A signed-PF variant uses a declared sign convention |
| 10 Errors | `PARAM_RANGE_VIOLATION` (PF ≤ 0, PF > 1, V ≤ 0), `INVALID_INPUT` (NaN), `UNKNOWN_INPUT` (missing PF; never default to 1.0) |
| 11 Vectors | TV-G01-001…005, N1–N3 (Appendix B) |
| 12 Evidence | Fidelity L1, status CALCULATED |
| 13 Dependencies | Consumed by filter, protection and DC-link methods; driven by requirement allocations |

$$P = \sqrt{3}\,V_{LL} I_L\,\cos\varphi,\qquad S = \sqrt{3}\,V_{LL} I_L,\qquad Q = \sqrt{3}\,V_{LL} I_L \sin\varphi$$

$$I_L = \frac{P}{\sqrt{3}\,V_{LL}\,PF}$$

*Derivation.* For a balanced system, p(t) = Σ_k v_k(t)·i_k(t) = 3·V_ph·I·cos φ, which is constant. With V_ph = V_LL/√3 this gives P = √3·V_LL·I·cos φ.

*Example.* At 100 kW and 415 V: 139.12 A (PF 1.00), 146.44 A (0.95), 154.58 A (0.90), 163.67 A (0.85). At 125 kVA: 173.90 A.

**Correction to v2.3 (RC-015).** v2.3 §1.4 states 163.0 A at PF 0.85. The correct value is 163.67 A. The worksheet value supersedes it.

**Property tests.** I decreases monotonically with V_LL and increases as PF decreases. The result is invariant to entering 0.415 kV instead of 415 V (TV-G01-005).

## G-02 Rectifier sizing (`rec.six_pulse_diode`, `rec.six_pulse_with_overlap`, `rec.afe_boost`)

| Item | Specification |
|---|---|
| 1 Purpose | DC voltage and current capability of the front end; decides whether a passive front end can feed the inverter |
| 2 Principles | A six-pulse bridge selects the most positive and most negative line voltages. Commutation overlap through source inductance reduces the average voltage |
| 4 Assumptions | Ideal diodes; continuous DC current (inductive DC side); balanced sinusoidal source; overlap angle small. The capacitor-input case uses the peak-charging limit |
| 5 Inputs / outputs | V_LL [V], f [Hz], L_c [H], I_d [A] → V_d0 [V], V_d [V], V̂ [V] |
| 7 Conditions | Per input-voltage corner of the envelope (minimum input governs) |
| 8 Procedure | Direct; with DC-side ripple an equation system (D.2) is solved |
| 9 Constraints | Feeds TC-01 (port voltage compatibility) and TC-05 (DC link sufficient for the inverter) |
| 10 Errors | `MODEL_NOT_APPLICABLE` for discontinuous conduction (to be detected from the load) |
| 11 Vectors | TV-G02-001…004 |
| 13 Dependencies | Input envelope (OI-007) → V_dc,lo → TC-05 |

$$V_{d0} = \frac{3\sqrt{2}}{\pi}V_{LL} = 1.3505\,V_{LL}, \qquad V_d = V_{d0} - \frac{3\,\omega L_c}{\pi}I_d, \qquad \hat V = \sqrt{2}\,V_{LL}$$

*Example.* V_d0 = 560.45 V at 415 V, and 504.41 V at −10 % (373.5 V). The capacitor-input ideal peak is 586.90 V. With L_c = 50 µH and I_d = 150 A the overlap drop is 2.25 V.

**Engineering consequence (REV §11.2).** The ideal SVPWM minimum for a 415 V output is 586.9 V (G-04). Even the ideal six-pulse average at nominal input is below this, so the passive-front-end option for PEEP-INV-001 **fails TC-05 as a hard constraint** before any practical margin is added. The vertical slice must report this, with the causing parameters.

**Correction (RC-016).** v2.3 TV-DC-002 uses 1.35 × 415 = 560.25 V. The exact coefficient 3√2/π = 1.35047 gives 560.45 V. The golden vector is updated.

**AFE (boost rectifier) method.** For an active front end the DC voltage is a control set-point, bounded below by the linear-modulation condition of the AFE itself: V_dc ≥ V_LL,max·2√2/√3 for SPWM, or √2·V_LL,max for SVPWM, plus headroom. The same G-04 relation applies with the input as the "output". Input current THD and PF become controlled quantities with their own constraints.

## G-03 DC-link sizing and ripple (`dc.holdup`, `ripple.dc_current_2l`, `cap.esr_loss`, `dc.precharge`)

| Item | Specification |
|---|---|
| 1 Purpose | Size DC-link capacitance for hold-up, ripple current, ripple voltage, ESR loss, lifetime and precharge |
| 2 Principles | Energy between two bus limits; switching-frequency current drawn by the inverter; RC charging |
| 4 Assumptions | Ripple formula: 2L VSI, sine-triangle PWM without third harmonic, f_sw ≫ f₁, sinusoidal phase currents, ideal stiff source supplying only the mean DC current |
| 5 Inputs / outputs | P, Δt, V₁, V₂, I_out, m, φ, ESR(f, T), R_pc, C → C_min, I_C,rms, P_ESR, I₀, t_x, E_R |
| 9 Constraints | Capacitor ripple-current rating at temperature and frequency (data requirement: manufacturer derating curves); voltage rating vs max V_dc + transients; lifetime model (data requirement) |
| 10 Errors | `MODEL_NOT_APPLICABLE` if m > 1 for the SPWM closed form (use the waveform method) |
| 11 Vectors | TV-G03-001…004, including closed form vs independent numerical oracle at five (m, PF) points, all within 1 % |
| 13 Dependencies | G-04 (m), G-01 (I), mission profile → capacitor life |

**Hold-up.** The energy available between V₁ and V₂ must cover P·Δt:

$$\tfrac12 C (V_1^2 - V_2^2) \ge P\,\Delta t \;\Rightarrow\; C \ge \frac{2 P \Delta t}{V_1^2 - V_2^2}$$

*Example (FIXTURE).* 100 kW for 2 ms from 750 V to 650 V needs C ≥ 2.857 mF.

**Ripple current (2L VSI).** The capacitor carries the AC part of i_dc = Σ_k s_k i_k. Averaging over a carrier period and then over the fundamental gives (Kolar & Round, widely used closed form):

$$I_{C,rms} = I_{out,rms}\sqrt{2m\left[\frac{\sqrt3}{4\pi} + \cos^2\varphi\left(\frac{\sqrt3}{\pi} - \frac{9m}{16}\right)\right]}$$

*Example.* I_out = 146.44 A, PF 0.95 and V_dc = 750 V (m = 0.904) give I_C,rms = 82.75 A. The independent oracle integrates the exact carrier-period switching states over 3,600 fundamental samples and also gives 82.75 A. With a FIXTURE ESR of 15 mΩ, P_ESR = I²·ESR = 102.7 W. In practice ESR depends on frequency and temperature (data requirement), so the method evaluates ESR from the capacitor's curve at the dominant ripple frequency, which lies around 2f_sw for 2L SPWM.

**Precharge.** Through a resistor R from an ideal source V:

$$v_C(t) = V\left(1 - e^{-t/RC}\right),\quad I_0 = V/R,\quad t_k = -RC\ln(1-k),\quad E_R = C V^2\left(k - \tfrac{k^2}{2}\right)$$

*Example (FIXTURE).* 750 V, 20 Ω, 3 mF and k = 0.95 give I₀ = 37.5 A, t₉₅ = 0.180 s and E_R = 842 J. The resistor's pulse-energy rating and the contactor ratings are constraints with data requirements.

## G-04 Inverter modulation (`dc.min_voltage_2l`, `dc.min_voltage_3l`, `mod.index`)

| Item | Specification |
|---|---|
| 1 Purpose | Minimum DC-link voltage for a required output voltage; modulation index per context |
| 2 Principles | Linear-region modulation: the phase-leg fundamental peak is m·V_dc/2. Third-harmonic injection or SVPWM extends the linear range to m = 2/√3 |
| 4 Assumptions | Ideal switches, no dead-time or device-drop compensation (they are separate margin terms), sinusoidal reference |
| 5 Inputs / outputs | V_LL,req [V], modulation enum, headroom → V_dc,min [V]; V_LL, V_dc → m [1] |
| 9 Constraints | TC-05: min_E(V_dc,lo)·k_mod ≥ V_LL,req·(1 + headroom) |
| 10 Errors | `MODEL_NOT_APPLICABLE` for an unsupported modulation (TV-G04-N1); an unknown enum value gives ERROR (TC-05 V4) |
| 11 Vectors | TV-G04-001, -002, -N1 |
| 13 Dependencies | Output requirement, DC-link source (rectifier, battery window), modulation selection |

$$V_{LL,rms} = \frac{\sqrt3}{2\sqrt2}\,m\,V_{dc} \quad\Rightarrow\quad V_{dc,min} = \frac{2\sqrt2}{\sqrt3\,m_{max}}V_{LL,req}$$

with m_max = 1 for SPWM and m_max = 2/√3 for SVPWM or SPWM with third harmonic. For 415 V: V_dc,min = 677.69 V (SPWM) and 586.89 V (SVPWM). At V_dc = 750 V, m = 0.9036. Practical margins add device drops, dead-time voltage loss, DC ripple, regulation reserve and the end-of-discharge battery voltage when the battery is DC-coupled (REV §11.2). These are separate, declared terms, never folded silently into k_mod.

**3L NPC.** The same relation holds with the phase-leg peak defined against the DC midpoint, so V_dc,min is unchanged for the same output. Each device blocks about V_dc/2 plus the neutral-point imbalance (TC-04).

## G-05 Battery capacity and discharge (`bat.energy_nominal`, `bat.cp_discharge_ecm`, `bat.autonomy`)

| Item | Specification |
|---|---|
| 1 Purpose | Battery energy and current for the backup requirement; autonomy capability (DERIVED) to check against `system.backup_duration` (E.13) |
| 2 Principles | Energy balance through the conversion path; equivalent-circuit battery under constant-power discharge |
| 4 Assumptions | First-order method: path efficiency and usable DOD only. Rate, temperature and ageing factors k must come from manufacturer constant-power discharge tables, defaulting to "not applied" (1.0), never to a guessed value |
| 5 Inputs / outputs | P_AC, t, η_bat→AC, DOD, k_rate, k_temp, k_age → E_nom; P_bat, V_OC(SOC, T), R_int, V_cutoff, capacity → time to cut-off, I(t), V(t) |
| 7 Conditions | OP-008 family (battery mode). The SOC/voltage window and the backup definition are TBD (OI-008, OI-009) |
| 8 Procedure | Time integration with event detection (cut-off), or a closed-form energy estimate |
| 9 Constraints | autonomy ≥ backup_duration (HARD, DERIVED allocation); I_bat ≤ I_bat,max; V_bat,min ≥ minimum input of the interface |
| 10 Errors | `POWER_NOT_DELIVERABLE` when V_OC² < 4·R·P (the battery cannot deliver P at any current; TV-G05-N1) |
| 11 Vectors | TV-G05-001, -N1 |
| 12 Evidence | First-order results CALCULATED at L1. ECM results at L2 only with manufacturer parameters |
| 13 Dependencies | Battery chemistry selection, inverter efficiency (G-12), battery-interface topology |

$$E_{nom} = \frac{P_{AC}\,t}{\eta_{bat\to AC}\,DOD\,k_{rate}\,k_{temp}\,k_{age}}$$

*Example.* 100 kW for 1 h at η = 0.95 and DOD = 0.80 gives E_nom = 131.58 kWh with no k-factors applied. If a manufacturer table showed 80 % capacity retention at the one-hour rate (FIXTURE k_rate = 0.8), E_nom becomes 164.47 kWh. The difference shows why the DOD-only estimate understates the battery (REV §11.2).

**Constant-power ECM discharge.** For V = V_OC(SOC) − I·R and P = V·I, the physical (smaller-current) root is

$$I = \frac{V_{OC} - \sqrt{V_{OC}^2 - 4 R P}}{2R}, \qquad \frac{dSOC}{dt} = -\frac{I}{3600\,C_{Ah}}$$

The integration stops at V ≤ V_cutoff (event). *Example (FIXTURE).* A linear V_OC = 520 + 160·SOC V, a 200 Ah string, R = 80 mΩ, P_bat = 104.2 kW and V_cut-off = 500 V reach cut-off after 67.5 min. A weak string (V_OC = 300 V, R = 0.5 Ω) returns POWER_NOT_DELIVERABLE instead of a number.

## G-06 DC–DC conversion (`dcdc.boost_ccm`, `dcdc.buck_ccm`, `dcdc.dab_phase_shift`)

| Item | Specification |
|---|---|
| 1 Purpose | Battery-interface and DC–DC stage sizing |
| 2 Principles | Volt-second balance in continuous conduction; DAB power transfer by phase shift |
| 4 Assumptions | CCM, ideal switches, ripple fraction as a design variable; DAB: single phase shift, square-wave bridges, leakage inductance L_σ |
| 5 Inputs / outputs | V_in, V_out, P, f_sw, ripple fraction → D, L, I_pk, I_L,rms; DAB: V₁, V₂, n, f_sw, L_σ, φ → P |
| 9 Constraints | CCM boundary; soft-switching (ZVS) range for DAB; device stresses → G-07 |
| 10 Errors | `MODEL_NOT_APPLICABLE` (boost with V_out ≤ V_in; DCM detected) |
| 11 Vectors | TV-G06-001 |

Boost: D = 1 − V_in/V_out, L = V_in·D/(f_sw·ΔI), I_L,rms = √(I_in² + ΔI²/12).

DAB (single phase shift): $P = \frac{n V_1 V_2}{2\pi f_{sw} L_\sigma}\varphi\,(1-|\varphi|/\pi)$.

*Example (FIXTURE boost, battery 480 V to 750 V at 104.2 kW, 20 kHz, 30 % ripple).* D = 0.36, I_in = 217.08 A, ΔI = 65.12 A, L = 133 µH, Î = 249.65 A, I_L,rms = 217.9 A. The inductor is then designed with G-10.

## G-07 Semiconductor conduction and switching losses (`wave.2l_carrier_based`, `loss.conduction_generic`, `loss.switching_generic`)

| Item | Specification |
|---|---|
| 1 Purpose | Per-device loss distribution over the fundamental for each context; input to the thermal solver |
| 2 Principles | Switching-cycle averaging: each carrier period contributes conduction weighted by duty and one switching event per commutation |
| 4 Assumptions | f_sw ≫ f₁; sinusoidal current; piecewise-linear on-state v = v₀(T_j) + r(T_j)·i; switching energy scaled linearly in current with voltage exponent k_v (D.8); dead time neglected in conduction (separate correction method) |
| 5 Inputs / outputs | Î, m, φ, V_dc, f_sw, device curves (lockfile D), T_j → i(θ), d(θ), I_avg, I_rms, P_cond, P_sw per position (T, D) |
| 7 Conditions | Per context; T_j from SG-ET |
| 8 Procedure | Waveform method: N = 720 samples over 2π (≥ 360 required); closed forms are used as verification oracles |
| 9 Constraints | Curve range: current ≤ curve maximum, T_j within curve temperatures (otherwise OUT_OF_MODEL_RANGE) |
| 10 Errors | `MISSING_COMPONENT_DATA` (no curve), `OUT_OF_MODEL_RANGE` |
| 11 Vectors | TV-G07-001…004: waveform equals closed form within 0.5 %; I_avg,T + I_avg,D = Î/π |
| 12 Evidence | L3 (datasheet curves); validation case against PLECS thermal and the vendor calculator (VC-LOSS-001/002) before PUBLISHED |
| 13 Dependencies | G-04 (m), G-01 (I), component assignment, f_sw, SG-ET |

**Waveform model (upper position of a 2L leg).** With θ = ω₁t, leg duty d(θ) = ½(1 + m·cos θ) and current i(θ) = Î·cos(θ − φ):

$$P_{cond,T} = \frac{1}{2\pi}\int_{i>0} d(\theta)\left[v_0\,i + r\,i^2\right]d\theta, \qquad P_{cond,D} = \frac{1}{2\pi}\int_{i<0} d(\theta)\left[v_{0D}|i| + r_D i^2\right]d\theta$$

Closed form (verification oracle):

$$P_{cond,T} = v_0 \hat I\left(\frac{1}{2\pi} + \frac{m\cos\varphi}{8}\right) + r\hat I^2\left(\frac18 + \frac{m\cos\varphi}{3\pi}\right)$$

$$P_{cond,D} = v_{0D} \hat I\left(\frac{1}{2\pi} - \frac{m\cos\varphi}{8}\right) + r_D\hat I^2\left(\frac18 - \frac{m\cos\varphi}{3\pi}\right)$$

Switching (linear current scaling; the mean of |i| over the positive half-period is Î/π):

$$P_{sw,T} = f_{sw}\,E_{sw,ref}\,\frac{\hat I}{\pi I_{ref}}\left(\frac{V_{dc}}{V_{ref}}\right)^{k_v}\left(1+\alpha_E(T_j - T_{ref})\right)$$

*Example (FIXTURE IGBT/diode at T_j = 125 °C; 100 kW, PF 0.95, V_dc = 750 V, f_sw = 16 kHz).* Î = 207.1 A and m = 0.9036.

| Quantity | Value |
|---|---|
| P_cond,T | 67.17 W |
| P_sw,T | 263.69 W |
| P_cond,D | 11.08 W |
| P_rr,D | 79.11 W |
| I_rms,T / I_avg,T | 96.27 A / 55.18 A |
| I_rms,D / I_avg,D | 38.14 A / 10.74 A |

The closed forms agree to four significant figures. The dominant switching loss at 16 kHz is the quantitative basis for the f_sw change example in P.6.4.

![D28 — Switching-cycle-averaged device currents of the upper position (worked example of `wave.2l_carrier_based`).](../img/D28_device_currents.png){width=15.3cm}

**Data requirements.** Curves needed: V_CE(I_C, T_j) and V_F(I_F, T_j) at min/typ/max; E_on, E_off and E_rr versus (I, V, T_j, R_g); a gate-resistance correction; and Z_th,jc. All must come from the assigned component revision. Datasheet extraction is reviewed before use (Part H).

## G-08 Junction temperature (`thermal.foster_network`, solver group SG-ET)

| Item | Specification |
|---|---|
| 1 Purpose | Steady-state and cycle-average junction temperatures with loss–temperature coupling |
| 2 Principles | Thermal Ohm's law on a network of resistances; temperature-dependent device characteristics |
| 4 Assumptions | Lumped network; steady-state average (ripple at f₁ by the transient method G-13); a shared heatsink with symmetric positions unless the network says otherwise |
| 5 Inputs / outputs | P_T(T_j), P_D(T_j), R_th,jc, R_th,ch, R_th,ha, n_positions, T_amb → T_j,T, T_j,D, T_c, T_h |
| 8 Procedure | Solver group: fixed point with relaxation ω = 0.7, tolerance 0.01 K, budget 100 iterations; Broyden fallback (D.6) |
| 9 Constraints | T_j ≤ T_j,max − derating margin (rule package `rules.derating`); T_h ≤ heatsink limit |
| 10 Errors | `SOLVER_NOT_CONVERGED` (budget; TV-G08-N2), `OUT_OF_MODEL_RANGE` / `SOLVER_DIVERGED` (runaway; TV-G08-N1) |
| 11 Vectors | TV-G08-001, -N1, -N2 |
| 13 Dependencies | G-07; heatsink design; ambient (OI-011) |

$$T_h = T_{amb} + R_{th,ha}\sum_{k} P_k,\qquad T_{j,T} = T_h + R_{th,ch}(P_T+P_D) + R_{th,jc,T}P_T$$

The worked convergence result (11 iterations, T_j,T = 118.3 °C) is shown in D.14.2 and Figure D29.

## G-09 Magnetic design — flux, core loss and winding loss (`mag.core_loss_igse`, `mag.winding_loss`)

| Item | Specification |
|---|---|
| 1 Purpose | Core and winding losses of inductors and transformers under real waveforms |
| 2 Principles | Faraday's law; empirical core-loss laws; skin and proximity effects |
| 4 Assumptions | Steinmetz coefficients (k, α, β) valid only inside their frequency, flux and temperature range and for the waveform class they were fitted on. iGSE extends them to non-sinusoidal flux (triangular ripple); DC bias effects need data or a separate model |
| 5 Inputs / outputs | B(t) waveform, f, V_core, k, α, β; winding geometry, f-dependent resistance → P_core, P_cu |
| 9 Constraints | B_peak ≤ B_sat(T)·margin; coefficient validity domain |
| 10 Errors | `OUT_OF_MODEL_RANGE` outside the coefficient domain |
| 11 Vectors | TV-G09-001: iGSE equals Steinmetz for a sinusoid (51.08 W both) |

Faraday: v = N·A_e·dB/dt. For a constant voltage interval, ΔB = V·Δt/(N·A_e). For sinusoidal excitation, V_rms = 4.44·f·N·A_e·B̂ (v2.3 §5.7).

Steinmetz (sinusoidal): $P_v = k f^\alpha \hat B^\beta$.

iGSE (arbitrary waveform with peak-to-peak ΔB):

$$P_v = \frac1T\int_0^T k_i\,|dB/dt|^\alpha (\Delta B)^{\beta-\alpha}dt,\qquad k_i = \frac{k}{(2\pi)^{\alpha-1}\int_0^{2\pi}|\cos\theta|^\alpha\,2^{\beta-\alpha}\,d\theta}$$

Winding loss: P_cu = I_dc²·R_dc(T) + Σ_h I_h²·R_ac(f_h, T). R_ac comes from Dowell's method for layered windings, a data or geometry requirement. R(T) = R(T₀)[1 + α_Cu(T − T₀)] with α_Cu = 0.00393 K⁻¹.

## G-10 Inductor and transformer design (`mag.inductor_design`, `mag.transformer_design`)

| Item | Specification |
|---|---|
| 1 Purpose | Select a core and winding that meet inductance, saturation, window fill, loss and temperature limits |
| 2 Principles | Energy storage in the gap (L·I²/2); area-product sizing; reluctance |
| 4 Assumptions | Gapped core with fringing neglected in the first pass. If the gap is large relative to the core cross-section, the fringing correction or a distributed gap becomes mandatory and the result is flagged OUT_OF_MODEL_RANGE |
| 5 Inputs / outputs | L, Î (including ripple), I_rms, B_max, J, k_u, core catalogue → chosen core, N, l_gap, A_cu, window use, P_cu, P_core, ΔT, rejected cores with reasons |
| 8 Procedure | Iterative over catalogue (D.14.3) |
| 9 Constraints | Window use ≤ 0.85 (manufacturability, PROPOSED rule); B̂ ≤ B_max; ΔT ≤ limit (insulation class, data requirement) |
| 11 Vectors | TV-G09-002 (first feasible core = CORE-C) |

$$A_p = A_e A_w \ge \frac{L\,\hat I\,I_{rms}}{k_u\,B_{max}\,J},\quad N = \left\lceil\frac{L\hat I}{B_{max}A_e}\right\rceil,\quad l_g \approx \frac{\mu_0 N^2 A_e}{L}$$

*Example (inverter output inductor, FIXTURE catalogue).* L = 300 µH, V_dc = 750 V and f_sw = 16 kHz give a worst-case leg ripple ΔI_pp = V_dc/(4·L·f_sw) = 39.06 A, a single-leg bound referenced to the DC midpoint. Then Î = 207.1 + 19.5 = 226.63 A and A_p,req = 5.93 × 10⁻⁶ m⁴.

| Core | A_p [m⁴] | N | Window use | B̂ [T] | P_core (iGSE) [W] | P_cu [W] | ΔT [K] | Result |
|---|---|---|---|---|---|---|---|---|
| CORE-A | 2.0e-6 | 57 | 2.98 | 1.19 | 27.9 | 198.1 | 56.5 | Rejected: window |
| CORE-B | 6.0e-6 | 38 | 0.994 | 1.19 | 46.6 | 158.5 | 36.9 | Rejected: window margin (> 0.85) |
| CORE-C | 9.0e-6 | 29 | 0.674 | 1.17 | 63.3 | 134.4 | 27.7 | **Chosen** |

For CORE-C the gap estimate is 7.05 mm and ripple B̂ = 0.101 T. A 7 mm single gap on a 2,000 mm² centre leg makes fringing significant. The method therefore raises the flag `FRINGING_CORRECTION_REQUIRED` and recommends a distributed gap. A design is not approved on the first-pass number. *Transformer design* follows the same loop with the sinusoidal or square-wave flux relation, a turns ratio from the voltage ratio, and insulation and creepage inputs from Part K.

## G-11 Filter design (`filter.lc_standalone`, `filter.lcl_grid`)

| Item | Specification |
|---|---|
| 1 Purpose | Output LC filter: resonance placement, ripple attenuation, voltage drop and capacitor current at the configured output frequency |
| 2 Principles | Second-order low-pass; reactive current of the capacitor |
| 4 Assumptions | Linear components; damping by load and an optional damping branch; the THD estimate needs the switching spectrum from the waveform method |
| 5 Inputs / outputs | L, C, f_out, f_sw, V_ph, load → f_r, gain(f), attenuation at f_sw, I_C |
| 9 Constraints | 10·f_out < f_r < f_sw/2 (PROPOSED design-rule default, overridable by the rule package); control-bandwidth interaction (G-14); THD per requirement |
| 11 Vectors | TV-G11-001 |
| 13 Dependencies | `config.output_frequency` (variant), f_sw, inverter ripple |

$$f_r = \frac{1}{2\pi\sqrt{LC}},\qquad I_C = 2\pi f C V_{ph},\qquad G(j\omega) = \frac{Z_p}{Z_p + j\omega L}$$

*Example (FIXTURE, L = 300 µH, C = 50 µF star-connected, V_ph = 239.6 V).* f_r = 1299.5 Hz. I_C = 3.764 A at 50 Hz and 4.516 A at 60 Hz, a rise of 20 % with output frequency. The no-load voltage gain is 1.00148 at 50 Hz and 1.00214 at 60 Hz. The attenuation at f_sw = 16 kHz is −43.6 dB. These numbers drive the output-frequency change example in P.6.6.

## G-12 Efficiency (`eff.stage`, `eff.chain`, `eff.weighted`)

$$\eta = \frac{P_{out}}{P_{in}},\quad P_{loss} = P_{in} - P_{out},\quad \eta_{chain} = \prod_i \eta_i$$

Each stage efficiency must be computed at consistent power boundaries per mode, so that nothing is double-counted in battery mode (v2.3 §5.9). The weighted efficiency over a mission profile is Σ wₖ·P_out,k / Σ wₖ·P_in,k (an energy-weighted average, not an average of efficiencies). *Example (FIXTURE stage efficiencies).* The normal-mode chain rectifier · DC link · inverter · filter = 0.975 · 0.99 · 0.975 · 0.995 = 0.9364. The battery-mode chain with a battery-interface efficiency of 0.98 is 0.9412. Losses come from G-07/G-09/G-10 when those methods are bound; otherwise efficiencies are INPUT/ASSUMED with provenance.

## G-13 Thermal network analysis (`thermal.foster_transient`, `thermal.cauer_network`)

| Item | Specification |
|---|---|
| 1 Purpose | Transient junction temperature (fundamental-frequency ripple, overload, load steps) and multi-source heatsinks |
| 2 Principles | RC thermal networks. Foster models fit Z_th(t) but are not physical between layers. Cauer models are physical and can be coupled in series |
| 4 Assumptions | Foster parameters from the datasheet Z_th,jc. Coupling junction → case → heatsink requires converting Foster to Cauer, or Cauer parameters from data (cascading Foster networks directly is a known error) |
| 8 Procedure | Convolution of P(t) with the Foster impulse response, or ODE integration of the Cauer network (`solve_ivp`, BDF) |
| 9 Constraints | Peak T_j over the fundamental and over the overload profile ≤ limit |

$$Z_{th}(t) = \sum_{i=1}^{n} R_i\left(1 - e^{-t/\tau_i}\right),\qquad T_j(t) = T_c(t) + \int_0^t P(t')\,\frac{dZ_{th}}{dt}(t - t')\,dt'$$

Data requirement: Z_th,jc Foster pairs (R_i, τ_i) from the component revision; heatsink and interface data.

## G-14 Control-loop and sampling constraints (`ctrl.delay`, `ctrl.current_loop_pi`, `ctrl.sampling_budget`)

| Item | Specification |
|---|---|
| 1 Purpose | Achievable bandwidth and phase margin given sampling and PWM delays; timing requirements handed to firmware (Part J) |
| 2 Principles | A digital controller with regular sampling incurs one sample of computation delay plus a half-sample PWM (zero-order hold) delay |
| 4 Assumptions | Single-update: T_s = 1/f_sw; double-update: T_s = 1/(2f_sw); total delay T_d ≈ 1.5·T_s; plant model required (no generic bandwidth rule without a plant: v2.3 §5.9) |
| 5 Inputs / outputs | f_sw, update mode, plant (L, R, C), target f_c → T_s, T_d, phase lag at f_c, PI gains, phase margin |
| 9 Constraints | Phase margin ≥ declared minimum (rule package); f_c ≤ f_r interaction limits; WCET + latency ≤ T_s − PWM setup (Part J timing budget) |
| 11 Vectors | TV-G14-001 |

$$T_d \approx 1.5\,T_s,\qquad \varphi_{lag}(f_c) = 360^\circ\, f_c\, T_d$$

*Example.* At f_sw = 16 kHz with single update, T_s = 62.5 µs, T_d = 93.75 µs and the lag at f_c = 1 kHz is 33.75°. Double update halves this to 46.88 µs and 16.88°. Raising f_sw also reduces the delay. This is one reason the f_sw change in P.6.4 propagates into firmware timing.

**PI current loop on an L-R plant.** With plant G(s) = 1/(sL + R) and delay e^{−sT_d}, crossover is set by K_p = 2π·f_c·L and K_i = K_p·R/L (zero cancelling the plant pole). The phase margin is PM = 90° − φ_lag(f_c) for this structure. The method reports PM per context; the constraint checks PM ≥ PM_min.

## G-15 Protection coordination (`prot.i2t_coordination`, `prot.trip_time_budget`)

| Item | Specification |
|---|---|
| 1 Purpose | Show that protective devices clear faults before devices or conductors are damaged, and that trip timing chains fit |
| 2 Principles | Let-through energy I²t; time-current characteristics; detection-to-safe-state timing |
| 4 Assumptions | All characteristic curves (fuse total clearing I²t at the applied voltage, semiconductor I²t or short-circuit withstand time, cable withstand) come from manufacturer data or applicable standards with editions. None are invented (C-10) |
| 5 Inputs / outputs | I²t_clear, I²t_withstand, margin; detection, propagation and actuation times → pass/fail, ratio, timing slack |
| 9 Constraints | I²t_clear ≤ margin·I²t_withstand; t_detect + t_prop + t_turnoff ≤ t_sc,withstand (desaturation path) |
| 10 Errors | `MISSING_COMPONENT_DATA` |

*Example (FIXTURE).* I²t_clear = 18 kA²s against a withstand of 30 kA²s gives a ratio of 0.60, which passes the 0.8 margin. Short-circuit timing: for a device with a FIXTURE 10 µs short-circuit withstand, the desaturation chain (blanking 1.5 µs, filter 0.5 µs, driver soft turn-off 2 µs) leaves 6 µs slack. The real values come from the gate-driver and device data and are carried into the firmware and hardware protection requirements (Part J).

## G-16 System energy balance (`sys.energy_balance`)

$$P_{in} + P_{bat} = P_{out} + P_{loss} + \frac{dE_{stored}}{dt}$$

The sign convention is declared: P_bat > 0 means discharging. In steady state dE/dt = 0. In transients, the stored DC-link energy ½CV² and the battery energy change. The method checks closure per context: the residual |P_in + P_bat − P_out − ΣP_loss| ≤ ε·P_rated. It flags inconsistent stage boundaries, for example a loss counted in both the rectifier and the DC link, and unmodelled losses. It doubles as a validation check on simulation results (Part L: energy-balance check).

## G-17 Method library summary and implementation status

| Family | Method keys | Fidelity | Phase (Part S) | Validation case required before PUBLISHED |
|---|---|---|---|---|
| G-01 | `ac.three_phase_current/power` | L1 | S1/S2 | Golden vectors |
| G-02 | `rec.six_pulse_*`, `rec.afe_boost` | L1–L2 | P3 | Vectors; AFE vs simulation |
| G-03 | `dc.holdup`, `ripple.dc_current_2l/3l`, `cap.*`, `dc.precharge` | L1–L3 | P2–P3 | Oracle (done in worksheet), PLECS |
| G-04 | `dc.min_voltage_2l/3l`, `mod.index` | L1 | S2 | Vectors |
| G-05 | `bat.*` | L1–L2 | P3 | Manufacturer tables |
| G-06 | `dcdc.*` | L1–L2 | P3 | Simulation |
| G-07 | `wave.*`, `loss.*` | L3 | P2 | PLECS + vendor calculator (Gate 2) |
| G-08 | `thermal.foster_network`, SG-ET | L3 | P2 | PLECS thermal; calibration product |
| G-09/G-10 | `mag.*` | L2–L3 | P3 | FEMM; core vendor data |
| G-11 | `filter.*` | L1–L2 | P3 | Simulation |
| G-12 | `eff.*` | L1–L3 | P2 | Energy-balance closure |
| G-13 | `thermal.foster_transient`, `thermal.cauer_network` | L3–L4 | P2–P3 | PLECS thermal |
| G-14 | `ctrl.*` | L2–L4 | P3/P5 | Simulation, HIL |
| G-15 | `prot.*` | L1 | P3 | Data-sheet based review |
| G-16 | `sys.energy_balance` | L1 | P2 | Self-consistency |

**Status.** No method is PUBLISHED. All exist only as design specifications plus the illustrative worksheet implementation, which is not a production method package.
