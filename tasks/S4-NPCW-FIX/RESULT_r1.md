# S4-NPCW-FIX — result r1 (claims, not approval)

| Field | Value |
|---|---|
| Task | S4-NPCW-FIX — NPC switching losses at the upper DC voltage (PR-S4ST-001, Q-1 a); battery k-factor test (PR-S4ST-007, plant 43); records of the S4 stage-review answers Q-2…Q-7 (owner answer B a) |
| Branch / base | `task/S4-NPCW-FIX` from `main` `0ce6a56` (PR #71); brief commit `2665bc1` |
| Owner answers | Q-1…Q-7 (a) of 2026-12-15 (`tasks/S4/DECISIONS.md`); pre-build A (a), B (a) (`DECISIONS.md`), applied word for word |
| New proposals | S4NPCWFIX-N-01 (the method version is **2.0.0**, not the brief's 1.1.0 — keeps answer A true), S4NPCWFIX-N-02 (V_dc,hi < V_dc,lo refused); both PROPOSED, `DECISIONS.md` |
| Status | Built; pre-hand-over checks done; waiting for the independent `task-reviewer` |
| Register IDs used | OI-203, OI-204, OI-205, OI-206; RC-203. No new DR (DR-079 amended, stays PROPOSED). No migration (head 0025). Unused: OI-207…209, RC-204, RC-205 |

## 1. Commits

| Commit | Subject | Scope |
|---|---|---|
| `074db4c` | shared tests for KB-1…KB-5 first, recorded failing | tests only |
| `a93361d` | kernel `loss.switching_npc3l` 2.0.0, package builder, worksheet vector | one new kernel file, `tools/packages/build_s4npcwfix_packages.py`, `worksheets/npc3l_losses_check.py`, two shared-test fixes |
| `24cb394` | methods.npc 1.3.0 and topo.inverters 2.20.0 | packages, PACKAGES, shipped count 59 → 61; **no `src/` file** |
| `e651a52` | test from the planted-bug check (plant 2a) | tests only |
| `6b59302` | test from the planted-bug check (plant 9) — **final code commit** | tests only |
| `3b619e9` | Records: S4 stage review Q-2…Q-7, DR-079 item 2, OI for answer A | records only (F3) |
| (this report) | Records: RESULT_r1 | records only |

On `074db4c`, against the unchanged code: `16 failed, 46 passed, 9 skipped` (the nine API tests skip until
topo.inverters 2.20.0 exists; the KB-4 hash guards and the two KB-5 battery tests pass, since the defects they guard
against are not in the code — plant 43 below shows they catch it). Two shared tests were wrong and were fixed in
`a93361d`: a contract case used V_dc,lo 650 V (m > 1, so OUT_OF_MODEL_RANGE, not a loss), and API tests built a second
design in one stack (the FIXTURE parts can be loaded once per tenant; they now change the voltage on the same design).

## 2. What was built (requirement checklist)

| Brief item | Built | Evidence |
|---|---|---|
| F1 new frozen kernel; `v_dc` (V_dc,lo) for m and currents, `v_dc_comm` (V_dc,hi) for `(0.5·v_dc_comm/V_ref)^k`; 1.0.0 byte-identical | `src/peep/analysis/methods/kernels/loss_switching_npc3l_v2_0_0.py` (named for version 2.0.0, N-01) | `test_kb4_kernel_1_0_0_is_byte_identical…`, `test_the_switching_loss_follows_the_commutation_voltage…` |
| F1 `methods.npc` 1.3.0 = new switching method only; assumptions say which voltage for what | `loss.switching_npc3l` **2.0.0** (N-01), requires params.core 1.9.0; assumption 3 names V_dc,lo → m, currents, NP ripple; V_dc,hi → commutation | `test_methods_npc_1_3_0_holds_only…`, `test_the_assumptions_say…`, `test_the_new_method_is_1_0_0_plus…` |
| F1 `topo.inverters` 2.20.0, `inv.npc3l/diode_clamped` 1.3.0 = 1.2.0 with SWITCHING_LOSS → new version; totals / T_j / SG-ET follow | SWITCHING_LOSS `^2.0`; every other binding, rule and the structure equal to 1.2.0 | `test_2_20_0_holds_npc_1_3_0_only…`, `test_totals_and_thermal_of_1_3_0…`, KB-3 API test |
| F1 params.core unchanged unless a definition is missing | unchanged: `port.dc_bus.v_dc_hi` applies to DC_BUS_3W in 1.9.0 | `test_kb4_params_core_is_not_versioned…` |
| F1 packages-only commit; older versions byte-identical (test-guarded) | `24cb394`; 33 published files hashed (methods.npc 1.0.0–1.2.0, topo.inverters 2.3.0–2.19.0, params.core 1.0.0–1.14.0) + kernel 1.0.0 | `test_kb4_*`, change-set test (runs on full history) |
| F1 new builder, the S4-NPCW builder not edited | `tools/packages/build_s4npcwfix_packages.py` (imports the S4-NPCW builder read-only) | `test_the_builder_reproduces_the_committed_files…` |
| F1 worksheet vector at V_dc,hi ≠ V_dc,lo; json and math only | `simulate(..., v_comm=)`, `vectors_comm()` (700/800 V pf 0.9; 700/900 V pf −0.9); `vectors()` unchanged (the S4-NPCW builder still reproduces methods.npc 1.1.0) | vectors TV-S4NPCWFIX-01-S, -02-S through the kernel, tolerance 0.75 W |
| F2 one API test with three different k; contract test that each battery input reads its own definition; sweep of product-only inputs | `test_kb5_three_different_k_factors…` (η 0.95, DOD 0.80, k_rate 0.97, k_temp 0.90, k_age 0.85: all five different — the brief's example k_rate 0.95 and k_age 0.8 would equal η and DOD, so a binding to those would pass); `test_kb5_each_battery_method_input_is_bound_to_its_own_definition`; `test_kb5_no_two_inputs_of_an_s4_method_read_the_same_definition…` over all S4 method packages | §3.1 item 5 |
| F3 records Q-2…Q-7, OI for answer A, DR-079 item 2 | `3b619e9` (list in its message); DR-079 stays PROPOSED | records check below |

Acceptance criteria: 1 → `test_kb1_switching_and_recovery_loss_at_700_800_v_equal_the_hand_worked_values`,
`test_kb1_kb2_against_700_700_v_only_the_switching_losses_change`; 2 → the two `test_p3_*` tests and probe P3;
3 → plants 1/1a, 2/2a/2b, 5/5b; 4 → `test_owner_answer_a…`, `test_replay_of_a_1_2_0_design…`, KB-4 tests; 5 → the
INDEPENDENT vectors; 6 → §3.4.

## 3. Pre-hand-over checks

### 3.1 Author self-check (`tasks/README.md` items 1–5)

1. **Requirements against the source.** Each brief item above was checked against `TASK_BRIEF.md` §1–2 and
   PR-S4ST-001/-007 of `tasks/S4/REVIEW_claude_S4ST_r1.md`. One item cannot be met as worded without breaking owner
   answer A: "`loss.switching_npc3l` **1.1.0**". Resolution takes the highest version in the binding's range
   (`analysis/plan.py` `_candidates`, S2M-N-04), and revision 1.2.0 binds `^1.0`, so a 1.1.0 would be taken by every
   1.2.0 design resolved after publication. Built as 2.0.0 and put on the card as S4NPCWFIX-N-01 (plant 12b shows the
   1.1.0 case: `{'loss.switching_npc3l@1.1.0'} == {'loss.switching_npc3l@1.0.0'}` fails). This does not change an owner
   answer; it changes the brief's version number to keep answer A.
2. **Claims checked line by line** against the code, the packages and the test output quoted here.
3. **Real public path.** The API tests run through HTTP + PostgreSQL (`Stack`); the expected KB-1 loss is worked out in
   the test from the FIXTURE curve rows of `packages/components/fixture_devices.json` (E_sw slope at 125 °C, V_ref from
   the curve's condition, k from the fact) and the closed form f_sw·((V_dc,hi/2)/V_ref)^k·s·Î·(1 + pf)/(2π), never
   copied from a run. Fixes are proved by tests that fail without them (plants).
4. **Owner answers word for word.** Q-1 a: commutation from V_dc,hi, m and NP ripple from V_dc,lo, packages only, new
   kernel file, new topology revision, DR-079 item 2 and the assumptions, API test with hand-worked loss, plant 42
   KILLED. A a: 1.2.0 designs unchanged (test + replay), OI-206, no core code. B a: one records-only commit. Q-2…Q-7:
   as `tasks/S4/DECISIONS.md` lists them (commit `3b619e9`).
5. **Sweeps.**
   - *Which DC voltage a method reads* (class of PR-S4ST-001), all shipped method manifests: only the NPC switching
     method scales an energy with a DC voltage (`grep condition( kernels/` → the two generic/NPC switching kernels);
     `loss.switching_generic` reads the 2-wire `port.dc_bus.v_dc` (one value, no range); `stress.blocking_npc/_ttype`
     read V_dc,hi (worst case for blocking); `np.balance_3l`, `wave`, `conduction`, `ripple.dc_current_3l` read V_dc,lo
     (worst case for m, S4NPCW-N-01). Not checked here and not in scope: whether the capacitor ripple current
     (`ripple.dc_current_3l`) is largest at V_dc,lo over the whole DC range — a question for the reviewer/owner, no
     change made.
   - *Inputs that enter only as a product or a sum* (F2), all S4 methods: `bat.energy_nominal`, `bat.autonomy`
     (η·DOD·k_rate·k_temp·k_age) — test was missing, added (API + contract); `loss.position_total_npc3l` (P_cond + P_sw,
     P_cond + P_rr) — the KB-3 API test now checks p_t = p_cond_t + p_sw_t and the clamp p_d; a swap of two summands is
     equivalent (same sum); `thermal.foster_network_npc3l` (R_th,ch and R_th,jc in series: T_j reads their sum, T_c reads
     R_th,ch alone; a swap changes only t_case, which no rule reads — residual, recorded here, no test added);
     `stress.blocking_npc/_ttype` (V_dc,hi/2 + ΔV_np + V_os) — covered by the S4-NP/S4-FIX API tests with three
     different values (800, 40, 50); `dc.min_voltage_3l`, `rec.six_pulse_with_overlap`, `dcdc.*` — the factors have
     different units and values in the tests, and `dcdc.*` outputs ΔI = r·I separately. The generic contract test (no two
     inputs of one S4 method share definition and binding) runs over methods.npc 1.0.0–1.3.0, methods.rectifier 1.1.0,
     methods.battery 1.0.0, methods.dcdc 1.0.0: no duplicate today.

### 3.2 Probes (real output, HTTP API + PostgreSQL; probe file outside the commits, deleted after the run)

**P7 (closed form by hand), revision 1.3.0, V_dc,lo 700 V, V_dc,hi 800 V, T_j entered 125 °C:**
`p_sw_t_a_s1 platform 88.2287 hand 88.1406 (9.99e-04); p_rr_a_dc1 platform 26.4686 hand 26.4422 (9.99e-04)` — the
1.0e-3 is the 720-sample sum against the integral (computed independently before the code existed); the test tolerance
is 1.5e-3.

**P3 (change after the run), full chain on 1.3.0:**
```
P3 run1 700/800: FEASIBLE p_sw_t_a_s1=74.202 sum p_sw=594.21 max T_j=72.00 {'loss.switching_npc3l@2.0.0'}
P3 after V_dc,hi 900: {'current': False, 'fingerprinted': True, 'stale_outputs': 158, 'stale_constraint_results': 48, ...}
   stale analyses: ['CONDUCTION_LOSS', 'DEVICE_LOSS_TOTALS', 'JUNCTION_TEMPERATURE', 'SWITCHING_LOSS']
   stale rules: ['TC-04', 'npc.tc04_clamp', 'npc.tj_limit_clamp', 'thermal.tj_limit_d', 'thermal.tj_limit_t']
P3 run2 700/900: FEASIBLE p_sw_t_a_s1=84.069 sum p_sw=673.10 max T_j=73.99
P3 after V_dc,lo 750: stale analyses: ['CONDUCTION_LOSS', 'DC_LINK_RIPPLE_CURRENT', 'DEVICE_CURRENT_WAVEFORMS',
   'DEVICE_LOSS_TOTALS', 'JUNCTION_TEMPERATURE', 'NP_BALANCE', 'SWITCHING_LOSS']
P3 run3 750/900: p_cond_t_a_s1 59.455 -> 55.477, i_avg_t_a_s1 48.124 -> 44.915, p_sw_t_a_s1 83.916
```
Compared with the review's probe on 1.2.0 (700/800 V: sum 516.39 W, max T_j 70.04 °C, unchanged at 1000 V), the
switching losses now see V_dc,hi (+15.1 % at 800 V) and move with it. CONDUCTION_LOSS is stale after a V_dc,hi change
because it reads the SG-ET junction temperatures (coupled loop), not V_dc,hi; DEVICE_CURRENT_WAVEFORMS, NP_BALANCE and
the ripple stay current (tested). TC-04 is stale because it reads V_dc,hi itself.

**P8 / P4 (freeze, replay, tamper), 1.3.0 design at 750/900 V:**
`P8 replay: REPRODUCED ['loss.switching_npc3l@2.0.0'] ['methods.npc@1.0.0', 'methods.npc@1.1.0', 'methods.npc@1.3.0',
'topo.inverters@2.20.0']`; after `p_sw_t_a_s1` + 1 in `wp5.run_output`: `P8 tampered: 409 LOCKFILE_INTEGRITY_FAILURE`.
Same as tests `test_p8_…` and `test_replay_of_a_1_2_0_design_is_reproduced_with_the_old_method` (1.2.0: section C pins
`loss.switching_npc3l@1.0.0` of methods.npc 1.1.0; methods.npc 1.3.0 not in section A; replay REPRODUCED).

**Replay of a 1.2.0 design / owner answer A:** a 1.2.0 design resolved *after* publication resolves
`loss.switching_npc3l@1.0.0`; all outputs at 700/800 V equal those at 700/700 V (rel 1e-12) and p_sw_t_a_s1 equals the
hand value at V_dc,lo (test `test_owner_answer_a_…`).

Probes P1, P2, P5, P6 not run: P1/P2 are covered by vectors TV-S4NPCWFIX-S-N1 (V_dc,hi missing → UNKNOWN_INPUT) and
-N2 (V_dc,hi < V_dc,lo → PARAM_RANGE_VIOLATION); no migration or API change (P5, P6).

### 3.3 Planted-bug check (each alone in `git archive HEAD | tar -x -C /tmp/plant-<n>`, run with that copy's `src/` first on `PYTHONPATH`, builder re-run where named)

| # | Defect (one line unless said) | Bug type | Tests run | Result | First failing test |
|---|---|---|---|---|---|
| 1 | builder: `v_dc_comm` bound to `port.dc_bus.v_dc_lo` (review plant 42 mirror), regenerated | KB-1 | contracts npcwfix + npcw, API npcwfix | KILLED | `test_kb5_no_two_inputs_…[methods.npc@1.3.0]` |
| 1a | same | KB-1 | API npcwfix only | KILLED | `test_kb1_switching_and_recovery_loss_at_700_800_v_…` |
| 2 | builder: the new method's `v_dc` bound to `port.dc_bus.v_dc_hi` (review plant 42: every DC input reads V_dc,hi; the other NPC methods are published and frozen), regenerated | KB-2 | contracts + API | KILLED | `test_kb5_no_two_inputs_…` |
| 2a | same | KB-2 | API only | **SURVIVED** (9 passed) | — the commutation set depends only on the sign of u, so m matters only at m > 1 |
| 2b | same, after `e651a52` (new test) | KB-2 | API only | KILLED | `test_kb2_overmodulation_at_the_lower_voltage_withholds_the_switching_loss_too` |
| 3 | builder: revision 1.3.0 SWITCHING_LOSS still `^1.0` (binds 1.0.0), regenerated | KB-3 | API | KILLED | `test_kb1_switching_and_recovery_loss_at_700_800_v_…` |
| 4 | `methods.npc@1.2.0.json` one label word changed | KB-4 | contracts + API | KILLED | `test_kb4_every_published_…[methods.npc@1.2.0]` |
| 5 | S4-BAT builder: `k_temp` bound to `bat.string.k_age` (review plant 43), regenerated | KB-5 | `test_s4bat_api.py` | KILLED | `test_kb5_three_different_k_factors_…` |
| 5b | same | KB-5 | `test_s4bat_packages.py`, npcwfix contracts | KILLED | `test_kb5_each_battery_method_input_is_bound_to_its_own_definition[bat.energy_nominal]` |
| 6 | kernel: scale from `v_dc` instead of `v_comm`, regenerated (hash) | changed code | contracts + API | KILLED | `test_the_new_versions_pass_the_loader_checks…` (the package vectors fail) |
| 7 | kernel: the V_dc,hi < V_dc,lo refusal removed, regenerated | changed code | contracts + API | KILLED | `test_every_package_vector_…[TV-S4NPCWFIX-S-N2]` |
| 8 | kernel: `0.5 * v_comm` → `v_comm`, regenerated | changed code | contracts + API | KILLED | `test_every_package_vector_…[TV-S4NPCW-S-HALF]` |
| 9 | kernel: exponent `** vals[k]` → `** 1.0`, regenerated | changed code | contracts + API | **SURVIVED** (151 passed) | — every FIXTURE device and vector has k = 1 |
| 9b | same, after `6b59302` (new test) | changed code | contracts + API | KILLED | `test_the_voltage_exponents_scale_the_commutated_voltage` |
| 10 | worksheet: `e_sw(a, v_comm)` → `e_sw(a, v_dc)`, regenerated | changed code | contracts + API | KILLED | `test_the_new_versions_pass_the_loader_checks…` (vectors disagree with the kernel) |
| 11 | builder: `v_dc_comm` bound to `port:AC_OUT`, regenerated | changed code | API | KILLED | `test_kb1_switching_and_recovery_loss_at_700_800_v_…` |
| 12 | builder: method version 1.1.0 with the 1.3.0 range `^1.1` (two lines: the brief's numbering, N-01 b), regenerated | changed code | API | KILLED | `test_kb1_…` (method name) |
| 12b | same | owner answer A | API `-k owner_answer` | KILLED | `test_owner_answer_a_a_design_on_revision_1_2_0_keeps_reading_the_lower_voltage` (`loss.switching_npc3l@1.1.0` resolved on 1.2.0) |

Totals: 12 defects (5 for the known bug types incl. review plants 42, its mirror and 43; 7 in the changed code),
two SURVIVED at first (2a, 9), each given a test and re-planted until KILLED; none left surviving.

### 3.4 Full suite and checks (final code commit `6b59302`, full history fetched so the change-set tests run)

`nice bash tools/ci/run_tests.sh 2` on `6b59302` (PostgreSQL 16 local, 2 workers):
```
== parallel part (shard 1/1): pytest -q -n 2 -m 'not serial'
3717 passed, 267 skipped in 3216.08s (0:53:36)
== serial part: pytest -q -m serial
3 passed, 3984 deselected in 2.74s
EXIT 0
```
The 18 change-set tests ran (not skipped) on the full history: `pytest -q tests/contracts -k change_set` →
`18 passed`.

- `ruff check src tests migrations tools` → `All checks passed!`
- `python -m peep.api.openapi --check` → `openapi: up to date`
- `alembic heads` → `0025 (head)` (one head; no migration in this task)
- register IDs: no duplicate in RECON (118), ADR (87), OPEN (141), ASSUMPTIONS, RISKS, INTERFACES, MODULES
- records commit `3b619e9` (DR-087 records check): `pytest -q tests/contracts tests/golden` → `914 passed`;
  `python3 tools/dashboard/status.py <tmp-dir>` → exit 0

## 4. Notes for the reviewer

- **N-01 (version 2.0.0, not 1.1.0)** is the one place the build differs from the brief's wording; plant 12b is the
  evidence. If the owner prefers (b), the change is the version constant, the kernel file name and the range `^1.1`,
  and owner answer A must be reworded.
- The P3 stale set after V_dc,hi includes CONDUCTION_LOSS through SG-ET (T_j), not through V_dc,hi.
- `tests/db/test_s4npcwfix_api.py` enters V_dc on the same design and re-runs (one stack loads the FIXTURE parts once).
- Planted defects in the frozen kernel were "regenerated" (the builder recomputes the manifest hash), as a real defect
  would be shipped; a kernel edit without regeneration is caught by `verify_kernel` everywhere.
