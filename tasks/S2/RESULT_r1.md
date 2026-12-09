# S2 stage review — result, round 1 (response to `REVIEW_claude_S2ST_r1.md`)

| Field | Value |
|---|---|
| Task ID | S2-ST (fix branch of the S2 stage review, DR-061) |
| Round | 1 |
| Branch / commits | `task/S2-ST`; code and tests `c555656`, registers and process files `fcc0014`; this report and `DECISIONS.md` in the commit after them |
| Review answered | `tasks/S2/REVIEW_claude_S2ST_r1.md` — REWORK_REQUIRED: 4 MAJOR, 7 MINOR, 1 OBSERVATION |
| status | COMPLETED for what the brief asked to build; 5 test items DEFERRED to S3 in writing; **every owner decision D-1…D-7 is still open** — everything below marked PROPOSED was built to the reviewer's recommended option and is not approved |
| Tests on the final tree | `2323 passed, 267 skipped in 292.21s (0:04:52)` (baseline on `main`: 2278 passed, 267 skipped); `ruff check src tests migrations`: `All checks passed!`; UI `Test Files 5 passed (5)`, `Tests 31 passed (31)`, `tsc=0`, `eslint=0` |

## 0. What the owner should read first

1. **The S2 reference design is now INCOMPLETE, not FEASIBLE.** AIB Rev 1.1 §6.2 says: "INCOMPLETE — Assessment ran,
   but at least one required element is missing: a structural finding (CV-02, STRUCTURE_UNDETERMINED), an unresolved
   method binding, a HARD constraint with result UNKNOWN or ERROR, or a required context not evaluated". The reference
   inverter has six open CV-02 findings (the case-temperature terminal `TH_CASE` of each of the six switches is in no
   net and not declared NOT_CONNECTED). Its rule TC-05 still passes (1 PASS), but the verdict is INCOMPLETE with six
   reason lines; a WORKING freeze records the assessment as UNKNOWN; the RELEASE check now fails P8 as well as P1, P6
   and P9. The chain requirement → run → evidence → WORKING freeze → replay still holds end to end for it
   (replay REPRODUCED).
2. **It becomes FEASIBLE when those six terminals are declared NOT_CONNECTED** (tested, same chain, P8 passes).
   There is no web route for that declaration today, only the internal service (proposal S2ST-N-04).
3. **The eight unbound ports (PORT_UNBOUND) do not make it INCOMPLETE.** AIB §6.2 names CV-02 and
   STRUCTURE_UNDETERMINED only; PORT_UNBOUND is the project's own addition to freeze condition P6 (GC-08). It still
   fails P6 for a RELEASE freeze.
4. **A FEASIBLE verdict covers the allocated rules only.** On the reference inverter the mandatory rule TC-06 is not
   evaluated; the run, the freeze result and the release check now say so. Difference from AIB §6.2: register RC-087.
5. Seven decisions (D-1…D-7) and nine new proposals (S2ST-N-01…09) wait for you in `tasks/S2/DECISIONS.md`.

## 1. Findings and fixes

Status words: ACCEPTED = the finding is right and fixed; DEFERRED = moved to a named stage in writing. "PROPOSED"
after a status means the fix follows a recommended option that the owner has not yet approved.
Test names without a path are in `tests/db/test_s2st_api.py`.

| ID | Sev. | Response | What changed | Proving test(s) |
|---|---|---|---|---|
| PR-S2ST-001 (a) N-14 | MAJOR | ACCEPTED — PROPOSED (D-1 b) | `wp2.revision_milestone` (migration 0014); `RevisionServiceImpl.record_milestone` / `list_milestones` (`src/peep/revision/service.py`), port `src/peep/revision/milestones.py`; routes `POST` / `GET /revisions/{id}/milestones`; WP3 refuses a write to a value whose lock stage is at or before the recorded milestone with LOCK_STAGE_PASSED (`src/peep/parameters/service.py::_write`). Source: S1 §7.2 I-1 "record_milestone(rev, lock_stage) — DRAFT (S2) — Milestone row; values locked at or before it need a change request — LOCK_STAGE_PASSED"; AIB §8.2 | `test_t2_19_after_requirements_baseline_a_value_locked_at_that_stage_refuses_a_change`; negatives `test_n14_only_values_locked_at_or_before_the_milestone_are_refused`, `test_n14_a_milestone_is_recorded_once_in_order_on_a_draft_only`, `test_n14_a_newer_definition_version_does_not_get_round_the_lock` |
| PR-S2ST-001 (c) N-12 part a | MAJOR | ACCEPTED — PROPOSED (D-1 b) | New package `packages/fixtures/params.core@1.2.0.json` without `f_out` in `operating_variables` (1.0.0 and 1.1.0 are published and stay as they are). The operating variables a context may carry are those of the newest visible parameter package (`_operating_variables`). No test or fixture used `f_out` as an operating variable (swept: `grep -rn f_out`), so none had to change | `test_t2_18a_output_frequency_is_not_an_operating_variable` (with the positive control `power_factor`), `test_n12a_the_newest_parameter_package_decides_the_operating_variables`, `tests/contracts/test_shipped_packages.py::test_output_frequency_is_not_an_operating_variable_of_the_newest_parameter_package` |
| PR-S2ST-001 (g) P-24 | MAJOR | ACCEPTED — PROPOSED (D-1 b; shapes S2ST-N-02, -03) | `wp2.evidence_link` and `wp5.constraint_definition_version` (migration 0014; forced RLS, tenant policy, insert-only, TRUNCATE guard). The run writes one link per method output and rule result (element path, element kind, context) and the definition version each result was evaluated with; `GET /runs/{id}/evidence` returns `links`. Rev 3.0 names both tables without columns, so every column is NEW | `test_t2_11_evidence_links_to_the_result_the_element_path_and_the_context`; negative `test_the_new_tables_are_tenant_isolated_insert_only_records` |
| PR-S2ST-001 (b) N-15, (c) N-12 part b, (d) P-16, (e) N-09 Tj half, (f) P-21 | MAJOR | DEFERRED to S3 — PROPOSED (D-1 b) | Register rows OI-068 (N-15), OI-069 (N-12 b), OI-070 (P-16), OI-071 (N-09 Tj), OI-072 (P-21), each gate S3, status "OPEN — PROPOSED deferral"; listed in `DECISIONS.md` D-1 and in §2 below | registers-in-sync tests |
| PR-S2ST-002 | MAJOR | ACCEPTED — PROPOSED (D-2: a + b) | `src/peep/analysis/runs.py`: `assess` is INCOMPLETE for an unresolved analysis of the plan and for open CV-02 / STRUCTURE_UNDETERMINED findings (WP4A port `assessment_findings`), each with a reason line; `coverage` lists the HARD rules of the pinned topologies without a constraint instance — on the run document (`outputs.assessment.coverage`), the run response (`assessment_coverage`, a NOTE finding), the freeze result (`assessment_basis`, a P5 line) and the release check (P8 finding). `wp2.assessment_record.coverage` (0014). RC-087 records the remaining difference | `test_t2_17_an_unresolved_analysis_in_the_plan_makes_the_assessment_incomplete`, `test_open_cv02_findings_make_the_assessment_incomplete_and_port_unbound_does_not`, `test_structure_undetermined_makes_the_assessment_incomplete`, `test_a_hard_fail_is_infeasible_whatever_else_is_missing`, `test_the_verdict_says_it_covers_allocated_rules_only`; reference design: `test_s2rel_api.py::test_xs2_requirement_run_evidence_working_freeze_release_refusal_replay` and `test_s2runb_api.py::test_requirement_to_run_to_evidence_to_freeze`, each run twice (as built: INCOMPLETE; terminals declared: FEASIBLE) |
| PR-S2ST-003 | MAJOR | ACCEPTED — PROPOSED (D-4 c) | Parameter definitions may declare `validity` (`contracts/schemas/domain/parameter_package.schema.json`, `src/peep/parameters/definitions.py`); `params.core` 1.2.0: `port.ac_3ph.v_ll_rms_required` > 0, `inv.vsi2l.stage.headroom` ≥ 0 (the limits of the `dc.min_voltage_2l` validity domain). Entry outside the range → 422 PARAM_RANGE_VIOLATION (WP3 `_check_value`, also when an older definition version is named); a requirement value is checked when it is allocated and when an allocated requirement is edited (`allocations.py`, `requirements.py`); a rule that reads an out-of-range value is ERROR with PARAM_RANGE_VIOLATION, so the assessment is INCOMPLETE (`runs.py::check_rules`) | Probe 1: `test_a_rule_reading_an_out_of_range_headroom_is_error_and_the_assessment_incomplete`; probe 2: `test_a_rule_reading_an_out_of_range_requirement_is_error_and_the_freeze_is_refused`; entry: `test_out_of_range_values_are_refused_at_entry`, `test_a_requirement_value_allocated_to_an_input_obeys_the_input_range` |
| PR-S2ST-004 | MAJOR | ACCEPTED — PROPOSED (D-3 a) | `runs.py`: before a run is re-run, `stored_result_findings` rebuilds the output document from `wp5.run_output`, `wp5.constraint_result`, `wp2.assessment_record` and compares its hash with `calculation_run.output_hash`; WP2's `verified_run_document` checks the artefact (evidence names the run's artefact, bytes give the sha256, embedded hashes and recomputed output hash are the run's); evidence links and definition versions are compared too. Any finding → run result INTEGRITY_FAILURE → `RevisionServiceImpl.replay` stores the report, quarantines, writes `SECURITY:LOCKFILE_INTEGRITY_FAILURE`, answers 409 (`_quarantine`, the same code path as N-03/N-04). REPRODUCED_WITHIN_TOLERANCE is reached only after the stored rows gave the stored hash. Replay report: new flag `integrity.stored_results_ok` (also on the Replay screen) | Probes 1–4: `test_a_changed_stored_method_output_is_an_integrity_failure_not_reproduced`, `test_changed_rule_results_and_assessment_are_an_integrity_failure`, `test_a_rewritten_evidence_artefact_with_a_matching_sha256_is_an_integrity_failure`, `test_a_changed_stored_output_hash_is_an_integrity_failure_not_within_tolerance`; also `test_bytes_that_do_not_match_the_artefact_sha256_are_an_integrity_failure`, `test_changed_evidence_links_or_definition_versions_are_an_integrity_failure`, `test_a_result_stored_before_migration_0014_is_still_verified`, `test_json_documents_round_trip_for_the_hash`; genuine recomputed difference still within tolerance: `test_s2rel_api.py::test_a_difference_within_the_method_tolerance_is_reproduced_within_tolerance` |
| PR-S2ST-005 | MINOR | ACCEPTED | **Correction of a claim** (earlier reports are not edited): `tasks/S2-RUN/RESULT_b_r2.md` line 29 says acceptance 3 of the S2-RUN packet ("the five TC-05 result states appear in stored results") is "Met". It was PARTIAL: four states (PASS, FAIL, UNKNOWN, ERROR) were stored; NOT_APPLICABLE existed only in evaluator unit tests. Now a FIXTURE rule with an applicability (TC-95, a copy of TC-05 that applies only for SPWM; not a rule of any source) stores a NOT_APPLICABLE row that is read back through the API. The shipped TC-05 itself still has no applicability (S2M-N-03, owner-approved), so "TC-05 with all five states" is met for the stored-result path, not for the shipped rule | `test_a_not_applicable_rule_result_is_stored_and_read_back` |
| PR-S2ST-006 | MINOR | ACCEPTED — PROPOSED (D-4) | OI-065 built: the run checks every `port:NAME` bind of a method's inputs and outputs against the ports of the stage object; a wrong name fails the run (`FAILED`, finding with PATH_NOT_FOUND) (`runs.py::_bad_port`). Register: OI-065 CLOSED — PROPOSED; OI-064 and OI-066 re-gated to S3 (PROPOSED); OI-063: mechanism built, **not closed** — no `derating.k_v` definition exists in any package, so its range 0 < k_v ≤ 1 is declared when the definition arrives (re-gated S3) | `test_a_method_bind_to_a_port_the_stage_does_not_have_fails_the_run`, control `test_a_method_bind_to_an_existing_port_runs` |
| PR-S2ST-007 | MINOR | ACCEPTED — PROPOSED (D-5 a) | Register row RC-088 (N.2 example body `revision_token` + `impact{}` vs the contract: token in the ETag header only; impact summary with the S3 impact engine). No code | registers-in-sync tests |
| PR-S2ST-008 | MINOR | ACCEPTED — PROPOSED (D-7) | `tasks/README.md` and `tasks/templates/REVIEW_TEMPLATE.md` state DR-061; the Codex text is struck through, not deleted. `tasks/HANDOFF.md` not touched (the lead author rewrites it; its two stale lines remain open for him) | — |
| PR-S2ST-009 | MINOR | ACCEPTED | `RevisionServiceImpl.list_replays` checks the revision first: 404 REVISION_NOT_FOUND for a missing or another tenant's revision | `test_the_replay_list_of_a_missing_or_foreign_revision_is_not_found`; sweep `test_every_get_route_answers_404_for_an_unknown_id` |
| PR-S2ST-010 | MINOR | ACCEPTED | Trigger `tr4_no_result_when_frozen` (0014) on `wp5.calculation_run`, `wp5.run_output`, `wp5.constraint_result`, `wp2.assessment_record`, `wp2.evidence`, `wp2.evidence_link`: an insert for a FROZEN or SUPERSEDED revision is REVISION_FROZEN. DR-058 item 3: "none on a FROZEN revision except replay"; replay writes its report only (DR-063 item 3) and is unaffected; the freeze names the latest run while the revision is IN_REVIEW | `test_the_database_refuses_run_records_for_a_frozen_revision` (as `peep_wp5` and `peep_wp2`; IN_REVIEW insert still allowed; freeze names the latest run; replay afterwards works and writes no run) |
| PR-S2ST-011 | MINOR | DEFERRED — PROPOSED (D-6 b) | No UI screens built. `DECISIONS.md` D-6 proposes UI-02 (requirements, allocations, analysis plan and method resolution, run + results + assessment, evidence, release check, operating points) as the first build task after the S2 exit | — |
| PR-S2ST-012 | OBS | ACCEPTED | `tr_truncate_forbidden` on `wp2.lockfile_runtime_pin` (0014) | `test_section_e_cannot_be_truncated`; sweep `test_every_revision_scoped_s2_table_has_a_truncate_guard` |

"Fails without the fix": the new test file was run against the unfixed code (the tree of commit `16c6e1a`, with only
the new tests, the new package file and the schema copied in): 30 of 32 tests failed, 2 passed. The two that passed
are `test_a_not_applicable_rule_result_is_stored_and_read_back` (PR-S2ST-005 is a missing test, not a defect) and the
positive control `test_a_method_bind_to_an_existing_port_runs`. The three tests added after that run
(`test_t2_01_…`, `test_n14_a_newer_definition_version_…`, and the two package tests in `tests/contracts`) were not run
against the unfixed code.

## 2. S1 Rev 0.2 §8.2 — T2-01…T2-23 → test or deferral

| S1 test | Source | Status | Test (file::name) or deferral |
|---|---|---|---|
| T2-01 | P-03 | MET | `tests/db/test_s2st_api.py::test_t2_01_publishing_newer_packages_leaves_a_frozen_revision_unchanged` (new) |
| T2-02 | P-04 | MET for A–C and E; D is empty until S3 (no component assignments) | `tests/db/test_s2meth_api.py::test_plan_resolve_pins_section_c_and_freeze_passes`; `tests/db/test_s2rel_api.py::test_xs2_requirement_run_evidence_working_freeze_release_refusal_replay` |
| T2-03 | P-18 | MET | `tests/db/test_s2meth_api.py::test_method_catalogue_lists_the_shipped_method_with_fidelity_and_status`; `tests/analysis/methods/test_dc_min_voltage.py::test_shipped_method_package_is_valid_and_bound_to_its_kernel` |
| T2-04 | C-01 | MET | `tests/db/test_s2meth_api.py::test_resolve_needs_a_draft`, `::test_plan_writes_need_a_draft_and_a_current_version` |
| T2-05 | P-05, P-19 | MET with one difference: the run stores the plan hash (method@version and kernel hash per analysis) instead of resolution ids | `tests/db/test_s2runb_api.py::test_requirement_to_run_to_evidence_to_freeze` |
| T2-06 | P-16 | DEFERRED to S3 — PROPOSED | OI-070 (TC-03 on six switch positions needs device data and OBJECT-scoped instances) |
| T2-07 | P-17; OD-01 | MET in stored results; NOT_APPLICABLE with a FIXTURE rule, not the shipped TC-05 | PASS: `test_s2runb_api.py::test_requirement_to_run_to_evidence_to_freeze`; FAIL: `::test_a_hard_fail_is_infeasible_and_the_freeze_says_fail`; UNKNOWN: `::test_a_missing_operating_value_leaves_the_rule_unknown`; ERROR (V4 trigger): `::test_a_modulation_without_a_linear_form_gives_method_statuses_and_an_error`; NOT_APPLICABLE: `test_s2st_api.py::test_a_not_applicable_rule_result_is_stored_and_read_back` |
| T2-08 | N-09 | PARTIAL: TC-05 half MET; Tj-limit half DEFERRED to S3 — PROPOSED | `test_s2runb_api.py::test_a_missing_operating_value_leaves_the_rule_unknown`, `::test_an_unknown_requirement_gives_an_incomplete_assessment`; OI-071 |
| T2-09 | P-21 | DEFERRED to S3 — PROPOSED | OI-072 (staleness is per run today: `test_s2runb_api.py::test_a_run_goes_stale_when_an_input_changes`) |
| T2-10 | P-22 | MET; depending on the table the database answers RECORD_IMMUTABLE or RUN_IMMUTABLE, where S1 names RUN_IMMUTABLE (the test accepts both) | `test_s2runb_api.py::test_run_records_are_insert_only` |
| T2-11 | P-23, P-24 | MET — PROPOSED shape | `test_s2st_api.py::test_t2_11_evidence_links_to_the_result_the_element_path_and_the_context` |
| T2-12 | N-02 | MET | `test_s2rel_api.py::test_n02_stale_result_refuses_release_listing_p7_and_working_freeze_records_the_stale_list` |
| T2-13 | P-25 | MET | `test_s2rel_api.py::test_xs2_requirement_run_evidence_working_freeze_release_refusal_replay`; tolerance: `::test_a_difference_within_the_method_tolerance_is_reproduced_within_tolerance` |
| T2-14 | N-03 | MET | `test_s2rel_api.py::test_n03_tampered_package_hash_refuses_replay_quarantines_and_audits` |
| T2-15 | N-04 | MET | `test_s2rel_api.py::test_n04_altered_structure_hash_is_a_structure_mismatch_and_quarantines` |
| T2-16 | N-10 | MET | `test_s2rel_api.py::test_n10_a_newer_method_is_not_used_by_replay_and_only_a_new_draft_adopts_it` |
| T2-17 | N-11 | MET; the FIXTURE has two candidates for the DC-link analysis, not two conduction-loss methods (none exist yet) | `test_s2meth_api.py::test_auto_single_candidate_and_engineer_selection` (METHOD_BINDING_UNRESOLVED); `test_s2st_api.py::test_t2_17_an_unresolved_analysis_in_the_plan_makes_the_assessment_incomplete` (INCOMPLETE, no output) |
| T2-18 | N-12 | (a) MET; (b) DEFERRED to S3 — PROPOSED | (a) `test_s2st_api.py::test_t2_18a_output_frequency_is_not_an_operating_variable`; (b) OI-069 |
| T2-19 | N-14 | MET — PROPOSED reading (S2ST-N-01) | `test_s2st_api.py::test_t2_19_after_requirements_baseline_a_value_locked_at_that_stage_refuses_a_change` |
| T2-20 | N-15 | DEFERRED to S3 — PROPOSED | OI-068 |
| T2-21 | AIB §11 | MET; typed by the allocation code, there is no allocation-target rule table (as since S2-RUN-a) | `test_s2runa_api.py::test_direct_allocation_compiles_to_the_rule_with_the_requirement_as_input`, `::test_derived_allocation_compiles_a_checked_rule_on_the_method_output`; rejection: `::test_direct_allocation_refusals`, `::test_binds_must_reach_a_port_the_definition_applies_to` |
| T2-22 | AIB §6.2 | MET for the verdict rules; basis PARTIAL: the assessment names its run, and the run stores the lockfile, input-snapshot and plan hashes; a content hash exists only from the freeze on | `test_s2runb_api.py::test_an_unknown_requirement_gives_an_incomplete_assessment`, `::test_a_hard_fail_is_infeasible_and_the_freeze_says_fail`; `test_s2st_api.py::test_a_hard_fail_is_infeasible_whatever_else_is_missing` |
| T2-23 | AIB §17.5 | MET | `tests/db/test_s2rel_switching.py::test_t2_23_shoot_through_violates_the_interlock_and_the_other_states_satisfy_it`, `::test_t2_23_through_the_transitional_state_is_legal`, `::test_t2_23_a_direct_jump_between_p_and_n_fails` |

So "every test in §8.2 passes" (S1 §5, the S2 exit) does not hold yet: T2-06, T2-09, T2-20 and parts of T2-08 and
T2-18 are deferred, pending D-1.

## 3. Sweeps (defect classes across the codebase)

| Class | What was checked | Result |
|---|---|---|
| A list or read route that answers 200 for an unknown id (PR-009) | Every GET route with an id in its path, called with a random id (`test_every_get_route_answers_404_for_an_unknown_id`, 23 routes) | Only `/revisions/{id}/replays` did. All answer 404 now. Observation, unchanged: `GET /revisions/{id}/lockfile` answers 404 PATH_NOT_FOUND for an unknown revision (the others: REVISION_NOT_FOUND) |
| A value outside a method's declared validity domain reaches a rule (PR-003) | Every `validity_domain` entry of every shipped method against the newest shipped parameter definitions (`tests/contracts/test_shipped_packages.py::test_method_validity_limits_are_declared_on_the_newest_parameter_definitions`) | One method, two limits, both now declared. The other definitions of `params.core` carry no range: no source states one (not invented). `derating.k_v` (OI-063) is not defined in any package |
| Record tables writable for a frozen revision at database level (PR-010) | All RECORD tables | Guard added to the six run/result/evidence tables. Not guarded, on purpose: `wp2.replay_report`, `wp2.replay_quarantine` (replay must write them), `wp2.freeze_evaluation` / `freeze_check` (the service needs IN_REVIEW), `wp3.parameter_proposal` (no decision forbids a proposal on a frozen design) — S2ST-N-08 |
| Revision-scoped S2 table without a TRUNCATE guard (PR-012) | `pg_trigger` for every such table (`test_every_revision_scoped_s2_table_has_a_truncate_guard`) | Only `wp2.lockfile_runtime_pin` lacked it |
| Stored rows served or used without a hash check on replay (PR-004) | Every table a run writes | Covered now: run outputs, rule results, assessment (with coverage), artefact, evidence→artefact link, evidence links, constraint definition versions. **Not covered:** `wp2.evidence.fidelity` and `.status`, the freeze evaluation and its check rows, earlier replay reports, `calculation_run.findings` and `runtime_manifest`. Verification on read (D-3 option b) is not built |
| Operating variables a product does not vary (N-12 a) | `operating_variables` of `params.core` against AIB §9.1 | `f_out` removed. Load, input voltage, ambient and power factor are operating variables in AIB §9.1 (its envelope example); `v_battery`, `soc` and `overload_profile` were not checked against a source clause and stay as they are (the package labels the variable names FIXTURE) |
| A lock stage got round by another definition version (found while building N-14) | WP3 `_write` | A write with another version of the same definition used to add a second value row. Now one value per definition key, element and context (S2ST-N-09) |

## 4. New proposals (all PROPOSED; plain-language text and options in `DECISIONS.md`)

| ID | Proposal | Where built |
|---|---|---|
| S2ST-N-01 | A milestone belongs to one revision, is a record, is not copied to a child draft; LOCK_STAGE_PASSED also for recording a passed milestone and for entering a new value as already locked | `milestones.py`, `service.py`, `parameters/service.py` |
| S2ST-N-02 | Columns of `wp2.evidence_link` (path, kind, context key; no FK to content rows) | migration 0014, `revision/evidence.py` |
| S2ST-N-03 | `wp5.constraint_definition_version` is filled by runs, not at package publication | migration 0014, `runs.py` |
| S2ST-N-04 | A web route to declare a terminal NOT_CONNECTED (needed for a FEASIBLE reference design from the UI) | not built |
| S2ST-N-05 | `methods.modulation` 1.0.0 keeps requiring `params.core` 1.1.0; a design pins both versions; a draft that never re-enters a value keeps the old definitions (OI-073) | not built |
| S2ST-N-06 | The newest visible parameter package decides the operating variables; an older definition version is checked against the newest range at entry | `parameters/service.py` |
| S2ST-N-07 | Plan hash now covers structural findings, validity ranges and coverage; planner version 1.1.0; runs stored before are stale and designs frozen before replay with the software difference listed | `runs.py`, `plan.py` |
| S2ST-N-08 | Freeze evaluations, replay reports, quarantine rows and parameter proposals stay insertable for a frozen revision at database level | — |
| S2ST-N-09 | One value per definition key, element and context: a write with another definition version replaces the value in place | `parameters/service.py::_write` |

Also new and PROPOSED: register rows RC-087, RC-088, RC-089, OI-068…OI-073, DR-064 (`docs/adr/DR-064.md`); routes
`POST` / `GET /revisions/{id}/milestones`; API fields `RunOut.assessment_coverage`, `EvidenceOut.links`; replay
report flag `integrity.stored_results_ok` and run result `INTEGRITY_FAILURE`; schema field `validity`.

## 5. Where this differs from the brief, or could not be done as asked

1. **OI-063 is not closed.** The brief said to give `derating.k_v` its range "if that definition exists". It does
   not exist in any package. The mechanism is built and tested on two other definitions; the row is re-gated to S3.
2. **The requires-chain was not updated.** `methods.modulation` 1.0.0 is a published, immutable package; a version
   that requires `params.core` 1.2.0 would be a new method package with a new method version, which changes which
   methods a design can choose and the 1.0.0 version the tests and DR-055 name. Left as it is, reported as
   S2ST-N-05 / OI-073. `HASHES.json` lists no parameter package, so it did not change.
3. **The two tables had no specification to follow.** M_data, P_traceability and S1 Rev 0.2 name
   `wp2.evidence_link` and `wp5.constraint_definition_version` but give no columns. Built to the narrowest reading
   and recorded (RC-089, S2ST-N-02, -03).
4. **Test setup.** The shared helper `setup()` of the S2 run tests now declares the six terminals NOT_CONNECTED by
   default (FIXTURE, through the structure service — there is no HTTP route), so the existing tests keep proving
   what the rule results decide. The two XS2 chain tests run the reference design both ways and assert INCOMPLETE
   with its reasons and FEASIBLE. No assertion was removed or loosened.
5. **PORT_UNBOUND is not an INCOMPLETE reason**, because AIB §6.2 does not name it (the review listed it among the
   structural findings).
6. **Commits.** Three commits (code and tests; registers and process files; this report). The full suite was run on
   the final tree, not separately on the tree of the first commit.
7. **Added beyond the brief** because the work showed the need: replay also verifies evidence links and definition
   versions; S2ST-N-09; the T2-01 test (no S2 test covered it); one line and one test on the Replay screen;
   DR-064 as a PROPOSED register row and ADR file (CLAUDE.md: decisions are recorded there).
8. **Not run:** Playwright end-to-end tests and the Docker image (no browser, no Docker here). The UI unit tests,
   type check and lint were run in `ui/` after `npm ci`.
9. **Not touched:** `tasks/HANDOFF.md`, `tools/dashboard/status.py`, earlier reports and reviews, kernel files, any
   applied migration.

## 6. Author self-check (tasks/README.md, mandatory five points)

1. **Each requirement against its source text.** N-14: S1 §7.2 I-1 row and AIB §8.2 ("values whose lock stage is at
   or before it can change only through a change request") quoted in `milestones.py`; T2-19 in the test. N-12 a: S1
   T2-18 and AIB §9.1 ("Output frequency is configuration when a delivered unit runs at one selected frequency").
   Assessment: AIB §6.2 quoted in §0 above and in `runs.py::assess`. P-24: S1 T2-11 "links to the result, element
   path and context". Frozen guard: DR-058 item 3 "none on a FROZEN revision except replay". Requirements that
   cannot be met now are the five deferrals of §1, put to the owner as D-1, and items 1–3 of §5.
2. **Claims against code and tests.** Every test name in §1 and §2 was taken from the test files; the counts in the
   header are the output lines of the runs on the final tree. Two statements are by reading, not by test: the
   "not covered" list of the PR-004 sweep, and that pre-0014 runs become stale (S2ST-N-07).
3. **Public path; fails without the fix.** All new behaviour tests go through the HTTP test client as `peep_app` or
   through a module role on PostgreSQL; tampering uses the repo's `tamper` helper. 30 of the first 32 new tests
   failed on the unfixed code (see the note under §1). One exception to "public path":
   `test_json_documents_round_trip_for_the_hash` calls `stored_output_document` directly, as a unit check next to
   the four replay tests.
4. **Owner decisions word for word.** DR-058 item 3 (frozen guard), DR-063 item 3 (replay writes one report, no
   runs — asserted after the guard), DR-061 (process files), DR-060 item 2 "constraint instances only" (kept;
   RC-087 records what it leaves out), DR-062 item 2 (a changed planner version is listed on replay, not hidden).
   D-1…D-7 are **not** owner decisions yet.
5. **Sweeps.** §3.

## 7. Verification performed

| Kind | What | Evidence |
|---|---|---|
| UNIT_TEST_RUN | Full suite on the final tree, PostgreSQL 16, `PEEP_REQUIRE_DB=1` | `2323 passed, 267 skipped in 292.21s (0:04:52)` |
| STATIC_REVIEW | `ruff check src tests migrations` | `All checks passed!` |
| UNIT_TEST_RUN | `python -m peep.api.openapi --check` | `openapi: up to date` |
| UNIT_TEST_RUN | UI: `npm ci`, `npx vitest run`, `npx tsc --noEmit`, `npx eslint .` | `Test Files 5 passed (5)`, `Tests 31 passed (31)`; `tsc=0`; `eslint=0` |
| UNIT_TEST_RUN | New test file against the unfixed tree | `30 failed, 2 passed` |
| BUILD | `python3 registers/build_registers.py` | `recon 82 adr 64 decisions 33 issues 35` |

## 8. Human decisions required

D-1…D-7 and S2ST-N-01…09: `tasks/S2/DECISIONS.md`, one table each, with options, the recommended option, what was
built and an empty "Owner answer" column.
