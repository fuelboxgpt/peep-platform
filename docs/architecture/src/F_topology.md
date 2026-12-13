# Part F — Topology knowledge architecture

Part F retains WP4A's structural model in full (SOURCE-DERIVED, WP4A §3–§16). It applies the Rev 1.1 refinements: path sigils (AIB §5.3, A-46), terminal rules T-1…T-4 (AIB §10.3), evaluator ownership (AP-08), and the registry and port DDL of S1 §6. No topology-specific application code is permitted. The test is WP4A AT-01: no string `vsi2l` may appear outside package files and tests.

## F.1 Topology meta-model

![D10 — Topology meta-model (knowledge side). A topology revision roots a tree of object types, connected through slots.](../img/D10_topology_meta.png){width=17.0cm}

| Meta-element | Meaning | Key rules |
|---|---|---|
| TopologyDefinition | Identity only (`inv.vsi2l`) with a conversion function (AC_DC, DC_DC, DC_AC, filter) | Never versioned; renames create aliases |
| TopologyVariant | Structural variant (`3w`, `4w`, `diode_clamped`, `active_npc`) | Variant of one definition |
| TopologyRevision | Versioned structural content `inv.vsi2l/3w@1.2.0` | PUBLISHED content immutable; structure hash and content hash required (WP4A §16.3) |
| ObjectType | LEAF (`pos.switch`, `pos.diode`, `pos.clamp`, `pos.capacitor`) or COMPOSITE (`cell.halfbridge`, `cell.npc3l`, stage roots) | Shared cell types are versioned with their package and reused across topologies |
| SlotDef | A named child position with child type, component role, index domain, multiplicity min..max and an applicability AST | Slot names are a stable contract: unchanged in PATCH/MINOR (WP4A §15.3) |
| TerminalDef | Named electrical or thermal connection point with nature (POWER, SIGNAL, THERMAL), domain kind, direction, required flag, boundary flag, reference terminal, internal tie, isolation group | Terminals are virtual in instances |
| PortDef / PortType | Functional typed view over terminals (DC_BUS_2W, DC_BUS_3W, AC_3PH_3W, GATE_DRIVE, ANALOG_SENSE, THERMAL); a port type may declare conformance (DC_BUS_3W conforms to DC_BUS_2W with NP NC on the 2W side) | A terminal may belong to several ports |
| NetDef / NetDefMember | Net template inside a composite (`MID[p]`) listing members (child slot + index expression + terminal) | Expected potential and domain declared |
| SwitchingStateDef / TransitionDef | Per switching cell: gate vector, output connection, conduction paths per current sign, class VALID/TRANSITIONAL/PROHIBITED, hazard | References slots by name, never nets (AT-07) |
| ConstraintDefinition | Topology-shipped constraints (TC-01…TC-12) | Evaluated by the WP5 evaluator |
| MethodBinding | Analysis key → qualifying methods, with resolution mode | Resolved per design revision (lockfile C) |

## F.2 Hierarchical definitions, composite types, slots and multiplicity

A slot's multiplicity is expressed through an index domain and min..max:

* **index domain**: for example PHASE = {A, B, C} from configuration, or {A, B, C, N} for 4w;
* **min..max**: `0..1` for optional elements such as decoupling capacitors and sensors.

Applicability ASTs decide conditional slots, for example `D_hi` exists only when `reverse_path_impl == DISCRETE`. An unresolved index domain or an UNKNOWN applicability produces the finding STRUCTURE_UNDETERMINED, never a guessed structure (WP4A §16.5).

**Conflict CF-F1 (CONFLICT, raised by S1 §9.2).** Instantiation evaluates applicability expressions, and expressions are evaluated only by the WP5 evaluator (AP-08), which Rev 1.1 §21 schedules for S2. Revision 3.0 adopts S1 decision D-1 option A as PROPOSED (DR-018): WP5 delivers evaluator v0, as the first version of the single library, inside S1 after the OD-01 ADR. Until D-1 is approved the conflict remains open.

## F.3 Terminals and ports

Terminals are virtual. A terminal is identified by (design object, terminal definition) and is never registered or parameter-bindable (WP4A D4A-05). Its path uses the `.` sigil: `sys/inverter[1]/leg[A]/S_hi.CTRL_REF`.

**Terminal rules (AIB §10.3):**

| Rule | Statement | Enforcement |
|---|---|---|
| T-1 | A terminal belongs to at most one net per revision | Primary key `(design_object_id, terminal_def_id)` on `net_membership`, in every state including DRAFT |
| T-2 | A membership references only a terminal that exists on the object's type, and only nets and objects of the same revision | Composite FKs (WP4A §16.3) |
| T-3 | Every required terminal belongs to exactly one net or carries a NOT_CONNECTED declaration | Freeze validation CV-02: reported for WORKING, blocking for RELEASE (P6) |
| T-4 | No net joins distinct expected potentials, incompatible domains, or crosses isolation groups without a barrier | CV-03, CV-04, CV-06 at publication, instantiation and every structural edit |

**Ports.** A port instance belongs to one owning object, has a port type, and resolves its member terminals at instantiation, through `port_instance_terminal` (S1 §6.4). Member terminals may sit on descendant objects, as for a gate port whose terminals are a switch position's CTRL and CTRL_REF. The owning object of the GATE ports in the 2L package is taken from the package (S1 Q-07, OI-032).

## F.4 Functional port compatibility

Port binding is functional intent between two ports. CV-07 checks (WP4A §7.5):

* the port types conform: equal, or a declared subset with explicit NC for missing roles;
* the roles map one to one;
* the permitted power flows are compatible.

The database enforces the type pair through `port_type_compatibility` (S1 §6.4). Value-level compatibility, such as overlapping voltage ranges and current capability, is a constraint: TC-01 interval subset and TC-09 power-flow direction. It is evaluated by WP5 because it depends on parameter values (v2.3 §4.3: "compatibility is not a simple nominal-voltage match").

## F.5 Electrical connectivity and net templates

Connectivity is a hypergraph: nets are hyperedges over terminals (WP4A §7). Three levels are kept separate:

| Level | Entity | Purpose |
|---|---|---|
| Functional | PortBinding | Intent between stages ("DC link feeds inverter") |
| Electrical | NetInstance + NetMembership | Realised connectivity at terminal level |
| Physical (Part I/K) | SchNet, PCB net | Realisation in a schematic and on a board, mapped to topology nets |

Net templates are instantiated per composite instance and index value. Boundary terminals of a composite unify its internal nets with its parent's nets through union-find.

**Domain kinds and compatibility.** Domain kinds include DC_RAIL_POS, DC_RAIL_NEG, DC_MIDPOINT, SWITCHING_NODE, GATE_DRIVE, ANALOG_SENSE, THERMAL, NEUTRAL and PROTECTIVE_EARTH. The CV-03 matrix of WP4A §7.5.1 decides which kinds may share a net.

**Net identity after binding (OI-033, OPEN; S1 Q-06).** Rev 1.1 §8.5 refers to `sys/dclink[1]#P`, while §17.2 and N-05 refer to a unified `sys#DC1_P`. Revision 3.0 PROPOSES (DR-019) that unification creates an inter-stage net at the lowest common ancestor (`sys#DC1_P`), and that each pre-binding stage net becomes a *net alias* row pointing to it. Existing references then remain resolvable and parameters bound to the alias resolve to the unified net. The WP4A owner must decide.

## F.6 Topology instantiation

**Normative algorithm** (WP4A §16.5, extended with registry and port steps):

```text
function instantiate(R: DesignRevision, stage_path, topo_rev, configuration):
    require R.state == DRAFT                                    # I-8
    require topo_rev.state == PUBLISHED and hash(topo_rev) == topo_rev.structure_hash   # P2
    domains = resolve_index_domains(topo_rev, configuration)
    if any(d is UNKNOWN for d in domains): raise IDX_UNRESOLVED
    expand(topo_rev.root_type, stage_path)
    collect net-template members for every composite instance and index value
    union_find(members ∪ boundary links)                        # parent ↔ child nets
    for each set: create net_instance(name from highest-level template), memberships
    register entities (design objects, ports, nets) in platform.entity  # same transaction, RLS
    run CV-01..CV-12 (graph checks in WP4A code; expressions via I-6)
    persist findings; write lockfile B pin (stage, topo_rev, structure_hash,
                                            instantiated_structure_hash)
    emit BindablesCreated (I-2)

function expand(type, path):
    for slot in slots(type) ordered by ordinal:
        rule = eval3(slot.applicability, configuration)         # I-6 evaluator
        if rule == UNKNOWN: finding STRUCTURE_UNDETERMINED(path/slot); continue
        if rule == FALSE: continue
        for idx in indices(slot): create design_object(path/slot[idx]); expand(child, ...)
    for port_def in ports(type): create port_instance; resolve member terminals
```

**Hashes (PROPOSED in S1 §4.6, DR-020).**

| Hash | Covers |
|---|---|
| structure_hash | Canonical JSON of object types, slots, multiplicity, applicability ASTs, terminals, ports, port types, net templates, switching states, transitions and interlocks |
| content_hash | The whole package |
| instantiated_structure_hash | Sorted path-keyed records of objects, ports, nets, memberships and bindings, excluding UUIDs, so the hash is copy-invariant |

## F.7 Design objects and canonical paths

The path grammar is retained from AIB §5.3 (ABNF). Element classes are distinguished by sigil: `/` objects, `:` ports, `.` terminals, `#` nets. Index values are canonical domain values: A, B and C appear in paths, while display aliases such as U/V/W or L1/L2/L3 never do. Ordinals are never renumbered. Paths are compared byte-wise after NFC normalisation. Cross-revision comparison uses paths, not UUIDs (ID-7).

## F.8 Constraints shipped with topologies

| ID | Constraint (WP4A §11.4) | Scope | Severity |
|---|---|---|---|
| TC-01 | Port voltage compatibility: source V_dc interval ⊆ sink accepted interval | PORT_BINDING | HARD |
| TC-02 | Device current capability over envelope: i_peak ≤ i_rated(T_case)·k_i | CONTROLLED_SWITCH | HARD |
| TC-03 | 2L blocking voltage: V_block,rated·k_v ≥ max_E(V_dc,hi) + V_overshoot | position | HARD |
| TC-04 | NPC blocking: V_block,rated·k_v ≥ max_E(V_dc,hi/2 + ΔV_np) + V_overshoot | CONTROLLED_SWITCH, CLAMP_PATH | HARD |
| TC-05 | DC-link range for linear modulation: min_E(V_dc,lo)·k_mod ≥ V_LL,req·(1 + headroom) | stage | HARD |
| TC-06 | Phase-leg structural completeness | each leg | HARD |
| TC-07 | Switching-device compatibility (assigned type allowed; reverse conduction available) | position | HARD |
| TC-08 | NPC neutral-point balance: ripple_pp/2 ≤ ΔV_np,max | port DC_IN (3W) | HARD or SOFT |
| TC-09 | Permitted power-flow direction | PORT_BINDING | HARD |
| TC-10 | Isolation requirement IMPLIES barrier on path (`on_unknown: ACTIVATE`) | PORT_BINDING | HARD |
| TC-11 | Dead-time sufficiency: t_dead ≥ max t_off,max + t_skew + t_margin | stage | HARD |
| TC-12 | Switching-frequency preference | stage | PREFERENCE |

**Correction to WP4A TC-05 coefficients (PROPOSED, RC-031).** WP4A writes k_mod = 0.612 for SPWM and 0.707 for SVPWM. The exact linear-modulation coefficients relating V_LL,rms to V_dc are

$$k_{SPWM} = \frac{\sqrt{3}}{2\sqrt{2}} = 0.61237, \qquad k_{SVPWM} = \frac{1}{\sqrt{2}} = 0.70711 .$$

Packages must use the exact expressions. With the rounded 0.612 the SPWM minimum is 678.1 V instead of 677.7 V, an error of 0.06 %, but rounding inside a HARD constraint is not acceptable.

## F.9 Topology revisions and change classes

The change classes PATCH, MINOR and MAJOR are retained from WP4A §15.2, verified by structural diff, and an under-declared class is rejected. Frozen designs keep pointing at the old revision, which stays loadable forever. DEPRECATED and RETIRED block new use only. Upgrading creates a new DRAFT through the migrator, which uses identity path maps for unchanged slots and a shipped `path_map` for MAJOR revisions. It carries values where the (bindable, definition, context) key still exists and lists orphaned values (WP4A §15.3).

## F.10 Topology validation

| Code | Rule | Level | Severity |
|---|---|---|---|
| CV-01 | Every terminal is a member of at most one net (DB-enforced; "exactly one" is T-3 at freeze) | Instance | Error |
| CV-02 | Every required terminal connected or declared NC | Instance | Error (RELEASE), reported (WORKING) |
| CV-03 | Terminals on a net have compatible domain kinds | Template + instance | Error |
| CV-04 | Distinct expected potentials never share a net (rail short) | Template + instance | Error |
| CV-05 | Signal nets have exactly one driver and at least one receiver; analogue and digital outputs never join | Instance | Error |
| CV-06 | Every net lies in one isolation group; inter-group paths pass through an isolation-barrier object | Instance | Error |
| CV-07 | Port binding conformance, one-to-one roles, compatible power flows | Instance | Error |
| CV-08 | Structural completeness rules (e.g. required positions and reverse paths per leg) | Instance | Error |
| CV-09 | Net-template patterns resolve | Template | Error |
| CV-10 | Every signal terminal's reference terminal is connected in the same isolation group | Instance | Error |
| CV-11 | No dangling net (single non-boundary member) | Instance | Warning |
| CV-12 | NEUTRAL and PROTECTIVE_EARTH join only through a declared bonding object | Instance | Error |

**Switching-state validation.**

* At publication (schema level): the gate vector covers every controllable slot, and class PROHIBITED holds if and only if a hazard is set.
* Through the evaluator: every interlock holds for every VALID and TRANSITIONAL state, and every PROHIBITED state violates at least one interlock.
* Transitions: legal transitions pass through a dead-time state, and direct prohibited transitions (P ↔ N) are rejected (AIB §17.5).

## F.11 Netlist generation

Netlists are generated from the flattened nets for three purposes:

* simulation templates, as SPICE-like or tool-native element lists with probe references;
* EDA scaffolds (Part I), producing a netlist of topology positions whose components are filled from assignments;
* reviews, as a human-readable connectivity report.

**Rules.**

* Generation is deterministic: elements sort by path and nets by path.
* Every exported element carries its PEEP path as a property, so imports can map back.
* Parasitic elements (loop inductance, ESL) appear only where the simulation template declares them; they are never invented.
* An exported netlist is evidence of connectivity, not of electrical correctness (C-11).

## F.12 Topology-specific engineering methods

| Analysis key | 2L VSI method (WP4A §8.7) | 3L NPC method (WP4A §9.8) |
|---|---|---|
| DC_LINK_FEASIBILITY | `dc.min_voltage_2l` | `dc.min_voltage_3l` |
| DEVICE_CURRENT_WAVEFORMS | `wave.2l_carrier_based` (SPWM, SPWM_3H, SVPWM, DPWM) | `wave.npc3l_carrier_based` (PD/POD carriers) |
| DEVICE_VOLTAGE_STRESS | `stress.blocking_2l` | `stress.blocking_npc` |
| CONDUCTION_LOSS | `loss.conduction_generic` (shared) | shared |
| SWITCHING_LOSS | `loss.switching_generic` (shared; commutation voltage V_dc for 2L) | shared (commutation voltage V_dc/2 by commutation loop class) |
| THERMAL | `thermal.foster_network` | shared |
| DC_LINK_RIPPLE_CURRENT | `ripple.dc_current_2l` | `ripple.dc_current_3l` |
| NP_BALANCE | — | `np.balance_3l` |
| OUTPUT_FILTER | `filter.lc_standalone` (shared via port AC_OUT) | shared |

*Note (S4-NPCW, DR-079, PROPOSED):* the 3L NPC column is built in `methods.npc` 1.1.0 as own NPC methods rather than
shared ones (owner answer Q3 a, 2026-12-14): `wave.npc3l_carrier_based` (PD carriers only; POD is
MODEL_NOT_APPLICABLE), `loss.conduction_npc3l`, `loss.switching_npc3l` (V_dc/2 per commutation loop),
`loss.position_total_npc3l`, `thermal.foster_network_npc3l` (owner of SG-ET) and `ripple.dc_current_3l`. The frozen
2L kernels are unchanged.

## F.13 Worked model 1 — three-phase two-level VSI (`inv.vsi2l/3w`)

**Object hierarchy** (WP4A §8.1):

```text
inv.vsi2l.stage              COMPOSITE  topology root        ports DC_IN (DC_BUS_2W), AC_OUT (AC_3PH_3W), GATE_HI[p], GATE_LO[p]
├── leg[p]  p ∈ PHASE        slot → cell.halfbridge     (PHASE = {A,B,C} from configuration)
│   ├── S_hi                 slot → pos.switch  role CONTROLLED_SWITCH          (LEAF)
│   ├── S_lo                 slot → pos.switch  role CONTROLLED_SWITCH          (LEAF)
│   ├── D_hi   0..1          slot → pos.diode   role REVERSE_PATH_DIODE  when reverse_path_impl == DISCRETE
│   └── D_lo   0..1          slot → pos.diode   role REVERSE_PATH_DIODE  when reverse_path_impl == DISCRETE
├── C_dec   0..1             slot → pos.capacitor role DC_CAPACITOR
├── CS[p]   0..1 per phase   slot → sense.current role CURRENT_SENSOR
└── VS_DC   0..1             slot → sense.voltage role VOLTAGE_SENSOR
```

**Instance counts with PHASE = {A, B, C}, `reverse_path_impl` = CO_PACKED_DIODE and no optional elements** (S1 §4.3, derived from WP4A §8):

| Element | Count | Detail |
|---|---|---|
| Design objects | 10 | 1 stage, 3 legs, 6 switch positions |
| Virtual terminals | 56 | 30 on positions (HV, LV, CTRL, CTRL_REF, TH_CASE × 6); 21 leg boundary (P, N, MID, G_HI, GR_HI, G_LO, GR_LO × 3); 5 stage boundary (P, N, AC[A..C]) |
| Power nets | 5 | `#P` 7 members, `#N` 7, `#MID[A..C]` 4 each |
| Gate-drive nets | 12 | `#G_HI[p]`, `#GR_HI[p]`, `#G_LO[p]`, `#GR_LO[p]`, 2 members each |
| Memberships | 50 | 26 power + 24 gate |
| Terminals in no net | 6 | TH_CASE (thermal; NC or thermal nets per OI-034) |
| Ports | 8 | DC_IN, AC_OUT, GATE_HI[A..C], GATE_LO[A..C] |
| Switching states per cell | 4 | P, N (VALID); Z (TRANSITIONAL); SHOOT_THROUGH (PROHIBITED) |
| Stage vector states | 8 | 2³ combinations including zero vectors PPP and NNN, generated on demand, never stored |

**Membership check.** 56 terminals − 50 memberships = 6 unconnected terminals, which are exactly the TH_CASE terminals. With `reverse_path_impl` = DISCRETE, 6 `pos.diode` objects are added, giving 16 objects and 12 more memberships: `#P` 10, `#N` 10, `#MID[p]` 6. No new nets appear. This is a direct check of CV-04: an anti-parallel element never creates a net or shorts distinct potentials.

![D11 — Instantiated 2L VSI stage: flattened power nets with member counts. The 12 gate nets are omitted for readability.](../img/D11_2l_vsi.png){width=12.8cm}

**Switching cell (WP4A §12.2).** Interlock `NOT (S_hi == ON AND S_lo == ON)`. Transitions P → Z → N and N → Z → P with the sequence [off(current), wait(t_dead), on(next)]. A direct P ↔ N transition is prohibited.

## F.14 Worked model 2 — three-phase three-level NPC (`inv.npc3l/diode_clamped`)

**Object hierarchy** (WP4A §9.2):

```text
inv.npc3l.stage                  COMPOSITE topology root      ports DC_IN: DC_BUS_3W, AC_OUT: AC_3PH_3W, GATE_Sk[p] (12)
└── leg[p]  p ∈ PHASE            slot → cell.npc3l
    ├── S1, S2, S3, S4           slot → pos.switch   role CONTROLLED_SWITCH   position_class OUTER|INNER
    ├── Dc1, Dc2                 slot → pos.clamp    role CLAMP_PATH           clamp_impl = DIODE
    └── D1..D4  0..1 each        slot → pos.diode    role REVERSE_PATH_DIODE   when reverse_path_impl == DISCRETE
```

**Connectivity, verified device by device (WP4A §9.1):**

| Element | HV / cathode on net | LV / anode on net |
|---|---|---|
| S1 (outer upper) | P | X1[p] |
| S2 (inner upper) | X1[p] | MID[p] |
| S3 (inner lower) | MID[p] | X2[p] |
| S4 (outer lower) | X2[p] | N |
| Dc1 (upper clamp) | cathode X1[p] | anode NP |
| Dc2 (lower clamp) | cathode NP | anode X2[p] |

State O (S2, S3 on), positive current: NP → Dc1 → X1 → S2 → MID. Negative current: MID → S3 → X2 → Dc2 → NP. Both clamp the output to NP.

**Instance counts (three phases, no optional elements).**

| Element | Count | Detail |
|---|---|---|
| Design objects | 22 | 1 stage, 3 legs, 12 switch positions, 6 clamp positions |
| Virtual terminals | 114 | 60 on switch positions (5 × 12); 12 on clamps (A, K × 6); 36 leg boundary (P, NP, N, MID, G_S1…G_S4, GR_S1…GR_S4 × 3); 6 stage boundary (P, NP, N, AC[A..C]) |
| Power nets | 12 | `#P` 7, `#N` 7, `#NP` 10, `#X1[p]` 3 each, `#X2[p]` 3 each, `#MID[p]` 4 each (WP4A §9.4) |
| Gate-drive nets | 24 | 2 per switch position |
| Memberships | 102 | 54 power + 48 gate |
| Terminals in no net | 12 | TH_CASE of the 12 switch positions (114 − 102 = 12) |
| Ports | 14 (+1 optional) | DC_IN (DC_BUS_3W: P, NP, N), AC_OUT (AC_3PH_3W), 12 GATE_Sk[p]; NP_SENSE optional |
| Gate isolation groups per leg | 4 | S1 referenced to X1, S2 to MID, S3 to X2, S4 to N |

The clamp terminal set (A, K, and whether a thermal terminal exists on `pos.clamp`) is taken from the package; the count of 114 assumes A and K only (OI-034).

![D12 — Instantiated 3L NPC leg[p]: the clamp paths and the neutral point NP are explicit nets and objects, not attributes of a switch list.](../img/D12_npc.png){width=10.2cm}

**Switching cell (WP4A §12.3).**

| State | S1 | S2 | S3 | S4 | Output | Class |
|---|---|---|---|---|---|---|
| P | ON | ON | OFF | OFF | P | VALID |
| O | OFF | ON | ON | OFF | NP | VALID |
| N | OFF | OFF | ON | ON | N | VALID |
| PO_dead | OFF | ON | OFF | OFF | NP if i > 0, P if i < 0 | TRANSITIONAL |
| ON_dead | OFF | OFF | ON | OFF | N if i > 0, NP if i < 0 | TRANSITIONAL |
| ALL_OFF | OFF | OFF | OFF | OFF | N if i > 0, P if i < 0 | TRANSITIONAL (shutdown) |
| S1+S3 | ON | — | ON | — | — | PROHIBITED (DC_CAPACITOR_SHORT) |
| S2+S4 | — | ON | — | ON | — | PROHIBITED (DC_CAPACITOR_SHORT) |
| S1 on, S2 off | ON | OFF | — | — | — | PROHIBITED (UNEQUAL_VOLTAGE_SHARING) |
| S4 on, S3 off | — | — | OFF | ON | — | PROHIBITED (UNEQUAL_VOLTAGE_SHARING) |

Interlocks: NOT(S1 AND S3), NOT(S2 AND S4), S1 IMPLIES S2, S4 IMPLIES S3. Fault shutdown turns the outer devices off first, then the inner ones after t_seq. This sequence constraint is visible to firmware requirements (Part J) and fault-injection tests (Part L).

**What changes from 2L and what stays common (WP4A §9.9).** The tables, the instantiation engine, the evaluator, the loss and thermal methods and the output-filter binding (AC_3PH_3W) are unchanged. The package data differs: cell type, NP rail, internal clamp nodes, the 3W port type, the state table, TC-04/TC-08 and the NP-balance method. The difference is data only, which is exactly the platform-independence requirement.
