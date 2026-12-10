# Review — S3-COMP — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Claude Opus 5.5), no part in the authoring; task review per DR-061; 2026-12-09 |
| Reviewed branch / commit | `task/S3-COMP` at `c17a6e2` (task diff `0c9d556..c17a6e2`) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-COMP/TASK_PACKET.md`, `RESULT_r1.md`, `DECISIONS.md`; `docs/adr/DR-066.md`; `tasks/S3-entry/S3_PLAN_AND_PACKET.md` row 3; Rev 3.0 `H_components_bom.md` H.2–H.6, `D_methods_framework.md` D.8 and D.14.2, `F_topology.md` TC-03, `B_concepts.md` B.8 / step 6 (line 164), `E_parameters.md` E.4, `C_architecture.md` MOD-05 / MOD-07, `N_contracts.md` I-10, `T_governance.md` OD-08 / OI-063 / OI-070 / OI-076…079 and DR-066, `Y_appendix_A.md` RC-093…095; `migrations/sql/0016_s3_components.sql`, `migrations/versions/0016_s3_components.py`; `src/peep/components/{service,curves,vocabulary,ports,fixtures}.py`; `src/peep/design_model/{assignments,revision_port}.py`; `src/peep/analysis/{read_through,rule_instances,runs,planner,revision_port}.py` (diff), `evaluator/values.py`, `methods/catalogue.py` (diff); `src/peep/revision/{lockfile,service,content,ports}.py` (diff); `src/peep/parameters/{definitions,revision_port}.py` (diff); `src/peep/api/routes/components.py`, `src/peep/api/models_components.py`, `src/peep/api/deps.py` (If-Match); `contracts/schemas/domain/{lockfile,method_package,parameter_package}.schema.json` and `contracts/errors/error_codes.json` (diff); `packages/components/fixture_devices.json`; `packages/fixtures/params.core@1.4.0.json` (against 1.3.0), `topo.inverters@2.6.0.json` (TC-03); `worksheets/run_worksheets.py`, `worksheets/peep_methods.py` (G-07…G-10 FIXTURE models); `docs/architecture/registers/register_data.py` (diff); `tests/db/test_s3comp_api.py`, `tests/analysis/test_s3comp_curves.py` |
| Outcome | **REWORK_REQUIRED** (three MAJOR findings: PR-S3COMP-001, -002, -003) |

## Summary in plain words

Most of the work holds up when probed through the real HTTP API and PostgreSQL. Tenant isolation is tight on all 24 new
routes, locked component data cannot be changed by the app login, curves interpolate exactly and refuse to
extrapolate, the TC-03 numbers are right, migration 0016 applies on a database with 0014 data, and revisions frozen by
the old code still replay with the same hashes.

Three things must be fixed before acceptance:

1. **FIXTURE data can be approved for design** through the FIXTURE loader, if a manufacturer called `FIXTURE-MFR`
   already exists without the FIXTURE flag (PR-S3COMP-001).
2. **The read-through quietly picks one value when a part has several** (for example ESR at two frequencies, or a
   typical and a maximum value). It picks by a fixed designator order and then by the text order of the conditions,
   and says nothing (PR-S3COMP-002).
3. **Deleting a pinned component revision does not quarantine the design.** Replay then answers 404 and records no
   security event, where every other tamper case gives an integrity failure (PR-S3COMP-003).

Of 19 planted defects, the task's tests missed 7 (PR-S3COMP-004).

## Validation runs (quoted)

All runs used `PEEP_TEST_DSN="host=/tmp/pg5554 port=5554 user=postgres dbname=postgres"`, `PEEP_REQUIRE_DB=1`. The full
suite was not rerun (instruction); the author reports 2,558 passed / 267 skipped.

**R1. New and changed test files at `c17a6e2`** (`tests/db/test_s3comp_api.py tests/analysis/test_s3comp_curves.py
tests/api/test_api_contract.py tests/contracts/test_shipped_packages.py`):

```
258 passed in 31.54s
```

**R2. Lint and OpenAPI drift** (CI scope is `ruff check src tests migrations tools` plus `spikes`):

```
$ ruff check src tests migrations tools spikes
All checks passed!
$ PYTHONPATH=src python3 -m peep.api.openapi --check
openapi: up to date
```

`tests/api/test_api_contract.py::test_openapi_file_equals_the_served_schema` passed in R1.

**R3. Migration 0016 on a database holding 0014 data, and replay of revisions frozen by the old code.** A database
was created and filled by the **base** code (`0c9d556`, head 0014): one S2-REL frozen revision with a run and one
S3-PLAN frozen chain revision, each replayed (REPRODUCED). Then the **new** tree ran `alembic upgrade head` on it and
verified and replayed both through `RevisionServiceImpl`:

```
alembic 0016
ci origins [('ALLOCATION', 1)]
96984547 verify True True True True True True | replay REPRODUCED | same run hashes: True
d9ec9d05 verify True True True True True True | replay REPRODUCED | same run hashes: True
```

(verify columns: lockfile, package, structure, content, method, component hashes.) Existing `wp5.constraint_instance`
rows keep origin ALLOCATION. The upgrade is sound and old runs replay unchanged.

**R4. Tenant isolation, all 24 new routes.** Tenant B called every route against tenant A's ids, and assigned A's
component revision on B's own design revision:

```
ISOLATION {'list_mfr': 200, 'list_comp': 200, 'find': 404, 'get_comp': 404, 'ordering': 404, 'datasheet': 404,
'create_rev': 404, 'get_rev': 404, 'add_fact': 404, 'del_fact': 404, 'add_curve': 422, 'del_curve': 404, 'lock': 404,
'review': 404, 'approve': 404, 'evaluate': 404, 'list_assign': 404, 'put_assign': 404, 'del_assign': 404,
'list_ri': 404, 'post_ri': 404, 'del_ri': 404, 'cross_assign': 404}
```

The two lists are 200 with empty items. `add_curve` is 422 because the body is validated before the lookup; nothing is
written. A's data was unchanged afterwards. **No leak.**

**R5. Direct SQL as the app login (`peep_app`).**

```
SQL {'app_login_plain_select': 'InsufficientPrivilege', 'wp6_no_tenant': 0, 'verified_by_sql': 'ALLOWED',
'approve_by_sql': 'ALLOWED', 'other_tenant_insert': 'InsufficientPrivilege', 'peep_wp4a_select_comp':
'InsufficientPrivilege', 'peep_wp5_select_comp': 'InsufficientPrivilege', 'peep_wp2_select_comp':
'InsufficientPrivilege', 'truncate': 'InsufficientPrivilege'}
```

Forced RLS, module ownership of `comp.*` and the truncate guard hold. The author's test also shows that `UPDATE
comp.spec_fact` is refused (no grant) and that DELETE of a locked fact and a change of a locked hash are refused by
trigger. Two gaps: as `peep_wp6`, the app login can insert a VERIFIED_FROM_DATASHEET review with a made-up actor id
and `actor_kind = 'USER'`, and can set APPROVED_FOR_DESIGN by UPDATE without any verified review (PR-S3COMP-006).

**R6. FIXTURE approval through the loader.** `POST /component-manufacturers {"key":"FIXTURE-MFR","fixture":false}`,
then `peep.components.fixtures.load(...)`, then verify every fact of `FIX-IGBTMOD-650-300` and approve:

```
FIXTURE FLAG False
APPROVE FIXTURE DEVICE 200 APPROVED_FOR_DESIGN
```

(PR-S3COMP-001.)

**R7. Replay after tampering a frozen revision** (superuser with triggers disabled, as the S2-ST tests do). Each case
started from its own frozen revision with six IGBT assignments, one with multiplicity 2, and a REPRODUCED replay:

| Tamper | Replay result | SECURITY audit events | Verdict |
|---|---|---|---|
| curve document changed (`extrapolation` → LINEAR) | 409 LOCKFILE_INTEGRITY_FAILURE, "section D …: content no longer gives the pinned content hash" | 1 | detected |
| assignment multiplicity changed (`wp4a.component_assignment`) | 409, "content_hash differs from a recomputation" | 1 | detected |
| D pin multiplicity changed | 409, lockfile hash + content hash | 1 | detected |
| D pin deleted | 409, lockfile hash + content hash | 1 | detected |
| fact deleted and re-created with another value | 409, section D content hash | 1 | detected |
| facts re-created with new ids, same content | 201 REPRODUCED | 0 | correct (content unchanged) |
| extra fact inserted | 409, section D content hash | 1 | detected |
| `fixture` flag of the revision cleared | 409, section D content hash | 1 | detected |
| review record added (status only) | 201 REPRODUCED | 0 | by design: status is outside the hash (OBSERVATION PR-S3COMP-016) |
| **component revision row deleted** | **404 RESOURCE_NOT_FOUND** | **0** | **not quarantined** (PR-S3COMP-003) |

**R8. D.8 curves, re-derived by hand.**

| Probe | Expected by hand | Got |
|---|---|---|
| 1 axis, I_C [0,100,200] A → E_sw [0,10,30] mJ, at 150 A | 10 + 0.5·(30 − 10) = 20 mJ | 0.02 J OK |
| same, 250 A and −1 A | OUT_OF_MODEL_RANGE, no value | value None, status OUT_OF_MODEL_RANGE, note names FORBIDDEN |
| same with declared LINEAR, 250 A | 30 + 0.5·20 = 40 mJ, flagged | 0.04 J, OUT_OF_MODEL_RANGE, "LINEAR by declaration" |
| LOG f axis [100,1000,10000] Hz → ESR [60,40,30] mΩ, at √(100·1000) = 316.23 Hz | midpoint in ln f: 50 mΩ | 0.0500000000005 Ω OK |
| author's API test: E_sw(207.1 A, 130 °C) bilinear on the worksheet model | 0.060·207.1/300·1.015 = 0.042037 J | matches to 1e-12 (R1) |
| CLAMP at 450 A (grid to 400 A, 125 °C) | edge value 0.060·400/300 = 0.080 J, flagged | 0.080 J, flagged (R1) |

Refused at entry: duplicate axis point, axis or value unit of the wrong dimension, axis without unit, SPLINE, unknown
policy, missing digitisation, missing source, unsorted axis, untyped axis name; NaN and Infinity in raw JSON (422).
Point with a unit of the wrong dimension: 422 UNIT_DIMENSION_MISMATCH. Accepted without check: a non-numeric
`digitisation.uncertainty` ("big"), and extra point coordinates for axes the curve does not have (PR-S3COMP-011).

**R9. Read-through with several facts of one key** (FIXTURE test part, multiplicity 1): ESR 30 mΩ TYP @ f = 10 kHz,
60 mΩ TYP @ f = 100 Hz, 45 mΩ MAX @ f = 10 kHz:

```
AMBIGUOUS ESR READ {'qty': {'unit': 'ohm', 'value': 0.06}} {..., 'designator': None, 'fact': 'esr', ...}
FINDINGS []
```

(PR-S3COMP-002.)

**R10. Writes on frozen revisions and If-Match.** Rule-instance POST and DELETE on a frozen revision: 409
REVISION_FROZEN (both); assignments: covered by the author's test. A stale `If-Match: "comp-99"` on delete-fact,
lock, review and approve: 409 COMPONENT_REVISION_CONFLICT; a revision ETag on a component route: 422. If-Match is
optional, as N-115 is for revision edits.

**R11. Entry edge cases.** Missing or empty unit on a dimensioned key, a unit on a dimensionless key, a condition
without unit, page 0, missing source and unknown designator are all refused. A value of `1e308` in kV overflows to
infinity after conversion and reaches the database CHECK: unmapped `CheckViolation` (500 in service)
(PR-S3COMP-005). A string `"1"` and `true` are accepted as 1.0 (pydantic coercion), and a negative R_th,jc is accepted
(OBSERVATION PR-S3COMP-013).

**R12. Planted defects** (scratch copy, one at a time; the two S3-COMP test files run each time; source restored
afterwards, confirmed by `diff -r`):

| ID | Planted defect | Result | Failing test |
|---|---|---|---|
| M01 | LOG axis interpolated in x | caught | `test_log_axis_interpolates_in_log_coordinates` |
| M02 | duplicate axis points accepted (`<` instead of `<=`) | **missed** | — |
| M03 | CLAMP extrapolates linearly | caught | API curve test |
| M04 | point below the grid not out of range | caught | `test_outside_the_grid_is_out_of_model_range_without_a_value[point1]` |
| M05 | CHARACTERIZED without evidence | caught | lifecycle test |
| M06 | approve without verified facts | caught | lifecycle test |
| M07 | component If-Match ignored | caught | immutability/ETag test |
| M08 | no lock trigger on `comp.curve` (migration) | **missed** | — |
| M09 | SUM ignored | caught | read-through test |
| M10 | section D reports multiplicity 1 | caught | assignment test |
| M12 | curves left out of the content hash | **missed** | — |
| M13 | P1 ignores a differing D multiplicity | caught | section D test |
| M14 | OPEN component revision assignable | caught | assignment test |
| M15 | switch role accepts a DIODE | **missed** | — |
| M16 | rule-instance If-Match ignored | **missed** | — |
| M17 | unassign leaves the D pin | **missed** | — |
| M18 | a SERVICE actor may review | **missed** | — |
| M19 | service approves FIXTURE (database CHECK left) | caught | lifecycle test |
| M20 | missing fact left UNKNOWN instead of MISSING_COMPONENT_DATA | caught | read-through test |

12 of 19 caught. M12 matters most: the probes in R7 show that the code covers curves, but no test would notice if
that coverage were removed.

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3COMP-001 | MAJOR | `src/peep/components/fixtures.py` `load()`; `service.create_component` (fixture taken from the manufacturer row) | FIXTURE device data can be APPROVED_FOR_DESIGN. `load()` keeps an existing manufacturer `FIXTURE-MFR` whatever its `fixture` flag. The components, datasheets and revisions then inherit `fixture = false`, and every guard (service, database CHECK, content hash) treats the FIXTURE values as real data. This breaks AC3 ("never for FIXTURE data") and CLAUDE.md. | R6: `FIXTURE FLAG False`, `APPROVE FIXTURE DEVICE 200 APPROVED_FOR_DESIGN` | In `load()`, refuse when the existing manufacturer with the file's key has `fixture = false` (STATUS_NOT_PERMITTED). After loading, assert that every created revision has `fixture = true`. Add a DB test: create `FIXTURE-MFR` with `fixture:false` through the API, then `fixtures.load` → refused, and nothing approvable. Apply the same check in the test helper `load_api`. | — | NEW |
| PR-S3COMP-002 | MAJOR | `src/peep/components/ports.py` `fact_value`; `packages/fixtures/params.core@1.4.0.json` (13 read-through definitions, none with `designator` or `conditions`) | The read-through picks one value silently when a part has several facts of the key. With no designator it takes the first of NOM, TYP, MAX, MIN. Among several condition sets it takes the one with the fewest conditions, then the smallest Python `repr` text: T_j = 125 °C sorts before 25 °C, and 100 Hz before 10 kHz. No finding is written. For a real datasheet this reads TYP R_th,jc where MAX exists (not conservative), or ESR at an arbitrary frequency, with provenance DATASHEET. This conflicts with "UNKNOWN is never defaulted", with H.2 (typed conditions exist so the selection is deterministic and stated), and with AC9 ("binds … the fact value"). The tie-break rule is not recorded in DR-066 or `DECISIONS.md`. | R9: ESR 30 mΩ TYP @10 kHz, 60 mΩ TYP @100 Hz, 45 mΩ MAX @10 kHz → bound 0.06 Ω, `designator: None`, findings `[]` | (1) In `fact_value`, return "ambiguous" when more than one fact matches after the definition's designator and conditions are applied. `read_through._value` then binds MISSING_COMPONENT_DATA with a finding that lists the candidates. Never choose by text order. (2) In `params.core` 1.4.0, declare the designator wherever more than one can exist: `v_block_rated` MAX, `t_j_max` MAX, `r_th_jc` MAX, `i_nom` NOM. For ESR and ripple current, declare conditions or ask the owner (Q1). (3) Record the selection rule in DR-066 item 8. (4) Tests: two designators → the declared one is read; two condition sets without declared conditions → MISSING_COMPONENT_DATA with a finding. | — | NEW |
| PR-S3COMP-003 | MAJOR | `src/peep/revision/lockfile.py` `section_d`; `revision/service.py` `_section_d_findings`, `_unapproved_components`, `replay` (re-raises codes other than LOCKFILE_INTEGRITY_FAILURE / STRUCTURE_HASH_MISMATCH) | Deleting a pinned component revision does not quarantine. `section_d` calls `comp_port.pinnable`, which raises RESOURCE_NOT_FOUND. `verify_lockfile` and `replay` then fail with 404: no INTEGRITY_FAILURE report, no quarantine, no SECURITY audit event. The task requires deletion to give quarantine and a security event, as the S2-ST cases do. | R7 last row: `(404, 'RESOURCE_NOT_FOUND', 0, None)` after `DELETE FROM comp.component_revision` (superuser, replica mode) | Make a pinned revision that is no longer readable an integrity mismatch. `_section_d_findings` adds "section D <path>: pinned component revision <id> no longer exists (content …)". `section_d` must not raise while verifying: either build D from the stored pin with a marker, or catch in `verify_lockfile` and raise LOCKFILE_INTEGRITY_FAILURE, which `replay` already quarantines. Add the case to the replay tamper test: REPLAY → 409, outcome INTEGRITY_FAILURE, one `SECURITY:LOCKFILE_INTEGRITY_FAILURE` event. | — | NEW |
| PR-S3COMP-004 | MINOR | `tests/db/test_s3comp_api.py`, `tests/analysis/test_s3comp_curves.py` | Planted defects the tests miss: M02 duplicate axis points; M08 the `comp.curve` lock trigger; M12 curves outside the content hash (the replay test tampers a fact only); M15 role table accepts a wrong type for a switch; M16 rule-instance If-Match; M17 unassign leaves the D pin (a later freeze would be blocked); M18 a SERVICE actor may review. | R12 | Add one negative test each: an axis `[0,100,100]` refused; a `comp.curve` DELETE on a locked revision as `peep_wp6` refused by trigger; replay after a curve tamper → INTEGRITY_FAILURE (R7 first row); assigning a DIODE to a CONTROLLED_SWITCH → COMPONENT_ROLE_MISMATCH; stale If-Match on POST/DELETE rule-instances → 409; after unassign, `GET /lockfile` D lacks the path and a freeze passes P1; `review()` with a SERVICE actor → STATUS_NOT_PERMITTED. | — | NEW |
| PR-S3COMP-005 | MINOR | `src/peep/components/service.py` `add_fact`; `curves.typed_quantity`, `normalise` | Finiteness is checked before unit conversion, not after. 1e308 kV becomes infinity and reaches the database CHECK as an unmapped `CheckViolation` (500), not 422. The same applies to conditions, curve axes and curve values. | R11: `psycopg.errors.CheckViolation: … "spec_fact_value_check"` | Check `math.isfinite` on every converted magnitude (fact value, condition, axis point, curve value) and refuse with 422 REQ_SCHEMA_INVALID. Add a test. | — | NEW |
| PR-S3COMP-006 | MINOR | `migrations/sql/0016_s3_components.sql` (`comp.review` CHECK, `comp.component_revision`); DR-066 item 4; RC-095 | DR-066 and RC-095 say VERIFIED_FROM_DATASHEET is guarded by a "service and database check". The database checks only the self-declared `actor_kind` column. As `peep_wp6` the app login can insert a VERIFIED record for any actor id with `actor_kind = 'USER'`. It can also set APPROVED_FOR_DESIGN by UPDATE with no verified review: the database does not check H.3's "all facts verified". | R5: `verified_by_sql: ALLOWED`, `approve_by_sql: ALLOWED` | Either reword DR-066 item 4 / RC-095 ("the database refuses a VERIFIED record whose actor kind is not USER; the human and completeness checks are in the service"), or add a trigger on `comp.component_revision` that allows `approval = 'APPROVED_FOR_DESIGN'` only when every fact and curve's latest review is VERIFIED_FROM_DATASHEET or CHARACTERIZED. | — | NEW |
| PR-S3COMP-007 | MINOR | `packages/components/fixture_devices.json`; `RESULT_r1.md` §4 | Some values are author choices but are not labelled so, and their origin is not given (AC11: "every value is labelled FIXTURE with its worksheet origin"). IGBT `i_nom` 300 A: the worksheet's switching-energy reference current reused as a rating. `t_j_max` 175 °C: in H.4 the 175 °C is the test temperature of the R_DS(on) example, not a T_j,max. `FIX-IGBTMOD-650-300` `i_nom` and `r_th_jc`, and the diode `i_nom`: only "FIXTURE". RESULT §4 lists t_j_max as author-chosen, the file does not. | dump of `fixture_devices.json` notes | Label these notes "FIXTURE, author-chosen: …" with the reason. For t_j_max, say it reuses the H.4 test temperature. The content hashes of these FIXTURE revisions change; nothing is frozen with them yet. | — | NEW |
| PR-S3COMP-008 | MINOR | `docs/architecture/registers/register_data.py` OI-063 | C-12 and RESULT say the k_v definition "closes the range part of OI-063". The OI-063 row is unchanged and still says "No derating.k_v definition is published yet". The definition shipped is `inv.vsi2l.stage.k_v_block`, not `derating.k_v`. | `grep OI-063 register_data.py` | Update the OI-063 row: name `inv.vsi2l.stage.k_v_block` (params.core 1.4.0, 0 < k_v ≤ 1), PROPOSED with C-12, and say what remains for `rules.derating`. Regenerate the CSV and XLSX. | — | NEW |
| PR-S3COMP-009 | MINOR | `src/peep/design_model/assignments.py` `assign` / `unassign`; `revision/lockfile.py` `pin_component` | Assigning a component also pins PARAMETER packages into lockfile section A, which can add a second params.core version. Unassign never unpins them. This side effect on section A is described in the module text only, not in DR-066 or `DECISIONS.md`. | code reading | Record it in DR-066 item 7 (section A gains the read-through definition packages; they stay after unassign), or unpin on unassign when no other pin needs them. | — | NEW |
| PR-S3COMP-010 | MINOR | `src/peep/analysis/planner.py` `resolve_bind`; `runs._bad_port` | `resolve_bind` now returns any bind it does not recognise unchanged, and `_bad_port` checks only `self:` binds. A method bind `parent` or `net:x`, which the method package schema allows, now becomes a literal path. The input is then silently UNKNOWN; before this change it crashed. No shipped method uses these binds yet. | diff of `planner.py`, `runs.py`; bind census of `packages/` | In `_bad_port`, refuse binds other than `self`, `self:PORT` and `self/CHILD` with a clear PATH_NOT_FOUND / binding finding until `parent` and `net:` are built. Add a test. | — | NEW |
| PR-S3COMP-011 | MINOR | `src/peep/components/curves.py` `normalise`, `evaluate` | D.8 asks for "digitisation method and uncertainty", but `uncertainty` is not validated ("big" is accepted). `evaluate` ignores point coordinates for axes the curve does not have, so a caller asking for T_j = 150 °C on a curve recorded at T_j = 125 °C gets a value with no flag. | R8 | Validate `uncertainty` as `{"rel": finite ≥ 0}` and/or `{"abs": …}`. Refuse unknown point names. If a point names a quantity that is one of the curve's conditions with another value, flag it or refuse it. | — | NEW |
| PR-S3COMP-012 | OBSERVATION | `params.core@1.4.0` `pos.switch.i_nom`, `pos.cap_bank.i_ripple_rated` (SUM) | Each aggregation rule is physically right for identical parts under perfect equal sharing: c adds, i_ripple adds, ESR is divided by n, voltage ratings and R_th,jc stay per device. The sources do not state these rules: OD-08 names only "multiplicity on assignment". They are recorded as C-06. Summing switch current ratings with no paralleling derating is optimistic, and H.6 puts such factors in `rules.derating`. | OD-08 row; H.6 | No change required. Suggest the C-06 card states that SUM assumes perfect sharing, and that any paralleling derating comes from `rules.derating` (Q2). | — | NEW |
| PR-S3COMP-013 | OBSERVATION | `src/peep/api/models_components.py` `FactIn.value`; `service.add_fact` | `"1"` and `true` are coerced to 1.0. No physical range check exists (R_th,jc = −0.1 K/W accepted). | R11 | Optional: `StrictFloat` for `value`; sign checks per vocabulary key. | — | NEW |
| PR-S3COMP-014 | OBSERVATION | `src/peep/analysis/rule_instances.py` `_rule` | WP5 reads `wp4a.topology_revision` directly. This follows the existing pattern in `runs.coverage`, but CLAUDE.md asks for ports. | code reading | Optional: a WP4A port function for the constraints of a topology revision, used by both. | — | NEW |
| PR-S3COMP-015 | OBSERVATION | `src/peep/analysis/read_through.py` | A new run on a DRAFT reads the live component rows and records the pinned content hash without comparing them. A tampered library row is caught at freeze P1 and at replay, not at run time. | code reading; R7 | Optional: compare `pinnable().content_hash` / recomputed hash with the pin and bind MISSING_COMPONENT_DATA or refuse the run on a mismatch. | — | NEW |
| PR-S3COMP-016 | OBSERVATION | `service.content_document` | Review status and approval are outside the content hash by design, so a forged review record does not change replay. Approval matters only for RELEASE, where P1 reads it live. | R7 "review record added" | None (consistent with RC-095). | — | NEW |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1 Identity, aliases, tenant isolation | MET | author test plus R4 (24 routes, cross-tenant assignment refused) and R5 |
| 2 Fact value, unit, designator, typed conditions, page | MET | R11; overflow edge is PR-S3COMP-005 |
| 3 H.3 lifecycle, human only, never FIXTURE | NOT_MET | FIXTURE device data approvable through the loader (PR-S3COMP-001); database-level claim overstated (PR-S3COMP-006) |
| 4 Immutability, insert-only reviews, hash fixed at lock | MET | author test, R5; curve trigger untested (PR-S3COMP-004 M08) |
| 5 D.8 curves | MET | R8 hand checks; minor validation gaps PR-S3COMP-011 |
| 6 Assignment rules, multiplicity, If-Match, frozen, copy | MET | author test; R10 |
| 7 Section D, P1, RELEASE approval, WORKING flags | MET | author test; schema-valid D |
| 8 Replay verifies D | PARTIAL | fact, curve, assignment, multiplicity, pin deletion and re-creation all detected (R7); deletion of the pinned revision gives 404 without quarantine (PR-S3COMP-003) |
| 9 Read-through | PARTIAL | 3 × 45 mΩ → 15 mΩ → 82.75² × 0.015 = 102.71 W confirmed; source DATASHEET with reference and content hash confirmed; UNKNOWN vs MISSING_COMPONENT_DATA confirmed; silent choice among several facts (PR-S3COMP-002) |
| 10 P-16 TC-03 on six switches | MET | formula equals F TC-03 (`V_block,rated·k_v ≥ max_E(V_dc,hi) + V_overshoot`, position, HARD); 1200·0.8 − (800 + 100) = 60 V; 650·0.8 − 900 = −380 V FAIL; unassigned UNKNOWN; coverage no longer lists TC-03. k_v (0 < k_v ≤ 1, no default), V_overshoot (≥ 0) and V_dc,hi are entered (C-12); 0.8 is H.5's "illustrative k_v", 800 V H.5's envelope, 100 V the test's own value. Nothing standard-derived invented |
| 11 FIXTURE devices | PARTIAL | facts and curves match the worksheet models (v0(125) = 0.70 V, r(125) = 3.08 mΩ, diode 0.75 V / 2.08 mΩ, E_sw,ref 60 mJ, E_rr,ref 18 mJ, tc values, R_th 0.09/0.15/0.03 K/W, cores A–C, Steinmetz 1.2/1.51/1.74); fictitious maker and `FIX-` numbers; some author choices not labelled (PR-S3COMP-007) |
| 12 pytest, ruff, OpenAPI, old runs replay | MET | R1, R2, R3 (full suite not rerun by instruction) |
| 13 Report and review | MET for the report; review: this record |

## Effect on existing behaviour

- **`runs.py` / `planner.py`.** The `runs.py` change is minimal: one read-through call, the `_bad_port` condition and
  three lines of coverage. Revisions without assignments get no new binding, and R3 shows unchanged hashes. The
  `planner.resolve_bind` fall-through is wider than needed (PR-S3COMP-010).
- **Contracts.** Lockfile D items became stricter (new required fields; `component_revision` changed from
  `package_version_ref` to `mfr:MPN#rev`). This is backward compatible in practice because every earlier lockfile has
  an empty D, and the change is recorded as RC-093. `read_through` is optional in PARAMETER packages, and the `child:`
  bind only adds to the pattern. The error codes are new entries only.
- **Content and lockfile hashes.** D, assignments and rule instances enter documents only when present (R3:
  verify all true on old revisions).

## Decisions and records

- C-01…C-14 and RC-093…095 are faithful, narrow readings and are honestly marked PROPOSED. C-04 adds "reviews only on
  LOCKED revisions", which is recorded in RC-095. C-12 invents no standard values.
- OD-08 (a) is built as recommended, except "optional expansion", which RESULT §3 states.
- Departures not recorded: the designator and condition tie-break of the read-through (PR-S3COMP-002), the section A
  side effect of assignments (PR-S3COMP-009), and the OI-063 status (PR-S3COMP-008). The database-check wording in
  DR-066 item 4 is overstated (PR-S3COMP-006).

## Validation-claims check

The RESULT claims test results, not physical validation, and the targeted runs reproduce them (R1, R2). Its mutation
check (§7, M1–M7) is consistent with mine. The claim "VERIFIED … service and database check" is overstated
(PR-S3COMP-006). The statement "every value is labelled FIXTURE with its worksheet origin" is not true for the values
in PR-S3COMP-007.

## Items the reviewer could not verify

- The full suite (2,558 passed / 267 skipped) was not rerun, by instruction. Only the new and changed files and the
  probes were run.
- An AI actor reaching VERIFIED_FROM_DATASHEET over HTTP could not be tried: the local API has one human user. The
  AI and SERVICE refusals were checked at the service and in the database CHECK only.
- Concurrency (a fact entered while another session locks the same revision) was checked by reading the code only.
  Both paths take `SELECT … FOR UPDATE` on the revision row, and the content trigger takes `FOR SHARE`. It was not
  exercised.
- Migration interplay with the reserved 0015 branch (OI-079) cannot be checked until that branch exists.

## Decisions the reviewer believes need the owner

- **Q1 (PR-S3COMP-002).** Which designator and conditions each read-through quantity reads: R_th,jc MAX? T_j,max MAX?
  ESR at which frequency and temperature? Or should any ambiguity always be MISSING_COMPONENT_DATA until a method
  states its conditions?
- **Q2 (PR-S3COMP-012).** Are summed current ratings of parallel devices acceptable with no paralleling derating until
  `rules.derating` exists?
- **Q3 (PR-S3COMP-006).** Should APPROVED_FOR_DESIGN also be enforced in the database, or is the service check enough
  given the app login's trust level?
- **Q4 (PR-S3COMP-001).** Should "FIXTURE" belong to the data source (the FIXTURE device file) rather than to a
  manufacturer row a user can create? The recommended minimum is the loader check.
- C-01…C-14 remain open for the owner's answers as listed in `DECISIONS.md`.
