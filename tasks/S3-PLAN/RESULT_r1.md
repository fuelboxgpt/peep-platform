# S3-PLAN + S3-METH-A — result report, round 1

| Field | Value |
|---|---|
| Task | S3-PLAN (several methods in dependency order) and S3-METH-A (scalar method packages without device data) |
| Packet | `tasks/S3-PLAN/TASK_PACKET.md` revision 0.2, **PROPOSED** (not approved by the owner; built on the owner's instruction of 9 Dec to continue and collect all questions) |
| Branch / base | `task/S3-PLAN` on `task/S3-entry` (7eb14de) on `task/S2-ST` |
| Author | Claude, 2026-12-09 |
| Status of this report | Claims of the author. Nothing here is approved. Every decision taken is PROPOSED (`DECISIONS.md` N-01…N-12, DR-065) |
| Test result | `PEEP_REQUIRE_DB=1 python3 -m pytest -q` on commit c5ca1cb (PostgreSQL 16): **2479 passed, 267 skipped, 0 failed** (base 7eb14de: 2323 passed, 267 skipped; the skips are the same as on the base). `ruff check src tests migrations tools spikes` (the CI scope): All checks passed. A bare `ruff check` of the whole repository reports 49 findings in `docs/` and `worksheets/` scripts, the same 49 as on the base |

## 1. What was built

**Planner (S3-PLAN).** `src/peep/analysis/planner.py` (new, pure): nodes from the resolved analyses, edges where an input
binding is another method's output, Tarjan SCC, topological order with ties by binding key, undeclared cycles, output
conflicts, the order document. `src/peep/analysis/runs.py`: the run plans first; a cycle is refused with
`DEPENDENCY_CYCLE` before anything is written; methods run in plan order (`run_plan`); status per D.11.3 (`_combine`);
OUT_OF_MODEL_RANGE keeps its value, is bound with a flag and reaches rules as a warning (`check_rules`,
`warning_reasons`); plan document version 2 (`plan_document`); a stored run is replayed in its own plan format
(`replay_run`, `execute_methods`, `evaluate_rules`; format 1 = `run_methods_v1`, `_plan_document_v1`, `EV_V1`).
`src/peep/analysis/revision_port.py::plan_findings`: a cycle or an output conflict is a P1 freeze finding.
`src/peep/analysis/plan.py`: planner 2.0.0. `src/peep/revision/runtime.py`: a run's planner version is compared with
section E.

**Evaluator (OI-064).** `evaluator/engine.py` 1.1.0: `_logic` / `_decided` keep only the envelope aggregations of the
deciding arguments of `and` / `or` / `implies`; `Evaluation.deciding`, `ConstraintResult.deciding_branches`;
`PeepEvaluator(deciding_branches=False)` is the 1.0.0 behaviour. Contract:
`contracts/schemas/domain/evaluation_result.schema.json` gains the two optional fields.

**Method packages (S3-METH-A).** Eleven frozen kernels in `src/peep/analysis/methods/kernels/` (the nine drafts of
`tasks/S3-entry/draft_kernels/` byte for byte — checked with `cmp` — plus `eff_stage_v1_0_0.py` and
`eff_chain_v1_0_0.py`). Packages in `packages/fixtures/`: `methods.ac@1.0.0`, `methods.modindex@1.0.0`,
`methods.dclink@1.0.0`, `methods.rectifier@1.0.0`, `methods.efficiency@1.0.0`, `params.core@1.3.0` (31 new
definitions, none changed), `topo.inverters@2.5.0` (topology `inv.vsi2l/3w@1.4.0`, eight new analysis bindings),
`topo.dclinks@1.1.0` (topology `dcl/2w@1.1.0`, two analysis bindings).

**Found and fixed on the way.** CL-S3PLAN-001: a NaN could be entered as a parameter value and the next run failed
with an internal error; it is now refused at entry (`src/peep/parameters/service.py::_check_value`).

No database migration. No API route or response model changed (the OpenAPI file is unchanged and equals the served
schema); new information travels in existing free-form fields: `runtime_manifest.planner`, `.plan_version`; evidence
document `plan.plan_version`, `plan.methods[].depends_on`; result `explanation.deciding_branches`, `.warnings`;
replay run report `plan_version`.

## 2. Acceptance criteria

| # | Criterion | Status | Proving test (through the API unless said otherwise) |
|---|---|---|---|
| 1 | Chain executes in dependency order whatever the binding-key order | MET | `tests/db/test_s3plan_api.py::test_the_chain_runs_in_dependency_order_and_gives_the_worksheet_values` (shipped keys, and a FIXTURE topology whose keys sort fully against the dependency); `::test_methods_without_a_dependency_run_in_binding_key_order_and_the_plan_hash_covers_the_order`; planner alone: `tests/analysis/test_planner.py` |
| 2 | Undeclared cycle between two FIXTURE methods refused with DEPENDENCY_CYCLE; no output written | MET | `test_s3plan_api.py::test_an_undeclared_cycle_is_refused_with_dependency_cycle_and_nothing_is_written` (409, members named, zero rows in six tables, freeze refused on P1); positive control `::test_without_the_second_method_the_same_design_runs` |
| 3 | Every worksheet vector through the kernel, package load and an API run | MET, with two stated forms: TV-G01-004 is run as P = 125 kW at PF 1 (N-09); TV-G01-N3 (NaN) is INVALID_INPUT in the kernel and at package load (as a non-number), and through the API a NaN is refused at entry (N-12) | Kernel: `tests/analysis/methods/test_s3_scalar_methods.py::test_every_package_vector_passes_through_the_kernel` (60 vectors), `::test_g01_values_are_the_worksheet_reference`, `::test_g02_…`, `::test_g03_g04_chain_…`, `::test_tv_g03_003_…`. Load: `::test_each_package_loads_with_its_vectors_checked`, `::test_a_wrong_vector_or_a_changed_kernel_hash_is_refused_at_load`; every API test publishes the packages through the loader. API run: `test_s3plan_api.py::test_g01_vectors_through_an_api_run`, `::test_g02_vectors_through_an_api_run_and_the_rectifier_gives_the_dc_voltage`, `::test_g03_vectors_through_an_api_run`, and criterion 4's test for TV-G03-002 and m = 0.9036 |
| 4 | Chained example 146.44 A, m 0.9036, 82.75 A, 102.7 W | MET | `test_s3plan_api.py::test_the_chain_runs_in_dependency_order_and_gives_the_worksheet_values` (rounded values, and equality with the worksheet reference implementation to 1e-12) |
| 5 | UNKNOWN PF → UNKNOWN_INPUT down the chain; m > 1 → MODEL_NOT_APPLICABLE | MET | `test_s3plan_api.py::test_unknown_pf_is_unknown_down_the_chain_and_m_above_one_is_not_applicable`; kernel: `test_s3_scalar_methods.py::test_unknown_power_factor_is_unknown_input_never_one`, `::test_m_above_one_is_model_not_applicable_for_the_ripple_closed_form` |
| 6 | Replay of a frozen revision with the chain gives identical hashes; integrity checks cover the new rows | MET | `test_s3plan_api.py::test_replay_of_a_frozen_revision_with_the_chain_gives_identical_hashes`; `::test_the_integrity_checks_cover_the_rows_of_the_chain` (changed, forged, deleted row); risk 1: `::test_a_run_stored_in_the_s2_plan_format_still_replays_with_identical_hashes`; risk 2: `::test_publishing_the_s3_packages_does_not_disturb_a_revision_pinned_to_the_old_versions` |
| 7 | pytest with the database and ruff pass; OpenAPI file equals the served schema | MET: 2479 passed, 267 skipped, 0 failed; ruff (CI scope) clean; OpenAPI file unchanged | `tests/api/test_api_contract.py::test_openapi_file_equals_the_served_schema` (file not changed) |
| 8 | RESULT with checklist and self-check; independent review until ACCEPT | Report: this file. Review: **not done** — it is the next step and is not the author's to do | — |

## 3. Requirement checklist (source rule → code → test)

| Source rule (quoted) | Code | Test | Status |
|---|---|---|---|
| D.11.2 "bindings = resolved_method_bindings(R) # lockfile C" | `runs._resolutions`, `planner.nodes_of` | `test_the_chain_runs_…` | MET |
| D.11.2 "for i in m.inputs_bound(snapshot): edges.add(i -> m)"; packet "produced by another resolved method on the same bindable" | `planner.plan` (edges by `definition@path`) | `test_planner.py::test_an_edge_needs_the_same_bindable_not_only_the_same_definition`, `::test_dependency_order_whatever_the_key_order_and_the_input_order` | MET |
| D.11.2 "sccs = tarjan(nodes, edges)" | `planner._tarjan` | `test_planner.py::test_three_member_cycle_and_two_cycles_are_all_named`, `::test_random_acyclic_graphs_…` | MET |
| D.11.2 "for c in sccs where \|c\| > 1 or has_self_loop(c): if not all(n.coupling_declared(c.group_id) …): raise DEPENDENCY_CYCLE(c)" | `planner.plan` (cycles), `runs.cycle_refusal`, `RunServiceImpl.start` | `test_an_undeclared_cycle_is_refused_…`; `test_planner.py::test_a_method_that_reads_its_own_output_is_a_cycle` | MET |
| D.11.2 "replace c by SolverGroup(c, …)" | Not built (packet: out of scope, S3-THERM). Seam: `planner.declared_group`, `Step.kind` | `test_planner.py::test_no_declared_solver_group_yet` | OUT OF SCOPE (packet) |
| D.11.2 "order = topological_sort(condensed_graph)"; packet "ties by binding key" | `planner.plan` (Kahn with a heap on the smallest member key) | `test_planner.py::test_independent_methods_run_in_binding_key_order`; `test_methods_without_a_dependency_…` | MET |
| D.11.2 "queue = O … m = producer_of(q) … raise METHOD_BINDING_UNRESOLVED(q)"; "app = evaluate_applicability(m, snapshot)" | Different by decision N-01: all planned analyses; a missing producer is UNKNOWN_INPUT; applicability not evaluated (no manifest declares one) | `test_without_the_second_method_the_same_design_runs` (UNKNOWN_INPUT, not a refusal) | DIFFERENT — RC-090, owner question N-01 |
| D.11.2 "return Plan(order, contexts=…, hash=H(snapshot, bindings, E))"; packet "order recorded in the plan document and plan hash" | `runs.plan_document` v2, `planner.order_document` | `test_the_chain_runs_…` (evidence `plan.methods`), `test_methods_without_a_dependency_…` (hash changes) | MET |
| D.11.3 "An output is UNKNOWN_INPUT if any required input is UNKNOWN in that context" | `runs._combine` | `test_unknown_pf_is_unknown_down_the_chain_…` | MET |
| D.11.3 "It is ERROR if any input is ERROR or NOT_CONVERGED" | `runs._combine` (upstream code passed on) | same test (MODEL_NOT_APPLICABLE reaches the ESR loss with its origin) | MET with RC-091 (no code ERROR) |
| D.11.3 "It is OUT_OF_MODEL_RANGE if computed outside the validity domain: the value is kept, and the flag propagates to dependents as a warning"; "check_validity_domain(node, ctx)" | `runs._combine` (validity domain, flagged inputs), `run_plan` (flag binding), `check_rules` (`warnings`), `warning_reasons` | `test_an_out_of_model_range_value_is_kept_passed_on_and_the_rule_carries_the_warning`; negative: `test_inside_the_model_range_there_is_no_flag_and_no_warning` | MET (OI-066); verdict question OI-077 |
| DR-054 item 2 "a top-level aggregation in a logic branch that did not decide the result is still named; deciding-branch tracking comes with … (OI-064)" | `evaluator/engine.py::_logic`, `_decided` | `tests/analysis/evaluator/test_deciding_branch.py` (13 cases with the 1.0.0 result next to each); API: `test_the_governing_context_is_the_one_of_the_branch_that_decided` | MET (OI-064) |
| DR-062 item 2 "A replay on software that differs from section E still runs, lists every version difference, and passes only when the outputs match the stored output hashes or lie within the … tolerance" | `runs.replay_run` (plan format of the run), `runtime.run_runtime_differences` | `test_a_run_stored_in_the_s2_plan_format_still_replays_with_identical_hashes` | MET |
| D.3.2 "Each one is typed by parameter definition, binding … and value form. Global keys are not allowed (C-4)" | Package files; checked by `methods/catalogue.py::semantic_errors` (unchanged) | `test_each_package_loads_with_its_vectors_checked` | MET |
| D.3.2 "Test vectors: Normal, boundary, negative, dimensional-mutant and singular cases, with independent reference results" | Vectors in the five packages: normal and negative for every method, boundary where G gives one (m = 1, PF 0) | `test_every_method_has_source_vectors_or_derived_ones_and_a_negative_vector` | PARTLY: no dimensional-mutant vectors (the vector format carries bare numbers in the manifest unit; the dimension check is the loader's). Stated, not built |
| D.3.2 "Validity domain: Per-input ranges; checked per context; violations flagged OUT_OF_MODEL_RANGE (result kept but marked, never silently clamped)" | `runs._combine`. The eleven manifests declare no validity domain: Part G gives their limits as errors (item 10), which the kernels return | `test_an_out_of_model_range_value_…` (FIXTURE domain), `test_values_outside_the_hard_limits_are_param_range_violation` | MET |
| G-01 item 10 "`PARAM_RANGE_VIOLATION` (PF ≤ 0, PF > 1, V ≤ 0), `INVALID_INPUT` (NaN), `UNKNOWN_INPUT` (missing PF; never default to 1.0)" | `ac_three_phase_current_v1_0_0.py`, `ac_three_phase_power_v1_0_0.py` | `test_g01_vectors_through_an_api_run`; `test_unknown_power_factor_is_unknown_input_never_one`; `test_values_outside_the_hard_limits_…` | MET |
| G-01 item 5 "P [W], V_LL [V], PF [1] or S [VA] → I_L [A], S [VA], Q [var]" | Two methods; no S-input form; Q in VA | vectors TV-G01-004, TV-G01-S3A-11…13 | MET with N-08, N-09 (RC-092) |
| G-02 equations "V_d0 = 3√2/π·V_LL, V_d = V_d0 − 3ωL_c/π·I_d, V̂ = √2·V_LL"; item 10 "MODEL_NOT_APPLICABLE for discontinuous conduction (to be detected from the load)" | `rec_six_pulse_diode_v1_0_0.py`, `rec_six_pulse_with_overlap_v1_0_0.py` | `test_g02_vectors_through_an_api_run_…`, `test_g02_values_are_the_worksheet_reference` | MET for the equations. Discontinuous conduction is **not detected** (no load model); stated in both manifests' assumptions |
| DR-058 item 1 "`port.dc_bus.v_dc` stays DERIVED and gets its method with the rectifier / DC-source work (G-02, S3)" | `methods.rectifier` output `v_d` → `port.dc_bus.v_dc` | `test_g02_vectors_…` (definition of the output; `mod.index` reads it) | MET (Q-12), FIXTURE placement (N-05) |
| G-03 item 10 "`MODEL_NOT_APPLICABLE` if m > 1 for the SPWM closed form" | `ripple_dc_current_2l_v1_0_0.py` | `test_unknown_pf_is_unknown_down_the_chain_and_m_above_one_is_not_applicable`; `test_m_above_one_…` | MET |
| G-03 item 11 "closed form vs independent numerical oracle at five (m, PF) points, all within 1 %" | vectors TV-G03-002, TV-G03-003-1…4 (expected values from the oracle) | `test_tv_g03_003_closed_form_within_one_percent_of_the_numerical_oracle`, `test_g03_vectors_through_an_api_run` | MET |
| G-03 "ESR depends on frequency and temperature (data requirement)" | ESR is an entered input; no value shipped | `test_the_chain_runs_…` (FIXTURE 15 mΩ entered by the test) | MET (no data invented) |
| G-04 "At V_dc = 750 V, m = 0.9036" | `mod_index_v1_0_0.py` | vector TV-G04-M-750; `test_the_chain_runs_…` | MET |
| G-12 "η = P_out/P_in, P_loss = P_in − P_out, η_chain = Π η_i"; "efficiencies are INPUT/ASSUMED with provenance" | `eff_stage_v1_0_0.py`, `eff_chain_v1_0_0.py` (cumulative form) | `test_stage_and_chain_efficiency_through_an_api_run`, `test_g12_chain_is_the_worksheet_product` | MET with N-06; `eff.weighted` not built (packet scope names `eff.stage`, `eff.chain`) |
| Packet "New parameter definitions in a new `params.core` version … without disturbing revisions pinned to old versions" | Package files | `test_publishing_the_s3_packages_does_not_disturb_…`; `tests/contracts/test_shipped_packages.py::test_output_frequency_is_not_an_operating_variable_of_the_newest_parameter_package` (no existing definition changed) | MET |
| CLAUDE.md "Never invent manufacturer data … Test data are labelled FIXTURE" | Package labels; vector `source` texts; test docstrings | `test_every_method_has_…` (every vector names its source); `test_publishing_…` (catalogue `fixture` flag) | MET |
| CLAUDE.md "UNKNOWN is never defaulted" | kernels; `_combine` | `test_unknown_pf_…`, `test_stage_and_chain_efficiency_…` (unknown upstream efficiency) | MET |

## 4. Author self-check (tasks/README.md, mandatory before review)

1. **Requirements against their source text.** Done: section 3 quotes each clause. Three places where the build differs
   from the text are register rows RC-090, RC-091, RC-092 and owner questions N-01…N-06, not "gaps". One requirement
   cannot be met by the author: acceptance 8 "independent review until ACCEPT".
2. **Claims against code and tests, line by line.** Done on the final tree; every test named above exists under that
   name, or — where a name is shortened with "…" — exactly one test starts with the shortened name (checked by a
   script against the test files). Counts: 60 package vectors, 31 new definitions,
   eleven methods, eight + two analysis bindings.
3. **Tests through the real public path.** The acceptance tests are HTTP requests against PostgreSQL through the API
   app as the `peep_app` login (`tests/db/test_s3plan_api.py`); packages are published by the knowledge loader, as in
   every earlier task (there is no publication route). Exceptions, stated: declaring six terminals NOT_CONNECTED uses
   the structure service (S2ST-N-04: no route exists); the format-1 run of the legacy replay test is produced by
   setting `runs.PLAN_VERSION` to 1 for one request, and its three hashes are compared with the hashes the S2-ST
   software itself produced (commit 7eb14de, run in a separate worktree); the tamper statements write to the database
   directly, as tampering does. Fixes proved by a failing test without them — mutations run by the author:
   each of these eight changes was made to the code alone and made the named test fail, then was undone:
   replay ignores the stored plan format (`test_a_run_stored_in_the_s2_plan_format_…`); methods run in binding-key
   order (`test_the_chain_runs_…`); a cycle is not refused (`test_an_undeclared_cycle_is_refused_…`);
   OUT_OF_MODEL_RANGE bound without its value (`test_an_out_of_model_range_value_…`); output rows left in execution
   order (`test_replay_of_a_frozen_revision_…`); NaN accepted at entry (`test_g01_vectors_through_an_api_run`); the
   evaluator names the first aggregation evaluated (`test_the_governing_context_is_the_one_of_the_branch_that_decided`);
   an upstream error is not combined (`test_unknown_pf_is_unknown_down_the_chain_…`).
4. **Owner decisions word for word.** DR-055 item 2 (methods DRAFT until the owner publishes): all eleven are DRAFT.
   DR-058 item 1 (v_dc gets its method with the rectifier work): done. DR-058 item 3 (no run on a FROZEN revision
   except replay): unchanged. DR-061: review by an independent agent — not done by the author. DR-062 item 2: replay
   on different software runs and lists the difference: tested. No owner decision was needed and missing; all new
   choices are PROPOSED.
5. **Defect classes swept.**
   - *Order-dependence on binding keys* (the class this task removes): `grep -n "sorted\|ORDER BY" src/peep/analysis/runs.py`
     — the remaining sorts are of stored rows and documents (deterministic output), not of execution. The stored output
     rows are sorted by analysis after execution, because the S2-ST integrity check rebuilds them in that order; without
     that sort every replay of a chain was an integrity failure (found by `test_replay_of_a_frozen_revision_…`).
   - *Non-finite numbers at entry* (CL-S3PLAN-001): parameters fixed; requirements already refuse them
     (`revision/requirements.py`); AI proposals pass through the same `_check_value`. Envelope variables are stored as
     JSON and are not read by a run; a NaN there was not examined in this task.
   - *Duplicate helper definitions*: `method_bind` / `resolve_bind` exist once (`planner.py`); `allocations.py` and
     `runs.py` import them.
   - *Version strings in tests*: `grep -rn "1.2.0" tests` — three assertions on "newest params.core" updated to 1.3.0.

## 5. New items (all PROPOSED)

| ID | Item | Where |
|---|---|---|
| DR-065 | Design record of this task | `docs/adr/DR-065.md`, register |
| RC-090 | D.11.2: planning from planned analyses; no refusal for a DERIVED input without producer; applicability not evaluated | register |
| RC-091 | D.11.3: no code ERROR; upstream code passed on; OUT_OF_MODEL_RANGE on dependents | register |
| RC-092 | Form and placement of the scalar methods (rectifier and ESR at the inverter DC port, cumulative `eff.chain`, no S-input form, var in VA) | register |
| OI-064, OI-066 | CLOSED — PROPOSED | register |
| OI-076 | Values do not travel between stages along port bindings | register |
| OI-077 | Verdict when a rule rests on an OUT_OF_MODEL_RANGE value | register |
| CL-S3PLAN-001 | NaN accepted at parameter entry; fixed | `parameters/service.py`, `test_g01_vectors_through_an_api_run` |
| N-01…N-12 | Owner questions in plain language | `DECISIONS.md` |

## 6. Extension points for the parallel S3 tasks

| Task | Where to attach | Note |
|---|---|---|
| S3-THERM (solver groups) | `planner.declared_group(members)` returns the group id of a declared cycle; `planner.Step.kind == "SOLVER_GROUP"`; `runs.run_plan` dispatches on `step.kind` (today: only METHOD; anything else fails the run). The method schema needs the `coupling` field of D.3.1 | A declared group must also enter `planner.order_document` (already writes `step_kind`, `group_id`) |
| S3-COMP (components, lockfile D) | Inputs are gathered in `runs.gather_inputs` (bindings and `sources`) before planning; a spec fact read-through adds bindings there with a `sources[key] = {"component": …}` entry. A manifest input with `source: component_curve` has no `definition`: `planner.nodes_of` already skips inputs without one; `runs.run_plan` builds kernel inputs per manifest input (`keys`, `raws`, `kin`) | `MISSING_COMPONENT_DATA` fits `_combine` as an upstream error code. Section D pins should enter `plan_document` (new plan version 3, replayed by format) |
| S3-MAG (magnetics, filter) | New kernels in `methods/kernels/`, packages like `methods.dclink@1.0.0.json`, bindings in a new topology version; iterative kernels still return `(outputs, status)` per context | `OUT_OF_MODEL_RANGE` with a value kept is handled by `run_plan`; a kernel may return it directly |
| S3-ENV (generated operating points) | The run reads the contexts in `runs.gather_inputs` (`op_keys`) and loops `ctx_list` in `run_plan`; kernels are already vectorised over contexts. The planner does not depend on contexts | Stable context keys are all the run needs |
| S3-IMP (impact, staleness) | `planner.Plan.edges` (producer, consumer, binding), `Plan.producers`, `Node.inputs`, `Node.outputs`; the per-method dependency list is stored in every run's evidence (`plan.methods[].depends_on`); input fingerprints per node can be hashed from `Node.inputs` over `inputs.raw` | `runs.snapshot` / `stale_list` stay the per-run check |

## 7. Not done, and why

- **Independent review** (acceptance 8, lifecycle steps 6a–7): the author cannot review his own work.
- **Solver groups, capability matching, component data, UI**: out of scope of the packet.
- **Dimensional-mutant vectors** (D.3.2): not expressible in the S2 vector format; the loader checks dimensions.
- **Discontinuous conduction detection** (G-02 item 10): needs a load model; stated in the manifests.
- **`eff.weighted`, `rec.afe_boost`, `dc.min_voltage_3l`**: not in the packet's method list.
- **Runs stored by planner 1.0.0** (before S2-ST) are not made replayable (S2ST-N-07 stands; N-04).
- **No pull request** was opened and the handoff and dashboard files were not touched, as instructed.
