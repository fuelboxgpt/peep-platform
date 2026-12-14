# Review — S4-FIX — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061, DR-074); 2026-12-15 |
| Reviewed branch / commit | `task/S4-FIX` at `936dd75` (final code commit `711ce10`), base `main` `63d0751`; reviewed in a fresh worktree `/tmp/rev-S4FIX` (`PYTHONPATH` set to the copy), PostgreSQL 16 on `/tmp/pg` port 5544 |
| Inputs read | **Change set**: `git diff --stat main...task/S4-FIX`, `git diff main...task/S4-FIX`, per-commit file lists (`git diff-tree`) of all 8 commits. **Changed files in full or in their changed regions**: `src/peep/analysis/{rule_instances,impact,runs,allocations}.py`, `src/peep/components/selection.py`, `src/peep/design_model/{revision_port,structure,catalogue}.py`, `src/peep/revision/service.py`, `src/peep/shared/ids.py`, `tests/db/test_s4fix_api.py`, `tests/db/test_knowledge.py`, `tests/db/conftest.py`, `tests/db/api_support.py`, `tests/contracts/test_s4fix_packages.py`, `tests/contracts/test_s4fix_no_topology_strings.py`, `tests/contracts/test_ops_ci_fast.py`, `tests/contracts/test_shipped_packages.py`, `tools/packages/build_s4fix_packages.py`, `docs/adr/DR-086.md`, register rows (OI-152/153/156/178/194/195/202, RC-194, DR-086) in `register_data.py`, `T_governance.md`/`Y_appendix_A.md` diffs, `S4_PLAN.md` §6 diff, `tools/dashboard/status.py` diff, `tasks/S4-{NPCW,REC,VAR}/DECISIONS.md` diffs. **Touched files** (reason): `revision/service.py` lines 355–520 (caller of `runs.latest_run` / `stale_list`: `_freeze_assessment`, `_evaluate_and_store`, `_p7`, `_p8`); `components/selection.py` 625–860 (caller of `latest_run` and `snapshot`; caller of `winding_check`); `api/routes/runs.py` (reads `RunStaleness.current`); `api/models.py` 761–767 (`RunStalenessOut.current` text, S4FIX-N-05); `analysis/impact.py` `compute`, `preview`, `totals`, `_expand` (callers/readers of the changed `current`); `analysis/allocations.py` `create`, `_definitions`, `_target`, `adopt_definitions` (R11 / S4FIX-N-03); `analysis/evaluator/values.py::_select` (S4FIX-N-04); `design_model/structure.py` 420–560 (where `index_domains` is stored, read by the new check); `design_model/validation.py` (domain lookup by key); `knowledge/loader.py` `semantic_errors`, `publish_package` (whether a definition's unit is fixed across versions); `docs/architecture/registers/build_registers.py` line 15 (OI column order); test helpers `tests/db/test_s4var_api.py`, `test_s4topo_api.py`, `test_s3plan_api.py::_or_design`, `test_s2rel_api.py::freeze`, `test_s2runb_api.py`, `test_s4np_api.py::npc` (used by my probes); `packages/fixtures/HASHES.json` and every `packages/fixtures/*` of `main` (byte comparison). **Brief and sources**: `tasks/S4-FIX/{TASK_BRIEF,DECISIONS,PREBUILD}.md`, `CLAUDE.md`, `tasks/README.md`, `tasks/templates/REVIEW_TEMPLATE.md`. `tasks/S4-FIX/RESULT_r1.md` read only after my runs and probes below were written down. Nothing else. |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** (EWO §8.3; on the caller's scale also ACCEPT_WITH_OBSERVATIONS). No CRITICAL or MAJOR finding; one MINOR (PR-S4FIX-001, wording of the R11 equivalence claim, tied to owner row S4FIX-N-03) and observations. AC-7 "full suite" not re-run by me (instruction); see "Items the reviewer could not verify". |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | Full suite: **not re-run** (instruction: the author ran it, 30 min). Instead: (a) `pytest -q tests/contracts tests/golden`; (b) `pytest -q -n 2 tests/db/test_s4fix_api.py tests/db/test_knowledge.py`; (c) `pytest -m "not serial" -q -n 2` over the DB files of the changed modules: `test_s2runa_api, test_s2runb_api, test_s2rel_api, test_s3imp_api, test_s3plan_api, test_s3sel_api, test_s3int_api, test_s4topo_api, test_s4var_api, test_s4qc_api, test_s4lout_api, test_structure, test_revision, test_s4np_api, test_s4npcw_api, test_wp4a_change_sheet` (background, log `/tmp/rev-S4FIX-db.log`) | (a) `822 passed in 40.15s`; (b) `107 passed in 59.85s`; (c) `335 passed in 859.41s (0:14:19)`, `EXIT 0` |
| 1b | KB-5 order: `pytest -m "not serial" tests/db/test_ui01b_api.py tests/db/test_knowledge.py` (one session, in that order) and the same with `-n 2` | `96 passed in 133.80s (0:02:13)`; `-n 2`: `96 passed in 124.21s (0:02:04)` |
| 1c | `pytest tests/db -m serial --collect-only -q` | exactly `test_hardening.py::test_001_app_role_without_set_role_has_no_access`, `::test_001_app_role_can_switch_to_a_module_role`, `::test_019_migration_refuses_unsafe_existing_roles` |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` (rc 0) |
| 4 | register IDs: duplicates (every list in `register_data.py`, first column) | `ADR 87 dups: []`, `OPEN 136 dups: []`, `RECON 117 dups: []`, `ASSUMPTIONS 14`, `INTERFACES 25`, `MODEL_VAL 13`, `MODULES 19`, `QUALITY 7`, `RISKS 17`, `RTM 22`, `VERIF 12` — all `dups: []` |
| 5 | `alembic heads` | `0025 (head)` — one head; `git diff --stat main...task/S4-FIX -- migrations contracts` is empty |
| 6 | Exit criterion 3: `grep -rE "vsi2l\|npc3l\|ttype3l" src/ --exclude-dir=kernels` | no output |
| 7 | NFR-010, packages commit `2875648`: `git diff-tree --name-status -r 2875648` | `A packages/fixtures/params.core@1.14.0.json`, `A packages/fixtures/topo.inverters@2.19.0.json`, `A tests/contracts/test_s4fix_packages.py`, `M tests/contracts/test_shipped_packages.py`, `M tests/db/api_support.py`, `A tools/packages/build_s4fix_packages.py` — **no `src/`, no `migrations/`** |
| 8 | Published package files byte-identical: for every file of `git ls-tree main packages/fixtures/`, `git diff --quiet main task/S4-FIX -- <file>` | no file reported changed; `git diff --name-status main...task/S4-FIX -- packages/` = two `A` lines only |

## Known bug types (from the brief)

Each defect alone in a fresh `git archive task/S4-FIX` copy, imported from the copy (`PYTHONPATH=<copy>/src`), named
tests only.

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| KB-1 | `test_s4fix_api.py::test_kb1_*` | pass | WP4A port: `sd.slot_name = ANY(%s::text[])` → `o.path ~ ANY(%s::text[])` (unanchored match on the path: `S1` also hits `S10`) | **KILLED** — `test_kb1_a_slot_filter_selects_the_named_slot_never_a_longer_name_or_a_prefix` |
| KB-2 | `test_kb2_*` | pass | `objects_with_role(…, slots)` → `…, slots if len(roles) == 1 else None` (slot ignored with a role list) | **KILLED** — `test_kb2_the_slot_filter_applies_together_with_a_role_list` |
| KB-3 | `test_kb3_*` | pass | (a) impact: `RunStaleness(rid, status, current, True)` → `current and status != "FAILED"` (FAILED run flips); (b) `latest_run`: `current = st is None or st.current` → `current = True` (freeze accepts the stale run) | **KILLED** both — `test_kb3_a_run_with_a_stale_result_is_not_current_and_the_freeze_does_not_accept_it` |
| KB-4 | `test_kb4_*` | pass | `ORDER BY length(path) DESC` → `ASC` (domain taken from the system root, not the terminal's own stage) | **KILLED** — `test_kb4_a_value_of_another_stage_domain_is_refused` |
| KB-5 | `test_knowledge.py` r03/r04/r06 via `kb5` | pass (alone, after `test_ui01b_api.py`, `-n 2`) | (a) r03 back to the unfiltered `SELECT DISTINCT scope, tenant_id FROM wp4a.terminal_def`; (b) r06 without `AND tenant_id = %s`; (c) r04: T2 publishes the shared `CELLS` (needs `vocab.porttypes`) and the own-package assert dropped | **KILLED** all three, each in the `[after_system_copies]` variant: `test_r03_…[after_system_copies]`, `test_r06_…[after_system_copies]`, `test_r04_…[after_system_copies]` |
| KB-6 | `test_kb6_*` | pass | (a) drop `and x["binding_key"] == o["binding_key"]`; (b) drop `and x["context_key"] == ck` | **KILLED** both — `test_kb6_the_winding_check_takes_a_cu_from_the_same_binding_and_context_only` |

Every shared test catches its own bug type.

## Probes (P1…P8, `tasks/README.md`)

Probe files outside the repository (`/tmp/review-probe/tests/db/test_zz_*.py`, removed after use), through HTTP +
PostgreSQL. My inputs differ from the author's (k_v 0.9, V_dc,hi 760 V, ΔV_np,max 30 V, V_os 60 V; other phase labels;
other index spellings; RELEASE check instead of WORKING freeze; double re-save).

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P7 Hand re-derivation | T-type 1.1.0, 650 V FIXTURE part, k_v 0.9 (limit 585 V), V_dc,hi 760, ΔV_np 30, V_os 60. By hand: outer 585 − (760+60) = −235 FAIL; inner 585 − (380+30+60) = +115 PASS | `[["leg[A]/S1","ttype.tc04_outer","FAIL",-235.0],["leg[A]/S2","TC-04","PASS",115.0],["leg[A]/S3","TC-04","PASS",115.0],["leg[A]/S4","ttype.tc04_outer","FAIL",-235.0], …legs B, C identical]`; trace of an inner row: `"port.dc_bus.v_dc_hi@…:DC_IN[ENV-VAR/OP1] = 760 V", "governing_context=ENV-VAR/OP1 (max_over)", "port.dc_bus.dv_np_max@…:DC_IN = 30 V", "inv.ttype3l.stage.v_overshoot@… = 60 V"` | no |
| P1 Missing input | (a) k_v_block not entered; (b) ΔV_np,max not entered (only the inner rule reads it) | (a) all 12 rows `UNKNOWN`, margin `null`; (b) outer `FAIL -235.0` on S1/S4 of every leg, inner `UNKNOWN null` on S2/S3 — the missing input touches exactly the rule that reads it | no |
| P8 Seam (impact preview) | `GET /impact-preview` for a k_v_block change, before changing it | `"would_stale_runs": 1, "would_stale_outputs": 0, "would_stale_constraint_results": 12`, first rows `ttype.tc04_outer … leg[A]/S1`, `TC-04 … leg[A]/S2` | no |
| P3 Change after the fact | k_v 0.9 → 0.95 after the run; then back to 0.9; then 0.95 and a new run (by hand outer 617.5−820 = −202.5, inner 617.5−470 = +147.5) | after change `{"current": false, "fingerprinted": true, "stale_outputs": 0, "stale_constraint_results": 12}`, stale keys `["TC-04","ttype.tc04_outer"]`; after revert `{"current": true, … "stale_constraint_results": 0}`; new run `[…"ttype.tc04_outer","FAIL",-202.5], […"TC-04","PASS",147.5]…` | no |
| P3 OI-152, other path | `_or_design`, run, allocation deleted and saved again **twice**, submit, `GET /release-check` (RELEASE conditions) | staleness `{"current": false, "fingerprinted": true, "stale_outputs": 0, "stale_constraint_results": 1}`; P7 `passed: false`, `"STALE: rule TC-91 at sys/inverter[1] of run a7fce785-… is stale: no longer computed (removed from the plan, or its context removed); input port.ac_3ph.v_ll_rms_required@… in DESIGN_WIDE is no longer read as an entered value; …"`; P8 `passed: false`, `"assessment of run a7fce785-… is stale"` | no (wording: PR-S4FIX-006) |
| P3 unfingerprinted run (KB-3 boundary) | run stored without fingerprints, then delete + re-save, then release-check | `{"current": true, "fingerprinted": false, "stale_outputs": 0, "stale_constraint_results": 0}`; P7 `passed: true, "run dee48d80-… is current"` | as decided (brief AC-2); PR-S4FIX-004 |
| P4 Freeze and replay | WORKING freeze of the T-type 1.1.0 design after the second run, then replay | freeze `{"run_current": true, "assessment": "FAIL", "assessment_basis": "run 7a058cdf-… assessment INFEASIBLE (current); covers allocated rules only, not evaluated: TC-05 …, TC-08 …"}`; replay `"outcome": "REPRODUCED"`, both runs `REPRODUCED`, `named_by_freeze` true on the latest | no |
| P6 API boundaries | out-of-domain NOT_CONNECTED on the frozen revision; repeated `ttype.tc04_outer`; another tenant; unknown stage | `[409, "REVISION_FROZEN"]`; first `201` with 6 items, repeat `[409, "RESOURCE_EXISTS"]`; `[404, "REVISION_NOT_FOUND"]`; `[404, "PATH_NOT_FOUND"]` | no |
| P2 Invalid index (KB-4 sweep) | NPC diode_clamped 1.2.0 with PHASE `L1,L2,L3`; T-type 1.1.0 (DISCRETE); vsi2l 1.14.0 with PHASE `R,S,T`. Every indexed terminal with `""`, `" L1"`, `"L1L1"`, another label, lower case, `*`, `%`, and a valid label | NPC stage `.AC`: `"": 422 PATH_SYNTAX`, `"L1L1": 404 PATH_NOT_FOUND`, `"A": 404 PATH_NOT_FOUND`, `"l1": 404 PATH_NOT_FOUND`, `"*": 422 PATH_SYNTAX`, valid `L2: 409 BINDING_EXISTS`; `sys.AC` (root keeps package default A,B,C): `"A": 201`, `"L2": 404 PATH_NOT_FOUND`; vsi2l 1.14.0 `l_out.A`/`l_out.B`: `"A": 404`, `"r": 404`, valid `S: 409 BINDING_EXISTS`; stored NC list holds only the valid `sys.AC[A]` / `sys.AC[B]` | no |
| P5 Old data / unchanged behaviour | Same script on a `main` copy and a branch copy: NPC diode_clamped 1.1.0 reference design (`test_s4np_api.npc`), its rule instances, run results (key, path, context, result, margin to 1e-9) and method outputs, plus the 2L 1.14.0 TC-03 instances; JSON dumps compared | `cmp /tmp/p5-main.json /tmp/p5-branch.json` → `IDENTICAL` (18 object instances, 20 results, 6 2L instances) | no |

## Planted defects (reviewer's own, at least 10)

| # | Defect planted (one line, alone in a copy) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| O01 | `_slot_names`: drop `or len(set(names)) != len(names)` | `test_s4fix_api.py -k "kb1 or kb2"` | KILLED | `test_kb1_a_malformed_…[kb.repeated]` |
| O02 | `compiled`: `missing = [...]` → `missing = []` | same | KILLED | `test_kb1_a_slot_filter_selects_the_named_slot_…` |
| O03 | `_slot_of`: `rsplit("/", 1)[-1]` → `rsplit("/", 1)[0]` | same | KILLED | `test_kb1_a_slot_filter_selects_the_named_slot_…` |
| O04 | WP4A port: first `None if slots is None else list(slots)` → `None` (filter always off) | same | KILLED | `test_kb1_a_slot_filter_selects_the_named_slot_…` |
| O05 | impact: `if rs.methods or rs.rules:` → `if rs.methods:` | `-k kb3` | KILLED | `test_kb3_a_run_with_a_stale_result_…` |
| O06 | `latest_run`: `current = st is None or st.current` → `st is not None and not st.current` | `-k kb3` | KILLED | `test_kb3_a_run_with_a_stale_result_…` |
| O07 | `stale_list`: `if not out:` → `if out:` | `-k kb3` | KILLED | `test_kb3_a_run_with_a_stale_result_…` |
| O08 | `latest_run`: `r[1] != "FAILED"` → `r[1] == "FAILED"` | `-k kb3` | KILLED | `test_kb3_a_run_with_a_stale_result_…` |
| O09 | `run_staleness`: `r.run_id == run` → `r.run_id != run` | `-k kb3` | KILLED | `test_kb3_a_run_with_a_stale_result_…` |
| O10 | `_terminal`: `if len(p.element.indices) != 1 or idx not in allowed` → `if idx not in allowed` | `-k kb4` | SURVIVED — **equivalent**: `idx = ",".join(p.element.indices)`, so `A,B` is never in `allowed` anyway; the `len(...) != 1` clause is dead code | — |
| O11 | `_terminal`: `idx not in allowed` → `idx.upper() not in allowed` | `-k kb4` | KILLED | `test_kb4_an_index_outside_the_domain_…[inv.vsi2l/3w@1.12.0]` |
| O12 | `_terminal`: `if row[2]:` → `if not row[2]:` | `-k kb4` | KILLED | `test_kb4_an_index_outside_the_domain_…[inv.vsi2l/3w@1.12.0]` |
| O13 | `winding_check`: `x["output"] == "a_cu"` → `x["output"] in ("a_cu", "ap_req")` | `-k kb6` | KILLED | `test_kb6_the_winding_check_takes_a_cu_…` |
| O14 | `topo.inverters@2.19.0.json`: `"slot": "S1,S4"` → `"slot": "S1,S3"` | `tests/contracts/test_s4fix_packages.py` | KILLED | `test_the_builder_reproduces_the_committed_files` |
| O15 | `_terminal` domain query: `starts_with(%s, path \|\| '/')` → `starts_with(%s, path)` | `-k kb4` | SURVIVED — equivalent under today's model: `ORDER BY length(path) DESC` always picks the true stage, which is longer than any non-ancestor prefix while stages sit directly under `sys` | — |

Totals: **15 own plants, 13 KILLED, 2 SURVIVED (both equivalent, no test can or needs to catch them)**; plus **11
plants of the six known bug types, 11 KILLED**.

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| §3.3 R13 "pin loop `[:1]` … KILLED on `73fa7fa`" | `_targets(c, revision, extra)[:1]`, `-k oi153` → `1 failed, 1 passed`, first failing `test_oi153_…[object_rule_first]` | yes |
| §3.3 R11 "SURVIVED … R11b on `73fa7fa`: `2 passed`" | `_targets(c, revision)` (extra ignored), `-k oi153` → `2 passed, 20 deselected` | yes (SURVIVED). The equivalence argument is discussed in PR-S4FIX-001 |
| §3.1 item 3 "shared tests on `9d6bc59` against the unchanged code: `24 failed, 5 passed, 1 skipped`" | No command is given. `git archive 9d6bc59`, `pytest tests/db/test_s4fix_api.py tests/db/test_knowledge.py tests/contracts/test_s4fix_no_topology_strings.py tests/contracts/test_ops_ci_fast.py -k "s4fix or r03_scope or r04_a_tenant or r06_failed or serial_tests"` → `22 failed, 8 passed, 1 skipped`. The passing set matches the author's five (KB-2 STAGE rule, AC-1 NPC/2L, OI-153 allocation-only, KB-6 API, r03 alone) plus three guards my selection includes (`test_ttype_1_0_0_still_has_no_tc04`, the scan-not-vacuous contract test, an ops_ci_fast test); every KB-1…KB-6 test and the SG-7 contract test fail | in substance (each fix has a test that failed before it); exact count not reproducible without the command (PR-S4FIX-007) |
| §3.1 item 5 OI-195 "six tests pass today only by test order" | `pytest -m "not serial" tests/db/test_ui01b_api.py <the five non-ui01b tests>` on the branch → `5 failed, 11 passed`; **same on `main`** → `5 failed, 11 passed` (pre-existing, not caused by S4-FIX) | yes |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S4FIX-001 | MINOR | `docs/adr/DR-086.md` item 4; register OI-153 closure text; `RESULT_r1.md` §3.3 "Why R11 is equivalent"; `DECISIONS.md` S4FIX-N-03 | AC-3 asks R11–R13 each KILLED; R11 survives (I reproduced it). The report calls R11 an equivalent defect "no test can catch", because compile reads `_definition` only for unit, bindable kind and `applies_to`, "which do not differ between versions of a published definition". That condition is **assumed, not enforced**: `knowledge/loader.semantic_errors` checks a parameter package on its own (`parameter_errors(pkg)`), and I found no check that a definition keeps its unit across versions or packages. Where a pinned version has no validity range and a newer visible version has one **and a different unit**, the first `adopt_definitions(…, extra)` call decides which unit `compile_allocation`'s `_dims` sees, so R11 would be observable. My attempt to show this through the API (a SYSTEM copy `params.core` 1.99.77 with `port.dc_bus.v_dc_lo` in A and a range) did not get that version picked as "newest" by `_definitions` for a reason I did not trace. So R11 was neither shown observable nor shown equivalent. | `grep` of `knowledge/loader.py`, `parameters/`: no cross-version unit check; `allocations.py:484–487` (`_dims(req.unit, d_in.unit, …)` after the first adopt call); my probe output: `_definitions [('params.core 1.14.0', 'V', None), …]` with the same `422 UNIT_DIMENSION_MISMATCH` with and without R11 | Owner picks S4FIX-N-03. Whatever the answer, reword DR-086 item 4 and the OI-153 closure as "R11 is not observable while a definition keeps its unit, kind and applies_to across versions (not enforced by the loader)" instead of "no test can catch". Option (b) of N-03 (remove the first call) is safe only if that invariant is enforced first | — | NEW |
| PR-S4FIX-002 | OBSERVATION | `src/peep/analysis/impact.py::compute` (line ~375) vs `stale_result_lines` / `runs.stale_list` | `current` is set to false from the stale **consumers** (`rs.methods or rs.rules`), but the P7 lines and `totals()["stale_runs"]` come from `rs.outputs` / `rs.results`, which `_expand` fills only for consumers with stored output/result rows. A stale consumer without stored rows would give `run_current = false` and assessment UNKNOWN while `stale_list` returns nothing new, so P7 would say `run … is current`. I did not find or build a case where a fingerprinted consumer has no rows, so this is shown by reading only | code reading; P3 probes always had matching rows (12/12, 1/1) | Optionally set `rs.current = False` after `_expand` from `rs.outputs or rs.results`, or let `stale_list` add a generic line when the impact engine says not current and no line was found | — | NEW |
| PR-S4FIX-003 | OBSERVATION | `src/peep/analysis/runs.py::latest_run`, `stale_list` | `latest_run` now runs `impact.compute` (staleness of **every** run of the revision, state rows, plan document) whenever the hashes match, and one freeze calls `latest_run` twice (`_evaluate`, `_evaluate_and_store`), plus `stale_list` in some cases. The cost grows with the number of runs per revision. No timing failure seen (my DB subset ran in normal time) | code reading; `service.py:369, 445, 487` | Consider `impact.run_staleness` computing one run only, or caching per transaction, if freeze time becomes an issue | — | NEW |
| PR-S4FIX-004 | OBSERVATION | OI-152 boundary (brief AC-2, KB-3) | As decided, a run without fingerprints (stored before S3-IMP) keeps the hash answer: after the PR-S4QC-006 sequence it is still `current: true`, and release-check P7 says `run … is current`, although its result belongs to the deleted instance. Only old runs are affected | P3 probe: `{"current": true, "fingerprinted": false, …}`, P7 `passed: true` | None required (owner's Q2 a / brief AC-2). For the owner's information: the instance id of the stored result is enough to detect this without fingerprints, if wanted later | — | NEW |
| PR-S4FIX-005 | OBSERVATION | `src/peep/api/models.py:763` (S4FIX-N-05) | The `current` field text still says "run level (S2, unchanged)", which is no longer true after Q2 (a). The second half ("a run with a stale result is never current") is now true | file text | Owner answer to N-05; at the next contract change, reword the description and regenerate `contracts/openapi/peep-api.v1.json` | — | NEW |
| PR-S4FIX-006 | OBSERVATION | P7 text from `impact._propagate` reasons (`stale_result_lines`) | For the delete-and-re-save case the P7 line gives reasons such as "input port.ac_3ph.v_ll_rms_required@… in DESIGN_WIDE is no longer read as an entered value", but no input changed: the stale result belongs to a deleted constraint instance. A user reading the freeze will look for an input change that is not there | P3 release-check output quoted above | Optional: when the instance id of the result no longer exists, say "rule instance deleted (allocation removed or saved again); re-run" | — | NEW |
| PR-S4FIX-007 | OBSERVATION | `tasks/S4-FIX/RESULT_r1.md` header and §3.1 item 3 | (a) The header says "new rows S4FIX-N-01…07", but `DECISIONS.md` and DR-086 have N-01…N-08 (N-08 is listed before N-07 in the table). (b) The "24 failed, 5 passed, 1 skipped" claim on `9d6bc59` gives no command; it reproduces in substance only (table above) | file text; re-run above | Correct the header to N-01…08 and give the command of the tests-first run in RESPONSE_r1 | — | NEW |
| PR-S4FIX-008 | OBSERVATION | OI-195 / S4FIX-N-08 | Confirmed: five of the six named tests fail when run after `test_ui01b_api.py` in one session, on the branch **and on main** (pre-existing). Under `run_tests.sh` with xdist, the worker that runs `test_ui01b_api.py` before one of them can fail at random | `5 failed, 11 passed` on both | Agree with N-08 (a); do it early in S5 | — | NEW |
| PR-S4FIX-009 | OBSERVATION | `src/peep/design_model/structure.py::_terminal` | `len(p.element.indices) != 1` cannot change the outcome, because `idx` is the comma-joined value and is never in `allowed` for two or more indices (planted O10 equivalent) | O10 SURVIVED | Optional: drop the clause or keep it as documentation; no test needed | — | NEW |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1 T-type TC-04 on exactly S1,S4 (outer) and S2,S3 (inner) of each leg; NPC and 2L unchanged | MET | `test_ttype_tc04_…` passes; my P7 with other values gives exactly 6 outer and 6 inner rows with the hand-computed margins; P5: NPC instances, results, margins and 2L instances byte-identical between `main` and the branch |
| 2 OI-152: `current = false` on runs and impact endpoints and WORKING freeze `run_current = false`; FAILED and unfingerprinted unchanged | MET | KB-3 tests; my release-check probe (P7 and P8 both fail with the stale result); KB-3 plants killed. Boundary noted in PR-S4FIX-004 |
| 3 OI-153: both packages pinned; R11–R13 each KILLED | PARTIAL | both pinned and R12/R13 KILLED (R13 re-run by me); R11 SURVIVED; equivalence is assumed, not shown (PR-S4FIX-001, owner row N-03) |
| 4 OI-156: PATH_NOT_FOUND on 1.12.0, 1.13.0, 1.14.0 at every index position; valid unchanged | MET | KB-4 tests; my P2 on NPC 1.2.0, T-type 1.1.0, vsi2l 1.14.0 with other labels; valid labels give 201 / BINDING_EXISTS as before |
| 5 r03/r04/r06 independent in any order and under xdist, no `serial`; exactly three serial tests | MET | runs 1b and 1c; KB-5 plants killed in the `after_system_copies` variant |
| 6 grep clean outside kernels (contract test); winding check unchanged for existing designs | MET | run 6; `test_s4fix_no_topology_strings.py` passes; `test_s3sel_api.py` in run 1(c) and the KB-6 API test pass |
| 7 Full suite once on the final commit; ruff, openapi, register duplicates, one head | PARTIAL (reviewer) | ruff, openapi, duplicates, one head: MET (runs 2–5). Full suite: author's claim `3614 passed, 267 skipped` + `3 passed` on `711ce10` not re-run by me (instruction); my subsets (822 + 107 + 96 + 335) all passed |

Review points asked by the lead:

- **NFR-010**: packages commit `2875648` touches no `src/` and no `migrations/` file (run 7); every published package file is byte-identical to `main` (run 8). The change-set test `test_change_set_adds_packages_without_touching_published_ones_and_no_contract_or_migration` ran (not skipped) in the worktree and passed.
- **Module ownership**: `rule_instances.compiled` reaches the structure only through `wp4a_port.objects_with_role` under `as_module(c, "peep_wp4a")`; the new SQL on `wp4a.*` tables is in `design_model` (`revision_port.py`, `structure.py`), which owns them. `runs.py` → `impact.py` is within WP5. No analysis code reads a WP4A table in the change set.
- **OI-152 fix placement**: every reader of run currency in `src/` was found with `grep "latest_run|stale_list|run_current|\.current\b|input_snapshot_hash"`: the freeze (`_freeze_assessment`, `_evaluate_and_store` → `run_current`, `_p7`, `_p8`) reads only `runs.latest_run` / `runs.stale_list` (fixed); both API endpoints read `impact.compute` (fixed); `impact.preview` copies `compute`'s answer; `selection.py` uses `latest_run(...) is None` (unaffected) and compares **selection** snapshots with `runs.snapshot` (a selection's currency, not a run's: its candidates are re-run on a scratch copy, so the deleted-instance case does not apply). Replay uses stored hashes, not currency. The placement is complete; the RELEASE path (P8 "assessment … is stale") is covered too (my release-check probe).

## Validation-claims check

The report claims tests and probes; the ones I re-ran reproduce (R11, R13, OI-195, KB-5 order runs, P2/P4/P6/P7
behaviour with other inputs). The tests-first count reproduces in substance only (PR-S4FIX-007). No simulation or
physical validation is claimed; all values are FIXTURE and labelled.

## Items the reviewer could not verify

- AC-7 full suite on the final code commit (not re-run by instruction).
- Whether R11 is observable (PR-S4FIX-001): my API construction did not reach the case.
- S4FIX-N-02's statement that after a structure change a named slot selecting nothing makes the freeze report the
  instances stale (P1): not probed.
- Whether a fingerprinted consumer can exist without stored output/result rows (PR-S4FIX-002).

## Decisions the reviewer believes need the owner

The builder's rows S4FIX-N-01…N-08 stand; my view on each (first option = builder's):

| Row | Reviewer view |
|---|---|
| N-01 rule keys | **Agree (a)**. Inner S2/S3 use the Rev 3.0 TC-04 formula, so keeping `TC-04` is right. For your information: the outer formula (V_dc,hi + V_os) is the same as the 2L TC-03; a new key is still clearer than reusing TC-03 on a 3L stage |
| N-02 refuse malformed / empty slot filters | **Agree (a)**. A rule never covering fewer positions than it names is the safe choice; tested (6 cases) and my plants O01/O02 were killed |
| N-03 R11 | **Agree in part.** (a) is acceptable for today's packages, but "cannot be caught by any test" is too strong: it holds only while a definition keeps its unit, kind and applies_to across versions, which the loader does not enforce (PR-S4FIX-001). Recommended: (a) with that condition written into the OI-153 closure; do **not** take (b) unless the invariant is enforced first |
| N-04 evaluator `objects()` ignores `slot` (OI-194) | **Agree (a)**. The rule-instance service strips `scope_selector` before compile, so the evaluator never sees it today. Suggestion for the later task: refuse an unknown filter key instead of ignoring it |
| N-05 API text | **Agree (a)** now, and plan (b) at the next contract change: "run level (S2, unchanged)" is now wrong (PR-S4FIX-005) |
| N-06 index check in the shared lookup | **Agree (a)**: one answer for a terminal path that does not exist; frozen revisions still answer REVISION_FROZEN first (my P6 probe) |
| N-07 KB-6 binding half not through the API | **Agree (a)**. The API test covers the context half with 5 contexts of different `a_cu`; the binding half has no shipped design to go through. My plants O13, KB-6 (a)/(b) were all killed |
| N-08 six more order-dependent tests (OI-195) | **Agree (a)**, soon: confirmed five fail after `test_ui01b_api.py` on both branch and main (the sixth is inside that file), so the parallel CI can fail at random today |
