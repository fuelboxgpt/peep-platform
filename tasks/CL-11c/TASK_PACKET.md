# CL-11c — Design structure: instantiation, ports, nets and port binding

| Field | Value |
|---|---|
| Task | CL-11 part c |
| Branch | `task/CL-11c`, stacked on `task/CL-11b` (owner decision 2026-12-05: stacked branches) |
| Author / pre-reviewer / reviewer / approver | Claude / independent Claude agent (6a) / Codex / Owner |
| Baseline | Migrations 0001 (CL-11a, merged) and 0002 (CL-11b, in review); contracts CL-07; DCP-001 (GA, GB, GC except GC-07); N-01…N-43 |
| Rest of CL-11 | 11d: WP3 parameters and contexts. 11e: revision lifecycle, copy, freeze evaluation, TR-5, lockfile verification |

## Objective

Turn a published topology into a design. In a DRAFT revision, `instantiate` expands a pinned topology revision into design objects, ports, nets and memberships without topology-specific code. It registers every element, pins lockfile sections A and B, and runs the connectivity checks. `bind_ports` connects stages and unifies their nets. The F-S1 structure oracle must be reproduced exactly.

## Requirement checklist

| Req | Rule | Source |
|---|---|---|
| R-01 | Instance tables `design_object`, `port_instance`, `port_instance_terminal`, `net_instance`, `net_membership`, `port_binding`, `terminal_nc_declaration`, plus `net_alias` (DR-019) and `structure_finding`. Composite FKs make a terminal outside the object's type, a cross-revision row and a cross-tenant row impossible. The terminal index is part of the terminal key (N-32) | S1 §6.4; WP4A §16.3; N-32; V.3 |
| R-02 | Every design object, port instance, port binding, net instance and NC declaration has its `platform.entity` row (triple FK, TR-1/TR-2); kinds DESIGN_OBJECT, PORT_INSTANCE, PORT_BINDING, NET_INSTANCE, TERMINAL_NC_DECLARATION (CONTENT, WP4A) | S1 §6.2, S1.5 |
| R-03 | CONTENT rows change only while the revision is DRAFT (TR-3); RLS ENABLE + FORCE with the tenant policy; only `peep_wp4a` writes | S1 §6.3; GA-02, GA-03 |
| R-04 | Evaluator v0: three-valued (TRUE/FALSE/UNKNOWN) evaluation of applicability ASTs behind I-6; deterministic, total (errors are values), depth and size limited; a missing configuration value is UNKNOWN | DR-018 (GA-06); D.5; WP4A §16.5 |
| R-05 | `instantiate` follows WP4A §16.5: resolve index domains (IDX_UNRESOLVED), expand slots by ordinal and index, evaluate applicability; UNKNOWN → outcome UNDETERMINED with one STRUCTURE_UNDETERMINED finding per element and no structural, registry or lockfile rows. One call is one transaction; idempotency key | WP4A §16.5; S1 §4.2, §7.1; I-8 contract |
| R-06 | Nets: for each composite and each applicable net template and index value, collect the members; union-find over all sets (boundary terminals unify parent and child nets); one net per set, named from the highest-level template; memberships | WP4A §16.5, §7.3 |
| R-07 | Ports: one port instance per port definition and index value, with its member terminals resolved through member slot paths. GATE_HI[p]/GATE_LO[p] are stage-owned (GC-04); the position GATE ports are kept (N-42) | S1 §4.4; GC-04; N-42 |
| R-08 | F-S1 oracle: 10 objects, 56 virtual terminals, 5 power nets (#P 7, #N 7, #MID[p] 4), 12 gate nets (2 members each), 50 memberships, 6 TH_CASE in no net, 8 stage ports plus 6 position GATE ports. F-S1-D: +6 objects, +12 memberships, #P 10, #N 10, #MID[p] 6. F-S1-U: STRUCTURE_UNDETERMINED. F-S1-2: two stages with disjoint paths | S1 §4.2–4.3; contracts fixture `s1_inv_vsi2l_3w_oracle.json` |
| R-09 | `bind_ports`: both ports in the same revision; port types compatible through `port_type_compatibility` (else PORT_TYPE_INCOMPATIBLE); roles map one-to-one; a port bound at most once (BINDING_EXISTS); nets of mapped terminals unified at the lowest common ancestor, old net paths kept as aliases (DR-019, GC-03); CV-07 | S1 §4.4, S1.4; WP4A §16.5; GC-03 |
| R-10 | CV-01…CV-12 run after instantiation and binding; each failure is a stored finding (code, severity, element path). A check that cannot run because its data is not stated in S1 is stored as an INFO finding naming the missing data, never skipped silently | WP4A §7.5; S1 §4.7 |
| R-11 | NOT_CONNECTED declarations; CV-02 reports a required terminal in no net and not declared NC (WORKING: reported), and a terminal both declared NC and in a net | S1 §4.7 T-3; GC-05; GC-08 |
| R-12 | Lockfile: section A pins for the topology package and its closure, section B pin per stage with the published structure hash and the instantiated structure hash. The instantiated hash is computed from sorted path records, without UUIDs, so it is copy-invariant | S1 §4.6, S1.9 |
| R-13 | Fixture packages: `sys.product_root` (GC-02, APPROVED; SYSTEM-scope by design, tenant FIXTURE copy for tests) and `topo.dclinks` with `dcl.2w` per the GC-07 oracle, labelled **PROPOSED — GC-07 not approved** | GC-02; GC-07; S1 §4.2 |

## Scope boundary

| In | Out (later task) |
|---|---|
| Migration 0003 (WP4A instance tables, lockfile B, findings) | Parameters, contexts, quantity binding (CL-11d) |
| Evaluator v0 (applicability subset) | Full evaluator, constraints, interlock evaluation (S2, gate GD) |
| `StructureService`: instantiate, bind_ports, validate_structure, declare_not_connected; `PathResolver` | Revision copy, freeze evaluation, TR-5, lockfile verification (CL-11e) |
| Fixture packages for the sys root and `dcl.2w` | REST API and UI (CL-07b, UI-01) |

## Acceptance

All requirements map to an implementing file and positive and negative tests that run in CI against PostgreSQL. `pytest -q` and `ruff` are clean. The result report lists every gap and every NEW item.
