# S4-FIX — result r1 (claims, not approval)

| Field | Value |
|---|---|
| Task | S4-FIX — S4 carry-overs (S4_PLAN row 9 + OI-178), DR-086 |
| Branch / base | `task/S4-FIX` from `main` `63d0751`; records commit of the brief `bb5d833` |
| Owner answers | 1a–8a of 2026-12-14 21:01 IST (`DECISIONS.md`), built word for word; new rows S4FIX-N-01…07 (PROPOSED) |
| Status | Built, pre-hand-over checks done; waiting for the independent `task-reviewer` (Q8 a) |
| Register IDs used | DR-086; OI-194, OI-195; RC-194. Closed (PROPOSED): OI-152, OI-153 (R11 per S4FIX-N-03), OI-156, OI-178, OI-202. Unused: OI-196, RC-195, RC-196, migration 0029 |

## 1. Commits

| Commit | Subject | Scope |
|---|---|---|
| `9d6bc59` | shared tests for KB-1…KB-6 first, recorded failing | tests only |
| `2820020` | slot selector, run currency, terminal index domain, test isolation, neutral topology strings | `src/` (9 files) + tests |
| `2875648` | topo.inverters 2.19.0 / params.core 1.14.0 | packages, builder, package tests, PACKAGES, shipped count; **no `src/` file** |
| `73fa7fa` | tests from the planted-bug check (E7, E9, R13) | tests only |
| `c0417a7` | freeze and run-port wording names a stale result | `src/` text only (2 lines) |
| `711ce10` | KB-5 publishes its SYSTEM copies in a private database | tests only (`tests/db/conftest.py`, `test_knowledge.py`) |
| (records) | DR-086, registers, S4_PLAN §6 note, this report, S4FIX-N rows | records only |

The brief asked for four commits (tests, code, packages, records). After the packages commit the planted-bug check
found three survivors, the freeze wording was corrected, and the first full suite (on `c0417a7`) failed two tests
because the first KB-5 variant leaked SYSTEM copies into the shared database (§3.4). So three more code commits follow
the packages commit; history was not rewritten. The full suite that counts ran on `711ce10`, the final code commit.

## 2. What was built (requirement checklist)

| Rule (source) | Implementing file | Test |
|---|---|---|
| Q1 a: `slot` key in the selector filter, comma-separated slot names, exact match on the slot name; no contract or migration change | `src/peep/analysis/rule_instances.py` (`_slot_names`, `compiled`); WP4A port `src/peep/design_model/revision_port.py` (`objects_with_role(…, slots)`) | `tests/db/test_s4fix_api.py::test_kb1_*`, `::test_kb2_*`; `tests/contracts/test_s4fix_packages.py::test_a_slot_filter_that_is_not_a_string_is_refused_by_the_package_schema` |
| Q1 a: T-type TC-04 as two rules (outer S1,S4: V_dc,hi + V_os; inner S2,S3: V_dc,hi/2 + ΔV_np,max + V_os) in `topo.inverters` 2.19.0, `inv.ttype3l/common_emitter` 1.1.0, packages-only commit | `tools/packages/build_s4fix_packages.py`; `packages/fixtures/topo.inverters@2.19.0.json` | `test_s4fix_packages.py` (builder, loader, rules written out by hand, 1.0.0 unchanged, change set); `test_s4fix_api.py::test_ttype_tc04_gives_the_outer_and_the_inner_positions_their_own_limit` |
| Brief §1: params.core 1.14.0 only if TC-04 reads `inv.ttype3l.stage.k_v_block` — it does (lhs) | `packages/fixtures/params.core@1.14.0.json` | `test_s4fix_packages.py::test_params_core_1_14_0_only_adds_the_ttype_k_v_block` |
| AC-1: NPC and 2L designs produce the same rule instances | (no change for filters without `slot`) | `test_s4fix_api.py::test_npc_and_2l_rules_select_the_same_positions_as_before`; existing NPC/ANPC/2L suites in the full run |
| Q2 a: a run with any stale result is not current; WORKING freeze no longer accepts it; FAILED and unfingerprinted runs unchanged | `src/peep/analysis/impact.py` (`compute`, `run_staleness`, `stale_result_lines`); `src/peep/analysis/runs.py` (`latest_run`, `stale_list`, `LatestRun.line`); `src/peep/revision/service.py` (basis text) | `test_s4fix_api.py::test_kb3_*` |
| Q3 a: test with params.core and params.magnetics definitions; R11–R13 re-planted | test only (`allocations.py` unchanged except a docstring) | `test_s4fix_api.py::test_oi153_*` (two variants); R12, R13 KILLED, R11 equivalent (§3.3, S4FIX-N-03) |
| Q4 a: out-of-domain index → PATH_NOT_FOUND, every index position, 1.12.0/1.13.0/1.14.0; stored rows untouched | `src/peep/design_model/structure.py` (`_terminal`) | `test_s4fix_api.py::test_kb4_*`; P5 probe (row stored by main left as it is) |
| Q5 a: r03/r04/r06 independent, `serial` removed, serial count 6 → 3 | `tests/db/test_knowledge.py`; `tests/db/conftest.py` (`private_database`, `sql_runner`); `tests/contracts/test_ops_ci_fast.py` | `kb5` fixture (`alone` on the session database / `after_system_copies` on a private database); `test_exactly_the_three_serial_tests_are_marked`; order and `-n 2` runs (§3.2) |
| Q6 a: copper area by method output name `a_cu` in the same context; neutral docstrings; contract test | `src/peep/components/selection.py`; `shared/ids.py`, `design_model/catalogue.py`, `analysis/allocations.py` (docstrings) | `test_s4fix_api.py::test_kb6_*`; `tests/contracts/test_s4fix_no_topology_strings.py` |
| Q7 a: exit criterion 3 grep excludes `src/peep/analysis/methods/kernels/` | `docs/adr/DR-086.md`; `tasks/S4-entry/S4_PLAN.md` §6 note | `test_s4fix_no_topology_strings.py` |
| AC-6 winding check results unchanged for existing designs | `selection.py` | existing `tests/db/test_s3sel_api.py` (in the full run); `test_kb6_the_designed_copper_area_…` |

Deviations from `PREBUILD.md` "file scope", each stated: `src/peep/analysis/runs.py` and `src/peep/revision/service.py`
changed for Q2 (WP5's run port is what the freeze reads; S4FIX-N-05); `src/peep/api/models.py` **not** changed (the
field text already states the Q2 behaviour; changing it would change the OpenAPI contract, S4FIX-N-05).
`packages/fixtures/HASHES.json` not changed: it holds the S1 golden hashes only; no S4 task updated it.

## 3. Pre-hand-over checks

### 3.1 Author self-check (`tasks/README.md` items 1–5)

1. **Every requirement checked against its source.** Each row of §2 quotes its answer (`DECISIONS.md` Q1–Q7) or the
   brief (§1, §2 AC-1…AC-7). One answer cannot be met word for word: Q3 "R11–R13 re-planted and KILLED" — R11 is an
   equivalent defect (§3.3). It is put to the owner as S4FIX-N-03, not listed as a gap.
2. **Claims checked line by line.** Every number here is from a command output quoted in this section; the margins
   in AC-1 are worked by hand (§3.2 P7).
3. **Tests through the public path.** All new tests go through HTTP + PostgreSQL, except: the binding half of KB-6
   (`test_kb6_the_winding_check_takes_a_cu_from_the_same_binding_and_context_only`) calls `winding_check` directly,
   because no shipped design has two bindings producing `a_cu` (S4FIX-N-07); the package tests are contract tests of
   files (no database), as in every earlier S4 task. Every fix has a test that failed before it: shared tests on
   `9d6bc59` against the unchanged code: **`24 failed, 5 passed, 1 skipped in 87.61s`** (the 5 passing are the guards
   KB-2 STAGE rule, AC-1 NPC/2L, OI-153 allocation-only, KB-6 API and r03 alone; the skip is the T-type TC-04 test
   before 2.19.0). The failures were read: KB-1/KB-2 selected 24 objects instead of 3/6; KB-3 `(True, 1) == (False,
   1)`; KB-4 `201` for `sys.AC[D]`; KB-5 `[(1,)] == [(0,)]`; SG-7 contract test listed the four places.
4. **Owner decisions word for word.** Q1 `slot` key, string, comma-separated, exact; no contract/migration (the
   change-set test asserts no `contracts/` or `migrations/` path in any `S4-FIX:` commit). Q2 both endpoints and the
   WORKING freeze. Q4 PATH_NOT_FOUND. Q5 three serial tests. Q6 output name `a_cu`. Q7 the kernels directory.
5. **Sweeps.**
   * *Selector filter key ignored* (F1): every reader of a selector filter — `rule_instances.compiled` (fixed),
     `allocations` (STAGE rules keep `_STAGE_SCOPE` or copy the rule's selector; not selected by slot, tested KB-2),
     the evaluator's `objects` call `evaluator/values.py::_select` (does not read `slot`; no run binds a structure into
     it today) → OI-194, S4FIX-N-04.
   * *Run currency from hashes only* (F2): every `.current` reader (`grep -rn "\.current\b" src/peep`):
     `revision/service.py` `_freeze_assessment`, `_p7`, `_p8`, the freeze record — all through `runs.latest_run`
     (fixed); `api/routes/runs.py` both endpoints read `impact.compute` (fixed); `impact.preview` copies `current`
     (consistent); `components/selection.py` only tests `latest_run(...) is None`.
   * *Index value not checked* (F4): `grep -rn "\.indices" src/peep` — terminal paths are the only element paths not
     stored as rows (objects, ports and nets are looked up by their exact stored path); the one lookup is
     `structure._terminal`, shared by NOT_CONNECTED and the I-2 resolver (S4FIX-N-06).
   * *Topology string in code* (F6): `grep -rnE "vsi2l|npc3l|ttype3l" src/peep --include=*.py | grep -v kernels` →
     nothing; `selection.py` still matches `pos.core_candidate.n_turns`, a position definition, not a topology key.
   * *Order-dependent tests* (F5): the whole DB suite was run with a temporary plugin (outside the repository) that
     publishes a SYSTEM copy of every shipped package into each session database before any test — the state
     `test_ui01b_api.py` leaves behind: `pytest -q -p sweep_sysplugin -n 2 -m "not serial" tests/db` →
     **`6 failed, 1057 passed in 1884.52s`**. The six (`test_s2runa_api.py::test_definitions_come_from_a_pinned_package_first`,
     `test_s3plan_api.py::test_publishing_the_s3_packages_does_not_disturb_a_revision_pinned_to_the_old_versions`,
     `test_s3st_api.py::test_a_plan_with_the_unmarked_envelope_method_1_0_0_never_reports_complete`,
     `test_shipped.py::test_a_requirement_outside_the_directory_is_reported_by_name`,
     `test_structure.py::test_r03_other_tenant_sees_nothing_and_cannot_reference`,
     `test_ui01b_api.py::test_element_list_of_unknown_revision_is_not_found`) pass today only by test order; Q5 named
     three tests, so they are recorded (OI-195, S4FIX-N-08), not changed. r03/r04/r06 pass under the plugin.
     `pytest --collect-only -m serial tests/db` lists the three role tests only (§3.2 KB-5).

### 3.2 Probes (real output, HTTP API + PostgreSQL; probe file kept outside the repository)

**P1 Missing input** — T-type 1.1.0, k_v not entered:
```
[P1 k_v not entered: run assessment] ["COMPLETED_WITH_FINDINGS", "INCOMPLETE"]
[P1 rows] [["TC-04", "leg[A]/S2", "UNKNOWN", null, null, false], ["TC-04", "leg[A]/S3", "UNKNOWN", null, null, false], …]
```
**P2 Invalid** — slot filters and indices:
```
[P2 slot 'S' (prefix of S1..S4, S10)] [422, "ALLOCATION_TARGET_INVALID", "kb.prefix: slot S of the selector selects no object with role CONTROLLED_SWITCH or REVERSE_PATH_DIODE at sys/inverter[1]"]
[P2 slot 'S1,S9'] [422, "ALLOCATION_TARGET_INVALID", "kb.missing: slot S9 of the selector selects no object with role CONTROLLED_SWITCH at sys/inverter[1]"]
[P2 NOT_CONNECTED AC[D]] [404, "PATH_NOT_FOUND", "sys/inverter[1].AC[D] not found: 'D' is not a value of index domain PHASE (A, B, C) at sys/inverter[1]"]
[P2 NOT_CONNECTED sys.AC[a]] [404, "PATH_NOT_FOUND", "sys.AC[a] not found: 'a' is not a value of index domain PHASE (A, B, C) at sys"]
```
A non-string `slot` (list, number, null) is refused by the package schema (`test_a_slot_filter_that_is_not_a_string_…`).

**P3 Change after the fact** — T-type 1.1.0, V_dc,hi at OP1 800 → 700 V after the run:
```
[P3 after V_dc,hi 800 -> 700: staleness] {"current": false, "fingerprinted": true, "revision_state": "DRAFT", "stale_constraint_results": 12, "stale_outputs": 0}
[P3 rows stale] [["TC-04", true], ["ttype.tc04_outer", true]]
[P3 new run rows (outer 520-750=-230, inner 520-440=80)] [["TC-04", 80.0], ["ttype.tc04_outer", -230.0]]
```
OI-152 sequence: `test_kb3_*` (earlier run `(current, stale_constraint_results) = (False, 1)`; the freeze
`(run_current, assessment) = (False, "UNKNOWN")`, P7 names TC-91; a new run is current again).

**P4 Freeze and replay** — T-type 1.1.0 design:
```
[P4 freeze] {"P1": [{"findings": [], "passed": true, "precondition": "P1"}], "assessment": "FAIL", "passed": true, "run_current": true}
[P4 replay] {"outcome": "REPRODUCED"}
[P4 replay after tampering 6 stored outer margins] [409, {"code": "LOCKFILE_INTEGRITY_FAILURE", … "the stored results do not give the run's output_hash (rows of wp5.run_output, wp5.constraint_result or wp2.assessment_record, or the output_hash itself, were changed after the run)" …}]
```
**P5 Old data and upgrade** — one database; designs built, run and frozen with `main` (`git archive 63d0751`), then
read with the branch (`git archive HEAD`), same tenant (no migration in this task):
```
main:   "main_bad_nc": [201, "sys.AC[D]"]   "oi152_main": {"current": true, "stale_constraint_results": 1, …}   "tt_main_freeze": [true, true]
[P5 main-built NPC TC-04 instances read by the branch] ["leg[A]/S1", "leg[A]/S2", "leg[A]/S3", "leg[A]/S4", … "leg[C]/S4"]
[P5 main-built 2L NOT_CONNECTED rows (sys.AC[D] stored by main, left as it is)] ["sys.AC[D]"]
[P5 a new out-of-domain declaration on the same design (branch)] [404, "PATH_NOT_FOUND"]
[P5 OI-152 run built on main, staleness now (main said)] {"branch": {"current": false, "fingerprinted": true, "revision_state": "DRAFT", "stale_constraint_results": 1, "stale_outputs": 0}, "main": {"current": true, …}}
[P5 replay of the T-type 1.0.0 revision frozen on main] {"main_freeze": [true, true], "replay": "REPRODUCED"}
```
The OI-152 run built on main now reads `current = false`: that is the Q2 (a) behaviour change, applied to old runs too.

**P6 API boundaries**:
```
[P6 repeated rule instantiation] [409, "RESOURCE_EXISTS", "kb.s1 is already instantiated at sys/inverter[1]"]
[P6 unknown stage] [404, "PATH_NOT_FOUND"]
[P6 rule instance on IN_REVIEW] [409, "REVISION_NOT_EDITABLE"]
[P6 NOT_CONNECTED bad index on FROZEN] [409, "REVISION_FROZEN"]
[P6 other tenant] [404, "REVISION_NOT_FOUND"]
```
**P7 Hand re-derivation** — 650 V FIXTURE part, k_v 0.8 → limit 520 V; V_dc,hi 800, ΔV_np,max 40, V_os 50:
```
[P7 TC-04 rows (650 V part, k_v 0.8; limit 520 V)] [["TC-04", "leg[A]/S2", "PASS", null, 30.0, false], … ["ttype.tc04_outer", "leg[C]/S4", "FAIL", null, -330.0, false]]
[P7 by hand] {"inner": 30.0, "outer": -330.0}
```
(outer 520 − (800 + 50) = −330 V on 6 positions; inner 520 − (400 + 40 + 50) = +30 V on 6 positions.)

**P8 Cross-feature seam** — impact (P3 above: both rules stale after V_dc,hi changes, re-run agrees with the hand
values 80 / −230 V); freeze P1 with slot-selected instances `{"findings": [], "passed": true}`; selection (KB-6 API
test: the S3-SEL core search, every candidate's `designed_a_cu` per context equals the G-10 design-run `a_cu`, 5
contexts, values differ by context); the I-2 resolver `[P8 elements lookup of AC[D]] [404, "PATH_NOT_FOUND", null]`.

**KB-5 order and parallel runs**:
```
pytest tests/db/test_ui01b_api.py + r03, r04, r06 (in that order, one session):   17 passed in 126.35s  (on 711ce10)
pytest -n 2 -m "not serial" tests/db/test_ui01b_api.py tests/db/test_knowledge.py:  96 passed in 125.45s  (on 711ce10)
pytest --collect-only -m serial tests/db:  test_hardening.py::test_001_app_role_without_set_role_has_no_access,
  test_001_app_role_can_switch_to_a_module_role, test_019_migration_refuses_unsafe_existing_roles
```

### 3.3 Planted-bug check

Each defect alone in a fresh `git archive HEAD | tar -x -C /tmp/plant-<id>` copy, imported from that copy
(`PYTHONPATH=/tmp/plant-<id>/src`, checked: `peep.__file__` is the copy's), `pytest -q -x` on the named tests. Rows
1–23 on `2875648`; E7b, R11b, R12, R13 re-planted on `73fa7fa` after the new tests. Two kills were opened and read (E8:
`PortError: PACKAGE_SCHEMA_INVALID`; KB3d: freeze `run_current` `True != False`).

| # | Bug type | Defect (one line) | Result | First failing test |
|---|---|---|---|---|
| KB1 | KB-1 | `sd.slot_name = ANY(…)` → `sd.slot_name ~ ANY(…)` (unanchored match: S1 ~ S10) | KILLED | `test_kb1_a_slot_filter_selects_the_named_slot_never_a_longer_name_or_a_prefix` |
| KB2a | KB-2 | slot ignored with a role list | KILLED | `test_kb2_the_slot_filter_applies_together_with_a_role_list` |
| KB2b | KB-2 | `_rule` accepts STAGE-scoped rules for selection | KILLED | `test_kb2_a_stage_rule_with_a_slot_key_stays_a_stage_rule` |
| KB3a | KB-3 | stale results no longer make the run non-current | KILLED | `test_kb3_a_run_with_a_stale_result_is_not_current_…` |
| KB3b | KB-3 | FAILED run reported not current | KILLED | same |
| KB3c | KB-3 | unfingerprinted run reported not current | KILLED | same |
| KB3d | KB-3 | `latest_run` ignores the impact answer (freeze accepts the stale run) | KILLED | same |
| KB4a | KB-4 | domain read from the outermost root (`ORDER BY length(path)`) | KILLED | `test_kb4_a_value_of_another_stage_domain_is_refused` |
| KB4b | KB-4 | case-insensitive index (`idx.upper()`) | KILLED | `test_kb4_an_index_outside_the_domain_…[inv.vsi2l/3w@1.12.0]` |
| KB4c | KB-4 | union of every domain value of the design | KILLED | `test_kb4_a_value_of_another_stage_domain_is_refused` |
| KB5 | KB-5 | r03 reads every terminal row again | KILLED (also on `711ce10`) | `test_r03_scope_comes_from_the_package_not_the_writer[after_system_copies]` |
| KB6a | KB-6 | `a_cu` of any binding | KILLED | `test_kb6_the_winding_check_takes_a_cu_from_the_same_binding_and_context_only` |
| KB6b | KB-6 | `a_cu` of any context | KILLED | `test_kb6_the_designed_copper_area_of_each_context_is_that_contexts_g10_output` |
| E1 | — | repeated slot names accepted | KILLED | `test_kb1_a_malformed_…[kb.repeated]` |
| E2 | — | a named slot that selects nothing accepted | KILLED | `test_kb1_a_malformed_…[kb.missing]` |
| E3 | — | P7 lists no stale results | KILLED | `test_kb3_a_run_with_a_stale_result_…` |
| E4 | — | index check also on un-indexed terminals | KILLED | `test_ttype_tc04_gives_the_outer_and_the_inner_positions_their_own_limit` |
| E5 | — | slots not passed to the WP4A port | KILLED | same |
| E6 | — | port SQL `IS NULL` → `IS NOT NULL` | KILLED | `test_npc_and_2l_rules_select_the_same_positions_as_before` |
| E7 | — | `x["output"].startswith("a")` | SURVIVED on `2875648` → test added (`ap_req` of the same binding and context) → **E7b KILLED** | `test_kb6_the_winding_check_takes_a_cu_…` |
| E8 | KB-5 | r04 back on the shared `vocab.porttypes` | KILLED (also on `711ce10`) | `test_r04_a_tenant_cannot_require_another_tenants_package[alone]` |
| E9 | — | `if not names or any(` → `if any(` | SURVIVED (cannot be caught: `names` is empty only for a non-string `slot`, which the package schema refuses before any rule reaches the service; the schema refusal is now tested) | — |
| E10 | — | `run_staleness` returns None | KILLED | `test_kb3_a_run_with_a_stale_result_…` |
| R11 | OI-153 | `adopt_definitions` ignores `extra` | SURVIVED (`92 passed`: s4fix OI-153, `test_s4qc_api.py`, `test_s2st_api.py`, `test_s2runa_api.py`); R11b on `73fa7fa`: `2 passed`. **Equivalent**: see below | — |
| R12 | OI-153 | pin loop `[1:]` | KILLED (on `2875648` and `73fa7fa`) | `test_oi153_…[allocation_only]` |
| R13 | OI-153 | pin loop `[:1]` | SURVIVED on `2875648` (the first call sees only the allocation's own params.core key) → variant `object_rule_first` added → **KILLED** on `73fa7fa` | `test_oi153_…[object_rule_first]` |

**Totals: 26 plants (13 on the known bug types, 13 more); 24 KILLED (E7 and R13 after a new test), 2 SURVIVED and cannot be caught (E9, R11), plus the
survived first runs of E7 and R13 shown above.**

*Why R11 is equivalent.* `AllocationServiceImpl.create` calls `adopt_definitions` twice: before compiling (with
`extra` = the allocation's input and checked definitions) and after the instance and allocation rows are stored
(no `extra`). The second call's key set (`rule_definition_keys`) already contains both `extra` keys (from the stored
allocation row and the instance definition). Between the two calls nothing is pinned, and the compile step reads
`_definition` only for unit, bindable kind and `applies_to`, which do not differ between versions of a published
definition; range checks read `_ranged`, which does not depend on the pins. So the pins after the second call are the
same whether or not the first call saw `extra`: no test through any path can tell them apart. Owner question
S4FIX-N-03.

### 3.4 Full suite and checks (final code commit `711ce10`)

First full run, on `c0417a7` (`nice bash tools/ci/run_tests.sh 2`):
```
FAILED tests/db/test_s3plan_api.py::test_publishing_the_s3_packages_does_not_disturb_a_revision_pinned_to_the_old_versions
FAILED tests/db/test_s3st_api.py::test_a_plan_with_the_unmarked_envelope_method_1_0_0_never_reports_complete
2 failed, 3612 passed, 267 skipped in 2205.01s (0:36:45)
```
Cause: my first KB-5 variant published SYSTEM copies into the shared session database (both failures in the same
worker, `gw1`, after `test_knowledge.py`); fixed in `711ce10` (private database), and the sweep of §3.1 item 5 followed.

Full run on `711ce10`, the final code commit (`nice bash tools/ci/run_tests.sh 2`, PostgreSQL 16; the records of this
report were uncommitted in the working tree, no code):
```
3614 passed, 267 skipped in 1832.86s (0:30:32)        (parallel part, pytest-xdist -n 2)
3 passed, 3881 deselected in 1.83s                     (serial part)
```
3614 + 267 + 3 = 3884 = 3881 + 3 collected.

Other checks on `711ce10`:
```
ruff check src tests migrations tools        All checks passed!
python -m peep.api.openapi --check           openapi: up to date
alembic heads                                0025 (head)          (one head; no migration in this task)
register ID duplicates (RECON, ADR, OPEN, ASSUMPTIONS, RISKS, INTERFACES)   duplicate IDs: []
python3 registers/build_registers.py         recon 117 adr 87 decisions 33 issues 103
KB-5 after test_ui01b_api.py, in order        17 passed in 126.35s
KB-5 -n 2 with test_ui01b_api.py              96 passed in 125.45s
```
Records commit: `pytest -q tests/contracts tests/golden` and `python3 tools/dashboard/status.py <tmp-dir>` (DR-087),
quoted in its commit message.

## 4. Notes for the reviewer

* The T-type rule keys (`TC-04` inner, `ttype.tc04_outer` outer) are a builder choice: S4FIX-N-01.
* `kb5` runs r03/r04/r06 twice each (6 items instead of 3): on the session database and on a private database with
  SYSTEM copies of every shipped package; the copies never reach other tests.
* The temporary probe file and the plant runner are kept outside the repository (`/tmp/s4fix_probes`,
  `/tmp/s4fix_plants`), as in earlier tasks.
