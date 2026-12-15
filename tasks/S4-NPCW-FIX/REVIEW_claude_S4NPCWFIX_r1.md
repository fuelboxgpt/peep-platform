# Review — S4-NPCW-FIX — deliverables (NPC switching losses at V_dc,hi; battery k-factor test; S4 round-1 records) — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061, DR-074); 2026-12-15 |
| Reviewed branch / commit | `task/S4-NPCW-FIX` at `80512e6` (base `main` `0ce6a56`); final code commit `6b59302`; records commits `3b619e9`, `80512e6` |
| Inputs read | Change set `git diff 0ce6a56..80512e6` (32 files) and every changed file. Files the change touches: `src/peep/analysis/methods/kernels/loss_switching_npc3l_v1_0_0.py` (the kernel the new one copies; diffed line by line); `src/peep/analysis/plan.py` (`in_range`, `_candidates`: how `^1.0` / `^2.0` resolve, to check N-01); `src/peep/knowledge/loader.py` (grep `change_class`: whether a package class is checked); `tools/packages/build_s4npcw_packages.py` (imported read-only by the new builder); `tools/packages/build_s4bat_packages.py` (plant site of KB-5); `tests/db/test_s4np_api.py`, `test_s4npcw_api.py`, `test_s3comp_api.py`, `test_s2meth_api.py`, `test_s2rel_api.py`, `test_s2runb_api.py`, `test_s3plan_api.py` (helpers the new API tests import); `packages/components/fixture_devices.json` (FIXTURE curves used for the hand values); `packages/fixtures/topo.*` (every binding of an NPC method, to check no other topology picks up 2.0.0); register CSVs (re-gating and status checks); `tools/ci/change_scope.sh` (records-only check). Task inputs: `TASK_BRIEF.md`, `DECISIONS.md`, `CLAUDE.md`, `tasks/README.md`; `tasks/S4/DECISIONS.md` Q-1…Q-7; `tasks/S4/REVIEW_claude_S4ST_r1.md` only the rows PR-S4ST-001…-007, plants 42/43, probe P3 and Q-1…Q-7 (named by the brief). `RESULT_r1.md` read after the probes below were run and written down |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** — no CRITICAL or MAJOR finding; one MINOR records finding (PR-S4NPCWFIX-001) and five observations |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | full suite once | Not re-run (caller's instruction; the author's run on `6b59302`: `3717 passed, 267 skipped` + `3 passed` serial). Everything after `6b59302` is records only: `bash tools/ci/change_scope.sh 6b59302 80512e6` → `records`. Targeted, in a `git archive 80512e6` copy with its own `src/` first on `PYTHONPATH`: `pytest tests/contracts/test_s4npcwfix_packages.py tests/contracts/test_s4bat_packages.py tests/contracts/test_shipped_packages.py tests/db/test_s4npcwfix_api.py tests/db/test_s4bat_api.py` → `132 passed, 2 skipped in 222.48s` (the 2 skips are the change-set tests, which need git history); in the clone: `pytest tests/contracts/test_s4npcwfix_packages.py tests/contracts/test_s4bat_packages.py -k change_set` → `2 passed` |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates | every CSV under `docs/architecture/registers/csv/`: no duplicate ID (Open_issues 108, ADR 87, Reconciliation 118, Open_decisions 33, …) |
| 5 | migration chain, one head | `alembic heads` → `0025 (head)`; no migration in the change set |
| 6 | records checks (DR-087) | `pytest -q tests/contracts tests/golden` → `914 passed in 46.99s`; `python3 tools/dashboard/status.py /tmp/dash` → exit 0 |

## Known bug types (from the brief)

Each defect was planted alone in a fresh `git archive 80512e6` copy; builders re-run where the plant touches a builder,
the kernel (its hash is in the manifest) or the worksheet, so the defect ships as a real one would.

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| KB-1 | `tests/db/test_s4npcwfix_api.py` | 10 passed | (a) kernel `scale = (0.5 * v_dc / …)` instead of `v_comm`, regenerated; (b) builder: `v_dc_comm` bound to `port.dc_bus.v_dc_lo` (review plant 42 mirror), regenerated | yes: (a) `ERROR test_kb1_…` at setup — publication refuses the package because its vectors (worksheet and hand) disagree with the kernel; (b) `FAILED test_kb1_switching_and_recovery_loss_at_700_800_v_equal_the_hand_worked_values` |
| KB-2 | same | 10 passed | (a) kernel `_operating(…, vals['v_dc_comm'])` (m from V_dc,hi), regenerated; (b) builder: the new method's `v_dc` bound to `port.dc_bus.v_dc_hi` (review plant 42), regenerated | yes: (a) `ERROR test_kb1_…` (vectors refuse publication); (b) `FAILED test_kb2_overmodulation_at_the_lower_voltage_withholds_the_switching_loss_too` |
| KB-3 | same | 10 passed | builder: revision 1.3.0 keeps SWITCHING_LOSS `^1.0`, regenerated | yes: `FAILED test_kb1_…` (method 1.0.0 used) |
| KB-4 | `tests/contracts/test_s4npcwfix_packages.py` | 34 passed | one comment added to `loss_switching_npc3l_v1_0_0.py` | yes: `FAILED test_kb4_kernel_1_0_0_is_byte_identical_and_still_named_by_methods_npc_1_1_0` |
| KB-5 | `tests/db/test_s4bat_api.py` + `tests/contracts/test_s4bat_packages.py` | 8 + 26 passed | S4-BAT builder: `k_temp` bound to `bat.string.k_age` (review plant 43), regenerated | yes, both: `FAILED test_kb5_three_different_k_factors_give_the_hand_worked_autonomy_and_energy`; `FAILED test_kb5_each_battery_method_input_is_bound_to_its_own_definition[bat.energy_nominal]` |

Every shared test catches its own bug type. Review plants 42 (b of KB-2), its mirror (b of KB-1) and 43 (KB-5) are KILLED
(acceptance 3).

## Probes (P1…P8, `tasks/README.md`)

All through HTTP + PostgreSQL (`Stack`, the FIXTURE parts of the existing tests), with a probe file in the archive copy
only (not committed). Inputs differ from the author's (pf 0.8, V_dc,hi 900 V, a test-local clamp diode with k_v,rr 1.5,
a second operating point, a design built before the new packages were published).

| Probe type | What was tried | Real output | Defect? |
|---|---|---|---|
| P7 by hand | Revision 1.3.0, V_dc,lo 700 V, V_dc,hi 900 V, **pf 0.8**, T_j entered 125 °C; clamp diode with **k_v,rr = 1.5**. By hand Î = √2·P/(√3·V_LL·pf) = 245.933 A; P = f_sw·((450/600)^k)·s·Î·w/(2π) with s = 2e-4 J/A (E_sw) or 6e-5 J/A (E_rr) and w = 1 + pf (T1, T4, Dc1, Dc2) or 1 − pf (T2, D1, D4) | `p_sw_t_a_s1: platform 105.83526 hand 105.6818 rel +1.45e-03`; `p_sw_t_c_s4: 105.83526 / 105.6818 +1.45e-03`; `p_rr_a_dc1: 27.49681 hand 27.4569 rel +1.45e-03` (k 1.5 applied: at k = 1 it would be 31.71 W); `p_rr_b_dc2` same; `p_sw_t_a_s2: 11.58907 hand 11.7424 rel -1.31e-02`; `p_rr_d_a_s1`, `p_rr_d_b_s4: 3.47672 hand 3.5227 rel -1.31e-02` | no (the −1.3 % is the 720-sample sum, inherited from 1.0.0: PR-S4NPCWFIX-002) |
| P1 missing input | `port.dc_bus.v_dc_hi` set `UNKNOWN` (with a missing-data reason) on a 1.3.0 and on a 1.2.0 design | 1.3.0: `assessment INCOMPLETE SWITCHING_LOSS statuses {'UNKNOWN_INPUT'}`, currents and conduction `{'OK'}`; 1.2.0: `assessment INCOMPLETE SWITCHING_LOSS statuses {'OK'}` (1.0.0 does not read V_dc,hi; TC-04 makes it INCOMPLETE) | no |
| P2 out of range | V_dc,hi 650, 699.999, 700, 700.001, 0, −800, 1e9 V at V_dc,lo 700 V | entry accepts all (`PUT 200`). 650 / 699.999 / 0 / −800: `INCOMPLETE; p_sw_t_a_s1 None PARAM_RANGE_VIOLATION`, run finding `PARAM_RANGE_VIOLATION (V_dc,hi = 650 V is below V_dc,lo = 700 V (or not > 0): the commutated voltage is the highest DC voltage of the context)`; 700: `FEASIBLE 77.20011`; 700.001: `FEASIBLE 77.20022`; 1e9: `INFEASIBLE; p_sw_t_a_s1 110285874.38 OK` | no (N-02 holds; the 1e9 case: PR-S4NPCWFIX-005) |
| P3 change after the fact | (a) 1.2.0 design with the full chain and the T_j rules: V_dc,hi 800 → 900 V; (b) 1.3.0 design: V_dc,hi 800 → 850 V | (a) `stale analyses []; stale rules ['TC-04', 'npc.tc04_clamp']`; re-run: `changed outputs after rerun: 0` (answer A); (b) `stale analyses ['CONDUCTION_LOSS', 'DEVICE_LOSS_TOTALS', 'JUNCTION_TEMPERATURE', 'SWITCHING_LOSS']; stale rules ['TC-04', 'npc.tc04_clamp', 'npc.tj_limit_clamp', 'thermal.tj_limit_d', 'thermal.tj_limit_t']` (CONDUCTION_LOSS through the SG-ET T_j; currents, NP and ripple stay current) | no |
| P5 old data / N-01 | Stack with every package **except** methods.npc 1.3.0 and topo.inverters 2.20.0; a 1.2.0 design run, submitted, frozen, replayed; a second 1.2.0 draft run; then the two new packages published into the tenant; replay again; SWITCHING_LOSS of the draft resolved again and run | `P5 replay before publication: REPRODUCED`; `P5 replay after publication: REPRODUCED`; `P5 re-resolve on the 1.2.0 draft after publication: 200 {'method': 'loss.switching_npc3l@1.0.0', 'resolution_mode': 'FIXED_BY_TOPOLOGY', …}`; `changed outputs on the 1.2.0 draft after publication + re-resolve: 0` | no |
| P6 API boundaries | resolve SWITCHING_LOSS with an explicit method: 1.0.0 on a 1.3.0 design, 2.0.0 on a 1.2.0 design, the bare key on 1.3.0 | `409 METHOD_BINDING_UNRESOLVED … loss.switching_npc3l@1.0.0 is not a candidate for sys/inverter[1]::SWITCHING_LOSS`; `409 … loss.switching_npc3l@2.0.0 is not a candidate …`; bare key `200 … "candidates":[{"method":"loss.switching_npc3l","version":"^2.0"}]` | no |
| P8 seam (envelope) | 1.3.0 design with a second operating point `ENV-R/OP2` (V_dc,lo 700, V_dc,hi 900) next to OP1 (700/800) | `ENV-NP/OP1 i_avg_t_a_s1 48.1237 / ENV-R/OP2 48.1237`; `p_sw_t_a_s1 88.2287 / 99.2573` (ratio 1.12500 = 9/8); `p_rr_a_dc1 26.4686 / 29.7772` (9/8); `assessment FEASIBLE` — V_dc,hi is read per context | no |
| P4 freeze / replay / tamper | Covered by the author's test `test_p8_…` (tamper of `p_sw_t_a_s1` → `409 LOCKFILE_INTEGRITY_FAILURE`), which passed in run 1; my P5 adds replay across a later publication | see P5 | no |

N-01 claim checked in the code: `plan.in_range("1.1.0", "^1.0")` is true (same major, ≥ 1.0) and `_candidates` takes
`max(match, key=_ver)` — the highest version in range. No other topology binds an NPC method without a range
(every `topo.*` binding printed). With the brief's 1.1.0 (author plant 12b, re-run below) a 1.2.0 design resolves
`loss.switching_npc3l@1.1.0`, so answer A would break; with 2.0.0 it holds (P5). The claim is true.

## Planted defects (reviewer's own, at least 10)

Each alone in a fresh `git archive 80512e6` copy, builder re-run (so the manifest hash and vectors follow). Tests: the
four contract files (`test_s4npcwfix_packages.py`, `test_s4npcw_packages.py`, `test_s4bat_packages.py`,
`test_shipped_packages.py`), then `tests/db/test_s4npcwfix_api.py`; for the battery plant `test_s4bat_packages.py` and
`test_s4bat_api.py`.

| # | Defect planted | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| R1 | kernel: N-02 refusal reduced to `if v_comm <= 0:` (V_dc,hi < V_dc,lo accepted) | contracts, API | KILLED | `test_the_new_versions_pass_the_loader_checks_and_are_labelled_fixture` (vector TV-S4NPCWFIX-S-N2); API: publication refused |
| R2 | kernel: commutated voltage = mean of V_dc,hi and V_dc,lo (`0.25 * (v_comm + v_dc)`) | contracts, API | KILLED | same (vectors) |
| R3 | kernel: the transistor job reads the diode exponent (`"V_CE", f"k_vd_{p}"`) | contracts, API | KILLED (contracts only; API 10 passed, every FIXTURE k = 1) | `test_the_voltage_exponents_scale_the_commutated_voltage` |
| R4 | kernel: V_dc,hi = V_dc,lo refused (`v_comm <= v_dc`) | contracts, API | KILLED | `test_the_new_versions_pass_the_loader_checks…` (1.0.0 vectors carried with V_dc,hi = V_dc,lo) |
| R5 | kernel: T1 commutates with Dc2 instead of Dc1 | contracts, API | KILLED | `test_the_new_versions_pass_the_loader_checks…` |
| R6 | builder: `v_dc_comm` not required | contracts, API | KILLED (contracts only; API 10 passed) | `test_kb1_kb2_the_commutation_voltage_reads_v_dc_hi_and_the_operating_point_v_dc_lo` |
| R7 | builder: revision 1.3.0 SWITCHING_LOSS without a range (`{"method": METHOD}`) | contracts, API | KILLED (contracts only; API 10 passed — the highest version is still 2.0.0) | `test_2_20_0_holds_npc_1_3_0_only_which_is_1_2_0_with_the_new_switching_binding` |
| R8 | builder: SG-ET coupling dropped from every input of the new method | contracts, API | KILLED (both) | `test_the_new_method_is_1_0_0_plus_the_commutation_input…`; API `test_kb3_totals_junction_temperatures_and_tj_rules_move_with_the_upper_voltage` |
| R9 | worksheet: diode recovery energy at V_dc (`e_rr(a, v_dc)`) | contracts, API | KILLED | `test_the_new_versions_pass_the_loader_checks…` (worksheet vectors disagree with the kernel) |
| R10 | builder: the carried 1.0.0 vectors get V_dc,hi 800 V instead of their own V_dc | contracts, API | KILLED | `test_the_new_versions_pass_the_loader_checks…` |
| R11 | kernel: V_dc,hi silently raised to V_dc,lo (`max(v_dc_comm, v_dc)`, N-02 option b) | contracts, API | KILLED | `test_the_new_versions_pass_the_loader_checks…` (TV-S4NPCWFIX-S-N2) |
| R12 | builder: assumption text back to "((V_dc/2)/V_ref)^k_v" | contracts, API | KILLED (contracts only) | `test_the_assumptions_say_which_dc_voltage_is_used_for_what` |
| R13 | S4-BAT builder: `k_rate` bound to `bat.string.k_temp` (a second product input) | bat contracts, bat API | KILLED (both) | `test_kb5_each_battery_method_input_is_bound_to_its_own_definition[bat.energy_nominal]`; API `test_a_rate_derating_makes_the_same_battery_fail_the_hard_rule` |

13 of 13 KILLED. R3, R6, R7, R12 are caught only by contract tests, which is where they belong (static manifest
facts, or k ≠ 1, which no FIXTURE device has).

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| #9 / 9b kernel `** vals[k]` → `** 1.0`, regenerated | contracts `1 failed, 63 passed` — `FAILED test_the_voltage_exponents_scale_the_commutated_voltage`; API `10 passed` (as the author says: k = 1 everywhere in the FIXTURE data) | yes |
| #2 / 2b builder: the new method's `v_dc` bound to `port.dc_bus.v_dc_hi` (plant 42), API only | `1 failed, 3 passed` — `FAILED test_kb2_overmodulation_at_the_lower_voltage_withholds_the_switching_loss_too` | yes |
| #12b method version 1.1.0 with range `^1.1` (the brief's numbering), `-k "owner_answer or replay_of_a_1_2_0"` | `2 failed` — `assert {'loss.switching_npc3l@1.1.0'} == {'loss.switching_npc3l@1.0.0'}`; replay test: section C pins `loss.switching_npc3l@1.1.0` of methods.npc 1.3.0 on the 1.2.0 design | yes |

Also reproduced in passing: #5 / 5b (plant 43, my KB-5 row) and #4-type (my KB-4 row).

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S4NPCWFIX-001 | MINOR | `docs/adr/DR-079.md` header and items 1, 5; register row DR-079 (`register_data.py`) | DR-079 is only partly brought up to date. The status says it stays PROPOSED until the S4-NPCW-FIX merge, but the closure gate still reads "S4-NPCW merge" (file and register). The "Source" field names no S4-NPCW-FIX file (brief, DECISIONS, builder, tests). Item 1 ("New package versions only": params.core 1.9.0, methods.npc 1.1.0, topo.inverters 2.17.0) and item 5 ("six new frozen kernel files") do not mention methods.npc 1.3.0, topo.inverters 2.20.0 or the seventh kernel; only item 2 does. The ADR file rewrites item 2, while the register row keeps item (1) and appends an item (6): two layouts for the same decision. Item 2's first line runs past the file's line width | `grep '^| Closure gate' docs/adr/DR-079.md` → `S4-NPCW merge`; register CSV DR-079 closure gate `S4-NPCW merge`, source list `…tasks/S4-NPCW/…; tests/db/test_s4npcw_api.py` only | In the records: closure gate "S4-NPCW merge; item 2 amended at the S4-NPCW-FIX merge" (or similar); add the S4-NPCW-FIX files to Source; one sentence in items 1 and 5 (or a pointer to item 2); the same layout in the ADR file and the register | — | NEW |
| PR-S4NPCWFIX-002 | OBSERVATION | `loss_switching_npc3l_v2_0_0.py` `_samples` / `_loss` (same as 1.0.0) | The 720-sample sum puts a sample exactly on u = 0 (θ = π/2; `cos` gives +6.1e-17, counted as u > 0). The devices whose commutation window starts at that crossing while the current is large (T2, T3, D1, D4) come out 1.31 % below the integral at pf 0.8, and T1/T4/Dc1/Dc2 come out 0.145 % above it. This is inherited from the frozen 1.0.0 kernel, not introduced here. The package tolerance (0.75 W absolute against the time-domain simulation) covers it. The method states no accuracy against the continuous integral | P7 row; independent check `sum/N 0.0314153 vs integral 0.0318310, rel −0.01306` | None now. A later method version could use midpoint samples (θ = 2π(k + ½)/N) or state the discretisation error in its assumptions | — | NEW |
| PR-S4NPCWFIX-003 | OBSERVATION | `topo.inverters@2.17.0` (revision 1.2.0) stays published | Owner answer A keeps existing 1.2.0 designs as they are. Revision 1.2.0 can still be chosen for a **new** design, and its runs still give the lower switching losses (V_dc,lo) with no note saying so. The answer does not say whether that is wanted | P1/P3 rows on 1.2.0; P6 (1.2.0 offers only 1.0.0) | Owner question 1 below; OI-206 (upgrade) is related but does not cover new designs | — | NEW |
| PR-S4NPCWFIX-004 | OBSERVATION | register Open_issues: OI-082, -086, -087, -099, -130, -131, -142, -145, -146 | Q-3 was applied exactly to the eighteen issues the owner named (all now "S5 planning"; checked one by one). Nine other OPEN issues still have the closure gate "S4" ("S4 or later" for OI-082). Q-3 did not cover them, so their gate passes at S4 exit while they are still open. OI-086 ("Discrete diode positions are not read by the G-07 loss methods") is plain OPEN and overlaps OI-167 | register print: `OI-086 … | S4 | OPEN`, `OI-087 … | S4 | OPEN — re-gated from S3-THERM to S4 …`, etc.; `still 'S4 exit'`: only OI-178 and OI-196, both CLOSED | For S4-REVIEW round 2 / owner question 2 below; no change in this task (outside the owner's list) | — | NEW |
| PR-S4NPCWFIX-005 | OBSERVATION | `loss_switching_npc3l_v2_0_0.py` (voltage scaling, as 1.0.0); entry of `port.dc_bus.v_dc_hi` | Entry accepts V_dc,hi = 0, −800 V and 1e9 V. The method refuses ≤ 0 and < V_dc,lo (N-02), but at 1e9 V it returns `p_sw_t_a_s1 = 110285874 W` with status OK: the D.8 law ((V/2)/V_ref)^k is applied with no upper limit against the curve's reference voltage or the device rating. The run is INFEASIBLE only because TC-04 fails. The same was true of 1.0.0 with V_dc,lo, so it is not a new defect | P2 row | None in this task; a later version (or entry validity range) could set an upper limit, e.g. V_dc,hi/2 within a stated multiple of V_ref → OUT_OF_MODEL_RANGE | — | NEW |
| PR-S4NPCWFIX-006 | OBSERVATION | `RESULT_r1.md` §3.1 item 5; `ripple.dc_current_3l` (not in the change set) | The author asks whether the DC-link capacitor ripple current is really worst at V_dc,lo. For two-level and NPC inverters the RMS capacitor current is not monotonic in m (it peaks at an intermediate m that depends on pf), so V_dc,lo is not certainly the worst case for the ripple, unlike the NP ripple and m. I did not check the method (out of scope) | engineering reasoning; not measured | Owner question 3 below (record as an OI for S5, or leave) | — | NEW |

No CRITICAL or MAJOR finding. Records check of the F3 commit `3b619e9` against `tasks/S4/DECISIONS.md`, item by item:

| Owner answer | Required record | Found |
|---|---|---|
| Q-2 a | criterion 3 and DR-077 item 4 name both core exceptions; "option 1" row in `tasks/S4-TOPO/DECISIONS.md`; new OI "component roles as package data", gate S5 or later | S4_PLAN §6 note under criterion 3; DR-077 item 4 rewritten (file and register); S4-TOPO row 5 "option 1"; OI-203, gate "S5 or later", subject names OI-172/184/187 — yes |
| Q-3 a | the eighteen "S4 exit" OIs incl. OI-154 re-gated to S5 planning; G-06 not complete recorded | OI-154, -157, -158, -167, -168, -172…175, -177, -179, -180, -182…187: 18 rows, gate "S5 planning (re-gated from S4 exit, owner S4 stage review Q-3 a, 2026-12-15)"; S4_PLAN note "S4 exits with G-06 not complete (… OI-186)" — yes (see PR-S4NPCWFIX-004 for the rest) |
| Q-4 a | new OI "output-inductor drop as a declared method term", gate S5 | OI-204 gate S5; RC-154 note — yes |
| Q-5 a | DR-077, -078, -080, -081, -082, -084, -086, -087 APPROVED with the PR-S4ST-003/-005 corrections; DR-079 PROPOSED until the fix is merged | all eight APPROVED in the ADR file status lines and the register; OI-155 and OI-196 CLOSED; DR-084 "merged; OI-155 closed"; DR-086 OI-196 sentence corrected; the "end-of-task card" wording replaced; DR-079 PROPOSED with item 2 rewritten — yes (DR-079 gaps: PR-S4NPCWFIX-001). DR-083 and DR-088 are untouched (not in the owner's list) — correct |
| Q-6 a | new OI "run-engine guard …", gate S5 entry | OI-205, gate "S5 entry" — yes |
| Q-7 a | PR-S3ST-011, -013, -014, PR-S4QC-008 added to OI-195 | OI-195 status lists all four; OI-151 note on the 0025 comment — yes |
| A a | new OI "upgrade a design to a newer topology revision", gate S5 | OI-206 gate S5 — yes |
| B a | one records-only commit | `3b619e9` touches only `docs/` and `tasks/` (19 files); `RESULT_r1` is a second records commit — yes |
| RC | RC-203 (F.12 "V_dc/2" with a DC range) | present, EXTENSION / adapted, PROPOSED with DR-079 — yes |

Independence of the hand-worked test values. The API test `hand_p` takes the curve slope, V_ref and k from
`packages/components/fixture_devices.json` (the input data the parts are made from) and applies the closed form
f_sw·((V_dc,hi/2)/V_ref)^k·s·Î·(1 + pf)/(2π). It never reads a run. The builder's TV-S4NPCWFIX-S-HI uses the same
closed form with literal constants. The INDEPENDENT vectors come from `worksheets/npc3l_losses_check.py` (imports
`json` and `math` only; a time-domain PWM simulation). The battery test's expected value is literal arithmetic
(3600·0.97·0.90·0.85 = 2671.38 s, checked by hand; E_nom = 3.6e8/0.563958 J). My own plants R9 (worksheet) and R2/R5
(kernel) show that kernel and worksheet disagree when either is changed, so the vectors are not self-fulfilling. One
limit: the five carried 1.0.0 vectors keep their old expectations with V_dc,hi = V_dc,lo. That is correct by
construction and is caught by R4/R10.

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1 hand-worked SWITCHING_LOSS at 700/800 V, differs from 700/700; m and conduction equal 700/700 | MET | `test_kb1_*` and `test_kb1_kb2_*` pass; my P7 at 700/900 V, pf 0.8, k 1.5 agrees (+1.45e-3) |
| 2 P3: V_dc,hi 800 → 900 stales switching, totals, thermal; new run moves `p_sw_t_a_s1` and max T_j; V_dc,lo changes m and conduction | MET | author tests pass; my P3 (800 → 850) gives the same stale set; on 1.2.0 only TC-04 rules go stale |
| 3 plant 42, its mirror and plant 43 KILLED | MET | KB-1 (b), KB-2 (b), KB-5 rows |
| 4 1.2.0 designs unchanged (replay REPRODUCED); older versions and kernel 1.0.0 byte-identical | MET | P5 (publication after a frozen 1.2.0 design: REPRODUCED; re-resolve gives 1.0.0; 0 changed outputs); KB-4 tests (33 files + kernel hashes) |
| 5 worksheet vector at V_dc,hi ≠ V_dc,lo matches within tolerance | MET | TV-S4NPCWFIX-01-S, -02-S pass through the kernel; R9 shows the check bites |
| 6 full suite once on the final code commit; ruff, openapi, register duplicates, one head; records commit passes contracts + golden | MET (full suite: author's run, not repeated here) | validation rows 1–6 |

## Validation-claims check

The result report claims no physical or simulation validation beyond FIXTURE data. It says "intended" / FIXTURE where
appropriate, and the methods.npc 1.3.0 label says "No manufacturer data". Its quoted numbers reproduce where I
re-ran them: P7 at 700/800 (my P8 OP1 `88.2287`, author `88.2287`); plants 2/2b, 9/9b, 12b. One count in §3.4,
"OPEN (141)", is the open-issue register (108) plus open decisions (33); it is correct but not labelled.

## Items the reviewer could not verify

- The full suite on `6b59302` (not re-run, per the caller's instruction; targeted modules and contracts/golden were).
- Whether `ripple.dc_current_3l` is worst at V_dc,lo (PR-S4NPCWFIX-006): outside the change set.
- The xlsx register (`PEEP_Registers.xlsx`) was not opened. Its sync with `register_data.py` is covered by the contract
  tests, which pass.

## Decisions the reviewer believes need the owner

On the card already: **S4NPCWFIX-N-01** (method version 2.0.0) and **N-02** (V_dc,hi < V_dc,lo refused). I checked
both independently. N-01: with 1.1.0 a 1.2.0 design resolves the new method (plant 12b re-run), which breaks answer A;
with 2.0.0 it does not (P5). N-02: the refusal reaches the run findings with its note (P2). I see no reason against
option (a) for either.

1. **New designs on the old NPC revision (PR-S4NPCWFIX-003).** Revision 1.2.0 can still be chosen for a new design,
   and it gives the lower (V_dc,lo) switching losses with no warning.
   - (a) *Recommended.* Leave it selectable for now and record it in OI-206, which already covers moving designs to
     1.3.0. Impact: no work now. Someone who picks 1.2.0 gets losses that are slightly too low (about 15 % on the test
     design).
   - (b) Add a note to every run on 1.2.0: "switching losses at V_dc,lo; revision 1.3.0 uses V_dc,hi". Impact: a small
     core or package change, in S5.
   - (c) Stop offering 1.2.0 for new designs (mark it superseded). Impact: a catalogue rule that does not exist yet, in S5.
2. **Nine open issues still gated "S4" (PR-S4NPCWFIX-004).** OI-082, -086, -087, -099, -130, -131, -142, -145, -146
   were not among the eighteen you re-gated, and their gate passes when S4 exits.
   - (a) *Recommended.* Re-gate them to "S5 planning" too, in the records before or with S4-REVIEW round 2. Impact:
     records only.
   - (b) Leave them; the S4-REVIEW round 2 reviewer lists them. Impact: S4 exits with nine open issues past their gate.
3. **DC-link capacitor ripple at which DC voltage (PR-S4NPCWFIX-006).** The ripple current method uses V_dc,lo. Unlike
   the NP ripple, the capacitor RMS current is not always largest at the lowest voltage.
   - (a) *Recommended.* Record an open issue for S5: check whether the method should evaluate both ends. Impact:
     records only now.
   - (b) Keep V_dc,lo as the stated worst case. Impact: none; the ripple may be under-stated at some operating points.
