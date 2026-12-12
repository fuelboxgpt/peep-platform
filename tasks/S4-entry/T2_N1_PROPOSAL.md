# S4 — T2 drawing and N1 neutral-point formula (APPROVED 2026-12-13)

| Field | Value |
|---|---|
| Status | **APPROVED by the owner 2026-12-13 ~01:10 IST** (all points T2-1…T2-5, N1-1…N1-4 as written; `DECISIONS.md`). Was PROPOSED 2026-12-12 |
| Written by | Claude (lead), 2026-12-12, Claude Code session …AJew |
| T2 governs | S4-VAR structure (S4-TOPO Q1 (a), Q2 (a): unsourced variants drafted by Claude, owner approves the drawing before build) |
| N1 governs | `np.balance_3l` 1.0.0 in S4-NP (S4-NP Q1 (a), Q6 (a): published analytic model, named by Claude, confirmed by the owner before build) |
| Sources | F.14 (`inv.npc3l/diode_clamped`, used as the pattern); F.1 TopologyVariant `active_npc`; F TC table TC-08; standard textbook circuits for active NPC and T-type (no Rev 3.0 source: SG-1); J. Pou, R. Pindado, D. Boroyevich, P. Rodríguez, "Evaluation of the low-frequency neutral-point voltage oscillations in the three-level inverter", *IEEE Trans. Ind. Electron.*, vol. 52, no. 6, 2005 (IEEE Xplore 1546373) |

Nothing here is a manufacturer value or a standard clause value. Numbers in §2.5 are FIXTURE.

## 1. T2 — structure of the two unsourced 3-level variants

Both follow F.14's conventions: `pos.switch` has five terminals (HV/K, LV/A, G, GR, TH_CASE); every switch has a
co-packed antiparallel diode (`reverse_path_impl` = CO_PACKED_DIODE); the leg boundary is P, NP, N, MID plus G/GR per
switch; MID[p] joins the stage terminal AC[p]; TH_CASE stays in no net (OI-154).

### T2-A `inv.npc3l/active_npc` — leg[p] → `cell.anpc3l` (new cell; `cell.npc3l` stays byte-identical)

![T2-A active NPC leg](T2A_anpc.svg)

| Element | HV / collector on net | LV / emitter on net | Role, position_class |
|---|---|---|---|
| S1 | P | X1[p] | CONTROLLED_SWITCH, OUTER |
| S2 | X1[p] | MID[p] | CONTROLLED_SWITCH, INNER |
| S3 | MID[p] | X2[p] | CONTROLLED_SWITCH, INNER |
| S4 | X2[p] | N | CONTROLLED_SWITCH, OUTER |
| S5 (upper clamp) | X1[p] | NP | CLAMP_PATH, `clamp_impl` = ACTIVE_SWITCH (`pos.switch`) |
| S6 (lower clamp) | NP | X2[p] | CLAMP_PATH, `clamp_impl` = ACTIVE_SWITCH (`pos.switch`) |

S5 and S6 sit on exactly the nets of Dc1 and Dc2 in F.14. With S5 and S6 off, their diodes clamp like Dc1/Dc2, so the
passive behaviour equals the diode-clamped NPC.

**Counts (three phases, no optional elements) — derived like F.14:**

| Element | Count | Detail |
|---|---|---|
| Design objects | 22 | 1 stage, 3 legs, 18 switch positions |
| Virtual terminals | 144 | 90 on switches (5 × 18); 48 leg boundary (P, NP, N, MID + G/GR × 6 = 16 × 3); 6 stage boundary |
| Power nets | 12 | `#P` 7, `#N` 7, `#NP` 10, `#X1[p]` 3, `#X2[p]` 3, `#MID[p]` 4 (same as F.14) |
| Gate-drive nets | 36 | 2 per switch |
| Memberships | 126 | 54 power + 72 gate |
| Terminals in no net | 18 | TH_CASE of the 18 switches (144 − 126) |
| Ports | 20 (+1 optional) | DC_IN (DC_BUS_3W), AC_OUT (AC_3PH_3W), 18 GATE_Sk[p]; NP_SENSE optional |
| Gate isolation groups per leg | 5 | S1→X1, S2→MID, S3 and S6→X2, S4→N, S5→NP |

**Switching states (PROPOSED).** VALID: P (S1, S2), N (S3, S4), O_U (S2, S5), O_L (S3, S6), O_UL (S2, S3, S5, S6).
Transitional states as in F.14. Interlocks: F.14's four, NOT(S1 AND S3), NOT(S2 AND S4), S1 IMPLIES S2,
S4 IMPLIES S3, **plus** NOT(S1 AND S5) and NOT(S4 AND S6), both DC_CAPACITOR_SHORT. A script enumerated all
64 gate combinations on the netlist above. It found exactly these minimal shorting sets: S1+S5, S4+S6, S1+S2+S3 and
S2+S3+S4. F.14's NOT(S1 AND S3) and NOT(S2 AND S4) already cover the last two. None of the five VALID states shorts.
The loss-balancing states of the active-NPC literature, which turn S1 on with S2 off, stay PROHIBITED under
S1 IMPLIES S2. They are out of S4.

### T2-B `inv.ttype3l/common_emitter` — leg[p] → `cell.ttype3l` (new topology; anti-series middle switch, common emitter)

![T2-B T-type leg](T2B_ttype.svg)

| Element | HV / collector on net | LV / emitter on net | Role, position_class, blocks |
|---|---|---|---|
| S1 | P | MID[p] | CONTROLLED_SWITCH, OUTER, V_dc |
| S4 | MID[p] | N | CONTROLLED_SWITCH, OUTER, V_dc |
| S3 | MID[p] | X[p] | CONTROLLED_SWITCH, INNER, V_dc/2 |
| S2 | NP | X[p] | CONTROLLED_SWITCH, INNER, V_dc/2 |

State O, positive current (out of the leg): NP → S2 → X → S3 diode → MID. Negative current: MID → S3 → X →
S2 diode → NP. The names S2 and S3 are chosen so that the VALID states match F.14: P = S1, S2; O = S2, S3;
N = S3, S4.

**Counts (three phases):** 16 objects (1 stage, 3 legs, 12 switches); 102 terminals (60 + 36 + 6); 9 power nets
(`#P` 7, `#N` 7, `#NP` 7, `#X[p]` 2, `#MID[p]` 5); 24 gate nets; 90 memberships (42 power + 48 gate);
12 terminals in no net; 14 ports (+1 optional); 3 gate isolation groups per leg (S1→MID, S2 and S3→X, S4→N).

**Interlocks (PROPOSED):** NOT(S1 AND S4) (DC_LINK_SHORT), NOT(S1 AND S3), NOT(S2 AND S4) (DC_CAPACITOR_SHORT).
The same enumeration over 16 combinations found exactly these three minimal shorting sets. There is no
voltage-sharing interlock because no devices are stacked in series.

### T2 points for the owner to confirm

| # | Point | Proposed | Alternative |
|---|---|---|---|
| T2-1 | Active NPC as a new cell `cell.anpc3l` under topology variant `inv.npc3l/active_npc` | new cell; `cell.npc3l` unchanged | add conditional slots S5/S6 to `cell.npc3l` (a new `cell.npc3l` version) |
| T2-2 | Clamp switches S5/S6 are `pos.switch` with role CLAMP_PATH, `clamp_impl` = ACTIVE_SWITCH | as stated | a new leaf `pos.clamp_switch` |
| T2-3 | Active-NPC VALID states P, N, O_U, O_L, O_UL; loss-balancing states prohibited | as stated | also admit the loss-balancing states (needs a source, S4-VAR) |
| T2-4 | T-type middle switch in anti-series with a common emitter | common emitter | common collector (two X nodes), or one reverse-blocking switch |
| T2-5 | T-type is its own topology `inv.ttype3l/common_emitter`, not a variant of `inv.npc3l` | own topology | variant `inv.npc3l/t_type` (F.1 lists only `diode_clamped` and `active_npc`) |

## 2. N1 — neutral-point ripple formula for `np.balance_3l`

### 2.1 Model (averaged over a switching period)

Sine carrier modulation with phase-disposition carriers and no zero-sequence injection (S4-NP Q6 a). The duty of
the zero state in phase k is d_O,k = 1 − |m·cos θ_k|. The low-frequency neutral-point current is

  i_NP(θ) = Σ_k d_O,k · i_k = − m·Î · Σ_k |cos θ_k| · cos(θ_k − φ),  θ_k = θ − k·2π/3, k = 0, 1, 2

because Σ i_k = 0. Its mean over a fundamental period is zero, so in this model the neutral point does not drift. It
oscillates at 3·f₁. For θ in [−π/6, π/6] this reduces to i_NP(θ) = −m·Î·(cos(2θ − φ) − ½·cos φ), and
i_NP(θ + π/3) = −i_NP(θ).

### 2.2 Result

  **ΔV_np,pp = m · Î · K(φ) / (ω₁ · C_NP)**

  **K(φ) = √(1 − ¼cos²φ′) − ½·sin φ′ − ½·(α − φ′)·cos φ′,  α = arccos(½·cos φ′),  φ′ = min(|φ|, π − |φ|)**

| Symbol | Meaning | Unit |
|---|---|---|
| m | modulation index, peak phase reference / (V_dc/2), 0 < m ≤ 1 | — |
| Î | peak phase current | A |
| φ | phase angle between the fundamental phase voltage and current | rad |
| ω₁ | 2π·f₁ | rad/s |
| C_NP | C_top + C_bottom from `dcl.split` (the NP node sees both banks in parallel) | F |

K(0) = √3/2 − π/6 ≈ 0.34243 (unity power factor). K(±π/2) = 0.5 (worst case, purely reactive).

TC-08 then reads: **ΔV_np,pp / 2 ≤ ΔV_np,max** (ΔV_np,max entered in volts on DC_IN, required, no default, Q3 a).

### 2.3 Validity domain (outside it: OUT_OF_MODEL_RANGE, never extrapolated)

Balanced sinusoidal three-phase currents; linear modulation 0 < m ≤ 1; SPWM with PD carriers and no third-harmonic or
other zero-sequence injection (any other modulation gives MODEL_NOT_APPLICABLE); f_sw ≫ f₁ (averaged model, so
switching-frequency ripple is not included); stiff P–N source; ideal capacitors (only the sum C_NP enters); no active
NP balancing control; dead time ignored. All four quadrants of φ are covered by the fold φ′.

### 2.4 Check done so far

A script that does not import `peep` integrated the full three-phase expression of §2.1 numerically, using 60,000
steps per period. It matches K(φ) within 4·10⁻⁹ at φ = 0°, ±15°, ±30°, 45°, 60°, 75°, ±90°, 120°, 150°, 180° and
−135°, for m = 0.5, 0.8 and 1.0. The ripple scales linearly with m. **I derived the closed form myself.** I could not
read the paywalled text of Pou et al. (2005), so I have not checked it term by term against their expression. Their
paper states the same setting: low-frequency NP oscillation at 3·f₁ under sinusoidal PWM, worst at zero power factor.
Until it is checked against the paper or a simulation (Part L), the method is "intended to follow" the source, as
S4-NP Q1 (a) says.

### 2.5 Worked example (FIXTURE values, not a design)

100 kW, 415 V line-to-line, 50 Hz, cos φ = 0.9, V_dc = 700 V, C_top = C_bottom = 2.0 mF:
m = 0.9681, Î = 218.61 A, φ = 25.84°, K = 0.38123, C_NP = 4.0 mF → ΔV_np,pp = 64.21 V, so TC-08 needs ΔV_np,max ≥ 32.10 V.

### N1 points for the owner to confirm

| # | Point | Proposed |
|---|---|---|
| N1-1 | Source named for `np.balance_3l` 1.0.0 | Pou, Pindado, Boroyevich, Rodríguez, IEEE TIE 52(6), 2005, with the closed form above derived by Claude and checked by an independent script |
| N1-2 | TC-08 quantity | ripple_pp/2 from the formula above, compared with ΔV_np,max |
| N1-3 | Validity domain | §2.3; MODEL_NOT_APPLICABLE for any modulation other than SPWM-PD |
| N1-4 | Vectors | from the independent script (KB-7), at the angles of §2.4, plus the FIXTURE example |
