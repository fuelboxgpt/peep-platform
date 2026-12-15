# Review — S4 (stage review, DR-061) — merged change set `4fb213c..ef0cfb3` — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent, no part in building or reviewing any S4 task and no memory of them (stage review: `stage-reviewer`, Fable; DR-061, DR-074; owner answers SR-1 a, SR-2 a, SR-3 a of 2026-12-14), 2026-12-15 |
| Reviewed branch / commit | `main` `ef0cfb3` (merge of PR #72, S4-NPCW-FIX); stage start `4fb213c` (merge of PR #38); round 1 was on `56df0fe` |
| Inputs read | `git diff 4fb213c..ef0cfb3` and `git diff 56df0fe..ef0cfb3` (40 files); every changed file under `src/`, `tools/`, `tests/`, `packages/fixtures/` of the fix (`loss_switching_npc3l_v2_0_0.py`, `build_s4npcwfix_packages.py`, `methods.npc@1.3.0`, `topo.inverters@2.20.0`, `test_s4npcwfix_*.py`, the battery test additions); the files they touch (`analysis/plan.py` range matching, `analysis/impact.py` propagation, `analysis/runs.py`, `rule_instances.py`, `revision_port.py`, `structure.py`, `knowledge/loader.py`, `assignments.py`, `catalogue.py`, `selection.py`, the fifteen S4 kernels, the ten S4 package builders, `tests/db/api_support.py`, `tests/db/conftest.py`, `tests/contracts/_history.py`, `tools/ci/*`); `tasks/S4/REVIEW_claude_S4ST_r1.md`, `tasks/S4/DECISIONS.md`, `tasks/S4-NPCW-FIX/TASK_BRIEF.md`, `DECISIONS.md`, `RESULT_r1.md`; `tasks/S4-entry/S4_PLAN.md` §6; `tasks/README.md`; DR-075…088 (files and register rows), the Open_issues, Reconciliation and RTM rows the stage creates or changes. The per-task review files (`REVIEW_claude_S4NPCWFIX_r1…r3`, `REVIEW_claude_OPS-CI-HIST_r1…r3`) only after my own runs, to check their open items |
| Outcome | **ACCEPT_WITH_OBSERVATIONS**. PR-S4ST-001 (the round-1 MAJOR) is VERIFIED_CLOSED. No CRITICAL or MAJOR finding is open. Three new MINOR findings (PR-S4ST-014, -015, -016) and two new observations; none needs code before S4 exits if the owner answers Q-1…Q-4 below with (a). An AI review never approves: the owner decides the exit and DR-079 |

Findings of this round: 0 CRITICAL, 0 MAJOR, 3 MINOR, 2 OBSERVATION (new). Round-1 findings: 6 VERIFIED_CLOSED, 2 open by owner decision (deferred with a register row), 5 observations still open (no change required).

## Validation runs (quoted)

Own worktree `/home/claude/s4st-r2-wt` at `ef0cfb3`, own PostgreSQL 16 cluster (`/tmp/pg-r2`, port 5577, `pg_isready` → `accepting connections` before each run), Python 3.13, 2 shared CPUs. Planted defects and probes ran in `git archive` copies (`/tmp/r2/…`), never in the worktree.

| # | Command | Real output |
|---|---|---|
| 1 | `nice bash tools/ci/run_tests.sh 2` (full suite once) | parallel part `3717 passed, 267 skipped in 3517.46s (0:58:37)`; serial part `3 passed, 3984 deselected in 3.86s`. All 267 skips are `tests/spikes/gd01/test_gd01_candidates.py` (optional extra `spike-gd01` not installed here); no database test skipped. This is the third start: the session's server restarted twice during the run (first start stopped at 97 %, second at 65 %, both with no failure shown up to then); only this complete run is counted |
| 1b | `PEEP_REQUIRE_HISTORY=1 pytest -q tests/contracts tests/golden -rs` (the checkout has the full history) | `914 passed in 61.33s`; no skip: the nine S4 change-set tests and the S4-NPCW-FIX one ran |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates (`register_data.py` imported) | `ADR 87 dups []`, `OPEN 142 dups []`, `RECON 118 dups []`, `ASSUMPTIONS 14 dups []`, `RISKS 17 dups []`, `RTM 22 dups []` (and INTERFACES, MODEL_VAL, MODULES, QUALITY, VERIF: none); every `docs/adr/DR-*.md` has an ADR row |
| 5 | migration chain | `alembic heads` → `0025 (head)`; `git diff --stat 4fb213c..ef0cfb3 -- migrations` is empty (no migration in S4) |
| 6 | `python3 tools/dashboard/status.py <tmp>` | exit 0 |
| 7 | Published packages and frozen kernels over the whole stage: `git diff --diff-filter=MDR --name-status 4fb213c..ef0cfb3 -- packages src/peep/analysis/methods/kernels` | empty: 28 package files and 16 kernel files added, none changed, renamed or deleted |
| 8 | **Upgrade `4fb213c` → `ef0cfb3` (P5).** Database built by the code of `4fb213c` (archive copy): A = merged S3 reference inverter (65 rule results, 700 method outputs) frozen and replayed; B = the same in DRAFT with a run; C = S2 design, run, IN_REVIEW; D = S2 design in DRAFT with a run; E = S2 design frozen and replayed. Then code `ef0cfb3` on the same database and tenant: `alembic upgrade head`, the 28 packages added in S4 published | `ALEMBIC [('0025',)]`; `published into the old tenant: 28 packages topo.inverters@2.14.0 … topo.inverters@2.20.0`; for A…E `stored results read back identical: True evidence identical: True`; `A_s3ref_frozen replay: REPRODUCED`, `E_s2_frozen replay: REPRODUCED`; `B_s3ref_draft re-run: output_hash equal True plan equal True snapshot equal True INCOMPLETE`, `D_s2_draft re-run: output_hash equal True plan equal True snapshot equal True FEASIBLE`; B, D and C frozen `{'freeze_class': 'WORKING', 'run_current': True, 'passed': True}` and replayed `REPRODUCED`; `A pins 17 any S4 package pinned: []` |
| 9 | **Upgrade `56df0fe` → `ef0cfb3` with NPC designs.** Built by the code of `56df0fe`: N1 = NPC on revision 1.2.0, full loss and thermal chain, V_dc 700/800 V, DRAFT with a run; N2 = the same at V_dc,hi 900 V, frozen and replayed; N3 = the same at 850 V, analyses planned but **not resolved**. Then code `ef0cfb3`, `methods.npc@1.3.0` and `topo.inverters@2.20.0` published into the same tenant | `stored results read back identical: True evidence identical: True` (N1, N2); `N2_npc12_frozen_hi900 replay: REPRODUCED`, lockfile `SWITCHING_LOSS [('loss.switching_npc3l@1.0.0', {'package_id': 'methods.npc', 'semver': '1.1.0'})] pins methods.npc ['1.0.0', '1.1.0'] topo.inverters ['2.17.0']`; `N1_npc12_draft re-run: output_hash equal True plan equal True snapshot equal True FEASIBLE`; N1 resolved again after the upgrade and V_dc,hi 800 → 1000 V: `p_sw_t_a_s1 64.47308475772999` both times, `methods ['loss.switching_npc3l@1.0.0']`; `N3 (1.2.0, resolved after the upgrade) methods ['loss.switching_npc3l@1.0.0']`. **Created after the upgrade:** on 1.3.0 `methods ['loss.switching_npc3l@2.0.0'] p_sw_t_a_s1 74.202 -> 94.077 (V_dc,hi 800 -> 1000), max T_j 72.003 -> 76.007`, freeze `passed True`, replay `REPRODUCED`; on 1.2.0 (still offered, owner R1 a) `methods ['loss.switching_npc3l@1.0.0'] p_sw_t_a_s1 64.473 -> 64.473, max T_j 70.042 -> 70.042` |

## Exit criteria (S4_PLAN §6), re-assessed on `ef0cfb3` with SR-1 (a)

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Every S4 task merged with an independent review ACCEPT (or an owner decision after 3 rounds) | **MET through SR-1 (a)**; not met as written for seven tasks | Independent task reviews: S4-QC, S4-LOUT, S4-LDR, S4-FIX, OPS tasks, and now S4-NPCW-FIX (r3 ACCEPT_WITH_OBSERVATIONS, no open MINOR). S4-TOPO, S4-NP, S4-NPCW, S4-REC, S4-VAR, S4-BAT, S4-DCDC were reviewed in the builder's chat; the per-task sections of round 1 and of this report are their independent review (SR-1 a). All twelve are ACCEPT or ACCEPT_WITH_OBSERVATIONS here; the S4-NPCW rework of round 1 is closed by S4-NPCW-FIX |
| 2 | NPC counts equal F.14 | **PASS** | `POST /stages` on `inv.npc3l/diode_clamped@1.3.0` and `@1.0.0`: `{'design_objects': 22, 'virtual_terminals': 114, 'power_nets': 12, 'gate_nets': 24, 'net_memberships': 102, 'terminals_in_no_net': 12, 'ports': 14}`; my SQL count of design objects under the stage: 22. Revision 1.3.0 equals 1.2.0 apart from the revision number and the SWITCHING_LOSS binding (compared as JSON) |
| 3 | NFR-010: S4-TOPO, S4-REC, S4-VAR touch no `src/` or `migrations/` file except new frozen kernels; grep finds no topology string | **PASS as reworded** (owner Q-2 a) | The criterion now names the two S4-TOPO core exceptions (`CLAMP_PATH`, the system-root query), each with its owner answer, and OI-203. `grep -rnE "vsi2l|npc3l|ttype3l" src/ --exclude-dir=kernels` → no line. S4-NPCW-FIX adds one new frozen kernel file and no other `src/` file (`git diff --stat 56df0fe..ef0cfb3 -- src migrations contracts`: 1 file) |
| 4 | TC-04 and TC-08 on the NPC reference design through the public API, with the five result states | **PASS**, same note as round 1 | On revision 1.3.0 through `POST /runs`: TC-04 `PASS 30.0` (12), `FAIL -30.0` (ΔV_np,max 100 V), `UNKNOWN` (no ΔV_np,max; no parts); TC-08 `PASS 7.897`, `FAIL -88.413` (C_NP 1 mF), `UNKNOWN` (C_NP not entered), `ERROR` (V_dc,lo 600 V → `OUT_OF_MODEL_RANGE`; SVPWM → `MODEL_NOT_APPLICABLE`). NOT_APPLICABLE cannot occur: neither rule has an applicability clause |
| 5 | Stage review ACCEPT incl. carried observations; WP4A IDs mapped or listed as not checkable | **MET by this round's outcome**, for the owner to confirm | Outcome ACCEPT_WITH_OBSERVATIONS. Carried observations: table below. WP4A IDs AT-02, AT-06, AT-17, NT-04, NT-05, NT-09, NT-10, NT-11: not checkable (SR-3 a, their text is not in the repository); AT-01 → `tests/contracts/test_s4fix_no_topology_strings.py` (passes) |

## Round-1 findings — status on `ef0cfb3`

| ID | Round-1 severity | Owner answer | Status | Evidence |
|---|---|---|---|---|
| PR-S4ST-001 | MAJOR | Q-1 (a) | **VERIFIED_CLOSED** | Section "PR-S4ST-001" below: hand checks, the round-1 defect planted again (KILLED), stale sets, the HARD T_j rule flips with V_dc,hi, revision 1.2.0 unchanged |
| PR-S4ST-002 | MINOR | Q-6 (a): S5 entry | OPEN by owner decision, recorded as OI-205 (gate S5 entry) | Still reproduces, as expected until then: C_NP 1e-320 F on an NPC 1.3.0 design → `POST /runs` raises `CanonicalJsonError: NaN and infinity are not allowed in canonical JSON` |
| PR-S4ST-003 | MINOR | Q-2 (a) | **VERIFIED_CLOSED** | Criterion 3 and DR-077 item 4 name both core changes; `tasks/S4-TOPO/DECISIONS.md` row 5 records "option 1" of 2026-12-13 23:49 IST; OI-203 "Component roles as package data", gate "S5 or later", joins OI-172, OI-184, OI-187 |
| PR-S4ST-004 | MINOR | Q-3 (a) | **VERIFIED_CLOSED** for the eighteen named issues; one leftover of the same kind → PR-S4ST-016 | OI-154, -157, -158, -167, -168, -172…175, -177, -179, -180, -182…187 all read gate "S5 planning (re-gated from S4 exit, owner S4 stage review Q-3 a, 2026-12-15)"; nine more (R2 a) and OI-134 (b) re-gated by S4-NPCW-FIX; the plan records "S4 exits with G-06 not complete (… OI-186)". OD-07 and OD-09 still say gate "S4" |
| PR-S4ST-005 | MINOR | Q-5 (a) | **VERIFIED_CLOSED** | OI-155 CLOSED; OI-196 CLOSED; DR-077, -078, -084, -087 status lines say the N-xx rows were answered; DR-086 last line corrected; file and register status identical for DR-075…088 (`test_registers_in_sync.py` passes) |
| PR-S4ST-006 | MINOR | Q-7 (a) | **VERIFIED_CLOSED** (tracked) | OI-195 now lists PR-S3ST-011, -014, PR-S4QC-008 and PR-S3ST-013; OI-151 says migration 0025's comment means it. The comment itself (`migrations/sql/0025_s3st_approval_time.sql:5`, "register OI-155") is unchanged until the OI-195 task, as answered |
| PR-S4ST-007 | MINOR | with Q-1 (a) | **VERIFIED_CLOSED** | Round-1 plant 43 planted again (plant 8) and a second pair (plant 9): KILLED by `test_kb5_each_battery_method_input_is_bound_to_its_own_definition[bat.energy_nominal]` and, API test alone, by `test_kb5_three_different_k_factors_give_the_hand_worked_autonomy_and_energy`. My own battery run with five different factors agrees with the hand value to the last digit (P7 below) |
| PR-S4ST-008 | OBSERVATION | — | STILL_OPEN (no change required) | No reconciliation row for the G-05 k factors built as required inputs; RC-203 is the only new RC row. See Q-4 |
| PR-S4ST-009 | OBSERVATION | Q-4 (a) | **VERIFIED_CLOSED** (recorded) | OI-204 "Output-inductor voltage drop as a declared method term", gate S5, with the round-1 numbers |
| PR-S4ST-010 | OBSERVATION | — | STILL_OPEN (no change required) | `tests/db/test_s4np_api.py:47` still says "# 470 V" where the code gives 490 V, lines 146 and 149 "# 50 V" and "# 490 V" where the run gives 30 V and 470 V (my run: `TC-04 PASS 30.0`, clamp `PASS 470.0`). See Q-4 |
| PR-S4ST-011 | OBSERVATION | — | Process note for S5; followed by the fix task | S4-NPCW-FIX had a known-bug-type table (KB-1…KB-5), shared tests written first, an independent task reviewer over three rounds, planted-defect tables, and a freeze-replay-tamper test on the NPC (`test_p8_…`, `test_replay_of_a_1_2_0_design_…`). The battery, rectifier and DC-DC families still have no freeze-replay test of their own (my probe M freezes and replays a rectifier + NPC design: REPRODUCED) |
| PR-S4ST-012 | OBSERVATION | — | STILL_OPEN (no change required) | `tasks/README.md` and `CLAUDE.md` do not mention the three CI shards. See Q-4 |
| PR-S4ST-013 | OBSERVATION | — | STILL_OPEN (no change required) | `test_s4fix_no_topology_strings.py` scans `src/` only. See Q-4 |

Owner answers Q-1…Q-7 checked word for word against `tasks/S4/DECISIONS.md`: all applied. Two wordings differ from the answers and both were put to the owner and approved: the method version is 2.0.0, not the brief's 1.1.0 (S4NPCWFIX-N-01 a, so that revision 1.2.0 with its range `^1.0` keeps the old method — my plant 7 and upgrade run 9 confirm why this is needed); DR-079 "stays PROPOSED until the S4-NPCW-FIX merge **and the S4-REVIEW round 2 approval**", stricter than Q-5's "until the Q-1 fix is merged".

## PR-S4ST-001 — closure check (focus 1)

All numbers through `POST /revisions/{id}/runs` on the FIXTURE NPC design (100 kW, 415 V, f_sw 10 kHz; FIXTURE 1200 V IGBT on the switches, the test-local FIXTURE clamp diode). Inputs differ from the author's tests (other voltages, power factor, junction temperature and a voltage exponent ≠ 1).

| Check | Real output | Result |
|---|---|---|
| Hand value, every commutating device: V_dc 700/850 V, pf 0.8, T_j entered 150 °C (curve slopes 2.15e-4 J/A and 6.6e-5 J/A at 600 V, k = 1). Hand: P = f_sw·((V_dc,hi/2)/600)·slope·Î·(1/2π)∫\|sin(θ−φ)\| over the device's quadrant, by my own numeric sum (200 000 steps) | `p_sw_t_a_s1: platform 107.4522 W, hand 107.2964 W, at V_dc,lo it would be 88.3617`; `p_sw_t_a_s3: platform 11.7661 W, hand 11.9218 W, at V_dc,lo it would be 9.8180`; method `loss.switching_npc3l@2.0.0` | Agrees: +0.145 % on T1, −1.31 % on T3; the sum T1 + T3 is 119.2183 W against 119.2182 W by hand. The two differences are the 720-sample sum at the zero crossing of the reference, the same in kernel 1.0.0 (PR-S4ST-018). The commutated voltage is V_dc,hi |
| Voltage exponent ≠ 1: a FIXTURE copy of the IGBT with k_v 1.4, k_vd 0.6 (reviewer-chosen), V_dc 700/900 V, 125 °C | `k_v 1.4: p_sw_t_a_s1 platform 88.4681 hand 88.3799; k_vd 0.6: p_rr_d_a_s1 platform 1.72332 hand 1.75660` | Agrees (0.10 %; −1.9 % on the small D1 term, same sampling effect): the scale is ((V_dc,hi/2)/V_ref)^k |
| Full chain with SG-ET: V_dc,hi 800 → 1000 V at V_dc,lo 700 V | `700/800: sum switching 594.21 W, p_sw_t_a_s1 74.202, max T_j 72.003, FEASIBLE`; `700/1000: sum switching 753.09 W, p_sw_t_a_s1 94.077, max T_j 76.007`; for comparison `800/800: sum switching 593.57 W` (round 1 measured 593.57 W for 800/800 and 516.39 W on the old method) | Switching loss, totals and T_j follow V_dc,hi. By hand at T_j ≈ 72 °C: 1e4·(400/600)·1.68e-4·218.6·1.9/2π = 74.1 W |
| The HARD T_j rules see V_dc,hi: `t_j_margin` set to 100.995 K (between the two minimum margins 92.997 K and 88.993 K) | `V_dc,hi 1000 -> ['FAIL', 'PASS'] INFEASIBLE; V_dc,hi 800 -> ['PASS'] FEASIBLE` | A design that passes at 800 V fails at 1000 V on the same V_dc,lo |
| P3: V_dc,hi 800 → 950 V after a run | stale / not stale per analysis `{'CONDUCTION_LOSS': [30, 0], 'DC_LINK_RIPPLE_CURRENT': [0, 3], 'DEVICE_CURRENT_WAVEFORMS': [0, 60], 'DEVICE_LOSS_TOTALS': [49, 0], 'JUNCTION_TEMPERATURE': [49, 0], 'NP_BALANCE': [0, 1], 'SWITCHING_LOSS': [30, 0]}`; stale rules `TC-04, npc.tc04_clamp, npc.tj_limit_clamp, thermal.tj_limit_d, thermal.tj_limit_t`, not stale `TC-05, TC-08`; new run changes `{'CONDUCTION_LOSS': 30, 'DEVICE_LOSS_TOTALS': 49, 'JUNCTION_TEMPERATURE': 49, 'SWITCHING_LOSS': 24}`; `changed but NOT marked stale: [] 0`; back to 800 V → 0 stale | Right results stale and only those (conduction is stale because it is in the thermal loop and does change) |
| P1: V_dc,hi never entered on 1.3.0 | `INCOMPLETE … 'SWITCHING_LOSS': ['UNKNOWN_INPUT'], 'DEVICE_LOSS_TOTALS': ['UNKNOWN_INPUT'], 'JUNCTION_TEMPERATURE': ['UNKNOWN_INPUT'] … values None … 'npc.tj_limit_clamp': ['UNKNOWN'], 'thermal.tj_limit_d': ['UNKNOWN'], 'thermal.tj_limit_t': ['UNKNOWN']` | Never defaulted to V_dc,lo |
| P2: V_dc,hi 650 V (< V_dc,lo), 0, −5, 1e-320, 1e308; V_dc,hi = V_dc,lo | 650, 0, −5, 1e-320: `INCOMPLETE … PARAM_RANGE_VIOLATION … T_j rules ['ERROR']`, run finding `PARAM_RANGE_VIOLATION — V_dc,hi = 650 V is below V_dc,lo = 700 V (or not > 0): the commutated voltage is the highest DC voltage of the context`; 700/700: `FEASIBLE … OK`; 1e308: `OUT_OF_MODEL_RANGE`, `INFEASIBLE` (TC-04 fails) | As S4NPCWFIX-N-02 (a); no HTTP 500 |
| Revision 1.2.0 on `ef0cfb3` (owner answer A a / OI-206): V_dc,hi 800 → 1000 V | `methods ['loss.switching_npc3l@1.0.0'] p_sw_t_a_s1 64.473 / 64.473 outputs that differ: []`; no run note names V_dc (R1 a) | Unchanged: old designs (upgrade run 9), a design resolved after the upgrade (N3) and a new design on 1.2.0 all keep the old method and replay REPRODUCED. A 1.2.0 design at 700/800 V gives 64.47 W where 1.3.0 gives 74.20 W (13 % lower), as OI-206 says |
| P4: freeze, replay, tamper on a 1.3.0 design at 720/870 V | `freeze {'freeze_class': 'WORKING', 'run_current': True, 'passed': True} replay REPRODUCED`; tampered `t_j_b_dc2` → `409 LOCKFILE_INTEGRITY_FAILURE`; edit of the frozen revision → `409 REVISION_FROZEN` | As stated |
| The round-1 defect planted again | Plants 1, 2, 3, 5 below: all KILLED, each also by `tests/db/test_s4npcwfix_api.py` alone | Round-1 plant 42 is KILLED |

## Per-task review (SR-1 a), round 2

Each task's shared tests ran in the full suite (run 1). "Plants" are the rows of the planted-defect table; "P7" the hand re-derivations with my own inputs.

| Task (PR) | Own checks on `ef0cfb3` in this round | Verdict |
|---|---|---|
| S4-QC (#39), DR-075 APPROVED | Plant 25; upgrade run 8 (old runs re-run with equal hashes, nothing pinned by a run: `A pins 17 any S4 package pinned: []`) | ACCEPT |
| S4-LOUT (#41), DR-076 APPROVED | Plant 35; upgrade run 8 (the 1.12.0 reference design unchanged) | ACCEPT_WITH_OBSERVATIONS (OI-204 carries the inductor drop) |
| S4-LDR (#46), DR-084 APPROVED | Plant 23; 28 packages published into a tenant that already held the S3 set (run 8) | ACCEPT |
| S4-TOPO (#49), DR-077 APPROVED | Plants 24, 29, 37; F.14 counts on 1.0.0 and 1.3.0; rectifier → `dcl/split:DC_2W`, `DC_3W` → NPC in one design (probe M) | ACCEPT_WITH_OBSERVATIONS (PR-S4ST-015) |
| S4-NP (#51), DR-078 APPROVED | Plant 18; TC-04 / TC-08 states on 1.3.0 (criterion 4): TC-08 margin 7.897 V = 40 − 64.206/2, clamp margin 470 V = 1200·0.8 − 490 | ACCEPT_WITH_OBSERVATIONS (PR-S4ST-002 deferred, -010) |
| S4-NPCW (#53) + S4-NPCW-FIX (#72), DR-079 PROPOSED | Plants 1–7, 10–13, 19, 36; the closure check above; P7 device currents at pf 0.7, V_dc,lo 760 V (m 0.8917) by my own sum: T1 avg `46.9979` / `46.9981`, rms `103.9239` / `103.9240`; T2 `86.3277` / `86.3276`, `139.3313` / `139.3312`; Dc1 `39.3297` / `39.3294`, `92.8065` / `92.8061`; D1 `3.1383` / `3.1385` (platform / hand; T2 = T1 + Dc1) | **ACCEPT_WITH_OBSERVATIONS** (PR-S4ST-014, -018). The round-1 REWORK is closed |
| S4-REC (#55), DR-080 APPROVED | Plant 16; P7 at 440 V, L_c 120 µH, I_d 210 A: platform `v_d 586.6487686636901`, `v_drop 7.56`; hand 594.2088 − 7.56 = 586.6488 V; rule margin `26.6488` both | ACCEPT_WITH_OBSERVATIONS (scope note PR-S4ST-008) |
| S4-VAR (#57, #58), DR-081 APPROVED | Plants 32, 33 | ACCEPT_WITH_OBSERVATIONS (PR-S4ST-015) |
| S4-BAT (#62), DR-082 APPROVED | Plants 8, 9, 14; P7 with E 500 MJ, 72 kW, η 0.94, DoD 0.7, k 0.93 / 0.88 / 0.79: `t_aut platform 2954.3103 s, hand 2954.3103 s; rule PASS margin 254.3103`; `e_nom 456959441.521095` both | ACCEPT (PR-S4ST-007 closed) |
| S4-DCDC (#64), DR-083 ACCEPTED | Plant 15; P7 at 360 V / 800 V, 60 kW, 16 kHz, ripple 0.25: boost `D 0.550000 L 297.0000 uH I_pk 187.5000 I_rms 167.1001`, buck `D 0.450000 L 297.0000 uH …`, platform and hand identical | ACCEPT_WITH_OBSERVATIONS (PR-S4ST-002 deferred) |
| S4-FIX (#66), DR-086 APPROVED | Plants 17, 20, 21, 22, 28, 30 | ACCEPT |
| OPS-CI (#42), OPS-CI-FAST (#47), OPS-CI-TIMEOUT (#60), OPS-OI196 (#68), OPS-CI-HIST (#69) | Plants 26, 27; run 1 used `run_tests.sh 2`; run 1b with `PEEP_REQUIRE_HISTORY=1` has no skip | ACCEPT_WITH_OBSERVATIONS (OI-195 carries the test gaps, plant 27) |

## Known bug types — shared test and bug type once more

Run 1 passes every shared test named in the briefs. One defect of each task's bug type was planted again on the merged code (fresh defects, not round 1's lines, except plants 1, 2 and 8, which the task asks for).

| Task / bug type | Shared test | Result on `ef0cfb3` | Planted (this round) | Caught? |
|---|---|---|---|---|
| S4-NPCW-FIX KB-1 commutation voltage from V_dc,lo | `test_s4npcwfix_api.py::test_kb1_…` | pass | 1, 3 | yes, by the API test alone too |
| S4-NPCW-FIX KB-2 modulation index or currents from V_dc,hi | `…::test_kb2_overmodulation_…` | pass | 2 | yes (API test alone: only the over-modulation test sees it, because the commutation instants do not depend on m) |
| S4-NPCW-FIX KB-3 totals / T_j still on the old method | `…::test_kb1_…`, `test_kb3_…` | pass | 5 | yes |
| S4-NPCW-FIX KB-4 older version or kernel 1.0.0 changed | `test_s4npcwfix_packages.py::test_kb4_*` | pass | run 7 (git) | — |
| S4-NPCW-FIX KB-5 / S4-BAT product inputs bound to the wrong definition | `test_s4bat_packages.py::test_kb5_…`, `test_s4bat_api.py::test_kb5_…` | pass | 8, 9 | yes |
| S4-NPCW-FIX owner answer A (1.2.0 keeps the old method) | `…::test_owner_answer_a_…` | pass | 7 | yes |
| S4-QC KB-5 note missing / written in the wrong state | `test_s4qc_api.py::test_run_findings_about_unrecorded_ranges` | pass | 25 | yes |
| S4-LOUT KB-2 terminal not in one net | `test_s4lout_packages.py`, `test_s4lout_api.py` | pass | 35 | yes |
| S4-LDR KB-6 file order of types | `test_s4ldr_loader.py::test_a_package_publishes_in_either_type_order` | pass | 23 | yes |
| S4-TOPO clamp assignment; port and net mapping | `test_s4topo_api.py` | pass | 24, 29 | yes |
| S4-TOPO / S4-VAR conduction path of a switching state | none | — | 33, 37 | **no** (PR-S4ST-015) |
| S4-NP rule right-hand side | `test_s4np_api.py::test_the_npc_reference_design_is_feasible` | pass | 18 | yes |
| S4-NPCW device paths, totals, thermal, ripple | `test_s4npcw_packages.py` (package vectors through the loader) | pass | 10, 11, 13, 36 | yes |
| S4-REC rule input | `test_s4rec_api.py` | pass | 16 | yes |
| S4-VAR T-type blocking voltage | `test_s4var_packages.py` | pass | 32 | yes |
| S4-BAT kernel | `test_s4bat_packages.py` | pass | 14 | yes |
| S4-DCDC kernel | `test_s4dcdc_packages.py` | pass | 15 | yes |
| S4-FIX KB-1 / KB-2 slot filter | `test_s4fix_api.py::test_kb1_…` | pass | 17, 21, 30 | yes |
| S4-FIX KB-3 stale result listed | `…::test_kb3_…` | pass | 20 | yes |
| S4-FIX KB-4 index domain | `…::test_kb4_…` | pass | 22 | yes |
| S4-FIX KB-5 isolation in another order | `test_knowledge.py` under `-n 2` (run 1) | pass | not planted | — |
| S4-FIX KB-6 `a_cu` source | `…::test_kb6_…` | pass | 28 | yes |
| Impact engine across the thermal loop (seam S3-IMP × S4-NPCW-FIX) | `test_s4npcwfix_api.py::test_p3_…` | pass | 19 | yes |
| OPS change scope | `test_ops_ci_fast.py` | pass | 26 | yes |
| OPS-CI-HIST fail branch of the history helper | none (text match only) | — | 27 | **no** — known: PR-OPS-CI-HIST-008, carried in OI-195 |

## Probes (P1…P8) at the seams between tasks

Through the HTTP API on FIXTURE designs; the inputs differ from the authors' and from round 1's. P1–P4 on the fix are in the closure table above.

| Probe | What was tried | Real output | Defect? |
|---|---|---|---|
| P5 | Upgrade runs 8 and 9 | above | no |
| P6 | NPC 1.3.0: the same Idempotency-Key twice; no key; another tenant; revision 1.2.0 instantiated at the path that holds 1.3.0 | `201 200 same run True`; `422 REQ_SCHEMA_INVALID`; `404 RESOURCE_NOT_FOUND`, `404 REVISION_NOT_FOUND`; `409 BINDING_EXISTS` (no upgrade command, OI-206) | no |
| P7 | Per-task hand re-derivations (battery, boost, buck, rectifier, NPC device currents, switching loss with k = 1 and k ≠ 1) | per-task table and closure table | no |
| P8 | **S3-ENV × fix:** 16 generated corner points over V_dc,hi 680…900 V, V_dc,lo 650…700 V, pf 0.8…0.9, T_amb 25…40 °C on NPC 1.3.0 | `generate: 200 16`; the four corners with 900/700 V `OK` (`p_sw_t_a_s1` 79.275, 84.069, 85.785, 90.944 W; OP1 at 800/700 V 74.202 W); the four with 680/700 V `PARAM_RANGE_VIOLATION`; the eight with V_dc,lo 650 V `OUT_OF_MODEL_RANGE` (m = 1.043 > 1); T_j rules `PASS` where OK, `ERROR` elsewhere; run `INFEASIBLE` | no — each context gets its own status; nothing extrapolated. (My probe's own expectation for the 650 V corners was wrong; the platform is right) |
| P8 | **S3-SEL × fix:** three candidates on the 12 NPC switch positions at 700/1000 V: the FIXTURE IGBT (k_v 1.0) and two copies with k_v 1.4 and 0.6; criteria TC-04 and the three T_j rules | `{'pareto': 1, 'rejected': 0, 'dominated': 2, 'candidates': 3}`; loss `1416.92 W` (k 1.4) < `1461.41 W` (k 1.0) < `1509.70 W` (k 0.6); T_j margin `90.29`, `88.99`, `87.59` K | no — the order is the one (500/600)^k gives: 0.7747 < 0.8333 < 0.8964 |
| P8 | **S4-REC × S4-TOPO × fix:** rectifier → `dcl/split:DC_2W`, `DC_3W` → NPC 1.3.0 in one design, run, freeze, replay | `run: FEASIBLE {… 'rec.tc01_dc_out': ['PASS'] …} rectifier outputs [('v_d', 'OK', 558.1969068077987), ('v_drop', 'OK', 2.2500000000000004)]`; NPC `['loss.switching_npc3l@2.0.0'] p_sw_t_a_s1 74.20232989887418`; `freeze {… 'passed': True} replay REPRODUCED` | no (v_d by hand: 1.35047·415 − 2.25 = 558.197 V) |
| P8 | **Which end of the DC range is worst for which device** (NPC 1.3.0, V_dc range 700…1000 V): the platform's evaluation (m from 700 V, commutation at 1000 V) against the operating point 1000/1000 V | `V_dc,lo 700 / V_dc,hi 1000: S1: P_cond 59.52 W, T_j 76.007; S2: P_cond 83.04 W, T_j 68.068; Dc1: P_cond 23.05 W, T_j 67.222; p_semis 1752.4 W`, min margins `{'npc.tj_limit_clamp': 97.778, 'thermal.tj_limit_d': 102.554, 'thermal.tj_limit_t': 88.993}`; `V_dc,lo 1000 / V_dc,hi 1000: S1: P_cond 41.61 W, T_j 73.674; S2: 83.17 W, 67.992; Dc1: P_cond 39.98 W, T_j 70.609; p_semis 1743.6 W`, `{'npc.tj_limit_clamp': 94.391, 'thermal.tj_limit_d': 103.228, 'thermal.tj_limit_t': 91.326}`; `850/1000: Dc1 33.02 W, 69.216` | **yes**, PR-S4ST-014: the clamp diodes are loaded most at the highest DC voltage (lowest m), which one operating point with a range never evaluates |
| P8 | Parallel package versions: `methods.npc` 1.0.0, 1.1.0, 1.2.0, 1.3.0 side by side in one tenant; 1.3.0 holds one method | `[('loss.switching_npc3l', '2.0.0', 'DRAFT')]`, inputs `[('v_dc', 'port.dc_bus.v_dc_lo'), ('v_dc_comm', 'port.dc_bus.v_dc_hi')]`; 1.2.0 designs resolve 1.0.0, 1.3.0 designs 2.0.0 (run 9) | no |

## Planted defects (35, each alone in a copy of `ef0cfb3`)

One changed line in a `git archive` copy, run with `PYTHONPATH` on the copy against the named tests (`pytest -x`). "regen": the plant is in a package builder or a frozen kernel and the package files were regenerated with the builder, so the test "the builder reproduces the committed files" and the kernel hash cannot be what catches it.

| # | Defect planted | Tests run | Result | First failing test |
|---|---|---|---|---|
| 1 | Fix builder: `v_dc_comm` bound to `port.dc_bus.v_dc_lo` — the round-1 defect again (regen) | `test_s4npcwfix_packages.py test_s4npcwfix_api.py`; then the API file alone | KILLED; KILLED | `test_kb1_kb2_the_commutation_voltage_reads_v_dc_hi_and_the_operating_point_v_dc_lo`; API alone: `test_kb1_switching_and_recovery_loss_at_700_800_v_equal_the_hand_worked_values` |
| 2 | Fix builder: every DC input of the new method reads `v_dc_hi` — round-1 plant 42 on the new method (regen) | same; API alone | KILLED; KILLED | same contract test; API alone: `test_kb2_overmodulation_at_the_lower_voltage_withholds_the_switching_loss_too` (`1 failed, 3 passed`) |
| 3 | Kernel 2.0.0: energy scaled with `v_dc` instead of `v_comm` (regen) | same; API alone | KILLED; KILLED | `test_the_new_versions_pass_the_loader_checks_and_are_labelled_fixture` (package vectors); API alone: the package is refused at publication (`1 error`) |
| 4 | Kernel 2.0.0: V_dc,hi < V_dc,lo no longer refused (regen) | same | KILLED | `test_the_new_versions_pass_the_loader_checks_and_are_labelled_fixture` |
| 5 | Fix builder: NPC 1.3.0 binds SWITCHING_LOSS `^1.0` (regen) | same; API alone | KILLED; KILLED | `test_2_20_0_holds_npc_1_3_0_only_which_is_1_2_0_with_the_new_switching_binding`; API alone: `test_kb1_…hand_worked_values` |
| 6 | Kernel 2.0.0: voltage exponent ignored (`** 1.0`; regen) | same | KILLED | `test_the_voltage_exponents_scale_the_commutated_voltage` |
| 7 | `plan.in_range`: a caret range no longer checks the major version | `test_s4npcwfix_api.py test_s2meth_api.py` | KILLED | `test_owner_answer_a_a_design_on_revision_1_2_0_keeps_reading_the_lower_voltage` |
| 8 | Battery builder: `k_temp` bound to `bat.string.k_age` — round-1 plant 43 (regen) | `test_s4bat_packages.py test_s4bat_api.py`; API alone | KILLED; KILLED | `test_kb5_each_battery_method_input_is_bound_to_its_own_definition[bat.energy_nominal]`; API alone: `test_kb5_three_different_k_factors_give_the_hand_worked_autonomy_and_energy` |
| 9 | Battery builder: `k_rate` bound to `bat.string.k_temp` (regen) | same | KILLED | same contract test |
| 10 | Kernel `thermal_foster_network_npc3l`: clamp junction rise uses R_th,ch (regen) | `test_s4npcw_packages.py test_s4npcw_vectors.py test_s4npcw_api.py test_s4npcwfix_api.py` | KILLED | `test_s4npcw_packages.py::test_the_new_versions_pass_the_loader_checks` |
| 11 | Kernel `loss_position_total_npc3l`: clamp total without the recovery loss (regen) | same | KILLED | same |
| 12 | Kernel `ripple_dc_current_3l`: `i_c_rms` = min instead of max of the two capacitor currents (regen) | `test_s4npcw_*` (3 files) | SURVIVED — **equivalent** (`75 passed, 1 skipped`) | — the two currents are equal by symmetry for every input the method accepts (my check over 48 points: largest relative difference 5.2e-16) |
| 13 | Kernel `loss_conduction_npc3l`: Dc1 conducts d instead of 1 − d (regen) | same | KILLED | `test_the_new_versions_pass_the_loader_checks` |
| 14 | Kernel `bat_autonomy`: not divided by the load power (regen) | `test_s4bat_packages.py test_s4bat_api.py` | KILLED | `test_s4bat_packages.py::test_the_new_versions_pass_the_loader_checks` |
| 15 | Kernel `dcdc_buck_ccm`: RMS current without the ripple term (regen) | `test_s4dcdc_packages.py test_s4dcdc_api.py` | KILLED | `test_s4dcdc_packages.py::test_the_new_versions_pass_the_loader_checks` |
| 16 | Rectifier builder: `rec.tc01_dc_out` compares with `v_dc_hi` (regen) | `test_s4rec_packages.py test_s4rec_api.py` | KILLED | `test_s4rec_api.py::test_the_bridge_instantiates_with_six_diode_positions_and_no_required_ac_terminal` |
| 17 | S4-FIX builder: T-type outer rule selects `S1,S2` (regen) | `test_s4fix_packages.py test_s4fix_api.py` | KILLED | `test_tc04_inner_and_outer_select_by_slot_with_the_t2b_right_hand_sides` |
| 18 | S4-NP builder: TC-08 compares the whole peak-to-peak ripple (regen, with the later NPC builders) | `test_s4np_packages.py test_s4np_api.py test_s4npcwfix_api.py` | KILLED | `test_s4np_api.py::test_the_npc_reference_design_is_feasible` |
| 19 | `impact._closure`: staleness not carried to the consumers of a stale producer | `test_s4npcwfix_api.py test_s3imp_api.py -k "p3 or stale"` | KILLED | `test_p3_raising_the_upper_voltage_stales_switching_totals_and_thermal_and_the_new_run_moves` |
| 20 | `runs.stale_list`: stale results listed only when inputs or plan changed too | `test_s4fix_api.py test_s2rel_api.py -k "kb3 or stale"` | KILLED | `test_kb3_a_run_with_a_stale_result_is_not_current_and_the_freeze_does_not_accept_it` |
| 21 | `rule_instances._slot_names`: a repeated slot name accepted | `test_s4fix_api.py` | KILLED | `test_kb1_a_malformed_or_unmatched_slot_filter_is_refused_and_stores_nothing[kb.repeated]` |
| 22 | `structure.py`: index check `or` → `and` | `test_s4fix_api.py test_structure.py -k "kb4 or index"` | KILLED | `test_kb4_an_index_outside_the_domain_is_path_not_found_at_every_index_position[inv.vsi2l/3w@1.12.0]` |
| 23 | `loader.py`: pass 1 stores the terminals of the first type only | `test_s4ldr_loader.py test_s4ldr_packages.py` | KILLED | `test_a_package_publishes_in_either_type_order` |
| 24 | `assignments.py`: a clamp position also takes an IGBT module | `test_s4topo_api.py test_s4np_api.py test_s3comp_api.py` | KILLED | `test_a_diode_can_be_assigned_to_a_clamp_position` |
| 25 | `runs.py`: the unrecorded-range note written for IN_REVIEW instead of DRAFT | `test_s4qc_api.py` | KILLED | `test_run_findings_about_unrecorded_ranges` |
| 26 | `change_scope.sh`: a Markdown file outside `tasks/` and `docs/` counts as code | `test_ops_ci_fast.py` | KILLED | `test_change_scope_classifies_paths_records[README.md]` |
| 27 | `_history.skip_without_history`: skips even with `PEEP_REQUIRE_HISTORY=1` | `test_ops_ci_fast.py test_s4fix_packages.py` | **SURVIVED** (`73 passed, 1 skipped`) | — known gap: PR-OPS-CI-HIST-008 (a behaviour test of the helper), carried in OI-195; no new finding |
| 28 | `selection.py`: `a_cu` taken from the output named `n_turns` | `test_s4fix_api.py test_s3sel_api.py -k "kb6 or winding"` | KILLED | `test_kb6_the_winding_check_takes_a_cu_from_the_same_binding_and_context_only` |
| 29 | S4-TOPO builder: `DC_IN` of the NPC stage maps `np` and `neg` to the wrong rails (regen with every later NPC builder) | `test_s4topo_packages.py test_s4topo_api.py test_s4np_api.py` | KILLED | `test_s4topo_api.py::test_every_device_sits_on_its_f14_nets` |
| 30 | `revision_port.objects_with_role`: the slot filter compares the role column | `test_s4fix_api.py -k "kb1 or kb2 or ttype"` | KILLED | `test_kb1_a_slot_filter_selects_the_named_slot_never_a_longer_name_or_a_prefix` |
| 32 | Kernel `stress_blocking_ttype`: inner requirement without ΔV_np,max (regen) | `test_s4var_packages.py test_s4fix_packages.py test_s4var_api.py test_s4fix_api.py` | KILLED | `test_s4var_packages.py::test_the_new_versions_pass_the_loader_checks` |
| 33 | S4-VAR builder: the active-NPC upper zero state conducts positive current through S6 instead of S5 (regen) | `test_s4var_packages.py test_s4var_api.py`; then all of `tests/contracts` with `test_s4var_api.py test_s4fix_api.py` | **SURVIVED** (`67 passed, 1 skipped`; `867 passed, 10 skipped`) | — PR-S4ST-015 |
| 35 | S4-LOUT builder: the inductor's terminal `A[p]` left out of the `MID[p]` net (regen) | `test_s4lout_packages.py test_s4lout_api.py` | KILLED | `test_topology_1_14_0_is_1_13_0_plus_the_inductor_in_the_ac_path` |
| 36 | Kernel `ripple_dc_current_3l`: the DC component not removed (regen) | `test_s4npcw_*` (3 files) | KILLED | `test_the_new_versions_pass_the_loader_checks` |
| 37 | S4-TOPO builder: zero state O of the diode-clamped leg conducts positive current through Dc2 instead of Dc1 (regen, with S4-VAR, which copies `topo.cells`) | `test_s4topo_packages.py test_s4topo_api.py test_s4np_api.py test_s2rel_switching.py`; then with `test_s4var_packages.py` | **SURVIVED** the S4-TOPO and S4-NP tests (`37 passed, 1 skipped`); KILLED only by a byte pin in another task's test | `test_s4var_packages.py::test_older_package_versions_are_byte_identical` (it protects the committed file from change; it does not check the path) — PR-S4ST-015 |

Totals: 35 planted (numbers 31 and 34 not used); 31 KILLED by a test of the feature; 1 KILLED only by a byte pin (37); 3 SURVIVED: 12 equivalent, 27 a known and carried gap, 33 a new finding.

## Author's pre-hand-over check re-run (S4-NPCW-FIX `RESULT_r1.md`)

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| Plant 1a: `v_dc_comm` bound to V_dc,lo, API tests only → KILLED by `test_kb1_switching_and_recovery_loss_at_700_800_v_…` | My plant 1, API file alone: KILLED by the same test | yes |
| Plants 2a / 2b: all DC inputs on V_dc,hi survive the first API tests; KILLED after the over-modulation test was added | My plant 2, API file alone: `1 failed, 3 passed`, first failure `test_kb2_overmodulation_…` | yes |
| Plants 9 / 9b: exponent ignored survived until `test_the_voltage_exponents_scale_the_commutated_voltage` was added | My plant 6: KILLED by that test; my probe with k_v 1.4 and k_vd 0.6 through the API agrees with the hand value | yes |
| OI-206: "about 15 % low on the test design (700/800 V)" | 64.473 W on 1.2.0 against 74.202 W on 1.3.0: the new value is 15.1 % higher (the old one 13.1 % lower) | yes |

## DRs and register rows

| Row | Status on `ef0cfb3` | Code matches? | Note |
|---|---|---|---|
| DR-075, DR-076 | APPROVED | yes | — |
| DR-077, -078, -080, -081, -082, -084, -086, -087 | APPROVED (owner, 2026-12-15, Q-5 a), file and register | yes; DR-077 item 4 now "Two core changes, each with an owner answer" | — |
| DR-083, DR-088 | ACCEPTED (owner, 2026-12-14) | yes | — |
| **DR-079** | PROPOSED; closure gate "S4-NPCW merge (items 1-5 as first built); S4-NPCW-FIX merge and S4-REVIEW round 2 approval (item 2 and the S4-NPCW-FIX parts of items 1 and 5)" | **yes**, item by item: (1) `methods.npc` 1.3.0 holds only `loss.switching_npc3l` 2.0.0, `topo.inverters` 2.20.0 holds only `inv.npc3l/diode_clamped` 1.3.0; (2) V_dc,lo → m, currents, conduction, ripple, NP ripple; V_dc,hi → commutation; PARAM_RANGE_VIOLATION below V_dc,lo; 1.3.0 binds `^2.0`, 1.2.0 keeps 1.0.0 and replays; (5) a seventh kernel file, 1.0.0 byte-identical (run 7) | **Closure conditions met**: the fix is merged (PR #72), PR-S4ST-001 is VERIFIED_CLOSED, the text matches the packages and the runs. What is left is the owner's approval. I see no reason against approving it. PR-S4ST-014 is a limit of the model the DR describes correctly ("V_dc,lo gives the operating point"); it should be recorded beside OI-207 (Q-1), not block the DR |
| RC-203 | EXTENSION / adapted, PROPOSED with DR-079 | yes | approve with DR-079 |
| RC-154, RC-194 | as round 1 | yes | — |
| OI-203, -204, -205, -206, -207 | OPEN, gates "S5 or later", "S5", "S5 entry", "S5", "S5" | texts match the owner answers Q-2, Q-4, Q-6, A / R1, R3 | OI-207 covers only the capacitor ripple current (PR-S4ST-014) |
| OI-155, OI-196 | CLOSED | yes | — |
| OI-195 | OPEN, gate S5 entry | lists the Q-7 items and PR-S4NPCWFIX-010 | PR-S4NPCWFIX-011 (a) is added on the lead's branch (`43a3476`), not yet on `main` |
| OD-07, OD-09 | TBD, gate "S4" | — | PR-S4ST-016 |
| Generated copies (`registers/csv/*.csv`, `PEEP_Registers.xlsx`, `src/T_governance.md`) | in step with `register_data.py` | `tests/contracts/test_registers_in_sync.py` passes (runs 1, 1b) | — |

## Carried observations

| Item | Result |
|---|---|
| PR-S4LOUT-004 / RC-154 | Recorded as OI-204 (gate S5), owner Q-4 (a) |
| OI-154 and the other "S4 exit" issues | Re-gated to S5 planning (28 rows in all); two decision rows left (PR-S4ST-016) |
| OI-194 | Re-carried, unchanged (no caller) |
| OI-195 | Open, gate S5 entry; plant 27 shows one of its parts still open as recorded. The six order-dependent DB tests were not run in the failing order by me |
| PR-S4NPCWFIX-002 (720-sample sum at the zero crossing) | Reproduced independently (−1.31 % on T3 at pf 0.8, +0.145 % on T1); in no register row → PR-S4ST-018 |
| PR-S4NPCWFIX-003, -004, -006, -008, -010 | Closed as the owner answered (OI-206, the nine re-gates, OI-207, OI-134, OI-195) |
| PR-S4NPCWFIX-005 (no upper limit on V_dc,hi in the D.8 scaling) | Reproduced in kind (1e308 V gives `OUT_OF_MODEL_RANGE` only through the thermal loop); in no register row; closest is OI-205. Noted under PR-S4ST-018 |

## Findings (new in round 2)

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S4ST-014 | MINOR | `methods.npc` 1.1.0 `loss.conduction_npc3l`, `wave.npc3l_carrier_based` (input `v_dc` = `port.dc_bus.v_dc_lo`); rule `npc.tj_limit_clamp` (and `thermal.tj_limit_*` for the inner switches); `docs/adr/DR-079.md` item 2; OI-207; RC-203 | **With a DC voltage range in one operating point, the clamp diodes are checked at their lightest load, not their heaviest.** The device currents and conduction losses are computed at V_dc,lo only (highest modulation index). That is the worst case for the outer switches, but the clamp diodes (and the zero-state share of the inner switches) conduct longest at the lowest modulation index, i.e. at V_dc,hi. So `npc.tj_limit_clamp` (HARD) is optimistic on a design with V_dc,hi > V_dc,lo. The fix was built exactly as the owner decided in Q-1 (a) ("keep `v_dc_lo` for the modulation index"), and DR-079 item 2 says correctly what is computed; but neither round 1, the DR, RC-203 nor OI-207 (capacitor ripple current only) states this consequence. Rated MINOR, not MAJOR, because the hottest device of the design (the outer switch) is covered on the safe side, the total loss is not under-stated (1752 W against 1744 W), the size is a few kelvin, and the engineer can cover it today with a second operating point at V_dc,lo = V_dc,hi = the highest voltage. If the owner wants every T_j rule to be worst-case inside one operating point, it is the same kind of gap as PR-S4ST-001 and Q-1 (b) applies | Probe P8: range 700…1000 V → platform Dc1 `P_cond 23.05 W, T_j 67.222`, clamp-rule margin `97.778`; the operating point 1000/1000 V → `P_cond 39.98 W` (+73 %), `T_j 70.609` (+3.4 K), margin `94.391`. For 700…800 V by interpolation: about +30 % conduction loss and +1.4 K on the clamp diode | Records now: widen OI-207 to "which DC voltage each NPC loss and thermal result must evaluate" with these numbers, and add one sentence to DR-079 item 2 ("the clamp diodes and the inner switches are loaded most at V_dc,hi; not evaluated, OI-207"). In S5: either method versions that evaluate both ends and keep the larger value per device, or the DC voltage becomes an envelope variable (the generated corners of probe P8 already work per context). Q-1 | — | NEW |
| PR-S4ST-015 | MINOR | `tools/packages/build_s4var_packages.py:133-134` (`_UP`, `_LO`), `build_s4topo_packages.py:95-102` (conduction paths of the switching states); `tests/contracts/test_s4var_packages.py`, `test_s4topo_packages.py`; `knowledge/loader.py` checks | No test and no loader check fixes **which devices carry the current in a switching state** of the three-level cells. A wrong device in a published conduction path passes every functional test. Nothing computes with these paths today (the NPC loss kernels carry their own device paths; the active NPC and the T-type have no loss methods, OI-177), so no result is wrong now; the paths become load-bearing when those methods are built | Plant 33 (active NPC, O_U through S6 instead of S5) SURVIVED `867 passed, 10 skipped`; plant 37 (diode-clamped, state O through Dc2 instead of Dc1) SURVIVED the S4-TOPO and S4-NP tests (`37 passed, 1 skipped`) and is caught only by a byte pin of `topo.cells@1.5.0` in the S4-VAR test | In the OI-195 test-maintenance task or with OI-177: one contract test per three-level cell that walks each VALID state's conduction path over the cell's nets (from the state's potential to MID, only through devices that are on or diodes in their forward direction), or a table test against F.14 / T2-A / T2-B. Q-2 | — | NEW |
| PR-S4ST-016 | MINOR | `docs/architecture/registers/register_data.py` OD-07 ("Project-local topology variants"), OD-09 ("Multi-winding magnetics") | Two open decisions still carry the closure gate "S4" with status "TBD". Q-3 (a) and R2 (a) named open-issue rows; these two decision rows were not in either list (the S4-NPCW-FIX sweep looked at rows whose status says OPEN). Neither was decided or built in S4, so their gate passes at the S4 exit while they are undecided — the same thing PR-S4ST-004 was about | `OD-07 … 'S4', 'TBD'`, `OD-09 … 'S4', 'TBD'`; unchanged since `4fb213c`; not mentioned in `S4_PLAN.md` | Records only: re-gate both to S5 planning with the wording of Q-3 (a), or the owner decides them now. Q-3 | PR-S4ST-004 | NEW |
| PR-S4ST-017 | OBSERVATION | `tasks/S4/REVIEW_claude_S4ST_r1.md` PR-S4ST-008, -010, -012, -013 | Four round-1 observations (the G-05 k-factor departure without an RC row; wrong numbers in test comments; README silent on the three CI shards; the AT-01 scan covers `src/` only) need no change by the template's definition, but they are in no register row, so they will be found again or forgotten | rows of the status table above | One line in OI-195 naming them, or the owner drops them. Q-4 | PR-S4ST-008, -010, -012, -013 | NEW |
| PR-S4ST-018 | OBSERVATION | `loss_switching_npc3l_v1_0_0.py` and `_v2_0_0.py` (`_samples`, the 720-point sum) | The sum puts one sample exactly on the zero crossing of the reference and counts it on one side, so at pf 0.8 the devices whose commutation window starts there come out 1.3 % low (T3, D1; 1.9 % on D1 with k_vd 0.6) and T1, T4, Dc1, Dc2 0.15 % high; the sum over a commutation pair is exact (119.2183 W against 119.2182 W). Inside the stated vector tolerance (0.75 W). Found by the task reviewer (PR-S4NPCWFIX-002) and reproduced here; it is in no register row. The same holds for PR-S4NPCWFIX-005 (the voltage scaling has no upper limit against the device rating) | closure table, rows 1 and 2 | A later method version may use mid-point samples; record both with OI-205 or OI-207 when those are worked on. No change now | PR-S4NPCWFIX-002, -005 | NEW |

## Acceptance-criteria check

The five stage exit criteria: 2 and 4 MET; 3 MET as reworded by the owner (Q-2 a); 1 MET through SR-1 (a); 5 MET by this round's outcome, for the owner to confirm. The fix task's own acceptance criteria 1–6 are MET on `ef0cfb3` (hand-worked API test, probe P3, plants 42 and 43 and the mirror KILLED, revision 1.2.0 unchanged and byte-identical older versions, worksheet vectors through the loader, full suite).

## Validation-claims check

No task claims simulation or physical validation it does not have. The new method's vectors are labelled INDEPENDENT (a time-domain simulation in `worksheets/npc3l_losses_check.py`) and DERIVED (closed form); the curves are FIXTURE; my hand values use my own numeric sum, not the worksheet. Nothing is manufacturer data. The NP-balance wording "intended to follow" stands.

## Items the reviewer could not verify

- WP4A AT-02, AT-06, AT-17, NT-04, NT-05, NT-09, NT-10, NT-11 (text not in the repository; SR-3 a).
- The GD-01 spike tests (skipped: optional extra not installed here; CI installs it).
- `ci / ui` and `ci / stack` (no Node or Docker run here); CI on GitHub itself.
- The six order-dependent tests of OI-195 in the failing order.
- Whether a real NPC module's clamp diode is the limiting device at low modulation index (PR-S4ST-014): shown on FIXTURE data only; no manufacturer data was used or invented.

## Decisions the reviewer believes need the owner

**Q-1. NPC clamp diodes are checked at the lowest DC voltage only (PR-S4ST-014).** When an operating point has a DC voltage range, the platform works out currents and conduction losses at the lowest voltage. That is the hard case for the outer switches, but the clamp diodes work hardest at the highest voltage. On the test design with 700…1000 V the clamp diode really runs 3.4 K hotter and with 73 % more conduction loss than the platform shows (about 1.4 K and 30 % for 700…800 V). The hottest device overall is still on the safe side.
- (a) *Recommended.* Exit S4 as built; widen open issue OI-207 to cover this (with the numbers) and add one sentence to DR-079; S5 decides between "evaluate both ends" and "DC voltage as an envelope variable". Impact: no code now; until then, a design whose clamp diode is the limiting part needs a second operating point at the highest voltage to be checked properly.
- (b) Fix before S4 exits: new versions of the NPC current, conduction, totals and thermal methods that evaluate both ends. Impact: a larger packages task (five methods, a new topology revision), S4 exit later, round 3 of this review.
- (c) Accept for good and say so in the method assumptions. Impact: the clamp-diode temperature rule stays optimistic whenever a range is entered.

**Q-2. Nothing checks which devices conduct in each switching state (PR-S4ST-015).** Two wrong entries I planted in the three-level cell data passed all tests. No calculation reads these entries yet.
- (a) *Recommended.* Add a test for it in the test-maintenance task (OI-195) or with the active-NPC / T-type loss work (OI-177). Impact: none on S4; the data are protected before anything computes with them.
- (b) Add the test before S4 exits. Impact: a small test-only task now.

**Q-3. Two open decisions still say "decide at S4" (PR-S4ST-016):** OD-07 (project-local topology variants) and OD-09 (multi-winding magnetics).
- (a) *Recommended.* Move both to S5 planning, like the 28 issues already moved. Impact: records only.
- (b) Decide them now. Impact: two decisions on today's card.

**Q-4. Four round-1 observations are tracked nowhere (PR-S4ST-017).**
- (a) *Recommended.* Add one line to OI-195 naming them. Impact: records only.
- (b) Drop them.

**Q-5. DR-079 (NPC losses and thermal as packages).** Its closure conditions are met: the fix is merged, the round-1 MAJOR is verified closed, and the text matches the packages and the runs.
- (a) *Recommended.* Approve DR-079 and RC-203 now, with the one-sentence addition of Q-1 (a). Impact: every S4 DR is then decided.
- (b) Keep it PROPOSED until Q-1 is settled in S5. Impact: one S4 record stays open across the stage exit.

**Q-6. S4 exit.** All five exit criteria are met on `ef0cfb3` (criterion 1 through your SR-1 answer, criterion 3 as you reworded it).
- (a) *Recommended.* Close S4 with Q-1…Q-5 (a); next is S5 entry with OI-205 (run-engine guard) and OI-195 (test maintenance) first. Impact: S4 done.
- (b) A round 3 after any (b) answer above.
