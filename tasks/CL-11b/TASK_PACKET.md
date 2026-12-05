# CL-11b — Topology knowledge: package format, knowledge tables, package loader

| Field | Value |
|---|---|
| Task | CL-11 part b |
| Branch | `task/CL-11b` |
| Author / pre-reviewer / reviewer / approver | Claude / independent Claude agent (6a) / Codex / Owner |
| Baseline | Migration 0001 (CL-11a, approved); contracts CL-07 (approved); DCP-001 |
| Plan for the rest of CL-11 | 11c: design structure tables, instantiation and port binding (F-S1, F-S1-D, F-S1-U, F-S1-2 oracles). 11d: WP3 parameters and contexts. 11e: revision services (copy, submit, freeze evaluation, TR-5, lockfile verification) |

## Objective

1. Define the topology package file format as a JSON Schema contract. It follows the WP4A §17 representation, with applicability written as the approved neutral AST (OD-01a).
2. Create the WP4A knowledge tables (WP4A §16.3; S1 §6.4) under Part V tenancy.
3. Build the loader: validate a package file, compute its hashes, and publish it in one transaction as an immutable `wp2.package_version` plus its projection into the knowledge tables.
4. Author the S1 fixture packages for `inv.vsi2l/3w` from WP4A §8 and §17, labelling every gap.

## Requirement checklist

| Req | Rule | Source |
|---|---|---|
| R-01 | Package files validate against `contracts/schemas/domain/topology_package.schema.json`. Applicability and interlocks use the neutral AST | WP4A §17; OD-01a (DR-046) |
| R-02 | Knowledge tables: topology_definition, topology_variant, topology_revision, index_domain, port_type (with compatibility), object_type, terminal_def, slot_def, port_def, port_def_terminal, net_def, net_def_member, switching_state_def, state_transition. Constraint and method-binding content is stored with the topology revision | WP4A §5.1, §16.3; S1 §6.4 |
| R-03 | Every knowledge row carries the package's scope and tenant. RLS: own and SYSTEM rows readable; writes only by `peep_wp4a` (own tenant) or `peep_release` (SYSTEM) | V.3 rules 1, 2, 6 |
| R-04 | References between knowledge rows (child type, terminal, port type, index domain) may target only the same tenant or SYSTEM | V.3 rules 4, 6; RC-059 |
| R-05 | Knowledge rows are immutable once published (UPDATE, DELETE and TRUNCATE refused) | D.9; S1 I-1 PACKAGE_IMMUTABLE |
| R-06 | Publication is one transaction: package_version, dependencies and projection, or nothing | S1 §7.1 |
| R-07 | Semantic validation at publication, each failure PACKAGE_SCHEMA_INVALID with a JSON path: unresolved `requires`; unknown type, terminal, slot, port type or index domain; members referencing absent terminals; slot cycles; duplicates; switching-state class/hazard rule; interlock and applicability AST shape | WP4A §16.2/16.5; S1 I-1 |
| R-08 | `structure_hash` (structure, states, constraints, bindings over the closure reachable from the root) and `content_hash` (everything) use canonical JSON (N-02). They are deterministic and recomputed identically | WP4A §17; S1 §4.6, P2 |
| R-09 | Port-type compatibility is stored in both orders, including declared conformance (DC_BUS_3W ⊇ DC_BUS_2W) | WP4A §5.1, §8.4; S1 §6.4 |
| R-10 | Switching-state rule: PROHIBITED ⇔ hazard | WP4A §16.3 |
| R-11 | Fixture packages load, and the projection counts match the content (golden test) | S1 §4.2 F-S1 |

## Fixture packages (labelled)

| Package | Content | Source / label |
|---|---|---|
| `vocab.porttypes@1.0.0` | DC_BUS_2W, DC_BUS_3W (conforms to DC_BUS_2W), AC_3PH_3W, GATE_DRIVE | WP4A §5.1, §8.4. Member roles: SRC where WP4A §17 names them, otherwise FIXTURE |
| `topo.cells@1.4.0` | PHASE domain, `pos.switch`, `pos.diode`, `cell.halfbridge` | WP4A §17.1 (SRC). `pos.diode` terminals A and K: FIXTURE (WP4A §8.1 says only "anode on LV, cathode on HV") |
| `topo.inverters@2.3.0` | `inv.vsi2l/3w@1.2.0`, root `inv.vsi2l.stage` | WP4A §17.2 (SRC). GATE_HI[p]/GATE_LO[p] on the stage with member slot paths: GC-04 (APPROVED). CS, C_dec and VS_DC slots omitted, because WP4A defines no types for them and F-S1 has 0 instances: FIXTURE |
