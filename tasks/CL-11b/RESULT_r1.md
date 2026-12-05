# CL-11b — Result r1

| Field | Value |
|---|---|
| Outcome claimed | Package format, knowledge tables (migration 0002), loader and fixture packages complete; ready for pre-review (step 6a) |
| Tests (local, PostgreSQL 16.15) | `pytest -q`: 422 passed (245 non-database plus 177 database; 45 of them new in `tests/db/test_knowledge.py`, and 9 new contract examples). The database tests also passed over TCP with a password |
| Lint | `ruff check src tests migrations`: clean |

## Requirement checklist

| Req | Implemented in | Tests (`tests/db/test_knowledge.py` unless noted) | Status |
|---|---|---|---|
| R-01 | `contracts/schemas/domain/topology_package.schema.json` | `test_r01_…`; contract examples `topology_package/{valid,invalid}` (2 valid, 5 invalid, run by `tests/contracts`) | Met |
| R-02 | `migrations/sql/0002_wp4a_knowledge.sql` (15 tables) | `test_r11_fixture_projection_counts`; `test_r11_projection_fidelity` | Met |
| R-03 | `tr05_scope` (scope and tenant copied from the package, `peep_integrity`); `k_read` / `k_write_tenant TO peep_wp4a` / `k_write_system TO peep_release` | `test_r03_…` (3: private and shared, AI/WP3/WP2 cannot write, scope from package) | Met |
| R-04 | `tr07_scope_ref` on every cross-row reference (`peep_integrity`); loader resolves `requires` only among visible packages | `test_r04_…` (2: cannot require another tenant's package; direct cross-tenant slot reference → TENANT_MISMATCH) | Met |
| R-05 | `tr_immutable` and `tr_truncate_forbidden` on all 15 tables | `test_r05_…` (UPDATE, DELETE, TRUNCATE, run as superuser) | Met |
| R-06 | `publish_package` runs inside the caller's `unit_of_work`, switching `SET LOCAL ROLE` between peep_wp2 and peep_wp4a | `test_r06_failed_projection_leaves_nothing`; `test_r06_republishing…` (PACKAGE_IMMUTABLE); `test_r06_a_later_revision_reuses…` | Met |
| R-07 | `semantic_errors()`: requires, duplicates, type, terminal, slot, port type and index-domain references, roles, index expressions, optional slots without a rule, AST binds, switching states and transitions, slot cycles, root kind, mode flows, conformance, redefinition | `test_r07_…` (23 mutations, each asserting its message and a `$` path); slot-cycle test; publish reports all problems and writes nothing | Met |
| R-08 | `package_hashes()` / `topology_hashes()` with canonical JSON; golden values in `packages/fixtures/HASHES.json` | `test_r08_…` (3: golden and recomputed from DB content; labels and parameters change content only; a change in a required cell type changes the topology structure hash) | Met |
| R-09 | Loader inserts reflexive pairs plus both orders of each `conforms_to` | `test_r09_…` | Met |
| R-10 | Schema rule plus DB CHECK `(class = 'PROHIBITED') = (hazard IS NOT NULL)` | invalid example `prohibited_without_hazard`; `test_r10_…` (DB, superuser) | Met |
| R-11 | Fixtures `packages/fixtures/*.json` | `test_r11_…` (counts for 15 tables; fidelity of the indexed AC terminal, GATE_HI member slot paths, CTRL reference and Kelvin tie, AST applicability, SHOOT_THROUGH) | Met |

## NEW items for owner approval

| ID | Item | Why |
|---|---|---|
| N-30 | When a tenant package and a SYSTEM package have the same id and version, `requires` resolves to the tenant's own | Both are allowed by the unique key; resolution must be deterministic |
| N-31 | `switching_state_def.output_connection` may be NULL only for PROHIBITED states | WP4A §16.3 DDL says NOT NULL, but the WP4A §17.1 SHOOT_THROUGH example has no output |
| N-32 | `terminal_def.index_domain_id`: one terminal per index value (`AC[p]`). CL-11c will add the terminal index to the instance keys (`net_membership`, `port_instance_terminal`, NC declaration) | WP4A defines `AC[p]`, but its DDL key `(design_object, terminal_def)` cannot hold three AC terminals. Recorded as a discrepancy |
| N-33 | File-format conventions: member references `slot[idx].TERM[idx]` and `self.TERM[idx]`, one level of slot path; a single lower-case letter is the enclosing port's or net's index variable; `*` only in net members; exact-version `requires` in S1; an optional slot (min < max) must have an applicability rule | WP4A §17 shows examples without a grammar |
| N-34 | Hash definitions: package `content_hash` = canonical file. Topology `structure_hash` = identity, modes, constraints and bindings plus the structural view (without parameters, description and label) of every type reachable from the root, across required packages, with the port types and index domains they use. Topology `content_hash` = the same with full types and revision fields | WP4A §17 says "structure, states, constraints, bindings" without the closure rule |
| N-35 | `jsonschema` becomes a runtime dependency | The loader validates packages at run time (closes CL-07-001) |
| N-36 | A topology definition and variant are created by the first package that publishes them and reused by later revisions; their identity attributes are immutable | WP4A §5.1 (definition → variant → revision) |
| N-37 | Constraint definitions, method bindings and operating modes are stored as JSON on `topology_revision` until WP5 projects them (S2) | S1 has no WP5 evaluation (S1 §4.9 assessment UNKNOWN) |
| N-38 | Port-type compatibility includes each type paired with itself | S1 `port_binding` FKs to the compatibility table, so same-type bindings need the reflexive row |

**Fixture gaps (labelled in the files).**
- `pos.diode` terminals A and K are FIXTURE.
- The CS, C_dec and VS_DC slots are omitted, because WP4A defines no types for them and F-S1 has 0 instances.
- TC-03 and TC-05 are omitted until WP5, because their WP4A expressions use interval-endpoint and envelope operators that the S1 AST does not define. TC-06 is kept.
- `vocab.roles` is not required; roles are strings in S1.

## Self-findings

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| CL-11b-001 | MAJOR (fixed) | `PortError` was a frozen dataclass, so raising it through a context manager failed with FrozenInstanceError. No test had raised it through `unit_of_work` before. It came from CL-07 | Fixed (`eq=False`, not frozen); covered by every PortError test in `tests/db` |
| CL-11b-002 | MINOR | `net_def.index_variable` is always stored as `p`, whatever letter the file uses | Acceptable while one domain per net; revisit when nets use two domains |
| CL-11b-003 | MINOR | Member references are one slot level deep | Enough for the WP4A catalogue; deeper paths need a grammar decision |
| CL-11b-004 | INFO | SYSTEM packages persist across tests in the shared test database, so tests that publish SYSTEM packages use unique package ids | Test hygiene |
