"""Quantitative change-impact worksheets for Part P (P.6.1, P.6.4, P.6.5, P.6.6).
All device, core and battery data are FIXTURES (illustrative), not manufacturer data.
Writes change_impact.json. Exit 1 if a self-check fails."""
import json, math, sys
import numpy as np
import peep_methods as pm

V_LL, P, PF, VDC, TAMB = 415.0, 100e3, 0.95, 750.0, 40.0
TJ_DESIGN_LIMIT = 150.0  # FIXTURE design limit (policy value, not a datasheet value)
phi = math.acos(PF)
I = pm.three_phase_line_current(P, V_LL, PF)
ipk = math.sqrt(2) * I
igbt_a = pm.SwitchModel(0.80, 2.2e-3, -1.0e-3, 0.004, 0.060, 300, 600, 0.003)
igbt_b = pm.SwitchModel(0.70, 2.0e-3, -1.0e-3, 0.004, 0.078, 300, 600, 0.003)  # FIXTURE: lower Vce, higher Esw
diode = pm.SwitchModel(0.90, 1.6e-3, -1.5e-3, 0.003, 0.018, 300, 600, 0.004)
th = pm.ThermalPath(0.09, 0.15, 0.03, 0.015, 6)
L_F, C_F = 300e-6, 50e-6
cores = [("CORE-A", 1.0e-3, 2.0e-3, 0.30, 0.6e-3, 0.25), ("CORE-B", 1.5e-3, 4.0e-3, 0.36, 1.0e-3, 0.18),
         ("CORE-C", 2.0e-3, 4.5e-3, 0.40, 1.4e-3, 0.14)]
out, fails = {}, []

def thermal(fsw, igbt, m=None):
    m = m or pm.modulation_index(V_LL, VDC)
    r = pm.electrothermal_solve(ipk, m, phi, VDC, fsw, igbt, diode, th, TAMB, tj_limit=250, n=720)
    return {"status": r["status"], "iterations": r["iterations"], "Tj_T": round(r.get("Tj_T", float("nan")), 2),
            "Tj_D": round(r.get("Tj_D", float("nan")), 2), "P_T": round(r.get("P_T", float("nan")), 1),
            "P_D": round(r.get("P_D", float("nan")), 1), "P_inverter_6pos_W": round(6 * r.get("P_pos", float("nan")), 0),
            "TC_Tj_le_limit": (r.get("Tj_T", 1e9) <= TJ_DESIGN_LIMIT and r.get("Tj_D", 1e9) <= TJ_DESIGN_LIMIT)}

def inductor(fsw):
    d_i = pm.inverter_ripple_pp_max(VDC, L_F, fsw)
    i_pk_l = ipk + d_i / 2
    for name, ae, aw, mlt, vcore, rth in cores:
        ind = pm.gapped_inductor(L_F, i_pk_l, I, b_max=1.2, a_e=ae, j_rms=3.5e6, k_u=0.4, a_w=aw, mlt=mlt)
        bpk = L_F * (d_i / 2) / (ind["N"] * ae)
        tri = np.concatenate([np.linspace(-bpk, bpk, 500), np.linspace(bpk, -bpk, 500)])
        pc = pm.igse_loss(1.2, 1.51, 1.74, tri, 1 / fsw, vcore)
        dt = (pc + ind["P_cu_dc"]) * rth
        if ind["window_use"] <= 0.85 and ind["B_pk"] <= 1.2 and dt <= 60:
            return {"dI_pp": round(d_i, 2), "core": name, "N": ind["N"], "P_core_W": round(pc, 1),
                    "P_cu_W": round(ind["P_cu_dc"], 1), "dT_K": round(dt, 1)}
    return {"dI_pp": round(d_i, 2), "core": None}

def filt(fsw, f_out=50):
    return {"f_res_Hz": round(pm.lc_resonance(L_F, C_F), 1),
            "atten_at_fsw_dB": round(20 * math.log10(pm.lc_voltage_gain(fsw, L_F, C_F)), 1),
            "fsw_over_fres": round(fsw / pm.lc_resonance(L_F, C_F), 2)}

def control(fsw):
    cd = pm.control_delay(fsw, "single")
    return {"Ts_us": round(cd["Ts"] * 1e6, 2), "Td_us": round(cd["Td"] * 1e6, 2),
            "lag_at_1kHz_deg": round(pm.phase_lag_deg(1e3, cd["Td"]), 2),
            "isr_budget_us_at_70pct": round(0.7 * cd["Ts"] * 1e6, 2)}

# P.6.1 semiconductor change (IGBT-A -> IGBT-B) at 16 kHz
out["P61_semiconductor"] = {"before_IGBT_A": thermal(16e3, igbt_a), "after_IGBT_B": thermal(16e3, igbt_b)}

# P.6.4 switching-frequency change
out["P64_fsw"] = {}
for f in (16e3, 12e3, 20e3):
    out["P64_fsw"][f"{int(f/1e3)}kHz"] = {"thermal": thermal(f, igbt_a), "inductor": inductor(f),
                                          "filter": filt(f), "control": control(f)}

# P.6.5 battery voltage window change (FIXTURE windows), boost to 750 V, 20 kHz, 30 % ripple
pbat = P / 0.96
out["P65_battery"] = {}
for label, vmin, vmax in (("before_480_700V", 480, 700), ("after_400_700V", 400, 700)):
    b = pm.boost_ccm(vmin, VDC, pbat, 20e3, 0.3)
    out["P65_battery"][label] = {"I_bat_at_Vmin_A": round(pm.battery_current(pbat, vmin), 1),
                                 "boost_D_at_Vmin": round(b["D"], 4), "boost_L_uH": round(b["L"] * 1e6, 1),
                                 "V_switch_stress_V": VDC, "Vmax_below_Vdc": vmax < VDC,
                                 "I2_conduction_ratio_vs_before": None}
r0 = out["P65_battery"]["before_480_700V"]["I_bat_at_Vmin_A"]; r1 = out["P65_battery"]["after_400_700V"]["I_bat_at_Vmin_A"]
out["P65_battery"]["after_400_700V"]["I2_conduction_ratio_vs_before"] = round((r1 / r0) ** 2, 3)

# P.6.6 output frequency 50 -> 60 Hz
out["P66_fout"] = {}
for f in (50, 60):
    xl = 2 * math.pi * f * L_F
    v_drop = xl * I
    vph = V_LL / math.sqrt(3)
    # inverter-side phase voltage magnitude needed (resistive-inductive phasor, load at PF 0.95 lagging)
    v_inv = abs(complex(vph, 0) + complex(0, xl) * I * complex(PF, -math.sin(phi)))
    m_req = 2 * math.sqrt(2) * v_inv / VDC  # SPWM, peak phase / (Vdc/2)
    out["P66_fout"][f"{f}Hz"] = {"X_L_ohm": round(xl, 4), "V_L_drop_V": round(v_drop, 2),
                                 "V_inv_phase_rms_V": round(v_inv, 2), "m_SPWM_required": round(m_req, 4),
                                 "Ic_filter_A": round(pm.filter_cap_current(f, C_F, vph), 3),
                                 "no_load_gain": round(pm.lc_voltage_gain(f, L_F, C_F), 5),
                                 "avg_device_loss_unchanged": True}

# self-checks
if out["P64_fsw"]["12kHz"]["inductor"]["dI_pp"] != round(VDC / (4 * L_F * 12e3), 2): fails.append("ripple 12k")
if out["P64_fsw"]["16kHz"]["thermal"]["Tj_T"] != 118.28: fails.append("baseline Tj_T")
if not out["P66_fout"]["60Hz"]["Ic_filter_A"] > out["P66_fout"]["50Hz"]["Ic_filter_A"]: fails.append("Ic")
json.dump(out, open("change_impact.json", "w"), indent=2)
print(json.dumps(out, indent=1))
print("FAILS", fails)
sys.exit(1 if fails else 0)
