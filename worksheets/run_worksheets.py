"""Runs all PEEP reference worksheets, checks golden vectors against independent oracles,
and writes worksheets/results.md and results.json. Exit code 1 if any check fails."""
import json
import math
import sys

import numpy as np

import peep_methods as pm

results = {}
checks = []


def check(name, value, expected, rel=None, abs_=None):
    tol = max((rel or 0) * abs(expected), abs_ or 0)
    ok = abs(value - expected) <= tol
    checks.append((name, value, expected, tol, ok))
    return ok


def neg(name, fn, code):
    try:
        fn()
        checks.append((name, "no error", code, 0, False))
    except pm.MethodError as e:
        checks.append((name, e.code, code, 0, e.code == code))


# ---- G-01 three-phase current
I = {pf: pm.three_phase_line_current(100e3, 415, pf) for pf in (1.0, 0.95, 0.9, 0.85, 0.8)}
results["G01"] = {f"PF={k}": round(v, 3) for k, v in I.items()}
results["G01"]["125kVA"] = round(pm.three_phase_current_from_s(125e3, 415), 3)
check("TV-G01-001 100kW 415V PF1", I[1.0], 139.1199, abs_=0.01)
check("TV-G01-002 PF0.95", I[0.95], 146.4420, abs_=0.01)
check("TV-G01-003 PF0.90", I[0.9], 154.5777, abs_=0.01)
check("TV-G01-004 125kVA", results["G01"]["125kVA"], 173.900, abs_=0.01)
# dimensional invariance: 0.415 kV same physics
check("TV-G01-005 kV invariance", pm.three_phase_line_current(100e3, 0.415e3, 0.95), I[0.95], rel=1e-12)
neg("TV-G01-N1 PF=0", lambda: pm.three_phase_line_current(1e5, 415, 0), "PARAM_RANGE_VIOLATION")
neg("TV-G01-N2 V=0", lambda: pm.three_phase_line_current(1e5, 0, 0.9), "PARAM_RANGE_VIOLATION")
neg("TV-G01-N3 NaN", lambda: pm.three_phase_line_current(float('nan'), 415, 0.9), "INVALID_INPUT")

# ---- G-04 DC-link requirement
vs = pm.vdc_min_2l(415, "SPWM")
vsv = pm.vdc_min_2l(415, "SVPWM")
results["G04"] = {"Vdc_min_SPWM": round(vs, 2), "Vdc_min_SVPWM": round(vsv, 2),
                  "m_at_700V": round(pm.modulation_index(415, 700), 4),
                  "Vdc_min_SVPWM_m0.95lim": round(pm.vdc_min_2l(415, "SVPWM", 0.95 * 2 / math.sqrt(3)), 2)}
check("TV-G04-001 SPWM", vs, 677.69, abs_=0.01)
check("TV-G04-002 SVPWM", vsv, 586.89, abs_=0.01)
neg("TV-G04-N1 unknown modulation", lambda: pm.vdc_min_2l(415, "DPWM60"), "MODEL_NOT_APPLICABLE")

# ---- G-02 rectifier
r = {"Vdo_415": pm.six_pulse_vdc_avg(415), "Vdo_373.5(-10%)": pm.six_pulse_vdc_avg(373.5),
     "Vpk_415": pm.cap_input_peak(415),
     "Vd_overlap(Lc=50uH,Id=150A)": pm.six_pulse_vdc_overlap(415, 50, 50e-6, 150)}
results["G02"] = {k: round(v, 2) for k, v in r.items()}
check("TV-G02-001 Vdo", r["Vdo_415"], 560.45, abs_=0.01)
check("TV-G02-002 Vdo -10%", r["Vdo_373.5(-10%)"], 504.41, abs_=0.01)
check("TV-G02-003 Vpk", r["Vpk_415"], 586.90, abs_=0.01)
check("TV-G02-004 overlap drop", r["Vdo_415"] - r["Vd_overlap(Lc=50uH,Id=150A)"], 2.25, abs_=0.01)

# ---- G-03 DC link
c_hold = pm.holdup_capacitance(100e3, 2e-3, 750, 650)
i_out = I[0.95]
m = pm.modulation_index(415, 750)
phi = math.acos(0.95)
icf = pm.dclink_cap_rms_2l_spwm(i_out, m, phi)
icn = pm.dclink_cap_rms_numeric(i_out, m, phi, n_theta=3600)
i0, tpc, er = pm.precharge(750, 20, 3e-3, 0.95)
results["G03"] = {"C_hold_2ms_750to650V_F": c_hold, "m_at_750V": round(m, 4),
                  "Icap_rms_closed_form": round(icf, 2), "Icap_rms_numeric_oracle": round(icn, 2),
                  "ESR_loss_at_15mOhm": round(pm.esr_loss(icf, 15e-3), 1),
                  "precharge_I0_A": i0, "precharge_t95_s": round(tpc, 3), "precharge_E_R_J": round(er, 0)}
check("TV-G03-001 hold-up C", c_hold, 2.857142857e-3, rel=1e-6)
check("TV-G03-002 Icap closed form vs oracle", icf, icn, rel=0.01)
for (mm, pf) in [(0.3, 1.0), (0.6, 0.8), (0.9, 0.5), (1.0, 0.0)]:
    a = pm.dclink_cap_rms_2l_spwm(100, mm, math.acos(pf))
    b = pm.dclink_cap_rms_numeric(100, mm, math.acos(pf), n_theta=1800)
    check(f"TV-G03-003 Icap m={mm} pf={pf}", a, b, rel=0.01)
check("TV-G03-004 precharge t95", tpc, 0.17974, abs_=1e-4)

# ---- G-05 battery
e1 = pm.battery_energy_nominal(100e3, 3600, 0.95, 0.80)
results["G05"] = {"E_nom_kWh_no_rate_factors": round(e1 / 3.6e6, 2),
                  "E_nom_kWh_with_FIXTURE_k_rate0.8": round(pm.battery_energy_nominal(100e3, 3600, 0.95, 0.8, k_rate=0.8) / 3.6e6, 2),
                  "P_bat_kW_at_eta_inv0.96": round(100 / 0.96, 2),
                  "I_bat_at_FIXTURE_Vmin_480V": round(pm.battery_current(100e3 / 0.96, 480), 1)}
check("TV-G05-001 energy", e1 / 3.6e6, 131.5789, abs_=1e-3)


def voc(soc):  # FIXTURE linear OCV curve for a 600 V nominal string
    return 520 + 160 * soc


dis = pm.constant_power_discharge(104.2e3, 200, voc, 0.08, v_cutoff=500, dt_s=5)
results["G05"]["CP_discharge_FIXTURE"] = {"status": dis["status"], "t_min": round(dis["t_s"] / 60, 1),
                                          "soc_end": round(dis["soc"], 3)}
dis2 = pm.constant_power_discharge(104.2e3, 200, lambda s: 300 + 0 * s, 0.5, v_cutoff=100, dt_s=5)
results["G05"]["CP_discharge_weak_FIXTURE"] = {"status": dis2["status"]}
checks.append(("TV-G05-N1 undeliverable power detected", dis2["status"], "POWER_NOT_DELIVERABLE", 0,
               dis2["status"] == "POWER_NOT_DELIVERABLE"))

# ---- G-06 boost
b = pm.boost_ccm(480, 750, 104.2e3, 20e3, 0.3)
results["G06"] = {k: (round(v, 6) if k == "L" else round(v, 2)) for k, v in b.items()}
check("TV-G06-001 boost D", b["D"], 0.36, abs_=1e-9)

# ---- G-07 semiconductor losses (FIXTURE IGBT and diode — not manufacturer data)
igbt = pm.SwitchModel(v0_25=0.80, r_25=2.2e-3, tc_v0=-1.0e-3, tc_r=0.004, e_sw_ref=0.060,
                      i_ref=300, v_ref=600, tc_esw=0.003)
diode = pm.SwitchModel(v0_25=0.90, r_25=1.6e-3, tc_v0=-1.5e-3, tc_r=0.003, e_sw_ref=0.018,
                       i_ref=300, v_ref=600, tc_esw=0.004)
ipk = math.sqrt(2) * I[0.95]
vdc = 750.0
fsw = 16e3
m750 = pm.modulation_index(415, vdc)
L = pm.device_losses_waveform(ipk, m750, phi, vdc, fsw, igbt, diode, 125, 125, n=3600)
cf_t = pm.conduction_2l_closed_form(ipk, m750, 0.95, igbt.v0(125), igbt.r(125), "T")
cf_d = pm.conduction_2l_closed_form(ipk, m750, 0.95, diode.v0(125), diode.r(125), "D")
sw_t = pm.switching_closed_form(ipk, vdc, fsw, igbt, 125)  # mean of |i| over positive half = Ipk/pi
results["G07"] = {"Ipk": round(ipk, 2), "m": round(m750, 4),
                  "waveform": {k: round(v, 2) for k, v in L.items()},
                  "closed_form_Pcond_T": round(cf_t, 2), "closed_form_Pcond_D": round(cf_d, 2),
                  "closed_form_Psw_T": round(sw_t, 2)}
check("TV-G07-001 Pcond_T waveform vs closed form", L["P_cond_T"], cf_t, rel=0.005)
check("TV-G07-002 Pcond_D waveform vs closed form", L["P_cond_D"], cf_d, rel=0.005)
check("TV-G07-003 Psw_T waveform vs closed form", L["P_sw_T"], sw_t, rel=0.005)
check("TV-G07-004 I_avg_T+I_avg_D = Ipk/pi (per position)", L["I_avg_T"] + L["I_avg_D"], ipk / math.pi, rel=1e-3)

# ---- G-08 electrothermal solver group
thp = pm.ThermalPath(r_jc_t=0.09, r_jc_d=0.15, r_ch=0.03, r_ha=0.015, n_positions_on_sink=6)
et = pm.electrothermal_solve(ipk, m750, phi, vdc, fsw, igbt, diode, thp, t_amb=40.0, tj_limit=250, n=720)
results["G08"] = {"status": et["status"], "iterations": et["iterations"],
                  "Tj_T": round(et.get("Tj_T", float('nan')), 2), "Tj_D": round(et.get("Tj_D", float('nan')), 2),
                  "T_h": round(et.get("T_h", float('nan')), 2), "P_T": round(et.get("P_T", float('nan')), 1),
                  "P_D": round(et.get("P_D", float('nan')), 1),
                  "trace": [(h[0], round(h[1], 2), round(h[3], 1), round(h[5], 3)) for h in et["hist"][:8]]}
checks.append(("TV-G08-001 electrothermal converges", et["status"], "CONVERGED", 0, et["status"] == "CONVERGED"))
# Runaway case: weak heatsink and strong positive TC -> exceeds model range
igbt_hot = pm.SwitchModel(0.8, 2.2e-3, -1e-3, 0.02, 0.06, 300, 600, 0.01)
thp_bad = pm.ThermalPath(0.09, 0.15, 0.03, 0.25, 6)
et2 = pm.electrothermal_solve(ipk, m750, phi, vdc, fsw, igbt_hot, diode, thp_bad, 40.0, tj_limit=250, n=360)
results["G08"]["runaway_case_status"] = et2["status"]
checks.append(("TV-G08-N1 runaway flagged", et2["status"], "OUT_OF_MODEL_RANGE", 0,
               et2["status"] in ("OUT_OF_MODEL_RANGE", "SOLVER_DIVERGED", "SOLVER_NOT_CONVERGED")))
et3 = pm.electrothermal_solve(ipk, m750, phi, vdc, fsw, igbt, diode, thp, 40.0, max_iter=3, n=360)
results["G08"]["iteration_limit3_status"] = et3["status"]
checks.append(("TV-G08-N2 iteration budget", et3["status"], "SOLVER_NOT_CONVERGED", 0, et3["status"] == "SOLVER_NOT_CONVERGED"))

# ---- G-09 inductor design loop over a FIXTURE core catalogue
l_f = 300e-6
d_i = pm.inverter_ripple_pp_max(vdc, l_f, fsw)
i_pk_l = ipk + d_i / 2
ap_req = l_f * i_pk_l * I[0.95] / (0.4 * 1.2 * 3.5e6)
cores = [("CORE-A", 1.0e-3, 2.0e-3, 0.30, 0.6e-3, 0.25), ("CORE-B", 1.5e-3, 4.0e-3, 0.36, 1.0e-3, 0.18),
         ("CORE-C", 2.0e-3, 4.5e-3, 0.40, 1.4e-3, 0.14)]  # last field: FIXTURE surface-to-ambient Rth [K/W]
loop = []
chosen = None
for name, ae, aw, mlt, vcore, rth in cores:
    ind = pm.gapped_inductor(l_f, i_pk_l, I[0.95], b_max=1.2, a_e=ae, j_rms=3.5e6, k_u=0.4, a_w=aw, mlt=mlt)
    geo_ok = ind["window_use"] <= 0.85 and ind["B_pk"] <= 1.2
    bpk_r = l_f * (d_i / 2) / (ind["N"] * ae)
    tri_r = np.concatenate([np.linspace(-bpk_r, bpk_r, 500), np.linspace(bpk_r, -bpk_r, 500)])
    p_core = pm.igse_loss(1.2, 1.51, 1.74, tri_r, 1 / fsw, vcore)
    d_t = (p_core + ind["P_cu_dc"]) * rth
    ok = geo_ok and d_t <= 60.0
    loop.append({"core": name, "Ap_m4": ae * aw, "N": ind["N"], "window_use": round(ind["window_use"], 3),
                 "B_pk": round(ind["B_pk"], 3), "P_core_W": round(p_core, 1), "P_cu_W": round(ind["P_cu_dc"], 1),
                 "dT_K": round(d_t, 1), "geometric_ok": geo_ok, "feasible": ok})
    if ok and chosen is None:
        chosen = (name, ae, aw, mlt, vcore, ind)
name, ae, aw, mlt, vcore, ind = chosen
b_ripple_pk = l_f * (d_i / 2) / (ind["N"] * ae)
pc_sin = pm.steinmetz_loss(k=1.2, alpha=1.51, beta=1.74, f=fsw, b_pk=b_ripple_pk, v_core=vcore)
tri = np.concatenate([np.linspace(-b_ripple_pk, b_ripple_pk, 500), np.linspace(b_ripple_pk, -b_ripple_pk, 500)])
pc_igse = pm.igse_loss(1.2, 1.51, 1.74, tri, 1 / fsw, vcore)
sinw = b_ripple_pk * np.sin(np.linspace(0, 2 * np.pi, 4000, endpoint=False))
pc_igse_sin = pm.igse_loss(1.2, 1.51, 1.74, sinw, 1 / fsw, vcore)
results["G09"] = {"dI_pp_max": round(d_i, 2), "I_pk_incl_ripple": round(i_pk_l, 2), "Ap_required_m4": ap_req,
                  "design_loop": loop, "chosen": name, "N": ind["N"], "l_gap_mm": round(ind["l_gap"] * 1e3, 3),
                  "R_dc_mohm": round(ind["R_dc"] * 1e3, 3), "P_cu_dc_W": round(ind["P_cu_dc"], 1),
                  "B_ripple_pk_T": round(b_ripple_pk, 4), "Pcore_steinmetz_sine_W": round(pc_sin, 2),
                  "Pcore_iGSE_triangle_W": round(pc_igse, 2), "Pcore_iGSE_sine_check_W": round(pc_igse_sin, 2)}
check("TV-G09-001 iGSE reduces to Steinmetz for sine", pc_igse_sin, pc_sin, rel=0.01)
checks.append(("TV-G09-002 first feasible core", name, "CORE-C", 0, name == "CORE-C"))

# ---- G-11 filter
lf, cf = 300e-6, 50e-6
vph = 415 / math.sqrt(3)
results["G11"] = {"f_res_Hz": round(pm.lc_resonance(lf, cf), 1),
                  "Ic_50Hz": round(pm.filter_cap_current(50, cf, vph), 3),
                  "Ic_60Hz": round(pm.filter_cap_current(60, cf, vph), 3),
                  "gain_noload_50Hz": round(pm.lc_voltage_gain(50, lf, cf), 5),
                  "gain_noload_60Hz": round(pm.lc_voltage_gain(60, lf, cf), 5),
                  "attenuation_at_fsw_dB": round(20 * math.log10(pm.lc_voltage_gain(fsw, lf, cf)), 1)}
check("TV-G11-001 f_res", results["G11"]["f_res_Hz"], 1299.5, abs_=0.1)

# ---- G-12 efficiency
results["G12"] = {"normal_mode_chain_FIXTURE(0.975*0.99*0.975*0.995)": round(pm.chain_efficiency([0.975, 0.99, 0.975, 0.995]), 4),
                  "battery_mode_chain_FIXTURE(0.98*0.99*0.975*0.995)": round(pm.chain_efficiency([0.98, 0.99, 0.975, 0.995]), 4)}

# ---- G-14 control
cd = pm.control_delay(16e3, "single")
cd2 = pm.control_delay(16e3, "double")
results["G14"] = {"Ts_single_us": round(cd["Ts"] * 1e6, 2), "Td_single_us": round(cd["Td"] * 1e6, 2),
                  "lag_at_1kHz_single_deg": round(pm.phase_lag_deg(1e3, cd["Td"]), 2),
                  "Td_double_us": round(cd2["Td"] * 1e6, 2),
                  "lag_at_1kHz_double_deg": round(pm.phase_lag_deg(1e3, cd2["Td"]), 2)}
check("TV-G14-001 lag", results["G14"]["lag_at_1kHz_single_deg"], 33.75, abs_=0.01)

# ---- G-15 protection
results["G15"] = pm.i2t_coordination(18e3, 30e3)

passed = sum(1 for c in checks if c[4])
summary = {"checks_total": len(checks), "checks_passed": passed}
with open("results.json", "w") as f:
    json.dump({"results": results, "summary": summary}, f, indent=2, default=str)
with open("results.md", "w") as f:
    f.write("# PEEP reference worksheet results\n\n")
    f.write("Generated by run_worksheets.py. FIXTURE data are illustrative, not manufacturer data.\n\n")
    f.write(f"Checks passed: {passed}/{len(checks)}\n\n| Check | Value | Expected | Tolerance | Pass |\n|---|---|---|---|---|\n")
    for c in checks:
        f.write(f"| {c[0]} | {c[1] if not isinstance(c[1], float) else round(c[1], 5)} | {c[2] if not isinstance(c[2], float) else round(c[2], 5)} | {c[3] if not isinstance(c[3], float) else round(c[3], 6)} | {'PASS' if c[4] else 'FAIL'} |\n")
    f.write("\n## Results\n\n```json\n" + json.dumps(results, indent=2, default=str) + "\n```\n")
print(json.dumps(results, indent=1, default=str))
print(summary)
for c in checks:
    if not c[4]:
        print("FAIL", c)
sys.exit(0 if passed == len(checks) else 1)
