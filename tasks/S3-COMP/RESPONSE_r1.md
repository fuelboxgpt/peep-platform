# S3-COMP — response to review round 1 (`REVIEW_claude_S3COMP_r1.md`, outcome REWORK_REQUIRED)

| Field | Value |
|---|---|
| Author | Claude, 2026-12-09 |
| Reviewed commit | `c17a6e2`; fixes in `2892d15`, then a normal merge of `task/S3-PLAN` (`ef1e149`, which has `tasks/S3-PLAN/RESPONSE_r1.md` and the merge of the S2-ST round-2 fixes) |
| Status | Claims of the author; every decision stays PROPOSED |
| Tests | Full `PEEP_REQUIRE_DB=1 pytest -q` on the merged tree: 2615 passed, 267 skipped, 1 failed — `test_s2st_api.py::test_values_that_name_the_older_package_do_not_get_a_negative_requirement_past_the_range`, a constant of the merged S2-ST test naming the newest params.core (1.3.0 → 1.4.0 now that the stack publishes 1.4.0); fixed, and `tests/db/test_s2st_api.py` re-run: 51 passed. After that, `ports.curve` (sweep, no caller) changed and the S3-COMP, contract and API-contract tests were re-run: 619 passed. `ruff check src tests migrations tools spikes`: clean. OpenAPI file equals the served schema |

All file:line references are on the merged tree. "Fails without the fix" means the fix was removed alone, the named
test was run and failed, and the source was restored (`/tmp/s3mut.sh`).

| Finding | Severity | Response | Change (file:line) | Proving test (fails without the fix) |
|---|---|---|---|---|
| PR-S3COMP-001 | MAJOR | ACCEPTED | `fixtures.load` refuses an existing manufacturer of the file's key that is not FIXTURE (STATUS_NOT_PERMITTED) and refuses any created revision that is not FIXTURE: `src/peep/components/fixtures.py:40-47`, `:61-64`. Test helper `load_api` asserts both (`tests/db/test_s3comp_api.py:57-60`, `:78`) | `test_the_fixture_loader_refuses_a_manufacturer_not_marked_fixture` (`tests/db/test_s3comp_api.py:629`): API creates `FIXTURE-MFR` with fixture false → loader refused, nothing created, `load_api` refuses. Fails without the fix (F001) |
| PR-S3COMP-002 | MAJOR | ACCEPTED | `fact_candidates` returns every matching fact (`src/peep/components/ports.py:49`); `read_through._value` binds MISSING_COMPONENT_DATA when none or several match, with a finding listing the candidates (`src/peep/analysis/read_through.py:44-51`). Designators declared in `params.core@1.4.0`: MAX for `v_block_rated` (switch, diode), `t_j_max`, `r_th_jc` (switch, diode), `v_rated`, `i_ripple_rated`; NOM for `i_nom`, `c`. ESR: no source states its frequency or temperature, so no condition is declared and ambiguity stays MISSING_COMPONENT_DATA; owner question **C-15** added (`DECISIONS.md`); also C-16 for the reviewer's Q2 (summed ratings). DR-066 item 8 and the register row record the selection rule | `test_read_through_reads_the_declared_designator_and_refuses_an_ambiguous_choice` (`:642`): R_th,jc TYP 0.08 / MAX 0.09 → 0.09 read; two MAX T_j,max at different conditions → MISSING; ESR at 100 Hz and 10 kHz → MISSING with both candidates in the finding. Fails without the ambiguity check (F002a) and without the declared designator (F002b) |
| PR-S3COMP-003 | MAJOR | ACCEPTED | `section_d` raises LOCKFILE_INTEGRITY_FAILURE naming every pinned revision that no longer exists (`src/peep/revision/lockfile.py:127-138`); `replay` already quarantines that code with a SECURITY audit event; `_section_d_findings` says "no longer exists" (`src/peep/revision/service.py:579-582`) | `test_replay_quarantines_a_revision_whose_pinned_component_data_changed[revision deleted]`: 409, INTEGRITY_FAILURE report, quarantine, one `SECURITY:LOCKFILE_INTEGRITY_FAILURE` event. Fails without the fix (F003) |
| PR-S3COMP-004 | MINOR | ACCEPTED | One negative test per missed planted defect | M02 `test_malformed_curves_are_refused` (axis `[0,100,100]`); M08 curve DELETE on a LOCKED revision as `peep_wp6` → COMPONENT_REVISION_LOCKED (curve test); M12 `test_replay_quarantines…[curve]`; M15 DIODE on CONTROLLED_SWITCH → COMPONENT_ROLE_MISMATCH (assignment test); M16 stale If-Match on POST and DELETE rule-instances → 409 (six-switch test); M17 after unassign the D pin is gone and the child's freeze passes P1 (assignment test); M18 SERVICE actor review → STATUS_NOT_PERMITTED (lifecycle test). Each mutant re-planted: all seven now fail |
| PR-S3COMP-005 | MINOR | ACCEPTED | `math.isfinite` after conversion for fact values (`src/peep/components/service.py:398`), conditions, axis points and point coordinates (`src/peep/components/curves.py:56`), curve values (`curves.normalise`, after `_scale`) → 422 REQ_SCHEMA_INVALID | facts test: 1e308 kV and 1e308 kA condition → 422; curve test and `test_malformed_curves_are_refused`: values overflowing in J/V → 422. Fail without the fix (F005, F005b) |
| PR-S3COMP-006 | MINOR | ACCEPTED (both) | Database trigger: APPROVED_FOR_DESIGN only when every fact's and curve's latest review is VERIFIED_FROM_DATASHEET or CHARACTERIZED (`migrations/sql/0016_s3_components.sql:127-137`). What the database cannot stop is stated: the actor id and kind of a review record are declared by the writing module role, so "a human made the review" is checked by the service only — DR-066 item 4 and RC-095 reworded | lifecycle test: UPDATE approval as `peep_wp6` with unverified facts → STATUS_NOT_PERMITTED. Fails without the trigger (F006) |
| PR-S3COMP-007 | MINOR | ACCEPTED | Notes "FIXTURE, author-chosen: …" with the reason on IGBT `v_block_rated`, `i_nom` (worksheet reference current reused), `t_j_max` (H.4 test temperature reused, no source states a T_j,max), the 650 V device's three facts and the diode's `v_block_rated`, `i_nom` (`packages/components/fixture_devices.json`) | FIXTURE test (content unchanged otherwise); the FIXTURE content hashes changed, nothing was frozen with them |
| PR-S3COMP-008 | MINOR | ACCEPTED | OI-063 names `inv.vsi2l.stage.k_v_block` (params.core 1.4.0, 0 < k_v ≤ 1, C-12) and what remains (`rules.derating`, TC-04); registers rebuilt | `tests/contracts/test_registers_in_sync.py` |
| PR-S3COMP-009 | MINOR | ACCEPTED (record) | Unpinning section A on unassign is not safe in general (the package may be needed by parameter values, other assignments or method closures; an extra A pin changes no result). Recorded in DR-066 item 7 and the register row; unassign removes the D pin (now tested, M17) | — |
| PR-S3COMP-010 | MINOR | ACCEPTED | `_bad_port` fails the run with PATH_NOT_FOUND for any bind other than `self`, `port:NAME`, `child:SLOT` (`src/peep/analysis/runs.py:221-226`) | `test_binds_that_runs_do_not_resolve_fail_the_run[parent, net:dc_plus]` (`tests/analysis/test_s3comp_curves.py`). Fails without the fix (F010) |
| PR-S3COMP-011 | MINOR | ACCEPTED | `digitisation` only `method` and `uncertainty`; uncertainty `{rel, abs}` finite ≥ 0 (`curves.py:121-128`); a point coordinate that is neither an axis nor a condition is refused; a recorded condition at another value gives OUT_OF_MODEL_RANGE without a value (`curves.py:142-151`) | `test_a_point_is_checked_against_the_curve_axes_and_conditions`, `test_malformed_curves_are_refused` (uncertainty "big", −0.1); API curve test (V_CE 700 V → no value; R_g → 422). Fail without each check (F011a–c) |
| PR-S3COMP-012 | OBSERVATION | ACCEPTED | Owner card C-16 states that SUM assumes perfect sharing and that a paralleling derating comes from `rules.derating` | — |
| PR-S3COMP-013 | OBSERVATION | ACCEPTED (lead instruction) | `FactIn.value` is `StrictInt | StrictFloat` (`src/peep/api/models_components.py:99`); the service refuses bool and text; keys that cannot be negative (R_th, Foster, ratings, ESR, geometry, energies…) refuse a negative value with PARAM_RANGE_VIOLATION (`vocabulary.non_negative`, `service.py:401`) | facts test: "0.09" and true → 422; R_th,jc −0.1 → PARAM_RANGE_VIOLATION; tc_v0 −1 mV/K still accepted. Fail without the fix (F013a, F013b) |
| PR-S3COMP-014 | OBSERVATION | DEFERRED (owner / S3-PLAN reviewer) | Same pattern as `runs.coverage`; a shared WP4A port for topology constraints is a separate clean-up touching S3-PLAN code | — |
| PR-S3COMP-015 | OBSERVATION | DEFERRED | A draft run reads live rows; freeze P1 and replay catch a changed row. Comparing at run time is an option for S3-IMP | — |
| PR-S3COMP-016 | OBSERVATION | No change | Consistent with RC-095 | — |
| OI-079 | — | CLOSED | Lead: no 0015 is created; 0016 keeps down_revision 0014 (migration header and register updated) | — |

**Merge of `task/S3-PLAN`.** Normal merge, no rebase. Conflicts only in the registers and in
`src/peep/parameters/revision_port.py` (both sides appended a function: both kept). Register rows: S3-PLAN's and
S2-ST's rows taken as theirs (S2-ST now owns OI-074/OI-075; S3-PLAN's former OI-074/075 are OI-080/081), S3-COMP's
RC-093…095, DR-066 and OI-076…079 added; generated files rebuilt from `register_data.py`. The one reference to the
old OI-074 in `DECISIONS.md` C-09 now names OI-080. No migration conflict (no 0015 exists).

## Author self-check (tasks/README.md, mandatory)

1. **Requirements vs sources.** Each fix follows the review's recommended correction; where it asks for a source
   value that does not exist (ESR conditions), the gap is put to the owner (C-15), not filled in.
2. **Claims vs code.** Every file:line above was read on the merged tree; the designators in the table were checked
   against `packages/fixtures/params.core@1.4.0.json`.
3. **Tests through the real public path.** New tests go through HTTP and PostgreSQL; the SERVICE/AI refusals and the
   module-role SQL probes use the service or `unit_of_work` as the reviewer's probes did; tamper cases use a superuser
   with `session_replication_role = replica`. Each new test was shown to fail without its fix (F001…F013b) and the
   reviewer's seven missed mutants (M02, M08, M12, M15, M16, M17, M18) now fail.
4. **Owner decisions word for word.** The lead's instructions applied as given: no 0015 (OI-079 closed); register
   numbers kept; merge only because `tasks/S3-PLAN/RESPONSE_r1.md` exists. Owner questions S3-Q2/Q3/Q5 still
   unanswered: built to the recommended options, PROPOSED.
5. **Defect classes swept.** *Silent choice among candidates*: the selection point was `fact_value` (replaced, grep:
   no other caller); `ports.curve` had the same pattern (first curve whose conditions match) — it now returns a curve
   only when exactly one matches, and `curve_candidates` lists them (no caller yet; for S3-LOSS). *Finiteness before conversion*: all conversion points in `components` (fact, condition, axis, value, point)
   checked. *Lookup that raises 404 inside an integrity check*: `section_d`, `_section_d_findings`
   (`recomputed_hash` returns None), `_unapproved_components` runs after P1 has failed; WP4A `serialise` is reached
   only after `stored_document`. *FIXTURE flag from a user-created row*: the loader was the only path that relies on
   it.
