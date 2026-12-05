# CL-11c — Result r1

| Field | Value |
|---|---|
| Branch / commit | `task/CL-11c` (stacked on `task/CL-11b`), deliverables in `050fa04` |
| CI | Run 47513739462 for `050fa04`: passed (ruff, `pytest -q` on PostgreSQL 16) |
| Tests (local, PostgreSQL 16) | `pytest -q`: 551 passed. New: 27 in `tests/db/test_structure.py`, 64 in `tests/analysis/test_evaluator_v0.py`, 1 code sweep |
| Lint | `ruff check src tests migrations`: clean |
| Step 6a (independent pre-review) | **Not run yet.** The independent agent could not start: the account's weekly usage limit is reached until Mon 7 Dec 2026, 20:30 IST. It will run before Codex reviews this task, or the owner may send it to Codex first |

## Deliverables

| File | Content |
|---|---|
| `migrations/sql/0003_wp4a_structure.sql`, `migrations/versions/0003_wp4a_structure.py` | `wp4a.design_object`, `port_instance`, `port_instance_terminal`, `net_instance`, `net_membership`, `net_alias`, `port_binding`, `terminal_nc_declaration`, `structure_finding`, `structure_operation`; `wp2.lockfile_topology_pin`; five WP4A entity kinds; TR-1/TR-2/TR-3/TR-6, cross-tenant knowledge reference trigger, RLS |
| `src/peep/analysis/evaluator_v0.py` | Evaluator v0: K3 with ERROR absorption, applicability subset |
| `src/peep/design_model/knowledge_view.py` | Read model of the published knowledge a stage needs |
| `src/peep/design_model/structure.py` | `StructureServiceImpl`: `create_system_root`, `instantiate`, `bind_ports`, `validate_structure`, `declare_not_connected`, `resolve_path`, `list_bindables`, `electrical_location` |
| `src/peep/design_model/validation.py` | CV-01…CV-12 over the stored structure |
| `src/peep/revision/lockfile.py` | WP2 port: section A closure pins, section B pins |
| `packages/fixtures/sys.roots@1.0.0.json`, `packages/fixtures/topo.dclinks@1.0.0.json` | System root type (GC-02) and `dcl/2w` (GC-07, **PROPOSED**) |
| `contracts/errors/error_codes.json` | 0.3.2-draft: CV-01…CV-12 as FINDING codes |
| `tests/contracts/test_code_sweep.py` | Every code raised or emitted in `src/` and the migrations is catalogued |

## Requirement checklist

| Req | Implementation | Tests | Status |
|---|---|---|---|
| R-01 | 0003 tables; composite FKs (object ↔ type ↔ terminal; revision; tenant); terminal index in keys (N-32) | `test_r01_terminal_outside_the_objects_type_is_impossible`, `test_r01_one_net_per_terminal` | Met |
| R-02 | `_register` before each subtype row; TR-1 deferred check; TR-2 on delete | `test_r02_every_element_is_registered` | Met |
| R-03 | TR-3 (CONTENT), TR-6, RLS on every new table; writes as `peep_wp4a`; lockfile B as `peep_wp2` | `test_r03_frozen_revision_refuses_instantiation`, `test_r03_other_tenant_sees_nothing_and_cannot_reference` | Met |
| R-04 | `EvaluatorV0` | 64 tests: every K3 row for and/or/implies/not from the fixture; missing value → U; type errors, malformed input, depth limit → E; determinism | Met (v0 subset only) |
| R-05 | `instantiate`: index domains, slot expansion by ordinal and index, applicability; UNDETERMINED writes only findings; idempotency record | `test_r05_f_s1_u_is_undetermined_and_writes_no_structure`, `…idx_unresolved`, `…stage_path_syntax_and_duplicate_stage`, `…idempotency`, `…unknown_topology` | Met |
| R-06 | `StructureModel.build_nets`: template member sets, union-find, net named from the highest-level template | Net sizes in `test_r08_*` | Met |
| R-07 | `build_ports` with member slot paths; stage-owned GATE ports; position GATE ports kept | `test_r07_ports_stage_owned_and_position_gate_ports_n42` (8 + 6 = 14) | Met |
| R-08 | — | `test_r08_f_s1_reproduces_the_oracle` (all oracle counts, #P 7, #N 7, #MID[p] 4, 12 gate nets × 2), `…f_s1_d_adds_diodes`, `…f_s1_2_two_stages` | Met. The counts are compared with the contract fixture, which was derived from S1 §4.3; no second implementation exists |
| R-09 | `bind_ports`: same revision, compatibility table, roles one-to-one, bound once, power-flow conflict, unification at the lowest common ancestor, aliases | `test_r09_bind_dclink_to_inverter_unifies_nets`, `…incompatible_port_types_rejected_and_nothing_written`, `…power_flow_conflict_rejected` | Met |
| R-10 | `run_checks`, findings persisted per run scope; INFO findings for checks that lack stated data | `test_r10_cv04_rail_short_through_binding`, `…cv08_missing_required_position`, `…cv06_cv10_isolation_and_reference`, `…cv05_cv11_driver_and_dangling`, `…info_findings_name_what_is_not_evaluable`; CV-02 in R-11 tests; CV-01 is also DB-enforced (R-01 test) | Partly met: **no negative test for CV-12** (see gaps); CV-07 and CV-09 are also enforced earlier (binding refusal; publication) |
| R-11 | `declare_not_connected`; CV-02 both ways | `test_r11_th_case_reported_until_declared_not_connected`, `…nc_and_in_a_net_is_a_finding`, `…unknown_terminal` | Met |
| R-12 | `revision.lockfile.pin_packages` (closure), `pin_topology`; UUID-free instantiated hash | `test_r12_lockfile_sections_a_and_b`, `test_r12_instantiated_hash_is_uuid_free_and_configuration_sensitive` (same hash in another tenant with other UUIDs) | Met. Copy invariance proper is tested when the copy exists (CL-11e) |
| R-13 | Two fixture packages, labelled | Used by every database test; schema and semantic validation pass | Met; `dcl/2w` stays PROPOSED (GC-07) |

## Gaps (not claimed)

| Gap | Why | Where it goes |
|---|---|---|
| CV-12 negative test | No S1 fixture has NEUTRAL or PROTECTIVE_EARTH terminals, and the loader already rejects a template net that mixes stated domains. The check is implemented but not exercised | A bonding-object fixture when the filter stage arrives (S4), or a test package in CL-11e |
| Net-bound parameters moved on unification; DUPLICATE_QUANTITY_BINDING | Parameters do not exist yet | CL-11d |
| Unbound required port as a freeze finding (GC-08) | A freeze precondition | CL-11e |
| `StageInstance` has no `ports` field, but `stage_instance.schema.json` requires one | Contract mismatch inherited from CL-07. The port summary is stored with the idempotency record and is consistent with the schema | Discrepancy recorded; fix the dataclass in CL-11e or by owner decision |
| `unbind_ports` | Not in the I-8 contract; MM-05.02 lists it | Later structure-editing task |
| Performance targets (MM-05.01 ≤ 300 ms for NPC; MM-05.02 ≤ 50 ms per binding) | Not measured | S5 benchmarks |

## NEW items for the owner

| ID | Item | Why |
|---|---|---|
| N-44 | Inter-stage net path after binding: `<lowest common ancestor>#<role>[<side-A port path below the ancestor>]`, for example `sys#pos[dclink-1-DC_OUT]` | DR-019 fixes the location (`sys#…`) but not the name; it must be deterministic for the hash |
| N-45 | New operation `create_system_root(revision, root type, package)` creates `sys` from the GC-02 root type; `instantiate` needs it first | S1 I-8 lists no operation that creates `sys` |
| N-46 | TH_CASE is not declared NOT_CONNECTED automatically. CV-02 reports the six TH_CASE terminals until `declare_not_connected` is called | GC-05 says "declared NOT_CONNECTED in S1" without saying who declares; CV-02 allows a declaration "by an applicability rule", which packages cannot yet express |
| N-47 | Index-domain values come from the configuration, else from the package's declared default; otherwise IDX_UNRESOLVED | WP4A §16.5 says "resolve from configuration"; the PHASE domain declares a default {A, B, C} |
| N-48 | Configuration for applicability: key = parameter key without `config.`; a scalar applies to every object, a map keyed by absolute object path applies per object. Other parameters are UNKNOWN at instantiation | Q-04/GB-04 fix the owner (WP3) but not the format |
| N-49 | Evaluator v0 subset: literals bool/num/enum, `param`, `and`/`or`/`not`/`implies`, comparisons; anything else is E with EXPR_UNKNOWN_FUNCTION; depth 32, 2,000 nodes | DR-018 says "applicability subset" without a list |
| N-50 | Findings are stored as CONTENT rows (`wp4a.structure_finding`) per run scope (stage path, `sys`, `bind:<a>|<b>`) and replaced by the next run of the same scope; they freeze with the revision | S1 §4.7 says findings are stored; the table is not specified |
| N-51 | The system root and each stage root store the configuration and the resolved index-domain values, so checks can be re-run | Needed to count indexed terminals and re-derive template sets |
| N-52 | `counts.ports` reports stage-owned ports (8 for F-S1); the database holds 14 port instances (N-42) | The oracle's "8 ports" |
| N-53 | Findings never block `bind_ports`: a rail short or domain clash from a binding is stored as CV-04 / CV-03 and blocks only at freeze | WP4A §16.5: bind, then check |
| N-54 | Two ports that are both IN or both OUT cannot be bound (PORT_TYPE_INCOMPATIBLE) | CV-07 "permitted power flows are compatible" names no rule |
| N-55 | CV codes are catalogued as `CV-01`…`CV-12` (FINDING surface), the only codes with a hyphen | WP4A names them so |
| N-56 | `dcl.2w` is published as topology key `dcl`, variant `2w`, with port `DC_OUT` (GC-07 proposal). S1 §4.1 calls the port `DC_2W` | Discrepancy between the GC-07 proposal and S1 S1.4; GC-07 is not approved |
