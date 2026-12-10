# S3-ENV — result report, round 1

| Field | Value |
|---|---|
| Task | S3-ENV: generated operating points (envelope generators, stable keys, runs over the generated set, governing context, regeneration, frozen content) |
| Packet | `tasks/S3-ENV/TASK_PACKET.md` revision 0.1, **PROPOSED** (not approved; built on the owner's instruction of 9 Dec to continue and collect all questions) |
| Branch / base | `task/S3-ENV` on `task/S3-IMP` (ffacf78) |
| Author | Claude, 2026-12-09 |
| Status | Claims of the author. Every choice is PROPOSED (DR-071, `DECISIONS.md` E-01…E-10) |
| Numbers | Migration **0023** (down_revision 0020); **DR-071**; **RC-130, RC-131**; **OI-130…OI-134**. Catalogue codes (NEW): `ENVELOPE_RANGE_UNKNOWN`, `GENERATED_POINT_IN_USE`, `GENERATED_VALUE_CONFLICT`, `GENERATOR_POINT_LIMIT` |
| Test result | `PEEP_REQUIRE_DB=1 pytest -q` on the final code: **2711 passed, 267 skipped, 0 failed** (base S3-IMP ffacf78: 2658 passed, 267 skipped); ruff (CI scope) clean; OpenAPI file equals the served schema |

## 1. What was built

- `migrations/sql/0023_envelope_generation.sql`: nullable `generation` jsonb on `wp3.operating_envelope` (specification,
  version, generator version, last regeneration) and on `wp3.operating_context` (generation record of a generated
  point; CHECK: OPERATING_POINT of an envelope, no legacy key). Existing row triggers (frozen CONTENT, tenant, registry)
  cover the new columns.
- `src/peep/parameters/envelope_generators.py` (pure): `normalise` (field-by-field checks, REQ_SCHEMA_INVALID naming
  the field), `version`, `points` (CORNERS, SWEEP, NAMED; exclusions; limit; UNKNOWN rules), `point_key`, `record`,
  `reasons`.
- `src/peep/parameters/generation.py` (WP3, MM-05.06): `EnvelopeGenerationImpl.generate` (bindings, lock stages,
  values, diff, delete / keep / insert, reasons, pins), `get`, `list`, `revision_of`; `entered_value_conflict` called by
  `ParameterServiceImpl._write`.
- `src/peep/parameters/revision_port.py`: `serialise` appends the generation fields only when present;
  `generated_bindings` (for runs); `generation_findings` (regeneration check).
- `src/peep/analysis/runs.py::gather_inputs`: one block that writes each generated point's bound values (explicit None
  for UNKNOWN) into its context layer. No change to `planner.py` or `impact.py`.
- `src/peep/revision/service.py::verify_lockfile`: `GENERATED_POINTS` mismatches make `content_hash_ok` false (replay
  quarantines, as for any integrity failure).
- HTTP (`src/peep/api/routes/parameters.py`, `models.py`; OpenAPI regenerated): `POST /envelopes/{id}:generate` (N.2),
  `GET /envelopes/{id}`, `GET /revisions/{id}/envelopes` (NEW), `generation` on context list items. Route map
  (`tests/api/test_api_contract.py`) and the 404 sweep (`tests/db/test_s2st_api.py`) extended.
- Records: `docs/adr/DR-071.md`; register rows DR-071, RC-130, RC-131, OI-130…OI-134 (registers rebuilt);
  `tasks/S3-ENV/DECISIONS.md`.

## 2. Acceptance criteria → tests (`tests/db/test_s3env_api.py` through HTTP and PostgreSQL unless noted)

| # | Criterion | Status | Test |
|---|---|---|---|
| 1 | Generators CORNERS / SWEEP / NAMED; provenance on each point | MET | `test_corners_are_the_combinations_of_the_bounds_minus_the_exclusions_and_named_points_are_explicit`; `test_a_sweep_of_30_points_runs_the_line_current_at_every_point_with_the_worksheet_values` (generator, kind, envelope version, generator version, coordinates on every context); pure: `tests/parameters/test_envelope_generators.py::test_corners_are_two_to_the_n_and_keys_are_deterministic`, `::test_exclusions_and_degenerate_ranges` |
| 2 | Stable keys; no rename by a new range/generator; unchanged points keep keys; reasons recorded | MET | `test_the_same_specification_gives_the_same_keys_whatever_the_order_or_the_unit_and_changes_nothing`; `test_adding_a_range_or_a_generator_renames_nothing_and_a_changed_range_keeps_the_unchanged_points`; pure: `::test_keys_do_not_depend_on_order_units_or_unrelated_ranges`, `::test_version_is_the_hash_of_the_normalised_specification` |
| 3 | Limit with a clear refusal; nothing written | MET | `test_more_points_than_the_limit_are_refused_and_nothing_is_written` (1050 > 1000; 25 > max_points 20; 10⁹ before exclusions; exactly 20 allowed); pure `::test_refusals` |
| 4 | UNKNOWN bound: corner UNKNOWN → UNKNOWN_INPUT despite a DESIGN_WIDE value; sweep refused | MET | `test_a_corner_at_an_unknown_bound_is_unknown_input_and_never_the_design_wide_value`; `test_a_sweep_over_a_range_with_an_unknown_bound_is_refused`; pure `::test_unknown_bounds_are_never_defaulted` |
| 5 | Validation (operating variable, binding target and behaviour, unit, validity range, malformed field) | MET | `test_every_part_of_the_specification_is_checked` (14 cases, nothing written in each); `test_a_generated_value_outside_the_definitions_validity_range_is_refused_not_clamped`; `test_after_a_milestone_a_generator_cannot_set_a_locked_value_per_point` (sweep, §4.5) |
| 6 | Runs over the generated set; D.14.1 30 contexts and values; plan lists the points | MET | `test_a_sweep_of_30_points_runs_the_line_current_at_every_point_with_the_worksheet_values` (every point equals the worksheet `three_phase_line_current` to 1e-12; 139.12 / 146.44 / 154.58 A at 100 kW) |
| 7 | Governing context = generated point; deciding branch recorded | MET | `test_the_governing_context_over_generated_points_is_a_generated_point_and_the_deciding_branch_is_recorded` (tie between two 700 V corners broken by canonical key, D.7) |
| 8 | Regeneration: disappeared → "no longer computed"; kept current; envelope rule stale; no false current; impact summary | MET | `test_regenerating_after_a_range_change_stales_exactly_the_results_of_the_points_that_disappeared` (the removed points read 100 kW, equal to the DESIGN_WIDE value); `test_binding_a_kept_coordinate_keeps_its_results_current_and_a_moved_coordinate_makes_new_points` |
| 9 | Entered values protected | MET | `test_an_entered_value_cannot_compete_with_a_generated_one_and_used_points_are_not_deleted` |
| 10 | Frozen: refused on FROZEN / IN_REVIEW; content hash; copy; replay identical; regeneration check; tampering detected | MET | `test_a_frozen_revision_with_generated_points_replays_identically_and_refuses_generation`; `test_a_tampered_generated_point_or_specification_quarantines_the_replay` (4 cases) |
| 11 | Earlier designs unchanged | MET | `test_a_revision_without_a_generation_specification_serialises_as_before`; unchanged S2 golden hashes and replays: `tests/db/test_s3plan_api.py::test_a_run_stored_in_the_s2_plan_format_still_replays_with_identical_hashes`, `::test_replay_of_a_frozen_revision_with_the_chain_gives_identical_hashes` (pass unchanged) |
| 12 | HTTP: tenant, If-Match/ETag, reads, AI refused; OpenAPI; pytest; ruff | MET | `test_generation_is_tenant_scoped_checks_if_match_and_reads_back`; `tests/api/test_api_contract.py::test_openapi_file_equals_the_served_schema`, `::test_every_route_maps_to_n2_or_a_new_item`; `tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id`; §6 |
| 13 | Report; independent review | Report: this file. Review: **not done** (not the author's step) | — |

## 3. Requirement checklist (source rule → code → test)

| Source rule (quoted) | Code | Test | Status |
|---|---|---|---|
| E.6 "An envelope holds variable ranges, generators and named points" | `operating_envelope.generation`; `envelope_generators.normalise` | criteria 1, 5 tests | MET |
| E.6 "CORNERS: the 2^n combinations of range bounds, filtered by declared exclusions such as 'mode BATTERY ⇒ V_in irrelevant'" | `points` (product of bounds, `exclude`) | corners tests | MET for numeric ranges and point exclusions; the collapse rule and ENUM ranges are not built (RC-131, OI-131) |
| E.6 "SWEEP: a grid over selected variables" | `_axis` (`steps`, `values`) | sweep tests | MET |
| E.6 "NAMED: explicit points" | NAMED generator | corners/named test, UNKNOWN sweep test | MET (hand-made points of `POST /revisions/{id}/envelopes` unchanged, OI-132) |
| E.6 "PROFILE: a weighted mission profile for energy efficiency" | refused (`NOT_BUILT`) | `test_every_part_of_the_specification_is_checked[profile]` | NOT BUILT — OI-130, owner question E-09 |
| E.6 "Each generated context records its generator and parent envelope version" | `record`; `version` | sweep test (context list) | MET (version = SHA-256 of the specification, RC-131) |
| E.6 "Re-generation with the same envelope version and generator settings gives identical context keys, so results stay comparable across runs" | `point_key` | stable-key tests | MET (stronger: same coordinates → same key across versions) |
| Packet row 7 "with stable context keys … runs over the generated set; governing context" | `gather_inputs`; evaluator unchanged | criteria 6, 7 tests | MET |
| B.5 "An UNKNOWN variable makes every dependent evaluation at that point UNKNOWN (AIB AP-12)"; CLAUDE.md "UNKNOWN is never defaulted" | `_bounds` (UNKNOWN corner), `_axis` refusal, explicit None in `gather_inputs` | criterion 4 tests | MET |
| CLAUDE.md "out-of-validity results are reported, never extrapolated silently"; PR-S2ST-003 | `_check_values` (definition validity), `_axis` / NAMED range checks | validity test, `::test_refusals[value-outside-range]` | MET |
| E.9 override precedence "design revision value (DESIGN_WIDE) … then the context-specific value (OPERATING_POINT)" | generated values in the point layer | sweep test (hand-made OP1 keeps its own value) | MET |
| D.7 "The governing context … is the arg-max or arg-min, with ties broken by canonical context key"; OI-064 | unchanged evaluator 1.1.0 | criterion 7 test | MET |
| D.14.1 "5 load levels × 3 PF × 2 ambient = 30 contexts … I_L = 139.12 A at PF 1.00, 146.44 A at 0.95, 154.58 A at 0.90" | — | criterion 6 test | MET |
| N.2 `POST /envelopes/{id}:generate` (MOD-05 PC) | route | criterion 12 test | MET (body and response form NEW, RC-131) |
| N.3 I-3 `generate_contexts` | `EnvelopeGenerationImpl.generate` (WP3) | all generation tests | MET (WP3's own service; WP5 reads the result through `generated_bindings`) |
| P.2 ST-2/ST-7 (DR-067) with generated points | unchanged impact engine; `after_save` on generate | criterion 8 tests | MET |
| S1 §4.6 content hash; DR-058 item 3 (no change of a frozen revision) | `serialise`; frozen-CONTENT trigger; `_editable` | criterion 10, 11 tests | MET |
| N-14 / PR-S2ST-015 (lock stages, a new value in another context) | `EnvelopeGenerationImpl._locks` | `test_after_a_milestone_a_generator_cannot_set_a_locked_value_per_point` | MET (found by the sweep, §4.5) |
| E.9 duplicate-quantity rule; S1 P5 listing | — | — | NOT APPLIED to generated values — OI-134 (sweep, §4.5) |
| CLAUDE.md "Each module owns its tables" | `wp3.*` written only by WP3 code; WP5 reads through `revision_port.generated_bindings`; WP2 through `generation_findings`; the route composes WP3 and WP5 services | — | MET |

## 4. Author self-check (tasks/README.md)

1. **Requirements against source text.** §3 quotes each clause. Where the build differs (variables as definitions of
   bindable type `context`; generator details the text leaves open) there are RC rows (RC-130, RC-131) and owner
   questions (E-01…E-10); what is not built (PROFILE, collapse rules, hand-made point bindings) is an OI with an owner
   question, not a scope note. Not met by the author: the independent review (criterion 13).
2. **Claims against code and tests.** Every test named in §2–§3 exists under that name (checked with `grep -n "^def test_"`
   on the final tree); every file named exists; the numbers (0023, DR-071, RC-130/131, OI-130…134, the four codes)
   match the migration, `register_data.py` and `contracts/errors/error_codes.json`.
3. **Real public path.** All acceptance tests are HTTP requests against PostgreSQL as `peep_app` (generate, runs,
   results, impact, freeze, replay, lockfile verification, child draft). Exceptions, stated: tampering writes to the
   database directly (as tampering does); `test_a_revision_without_a_generation_specification_serialises_as_before`
   calls WP3's port as `peep_wp3` to look at the serialised rows (no route shows the content document); the AI-actor
   refusal calls the service (the API has no AI identity); the pure generator tests call the module. Each of the 15
   mutations of §5 fails its test. **Corrected after review (PR-S3ENV-005):** the claim "every mechanism fails its test
   when removed" was too strong — seven planted defects of the reviewer (M01, M04, M06, M07, M08, M13, M18) survived;
   each now has a test (`RESPONSE_r1.md` §3).
4. **Owner decisions word for word.** DR-058 item 3 (no change of a frozen revision): generation refused, frozen-CONTENT
   trigger. DR-062 item 2 (replay on other software runs and must reproduce): another generator version is not a
   finding by itself, the points must reproduce. DR-057 item 2 (an allocated requirement is the binding, never the
   entered value): a requirement allocated onto a generator-bound input replaces the generated values with a finding,
   as for entered values (unchanged requirement loop). N-01 (AI actors only propose): generation refused for AI.
   DR-004 and DR-033 are PROPOSED; built to them.
5. **Sweeps.**
   - *Rules that entered values get and generated values might bypass*: units and validity (applied), the competing
     value at the same binding (applied), lock stages N-14 / PR-S2ST-015 (**found missing, fixed**: `_locks`, test),
     duplicate-quantity E.9 and the P5 freeze listing (not applied: OI-134).
   - *Silent fallback to DESIGN_WIDE*: `runs._lookup`, `Bindings.lookup` (evaluator), `impact._value_fp`,
     `runs._range_errors`, `_flagged`, `read_through`, `stale_list`, the requirement loop — each treats a key present
     with None as UNKNOWN (checked by reading each); proved through the run and the rule path by the UNKNOWN-corner test.
   - *Context deletion*: run outputs and rule results store context keys as text (no foreign key); parameter values
     block deletion (GENERATED_POINT_IN_USE); impact preview validation reads the current contexts; nothing else
     references `operating_context` ids.
   - *Hash compatibility*: serialisation, input snapshot (no new key without generated points) and plan document
     unchanged for revisions without a specification; S2 golden hashes still pass.

## 5. Mutation check (each change made alone in the final tree, the named test run, then undone)

| Mutation | Result |
|---|---|
| 1 an UNKNOWN coordinate falls back to the DESIGN_WIDE value | killed (`…unknown_bound_is_unknown_input…`: OK 154.58 A instead of UNKNOWN_INPUT) |
| 2 generated values not read by the run | killed (`…sweep_of_30…`) |
| 3 key hashed in the entered unit instead of SI | killed (`…same_specification_gives…`) |
| 4 key from the point index instead of the coordinates | killed (`…keeps_the_unchanged_points`) |
| 5 point limit not enforced | killed (`…more_points_than_the_limit…`) |
| 6 corner exclusions ignored | killed (`…corners_are_the_combinations…`) |
| 7 entered value at a generator-bound binding accepted | killed (`…cannot_compete…`) |
| 8 points carrying entered values deleted (check removed) | killed (`…cannot_compete…`) |
| 9 removed points kept (no delete) | killed (`…regenerating_after_a_range_change…`) |
| 10 regeneration check not used by verification | killed (3 of 4 tamper cases; the fourth, point variables, is caught by the content hash) |
| 11 generation serialised also when NULL (earlier hashes change) | killed (`…serialises_as_before`) |
| 12 reasons not recorded | killed (`…adding_a_range_or_a_generator…`) |
| 13 lock stages not checked | killed (`…milestone…`) |
| 14 sweep over an UNKNOWN bound not refused | killed (`…sweep_over_a_range_with_an_unknown…`) |
| 15 validity range not checked for generated values | killed (`…validity_range…`) |

## 5a. For S3-SEL

- An envelope's points are listed by `GET /revisions/{id}/envelopes` / `GET /envelopes/{id}`; a scratch-scope candidate
  evaluation (H.5) can copy the envelope with its specification (the child-draft copy already does) and regenerate.
- Runs and results are per context key; governing contexts are generated keys; their coordinates are in the context's
  `generation` record (a readable label for a selection report).
- OI-133: the 1,000-point limit should be set from the B-02 benchmark.

## 6. Test result

`PEEP_REQUIRE_DB=1 python3 -m pytest -q -p no:cacheprovider` on the final code (commit 1536b54 plus the register row
OI-134; PostgreSQL 16, CPUs shared): **2711 passed, 267 skipped, 0 failed** in 769 s (the skips are those of the base).
A first full run (on the tree before the lock-stage check of §4.5 and this fix) had one failure: `tests/db/test_s2st_api.py::
test_every_get_route_answers_404_for_an_unknown_id` did not know the new `{envelope_id}` path parameter; the sweep's
name list now includes it (the route answers 404 RESOURCE_NOT_FOUND). `ruff check src tests migrations tools spikes`:
All checks passed. `python -m peep.api.openapi --check`: up to date.

## 7. Not done, and why

- **Independent review** (criterion 13): not the author's step.
- **PROFILE generator, ENUM ranges and collapse rules, bindings for hand-made points** (OI-130, OI-131, OI-132): owner
  questions E-08, E-09.
- **Duplicate-quantity rule and P5 listing for generated values** (OI-134): found by the sweep, stated for the S3 stage
  review.
- **No UI**, no pull request; handoff and dashboard files not touched, as instructed.
