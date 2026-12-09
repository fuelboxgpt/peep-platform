# Review — S3-ENV — DELIVERABLES — round 3 (last round)

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Claude Opus 5.5). I took no part in writing this code (task review, DR-061). 2026-12-10 |
| Reviewed branch / commit | `task/S3-ENV` at 786ebff. Fix diff: `git diff 76054d8..786ebff` (16 files) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-ENV/REVIEW_claude_S3ENV_r2.md`, `RESPONSE_r2.md`, `DECISIONS.md` (E-15…E-18); `docs/adr/DR-071.md`; register row OI-134 (`register_data.py`); Rev 3.0 `E_parameters.md` E.9 (binding, duplicate-quantity rule); `T_governance.md` DR-019 row; `contracts/schemas/common/ids.schema.json` (`semver`), `contracts/schemas/domain/parameter_package.schema.json`; code: the whole fix diff, plus `generation.py` (`_bindings`, `generate`, `_locks`, `_no_entered_bound_values`, `entered_value_conflict`, `merge_clash`), `revision_port.generated_bindings`, `runs.gather_inputs`, `service.py` (`_definition`, `_write` overlap check, `move_net_parameters`, `recheck_quantity_overlaps`), `structure.py` (`_unify`, `_move_net_parameters`), `element_port.py` (`resolve_bindable`, `canonical_path`), `envelope_generators.py` (`normalise`, `points`, `record`); the new tests in `tests/db/test_s3env_api.py` |
| Outcome | **ACCEPT**. No CRITICAL or MAJOR finding is open. Both round-2 MAJOR findings (010, 011) are verified closed. Two new MINOR findings (017, 018), one MINOR test gap (021) and two observations are recorded for follow-up; none blocks acceptance |

## 1. Validation runs (my own runs, quoted)

All runs used `PEEP_TEST_DSN="host=/tmp/pg5559 port=5559 user=postgres dbname=postgres" PEEP_REQUIRE_DB=1` and `PYTHONPATH=/tmp/wt-s3env/src`, on PostgreSQL 16 with 2 shared CPUs. Each test made its own fresh database. As instructed, I did not rerun the full suite.

| Run | Result |
|---|---|
| `tests/db/test_s3env_api.py tests/parameters/test_envelope_generators.py tests/db/test_parameters.py tests/db/test_structure.py tests/api/test_api_contract.py tests/contracts/test_code_sweep.py tests/contracts/test_migration_heads.py tests/contracts/test_registers_in_sync.py tests/contracts/test_shipped_packages.py tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id` | `491 passed in 131.61s (0:02:11)` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| `ruff check src tests` | `All checks passed!` |
| Round-2 probes (`/tmp/rev-env2/.../test_probe_env2.py`), rerun unchanged on 786ebff | 17 passed (print probes). Outputs quoted in §2 |
| Round-3 probes through HTTP and PostgreSQL (scratch, not committed: `/tmp/rev-env3/p/tests/db/test_probe_env3.py`) | `11 passed`, then `2 passed`, then `1 passed` (three batches). Outputs quoted in §2 and §4 |
| Mutation campaign: 27 planted defects, each on its own, against `test_s3env_api.py` and `test_envelope_generators.py` (`/tmp/rev-env3/mutate.py`, `mutate2.py`) | 21 killed, 6 survived (§5). Every survivor is a precision gap (too much refused or made UNKNOWN), never a silent value. The real code is shown precise by probes |

## 2. Closure of the round-2 findings

| ID | Round-2 severity | Closure | Evidence (my own) |
|---|---|---|---|
| PR-S3ENV-010 | MAJOR | **VERIFIED_CLOSED** | Round-2 probes: `TWICE-PORT 422 REQ_SCHEMA_INVALID` (was 200, last variable won); `TWICE-SAME-NET 422 REQ_SCHEMA_INVALID`. Across two envelopes (allowed, since a point belongs to one envelope; E.9 counts per context): `TWO-ENV 200 200`, each point reads its own value (`ENV-S3/C-… 600.0 / 500.0`, `ENV-B/C-… 700.0 / 800.0`), `TWO-ENV-FINDINGS []`. A range used by CORNERS and by a NAMED generator: `RANGE+NAMED-ONE-RANGE (200)`, points 600 / 500 / `ENV-S3/NP 550.0`. Two ranges on one input, one used only by CORNERS and one only by NAMED: `422 REQ_SCHEMA_INVALID ['v_in_max', 'v_in_min']` (see 020). A NAMED generator point that takes the key of the envelope's own named point: `NAMED-COLLIDES-OP1 (409, 'RESOURCE_EXISTS') ['ENV-S3/OP1']`, and the entered value at `OP1` stays readable (`OP1-READS … 650`). Run safeguard, with a pair stored by a data change in one point only: `DUP-VDC {'ENV-S3/C-1C73F3B5023F': None, …other seven points 500/600}`, `DUP-PF` unchanged at all eight points, `GENERATED_BINDING_DUPLICATE: port.dc_bus.v_dc_lo@sys/inverter[1]:DC_IN at ENV-S3/C-1C73F3B5023F is set by v_in_max, v_in_min; read as UNKNOWN there`. So the safeguard is narrow. Mutations X01–X04 are killed |
| PR-S3ENV-011 | MAJOR | **VERIFIED_CLOSED** | (a) generated + generated: `MERGE 409 … DUPLICATE_QUANTITY_BINDING`. Each net keeps its own values, `FINDINGS []`, `REGEN 200 … False`. **Atomicity:** a snapshot of `net_instance`, `net_alias`, `net_membership` (both rails), `port_binding`, `parameter_instance` and the entity count, taken before and after the refused binding, is identical (`GG-ATOMIC True []`, `port_binding []`). (b) generated + entered at a generated point: `MERGE2 409 DUPLICATE_QUANTITY_BINDING`. An UNKNOWN corner counts as a generated binding too: `UNK-MERGE (409)`. (c) entered + entered (S1) is unchanged: same context `EE-SAME-CTX (409, 'DUPLICATE_QUANTITY_BINDING') True` (snapshot unchanged); other contexts `EE-OTHER-CTX (201)`. (d) Generated on the inverter net and an entered DESIGN_WIDE value on the link net: E.9 counts one value per (bindable, definition, **context**), so this is not a clash. Correctly accepted, `G-DW-MERGE (201)`. After the merge the DESIGN_WIDE value is on the merged net (`640 V`), the points read their generated values (`700`, `500`), `OP1` has no layer value and falls through to 640, and there are no findings. Precision: an entered value on the link net at a point of a generator that does not bind the inverter net is accepted, `PREC-MERGE (201)`, and read there (`ENV-S3/NP 611`). **Module boundary:** `merge_clash` lives in WP3 and reads only WP3 tables; it resolves paths through WP4A's port (`resolve_bindable` under `as_module(c, "peep_wp4a")`). `structure.py` contains no `wp3.` reference; `test_code_sweep.py` passes. It is called by `move_net_parameters` in the binding transaction (`_unify` line 783), after the membership update but before the alias and `merged_into` updates, so both nets still resolve to themselves. Run safeguard `GENERATED_VALUE_CONFLICT`: the author's test passes, and X10 and X11 (keep one value) are killed. Mutations X05, X06 and X09 are killed. X07 and X08 (refusing too much) survive: §5, PR-S3ENV-021 |
| PR-S3ENV-012 | MINOR | **VERIFIED_CLOSED** (one follow-on: PR-S3ENV-018; scope note: PR-S3ENV-019) | Round-2 probe: `UNRUN … OK 77.29 -> UNKNOWN_INPUT`, `OK 123.66 -> UNKNOWN_INPUT` (was 154.58 A from DESIGN_WIDE), with the finding `GENERATED_BINDING_UNRESOLVED … port.ac_3ph.p is read as UNKNOWN at …`. `UNR-PUT-SAME-DEF 200` (was 404). Narrowness, with one point of four tampered and a NAMED point beside it: `MASK-IL` gives `UNKNOWN_INPUT` at the tampered point only; `OK 123.66 / 73.22 / 117.15` at the other three corners; `ENV-S3/NP OK 146.44` and `OP1 OK 146.44`, which use the DESIGN_WIDE 100 kW correctly at points not affected. `power_factor` and `v_ll_rms` are not masked anywhere. One finding names the tampered point only. The only collateral is the same definition on **another element** at the affected point: `EXPLICIT ENV-S3/C-58082DB9C4AC {'port.ac_3ph.p@sys/inverter[1]:AC_OUT': None, 'port.ac_3ph.p@sys/inverter[2]:AC_OUT': None}` (019). Mutations N03, N04, N05, X12, X15 and X16 are killed |
| PR-S3ENV-013 | MINOR | **VERIFIED_CLOSED** | `NOOP-AFTER-MERGE 200` (was 409). Rebinding a kept coordinate from an unlocked element to the locked one with the same values is still refused: `REBIND-TO-LOCKED (409, 'LOCK_STAGE_PASSED')`, naming both points. X17 is killed. N07c (element left out of the diff) survives: §5 |
| PR-S3ENV-014 | MINOR | **VERIFIED_CLOSED** | N03, N04, N05 and N06 are each killed by the named tests. N07 in its round-2 form is killed (`test_after_a_milestone_binding_a_kept_coordinate_to_a_locked_definition_is_refused`). One narrower variant survives (N07c, §5) |
| PR-S3ENV-015 | OBS | **VERIFIED_CLOSED** | The test now asserts `(current, fingerprinted, stale_outputs) == (False, True, 0)` and passes |
| PR-S3ENV-016 | OBS | **VERIFIED_CLOSED** | `@`, `@01.4.0`, `@1.4`, and `1.4.0 ` with a trailing space give 422 on both paths; `@1.4.0` and `{"version": "1.4.0"}` give 200; `@9.0.0` gives 404. **Pre-release forms:** the contract `$defs/semver` (`^(0\|[1-9]\d*)\.(0\|[1-9]\d*)\.(0\|[1-9]\d*)$`) is the same pattern as `_VERSION`, and allows no pre-release or build suffix. No shipped package under `packages/` has a version outside it (scan: `[]`). No test, route or UI passes another form to `ParameterServiceImpl._definition`; `allocations._definition` and `runs._definition` are separate functions and are not affected. `test_shipped_packages.py` and the S1/S2 parameter tests pass. X18, X19 and X20 are killed |

## 3. Check of the author's sweep (RESPONSE_r2 §1)

The sweep is right for one class: one **binding** (definition key, element) receiving two values. It does not cover the E.9 duplicate-quantity rule across **bindable kinds**, which is the same quantity identity at an overlapping location under a different bindable type (N-05; DR-019 / GC-03 recheck on merges). OI-134 (a) records part of this, but only for "an entered value at a generated point". My probes show that the gap also has two other routes (PR-S3ENV-017).

## 4. Findings (new in round 3)

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3ENV-017 | MINOR | `generation.py::_bindings`; `service.ParameterServiceImpl._write` (overlap check reads `parameter_instance` only); `service.recheck_quantity_overlaps` / `move_net_parameters` (second loop); register OI-134 (a) | **E.9 duplicate-quantity rule across bindable kinds is not applied to generated values on three routes, and OI-134 (a) names only one of them.** The same pair entered by hand is refused on every route. Latent: no shipped INPUT definitions share a quantity identity across bindable kinds (`port.dc_bus.v_dc` and `net.dc_rail.v_dc` are both DERIVED, and generation sets INPUT only). So it is reachable only with FIXTURE definitions, like 011 was. No value is lost, but two contradicting values of one physical quantity sit at one point with no finding | FIXTURE `params.core` with `port.dc_bus.v_dc` and `net.dc_rail.v_dc` made INPUT. Entered + entered at `OP1`: `XK-ENTERED-ENTERED (409, 'DUPLICATE_QUANTITY_BINDING')`. (1) In one specification: `XK-GEN-GEN (200)`; the point holds `net.dc_rail.v_dc@sys#pos[dclink-1-DC_2W]: 610 V` and `port.dc_bus.v_dc@sys/inverter[1]:DC_IN: 700 V`, findings `[]`. (2) At entry: generated port value plus an entered net value at that point gives `XK-GEN-ENTERED (200)`. This is the case OI-134 (a) records. (3) Through a merge: generated port value on `DC_IN`, entered net value on the link net at that point, gives `XK-MERGE (201)`. The entered + entered equivalent gives `XK-MERGE-ENTERED (409)` | Now: reword OI-134 (a) so it names all three routes (within one specification, at entry, and at a merge through `recheck_quantity_overlaps`), and keep the S3-exit gate. With the S3 stage review (OI-134 "Apply"): (i) in `_bindings`, refuse two bound ranges with the same `quantity_identity` at overlapping locations under different bindable kinds; (ii) in `_write`, also check the generated coordinates of the target point; (iii) in `recheck_quantity_overlaps`, also check generated coordinates of the merged net's contexts. Add one HTTP test for each, with the FIXTURE above | — | NEW |
| PR-S3ENV-018 | MINOR | `generation.entered_value_conflict` (the PR-S3ENV-012 "not this binding" branch) together with `runs.gather_inputs` (unresolved mask) | **A value entered at a point whose generated binding no longer resolves is accepted, then ignored, and the design cannot then be repaired through the API.** The run masks every key of that definition at the point, the new entered value included. Regenerating the stored specification then refuses, because the entered value now meets the regenerated binding. There is no route that deletes a parameter value, and `GENERATED_POINT_IN_USE` refuses removing the point. The run does carry `GENERATED_BINDING_UNRESOLVED`, so it is not fully silent. Latent: an unresolved stored path is reachable only by a data change in a DRAFT. A related point: when the **specification's** path is the dead one, the finding's advice "(regenerate the envelope)" fails with `404 PATH_NOT_FOUND` unless the user sends a corrected specification | One of four points tampered: `put(port.ac_3ph.p, 60 kW, at that point)` gives 200. Then `ENTERED-AT-DEAD-POINT None` (the run reads UNKNOWN, not 60 kW), and `REGEN-AFTER-DEAD (409, 'GENERATED_VALUE_CONFLICT')`. Round-2 probe with the port renamed: `UNR-REGEN 404 PATH_NOT_FOUND` | In `entered_value_conflict`, when a coordinate of the same definition at that point has a stored path that resolves to nothing, refuse with 409 `GENERATED_VALUE_CONFLICT` ("the generated binding of <def> at <point> names no element; regenerate the envelope first"). Do not accept a value the run will mask. Change the last line of `test_an_unresolved_generated_binding_reads_unknown_where_the_method_reads_it` to expect that 409. Word the run finding as "regenerate the envelope (send a corrected specification if its binding path no longer exists)" | PR-S3ENV-012 | NEW |
| PR-S3ENV-019 | OBSERVATION | `runs.gather_inputs` (unresolved mask); owner card E-17 | The mask covers the definition on **every element** at the affected point, not only the element the dead path meant (which cannot be known). DR-071 item 5 says this ("under every key it has a value"). Owner card E-17 ("that quantity unknown at the affected points") and the finding text do not mention other elements, such as a second inverter | `port.ac_3ph.p@sys/inverter[2]:AC_OUT` (DESIGN_WIDE 90 kW) reads `None` at the affected point only; at every other point it has no layer entry and reads 90 kW | No code change. Add one sentence to E-17 and to the finding: "every element's value of <def> at that point is read as UNKNOWN" | — | NEW |
| PR-S3ENV-020 | OBSERVATION | `generation._bindings` (E-15) and `merge_clash` (i) | Both rules work at the specification level, not per point. Two ranges that bind one input but are used by different generators are refused, although no point would carry two values. A merge of two nets whose ranges are used by different generators is also refused. This is safe (a refusal, never a silent value) and the two rules agree with each other: after such a merge, the specification itself would fail `_bindings` | `RANGE+NAMED-TWO-RANGES (422, 'REQ_SCHEMA_INVALID') ['v_in_max', 'v_in_min']`; `SPLIT-GEN-MERGE (409, 'DUPLICATE_QUANTITY_BINDING')` with `v_in_min` (generator C, inverter net) and `v_in_max` (generator D, link net) | No change. If the owner wants the per-point rule, say so in the answer to E-15 / E-16 | — | NEW |
| PR-S3ENV-021 | MINOR | `tests/db/test_s3env_api.py` | Six planted defects survive (§5). In each, the code refuses too much or makes too much UNKNOWN: (ii) refusing in any context or for any generator's points (X07, X08), masking at every point (X13) or every definition (X14), and the lock diff ignoring the element (N07c). The real code is precise (probes `G-DW-MERGE 201`, `PREC-MERGE 201`, `MASK-IL`, `REBIND-TO-LOCKED 409`), but no test pins this. A later change could make correct values UNKNOWN, or refuse valid merges, without a failing test | §5 | Add assertions to the existing tests: generated on one net with an entered DESIGN_WIDE value on the other merges (201), and an entered value at a point of another generator merges (201); in the unresolved test, tamper one point only, and assert the other points and other definitions keep their values; after a milestone, rebinding a kept coordinate from another element to the locked one is refused | PR-S3ENV-014 | NEW |

## 5. Mutation campaign (each defect on its own; `test_s3env_api.py` and `test_envelope_generators.py`)

| # | Planted defect | Result |
|---|---|---|
| N03 | unresolved pair not recorded (no mask) | killed (`…unresolved_generated_binding_reads_unknown…`) |
| N04 | unresolved path gives no finding | killed (same) |
| N05 | `gather_inputs` drops the generation findings | killed (`…stored_duplicate_binding…`) |
| N06 | lock diff on added points only | killed (`…binding_a_kept_coordinate_to_a_locked_definition…`) |
| N07 | lock diff on the value only (round-2 form) | killed (same) |
| N07b | lock diff identity = value only, when both are bound | **SURVIVED** |
| N07c | lock diff identity leaves out the element | **SURVIVED** (real code refuses: `REBIND-TO-LOCKED 409`) |
| X01 | twin check removed | killed |
| X02 | twin compares the key only (not the element) | killed (merge test: the inverter-net and link-net ranges are refused) |
| X03 | duplicate safeguard keeps the value | killed |
| X04 | duplicate safeguard removed | killed |
| X05 | merge clash (i) removed | killed |
| X06 | merge clash (ii) removed | killed |
| X07 | merge clash (ii) for an entered value in any context of the other net | **SURVIVED** (real code accepts DESIGN_WIDE: `G-DW-MERGE 201`) |
| X08 | merge clash (ii) for points of any generator | **SURVIVED** (real code accepts: `PREC-MERGE 201`) |
| X09 | merge port does not call `merge_clash` | killed |
| X10 | run conflict keeps the generated value | killed |
| X11 | run conflict keeps the entered value silently | killed |
| X12 | unresolved mask removed | killed |
| X13 | unresolved mask at every point | **SURVIVED** (real code is narrow: `MASK-IL`) |
| X14 | unresolved mask on every definition at the point | **SURVIVED** (real code keeps pf and V_LL) |
| X15 | unresolved mask on layer keys only (DESIGN_WIDE value read) | killed |
| X16 | conflict check 404s on a dead stored path | killed |
| X17 | lock diff on the path text | killed |
| X18 | version form allows leading zeros | killed |
| X19 | entered values skip the version form check | killed |
| X20 | version form allows `key@` | killed |

N07b and N07c have one cause: no test rebinds a kept, already bound coordinate to another element. The six survivors are PR-S3ENV-021.

## 6. Acceptance-criteria check (changes since round 2 only)

| AC | Status | Note |
|---|---|---|
| 4 UNKNOWN bounds / no silent default | MET | 010, 011 and 012 are closed. The masking is narrow to the point (019 notes the other-element scope) |
| 5 Validation | MET | Duplicate bindings and version forms are refused. Cross-kind quantity identity (017) is recorded under OI-134 (a), gated at S3 exit |
| 8 Regeneration and staleness | MET | Lock diff by element (013); fingerprinted staleness after a merge (015) |
| 9 Entered values protected | MET, with 018 (latent) | Merges no longer move an entered value onto a generated binding. 018 is reachable only by a data change |
| 10 Frozen designs | MET | Unchanged; round-2 tamper probes give the same results |
| 12 HTTP | MET | OpenAPI up to date; API contract and 404 sweep pass |
| Others | MET as in round 2 | Not touched by the fix diff |

## 7. Validation-claims check

The test counts for the files I ran agree with the response. Every new test named in RESPONSE_r2 §1 exists and passes, and each mutation listed in RESPONSE_r2 §3 is killed in my campaign, in an equivalent form. Two claims are slightly too strong:

- "Sweep for the 010/011 class … across envelopes …": correct for one binding, but it does not look at the cross-kind duplicate-quantity rule (017).
- "an entered P at the point accepted" is presented as a fix (012b). It is accepted, but the run masks it, and it then blocks regeneration (018).

## 8. Items the reviewer could not verify

- The effect of 017 on a computed **result**. No shipped method or rule reads an INPUT net quantity, so the evidence stops at the run's input layer.
- Deleting or renaming an element through the API. No such route exists. As in round 2, the unresolved cases were reached only by data changes in a DRAFT.
- The full suite (the author reports 2,733 passed, 267 skipped). As instructed, I did not rerun it.
- Outside S3-ENV scope, seen while probing: two envelopes of one revision that both declare a named point with the same name (`OP1`) make `POST /revisions/{id}/envelopes` fail with an unhandled `UniqueViolation` on `operating_context_design_revision_id_legacy_key_key` (HTTP 500, "unhandled error" logged). `create_envelope` is S1 code that this branch does not change. It should be raised as its own ticket.

## 9. Decisions the reviewer believes need the owner

1. **E-15…E-18** (all PROPOSED), as built. Answering E-15 / E-16 also settles PR-S3ENV-020: per specification (as built) or per point.
2. **PR-S3ENV-017**: reword OI-134 (a) now and apply it with the S3 stage review (recommended), or apply all three routes before S3 exit in a follow-up task.
3. **PR-S3ENV-018**: refuse an entered value at a point whose generated binding no longer resolves (recommended), or accept it and stop masking entered values in the run.
4. **PR-S3ENV-019**: confirm that "UNKNOWN at the affected points" means every element's value of that definition at those points.

## 10. Outcome

**ACCEPT.** All round-2 findings, including both MAJOR ones (010, 011), are verified closed through the HTTP API, PostgreSQL probes and planted defects. Refused merges are atomic, the module boundary holds, and the run safeguards make values UNKNOWN only where they should. The new findings are MINOR (017 latent and partly recorded in OI-134; 018 latent; 021 tests) or observations (019, 020). They can be fixed in a follow-up, or with the S3 stage review, without blocking this task.
