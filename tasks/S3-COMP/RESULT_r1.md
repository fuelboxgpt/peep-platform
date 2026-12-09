# S3-COMP — result report, round 1

| Field | Value |
|---|---|
| Task | S3-COMP: component library, manual reviewed entry, curves, assignments with multiplicity, lockfile section D, read-through, TC-03 on six switches (P-16) |
| Packet | `tasks/S3-COMP/TASK_PACKET.md` revision 0.1, **PROPOSED** (not approved; built on the owner's instruction of 9 Dec to continue and collect all questions) |
| Branch / base | `task/S3-COMP` on `task/S3-PLAN` (0c9d556) |
| Author | Claude, 2026-12-09 |
| Status of this report | Claims of the author. Nothing here is approved. Every decision is PROPOSED (`DECISIONS.md` C-01…C-14, DR-066) |
| Test result | `PEEP_REQUIRE_DB=1 python3 -m pytest -q` (PostgreSQL 16) on the final tree: **2558 passed, 267 skipped, 0 failed** (base 0c9d556: 2479 passed, 267 skipped; the skips are the same). `ruff check src tests migrations tools spikes`: All checks passed. `python -m peep.api.openapi --check`: up to date |

## 1. What was built

| Area | Files |
|---|---|
| Migration 0016 (`comp` schema; `wp4a.component_assignment`; `wp2.lockfile_component_pin`; `wp5.constraint_instance.origin` / `rule_stage_path`) | `migrations/sql/0016_s3_components.sql`, `migrations/versions/0016_s3_components.py` (down_revision 0014; OI-079) |
| MOD-07 library service, vocabulary, curves, port, FIXTURE loader | `src/peep/components/{service,vocabulary,curves,ports,fixtures}.py` |
| MM-05.09 assignment service; WP4A port (`assignments`, `objects_with_role`, copy, serialise) | `src/peep/design_model/assignments.py`, `src/peep/design_model/revision_port.py` |
| Lockfile section D; copy; content hash; P1, RELEASE P1, P5 flag; verify and replay (`component_hashes_ok`) | `src/peep/revision/{lockfile,service,content,ports}.py` |
| Read-through into a run's bindings | `src/peep/analysis/read_through.py`; one call in `runs.gather_inputs` |
| OBJECT-scoped topology rule instances (P-16) | `src/peep/analysis/rule_instances.py`; `runs.coverage` counts them; `revision_port.plan_findings` (stale instances) |
| `child:<slot>` method bind (D.3.2) | `planner.method_bind` / `resolve_bind`, `runs._bad_port`, `methods/catalogue._BIND_KIND`, method package schema |
| MISSING_COMPONENT_DATA as a catalogued upstream status | `evaluator/values.STATUS_CODES`, `contracts/errors/error_codes.json` (+5 request codes) |
| Packages | `params.core@1.4.0` (13 read-through definitions + 3 TC-03 inputs), `topo.inverters@2.6.0` (TC-03, topology `inv.vsi2l/3w@1.5.0`), `packages/components/fixture_devices.json` |
| Contracts | `lockfile.schema.json` section D; `parameter_package.schema.json` `read_through`; `method_package.schema.json` `child:` bind; OpenAPI file regenerated (24 NEW routes) |
| API | `src/peep/api/routes/components.py`, `src/peep/api/models_components.py`; `VerificationOut.component_hashes_ok` |
| Tests | `tests/db/test_s3comp_api.py` (12, HTTP + PostgreSQL), `tests/analysis/test_s3comp_curves.py` (18) |
| Records | `docs/adr/DR-066.md`; register rows DR-066, RC-093…RC-095, OI-076…OI-079; OI-070 → BUILT (PROPOSED); OD-08 status note; `tasks/S3-COMP/DECISIONS.md` |

Changes to S3-PLAN code (kept small, for the parallel review merge): `runs.py` +3 lines in `gather_inputs`, 1 line in
`_bad_port`, 3 lines in `coverage`; `planner.py` `resolve_bind` / `method_bind` (child and element-path binds);
`revision_port.plan_findings` +2 lines. No plan-version change.

## 2. Acceptance criteria → proving tests

| # | Criterion (packet §2) | Status | Proving test |
|---|---|---|---|
| 1 | Identity per H.3; aliases; tenant isolation | MET | `test_s3comp_api.py::test_identity_aliases_datasheet_record_and_tenant_isolation` |
| 2 | Fact = value in canonical unit, designator, typed conditions, page; wrong dimension / untyped / free text refused | MET | `::test_a_fact_is_stored_in_its_canonical_unit_with_typed_conditions_and_its_source`; `test_s3comp_curves.py::test_vocabulary_conditions_and_mpn_normalisation` |
| 3 | H.3 lifecycle: REVIEW_REQUIRED on entry; VERIFIED by a human only, never automatic; CHARACTERIZED needs evidence; APPROVED only locked + verified + not FIXTURE | MET | `::test_the_h3_status_lifecycle_needs_a_human_and_never_approves_fixture_data` (AI actor refused at the service; database CHECK refuses a non-user VERIFIED record); `::test_the_fixture_devices_load_and_carry_the_listed_facts_and_curves` (all REVIEW_REQUIRED, approval NONE) |
| 4 | Immutability of locked content; insert-only reviews; hash fixed at lock; comp ETag | MET | `::test_a_locked_revision_cannot_change_and_edits_carry_the_comp_etag` |
| 5 | D.8: typed axes, exact/bilinear/LOG interpolation, FORBIDDEN → OUT_OF_MODEL_RANGE without value; CLAMP/LINEAR only declared and flagged | MET | `::test_curves_interpolate_on_typed_axes_and_never_extrapolate_by_default` (API); `test_s3comp_curves.py` (8 tests) |
| 6 | Assignment rules, multiplicity, If-Match, refused when frozen, copied, in content hash | MET | `::test_assignment_rules_multiplicity_edit_check_and_copy` |
| 7 | Section D = assignments with reference, multiplicity, content hash; schema-valid; P1 finds a differing pin; RELEASE needs APPROVED; WORKING flags | MET | `::test_section_d_is_pinned_and_checked_at_freeze` |
| 8 | Replay verifies D: changed fact → INTEGRITY_FAILURE, quarantine, SECURITY audit event; unchanged → REPRODUCED | MET | `::test_replay_quarantines_a_revision_whose_pinned_component_data_changed` |
| 9 | Read-through with DATASHEET source and content hash; SUM/DIVIDE by multiplicity; missing fact → MISSING_COMPONENT_DATA (method and rule); no assignment → UNKNOWN; `child:` bind | MET | `::test_component_facts_are_read_through_as_datasheet_values` (3 × 45 mΩ → 15 mΩ → 102.7 W, the worksheet G-03 value); `::test_a_rule_reading_an_assignment_without_the_fact_is_missing_component_data`; `test_s3comp_curves.py::test_child_bind_reaches_a_descendant_position` |
| 10 | P-16: TC-03 on six switches; PASS margin 60 V; 650 V device FAIL; unassigned UNKNOWN; coverage no longer lists TC-03 | MET | `::test_tc03_is_evaluated_on_all_six_switch_positions` |
| 11 | FIXTURE devices load through the API and carry the listed facts and curves | MET | `::test_the_fixture_devices_load_and_carry_the_listed_facts_and_curves` (service loader and HTTP loader give the same content hash) |
| 12 | pytest, ruff, OpenAPI; old runs replay unchanged | MET (§6) | full suite incl. `test_s3plan_api.py::test_a_run_stored_in_the_s2_plan_format_still_replays_with_identical_hashes`, `tests/api/test_api_contract.py::test_openapi_file_equals_the_served_schema` |
| 13 | RESULT report; independent review until ACCEPT | Report: this file. Review: **not done** (next step, not the author's) | — |

## 3. Requirement checklist (source rule → code → test)

| Source rule (quoted) | Code | Test | Status |
|---|---|---|---|
| C.12 MOD-07 "Data owned: comp.manufacturer, component, component_revision, spec_fact, curve_artifact, datasheet, lifecycle_event, sourcing_snapshot" | 0016 (`curve` for curve_artifact) | identity, lifecycle tests | MET except lifecycle_event, sourcing_snapshot (MM-07.05, not in packet scope) |
| H.3 "component = (manufacturer_id, normalised MPN). Ordering-code aliases map to one component" | `service.create_component`, `add_ordering_code`, `find` | identity test | MET |
| H.3 "component_revision = (component, spec_revision)"; "datasheet stores the PDF in the object store (sha256, retrieval date, source URL) with an internal revision label" | `comp.component_revision`, `comp.datasheet` | identity test | MET; PDF not stored (no object store; record only) |
| H.3 "Each spec fact links to the datasheet revision, page, table or figure, and region (bounding box)" | `service.source_of` | facts test | MET |
| H.2 "Every spec fact stores its conditions as typed fields (T_j, T_c, V, I, R_g, f, V_GE) plus the min/typ/max designator" | `service.conditions_of`, `vocabulary.QUANTITIES`, `DESIGNATORS` | facts test, curves unit test | MET (NOM added) |
| H.3 status table and "VERIFIED_FROM_DATASHEET — Engineer confirmed against the source region" | `service.review`, `comp.review` CHECK | lifecycle test | MET as RC-095 |
| H.3 "Only APPROVED_FOR_DESIGN revisions can be assigned in a design intended for RELEASE freeze. In DRAFT, others are allowed but flagged" | `RevisionServiceImpl._unapproved_components` in RELEASE P1 and WORKING P5 | section D test | MET |
| H.3 "Dual extraction for critical fields … Disagreement blocks automatic acceptance" | not built (no automatic acceptance exists) | — | DEFERRED, put to the owner (S3-Q5, OI-077) |
| D.8 "typed axes and units"; "source datasheet revision, page and figure"; "digitisation method and uncertainty"; "interpolation method per axis (LINEAR, LOG, SPLINE)"; "extrapolation policy: FORBIDDEN by default, CLAMP or LINEAR only by declaration" | `curves.normalise`, `evaluate` | curves tests | MET except SPLINE and Parquet (RC-094, owner card C-05) |
| C.12 errors "MISSING_COMPONENT_DATA, OUT_OF_MODEL_RANGE (curve extrapolation forbidden unless declared)" | `read_through.MISSING`, `curves.OOMR` | read-through, rule, curves tests | MET |
| I-10 "Component revision pins (lockfile D), curve read-through … Component revisions immutable" | `lockfile.pin_component`/`section_d`; `ports.curve`/`curve_value`; 0016 triggers | section D, immutability tests | MET (curve read-through into kernels is S3-LOSS's use of the port) |
| M_data `wp2.lockfile_component_pin(design_revision_id, component_revision_id, datasheet_sha256)` | 0016 table with content_hash, multiplicity, assignment_path | section D test | DIFFERENT — RC-093 |
| B.8 "Component data are read through, never copied into parameter instances … CONSTRAINT-behaviour, NOT_SETTABLE read-through value with provenance DATASHEET" | `read_through.bind_component_data`; params.core 1.4.0 definitions CONSTRAINT / NOT_SETTABLE | read-through test (source `provenance: DATASHEET`; entering the value is refused) | MET |
| B.164 "TC-03 … returns UNKNOWN because no component is assigned yet" | no binding without assignment | six-switch test (first run all UNKNOWN) | MET |
| F TC-03 "2L blocking voltage: V_block,rated·k_v ≥ max_E(V_dc,hi) + V_overshoot · position · HARD" | `topo.inverters@2.6.0` TC-03 | six-switch test | MET |
| S1 T2-06 / P-16 "TC-03 instantiated on the six switch positions" (OI-070) | `rule_instances.RuleInstanceServiceImpl` | six-switch test | MET |
| OD-08 (a) "multiplicity on assignment … with optional expansion" | `assignments.assign` multiplicity; `parallel` SUM/DIVIDE | assignment, read-through tests | MET; "optional expansion" not built |
| MM-05.09 (C.11 MOD-05 internal component "Assignment service"; data owned `component_assignment`) | `wp4a.component_assignment`, `AssignmentServiceImpl` | assignment test | MET |
| D.3.2 binds "self, parent, port:NAME, net:NAME, child:slot[*]" | `child:<slot path>` (single path, no `[*]`) | child-bind unit test, read-through test | MET for a single child; `[*]` not built |
| N.2 edit check (N-115, APPROVED) for revision content | assignment and rule-instance routes use `RevisionWriteDep`/`edited` | assignment test (stale If-Match 409, ETag changes) | MET |
| CLAUDE.md "Never invent manufacturer data … Test data are labelled FIXTURE" | `fixture_devices.json` label and per-fact notes; `fixture` columns; no approval for FIXTURE | FIXTURE test, lifecycle test | MET |

## 4. FIXTURE devices (for S3-LOSS / S3-THERM / S3-MAG)

Manufacturer `FIXTURE-MFR` (fictitious). Load with `peep.components.fixtures.load(conn, tenant, ctx)` or through the
API (test helper `load_api`). All revisions LOCKED, all facts REVIEW_REQUIRED, never approvable. Units are the
canonical units stored; "@ T_j" etc. are typed conditions.

| MPN (reference `FIXTURE-MFR:<MPN without dashes>#A`) | Type | Facts (key designator value unit [conditions]) | Curves (axes → value, policy) |
|---|---|---|---|
| FIX-IGBTMOD-1200-300 | IGBT_MODULE (switch with co-packed diode) | v_block_rated MAX 1200 V; i_nom NOM 300 A; t_j_max MAX 175 degC; r_th_jc MAX 0.09 K/W; r_th_ch TYP 0.03 K/W; r_th_jc_diode MAX 0.15 K/W; v0 TYP 0.80 V @T_j 25 / 0.70 V @125; r_on TYP 2.2e-3 ohm @25 / 3.08e-3 @125; tc_v0 −1.0e-3 V/K; tc_r_on 0.004 1/K; e_sw_ref TYP 0.060 J @I_C 300 A, V_CE 600 V, T_j 125 degC; k_v_esw 1.0; tc_esw 0.003 1/K; v0_diode 0.90 V @25 / 0.75 V @125; r_on_diode 1.6e-3 ohm @25 / 2.08e-3 @125; tc_v0_diode −1.5e-3 V/K; tc_r_on_diode 0.003 1/K; e_rr_ref 0.018 J @I_F 300 A, V_R 600 V, T_j 125; k_v_err 1.0; tc_err 0.004 1/K; foster_r_1..4 = 0.009/0.027/0.036/0.018 K/W, foster_tau_1..4 = 0.0005/0.005/0.05/0.3 s (Σ = R_th,jc); foster_diode_r_1..4 = 0.015/0.045/0.06/0.03 K/W, foster_diode_tau_1..4 as above | `v_ce_vs_ic_tj` (I_C 0…400 A step 50, T_j 25/125/150 degC → V_CE V); `e_sw_vs_ic_tj` (same axes → E_sw J, @V_CE 600 V); `v_f_vs_if_tj` (I_F, T_j → V_F V); `e_rr_vs_if_tj` (I_F, T_j → E_rr J, @V_R 600 V); all LINEAR, FORBIDDEN |
| FIX-IGBTMOD-650-300 | IGBT_MODULE | v_block_rated MAX 650 V; i_nom NOM 300 A; r_th_jc MAX 0.09 K/W | — |
| FIX-DIODE-1200-300 | DIODE | v_block_rated MAX 1200 V; i_nom NOM 300 A; r_th_jc MAX 0.15 K/W; v0, r_on (@25/@125), tc_v0, tc_r_on, e_rr_ref, k_v_err, tc_err as the module's diode; foster_r/tau_1..4 (Σ 0.15) | `v_f_vs_if_tj`, `e_rr_vs_if_tj` |
| FIX-CAP-FILM-1000U-900V | FILM_CAPACITOR | c_rated NOM 1.0e-3 F; c_tolerance MAX 0.05; v_rated_dc MAX 900 V; esr TYP 0.045 ohm (no conditions: the worksheet gives none); i_ripple_rated MAX 40 A; t_op_max MAX 85 degC | — |
| FIX-CORE-A / -B / -C | MAGNETIC_CORE | a_e 1.0e-3 / 1.5e-3 / 2.0e-3 m²; a_w 2.0e-3 / 4.0e-3 / 4.5e-3 m²; mlt 0.30 / 0.36 / 0.40 m; v_e 0.6e-3 / 1.0e-3 / 1.4e-3 m³; r_th_sa 0.25 / 0.18 / 0.14 K/W; steinmetz_k 1.2, steinmetz_alpha 1.51, steinmetz_beta 1.74 (dimensionless; P_v in W/m³ with f in Hz, B in T) | — |

Origin: worksheet FIXTURE models (`worksheets/run_worksheets.py` G-07 SwitchModel, G-09/G-10 core catalogue,
Steinmetz set) and D.14.2 thermal resistances; marked "author-chosen" where no worksheet value exists (Foster time
constants, capacitor C/V/ripple/T and unit ESR — chosen so 3 in parallel give the worksheet's 15 mΩ, the 1,200 V /
650 V classes of the H.5 example, t_j_max of the H.4 FIXTURE example). Datasheet records are FIXTURE (sha256 of a
label text). Curves are sampled exactly from the piecewise-linear models, so bilinear interpolation reproduces the
worksheet formulas (TV-G07 oracles).

**Read-through definitions (params.core 1.4.0)**: `pos.switch.v_block_rated` (V), `.i_nom` (A, SUM), `.t_j_max`
(degC), `.r_th_jc` (K/W), `.n_parallel`; `pos.diode.v_block_rated`, `.r_th_jc`, `.n_parallel`; `pos.cap_bank.c`
(F, SUM), `.esr` (ohm, DIVIDE), `.v_rated` (V), `.i_ripple_rated` (A, SUM), `.n_parallel`.

**How a method declares a component-data input**: it binds a read-through definition at the position, e.g.
`{"name": "esr", "definition": "pos.cap_bank.esr", "bind": "child:cap_bank", "form": "SCALAR", "unit": "ohm"}` (the
package `requires` the params.core version that defines it). The run fills it from the assigned component revision
(DATASHEET source, content hash), UNKNOWN without an assignment, MISSING_COMPONENT_DATA when the revision lacks the
fact. Curves are read with `peep.components.ports.curve(c, revision_id, key, conditions)` and
`curve_value(document, point)` under `as_module(c, "peep_wp6")`; the component revision of a position comes from
`peep.design_model.revision_port.assignments`. A kernel-level curve input form (D.3 `source: component_curve`) is for
S3-LOSS to add.

## 5. Author self-check (tasks/README.md, mandatory)

1. **Requirements vs sources.** Every row of §3 quotes its clause. Requirements that cannot be met as written are put
   to the owner as questions, not listed as gaps: dual extraction (S3-Q5 / OI-077), SPLINE and Parquet (C-05,
   RC-094), section D field set (C-03, RC-093), lifecycle values (C-04, RC-095), role table (C-07, OI-078), child-bind
   validation (C-09, OI-076). Out of packet scope by its §1: lifecycle/sourcing (MM-07.05), selection, pin maps.
2. **Claims vs code.** Each row of §1 and §4 was checked against the files named; the FIXTURE table against
   `packages/components/fixture_devices.json` and `EXPECTED_KEYS` in the test; the numbers 60 V, −380 V, 102.7 W
   against the test assertions.
3. **Tests through the real public path.** All twelve DB tests go through HTTP and PostgreSQL. Exceptions, stated:
   the AI-actor refusals call the services (the local API has one human user — same pattern as
   `test_s2rel_api.release_by_another_person`); the service FIXTURE loader is tested as itself and compared with the
   HTTP loader; tamper cases write SQL as superuser with triggers disabled (S2-ST pattern). Mutation check (§7): every
   key rule has a test that fails without it.
4. **Owner decisions word for word.** No owner decision exists yet for S3-Q2, S3-Q3, S3-Q5 or OD-08; each is built to
   the recommended option and marked PROPOSED (the recommendation of OD-08 says "with optional expansion": not built,
   stated in §3). Approved decisions applied: N-115 If-Match on revision edits; DR-062 replay and quarantine path;
   DR-061 review process; CLAUDE.md FIXTURE and "UNKNOWN is never defaulted" (no assignment → UNKNOWN; missing fact →
   MISSING_COMPONENT_DATA; out-of-range curve → no value).
5. **Defect classes swept codebase-wide.**
   - *Row ids inside a content hash* (found: curve sources carried the datasheet row id, so the same entry hashed
     differently per tenant — CL-S3COMP-001): swept `content_document`, `section_d`, WP4A `serialise`, read-through
     sources, rule-instance `serialise` — all use references and hashes only.
   - *Query of one module's table while switched to another module's role* (found: `_unapproved_components` iterated a
     wp2 query inside `as_module(peep_wp6)` — CL-S3COMP-002): swept every new `as_module(c, "peep_wp6")` block
     (`section_d`, `_section_d_findings`, `read_through`, assignments `_one`, WP4A `serialise`) — data fetched first.
   - *`PortError(details=None)` crashes the problem handler* (found in `curves._bad` — CL-S3COMP-003): grep of
     `details=None` / `details=… or None` over `src/peep`: no other instance.
   - *Foreign key between tenant tables without tenant_id* (found by `test_s1_rework` test_012 — CL-S3COMP-004): every
     FK in 0016 checked; all include tenant_id now.
   - *GET routes with an id must answer 404* (PR-S2ST-009 sweep): the sweep test now covers `{component_id}`.

## 6. Test runs

- Targeted: `tests/db/test_s3comp_api.py` 12 passed; `tests/analysis/test_s3comp_curves.py` 18 passed; S3-PLAN, S2-ST,
  S2-REL, API contract suites passed.
- Full suite run 1 (commit 1): 15 failures, all from this task — shipped-package count and health
  (`api_support.PACKAGES` lacked the two new packages), the 404 sweep (`{component_id}`), the tenant-FK rule
  (CL-S3COMP-004), the newest params version in an S2-ST test. Fixed in commit 2.
- Full suite run 2 (final tree, before the report-only commit): 2558 passed, 267 skipped, 0 failed, 389 s.

## 7. Mutation check of key tests

Each mutation was applied alone, the named tests run, the source restored (`/tmp/s3mut.sh`).

| Mutation | Tests that failed |
|---|---|
| M1 curves: FORBIDDEN extrapolation returns a value | 4 (curve unit tests + API curve test) |
| M2 read-through: DIVIDE does not divide by the multiplicity | read-through test (102.7 W) |
| M3 freeze/verify: recomputed content hash not compared | replay quarantine test |
| M4 library: actor kind check of reviews removed | lifecycle test |
| M5 rule instances: `stage` binds not compiled | six-switch test |
| M6 read-through: missing fact not bound as MISSING_COMPONENT_DATA | read-through test, rule MISSING test |
| M7 P1: D pin vs assignment comparison removed | section D freeze test |

## 8. Not done, and why

- Independent review (step 6a): not the author's step.
- MM-07.05 lifecycle events and sourcing snapshots, MM-07.06 selection, pin maps/footprints: outside the packet (S3-SEL, S6).
- AI extraction and dual extraction (S3-Q5 a: S9; OI-077). SPLINE interpolation and Parquet curve artefacts (RC-094).
- Kernel-level curve inputs (`source: component_curve`, D.3) and the loss methods: S3-LOSS.
- `child:slot[*]` (all children) and validation of child binds (OI-076). Per-device objects (OD-08 b).
- No UI screens (packet scope).
