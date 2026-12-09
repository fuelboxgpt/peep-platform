# S3-ENV — response to the deliverable review, round 2

| Field | Value |
|---|---|
| Review answered | `tasks/S3-ENV/REVIEW_claude_S3ENV_r2.md` (76054d8; REWORK_REQUIRED: two MAJOR, three MINOR, two observations; round-1 findings all closed) |
| Author | Claude, 2026-12-09 |
| Fix commit | f7476f5 on `task/S3-ENV` (this report in the next commit) |
| Status | Claims of the author. Every choice is PROPOSED (DR-071; `DECISIONS.md` E-15…E-18) |

## 1. Findings

| ID | Response | Change | Where | Proving test (`tests/db/test_s3env_api.py`; fails with the fix removed, §3) |
|---|---|---|---|---|
| PR-S3ENV-010 (MAJOR) | ACCEPTED (E-15) | (1) `_bindings` refuses two ranges that resolve to the same (definition key, bindable id): 422 `REQ_SCHEMA_INVALID`, `details.ranges` names both, `field` the second range's `binds`. (2) Run safeguard: `generated_bindings` reports two coordinates of one point on one binding as `GENERATED_BINDING_DUPLICATE` and the point reads UNKNOWN there | `src/peep/parameters/generation.py::_bindings`; `src/peep/parameters/revision_port.py::generated_bindings` | `::test_two_ranges_binding_one_definition_at_one_element_are_refused` (shipped `port.dc_bus.v_dc_lo` at `DC_IN`); `::test_a_stored_duplicate_binding_is_a_run_finding_and_reads_unknown` (pair stored by a data change in a DRAFT) |
| PR-S3ENV-011 (MAJOR) | ACCEPTED (E-16), in the owning module's merge path through WP3's port | `service.move_net_parameters` (WP3's merge port, called by WP4A `structure._unify` in the binding transaction) calls the new `generation.merge_clash` before the rows move: DUPLICATE_QUANTITY_BINDING when (i) one envelope binds the same definition on both nets (specification or a point record), or (ii) one net carries a generated binding and the other an entered value of that definition at a generated point of that envelope whose record binds it. WP4A reads no WP3 table; WP3 resolves paths through WP4A's port (`resolve_bindable`). Run safeguard: an entered and a generated value under one key at one point are `GENERATED_VALUE_CONFLICT` and read UNKNOWN. OI-134 "Applied" list corrected | `generation.py::merge_clash`; `service.py::move_net_parameters`; `runs.py::gather_inputs`; register OI-134 | `::test_a_merge_of_two_nets_with_generated_values_of_one_definition_is_refused` (generated + generated; nothing merged); `::test_a_merge_that_would_put_an_entered_value_on_a_generated_binding_is_refused` (entered at a generated point on the other net; accepted once the value is gone); `::test_an_entered_and_a_generated_value_under_one_key_are_a_finding_and_read_unknown` |
| PR-S3ENV-012 | ACCEPTED (E-17, narrowest: the affected points only) | `generated_bindings` returns the unresolved (definition, point) pairs; `gather_inputs` puts UNKNOWN for that definition at that point under every key it has a value (DESIGN_WIDE, read-through, or the point's layer), so the key a method or rule actually reads is UNKNOWN; finding `GENERATED_BINDING_UNRESOLVED` kept. `entered_value_conflict` treats a path that resolves to nothing as "not this binding" (no 404). DR-071 item 5 and RESPONSE_r1 corrected | `revision_port.generated_bindings`; `runs.gather_inputs`; `generation.entered_value_conflict`; DR-071; RESPONSE_r1 | `::test_an_unresolved_generated_binding_reads_unknown_where_the_method_reads_it` (data change in a DRAFT, as the reviewer did: UNKNOWN_INPUT at both points instead of 154.58 A, two findings; an entered P at the point accepted) |
| PR-S3ENV-013 | ACCEPTED | The lock diff compares (value, unit, definition key, resolved bindable id) per coordinate; a path rewritten to the same element is not a change | `generation.py::generate` (`ident`) | `::test_after_a_milestone_a_path_rewrite_by_a_merge_is_not_a_change` |
| PR-S3ENV-014 | ACCEPTED | Tests for N03–N05 (the unresolved test, plus the stored-duplicate test for N05) and N06–N07 | tests | `::test_an_unresolved_generated_binding_reads_unknown_where_the_method_reads_it`; `::test_after_a_milestone_binding_a_kept_coordinate_to_a_locked_definition_is_refused` |
| PR-S3ENV-015 (obs.) | ACCEPTED (lead: make the run fingerprinted) | The merge test plans the line current, so the first run has input fingerprints; after the merge it is not current, `fingerprinted: true`, `stale_outputs: 0` (no shipped method or rule reads an INPUT net quantity, so no result read the moved values) | test | `::test_a_net_merged_after_generation_still_receives_the_generated_values` |
| PR-S3ENV-016 (obs.) | ACCEPTED (E-18), one shared check | `definitions.version_form_error`: `key@` and versions that are not MAJOR.MINOR.PATCH without leading zeros are 422 `REQ_SCHEMA_INVALID`, for generated values (`normalise`) and entered values (`ParameterServiceImpl._definition`, one line) | `definitions.py`; `envelope_generators.normalise`; `service._definition` | `::test_an_empty_or_malformed_version_is_refused_for_generated_and_entered_values` (3 forms × both paths) |

**Sweep for the 010/011 class** (a binding that can receive two values with one silently winning): within a
specification (refused); across envelopes (a point belongs to one envelope, so two envelopes never write one point's
layer); entered vs generated at entry (`GENERATED_VALUE_CONFLICT`), at regeneration (same), at a merge (011 ii), at
run time (safeguard); generated vs generated at a merge (011 i), at run time (safeguard); a requirement allocated onto a
generated binding replaces it with a finding (DR-057 item 2, unchanged); a method output on the same key replaces it
with a finding (unchanged S3-PLAN rule). For the 012 class (a value written under a key nothing reads): the only other
writer of context layers is the requirement loop, which uses the current binding key.

## 2. Author self-check (tasks/README.md)

1. **Requirements against source text.** E.9 "one value per (revision, bindable, definition, context)" and DR-019 /
   GC-03 (APPROVED: a merge with both nets carrying the definition is DUPLICATE_QUANTITY_BINDING) are now applied to
   generated values; each choice where the lead offered options is an owner card (E-15…E-18).
2. **Claims against code and tests.** Every function and test named above exists under that name (grep on the final
   tree). DR-071 item 5 and RESPONSE_r1's 001 row no longer claim more than the code does.
3. **Real public path.** The new tests are HTTP requests against PostgreSQL (generate, parameter writes, port bindings,
   runs and their evidence, milestones). Exceptions, stated: three tests change stored data in a DRAFT with triggers
   off to reach states the routes refuse (duplicate pair, entered + generated under one key, unresolved path), and the
   entered-value merge test deletes the competing value with SQL (there is no delete route for a parameter value).
   Every fix fails its test when removed (§3).
4. **Owner decisions word for word.** DR-019 / GC-03: the refusal code and the transaction are those of the existing
   merge port. N-14 / PR-S2ST-015: unchanged values pass, changed ones (now by element, not text) are refused.
   CLAUDE.md "never silently" / "UNKNOWN is never defaulted": every duplicate or unresolved case is a finding and UNKNOWN.
5. **Sweeps.** §1 for 010/011/012. 013 class (comparing text instead of identity): the conflict check and the merge
   check resolve paths to ids; the verification compares stored records with records regenerated from the stored
   specification (both hold the stored path, consistent by construction). 016: the same partition is used by
   `service._definition` (now checked) and `normalise` (checked); `allocations._definition` and the read paths take
   keys from published packages, not user text.

## 3. Fix verification (each fix removed alone; named tests run)

| Mutation | Result |
|---|---|
| 010a two ranges on one binding accepted | killed |
| 010b run keeps the last duplicate | killed |
| 011a merge ignores generated values on both nets | killed |
| 011b merge ignores an entered value meeting a generated binding | killed |
| 011c merge port does not call `merge_clash` | killed (2 tests) |
| 011 (2) run overwrites an entered value with a generated one | killed |
| N03 / 012 unresolved path: DESIGN_WIDE value not masked | killed |
| N04 unresolved path gives no finding | killed |
| N05 `gather_inputs` drops generation findings | killed (2 tests) |
| 012b conflict check 404s on a dead stored path | killed |
| 013 lock diff on the path text | killed |
| N06 lock diff on added points only | killed |
| N07 lock diff on the value only | killed |
| 016 version form not checked (both paths) | killed (3 cases) |
| 015 merge test without a fingerprinted run | killed |

## 4. Test result

`PEEP_REQUIRE_DB=1 python3 -m pytest -q -p no:cacheprovider` on f7476f5 (PostgreSQL 16, nice 10, CPUs shared): **2733 passed,
267 skipped, 0 failed** in 1009 s (round 1: 2722 passed). `ruff check src tests migrations tools spikes`: All checks
passed. `python -m peep.api.openapi --check`: up to date.
