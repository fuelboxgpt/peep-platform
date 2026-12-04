# Appendix B — Worksheet results

The reference worksheets are executable Python: `worksheets/peep_methods.py`, `run_worksheets.py` and `change_impact.py`. They are delivered in the source package. The tables below are their generated output at the time of this build. FIXTURE data are illustrative and are not manufacturer data.

**How to run.** `python3 run_worksheets.py` exits with code 0 only if all checks pass. `python3 change_impact.py` reproduces the Part P numbers.

## B.1 Golden-vector and oracle checks

Checks passed: 36/36

| Check | Value | Expected | Tolerance | Pass |
|---|---|---|---|---|
| TV-G01-001 100kW 415V PF1 | 139.12055 | 139.1199 | 0.01 | PASS |
| TV-G01-002 PF0.95 | 146.44268 | 146.442 | 0.01 | PASS |
| TV-G01-003 PF0.90 | 154.57839 | 154.5777 | 0.01 | PASS |
| TV-G01-004 125kVA | 173.901 | 173.9 | 0.01 | PASS |
| TV-G01-005 kV invariance | 146.44268 | 146.44268 | 0.0 | PASS |
| TV-G01-N1 PF=0 | PARAM_RANGE_VIOLATION | PARAM_RANGE_VIOLATION | 0 | PASS |
| TV-G01-N2 V=0 | PARAM_RANGE_VIOLATION | PARAM_RANGE_VIOLATION | 0 | PASS |
| TV-G01-N3 NaN | INVALID_INPUT | INVALID_INPUT | 0 | PASS |
| TV-G04-001 SPWM | 677.69216 | 677.69 | 0.01 | PASS |
| TV-G04-002 SVPWM | 586.89863 | 586.89 | 0.01 | PASS |
| TV-G04-N1 unknown modulation | MODEL_NOT_APPLICABLE | MODEL_NOT_APPLICABLE | 0 | PASS |
| TV-G02-001 Vdo | 560.44691 | 560.45 | 0.01 | PASS |
| TV-G02-002 Vdo -10% | 504.40222 | 504.41 | 0.01 | PASS |
| TV-G02-003 Vpk | 586.89863 | 586.9 | 0.01 | PASS |
| TV-G02-004 overlap drop | 2.25 | 2.25 | 0.01 | PASS |
| TV-G03-001 hold-up C | 0.00286 | 0.00286 | 0.0 | PASS |
| TV-G03-002 Icap closed form vs oracle | 82.75205 | 82.75207 | 0.827521 | PASS |
| TV-G03-003 Icap m=0.3 pf=1.0 | 55.87904 | 55.87906 | 0.558791 | PASS |
| TV-G03-003 Icap m=0.6 pf=0.8 | 57.41248 | 57.41246 | 0.574125 | PASS |
| TV-G03-003 Icap m=0.9 pf=0.5 | 51.80574 | 51.8056 | 0.518056 | PASS |
| TV-G03-003 Icap m=1.0 pf=0.0 | 52.50376 | 52.50352 | 0.525035 | PASS |
| TV-G03-004 precharge t95 | 0.17974 | 0.17974 | 0.0001 | PASS |
| TV-G05-001 energy | 131.57895 | 131.5789 | 0.001 | PASS |
| TV-G05-N1 undeliverable power detected | POWER_NOT_DELIVERABLE | POWER_NOT_DELIVERABLE | 0 | PASS |
| TV-G06-001 boost D | 0.36 | 0.36 | 0.0 | PASS |
| TV-G07-001 Pcond_T waveform vs closed form | 67.17344 | 67.17344 | 0.335867 | PASS |
| TV-G07-002 Pcond_D waveform vs closed form | 11.08031 | 11.08032 | 0.055402 | PASS |
| TV-G07-003 Psw_T waveform vs closed form | 263.68942 | 263.68947 | 1.318447 | PASS |
| TV-G07-004 I_avg_T+I_avg_D = Ipk/pi (per position) | 65.92236 | 65.92237 | 0.065922 | PASS |
| TV-G08-001 electrothermal converges | CONVERGED | CONVERGED | 0 | PASS |
| TV-G08-N1 runaway flagged | OUT_OF_MODEL_RANGE | OUT_OF_MODEL_RANGE | 0 | PASS |
| TV-G08-N2 iteration budget | SOLVER_NOT_CONVERGED | SOLVER_NOT_CONVERGED | 0 | PASS |
| TV-G09-001 iGSE reduces to Steinmetz for sine | 69.37882 | 69.37883 | 0.693788 | PASS |
| TV-G09-002 first feasible core | CORE-C | CORE-C | 0 | PASS |
| TV-G11-001 f_res | 1299.5 | 1299.5 | 0.1 | PASS |
| TV-G14-001 lag | 33.75 | 33.75 | 0.01 | PASS |

## B.2 Full results

The full-precision output is in `worksheets/results.json` and `worksheets/change_impact.json`. These are the values cited in Parts G and P.
