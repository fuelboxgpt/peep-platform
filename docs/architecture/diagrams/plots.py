import math, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, "../worksheets")
import peep_methods as pm
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})

# D19 ADC/PWM synchronisation timing
fig, ax = plt.subplots(5, 1, figsize=(10, 6.6), sharex=True, gridspec_kw={"height_ratios": [2, 1, 1, 1, 1.2]})
T = 62.5  # us at 16 kHz
t = np.linspace(0, 2 * T, 4000)
carrier = 1 - 2 * np.abs(((t / T) % 1) - 0.5) * 2  # triangle -1..1, peak at t=0.5T? adjust
carrier = np.abs(((t / T) % 1) * 2 - 1) * 2 - 1      # valley at 0.5T (centre), peak at 0, T
ref = 0.35
ax[0].plot(t, carrier, "k", lw=1, label="up-down carrier (centre-aligned)")
ax[0].axhline(ref, color="tab:blue", ls="--", lw=1, label="duty compare value (shadow → active at update)")
ax[0].set_ylabel("counter"); ax[0].legend(loc="upper right", fontsize=8)
for k in range(3):
    ax[0].axvline(k * T, color="tab:red", lw=0.8, alpha=0.6)
    ax[0].axvline(k * T + T / 2, color="tab:green", lw=0.8, alpha=0.6)
pwm_h = (carrier < ref).astype(float)
dead = 1.0  # us
pwm_l = 1 - pwm_h
# apply dead time: delay rising edges
def delay_rise(sig, td):
    out = sig.copy(); dt = t[1] - t[0]; n = int(td / dt)
    rising = np.where(np.diff(sig) > 0)[0]
    for r in rising: out[r + 1:r + 1 + n] = 0
    return out
ax[1].step(t, delay_rise(pwm_h, dead), "tab:blue", where="post"); ax[1].set_ylabel("S_hi gate")
ax[2].step(t, delay_rise(pwm_l, dead), "tab:orange", where="post"); ax[2].set_ylabel("S_lo gate")
adc = np.zeros_like(t)
for k in range(3):
    c = k * T  # sample at carrier peak = mid of S_lo-on / zero-vector centre
    adc[(t >= c) & (t < c + 1.5)] = 1
ax[3].step(t, adc, "tab:green", where="post"); ax[3].set_ylabel("ADC S/H")
isr = np.zeros_like(t)
for k in range(2):
    s = k * T + 2.0
    isr[(t >= s) & (t < s + 18)] = 1
ax[4].step(t, isr, "tab:purple", where="post"); ax[4].set_ylabel("ctrl ISR")
ax[4].annotate("EOC→ISR latency + WCET (≤ budget)", xy=(2, 0.5), xytext=(22, 0.6), fontsize=8, arrowprops=dict(arrowstyle="->"))
ax[4].annotate("shadow write before\nupdate event at T", xy=(T, 0.1), xytext=(T + 6, 0.55), fontsize=8, arrowprops=dict(arrowstyle="->"))
ax[4].set_xlabel("time [µs]  (f_sw = 16 kHz, T_PWM = 62.5 µs, single-update; values illustrative)")
fig.suptitle("D19 — ADC/PWM synchronisation: sample at carrier peak, compute, update at next period", fontsize=11)
fig.tight_layout(); fig.savefig("../img/D19_adc_pwm_timing.png", dpi=150); plt.close(fig)

# D18 firmware task/ISR timing (Gantt-like)
fig, ax = plt.subplots(figsize=(10, 4.2))
rows = ["HW trip path", "PWM update ISR", "ADC EOC ISR (inner loop)", "Outer loop task 1 kHz", "Comms task (CAN-FD)", "Background/logging"]
ylim = len(rows)
def bar(row, start, dur, color, txt=None):
    y = ylim - 1 - rows.index(row)
    ax.broken_barh([(start, dur)], (y - 0.35, 0.7), facecolors=color)
    if txt: ax.text(start + dur / 2, y, txt, ha="center", va="center", fontsize=7, color="white")
for k in range(16):
    s = k * 62.5
    bar("ADC EOC ISR (inner loop)", s + 2, 18, "tab:blue")
    bar("PWM update ISR", s + 58, 2, "tab:green")
for k in range(1):
    bar("Outer loop task 1 kHz", 21, 120, "tab:orange", "outer loop (preempted by ISR)")
bar("Outer loop task 1 kHz", 21, 0, "tab:orange")
bar("Comms task (CAN-FD)", 300, 90, "tab:purple", "CAN frame handling")
bar("Background/logging", 420, 400, "tab:gray", "background (lowest priority)")
bar("HW trip path", 700, 1.5, "tab:red")
ax.annotate("fault → PWM break < 1 µs\n(no software in path)", xy=(701, ylim - 1), xytext=(760, ylim - 1.6), fontsize=8, arrowprops=dict(arrowstyle="->"))
ax.set_yticks(range(ylim)); ax.set_yticklabels(rows[::-1]); ax.set_xlim(0, 1000)
ax.set_xlabel("time [µs] over one 1 kHz outer-loop period (16 inner-loop periods at 16 kHz); budgets illustrative")
ax.set_title("D18 — Firmware task/ISR timing: priority-ordered execution classes")
ax.grid(axis="x", alpha=0.3); fig.tight_layout(); fig.savefig("../img/D18_fw_timing.png", dpi=150); plt.close(fig)

# D28 device current waveforms (2L VSI, upper position) — worked example of method wave.2l_carrier_based
ipk = math.sqrt(2) * pm.three_phase_line_current(100e3, 415, 0.95); m = pm.modulation_index(415, 750); phi = math.acos(0.95)
th, duty, i, t_on, d_on = pm.leg_waveforms_2l(ipk, m, phi, 720)
fig, ax = plt.subplots(2, 1, figsize=(10, 5), sharex=True)
deg = np.degrees(th)
ax[0].plot(deg, i, "k", label="phase current i_A(θ)"); ax[0].plot(deg, duty * 250, "tab:blue", ls="--", label="upper duty d(θ) × 250 A")
ax[0].set_ylabel("A"); ax[0].legend(fontsize=8); ax[0].grid(alpha=0.3)
ax[1].plot(deg, t_on * np.abs(i), "tab:red", label="S_hi IGBT: d·|i| (i>0)")
ax[1].plot(deg, d_on * np.abs(i), "tab:green", label="S_hi reverse diode: d·|i| (i<0)")
ax[1].set_xlabel("θ = ωt [deg]"); ax[1].set_ylabel("A (cycle-averaged)"); ax[1].legend(fontsize=8); ax[1].grid(alpha=0.3)
fig.suptitle("D28 — Switching-cycle-averaged device currents, 100 kW, 415 V, PF 0.95, V_dc 750 V, m = %.3f" % m)
fig.tight_layout(); fig.savefig("../img/D28_device_currents.png", dpi=150); plt.close(fig)

# D29 electrothermal convergence
igbt = pm.SwitchModel(0.80, 2.2e-3, -1.0e-3, 0.004, 0.060, 300, 600, 0.003)
diode = pm.SwitchModel(0.90, 1.6e-3, -1.5e-3, 0.003, 0.018, 300, 600, 0.004)
thp = pm.ThermalPath(0.09, 0.15, 0.03, 0.015, 6)
et = pm.electrothermal_solve(ipk, m, phi, 750, 16e3, igbt, diode, thp, 40.0, tj_limit=250, n=720)
h = np.array(et["hist"])
fig, ax1 = plt.subplots(figsize=(8, 3.8))
ax1.plot(h[:, 0], h[:, 1], "o-", label="T_j IGBT [°C]"); ax1.plot(h[:, 0], h[:, 2], "s-", label="T_j diode [°C]")
ax1.set_xlabel("iteration k"); ax1.set_ylabel("°C"); ax1.grid(alpha=0.3)
ax2 = ax1.twinx(); ax2.semilogy(h[:, 0], h[:, 5], "k--", label="residual max|ΔT| [K]"); ax2.axhline(0.01, color="r", lw=0.8); ax2.set_ylabel("residual [K]")
ax1.legend(loc="center right", fontsize=8); ax2.legend(loc="upper right", fontsize=8)
ax1.set_title("D29 — Solver group SG-ET: fixed-point iteration (relaxation 0.7), tol 0.01 K, %d iterations (FIXTURE device data)" % et["iterations"], fontsize=9)
fig.tight_layout(); fig.savefig("../img/D29_electrothermal.png", dpi=150); plt.close(fig)
print("plots ok", et["status"], et["iterations"])
