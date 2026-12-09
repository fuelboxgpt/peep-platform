# S3-LOSS — decisions for the owner

**Status of every row: PROPOSED — built to the recommended option, pending owner answer.** Nothing here is approved.
Design record: `docs/adr/DR-068.md`. Register rows: DR-068, RC-098, RC-099, RC-100, OI-084, OI-085, OI-086, OI-087,
OD-08 (status note).

Plain names: a *curve* is a datasheet graph stored as numbers (for example the on-state voltage against current at three
temperatures); a *position* is one switch place of the inverter (six: upper and lower in legs A, B, C); a *device* is
one part at a position (several when parts are paralleled); T_j is the junction temperature of a device.

| ID | Question in plain language | Options | Recommended / built | If the answer is different | Owner answer |
|---|---|---|---|---|---|
| L-01 | **Where the loss methods sit.** The analysis plan works per stage | (a) one method at the inverter stage that names all six positions and gives results per position; (b) one method application per position (needs per-position analyses in the planner) | **(a) built**: each method reads the device at each of the six positions and writes six sets of results | (b): planner change; smaller manifests | |
| L-02 | **Which junction temperature the losses use now** (the electro-thermal loop is S3-THERM) | (a) an entered value per device and operating point (marked ASSUMED), UNKNOWN if not entered; (b) the curve's reference temperature as a default | **(a) built**: G-07 says "T_j from SG-ET" and gives no default; nothing is defaulted. Two values per position: transistor and diode | (b): would contradict "UNKNOWN is never defaulted" | |
| L-03 | **The sampled waveform** (RC-098). D.2 says the waveform is stored as an artefact | (a) the waveform method gives the average and RMS device currents; the loss methods rebuild the same 720-point waveform from the same inputs; nothing large is stored; (b) store and pass the 720-point waveform between methods | **(a) built** | (b): a new storage form for series values, replay of series, larger evidence | |
| L-04 | **How a calculation reads a datasheet curve** (D.3.1) | (a) the method names the curve (for example `v_ce_vs_ic_tj`) and the position; the run finds exactly one such curve on the assigned part; the calculation asks the platform's one interpolator for values; the run records which curve and its fingerprint; (b) the curve is copied into the calculation's own code | **(a) built**: no extrapolation unless the curve itself declares it; a changed curve after a freeze is caught on replay | (b): each method would carry its own interpolation; the D.8 rule would be enforced in many places | |
| L-05 | **When a switching loss is "out of the model's range"** (RC-099). D.8 says "outside the curve's (i, V) range", G-07 says "current above the curve maximum, T_j outside the curve temperatures" | (a) as G-07: current and T_j are checked; the voltage effect follows the D.8 law (V/V_ref)^k_v without a range check (the data give the energy at one voltage); (b) flag every operating point whose DC voltage differs from the test voltage | **(a) built**; a declared voltage range for k_v is open (OI-084) | (b): every point away from 600 V is flagged, the G-07 example at 750 V included | |
| L-06 | **Loss totals** (RC-100). G-07 names three methods; the thermal and efficiency work needs totals | (a) a fourth method `loss.position_total`: per device P_T, P_D, per position n·(P_T + P_D), per stage the sum; (b) the thermal method adds them itself | **(a) built** | (b): drop the fourth method; S3-THERM sums | |
| L-07 | **Does the run's plan list the curves?** | (a) yes, as an extra list in the existing plan format, only when a curve is read; older runs are untouched; (b) a new plan format 3 | **(a) built** | (b): a format-3 replay branch | |
| L-08 | **Parallel parts (OD-08, S3-Q3)** | (a) n equal parts share the current equally; the loss results are per part; the position total is n × per part; (b) per-part objects | **(a) built** (the recommended S3-Q3 option) | (b): uneven sharing possible; more objects | |
| L-09 | **Separate (discrete) diodes** (OI-086) | (a) now only the co-packed diode of an IGBT module: its curves are read from the switch position's part; a design with discrete diode positions gives "missing component data"; (b) also read diode positions now | **(a) built** | (b): a second method version reading the diode positions, chosen by applicability (not built yet, RC-090) | |
| L-10 | **Efficiency from device losses** (OI-085) | (a) not wired now: G-12 says losses come from G-07 but gives no method form; the stage semiconductor total is available; (b) a new method η = P_out/(P_out + ΣP_loss) | **(a) built** (nothing wired) | (b): you confirm the formula and which losses count | |
| L-11 | **One missing part at one position** (OI-087) | (a) the method gives no losses at any position for that operating point (one status per operating point, D.4); (b) losses for the other five positions | **(a) built** | (b): per-output status in the method framework | |
| L-12 | **Switching energy: curve or single numbers** | (a) the energy-versus-current-and-temperature curve, scaled to the DC voltage by the D.8 law; the single datasheet numbers (E_sw at 300 A, 600 V, 125 °C; temperature coefficient) serve as the independent check; (b) only the single numbers (the D.8 default formula) | **(a) built**: exact for the linear FIXTURE device; for a real, curved characteristic the curve is used as it is | (b): no current/temperature range check; curved characteristics approximated | |

## Not decided here

S3-Q1 (calibration product: no loss number is called validated), S3-Q2 (real devices: FIXTURE only), S3-Q4, S3-Q6
are unchanged by this task. S3-Q7 (N = 720) is applied as the source value it is.
