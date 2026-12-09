# Review — S3-ENV — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Claude Opus 5.5), no part in the authoring (task review, DR-061), 2026-12-09 |
| Reviewed branch / commit | `task/S3-ENV` at a961d35, stacked on S3-IMP ffacf78; task diff `git diff ffacf78..a961d35` (29 files) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-ENV/TASK_PACKET.md`, `RESULT_r1.md`, `DECISIONS.md`; `docs/adr/DR-071.md`; register rows RC-130, RC-131, OI-130…OI-134 (`register_data.py`); `tasks/S3-entry/S3_PLAN_AND_PACKET.md` row 7; Rev 3.0 `E_parameters.md` E.5, E.6, E.8, E.9; `D_methods_framework.md` D.14.1; `S_roadmap.md` S.3 "S3"; code: `envelope_generators.py`, `generation.py`, `revision_port.py`, `service.py` (diff and `_bindable`, `_editable`, `_ranged`, `_check_variables`), `runs.py` (`gather_inputs`, `_range_errors`, requirement loop), `impact.py` (fingerprints), `allocations.py` (range adoption), `revision/service.py` (`verify_lockfile`), `element_port.py` (`find_bindable`, aliases), `planner.resolve_bind`, `api/routes/parameters.py`, `api/models.py`, migration 0023 (SQL and Alembic), `error_codes.json` diff; tests `tests/db/test_s3env_api.py`, `tests/parameters/test_envelope_generators.py` |
| Outcome | **REWORK_REQUIRED** (one MAJOR finding, PR-S3ENV-001) |

## 1. Validation runs (reviewer's own, quoted)

All with `PEEP_TEST_DSN="host=/tmp/pg5559 port=5559 user=postgres dbname=postgres" PEEP_REQUIRE_DB=1`, PostgreSQL 16, 2 shared CPUs. The full suite was not rerun (instruction).

| Run | Result |
|---|---|
| New and changed test files: `tests/db/test_s3env_api.py tests/parameters/test_envelope_generators.py tests/api/test_api_contract.py tests/contracts/test_migration_heads.py` | `275 passed in 49.79s` |
| Earlier designs and replays: `tests/db/test_s3plan_api.py tests/db/test_s3comp_api.py tests/db/test_s3imp_api.py tests/db/test_s2st_api.py tests/golden` | `210 passed in 711.52s (0:11:51)` (S2 golden hashes, S3-PLAN chain replay, S3-COMP, S3-IMP unchanged) |
| `ruff check src tests migrations tools spikes` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| Reviewer probes through HTTP + PostgreSQL (scratch file, 16 probes, not committed) | `16 passed`; the observations they print are quoted in the findings |
| Migration 0023 on a database holding 0020 data (base code ffacf78 built and froze a design on a 0020 database; then `alembic upgrade head` with this branch; then this branch's code) | `HEAD ('0023',)`; `NULLS (3, 0) (1, 0)` (3 contexts, 1 envelope, no generation values); `RLS [('operating_envelope', True, True), ('operating_context', True, True)]`; `VERIFY True []`; `REPLAY REPRODUCED True` (identical output hash); `GEN-ON-MIGRATED-CHILD 200 2` |
| Trial merge S3-THERM (079f8ed, contains S3-LOSS 59a1f7a) + S3-ENV, conflicts left in the registers only: `test_s3env_api.py test_api_contract.py test_migration_heads.py test_catalogue_and_ports.py test_code_sweep.py tests/parameters` | `299 passed in 150.12s` |
| Mutation campaign: 18 planted defects, each alone, against `test_s3env_api.py` + `test_envelope_generators.py` | 8 killed, 10 survived (§5) |

### Re-derivation of D.14.1 (acceptance 6)

Own probe: generate `SWEEP_D14` (5 loads 20…100 kW × PF {0.90, 0.95, 1.00} × ambient {0, 40} °C), run `ac.three_phase_current` over it, compare each of the 30 points with my own I = P / (√3 · 415 V · PF) to 1e-12:

```
AT100 [(0.9, 154.58), (0.95, 146.44), (1.0, 139.12)]
```

30 contexts; 139.12 / 146.44 / 154.58 A at 100 kW. Met through the public path.

## 2. Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3ENV-001 | MAJOR | `generation.py::_bindings`, `envelope_generators.normalise` (`binds.path` stored as typed); `revision_port.generated_bindings`; `runs.gather_inputs` | A generated value is keyed in the run by the **path string the user typed**, not by the bindable it resolves to. Entered values are keyed by the bindable's current canonical path (`binding_values` via `element_paths`). For a net, `find_bindable` also accepts an **alias** path, and a net merged by a later port binding changes its canonical path. In both cases the generated value lands under a key no method or rule reads, the point silently reads the DESIGN_WIDE value, the generate call reports success, regeneration says `changed: false`, and the user cannot repair it: entering the value at the canonical path is refused with `GENERATED_VALUE_CONFLICT`, because that check resolves ids. This is a silent default (CLAUDE.md "UNKNOWN is never defaulted"; B.5) and an inconsistency between the two value paths. Latent with the shipped FIXTURE packages (their only net definition is DERIVED), reachable with any published INPUT net definition | Probe A (alias path at generation; FIXTURE params.core 1.9.7 makes `net.dc_rail.v_dc` INPUT): `ACTIVE ['sys#pos[dclink-1-DC_2W]'] ALIAS ['sys/inverter[1]#P', …]`; `GEN 200`; point layer `{'net.dc_rail.v_dc@sys/inverter[1]#P': {'qty': {'value': 700.0, 'unit': 'V'}}}` while the DESIGN_WIDE value is `{'net.dc_rail.v_dc@sys#pos[dclink-1-DC_2W]': 650 V}`; `PUT-CANON 409 GENERATED_VALUE_CONFLICT`. Probe B (net merged after generation): `BEFORE-MERGE` and `AFTER-MERGE` layers both keyed `@sys/inverter[1]#P`, `ACTIVE-NOW [('sys#pos[dclink-1-DC_2W]',)]`, `REGEN-AFTER-MERGE 200 False` | (1) In `_bindings`, resolve the binding and store the bindable's canonical path (`element_paths(c, revision)[bid]`), so the stored record never holds an alias. (2) In `generated_bindings`, resolve each stored path to its bindable (`find_bindable`, aliases included) and key the value by the current canonical path, exactly as `binding_values` does; a path that no longer resolves is a run finding, never a silent drop. (3) Tests through HTTP: binding by an alias path, and a port binding that merges the net after generation; both must read the generated value at every point and stale the affected results. Simpler alternative if nets are not needed in S3: refuse NET_INSTANCE bindings with a clear error and an OI, and still do (1) | — | NEW |
| PR-S3ENV-002 | MINOR | `generation.py::_locks` | After a milestone, any regeneration of an envelope whose spec binds a definition with a locked value is refused, even when no generated value of that binding changes: a regeneration without a body (the stored spec) and adding an unrelated generator both fail. N-14 / PR-S2ST-015 refuses a *new* value next to a locked one, not an unchanged one | Probe: `NOOP-AFTER-MILESTONE 409 LOCK_STAGE_PASSED`; `UNRELATED-AFTER-MILESTONE 409 LOCK_STAGE_PASSED` (ambient sweep added, p_out corners unchanged) | Refuse only (binding, point) values that the regeneration adds or changes (new points that carry the locked binding, or a changed coordinate value at a kept point); let unchanged values through. Add a test for the no-op and the unrelated-generator cases | — | NEW |
| PR-S3ENV-003 | MINOR | `envelope_generators.normalise` (`b["definition"].split("@", 1)[0]`) | A binding written `key@version` loses its version silently; the definition is then resolved as pinned or newest. Entered values honour `key@version` (`_definition`). A requested version should never be dropped without a word | Code line; not covered by any test | Either honour the version (pass it to `svc._definition`) or refuse it with `REQ_SCHEMA_INVALID` naming `generation.ranges.<var>.binds.definition` | — | NEW |
| PR-S3ENV-004 | MINOR | `api/routes/parameters.py::generate_envelope`; `normalise` | DR-071 item 8 says "body = specification, none = regenerate the stored one". An empty object `{}` (or any spec without generators) is a valid specification with zero points, so it deletes every generated point with 200. A client that sends `{}` meaning "regenerate" wipes the envelope | Probe: `EMPTY-BODY 200 30 0` (30 removed, 0 left) | Refuse a specification without generators (`REQ_SCHEMA_INVALID`, field `generation.generators`, "at least one generator; send no body to regenerate"), or require an explicit `"generators": []` and say so in the OpenAPI description; test it | — | NEW |
| PR-S3ENV-005 | MINOR | `tests/db/test_s3env_api.py`, `tests/parameters/test_envelope_generators.py` | Seven planted defects with real effect survive the task's tests (§5): key precision (M01), the conflict check ignoring the element (M04), the two UNKNOWN corners of one variable getting one key (M06), corner exclusions on a degenerate range (M07), bound definitions not pinned in lockfile A (M08), verification ignoring stored points the spec no longer gives (M13), `last_regeneration` not updated when points are only removed (M18). The RESULT's mutation table (15/15 killed) is accurate for its own mutations, but the claim "every mechanism fails its test when removed" (§4 item 3) does not hold for these | §5 table | Add one test per survivor: two values differing in the 7th digit stay two points; a PF value at a second AC port at a generated point is accepted; a range with both bounds UNKNOWN gives two corners; an exclusion `{"x": "hi"}` on a lo = hi range removes the point; the bound definition's package is in lockfile A after generate (before any run); an extra generated context inserted into a frozen revision is a `GENERATED_POINTS` finding; a remove-only regeneration records its reasons | — | NEW |
| PR-S3ENV-006 | MINOR | `register_data.py` OI-134 | The example in OI-134 (a) ("the DC link's DC_2W next to a generated value at the inverter's DC_IN") is not a duplicate under E.9, which says "Two ports on the same nets … may both carry `port.dc_bus.v_dc`. Their consistency is an equality constraint, not a duplicate". On substance: no shipped INPUT definition shares a quantity identity with a definition of another bindable type (the only shared identity, `dc_bus.v_dc`, is DERIVED on both sides), and an UNKNOWN generated coordinate makes the results UNKNOWN_INPUT and the assessment INCOMPLETE, so P5 is partly covered. I judge OI-134 **not a MAJOR gap for this task**, provided it stays open with its S3-exit gate | E.9 text; quantity-identity sweep of `packages/**` | Correct the example (a net-bound and a port-bound INPUT of the same quantity identity at an overlapping location); keep the gate; when it is applied, run the E.9 check for each (bound definition, bindable, generated point) at generate time | — | NEW |
| PR-S3ENV-007 | MINOR | `GET /revisions/{id}/envelopes` (`list_envelopes`) | Plain unbounded list: every envelope with every generated point and its full record (up to 1,000 points each), while the comparable `GET /revisions/{id}/contexts` is paged (`limit`, items). The other plain lists in the API (milestones, replays) are small. M_data asks for bounded reads | Route and model | Either page it (`limit` / cursor, as `contexts`), or return each envelope's specification and point count only and leave the points to `GET /envelopes/{id}` (paged if needed); record the form under RC-131 | — | NEW |
| PR-S3ENV-008 | OBSERVATION | `revision_port.generation_findings` | The check requires `normalise(stored_spec) == stored_spec`. A later generator version that adds a defaulted field to the normal form would quarantine every frozen design with generated points even when every point reproduces, which E-10 option (a) says is not a failure by itself. Fine for 1.0.0 | Code; probe `OTHER-VERSION verify True []`, `REPLAY 201 REPRODUCED` with `GENERATOR_VERSION` patched to 9.9.9; probe with a changed key function: `content_hash_ok False`, `GENERATED_POINTS … not stored` | When the normal form changes, compare the regenerated points (keys, variables, records) and the version against the spec as stored, not the re-normalised equality; note it in DR-071 item 6 | — | NEW |
| PR-S3ENV-009 | OBSERVATION | `envelope_generators._canon` / `point_key` | Keys are unit-independent except exactly at the 12-significant-digit rounding boundary: `0.1234567890125` kV and the same value in V round to `…013` and `…012`, so they get different keys. 20,000 random values (kV vs V) and 20,000 (°C vs K) gave no mismatch; `0.1 + 0.2` and `0.3` give one key; `-0.0` and `0` give one key | `keys_probe.py` output: `canon 0.1234567890125 … 0.123456789013 0.123456789012`; `kV vs V mismatches 0 of 20000`; `degC vs K mismatches 0` | No code change; say "independent of the unit up to the 12-digit rounding" in DR-071 item 2 (the effect is a new point, never a wrong value) | — | NEW |

## 3. Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1 Generators | MET | CORNERS (2^n minus exclusions), SWEEP (steps and values), NAMED; each point records generator, kind, envelope version, generator version, coordinates (test and own probes) |
| 2 Stable keys | MET | Same spec → same keys and `changed: false`; order and unit independent (subject to PR-S3ENV-009); a new range or generator renames nothing; a moved bound gives new keys only for the moved points (`moved {…572AB…: 2.0, …FAC2…: 1.0} → {…572AB…: 2.0, …9A7D…: 1.5}`); a NAMED point named like a corner key is refused (`RESOURCE_EXISTS`); reasons recorded (remove-only case untested, PR-S3ENV-005) |
| 3 Limit | MET | 1050 > 1000, 25 > 20, 10⁹ before exclusions refused, nothing written; exactly 20 accepted |
| 4 UNKNOWN bounds | MET | A corner at an UNKNOWN bound is UNKNOWN_INPUT although DESIGN_WIDE has 100 kW; sweep over an UNKNOWN bound refused. But see PR-S3ENV-001: for a net bound by an alias path, a *known* generated value is replaced by the DESIGN_WIDE value |
| 5 Validation | MET | 14 cases plus validity range; `@version` dropped silently (PR-S3ENV-003) |
| 6 Runs, D.14.1 | MET | Re-derived independently (§1) |
| 7 Governing context | MET | Generated point named, tie broken by canonical key, deciding branch recorded |
| 8 Regeneration and staleness | MET for port and object bindings | Removed points "no longer computed" with an equal DESIGN_WIDE value; kept points current; envelope rule stale on removal and on add-only (own probe: `RULE-STALE True … now also reads … in ENV-S3/MID`); unbinding a coordinate stales the two outputs (own probe). Not met for alias / merged nets (PR-S3ENV-001: the value read never changes, so nothing goes stale) |
| 9 Entered values protected | MET | Both refusals; the element part of the conflict check is untested (PR-S3ENV-005) |
| 10 Frozen designs | MET | FROZEN and IN_REVIEW refused (with and without a body); frozen-content trigger covers both new columns (own probe: `REVISION_FROZEN` on direct UPDATE as `peep_wp3`); child draft copies spec and points and can regenerate (own probe: `CHILD-REGEN 3 3 3`, parent unchanged 6); replay REPRODUCED; tampering with points, records, spec, version, `last_regeneration` and a deleted context all caught (content hash and/or `GENERATED_POINTS`); another generator version alone is not a finding |
| 11 Earlier designs | MET | 210 earlier-design tests pass; a design frozen on a 0020 database verifies and replays identically after 0023 |
| 12 HTTP | MET | Another tenant gets 404 on all three routes and sees no rows as `peep_wp3` (`OTHER-TENANT 0 0`); stale If-Match → 409 `REVISION_CONFLICT`; ETag changes; OpenAPI equal; ruff clean |
| 13 Report | MET (report); review: this file | |

## 4. Validation-claims check

The test counts and named tests in RESULT_r1 exist and pass as stated (checked for the new and changed files). The mutation table is true for its 15 mutations. Two claims are too strong: §4 item 3 "Every mechanism fails its test when removed" (PR-S3ENV-005), and DR-071 item 2 "independent of … the unit" (PR-S3ENV-009, rounding edge only). The checklist line "Packet row 7 … stable context keys … runs over the generated set: MET" holds except for PR-S3ENV-001.

## 5. Mutation campaign (each defect alone; `test_s3env_api.py` + `test_envelope_generators.py`)

| # | Planted defect | Result |
|---|---|---|
| M01 | key canonicalisation to 6 instead of 12 significant digits | **SURVIVED** |
| M02 | key hash without the generator key | SURVIVED — equivalent (the key prefix still carries the generator key) |
| M03 | range bounds no longer checked against the definition's validity (points only) | SURVIVED — near-equivalent (a bound is a run value only where a point lies on it) |
| M04 | entered-value conflict compares the definition key only, not the element | **SURVIVED** (would refuse a legitimate value at another element) |
| M05 | DRAFT / If-Match check removed from generate | killed (`…tenant_scoped_checks_if_match…`) |
| M06 | UNKNOWN corner key without its bound position (`UNKNOWN@lo`/`@hi` → `UNKNOWN`) | **SURVIVED** |
| M07 | corner exclusion ignores degenerate (lo = hi) ranges | **SURVIVED** |
| M08 | bound definitions not pinned in lockfile section A | **SURVIVED** |
| M09 | key-collision check with hand-made contexts removed | SURVIVED — backed by `UNIQUE (design_revision_id, key)`; low risk |
| M10 | SWEEP explicit values outside the envelope range accepted | killed (`test_refusals[value-outside-range]`) |
| M11 | kept points' rows not updated on regeneration | killed (`…binding_a_kept_coordinate…`) |
| M12 | verification ignores a stored version that is not the spec hash | killed (`…quarantines_the_replay[specification]`) |
| M13 | verification ignores stored points the spec no longer gives | **SURVIVED** (content hash still catches a tampered frozen design) |
| M14 | DERIVED definitions accepted as bindings | killed (`[derived-definition]`) |
| M15 | lock-stage check skipped | killed (`…milestone…`) |
| M16 | generated values passed to the run without their unit | killed (`…sweep_of_30…`) |
| M17 | NAMED point range check removed | killed (`…sweep_over_a_range_with_an_unknown_bound…`) |
| M18 | `last_regeneration` not updated when points are only removed | **SURVIVED** |

## 6. Fit with the architecture

- **E-04 / RC-130** (range binds a design parameter vs. variables as parameters of bindable type `context`, E.5): a real conflict with the E.5 text, correctly recorded as a CONFLICT row and an owner question; the bridge works for ports and objects. PR-S3ENV-001 is a defect of the bridge, not of the choice.
- **E-08 / OI-132** (hand-made points' variables not read): consistent with "earlier designs unchanged"; the hand-made point in the D.14.1 test keeps its entered PF. Acceptable as an owner question.
- **OI-134**: not a MAJOR gap for this task (PR-S3ENV-006).
- **E.9 precedence**: a NAMED point or a generator that does not give a bound variable falls back to the DESIGN_WIDE value or UNKNOWN (own probe: `NAMED-OMIT … ('UNKNOWN_INPUT', None)` with no DESIGN_WIDE PF). That is E.9 precedence, not a default.
- **Range adoption (S2-ST)**: generated values pass through `_ranged` at generation and are read from the point layer by `runs._range_errors`, so a range adopted later is reported for generated values as for entered ones. Requirements allocated onto a generator-bound input replace the generated values with a finding (the finding text says "entered value"; cosmetic).
- **Module ownership**: WP3 writes its tables; WP5 reads through `generated_bindings`; WP2 through `generation_findings`. Respected.

## 7. Merge risk with S3-LOSS / S3-THERM / S3-MAG

Trial merges were done in scratch worktrees and aborted; nothing was pushed.

| Merge | Text conflicts | Semantic check |
|---|---|---|
| S3-LOSS 59a1f7a ← S3-ENV | `PEEP_Registers.xlsx` (binary), `registers/csv/ADR.csv`, `Open_issues.csv`, `Reconciliation.csv`, `register_data.py`, `T_governance.md`, `Y_appendix_A.md`. `runs.py`, `test_s2st_api.py` merged automatically | All register conflicts are appends at the same place: resolve `register_data.py` by keeping both sets of rows, then regenerate the CSVs, the two generated Markdown files and the xlsx with the register tool (do not hand-merge them). No ID clash: LOSS DR-068, RC-098…100, OI-084…087; THERM DR-069, RC-101, RC-120, OI-088, OI-089, OI-110; MAG DR-070, RC-106…108, OI-097…101; ENV DR-071, RC-130/131, OI-130…134. `gather_inputs`: the ENV block sits before S3-COMP read-through and the S3-LOSS curve binding; `_Inputs` gains `curves` (LOSS) and nothing from ENV; the input document is unchanged by ENV, so no hash interaction |
| S3-THERM 079f8ed (contains S3-LOSS) ← S3-ENV | Same seven register files | Error catalogue merges cleanly (THERM adds `SOLVER_DIVERGED`, ENV adds four codes; no duplicate). No migration in LOSS or THERM; ENV's 0023 (down_revision 0020) stays the single head. Topology: THERM ships `topo.inverters@2.11.0`; ENV tests use `INV14` from `test_s3plan_api.py` and pass on the merged tree (`299 passed`) |
| S3-MAG e25d0fe ← S3-ENV | Same seven register files | MAG branches from 33636a5 (before S3-COMP round 2 and S3-IMP); it has no migration of its own; it must be rebased onto the S3-IMP line first, after which the same register resolution applies |

Remaining risk, not verifiable here: S3-THERM's solver groups iterate per operating point; with up to 1,000 generated points per envelope the run time of a coupled loss/thermal run is not measured (OI-133 already names the B-02 benchmark).

## 8. Items the reviewer could not verify

- The effect of PR-S3ENV-001 on a computed **result**: no shipped method or rule reads an INPUT net quantity, so the evidence stops at the run's input layer (what every method reads), not at an output value.
- Run time with 1,000 generated points and the full S3 chain (OI-133).
- The full suite (2,711 passed, 267 skipped) was not rerun, by instruction; only the new and changed files and the earlier-design files above.
- Concurrency of two simultaneous generate calls on one envelope (serialised in principle by `claim_edit` on the revision row; not exercised).

## 9. Decisions the reviewer believes need the owner

1. **E-01…E-10** as listed in `DECISIONS.md` (all PROPOSED); in particular E-04 (RC-130 conflict with E.5), E-07 (refuse vs. delete with the point), E-10 (replay rule).
2. **Net bindings in S3** (PR-S3ENV-001): resolve to the canonical net path (recommended), or refuse NET_INSTANCE bindings until a method reads a net quantity.
3. **Empty specification** (PR-S3ENV-004): is "no generators" a way to clear an envelope, or an error?
4. **Locks after a milestone** (PR-S3ENV-002): may an envelope be regenerated after a milestone when the locked bindings' values do not change?
5. **OI-134** stays at the S3-exit gate (PR-S3ENV-006).

## 10. Outcome

**REWORK_REQUIRED** — because of PR-S3ENV-001 (MAJOR). The MINOR findings and observations can be fixed in the same round; none of them alone would block acceptance.
