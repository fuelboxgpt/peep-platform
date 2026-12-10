# S3-ENV — response to the deliverable review, round 1

| Field | Value |
|---|---|
| Review answered | `tasks/S3-ENV/REVIEW_claude_S3ENV_r1.md` (96d134b; outcome REWORK_REQUIRED: one MAJOR, six MINOR, two observations) |
| Author | Claude, 2026-12-09 |
| Fix commit | 36d4a17 on `task/S3-ENV` (this report in the next commit) |
| Status | Claims of the author. Every choice is PROPOSED (DR-071; `DECISIONS.md` E-01…E-14) |

## 1. Findings

| ID | Response | Change | Where | Proving test (fails with the fix removed, §3) |
|---|---|---|---|---|
| PR-S3ENV-001 (MAJOR) | ACCEPTED, reviewer's main fix (owner card E-11) | (1) At generation the binding is resolved and the **bindable's current path** is stored in the specification and in every point record (an alias or a merged net's old path never reaches the record). (2) `generated_bindings` resolves each stored path again through WP4A's new port function `canonical_path` (active path, alias, merged net → final net) and keys the value by the current path, as `binding_values` keys entered values; a stored path that names nothing is the run finding `GENERATED_BINDING_UNRESOLVED` and the point reads UNKNOWN there (never the DESIGN_WIDE value). **Corrected in round 2 (PR-S3ENV-012):** as built in round 1 the UNKNOWN went under the dead stored key, which nothing reads, so a method could still get the DESIGN_WIDE value; fixed and tested in round 2 (`RESPONSE_r2.md`). (3) A regeneration after a merge rewrites the stored path (`changed: true`) | `src/peep/parameters/generation.py::EnvelopeGenerationImpl._bindings`; `src/peep/parameters/revision_port.py::generated_bindings`; `src/peep/design_model/element_port.py::canonical_path`; `src/peep/analysis/runs.py::gather_inputs` (findings) | `tests/db/test_s3env_api.py::test_a_net_bound_by_an_alias_path_is_keyed_by_its_current_path`; `::test_a_net_merged_after_generation_still_receives_the_generated_values` (FIXTURE INPUT net definition; the run's input snapshot holds the generated values under the current net path at every point, before and after the merge; the first run is no longer current after the merge) |
| PR-S3ENV-002 | ACCEPTED (E-12) | The lock check runs after the diff and refuses only (binding, point) values that the regeneration adds or changes, naming the points; a no-op and an unrelated generator pass | `generation.py::_locks`, `generate` | `::test_after_a_milestone_unchanged_locked_values_may_be_regenerated` (no-op, unrelated generator allowed; a new NAMED point with the locked binding refused, `details.points`); the earlier `::test_after_a_milestone_a_generator_cannot_set_a_locked_value_per_point` still passes |
| PR-S3ENV-003 | ACCEPTED — honoured (narrowest option: the same rule as an entered value; E-13) | `binds.definition` may be `key@MAJOR.MINOR.PATCH`; stored as `{definition, path, version}`; the version is passed to `_definition` and its package pinned in lockfile A; an unpublished version is DEFINITION_NOT_FOUND, another version form 422 naming `generation.ranges.<var>.binds.definition` | `envelope_generators.normalise`; `generation._bindings` | `::test_a_requested_definition_version_is_honoured_and_pinned` (1.9.2 pinned although 1.9.3 is newer) |
| PR-S3ENV-004 | ACCEPTED (E-14) | A specification must name `generators`; `{}` or ranges alone are refused (422, field `generation.generators`); an explicit `[]` removes every generated point; no body regenerates the stored one. OpenAPI description updated | `envelope_generators.normalise`; `api/models.py::GenerationIn` | `::test_a_specification_without_generators_is_refused_and_an_explicit_empty_list_clears`; pure `tests/parameters/test_envelope_generators.py::test_a_specification_needs_its_generators_key` |
| PR-S3ENV-005 | ACCEPTED | One test per surviving mutation (below); RESULT_r1 §4 item 3 corrected | tests; `RESULT_r1.md` | M01 `::test_values_differing_in_the_seventh_digit_are_two_points`; M04 `::test_an_entered_value_at_another_element_of_a_generated_point_is_accepted`; M06 `::test_both_bounds_unknown_give_two_corners_with_their_own_keys`; M07 `::test_an_exclusion_of_either_bound_removes_the_point_of_a_degenerate_range`; M08 `::test_a_requested_definition_version_is_honoured_and_pinned`; M13 `::test_a_generated_context_that_the_specification_does_not_give_is_a_finding`; M18 `::test_a_specification_without_generators_is_refused_and_an_explicit_empty_list_clears` |
| PR-S3ENV-006 | ACCEPTED | OI-134 example replaced (net-bound and port-bound INPUT of one quantity identity; two ports on the same nets are not a duplicate, E.9); gate S3 exit kept | `register_data.py` OI-134 | — |
| PR-S3ENV-007 | ACCEPTED — summary form | `GET /revisions/{id}/envelopes` returns each envelope's specification, `generated_points` count and named points, without the points (bounded); the points stay on `GET /envelopes/{id}` (at most 1,000). Recorded under RC-131 | `api/routes/parameters.py::list_envelopes`, `api/models.py::EnvelopeSummaryOut` | `::test_generation_is_tenant_scoped_checks_if_match_and_reads_back` |
| PR-S3ENV-008 (obs.) | ACCEPTED, code and wording | `generation_findings` checks that the stored version is the hash of the specification as stored and regenerates from it; it no longer requires `normalise(stored) == stored`. DR-071 item 6 says so | `revision_port.generation_findings`; DR-071 | the tamper test `[specification]` (version no longer the hash) still fails without the check |
| PR-S3ENV-009 (obs.) | ACCEPTED, wording | DR-071 item 2: "independent of the unit up to the 12-significant-digit rounding" (a boundary value can give a new point, never a wrong value) | DR-071 | — |

**Sweep for the PR-S3ENV-001 class** (a value or reference keyed by the path text a user typed instead of the element it
resolves to): only nets have alias paths and merges (`element_port.find_bindable`, `structure.py` merge). Entered
values: keyed by bindable id, serialised and bound by the current path (`binding_values`). Component assignments:
exact design-object path, objects have no aliases (`assignments.assign`). Requirement allocations: `stage_path` must be
an existing stage; `input_bind` is resolved from the topology's relative bind (`resolve_bind`), canonical. Impact
preview: `validate_changes` accepts only current paths; an alias is refused with 422 (a refusal, not a silent miss).
Generated-value conflict check (`entered_value_conflict`): resolves the stored path through `_bindable` (aliases and
merges included). No other place found.

## 2. Author self-check (tasks/README.md)

1. **Requirements against source text.** Each correction follows the reviewer's recommendation; where the coordinator
   chose among options (001 main fix; 003 narrowest = honour; 004 explicit empty list; 007 summary form) the choice is
   an owner card (E-11…E-14) and in DR-071 / RC-131.
2. **Claims against code and tests.** Every file, function and test named above exists under that name on the final
   tree (checked with grep); RESULT_r1's too-strong claim is corrected in place with a pointer here.
3. **Real public path.** The new acceptance tests are HTTP requests against PostgreSQL (generate, runs and their
   evidence document, lockfile, verification, parameter writes). Exceptions, stated: the FIXTURE parameter packages
   are published through the loader; the M13 test inserts a context into a frozen revision with triggers off (as
   tampering would); three tests are pure generator tests. Each fix fails its test when removed (§3).
4. **Owner decisions word for word.** N-14 / PR-S2ST-015 (a *new* value next to a locked one is refused): now applied
   exactly — added or changed values only. DR-062 item 2 / E-10: replay compares against the specification as stored.
   DR-058 item 3 and N-01: unchanged.
5. **Sweeps.** The 001 class: §1. The 002 class (refusing unchanged data): the other refusals at regeneration
   (`GENERATED_POINT_IN_USE`, `GENERATED_VALUE_CONFLICT`) already apply only to removed points and to kept points whose
   binding the new specification sets. The 003 class (silently dropped input): `normalise` keeps every field it
   accepts or refuses unknown ones; the `binds` keys are now checked. The 004 class: the body without a specification
   (no body) is the only "regenerate" form; documented in OpenAPI.

## 3. Fix verification (each fix or mechanism removed alone; the named tests run)

| Mutation | Result |
|---|---|
| 001a current path not stored at generation | killed (alias test) |
| 001b stored path not resolved in `generated_bindings` | killed (merge test) |
| 002 every locked binding refused, unchanged too | killed |
| 003 requested version dropped | killed |
| 004 specification without generators accepted | killed |
| 007 list returns 0 points count | killed (tenant/read-back test) |
| M01 key canonicalised to 6 digits | killed |
| M04 conflict check ignores the element | killed |
| M06 UNKNOWN corner key without its bound | killed |
| M07 exclusion ignores a degenerate range | killed |
| M08 bound definitions not pinned | killed |
| M13 stored points not given by the specification ignored | killed |
| M18 `last_regeneration` updated only on additions | killed |

## 4. Test result

`PEEP_REQUIRE_DB=1 python3 -m pytest -q -p no:cacheprovider` on 36d4a17 (PostgreSQL 16, CPUs shared, nice 10): **2722 passed,
267 skipped, 0 failed** in 957 s (round 0: 2711 passed). `ruff check src tests migrations tools spikes`: All checks
passed. `python -m peep.api.openapi --check`: up to date.
