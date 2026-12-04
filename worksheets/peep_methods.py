"""
PEEP reference worksheets — executable engineering methods (illustrative reference implementation).

Status: DESIGN REFERENCE. These functions accompany the PEEP Architecture and Detailed Design
Master (PEEP-ARCH-MASTER-003, Rev 3.0). They demonstrate the method-package contract (typed
inputs/outputs, preconditions, vectorisation over contexts, solver groups, explicit failure
states) and produce the worked-example numbers quoted in the master document.

They are NOT approved engineering methods. Device, core and capacitor data used in the examples
are FIXTURE values (labelled as such) chosen only to exercise the mathematics. They are not
manufacturer data and must not be used for design.

All quantities are SI unless a suffix says otherwise. Angles in radians.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

SQRT2 = math.sqrt(2.0)
SQRT3 = math.sqrt(3.0)
MU0 = 4e-7 * math.pi


class MethodError(Exception):
    """Raised for precondition failures. code is a stable PEEP error code."""

    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


def require(cond: bool, code: str, detail: str) -> None:
    if not cond:
        raise MethodError(code, detail)


def finite(*vals: float) -> None:
    for v in vals:
        require(v is not None and math.isfinite(v), "INVALID_INPUT", f"non-finite input {v!r}")


# ---------------------------------------------------------------------------------------------
# G-01 Three-phase power and current
# ---------------------------------------------------------------------------------------------
def three_phase_line_current(p_w: float, v_ll_rms: float, pf: float) -> float:
    """I_L = P / (sqrt(3) V_LL PF). Balanced, sinusoidal fundamental. PF in (0, 1]."""
    finite(p_w, v_ll_rms, pf)
    require(p_w >= 0, "PARAM_RANGE_VIOLATION", "P must be >= 0")
    require(v_ll_rms > 0, "PARAM_RANGE_VIOLATION", "V_LL must be > 0")
    require(0 < pf <= 1, "PARAM_RANGE_VIOLATION", "PF must be in (0,1]")
    return p_w / (SQRT3 * v_ll_rms * pf)


def three_phase_current_from_s(s_va: float, v_ll_rms: float) -> float:
    finite(s_va, v_ll_rms)
    require(v_ll_rms > 0, "PARAM_RANGE_VIOLATION", "V_LL must be > 0")
    return s_va / (SQRT3 * v_ll_rms)


# ---------------------------------------------------------------------------------------------
# G-04 Inverter modulation: DC-link requirement for a two-level VSI
# ---------------------------------------------------------------------------------------------
def vdc_min_2l(v_ll_rms: float, modulation: str, m_max: Optional[float] = None) -> float:
    """Ideal minimum DC-link voltage for a 2L VSI in linear modulation.

    Phase-leg fundamental peak (w.r.t. DC midpoint) = m * Vdc/2.
    Line-line RMS = sqrt(3) * m * Vdc / (2*sqrt(2)).
    SPWM linear limit m=1; SVPWM / SPWM_3H linear limit m=2/sqrt(3).
    """
    finite(v_ll_rms)
    limits = {"SPWM": 1.0, "SPWM_3H": 2 / SQRT3, "SVPWM": 2 / SQRT3}
    require(modulation in limits, "MODEL_NOT_APPLICABLE", f"modulation {modulation} not supported")
    m = limits[modulation] if m_max is None else m_max
    require(0 < m <= limits[modulation], "PARAM_RANGE_VIOLATION", "m outside linear range")
    return v_ll_rms * 2 * SQRT2 / (SQRT3 * m)


def modulation_index(v_ll_rms: float, vdc: float) -> float:
    """m = 2*sqrt(2)*V_LL/(sqrt(3)*Vdc) (peak phase / (Vdc/2))."""
    finite(v_ll_rms, vdc)
    require(vdc > 0, "PARAM_RANGE_VIOLATION", "Vdc must be > 0")
    return 2 * SQRT2 * v_ll_rms / (SQRT3 * vdc)


# ---------------------------------------------------------------------------------------------
# G-02 Rectifier sizing (ideal six-pulse diode bridge)
# ---------------------------------------------------------------------------------------------
def six_pulse_vdc_avg(v_ll_rms: float) -> float:
    """Ideal 6-pulse average with continuous DC current, no commutation overlap: 3*sqrt(2)/pi*V_LL."""
    finite(v_ll_rms)
    return 3 * SQRT2 / math.pi * v_ll_rms


def six_pulse_vdc_overlap(v_ll_rms: float, f_hz: float, l_c_h: float, i_dc: float) -> float:
    """Average output including commutation overlap: Vdo - 3*w*Lc*Id/pi."""
    return six_pulse_vdc_avg(v_ll_rms) - 3 * 2 * math.pi * f_hz * l_c_h * i_dc / math.pi


def cap_input_peak(v_ll_rms: float) -> float:
    return SQRT2 * v_ll_rms


# ---------------------------------------------------------------------------------------------
# G-03 DC link: hold-up, ripple current, ESR loss, precharge
# ---------------------------------------------------------------------------------------------
def holdup_capacitance(p_w: float, t_hold_s: float, v_start: float, v_end: float) -> float:
    """C >= 2 P dt / (V1^2 - V2^2): energy between two bus limits."""
    finite(p_w, t_hold_s, v_start, v_end)
    require(v_start > v_end > 0, "PARAM_RANGE_VIOLATION", "need v_start > v_end > 0")
    return 2 * p_w * t_hold_s / (v_start ** 2 - v_end ** 2)


def dclink_cap_rms_2l_spwm(i_out_rms: float, m: float, phi_rad: float) -> float:
    """Kolar & Round closed form for 2L VSI DC-link capacitor RMS current (fsw >> f1, sinusoidal
    phase currents, sine-triangle (no third harmonic), ideal infinite DC source impedance).
    I_C,rms = I_rms * sqrt( 2m[ sqrt(3)/(4pi) + cos^2(phi) (sqrt(3)/pi - 9m/16) ] ).
    """
    finite(i_out_rms, m, phi_rad)
    require(0 <= m <= 1.0, "MODEL_NOT_APPLICABLE", "closed form valid for SPWM m<=1")
    inner = 2 * m * (SQRT3 / (4 * math.pi) + math.cos(phi_rad) ** 2 * (SQRT3 / math.pi - 9 * m / 16))
    return i_out_rms * math.sqrt(inner)


def dclink_cap_rms_numeric(i_out_rms: float, m: float, phi_rad: float, n_theta: int = 3600,
                           third_harmonic: float = 0.0) -> float:
    """Independent numerical oracle: switching-cycle-averaged DC-side current statistics.
    Per carrier period, leg duty d_x = 0.5(1 + m_x); i_dc instantaneous within a period takes
    values determined by switching states. Mean-square of i_dc over a carrier period equals
    sum over the 8 vector dwell times (per regular-sampled SPWM). We compute exactly the
    carrier-period mean and mean-square by sorting duties (centre-aligned PWM).
    I_C,rms^2 = <i_dc^2> - <i_dc>^2 (cap supplies AC part, source supplies DC mean).
    """
    th = np.linspace(0, 2 * np.pi, n_theta, endpoint=False)
    ipk = SQRT2 * i_out_rms
    ms = 0.0
    mean_acc = 0.0
    for t in th:
        ang = [t, t - 2 * np.pi / 3, t + 2 * np.pi / 3]
        mod = [m * math.cos(a) for a in ang]
        if third_harmonic:
            z = third_harmonic * m * math.cos(3 * t)
            mod = [x - z for x in mod]
        duty = [0.5 * (1 + x) for x in mod]
        cur = [ipk * math.cos(a - phi_rad) for a in ang]
        # Centre-aligned: switch states change at sorted duty boundaries. Fraction of period
        # where leg k is 'upper ON' = duty_k. i_dc = sum_k s_k i_k.
        order = sorted(range(3), key=lambda k: duty[k], reverse=True)
        d = [duty[k] for k in order]
        # intervals: [0, d3]: all three on; [d3,d2]: two on; [d2,d1]: one on; [d1,1]: none
        seg = [(d[2], [1, 1, 1]), (d[1] - d[2], [1, 1, 0]), (d[0] - d[1], [1, 0, 0]), (1 - d[0], [0, 0, 0])]
        mean = 0.0
        sq = 0.0
        for w, s in seg:
            idc = sum(s[j] * cur[order[j]] for j in range(3))
            mean += w * idc
            sq += w * idc * idc
        ms += sq
        mean_acc += mean
    ms /= n_theta
    mean_acc /= n_theta
    return math.sqrt(max(ms - mean_acc ** 2, 0.0))


def esr_loss(i_c_rms: float, esr_ohm: float) -> float:
    return i_c_rms ** 2 * esr_ohm


def precharge(vdc: float, r_ohm: float, c_f: float, v_target_fraction: float) -> Tuple[float, float, float]:
    """Return (I0, time to reach fraction, energy dissipated in resistor ~ 0.5 C V^2 * fraction-term)."""
    require(0 < v_target_fraction < 1, "PARAM_RANGE_VIOLATION", "fraction in (0,1)")
    i0 = vdc / r_ohm
    tau = r_ohm * c_f
    t = -tau * math.log(1 - v_target_fraction)
    # Resistor energy while charging from 0 to k*V from ideal source: E_R = C V^2 (k - k^2/2)
    k = v_target_fraction
    e_r = c_f * vdc ** 2 * (k - k * k / 2)
    return i0, t, e_r


# ---------------------------------------------------------------------------------------------
# G-05 Battery capacity and discharge
# ---------------------------------------------------------------------------------------------
def battery_energy_nominal(p_ac_w: float, t_s: float, eta_bat_to_ac: float, dod_usable: float,
                           k_rate: float = 1.0, k_temp: float = 1.0, k_age: float = 1.0) -> float:
    """E_nom = P*t / (eta * DOD * k_rate * k_temp * k_age). k factors in (0,1] are capacity
    retention factors that MUST come from manufacturer data; default 1.0 means 'not applied'."""
    for k in (eta_bat_to_ac, dod_usable, k_rate, k_temp, k_age):
        require(0 < k <= 1, "PARAM_RANGE_VIOLATION", "efficiency/factors in (0,1]")
    return p_ac_w * t_s / (eta_bat_to_ac * dod_usable * k_rate * k_temp * k_age)


def battery_current(p_bat_w: float, v_bat: float) -> float:
    require(v_bat > 0, "PARAM_RANGE_VIOLATION", "V_bat > 0")
    return p_bat_w / v_bat


def constant_power_discharge(p_bat_w: float, cap_ah: float, voc: Callable[[float], float], r_int: float,
                             v_cutoff: float, dt_s: float = 1.0, t_max_s: float = 4 * 3600) -> Dict:
    """Constant-power discharge of an equivalent-circuit battery V = Voc(SOC) - I R.
    I solves P = I (Voc - I R):  I = (Voc - sqrt(Voc^2 - 4 R P)) / (2R).
    Returns time to cutoff or failure state POWER_NOT_DELIVERABLE when discriminant < 0."""
    soc = 1.0
    t = 0.0
    q = cap_ah * 3600.0
    hist = []
    while t < t_max_s:
        v0 = voc(soc)
        disc = v0 * v0 - 4 * r_int * p_bat_w
        if disc < 0:
            return {"status": "POWER_NOT_DELIVERABLE", "t_s": t, "soc": soc, "hist": hist}
        i = (v0 - math.sqrt(disc)) / (2 * r_int)
        v = v0 - i * r_int
        if v <= v_cutoff or soc <= 0:
            return {"status": "CUTOFF", "t_s": t, "soc": soc, "v": v, "i": i, "hist": hist}
        hist.append((t, soc, v, i))
        soc -= i * dt_s / q
        t += dt_s
    return {"status": "T_MAX", "t_s": t, "soc": soc, "hist": hist}


# ---------------------------------------------------------------------------------------------
# G-06 DC-DC conversion (non-isolated boost/buck in CCM)
# ---------------------------------------------------------------------------------------------
def boost_ccm(v_in: float, v_out: float, p_w: float, f_sw: float, ripple_frac: float) -> Dict:
    require(v_out > v_in > 0, "MODEL_NOT_APPLICABLE", "boost needs Vout > Vin > 0")
    d = 1 - v_in / v_out
    i_in = p_w / v_in
    d_i = ripple_frac * i_in
    l = v_in * d / (f_sw * d_i)
    i_pk = i_in + d_i / 2
    i_l_rms = math.sqrt(i_in ** 2 + d_i ** 2 / 12)
    return {"D": d, "I_in": i_in, "dI": d_i, "L": l, "I_pk": i_pk, "I_L_rms": i_l_rms}


# ---------------------------------------------------------------------------------------------
# G-07 Semiconductor losses — 2L VSI, sinusoidal PWM, analytical and waveform oracle
# ---------------------------------------------------------------------------------------------
@dataclass
class SwitchModel:
    """Piecewise-linear conduction and linearly-scaled switching energy (FIXTURE data only)."""
    v0_25: float          # threshold voltage at 25 C [V] (IGBT V_CE0 or diode V_F0)
    r_25: float           # slope resistance at 25 C [ohm]
    tc_v0: float          # temperature coefficient of v0 [V/K]
    tc_r: float           # relative temperature coefficient of r [1/K]
    e_sw_ref: float       # switching energy at reference (Eon+Eoff, or Err) [J]
    i_ref: float          # reference current [A]
    v_ref: float          # reference voltage [V]
    tc_esw: float         # relative temp coefficient of Esw [1/K]
    t_ref_esw: float = 125.0
    k_v: float = 1.0      # voltage exponent

    def v0(self, tj):
        return self.v0_25 + self.tc_v0 * (tj - 25.0)

    def r(self, tj):
        return self.r_25 * (1 + self.tc_r * (tj - 25.0))

    def esw_scale(self, tj):
        return 1 + self.tc_esw * (tj - self.t_ref_esw)


def conduction_2l_closed_form(i_pk: float, m: float, cos_phi: float, v0: float, r: float,
                              device: str) -> float:
    """Bierhoff/Fuchs closed form (sinusoidal current, naturally sampled SPWM, fsw >> f1).
    IGBT: v0*Ipk*(1/(2pi) + m cos/8) + r*Ipk^2*(1/8 + m cos/(3pi))
    Diode: v0*Ipk*(1/(2pi) - m cos/8) + r*Ipk^2*(1/8 - m cos/(3pi))."""
    s = 1 if device == "T" else -1
    return v0 * i_pk * (1 / (2 * math.pi) + s * m * cos_phi / 8) + r * i_pk ** 2 * (1 / 8 + s * m * cos_phi / (3 * math.pi))


def leg_waveforms_2l(i_pk: float, m: float, phi: float, n: int = 3600, third_harmonic: float = 0.0):
    """Switching-cycle-averaged device quantities over one fundamental period (upper position).
    Returns arrays theta, duty, i_out, and per-sample conduction duty of T and D."""
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    mod = m * np.cos(th)
    if third_harmonic:
        mod = mod - third_harmonic * m * np.cos(3 * th)
    duty = 0.5 * (1 + mod)
    i = i_pk * np.cos(th - phi)
    t_on = np.where(i > 0, duty, 0.0)   # upper IGBT conducts positive current during its on-time
    d_on = np.where(i < 0, duty, 0.0)   # upper diode conducts negative current during upper on-time
    return th, duty, i, t_on, d_on


def device_losses_waveform(i_pk: float, m: float, phi: float, vdc: float, f_sw: float,
                           igbt: SwitchModel, diode: SwitchModel, tj_t: float, tj_d: float,
                           n: int = 3600, third_harmonic: float = 0.0) -> Dict[str, float]:
    """Waveform-based (vector) loss model for one switch position (upper) of a 2L leg."""
    th, duty, i, t_on, d_on = leg_waveforms_2l(i_pk, m, phi, n, third_harmonic)
    ia = np.abs(i)
    p_cond_t = np.mean(t_on * (igbt.v0(tj_t) * ia + igbt.r(tj_t) * ia ** 2))
    p_cond_d = np.mean(d_on * (diode.v0(tj_d) * ia + diode.r(tj_d) * ia ** 2))
    # Switching: each carrier period with positive current produces one IGBT turn-on + turn-off,
    # negative current produces one diode recovery event. Linear current scaling.
    kv_t = (vdc / igbt.v_ref) ** igbt.k_v
    kv_d = (vdc / diode.v_ref) ** diode.k_v
    p_sw_t = f_sw * np.mean(np.where(i > 0, igbt.e_sw_ref * ia / igbt.i_ref, 0.0)) * kv_t * igbt.esw_scale(tj_t)
    p_sw_d = f_sw * np.mean(np.where(i < 0, diode.e_sw_ref * ia / diode.i_ref, 0.0)) * kv_d * diode.esw_scale(tj_d)
    i_rms_t = math.sqrt(np.mean(t_on * ia ** 2))
    i_avg_t = float(np.mean(t_on * ia))
    i_rms_d = math.sqrt(np.mean(d_on * ia ** 2))
    i_avg_d = float(np.mean(d_on * ia))
    return {"P_cond_T": float(p_cond_t), "P_cond_D": float(p_cond_d), "P_sw_T": float(p_sw_t),
            "P_sw_D": float(p_sw_d), "I_rms_T": i_rms_t, "I_avg_T": i_avg_t,
            "I_rms_D": i_rms_d, "I_avg_D": i_avg_d}


def switching_closed_form(i_pk: float, vdc: float, f_sw: float, model: SwitchModel, tj: float) -> float:
    """P_sw = f_sw * E_ref * (Ipk/(pi*Iref)) * (Vdc/Vref)^kv * temp-scale (linear current scaling)."""
    return f_sw * model.e_sw_ref * i_pk / (math.pi * model.i_ref) * (vdc / model.v_ref) ** model.k_v * model.esw_scale(tj)


# ---------------------------------------------------------------------------------------------
# G-08 Junction temperature — electrothermal solver group (fixed point with relaxation)
# ---------------------------------------------------------------------------------------------
@dataclass
class ThermalPath:
    r_jc_t: float   # IGBT junction-case [K/W]
    r_jc_d: float   # diode junction-case [K/W]
    r_ch: float     # case-heatsink per position [K/W]
    r_ha: float     # heatsink-ambient for the shared heatsink [K/W]
    n_positions_on_sink: int  # positions sharing the heatsink


def electrothermal_solve(i_pk, m, phi, vdc, f_sw, igbt, diode, th: ThermalPath, t_amb,
                         tol_k=0.01, max_iter=100, relax=0.7, tj_limit=None, n=720,
                         third_harmonic=0.0) -> Dict:
    """Solver group SG-ET: unknowns x = [Tj_T, Tj_D, T_h]. Residual-based fixed point.
    All positions on the heatsink assumed to dissipate identical average loss (symmetric legs)."""
    tj_t, tj_d = t_amb + 40.0, t_amb + 40.0
    hist = []
    for k in range(1, max_iter + 1):
        L = device_losses_waveform(i_pk, m, phi, vdc, f_sw, igbt, diode, tj_t, tj_d, n, third_harmonic)
        p_t = L["P_cond_T"] + L["P_sw_T"]
        p_d = L["P_cond_D"] + L["P_sw_D"]
        p_pos = p_t + p_d
        t_h = t_amb + th.r_ha * p_pos * th.n_positions_on_sink
        t_c = t_h + th.r_ch * p_pos
        new_t = t_c + th.r_jc_t * p_t
        new_d = t_c + th.r_jc_d * p_d
        res = max(abs(new_t - tj_t), abs(new_d - tj_d))
        hist.append((k, tj_t, tj_d, p_t, p_d, res))
        if not (math.isfinite(new_t) and math.isfinite(new_d)) or (tj_limit is not None and max(new_t, new_d) > tj_limit):
            return {"status": "SOLVER_DIVERGED" if not math.isfinite(new_t) else "OUT_OF_MODEL_RANGE",
                    "iterations": k, "hist": hist}
        tj_t = tj_t + relax * (new_t - tj_t)
        tj_d = tj_d + relax * (new_d - tj_d)
        if res < tol_k:
            return {"status": "CONVERGED", "iterations": k, "Tj_T": tj_t, "Tj_D": tj_d, "T_h": t_h,
                    "P_T": p_t, "P_D": p_d, "P_pos": p_pos, "residual": res, "hist": hist, "losses": L}
    return {"status": "SOLVER_NOT_CONVERGED", "iterations": max_iter, "residual": res, "hist": hist}


def foster_zth(t: np.ndarray, r: Sequence[float], tau: Sequence[float]) -> np.ndarray:
    return sum(ri * (1 - np.exp(-t / ti)) for ri, ti in zip(r, tau))


# ---------------------------------------------------------------------------------------------
# G-09/G-10 Magnetic and inductor design
# ---------------------------------------------------------------------------------------------
def inverter_ripple_pp_max(vdc: float, l_h: float, f_sw: float) -> float:
    """Upper bound of peak-peak ripple of a 2L leg current referenced to the DC midpoint
    (single-leg equivalent, centre-aligned PWM): dI = Vdc/(4 L f_sw) at duty 0.5."""
    return vdc / (4 * l_h * f_sw)


def gapped_inductor(l_h: float, i_pk: float, i_rms: float, b_max: float, a_e: float, j_rms: float,
                    k_u: float, a_w: float, mlt: float, rho_cu: float = 1.72e-8, alpha_cu: float = 0.00393,
                    t_wind: float = 100.0) -> Dict:
    """First-order gapped inductor: N from flux limit, gap from reluctance (fringing neglected),
    window fill check, DC winding resistance at temperature."""
    n = math.ceil(l_h * i_pk / (b_max * a_e))
    l_gap = MU0 * n ** 2 * a_e / l_h
    a_cu = i_rms / j_rms
    fill = n * a_cu / (k_u * a_w)
    r_dc = rho_cu * (1 + alpha_cu * (t_wind - 20)) * n * mlt / a_cu
    b_pk = l_h * i_pk / (n * a_e)
    return {"N": n, "l_gap": l_gap, "A_cu": a_cu, "window_use": fill, "R_dc": r_dc,
            "P_cu_dc": i_rms ** 2 * r_dc, "B_pk": b_pk}


def steinmetz_loss(k: float, alpha: float, beta: float, f: float, b_pk: float, v_core: float) -> float:
    """P = k f^alpha Bpk^beta V. Valid only for sinusoidal excitation within the coefficient set's
    frequency/flux/temperature range."""
    return k * f ** alpha * b_pk ** beta * v_core


def igse_loss(k: float, alpha: float, beta: float, b_wave: np.ndarray, t_period: float, v_core: float) -> float:
    """improved GSE: P_v = 1/T * integral k_i |dB/dt|^alpha (dB)^(beta-alpha) dt,
    k_i = k / ((2pi)^(alpha-1) * integral_0^2pi |cos th|^alpha 2^(beta-alpha) dth)."""
    th = np.linspace(0, 2 * np.pi, 20000, endpoint=False)
    integ = np.mean(np.abs(np.cos(th)) ** alpha) * 2 * np.pi
    k_i = k / ((2 * np.pi) ** (alpha - 1) * integ * 2 ** (beta - alpha))
    dt = t_period / len(b_wave)
    db = np.diff(np.concatenate([b_wave, b_wave[:1]]))
    dbdt = np.abs(db / dt)
    delta_b = b_wave.max() - b_wave.min()
    pv = np.mean(k_i * dbdt ** alpha * delta_b ** (beta - alpha))
    return float(pv * v_core)


# ---------------------------------------------------------------------------------------------
# G-11 Output filter
# ---------------------------------------------------------------------------------------------
def lc_resonance(l_h: float, c_f: float) -> float:
    return 1 / (2 * math.pi * math.sqrt(l_h * c_f))


def filter_cap_current(f_hz: float, c_f: float, v_phase_rms: float) -> float:
    return 2 * math.pi * f_hz * c_f * v_phase_rms


def lc_voltage_gain(f_hz: float, l_h: float, c_f: float, r_load: Optional[float] = None) -> float:
    w = 2 * math.pi * f_hz
    zc = 1 / (1j * w * c_f)
    zl = 1j * w * l_h
    zp = zc if r_load is None else (zc * r_load) / (zc + r_load)
    return abs(zp / (zp + zl))


# ---------------------------------------------------------------------------------------------
# G-12 Efficiency chain and G-16 energy balance
# ---------------------------------------------------------------------------------------------
def chain_efficiency(etas: Sequence[float]) -> float:
    e = 1.0
    for x in etas:
        require(0 < x <= 1, "PARAM_RANGE_VIOLATION", "eta in (0,1]")
        e *= x
    return e


# ---------------------------------------------------------------------------------------------
# G-14 Control-loop and sampling constraints
# ---------------------------------------------------------------------------------------------
def control_delay(f_sw: float, sampling: str = "single") -> Dict:
    """Digital control delay with regular sampling: computation (1 Ts) + PWM ZOH (0.5 Ts)."""
    ts = 1 / f_sw if sampling == "single" else 1 / (2 * f_sw)
    td = 1.5 * ts
    return {"Ts": ts, "Td": td}


def phase_lag_deg(f_c: float, t_d: float) -> float:
    return 360.0 * f_c * t_d


# ---------------------------------------------------------------------------------------------
# G-15 Protection coordination (I^2t)
# ---------------------------------------------------------------------------------------------
def i2t_coordination(i2t_fuse_clear: float, i2t_device_withstand: float, margin: float = 0.8) -> Dict:
    ok = i2t_fuse_clear <= margin * i2t_device_withstand
    return {"pass": ok, "ratio": i2t_fuse_clear / i2t_device_withstand}
