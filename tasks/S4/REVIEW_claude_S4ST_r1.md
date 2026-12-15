# Review — S4 (stage review, DR-061) — merged change set `4fb213c..56df0fe` — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent, no part in the authoring (stage review: `stage-reviewer`, Fable; DR-061, DR-074; owner answers SR-1 a, SR-2 a, SR-3 a of 2026-12-14), 2026-12-15 |
| Reviewed branch / commit | `main` `56df0fe` (merge of PR #70); stage start `4fb213c` (merge of PR #38). 215 files, 32 first-parent merges |
| Inputs read | `git diff 4fb213c..56df0fe` and each task's own change set (`git diff <merge>^1..<merge>`); every changed file under `src/`, `tools/ci/`, `.github/`, the 15 new frozen kernels, the package builders and the package files they write; callers and neighbours of the changes (`allocations._targets`, `impact.compute`, `runs.latest_run` / `stale_list`, `revision/service._freeze_assessment`, `structure` terminal lookup, `selection.winding_check`, `loader._project`, `catalogue` root query, `tests/db/conftest.py`, `tests/db/api_support.py`); `tasks/S4-entry/S4_PLAN.md`, every `tasks/S4-*/TASK_BRIEF.md` and `DECISIONS.md`, `tasks/README.md` §"Process from S4"; DR-075…088 and the register rows the change set creates or changes; Rev 3.0 `S_roadmap.md` §S4, `F_topology.md` F.1/F-intro, `G_methods.md` G-02/G-05/G-06 headers. Per-task `REVIEW_*` / `RESULT_*` files only after my own runs, to check their open items |
| Outcome | **REJECT** (template word: REWORK_REQUIRED). One MAJOR finding is open (PR-S4ST-001, NPC switching loss and junction temperature ignore the upper DC voltage). Everything else is MINOR or OBSERVATION. The rework is small and packages-only; the owner may instead decide question Q-1 (b) |

Findings: 0 CRITICAL, 1 MAJOR, 6 MINOR, 6 OBSERVATION. An AI review never approves; the DR rows below stay PROPOSED until the owner decides.

## Validation runs (quoted)

Own worktree `/home/claude/s4st-wt` at `56df0fe`, own PostgreSQL 16 cluster (`/tmp/pg-s4st`, port 5566), Python 3.13.

| # | Command | Real output |
|---|---|---|
| 1 | `bash tools/ci/run_tests.sh 2` (full suite once) | parallel part `3625 passed, 267 skipped in 2702.13s (0:45:02)`; serial part `3 passed, 3892 deselected in 2.05s`. All 267 skips are `tests/spikes/gd01/test_gd01_candidates.py` ("optional extra spike-gd01 … not installed"); no database test and no change-set test skipped (the checkout has full history) |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates (`register_data.py` imported) | `ADR 87 dups []`, `OPEN 137 dups []`, `RECON 117 dups []`, `ASSUMPTIONS 14 dups []`, `RISKS 17 dups []`; every `docs/adr/DR-*.md` has an ADR row |
| 5 | migration chain | `alembic heads` → `0025 (head)`; `git diff --stat 4fb213c..56df0fe -- migrations` is empty (no migration in S4) |
| 6 | `python3 tools/dashboard/status.py <tmp>` | exit 0 |
| 7 | **Upgrade (P5)**: database built by the code of `4fb213c` (archive copy, its own `Stack`): A = merged S3 reference inverter (1.12.0, 65 rule results, 700 method outputs) frozen and replayed; B = the same, DRAFT with a run; C = S2 design with a requirement allocation, run, IN_REVIEW; D = the same, DRAFT; E = the same, frozen and replayed. Then code `56df0fe`: `alembic upgrade head`, the 26 packages added in S4 published into the same tenant | `ALEMBIC [('0025',)]`; stored results of all five runs read back identical; `A replay: REPRODUCED`, `E replay: REPRODUCED`; `B re-run: output_hash equal True plan equal True snapshot equal True INCOMPLETE`, `D re-run: output_hash equal True plan equal True snapshot equal True FEASIBLE`; B and D submitted, frozen WORKING (`run_current True`) and replayed `REPRODUCED`; C (IN_REVIEW since the old code) frozen `200 passed true`, replay `REPRODUCED` |

## Exit criteria (S4_PLAN §6)

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Every S4 task merged with an independent review ACCEPT (or an owner decision after 3 rounds) | **FAIL as written; met only through SR-1 (a) once PR-S4ST-001 is closed** | Independent task reviews exist for S4-QC (r2 ACCEPT), S4-LOUT, S4-LDR, S4-FIX (ACCEPT_WITH_OBSERVATIONS). S4-TOPO, S4-NP, S4-NPCW, S4-REC, S4-VAR, S4-BAT, S4-DCDC were reviewed by the builder in the same chat (their review files say "NOT INDEPENDENT"; owner answers 4a / Q7 a / Q8 a per task). The per-task sections below are their independent review (SR-1 a): ten tasks ACCEPT or ACCEPT_WITH_OBSERVATIONS, S4-NPCW rework (PR-S4ST-001) |
| 2 | NPC counts equal F.14 | **PASS** | `POST /stages` on `inv.npc3l/diode_clamped`: `{'design_objects': 22, 'virtual_terminals': 114, 'power_nets': 12, 'gate_nets': 24, 'net_memberships': 102, 'terminals_in_no_net': 12, 'ports': 14}`; my SQL count of design objects under the stage: 22; `test_npc_instantiates_with_the_f14_counts` passes |
| 3 | NFR-010: S4-TOPO, S4-REC, S4-VAR touch no file under `src/` or `migrations/` except new frozen kernels; grep finds no topology string | **FAIL as written (two owner-approved core lines in S4-TOPO); grep part PASS** | `git diff 0ebe4ef^1..0ebe4ef -- src`: `design_model/assignments.py` (+2, `CLAMP_PATH`, owner answer 1b) and `design_model/catalogue.py` (+4/−1, root-type query, owner "option 1" of 2026-12-13). S4-REC: no `src/` file. S4-VAR: one new kernel. `grep -rnE "vsi2l|npc3l|ttype3l" src/ --exclude-dir=kernels` → no line. The criterion text names neither S4-TOPO exception (PR-S4ST-003, question Q-2) |
| 4 | TC-04 and TC-08 on the NPC reference design through the public API, with the five result states | **PASS**, with a note | Through `POST /runs` on the FIXTURE NPC design: TC-04 PASS (margin 30 V), FAIL (ΔV_np,max 100 V: −30 V), UNKNOWN (no ΔV_np,max; no part); TC-08 PASS, FAIL (C_NP 1 mF), UNKNOWN (C_NP missing), ERROR (m > 1 → OUT_OF_MODEL_RANGE; SVPWM → MODEL_NOT_APPLICABLE). NOT_APPLICABLE cannot occur: neither rule has an applicability clause |
| 5 | Stage review ACCEPT incl. carried observations; WP4A IDs mapped or listed as not checkable | **FAIL in round 1** (outcome REJECT) | Carried observations: table below. WP4A IDs: AT-02, AT-06, AT-17, NT-04, NT-05, NT-09, NT-10, NT-11 **not checkable** (SR-3 a; their text is not in the repository). The only other WP4A IDs cited in the sources: AT-01 (F-intro) → `tests/contracts/test_s4fix_no_topology_strings.py` (passes; scans `src/` only, see PR-S4ST-013); AT-07 (F.1, states reference slots, never nets) → no test carries the ID, not on the S4 list |

## Per-task review (SR-1 a)

Each task's shared tests ran in the full suite (run 1, all pass). "Plants" are the rows of the planted-defect table.

| Task (PR) | Change set read | Own checks on merged code | Verdict |
|---|---|---|---|
| S4-QC (#39), DR-075 APPROVED | `allocations.py`, `runs.py`, 2 test files | Plants 11–13, 33; probe RC (an NPC 1.2.0 run: section A pins and ETag identical before and after); upgrade B, D (runs stored when runs still pinned packages re-run with equal hashes) | ACCEPT. Code matches DR-075 word for word (note text, no note in IN_REVIEW). PR-S4QC-008 (no test makes a SUPERSEDED revision) still open and tracked nowhere → PR-S4ST-006 |
| S4-LOUT (#41), DR-076 APPROVED | `selection.py` docstring, `topo.inverters` 2.14.0, builder, tests | Plant 32; upgrade A (1.12.0 design unchanged); RC-154 re-derived (below) | ACCEPT_WITH_OBSERVATIONS (PR-S4ST-009) |
| S4-LDR (#46), DR-084 PROPOSED | `knowledge/loader.py` two-pass projection, tests | Plants 14, 15; all 26 S4 packages published into a tenant that already held the S3 set (upgrade run 7) | ACCEPT. OI-155 still reads OPEN (PR-S4ST-005) |
| S4-TOPO (#49), DR-077 | `topo.cells` 1.5.0, `topo.inverters` 2.15.0, `topo.dclinks` 1.2.0, `params.core` 1.7.0, two core lines | Plants 16, 17, 29; F.14 counts; rectifier → `dcl/split:DC_2W` and `dcl/split:DC_3W` → NPC both bind (201), rectifier → NPC direct refused; index check on the NPC stage (`AC[A]` BINDING_EXISTS, `AC[D]`, `AC[U]` PATH_NOT_FOUND) | ACCEPT_WITH_OBSERVATIONS. Code matches DR-077 except item 4 ("One core line"; there are two, PR-S4ST-003) |
| S4-NP (#51), DR-078 | 3 kernels, `methods.npc` 1.0.0, `params.core` 1.8.0, `topo.inverters` 2.16.0 | Plant 19; P7: NP ripple by my own time integration (200 000 steps) equals the kernel to 1e-9 at pf 0.9, 1.0, 0.5, 0.1 (64.2063 V, 51.9037 V, 141.7247 V, 755.9832 V); TC-04 by hand 520 − 490 = 30 V; probes PB, RD/RE | ACCEPT_WITH_OBSERVATIONS (PR-S4ST-002, -010) |
| S4-NPCW (#53), DR-079 | 6 kernels, `methods.npc` 1.1.0, `params.core` 1.9.0, `topo.inverters` 2.17.0 | Plants 20, 21, 31, 41, 42; P7: device currents against closed forms at pf 1 (T1 avg 47.619 A = m·Î/4; T1 rms 89.177 A; T2 rms² = Î²/4; KCL T2 = T1 + Dc1); conduction paths and commutation pairs checked against the leg by hand; freeze → replay REPRODUCED → tampered `t_j_a_dc1` → `409 LOCKFILE_INTEGRITY_FAILURE`; selection of two IGBT candidates on the 12 NPC switch positions (`COMPLETED`, 1 Pareto, 1 rejected) | **REWORK** (PR-S4ST-001) |
| S4-REC (#55), DR-080 | `topo.rectifiers` 1.0.0, `methods.rectifier` 1.1.0, `params.core` 1.10.0 | Plant 27; freeze → replay REPRODUCED on the rectifier + DC-link design; index check with PHASE U, V, W | ACCEPT_WITH_OBSERVATIONS (scope note PR-S4ST-008) |
| S4-VAR (#57, #58), DR-081 | `topo.cells` 1.6.0, `topo.inverters` 2.18.0, `methods.npc` 1.2.0, `params.core` 1.11.0, 1 kernel | Plant 24; active-NPC nets and conduction paths of S5/S6 checked by hand against T2-A; T-type by hand (below) | ACCEPT |
| S4-BAT (#62), DR-082 | 3 kernels, `methods.battery`, `topo.storage`, `params.core` 1.12.0; CI sharding | Plants 22, 25, 28, 43; P7: ECM by my own explicit time stepping (0.05 s): 4046.90 s against the kernel's 4046.874 s, end current 206.975 A both; second case 2292.20 s against 2292.180 s; freeze → replay REPRODUCED → tampered `t_cut` → 409 | ACCEPT_WITH_OBSERVATIONS (PR-S4ST-002, -007) |
| S4-DCDC (#64), DR-083 ACCEPTED | 2 kernels, `methods.dcdc`, `topo.dcdc`, `params.core` 1.13.0 | Plants 23, 44; TV-G06-001 and the buck vector by hand (132.67 µH both) | ACCEPT_WITH_OBSERVATIONS (PR-S4ST-002, -008) |
| S4-FIX (#66), DR-086 | 10 `src/` files, `topo.inverters` 2.19.0, `params.core` 1.14.0, tests | Plants 1–10, 18, 30; T-type 1.1.0 with 1200 V parts on S1, S4 and 650 V parts on S2, S3: outer 960 − 850 = +110 V PASS, inner 520 − 490 = +30 V PASS; V_dc,hi 1000 V: outer −90 V, inner −70 V, both FAIL, 12 results stale before the new run; OI-152 sequence on the NPC design (TC-08 allocation deleted and saved again): run `current False, stale_constraint_results 1`, WORKING freeze `run_current False`, assessment UNKNOWN, P7 names TC-08; rule instance on an IN_REVIEW revision `409 REVISION_NOT_EDITABLE` | ACCEPT. Code matches DR-086 items 1–8 |
| OPS-CI (#42), OPS-CI-FAST (#47, DR-087), OPS-CI-TIMEOUT (#60, DR-088 ACCEPTED), OPS-OI196 (#68), OPS-CI-HIST (#69) | `ci.yml`, `change_scope.sh`, `run_tests.sh`, `tests/conftest.py`, `tests/db/conftest.py`, `_history.py`, nine change-set tests | Plants 25, 26; run 1 used `run_tests.sh 2` (parallel + serial parts, counts add up to the 3 serial tests DR-086 item 6 states) | ACCEPT_WITH_OBSERVATIONS (PR-S4ST-012; OI-195 re-carried) |

## Known bug types

Run 1 passes every shared test named in the briefs of S4-QC, S4-LOUT, S4-LDR, S4-TOPO, S4-NP and S4-FIX. The briefs of S4-NPCW, S4-REC, S4-VAR, S4-BAT and S4-DCDC have no "Known bug types — one shared test each" table (PR-S4ST-011); for those the bug type planted is the one their review file names.

| Task / KB | Shared test | Result on `main` | Planted defect of this type | Caught? |
|---|---|---|---|---|
| S4-QC KB-1 run writes section A | `test_s4qc_api.py::test_run_never_writes_section_a` | pass | 12 | yes |
| S4-QC KB-4 allocation stops pinning | `::test_allocation_and_submit_still_record_the_package` | pass | 13 | yes |
| S4-QC KB-5 note missing | `::test_run_findings_about_unrecorded_ranges` | pass | 11 | yes |
| S4-LOUT KB-2 terminal not in one net | `test_s4lout_api.py::test_every_inductor_terminal_is_in_exactly_one_net` | pass | 32 | yes |
| S4-LDR KB-6 raw error instead of a typed refusal | `test_s4ldr_loader.py::test_a_missing_terminal_is_refused_with_a_path_never_a_type_error` | pass | 14, 15 | yes |
| S4-TOPO KB-5 prohibited state / hazard | `test_s4topo_packages.py` hazard test | pass | 29 | yes (contract test; the API switching test alone does not see it) |
| S4-TOPO clamp assignment | `test_s4topo_api.py::test_a_diode_can_be_assigned_to_a_clamp_position` | pass | 17 | yes |
| S4-NP KB-7 / KB-5 kernel | `test_s4np_vectors.py`, `test_s4np_packages.py` | pass | 19 | yes |
| S4-NPCW half-bus switching voltage, device paths | `test_s4npcw_vectors.py`, `test_s4npcw_packages.py` | pass | 20, 21 | yes |
| S4-NPCW which DC voltage the methods read | none | — | 42 | **no** (PR-S4ST-001) |
| S4-REC rule direction | `test_s4rec_api.py` | pass | 27 | yes |
| S4-VAR T-type outer voltage | `test_s4var_packages.py`, `test_s4fix_packages.py` | pass | 24 | yes |
| S4-BAT rule direction, integration | `test_s4bat_api.py`, `test_s4bat_packages.py` | pass | 22, 28 | yes |
| S4-BAT k-factor bound to the wrong definition | none | — | 43 | **no** (PR-S4ST-007) |
| S4-DCDC duty, buck input/output swapped | `test_s4dcdc_packages.py`, `test_s4dcdc_api.py` | pass | 23, 44 | yes |
| S4-FIX KB-1 prefix match | `test_s4fix_api.py::test_kb1_…` | pass | 4, 6 | yes |
| S4-FIX KB-2 filter ignored | `::test_kb1_…`, `::test_kb2_…` | pass | 5 | yes |
| S4-FIX KB-3 stale run current / accepted by freeze | `::test_kb3_…` | pass | 1, 2, 3, 30 | yes |
| S4-FIX KB-4 index domain | `::test_kb4_…` | pass | 7, 8 | yes |
| S4-FIX KB-5 isolation in another order | `test_knowledge.py` r03/r04/r06 under `-n 2` (run 1) | pass | not planted | — |
| S4-FIX KB-6 `a_cu` of another binding / context | `::test_kb6_…` | pass | 9, 10 | yes |

## Probes (P1…P8) at the seams between tasks

| Probe | What was tried (through the HTTP API unless said) | Real output | Defect? |
|---|---|---|---|
| P1 | NPC 1.2.0 with losses, `f_sw` not entered | `INCOMPLETE`; SWITCHING_LOSS, CONDUCTION_LOSS, DEVICE_LOSS_TOTALS, JUNCTION_TEMPERATURE `UNKNOWN_INPUT`; the three T_j rules UNKNOWN | no |
| P1 | NPC without ΔV_np,max; without C_NP; without parts | TC-04 / clamp UNKNOWN; TC-08 UNKNOWN (`NP_BALANCE UNKNOWN_INPUT`); verdict INCOMPLETE each time | no |
| P2 | Every S4 kernel, each input in turn set to None, NaN, ±inf, −1, 0, 1e308, 1e-320, a bool, a string, a list (780 calls) | 769 give the stated status; 11 do not: `np.balance_3l` and `dc.min_voltage_3l` return `inf` with status OK; `bat.cp_discharge_ecm` `ZeroDivisionError`; `dcdc.boost_ccm` `OverflowError`; `ripple.dc_current_3l` `ValueError: -inf + inf in fsum` | **yes**, PR-S4ST-002 |
| P2 | The same through the API: C_NP = 1e-320 F on the NPC; R_int = 1e-320 Ω on the battery; P = 1e308 W on the boost — all accepted at entry | `POST /runs` raises `CanonicalJsonError: NaN and infinity are not allowed in canonical JSON`, `ZeroDivisionError`, `OverflowError` out of the route (HTTP 500) | **yes**, PR-S4ST-002 |
| P3 | NPC with losses: C_NP changed after the run, then changed back | stale: NP_BALANCE and TC-08 only (`stale_outputs 1, stale_constraint_results 1`); back → `current True` | no |
| P3 | NPC with losses: V_dc,hi 800 → 900 V after the run | stale: TC-04 and `npc.tc04_clamp` only; new run: **no method output changes**, `p_sw_t_a_s1` 64.473 W both times | **yes**, PR-S4ST-001 |
| P3 | NPC, ΔV_np,max 100 V entered, 40 V requirement allocated to TC-08; the allocation deleted | old run `current False`, 19 stale results; new run TC-04 FAIL −30 V (the entered 100 V applies again), INFEASIBLE | no |
| P4 | Freeze, replay, tamper on NPC 1.2.0 with losses; battery with ECM; rectifier with DC link | REPRODUCED each; tampered output → `409 LOCKFILE_INTEGRITY_FAILURE`. No test in the repository freezes or replays a design on any topology added in S4 (PR-S4ST-011) | no (test gap) |
| P5 | Validation run 7 | above | no |
| P6 | Index outside the domain on NPC, active NPC, T-type 1.1.0, rectifier (U, V, W); rule instance in review | `PATH_NOT_FOUND`; valid index `BINDING_EXISTS` as before; `REVISION_NOT_EDITABLE` | no |
| P7 | NP ripple, NPC device currents, battery ECM, boost and buck inductance, T-type and NPC TC-04 by hand or by an independent script | agree (per-task table) | no |
| P7 | RC-154 (PR-S4LOUT-004): bridge phase voltage with L = 300 µH at 146.4 A, pf 0.95 | 244.26 V against 239.60 V (+1.9 %); m 0.9036 → 0.9212 | as recorded; Q-4 |
| P8 | Selection (S3-SEL) on the NPC switch positions with the T_j rules and TC-04 as criteria | 1200 V part: loss 1271.1 W, T_j margin 94.96 K, Pareto; 650 V part rejected (`MISSING_COMPONENT_DATA`) | no |
| P8 | Parallel package versions merged: `params.core` 1.7.0 … 1.14.0 each only add definitions (0 removed, 0 changed); no topology revision published twice | as expected | no |

## Planted defects (37, each alone in a copy of `56df0fe`)

Plants 1–33 are one changed line in a `git archive` copy, run against the named tests with `PYTHONPATH` on the copy. Plants 41–44 change one line of a package builder and regenerate its files, so the byte-identity test cannot be what catches them.

| # | Defect planted | Tests run | Result | First failing test |
|---|---|---|---|---|
| 1 | `impact.py`: a run with a stale result stays current | `test_s4fix_api.py -k kb3` | KILLED | `test_kb3_a_run_with_a_stale_result_is_not_current_…` |
| 2 | `runs.latest_run`: staleness never asked | same | KILLED | same |
| 3 | `runs.stale_list`: stale results listed only when something else changed | same | KILLED | same |
| 4 | `revision_port.py`: slot name matched as a prefix | `test_s4fix_api.py -k "kb1 or kb2 or ttype or npc_and_2l"` | KILLED | `test_kb1_a_slot_filter_selects_the_named_slot_…` |
| 5 | `rule_instances.py`: slot filter ignored | same | KILLED (9 tests) | same |
| 6 | `rule_instances.py`: unmatched slot not refused | same | KILLED | same |
| 7 | `structure.py`: index value not checked | `-k kb4` | KILLED | `test_kb4_an_index_outside_the_domain_…[1.12.0]` |
| 8 | `structure.py`: domain of the farthest ancestor, not the stage | `-k kb4` | KILLED | `test_kb4_a_value_of_another_stage_domain_is_refused` |
| 9 | `selection.py`: `a_cu` from any binding | `test_s4fix_api.py test_s3sel_api.py test_s4lout_api.py -k "kb6 or winding or selection"` | KILLED | `test_kb6_the_winding_check_takes_a_cu_…` |
| 10 | `selection.py`: `a_cu` from any context | same | KILLED | same |
| 11 | `runs.py`: no note for an unrecorded range | `test_s4qc_api.py` | KILLED | `test_run_findings_about_unrecorded_ranges` |
| 12 | `runs.py`: a DRAFT run pins packages again | same | KILLED (5 tests) | `test_run_never_writes_section_a` |
| 13 | `allocations.adopt_definitions`: pins only what is already pinned | `test_s4qc_api.py test_s4fix_api.py` (3 selected groups) | KILLED | `test_allocation_and_submit_still_record_the_package` |
| 14 | `loader.py`: missing terminal row not refused | `test_s4ldr_loader.py` | KILLED | `test_a_missing_terminal_is_refused_with_a_path_never_a_type_error` |
| 15 | `loader.py`: problem path names the next type | same | KILLED | same |
| 16 | `catalogue.py`: slot children excluded by row, not by key | `test_ui01b_api.py test_s4topo_api.py` | KILLED | `test_topology_list_from_the_loaded_packages_only` |
| 17 | `assignments.py`: `CLAMP_PATH` takes an IGBT, not a diode | `test_s4topo_api.py test_s4np_api.py` | KILLED | `test_a_diode_can_be_assigned_to_a_clamp_position` |
| 18 | `topo.inverters@2.19.0`: inner rule on S2, S4 | `test_s4fix_api.py -k ttype` | KILLED | `test_ttype_tc04_gives_the_outer_and_the_inner_positions_…` |
| 19 | `np_balance_3l` kernel: sign of one K(φ) term | `test_s4np_vectors.py test_s4np_packages.py` | KILLED (12) | `test_the_kernel_matches_the_script_closely` |
| 20 | `loss_switching_npc3l` kernel: full bus instead of half | `test_s4npcw_vectors.py test_s4npcw_packages.py` | KILLED (11) | `test_the_builder_reproduces_the_committed_files` |
| 21 | `wave_npc3l` kernel: T2 carries only d | same | KILLED (10) | same |
| 22 | `bat_cp_discharge_ecm` kernel: Simpson weights swapped | `test_s4bat_packages.py` | KILLED (6) | same |
| 23 | `dcdc_boost_ccm` kernel: D = V_in/V_out | `test_s4dcdc_packages.py` | KILLED (5) | same |
| 24 | `stress_blocking_ttype` kernel: outer blocks half the bus | `test_s4var_packages.py test_s4fix_packages.py` | KILLED (6) | same |
| 25 | `tests/conftest.py`: shard k of n keeps every (n+1)-th file | `test_ops_ci_shard.py` | KILLED | `test_the_shards_split_the_files_round_robin_without_overlap` |
| 26 | `run_tests.sh`: serial part's exit code ignored | `test_ops_ci_fast.py test_ops_ci_timeout.py test_ops_ci_shard.py` | KILLED | `test_run_tests_fails_when_either_part_fails[serial]` |
| 27 | `topo.rectifiers@1.0.0`: `rec.tc01_dc_out` LE | `test_s4rec_api.py` | KILLED (4) | `test_g02_through_the_rectifier_stage_…` |
| 28 | `topo.storage@1.0.0`: autonomy rule LE | `test_s4bat_api.py` | KILLED (3) | `test_the_tv_g05_001_battery_meets_one_hour_exactly` |
| 29 | `topo.cells@1.5.0`: hazard of one PROHIBITED NPC state | `test_s4topo_api.py`, then the S4 contract tests | SURVIVED the API test (10 passed); KILLED by `test_s4topo_packages.py` (5) | `test_the_builder_reproduces_the_committed_files` |
| 30 | `revision/service.py`: a stale latest run gives its verdict to the freeze | `-k kb3` | KILLED | `test_kb3_…` |
| 31 | `topo.inverters@2.17.0`: TC-05 of NPC 1.2.0 reads V_dc,hi | `test_s4np_api.py test_s4npcw_api.py`, then contract tests | SURVIVED the API tests (16 passed); KILLED by `test_s4npcw_packages.py` (3) | same |
| 32 | `topo.inverters@2.14.0`: `l_out.B[p]` net member → `l_out.A[p]` | `test_s4lout_api.py -x` | KILLED | `test_every_inductor_terminal_is_in_exactly_one_net` |
| 33 | `allocations._unrecorded`: `and not is_pinned` removed | `test_s4qc_api.py` | SURVIVED — **equivalent**: `_target` returns `adopt` true only when the newest version's package is not pinned (the pinned highest version is the one in use), so the term cannot change the result | — |
| 41 | builder: NPC methods bind S1's inputs to slot S4 (regenerated) | `test_s4npcw_packages.py test_s4npcw_vectors.py test_s4npcw_api.py` | KILLED | `test_the_npc_loss_and_thermal_chain_runs_…` |
| 42 | builder: every NPC loss method reads `v_dc_hi` instead of `v_dc_lo` (regenerated) | same | **SURVIVED** (`75 passed, 1 skipped`) | — (PR-S4ST-001) |
| 43 | builder: battery input `k_temp` bound to the definition `bat.string.k_age` (regenerated) | `test_s4bat_packages.py test_s4bat_api.py` | **SURVIVED** (`32 passed, 1 skipped`) | — (PR-S4ST-007) |
| 44 | builder: buck `v_in` / `v_out` definitions swapped (regenerated) | `test_s4dcdc_packages.py test_s4dcdc_api.py` | KILLED | `test_the_buck_gives_its_fixture_vector_through_a_run` |

Totals: 37 planted; 34 KILLED (two of them only by the contract tests), 2 SURVIVED, 1 equivalent.

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| S4-FIX RESULT: the PR-S4QC-006 sequence gives `current false` and a WORKING freeze with `run_current false` | Re-run on a different design (NPC, TC-08 allocation): `current False`, freeze `run_current False`, P7 names the stale rule | yes |
| S4-FIX DECISIONS S4FIX-N-01 / test docstring: T-type outer 850 V, inner 490 V with k_v 0.8 | By hand and through a run with mixed parts: +110 V / +30 V; at 1000 V −90 V / −70 V | yes |
| S4-NP: kernel equals the independent worksheet at nine points | My own integration (not the worksheet) at four power factors, agreement 1e-9 | yes |
| S4-LOUT review PR-S4LOUT-004: +2.0 %, m 0.904 → 0.921 | +1.9 %, 0.9036 → 0.9212 | yes |

## DRs and register rows

| Row | Status on `main` | Code matches? | Reason not to approve? |
|---|---|---|---|
| DR-075 (S4-QC) | APPROVED (owner 2026-12-10) | yes | — |
| DR-076 (S4-LOUT) | APPROVED (owner 2026-12-11) | yes; RC-154 "retained" as approved | see Q-4 |
| DR-077 (S4-TOPO) | PROPOSED | yes, except item 4 "One core line": two core changes were made, both with an owner answer | no; correct item 4 and record the "option 1" answer in `tasks/S4-TOPO/DECISIONS.md` (PR-S4ST-003) |
| DR-078 (S4-NP) | PROPOSED | yes | no |
| DR-079 (S4-NPCW) | PROPOSED | yes (item 2 "switching loss at V_dc/2", V_dc = V_dc,lo per S4NPCW-N-01) | **yes**: PR-S4ST-001. Approve after Q-1 |
| DR-080 (S4-REC) | PROPOSED | yes | no (open issues OI-172…175 need a gate, Q-3) |
| DR-081 (S4-VAR) | PROPOSED | yes | no |
| DR-082 (S4-BAT) | PROPOSED | yes | no |
| DR-083 (S4-DCDC) | ACCEPTED (owner 2026-12-14) | yes | no |
| DR-084 (S4-LDR) | PROPOSED; not on the list decided at this review | yes | no; status text still says "built on task/S4-LDR"; OI-155 still OPEN (PR-S4ST-005) |
| DR-086 (S4-FIX) | PROPOSED | yes, items 1–8 | no; last line says "OI-196 … unused" although OI-196 exists (PR-S4ST-005) |
| DR-087 (OPS-CI-FAST) | PROPOSED; not on the list | yes; CI now runs three shards, which the DR and `tasks/README.md` do not say (PR-S4ST-012) | no |
| DR-088 (OPS-CI-TIMEOUT) | ACCEPTED | yes | no |
| RC-154 | PROPOSED / retained, APPROVED by the owner 2026-12-11 "S4 stage review to see it" | — | Q-4 |
| RC-194 | EXTENSION / adapted, PROPOSED | yes | no |
| OI-152, OI-153, OI-156, OI-178, OI-202 | CLOSED — PROPOSED | yes (plants 1–8, 30; R11 equivalence accepted by the owner) | no |
| OI-196 | "FIXED … PROPOSED closed, owner to approve at merge" (PR #68 is merged) | yes (`--no-merges` in nine tests; they pass here on full history) | close it |

## Carried observations

| Item | Result |
|---|---|
| PR-S4LOUT-004 / RC-154 | Numbers reproduce. Not resolved by code; owner question Q-4 |
| PR-S4LOUT-005, -006 | Closed (briefs use UNKNOWN_INPUT; OI-202 closed, run 1 passes under xdist) |
| OI-152, OI-153, OI-156 | Closed as the plan says (S4-FIX) |
| OI-155 | Fixed by S4-LDR; row still OPEN (PR-S4ST-005) |
| OI-154 | Stays open as the plan says; its gate still reads "S4" (Q-3) |
| OI-194 | Re-carried as the owner answered (no caller today) |
| OI-195 | Re-carried. Of its parts: PR-OPS-OI196-002 is closed for CI (`_history.skip_without_history` fails under `PEEP_REQUIRE_HISTORY=1`); PR-OPS-OI196-004 and PR-OPS-CI-HIST-008, -009, -011, -012 are as their reviews describe; the six order-dependent DB tests were not re-run in the other order by me |
| PR-S3ST-011, -013 (a), -014; PR-S4QC-008 | Still open and in no register row or handoff (PR-S4ST-006). PR-S3ST-012 needs nothing. PR-S3ST-013 (b) is closed by the OI-101 rewording; PR-S4QC-009 is moot (OI-153 closed) |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S4ST-001 | MAJOR | `tools/packages/build_s4npcw_packages.py:153` (`_in("v_dc", "port.dc_bus.v_dc_lo", …)`, used by all six NPC methods); `kernels/loss_switching_npc3l_v1_0_0.py:220` (`scale = (0.5 * v_dc / V_ref) ** k_v`); `docs/adr/DR-079.md` item 2; `tasks/S4-NPCW/DECISIONS.md` S4NPCW-N-01 | **NPC switching and recovery losses, and so the junction temperatures and the three HARD T_j rules, are computed with the lowest DC voltage of the operating point and never see the highest.** Switching energy grows with the commutated voltage, so the highest DC voltage is the worst case; V_dc,lo is the worst case only for the modulation index and the NP ripple (the reason given in S4NP-N-03, which S4NPCW-N-01 copies). TC-04 on the same design does read V_dc,hi. The owner approved N-01 without this consequence being stated. No test fixes which DC voltage the methods read | Probe P3: V_dc,lo 700 V, V_dc,hi 800 V → sum of switching losses 516.39 W, max T_j 70.04 °C, FEASIBLE; V_dc,hi 1000 V → identical outputs (`p_sw_t_a_s1` 64.473 W both); the same design at V_dc 800 V on both ends → 593.57 W (+14.9 %), max T_j 71.04 °C. Plant 42 (all NPC methods read `v_dc_hi`) survives 75 tests | New method versions (the kernels are frozen): the commutation voltage from `port.dc_bus.v_dc_hi`, the modulation index and currents as today (or both ends evaluated and the larger loss kept); a new `inv.npc3l/diode_clamped` revision binding them; DR-079 item 2 and the method assumptions say which voltage is used for what; an API test with V_dc,hi ≠ V_dc,lo whose expected loss is worked out by hand; plant 42 then KILLED. Or the owner decides Q-1 (b) | — | NEW |
| PR-S4ST-002 | MINOR | `kernels/np_balance_3l_v1_0_0.py:90`, `dc_min_voltage_3l_v1_0_0.py:66` (no finite check of the result); `bat_cp_discharge_ecm_v1_0_0.py:49`; `dcdc_boost_ccm_v1_0_0.py:47`; `ripple_dc_current_3l_v1_0_0.py:95-96`; the run engine has no guard around a kernel call | Very small or very large finite inputs, which entry accepts, make `POST /revisions/{id}/runs` fail with an unhandled exception (HTTP 500) instead of a status: a kernel returns `inf` with status OK, or raises | Probe P2: C_NP 1e-320 F → `CanonicalJsonError`; battery R_int 1e-320 Ω → `ZeroDivisionError`; boost P 1e308 W → `OverflowError` | One guard in the run engine: a kernel exception or a non-finite output becomes `INVALID_INPUT` for that context with a note (covers every present and future kernel), with a negative test per case; or new kernel versions with the finite check the battery and DC-DC kernels already apply to their results. Q-6 | — | NEW |
| PR-S4ST-003 | MINOR | `tasks/S4-entry/S4_PLAN.md` §6 criterion 3; `docs/adr/DR-077.md:21`; `tasks/S4-TOPO/DECISIONS.md`; `src/peep/design_model/assignments.py:39`; `catalogue.py:161` | Criterion 3 says S4-TOPO touches no file under `src/`; it touched two, each with an owner answer. DR-077 item 4 says "One core line"; the second (the root-type query, owner "option 1" of 2026-12-13 23:49 IST) is recorded only in `RESULT_r1.md` and a test comment, not in `DECISIONS.md` or the DR. The underlying limit stays: the table of component roles is core code, so a topology with a new role cannot take a part without a core edit (OI-172 rectifier diodes, OI-184 battery, OI-187 DC inductor) | `git diff 0ebe4ef^1..0ebe4ef -- src` | Records: name both exceptions in criterion 3 and DR-077, add the "option 1" row to `tasks/S4-TOPO/DECISIONS.md`; one open issue "component roles as package data" joining OI-172, OI-184, OI-187. Q-2 | — | NEW |
| PR-S4ST-004 | MINOR | S_roadmap §S4 scope ("G-02, G-05, G-06 complete"); OI-186, OI-168, OI-172…175, OI-177, OI-179, OI-180, OI-182…187, OI-157, OI-158, OI-167, OI-154 | Eighteen open issues carry the closure gate "S4 exit" (OI-154: "S4") and are OPEN, among them parts of the S4 scope that were not built: `dcdc.dab_phase_shift` (G-06, OI-186), `rec.afe_boost` bound to no topology, TC-06 not instantiable (OI-168), rectifier diodes take no part (OI-172). None is hidden; each needs a new gate in writing before S4 can exit | register rows printed from `register_data.py` | Owner re-gates each row (Q-3); the stage planner places them in S5 or later | — | NEW |
| PR-S4ST-005 | MINOR | `docs/architecture/registers/register_data.py` OI-155 (l. 332), OI-196; `docs/adr/DR-077.md`, `DR-078.md`, `DR-084.md`, `DR-087.md` status lines; `DR-086.md:63` | Status words behind the facts: OI-155 "OPEN … closure PROPOSED" although S4-LDR is merged and plant-tested; OI-196 "owner to approve at merge" after the merge; DR-077, DR-078, DR-084, DR-087 still say their N-xx rows are "on the end-of-task card" although the owner answered them (2026-12-13 / -14); DR-086 says OI-196 is unused | rows and files as quoted | Records-only correction together with the owner's decisions on Q-5 | — | NEW |
| PR-S4ST-006 | MINOR | `tasks/S3/REVIEW_claude_S3ST_r2.md` PR-S3ST-011, -013, -014; `tasks/S4-QC/REVIEW_claude_S4QC_r2.md` PR-S4QC-008; `migrations/sql/0025_s3st_approval_time.sql:5` | Four carried findings are in no register row, plan or handoff (`grep` finds them only in the review files): the core search still screens `l_out` on the entered winding (011, MINOR); no test of the REPRODUCED_WITHIN_TOLERANCE note (014); no test makes a SUPERSEDED revision (S4QC-008). 013 (a) got worse: the migration comment names "register OI-155", which now exists and is a different issue (the loader order); the right row is OI-151 | grep outputs; file line | One register row (or a line in OI-195) carrying 011, 014 and S4QC-008 to the test-maintenance task; OI-151 says that migration 0025's comment means it. Q-7 | PR-S3ST-011, -013, -014; PR-S4QC-008 | STILL_OPEN |
| PR-S4ST-007 | MINOR | `tools/packages/build_s4bat_packages.py:123`; `tests/db/test_s4bat_api.py`, `tests/contracts/test_s4bat_packages.py` | No test tells the battery k factors apart: every test enters 1.0 for `k_temp` and `k_age`, so a method input bound to the wrong definition passes | Plant 43 survives (`32 passed, 1 skipped`) | One API test with three different k values (for example 0.9, 0.8, 0.95) and the hand-worked autonomy; the same pattern for any method whose inputs enter as a product | — | NEW |
| PR-S4ST-008 | OBSERVATION | `docs/architecture/src/G_methods.md` G-05 item 4; `kernels/bat_energy_nominal_v1_0_0.py` | G-05 says the k factors default to "not applied (1.0)"; built as required inputs (owner answer S4-BAT Q5 a). A departure from the source text decided by the owner; no reconciliation row records it | texts as quoted | Add an RC row | — | NEW |
| PR-S4ST-009 | OBSERVATION | RC-154; DR-076 item 4 | The output-inductor drop is in no method: at the reference point the bridge voltage is 1.9 % above the AC terminal voltage, so the modulation index and V_dc,min are 1.9 % low unless the entered headroom covers it; the effect grows with L | P7 above | Q-4 | PR-S4LOUT-004 | STILL_OPEN |
| PR-S4ST-010 | OBSERVATION | `tests/db/test_s4np_api.py:47, 139, 146, 149`; `tests/db/test_s4npcw_api.py:125` | Comments state 470 V, 50 V and 490 V where the code computes 490 V, 30 V and 470 V; the test `test_outer_switches_lose_more_in_conduction_than_inner_ones…` asserts the opposite of its name (S1 < S2, which is right) | lines as cited | Correct when the files are next touched | — | NEW |
| PR-S4ST-011 | OBSERVATION | briefs of S4-NPCW, S4-REC, S4-VAR, S4-BAT, S4-DCDC; `RESULT_r1.md` of S4-TOPO … S4-DCDC; `tests/db/test_s4*.py` | Process, by owner answers per task: seven tasks were reviewed in the builder's chat, five briefs have no known-bug-type table, the full suite ran in CI only, and no review of those seven has a planted-defect table. This review found one MAJOR and two surviving plants in exactly those tasks. Also: no test freezes or replays a design on a topology added in S4 (my probes pass) | review headers; probe P4 | For S5: independent task review and the brief template for every task that adds methods; one freeze-replay-tamper test per new topology family | — | NEW |
| PR-S4ST-012 | OBSERVATION | `tasks/README.md` §"Running tests"; `CLAUDE.md`; `.github/workflows/ci.yml` | CI runs the suite on three shards (`PEEP_SHARD`); README and DR-087 still describe one `run_tests.sh auto` job | files | One sentence in README | — | NEW |
| PR-S4ST-013 | OBSERVATION | `tests/contracts/test_s4fix_no_topology_strings.py` | The AT-01 test scans `src/` only; AT-01's words are "outside package files and tests". `ui/src` product code is clean today (`grep` finds the strings only in `*.test.tsx` and `e2e`) | grep | Add `ui/src` (non-test files) to the scan | — | NEW |

## Acceptance-criteria check

The five stage exit criteria are in the table above: 2 and 4 MET; 1 and 3 NOT_MET as written (owner answers explain both; Q-2, PR-S4ST-001); 5 NOT_MET in round 1.

## Validation-claims check

No task claims simulation or physical validation it does not have. The NP-balance method says "intended to follow" Pou et al. and is checked by an independent script only; that wording is right and should stay until the paper text or a simulation is compared (Part L). FIXTURE labels are on every new package; the buck equations are labelled FIXTURE, not Rev 3.0.

## Items the reviewer could not verify

- WP4A AT-02, AT-06, AT-17, NT-04, NT-05, NT-09, NT-10, NT-11 (text not in the repository; SR-3 a).
- The GD-01 spike tests (267 skipped: optional extra not installed here; CI installs it).
- `ci / ui` and `ci / stack` (no Node or Docker run here); CI on GitHub itself.
- The np.balance closed form against the cited paper (no paper text in the repository).
- The six order-dependent tests of OI-195 in the failing order.

## Decisions the reviewer believes need the owner

**Q-1. Which DC voltage should the NPC loss calculation use? (PR-S4ST-001)** Today the switching losses of the NPC use the lowest DC voltage you enter for an operating point; the highest one is ignored, so losses and junction temperatures come out too low when the DC voltage has a range (15 % on the test design).
- (a) *Recommended.* Use the highest DC voltage for the switching energy and keep the lowest for the modulation index; new method versions and a new NPC topology version (packages only), before S4 exits. Impact: one small task; T_j results rise slightly; S4 exit waits for it.
- (b) Exit S4 now, record it as an open issue with a note on every NPC run, fix at the start of S5. Impact: S4 closes today with a known optimistic T_j on NPC designs.
- (c) Keep as built. Impact: the T_j rule can pass a design that runs hotter at high DC voltage.

**Q-2. "New topologies without core change" — accept the two exceptions? (PR-S4ST-003)** The NPC needed two small core changes (clamp diodes accepted as parts; the list of system roots), both approved by you at the time. The exit criterion says "none".
- (a) *Recommended.* Accept S4 with these two named exceptions and open one issue: the list of part roles moves into packages in a later stage. Impact: none now; later topologies with new roles (rectifier diodes, battery, DC inductor) still need a core line until then.
- (b) Move the role list into packages before S4 exits. Impact: a core task and a migration; S4 exit later.

**Q-3. Eighteen open issues say "decide at S4 exit" (PR-S4ST-004).** They include work the roadmap listed for S4 that was not built (dual-active-bridge method, an AFE topology, the leg-completeness rule TC-06, parts on rectifier diodes).
- (a) *Recommended.* Move all eighteen to S5 planning; the stage planner proposes a stage for each on one card. Impact: S4 exits with G-06 not complete, in writing.
- (b) Pick the ones you want before S4 exits. Impact: more S4 tasks.

**Q-4. Voltage drop across the output inductor (RC-154).** The modulation index and the minimum DC voltage ignore it: 1.9 % on the reference design, more with a larger inductor.
- (a) *Recommended.* Keep S4 as built and open an issue: a new method version adds the drop as its own declared term in S5. Impact: until then the entered headroom has to cover it.
- (b) Build it before S4 exits. (c) Leave it to the headroom for good, and say so in the method's assumptions.

**Q-5. Approvals.** I see no reason against approving DR-077, DR-078, DR-080, DR-081, DR-082 and DR-086 as built (with the record corrections of PR-S4ST-003 and -005). DR-079 after Q-1. DR-084 (loader) and DR-087 (faster CI) are still "proposed" and were not on this review's list: (a) *recommended* approve them with the others; (b) leave them proposed.

**Q-6. Runs that crash on absurd input values (PR-S4ST-002).** (a) *Recommended:* one guard in the run engine, at S5 entry (one core change, covers all methods). (b) New versions of the five method files. (c) Accept: such values are not realistic.

**Q-7. Four older review findings are tracked nowhere (PR-S4ST-006).** (a) *Recommended:* add them to the test-maintenance task that already holds OI-195. (b) Drop them.
