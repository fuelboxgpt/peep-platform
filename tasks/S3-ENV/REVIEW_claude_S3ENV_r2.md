# Review — S3-ENV — DELIVERABLES — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Claude Opus 5.5). I took no part in writing this code (task review, DR-061). 2026-12-09 |
| Reviewed branch / commit | `task/S3-ENV` at 23a7d62. Fix diff: `git diff 96d134b..23a7d62` (20 files) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-ENV/REVIEW_claude_S3ENV_r1.md`, `RESPONSE_r1.md`, `DECISIONS.md` (E-11…E-14); `docs/adr/DR-071.md` (diff); register rows DR-071, RC-131, OI-134 (`register_data.py`); Rev 3.0 `E_parameters.md` E.9 (duplicate-quantity rule); code: `element_port.py` (whole file), `generation.py` (`_bindings`, `_locks`, `generate`, `entered_value_conflict`), `revision_port.py` (`generated_bindings`, `generation_findings`), `envelope_generators.normalise`, `runs.gather_inputs`, `runs._range_errors`, `service.py` (`_definition`, `move_net_parameters`, `recheck_quantity_overlaps`), `structure.py` (`_unify`, `_normalise_unified_net`), `api/routes/parameters.py`, `api/models.py`, OpenAPI diff; the new tests in `tests/db/test_s3env_api.py` and `tests/parameters/test_envelope_generators.py` |
| Outcome | **REWORK_REQUIRED**, because of two MAJOR findings: PR-S3ENV-010 and PR-S3ENV-011 |

## 1. Validation runs (my own runs, quoted)

All runs used `PEEP_TEST_DSN="host=/tmp/pg5559 port=5559 user=postgres dbname=postgres" PEEP_REQUIRE_DB=1` with `PYTHONPATH=/tmp/wt-s3env/src`, on PostgreSQL 16 with 2 shared CPUs. Each test made its own fresh database. As instructed, I did not rerun the full suite.

| Run | Result |
|---|---|
| `tests/db/test_s3env_api.py tests/parameters/test_envelope_generators.py tests/api/test_api_contract.py tests/contracts/test_code_sweep.py tests/contracts/test_migration_heads.py tests/db/test_structure.py tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id` | `324 passed in 88.59s (0:01:28)` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| `ruff check src tests` | `All checks passed!` |
| Round-1 probes, rerun unchanged on 23a7d62 (`/tmp/rev-env/p/tests/db/test_probe_env.py`) | `1 failed, 15 passed`. The one failure is `test_probe_empty_body_wipes`: `{}` is now refused with 422, so the probe's read of `envelope` raises KeyError. That is the intended fix |
| Round-2 probes through HTTP and PostgreSQL (scratch file, not committed) plus the round-1 probes | `32 passed, 1 deselected in 81.68s`. The output they print is quoted in the findings |
| Mutation campaign: 21 planted defects, each on its own, against `test_s3env_api.py` and `test_envelope_generators.py` | 15 killed, 6 survived. One survivor is equivalent (§5) |

## 2. Closure of the round-1 findings

| ID | Round-1 severity | Closure | Evidence (my own) |
|---|---|---|---|
| PR-S3ENV-001 | MAJOR | **VERIFIED_CLOSED** for the defect as reported: an alias path, or one generated net merged later. New neighbouring defects are PR-S3ENV-011 (merges that collide) and PR-S3ENV-012 (a path that no longer resolves) | Alias probe: the stored spec now names `"path":"sys#pos[dclink-1-DC_2W]"`, and the run layer reads `{'net.dc_rail.v_dc@sys#pos[dclink-1-DC_2W]': 700 V}` / `500 V` (round 1 keyed these under the alias). Merge probe: `BEFORE-MERGE … @sys/inverter[1]#P`, then `AFTER-MERGE … @sys#pos[dclink-1-DC_2W]` (700 / 500), then `REGEN-AFTER-MERGE 200 True`. Entering a value at the canonical path now correctly gives `409 GENERATED_VALUE_CONFLICT`. Frozen replay after a merge: `VERIFY-AFTER-MERGE True []`, `REPLAY-AFTER-MERGE 201 REPRODUCED`. A child draft of that design still reads the values: `CHILD-READS [500, 700] []`. Mutations N01, N02 and N14 are killed |
| PR-S3ENV-002 | MINOR | **VERIFIED_CLOSED** (one follow-on: PR-S3ENV-013) | `NOOP-AFTER-MILESTONE 200`, `UNRELATED-AFTER-MILESTONE 200`. Binding a kept coordinate to the locked definition after a milestone is still refused: `LOCK-BIND-KEPT 409 LOCK_STAGE_PASSED ['ENV-S3/C-7DD58B40662D', 'ENV-S3/C-F1214C8CCCA3']` |
| PR-S3ENV-003 | MINOR | **VERIFIED_CLOSED** | `key@1.4.0` and `{"version": "1.4.0"}` give 200 and are stored as `{'definition': 'port.ac_3ph.pf', 'version': '1.4.0', …}`. `@9.0.0` gives `404 DEFINITION_NOT_FOUND`. `@1.4`, `@1.4.0 ` (trailing space) and `key@1.4.0` together with `version` all give `422 REQ_SCHEMA_INVALID` with field `generation.ranges.power_factor.binds.definition`. The author's test proves the pin in lockfile A (1.9.2 pinned, 1.9.3 not), and mutations M08, N08 and N09 are killed. Edge forms: PR-S3ENV-016 |
| PR-S3ENV-004 | MINOR | **VERIFIED_CLOSED** | `BODY empty-object 422 … generation.generators`; `null-generators 422`; `no-body 200 30 False`; JSON `null` 200, which regenerates; `empty-list 200 0 True`; `no-body-after-clear 200 0 False`. Mutation N10 is killed |
| PR-S3ENV-005 | MINOR | **VERIFIED_CLOSED** | M01, M04, M06, M07, M08, M13 and M18 are each killed by the test the response names (§5) |
| PR-S3ENV-006 | MINOR | **VERIFIED_CLOSED** | The OI-134 example is corrected to match E.9, and the S3-exit gate is kept. OI-134 also says the competing value at the same binding is "Applied". PR-S3ENV-011 shows a merge bypasses that rule |
| PR-S3ENV-007 | MINOR | **VERIFIED_CLOSED** | The list returns keys `['generated_points', 'generation', 'id', 'key', 'named_points', 'revision_id', 'variables']` and no points. `EnvelopeSummaryOut` is in `contracts/openapi/peep-api.v1.json`, and the route answers 404 for another tenant's revision. Mutation N11 is killed |
| PR-S3ENV-008 | OBS | **VERIFIED_CLOSED** | Every tamper case on a frozen design is caught by the stored-hash check. Spec changed, version left as it was: `the stored generation version is not the hash of its specification`. Spec changed with a recomputed version: `stored point … differs from its regeneration`. Extra spec field with a recomputed version: `does not regenerate (REQ_SCHEMA_INVALID…`. Bound path in the spec changed with a recomputed version: `differs from its regeneration`. A point record's bound path changed: `differs from its regeneration`. In every case `content_hash_ok False` as well. Another generator version alone: `verify True []`, replay `REPRODUCED`. Mutation N12 is killed |
| PR-S3ENV-009 | OBS | **VERIFIED_CLOSED** | The DR-071 item 2 wording is corrected |

## 3. Check of `element_port.canonical_path` (lead's item 3)

- **Module ownership.** The function lives in WP4A's port module. WP3 calls it, and `element_paths`, only under `as_module(c, "peep_wp4a")`. Calling it as `peep_wp3` without the switch is refused: `WP3-DIRECT refused InsufficientPrivilege permission denied for table net_instance`. `test_code_sweep.py` passes. Ownership is respected.
- **Tenant scope.** Everything it reads has row-level security forced: `RLS [('design_object', True, True), ('net_alias', True, True), ('net_instance', True, True), ('port_instance', True, True)]`. For another tenant, the same revision id resolves nothing: `CANON False None None None None`, against `CANON True sys#pos[dclink-1-DC_2W] sys/inverter[1]:AC_OUT None None` for the owner. A malformed path and an unknown path both give None.
- **Cycles and long merge chains.** It takes one `merged_into` hop. That is correct only while `_unify` keeps `merged_into` pointing at the final net (it re-points markers at structure.py:787). I could not build a chain through the API: a port that is already bound refuses a second binding (`BIND … 409 BINDING_EXISTS`), and the probe found `CHAINED-MARKERS 0`. In any case `find_bindable` never returns a marker id, because markers are left out and aliases point at the final net. So the hop is never reached with a marker today (mutation N13, which removes it, is equivalent). A cycle cannot form through `_unify`. No finding.
- **Cost.** It reads `element_paths` (every element of the revision) once for each distinct stored path. Runs cache the result for each path, so the cost grows with the number of bound variables, not with the number of points. Acceptable.

## 4. Findings (new in round 2)

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3ENV-010 | MAJOR | `generation.py::EnvelopeGenerationImpl._bindings`; `revision_port.generated_bindings`; `runs.gather_inputs` (`raw["__contexts__"][ckey][…] = v`) | **Two ranges of one specification may bind the same definition at the same element.** Generation accepts this. At every point the run then keeps only one of the two values: the one whose variable name sorts last (`v_in_min` beats `v_in_max`). It says nothing. The point's coordinates still show the other value as if it were used. A user-supplied value is dropped without a word, which breaks CLAUDE.md "never silently" and the E.9 one-value-per-binding rule. **This is reachable with shipped definitions** (`port.dc_bus.v_dc_lo` is INPUT). It was already there in round 0 and I missed it in round 1 | Probe: `v_in_min` 500…600 and `v_in_max` 700…800, both bound to `port.dc_bus.v_dc_lo` at `sys/inverter[1]:DC_IN`, give `TWICE-PORT 200`. Then `{'v_in_max': 800.0, 'v_in_min': 500.0} {'port.dc_bus.v_dc_lo@sys/inverter[1]:DC_IN': 500 V}` and the same at all four corners; `TWICE-PORT-FINDINGS []`. The same holds for a net: `TWICE-SAME-NET 200` | (1) In `_bindings`, refuse a specification in which two ranges resolve to the same (definition key, bindable id). Use 422 `REQ_SCHEMA_INVALID` (or `DUPLICATE_QUANTITY_BINDING`), naming `generation.ranges.<second var>.binds`. (2) As a safeguard in `generated_bindings`, two coordinates of one point that land on the same (path, definition) are a run finding, and the point reads None (UNKNOWN) there. The last value must never silently win. (3) Add HTTP tests: the refusal, and one at the run level with a stored pair |  — | NEW |
| PR-S3ENV-011 | MAJOR | `service.move_net_parameters` and `recheck_quantity_overlaps` (WP3's merge port, called by `structure._unify`); `revision_port.generated_bindings`; `runs.gather_inputs` | **A port binding that merges two nets does not check generated bindings.** DR-019 / GC-03 (APPROVED) refuse a merge with `DUPLICATE_QUANTITY_BINDING` when both nets carry the same definition in the same context. That check reads `wp3.parameter_instance` only, so generated values are ignored. (a) If net A and net B each carry a generated binding of the same definition in one envelope, the merge is accepted. After it, both bindings key to the same path and one side's values are silently lost. (b) An entered point value on net B, at a generated point whose generator binds net A, is moved onto the generated binding by the merge. The run silently uses the generated value and the entered value is lost. Only a later regeneration notices (409). This contradicts OI-134, which lists "the competing value at the same binding (GENERATED_VALUE_CONFLICT)" as applied. This is the merge part of the PR-S3ENV-001 scenario. It needs an INPUT net definition: today these are FIXTURE only, as for 001 | (a) Corners of `v_in_min` on `sys/inverter[1]#P` (500/700) and `v_in_max` on `sys/dclink[1]#P` (600/800). Binding the ports gives `MERGE 201`. Each layer then holds one value, always the `v_in_min` side: points (500, 600) → `500 V`, (700, 800) → `700 V`, (700, 600) → `700 V`, (500, 800) → `500 V`. `FINDINGS []`; the run findings name nothing; `REGEN 200 … True`, so regeneration is accepted too. (b) `ENTER-AT-L1 200` (555 V at the point on the DC-link net), then `MERGE2 201`, then `LAYER2 … {'net.dc_rail.v_dc@sys#pos[dclink-1-DC_2W]': 700 V}`. The entered row still exists (`ENTERED-ROWS [('ENV-S3/C-3342091027EB', True)]`). `FINDINGS2 []`. Only `REGEN2 409 GENERATED_VALUE_CONFLICT` notices | (1) Extend WP3's merge port, which runs in the binding transaction, to refuse with `DUPLICATE_QUANTITY_BINDING` when the old and new net (i) are both bound with the same definition key by one envelope's generation (its spec or any generated point's record), or (ii) one carries such a generated binding and the other an entered value of that definition key at one of that envelope's generated points. (2) Keep the run-level safeguard from PR-S3ENV-010 (2), and add one more: an entered value and a generated value under the same key at one point are a finding, never a silent overwrite. (3) Add HTTP tests for (a) and (b), using the FIXTURE INPUT net definition the current tests already publish |  — | NEW |
| PR-S3ENV-012 | MINOR | `revision_port.generated_bindings` (unresolved branch); `generation.entered_value_conflict`; DR-071 item 5; RESPONSE_r1 §1 | **`GENERATED_BINDING_UNRESOLVED` does not make the point read UNKNOWN.** The `None` goes under the dead stored key, which nothing reads. A method reads the element's live key, and so gets the DESIGN_WIDE value: exactly what DR-071 item 5 and the response say cannot happen. While a stored path is unresolved, any entered write of the same definition at that point also fails with `404 PATH_NOT_FOUND`, because `entered_value_conflict` resolves the dead path. Latent today: no route renames or deletes an element, generation stores the canonical path, and merges keep aliases. I reached it only by changing data in a DRAFT | Probe: the generated `p_out` is bound at `AC_OUT`, PF is generated at 0.9, and DESIGN_WIDE P is 100 kW. With the stored path changed to `sys/inverter[9]:AC_OUT`, `i_l` goes from `OK 77.29` / `OK 123.66` to `OK 154.58` at both points (154.58 A = 100 kW at PF 0.9). Only the run note `GENERATED_BINDING_UNRESOLVED: …` reports it. With the port path renamed instead: `UNR-PUT-SAME-DEF 404 PATH_NOT_FOUND`, `UNR-REGEN 404 PATH_NOT_FOUND`. Mutations N03, N04 and N05 survive: no test covers this branch | Make an unresolved stored path block what it would corrupt. Either refuse the run (422, the finding as detail, "regenerate the envelope"), or mark every result at the affected points UNKNOWN_INPUT. Do not rely on a `None` under a key nobody reads. In `entered_value_conflict`, treat a stored path that does not resolve as "not this binding" (no 404). Correct the DR-071 item 5 wording, and add one test (a data change in a DRAFT is acceptable as the trigger) |  — | NEW |
| PR-S3ENV-013 | MINOR | `generation.py::generate` (`changed_vars`: `was.get(var) != co`) | After a milestone, a regeneration whose only change is the stored path of a merged net is refused with `LOCK_STAGE_PASSED`, although no value changes. The lock diff compares the whole coordinate record, including the path text. This is the PR-S3ENV-002 class again (refusing unchanged values). The run still reads the right values, so the effect is only a refused, harmless regeneration | `LOCKED-PUT 200` (`net.dc_rail.v_dc` DESIGN_WIDE, locked at REQUIREMENTS_BASELINE); milestone; `NOOP-BEFORE-MERGE False`; `MERGE3 201`; then `NOOP-AFTER-MERGE 409 LOCK_STAGE_PASSED ['ENV-S3/C-3342091027EB', 'ENV-S3/C-E7B253991028']`; `RUN-AFTER-MERGE-READS [500, 700]` | For the lock diff, compare (value, unit, definition key, resolved bindable id) for each coordinate. A path rewrite to the same bindable is not a change. Add a test |  — | NEW |
| PR-S3ENV-014 | MINOR | `tests/db/test_s3env_api.py` | Some fix mechanisms have no killing test (§5). N03, N04 and N05 (unresolved path: value kept, finding dropped, finding not passed to the run) have no test at all. N06 and N07 (lock diff on kept points only by added points, or by value only) also survive. Yet the real code does refuse binding a kept coordinate to a locked definition after a milestone (`LOCK-BIND-KEPT 409`). The response's "each fix fails its test when removed" holds for the 13 mutations it lists, not for these | §5 | Add one test for each: an unresolved stored path (with the PR-S3ENV-012 fix), and "after a milestone, binding a kept coordinate to the locked definition is refused" |  — | NEW |
| PR-S3ENV-015 | OBSERVATION | `test_a_net_merged_after_generation_still_receives_the_generated_values` (`staleness.current is False`) | The staleness assertion proves less than it seems. The first run has no planned analyses (`"fingerprinted": false, "stale_outputs": 0`), so it is "not current" after any change. That a merge stales exactly the results that read the moved values is not shown. It cannot be shown today, because no shipped method or rule reads an INPUT net quantity | `STALENESS {"current": false, "fingerprinted": false, "stale_outputs": 0, "stale_constraint_results": 0, …}` | No change now. When a method or rule reads a net quantity, add a fingerprinted run and check `stale_outputs` after a merge |  — | NEW |
| PR-S3ENV-016 | OBSERVATION | `envelope_generators.normalise` (`partition("@")`) | `key@` (empty version) is accepted as "no version", and `@01.4.0` gives `404 DEFINITION_NOT_FOUND` rather than 422. Both behave the same as an entered value (`service._definition` uses the same partition), so this is consistent | `VER 'port.ac_3ph.pf@' {} 200 … {'definition': 'port.ac_3ph.pf'}`; `VER 'port.ac_3ph.pf@01.4.0' {} 404 DEFINITION_NOT_FOUND` | Optional: refuse `key@` with 422 in both places |  — | NEW |

## 5. Mutation campaign (each defect on its own; `test_s3env_api.py` and `test_envelope_generators.py`)

| # | Planted defect | Result |
|---|---|---|
| M01 | key canonicalised to 6 significant digits | killed (`test_values_differing_in_the_seventh_digit_are_two_points`) |
| M04 | conflict check ignores the element | killed (`test_an_entered_value_at_another_element_of_a_generated_point_is_accepted`) |
| M06 | UNKNOWN corner key without its bound | killed (`test_both_bounds_unknown_give_two_corners_with_their_own_keys`) |
| M07 | exclusion ignores a degenerate range | killed (`test_an_exclusion_of_either_bound_removes_the_point_of_a_degenerate_range`) |
| M08 | bound definitions not pinned | killed (`test_a_requested_definition_version_is_honoured_and_pinned`) |
| M13 | stored points the spec does not give are ignored | killed (`test_a_generated_context_that_the_specification_does_not_give_is_a_finding`) |
| M18 | `last_regeneration` updated only on additions | killed (`test_a_specification_without_generators_is_refused_and_an_explicit_empty_list_clears`) |
| N01 | typed path stored at generation (001a) | killed (alias test) |
| N02 | stored path not resolved in the run (001b) | killed (merge test) |
| N03 | unresolved path keeps its value | **SURVIVED** |
| N04 | unresolved path gives no finding | **SURVIVED** |
| N05 | `gather_inputs` drops the generation findings | **SURVIVED** |
| N06 | lock diff looks at added points only | **SURVIVED** |
| N07 | lock diff compares the value only, not the binding | **SURVIVED** |
| N08 | requested version dropped at resolution | killed |
| N09 | version form not checked | killed |
| N10 | specification without `generators` accepted | killed |
| N11 | list counts named points instead of generated ones | killed |
| N12 | version-is-hash check removed | killed (`…quarantines_the_replay[specification]`) |
| N13 | `canonical_path` without the merge hop | SURVIVED. Equivalent: `find_bindable` never returns a marker id (§3) |
| N14 | `canonical_path` ignores aliases | killed (merge test) |

## 6. Acceptance-criteria check (changes since round 1 only)

| AC | Status | Note |
|---|---|---|
| 4 UNKNOWN bounds / no silent default | PARTIAL | Alias and single-merge cases are fixed. A duplicate binding (PR-S3ENV-010), a colliding merge (PR-S3ENV-011) and a latent unresolved path (PR-S3ENV-012) can still put a value other than the generated one into a point without saying so |
| 5 Validation | PARTIAL | Version forms and `generators` are now checked. A duplicate binding is not refused (PR-S3ENV-010) |
| 8 Regeneration and staleness | MET for ports, objects and single-net merges | Targeted staleness after a merge is not verifiable (PR-S3ENV-015) |
| 9 Entered values protected | PARTIAL | A merge can move an entered value under a generated binding without refusal (PR-S3ENV-011 b) |
| 10 Frozen designs | MET | Replay after a merge reproduces; tampering is detected by the stored hash (§2, 008) |
| 12 HTTP | MET | List route bounded; OpenAPI up to date; 404 sweep and API contract pass |
| Others | MET as in round 1 | Unchanged by the fix diff |

## 7. Validation-claims check

The response's test counts for the files I ran are consistent (324 passed across the files I named). The new tests named in RESPONSE_r1 §1 exist and pass, and each kills its round-1 mutation. Two claims are too strong:

- "a stored path that names nothing … the point reads UNKNOWN there (never the DESIGN_WIDE value)" (RESPONSE §1, DR-071 item 5). This is false (PR-S3ENV-012).
- The 001 sweep in RESPONSE §1 ("No other place found") misses the merge port, which moves entered net values without looking at generated ones (PR-S3ENV-011). It also misses the duplicate binding inside one specification (PR-S3ENV-010).

## 8. Items the reviewer could not verify

- The effect of PR-S3ENV-011 on a computed **result**. No shipped method or rule reads an INPUT net quantity, so the evidence stops at the run's input layer. For PR-S3ENV-010 and PR-S3ENV-012 the effect at the input layer, and for 012 also on `i_l`, is shown.
- Deleting or renaming an element through the API. No such route exists. The unresolved case was reached only by changing data in a DRAFT.
- Long merge chains and cycles through the API (blocked by `BINDING_EXISTS` with the available topologies). §3 gives the reasoning from the code.
- Targeted impact staleness after a merge (PR-S3ENV-015).
- The full suite (the author reports 2,722 passed, 267 skipped). As instructed, I did not rerun it.

## 9. Decisions the reviewer believes need the owner

1. **E-11…E-14** (all PROPOSED), as built.
2. **Duplicate bindings** (PR-S3ENV-010): refuse two ranges that bind one input (recommended), or define a precedence. Silently keeping whichever value comes last alphabetically is not acceptable either way.
3. **Merges and generated values** (PR-S3ENV-011): refuse the merge, as GC-03 does for entered values (recommended), or allow it and report the collision at the run as UNKNOWN.
4. **Unresolved generated bindings** (PR-S3ENV-012): refuse the run, or mark the point's results UNKNOWN_INPUT.

## 10. Outcome

**REWORK_REQUIRED**, because of PR-S3ENV-010 and PR-S3ENV-011 (both MAJOR). All nine round-1 findings are verified closed. The MINOR findings (012–014) and observations (015, 016) can be fixed in the same round; none of them alone would block acceptance.
