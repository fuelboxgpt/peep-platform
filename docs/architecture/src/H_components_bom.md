# Part H — Component intelligence and BOM engineering

## H.1 Module specifications

### MOD-07 Component Intelligence — see C.12. MOD-08 BOM Engineering:

| Field | Specification |
|---|---|
| Purpose | A structured, revisioned BOM as an engineering object linked to component assignments, schematic symbols and the design revision (v2.3 §15.5) |
| Responsibilities | Generate BOM lines from assignments and schematic symbol instances; quantity rules; refdes groups; alternates; variant effectivity; validation (schematic ⇄ BOM, lifecycle, sourcing); comparison; BOM revision lifecycle; procurement snapshots |
| Internal components | MM-08.01 BOM generator · MM-08.02 Effectivity engine · MM-08.03 Alternate manager · MM-08.04 BOM validator · MM-08.05 BOM diff · MM-08.06 Sourcing snapshot importer · MM-08.07 Export (CSV, IPC-2581 BOM section, ERP) |
| Inputs | Component assignments (MOD-05 DS), symbol instances and refdes (MOD-09), component revisions (MOD-07), variant configuration |
| Outputs | BOM revision with lines; validation report; diff report; exports |
| Data owned | `bom.bom`, `bom_revision`, `bom_line`, `bom_line_refdes`, `bom_alternate`, `bom_effectivity`, `bom_validation_finding`, `sourcing_snapshot_ref` |
| Dependencies | MOD-07, MOD-05, MOD-09, MOD-14 |
| Interfaces | I-14 (new): `generate_bom(rev, bom_kind)`, `validate_bom`, `diff_bom(a, b)`, `approve_alternate` |
| Error handling | `BOM_SCHEMATIC_MISMATCH`, `PART_NOT_APPROVED_FOR_DESIGN`, `LIFECYCLE_BLOCKED` (OBSOLETE in released BOM), `EFFECTIVITY_CONFLICT` |
| Lifecycle | BOM revision follows its design revision (CONTENT kind); kind ENGINEERING / PROTOTYPE / RELEASED / AS_BUILT |
| Performance | 5,000-line BOM generated in < 5 s |
| Security | Sourcing data subject to provider licence (no redistribution beyond terms) |
| Verification | T-BOM-01…10 (H.11) |

## H.2 Component taxonomy

| Class | Examples | Mandatory typed attributes (spec facts) | Curves (artefacts) |
|---|---|---|---|
| Power semiconductor | IGBT module, SiC/Si MOSFET, diode, thyristor | V_CES/V_DS,max, I_C nominal at T_c, V_CE(sat)/R_DS(on) min/typ/max at T_j, Q_g, V_GE(th), T_j,max, R_th,jc, short-circuit withstand, package | V_CE(I_C, T_j), E_on/E_off/E_rr(I, V, T_j, R_g), Z_th(t), SOA |
| Capacitor | Film, electrolytic, ceramic | C/tolerance, V_rated (DC/AC), ripple current at f/T, ESR(f, T), ESL, temperature range, lifetime basis | ESR(f, T), ripple derating, life model |
| Magnetic | Core, inductor, transformer | Material, A_e, l_e, V_e, A_w, AL, B_sat(T), μ_r(B, T), insulation class | Core loss (f, B, T), B-H, permeability roll-off |
| Gate driver | Isolated driver | Output current, UVLO, propagation delay and skew, CMTI, isolation rating, DESAT, fault reporting | — |
| Sensor | Current, voltage, temperature | Range, accuracy, bandwidth, offset/drift, isolation, response time | Error vs temperature |
| Controller | MCU/DSP | Core, clock, memory, peripheral counts (detailed in the Part J capability model), temperature grade | — |
| Protection | Fuse, breaker, contactor, varistor | Rated current/voltage, I²t (pre-arcing, total clearing at voltage), breaking capacity | Time-current curves |
| Interconnect / mechanical | Connector, busbar, heatsink, fan | Current rating, pitch, creepage data, R_th, airflow curve | R_th vs airflow |

**Typed test conditions (REV §8.1).** Every spec fact stores its conditions as typed fields (T_j, T_c, V, I, R_g, f, V_GE) plus the min/typ/max designator. A loss method can then query "E_on at T_j = 150 °C, R_g = 2 Ω" deterministically.

## H.3 Manufacturer, MPN, datasheet and document revisions

**Identity.**

* `component` = (manufacturer_id, normalised MPN). Ordering-code aliases map to one component.
* `component_revision` = (component, spec_revision): a new datasheet revision or a characterisation update creates a new component revision.
* `datasheet` stores the PDF in the object store (sha256, retrieval date, source URL) with an internal revision label.

Each spec fact links to the datasheet revision, page, table or figure, and region (bounding box). Vendor PDFs are not redistributed beyond licence terms (REV §8.1).

**Status lifecycle of a spec fact (v2.3 §6.3):**

| Status | Meaning |
|---|---|
| UNPARSED | Not yet extracted |
| EXTRACTED | Extracted by a parser or AI; provisional |
| REVIEW_REQUIRED | Awaiting review |
| VERIFIED_FROM_DATASHEET | Engineer confirmed against the source region |
| CHARACTERIZED | Measured by lab, with evidence |
| APPROVED_FOR_DESIGN | Component revision approved for selection |

Only APPROVED_FOR_DESIGN revisions can be assigned in a design intended for RELEASE freeze. In DRAFT, others are allowed but flagged.

**Dual extraction for critical fields (REV §10.3).** Voltage rating, current rating, R_th,jc and the switching-energy reference points are extracted by two independent methods: AI plus a rule-based parser, or AI plus manual entry. Disagreement blocks automatic acceptance.

## H.4 Electrical, thermal, mechanical, lifecycle and sourcing properties

| Group | Stored as | Example |
|---|---|---|
| Electrical | spec facts + curves | R_DS(on),max = 9.5 mΩ at T_j = 175 °C (FIXTURE) |
| Thermal | spec facts (R_th) + Foster pairs | R_th,jc = 0.09 K/W |
| Mechanical / package | package entity (outline, mass, mounting torque, footprint references) | 62 mm module (FIXTURE) |
| Lifecycle | `lifecycle_event` (ACTIVE, NRND, LAST_TIME_BUY, OBSOLETE) with source and date | — |
| Sourcing | `sourcing_snapshot` (provider, timestamp, price breaks, stock, lead time, licence terms) | Time-stamped, never a component truth (v2.3 §15.5) |
| Compliance | RoHS/REACH declarations, safety approvals with certificate refs | — |
| Firmware-relevant | Driver delay, ADC sensor gain/offset, comms protocol | Consumed by Part J |

## H.5 Component selection — derivation from topology, stresses and constraints

![D14 — Component selection and BOM workflow. Hard screening precedes ranking, and every rejection is recorded.](../img/D14_component_bom.png){width=17.0cm}

**Algorithm (PROPOSED; v2.3 §6.4, REV §16.1).**

```text
function select_components(R, role_instance):                 # e.g. leg[*]/S_* role CONTROLLED_SWITCH
    E   = envelope contexts of R
    S   = stress_envelope(role_instance, E)                    # from methods G-04/G-07/TC inputs:
                                                               #   V_block_req = max_E(V_dc,hi)+V_os
                                                               #   I_pk, I_rms per context, T_amb, dv/dt
    D   = derating_rules(R.lockfile, role)                     # rules.derating@ver: k_v, k_i, ΔT_j margin
    req = combine(S, D)                                        # requirement vector with sources
    C0  = library.query(role.allowed_types, status=APPROVED_FOR_DESIGN)
    C1  = [c for c in C0 if hard_screen(c, req)]               # voltage class, current at T_c,
                                                               # package, temp grade, isolation, lifecycle
    record rejected (C0 - C1) with violated rule IDs
    for c in C1:                                               # full evaluation per candidate
        R_c = candidate_draft(R, role_instance, c)             # scratch evaluation scope
        run plan(SG-ET, losses, TC-02/03/07, T_j limit) over E
        results[c] = constraint results + objectives (loss@profile, T_j margin, cost snapshot)
    F = [c for c in C1 if all HARD PASS in all required contexts]
    P = pareto_front(F, objectives)
    return SelectionReport(req, rejected, evaluated=results, pareto=P)   # → DesignDecision (human)
```

**Scratch evaluation scope.** Candidate evaluation never mutates the design revision. Results are stored as RECORD-kind `candidate_evaluation` rows linked to a selection report and to the knowledge versions used. Selecting a candidate is a command that creates a component assignment in DRAFT, with the decision record attached.

**Worked example.** Role CONTROLLED_SWITCH for `sys/inverter[1]/leg[*]/S_*` at V_dc ∈ [650, 800] V (FIXTURE envelope), 100 kW, PF 0.95:

* V_block,req = 800 V + overshoot; with an illustrative k_v = 0.8 this requires V_rated ≥ (800 + V_os)/0.8, so a 1,200 V class device;
* Î = 207.1 A at OP-005, more at OI-002's kVA and overload (TBD);
* 650 V devices are rejected at the hard screen (TC-03 violation recorded);
* surviving 1,200 V candidates are evaluated through SG-ET;
* a candidate whose T_j exceeds T_j,max − ΔT_margin in any required context is rejected;
* the Pareto front over (total loss at OP-005, T_j margin, cost snapshot) goes to the engineer.

Every number above the screen comes from the methods of Part G, never from a person typing it in.

## H.6 Derating, margins and validation of components

Derating rules are knowledge (`rules.derating@ver`) with sources and editions: company rules, a customer standard, or a published guideline named with its edition. A rule has a scope (role, technology), a quantity, a factor or offset, and conditions (temperature, altitude). Margins are reported per context as constraint margins.

**Component validation states.**

| State | Meaning |
|---|---|
| Candidate | In a selection report |
| Selected | Design decision approved |
| Approved for design | Component revision qualified in the library |
| Physically verified | Incoming inspection or characterisation evidence (MOD-13) |

Selection does not equal validation (v2.3 §6.4).

## H.7 BOM hierarchy and revisions

**Data model.**

| Entity | Key attributes | Rules |
|---|---|---|
| `bom` | id, design_revision_id, bom_kind (ENGINEERING, PROTOTYPE, RELEASED, AS_BUILT), assembly root path | One ENGINEERING BOM per design revision; RELEASED BOM only for a FROZEN revision with release record |
| `bom_item` (assembly node) | id, bom_id, parent_item_id, item_type (ASSEMBLY, SUBASSEMBLY, PCBA, PART, MATERIAL), design_object_id (optional), electrical_design_id (for PCBA) | Tree; parent in same BOM (composite FK) |
| `bom_line` | id, bom_item_id, component_revision_id, quantity (NUMERIC), unit (EA, m, kg), quantity_rule (FIXED, PER_REFDES, PER_PARALLEL_COUNT, FORMULA_REF), source (ASSIGNMENT, SCHEMATIC, MANUAL), status | Exactly one source |
| `bom_line_refdes` | bom_line_id, refdes, symbol_instance_id (MOD-09) | Refdes unique per PCBA; quantity = count(refdes) when rule PER_REFDES |
| `bom_alternate` | bom_line_id, alternate_component_revision_id, approval_record_id, scope (ALL, VARIANT), impact_review_ref | Alternate approval requires electrical, thermal, mechanical, firmware and compliance review (v2.3 §6.6) |
| `bom_effectivity` | bom_line_id, variant_predicate (AST), serial/date range (AS_BUILT) | Predicate evaluated with the variant configuration |
| `sourcing_snapshot` | provider, retrieved_at, MPN, price breaks, stock, lead time | Never immutable truth; time-stamped |

**Hierarchy example (bounded inverter-stage subsystem, illustrative):**

```text
ASSY-INV-STAGE (assembly)                       design object sys/inverter[1]
├── PCBA-GATE-DRIVE (PCBA, electrical design ED-GD rev C)
│   ├── U1..U6  gate driver   comp:mfrX:GD123#ds-2026-02   qty 6 (PER_REFDES)
│   ├── R1..R12 gate resistor comp:mfrY:RG2R2#r3            qty 12
│   └── …
├── PWR-MOD  ×3  half-bridge module comp:mfrZ:HB1200#ds-a   qty 3 (PER_PARALLEL_COUNT × legs)
├── HEATSINK-1   comp:…                                     qty 1
└── L_OUT[A..C] output inductor (custom magnetic, spec MAG-L300)  qty 3
```

## H.8 Quantities, reference designators, variant and effectivity

* **Quantity rules.** PER_REFDES (schematic-driven), PER_PARALLEL_COUNT (from the component assignment multiplicity, OD-08 parallel devices), FIXED and FORMULA_REF (a method output, for example capacitor count from G-03).
* **Refdes.** Owned by the electrical design (MOD-09). The BOM references symbol instances, never free text.
* **Effectivity.** A variant predicate in the evaluator language, for example `config.output_wiring == '4W'` for the neutral-leg parts. Evaluation is three-valued: an UNKNOWN configuration gives effectivity UNKNOWN and blocks BOM release (`EFFECTIVITY_CONFLICT`).

## H.9 Procurement snapshots, cost and availability

Sourcing data enters as time-stamped snapshots from a provider adapter (Nexar/Octopart, DigiKey, Mouser APIs, licence-dependent; REV §8.4) or by manual import. Cost roll-up is a method (`bom.cost_rollup`) reading the snapshot chosen by the user, with date and currency recorded. A cost difference between two BOM revisions separates "design change" from "price change" by comparing with the same snapshot.

## H.10 BOM comparison, change impact, engineering approval and release

**Diff (MM-08.05).** Lines are matched by (bom_item path, refdes set). Each change is classified as ADDED, REMOVED, QTY_CHANGED, PART_CHANGED (same role, different component revision), ALTERNATE_CHANGED or EFFECTIVITY_CHANGED. A PART_CHANGED line triggers the impact query of Part P: affected methods (losses, thermal), schematic symbol and pin compatibility, PCB footprint, firmware parameters (driver delays) and tests.

**Validation rules (MM-08.04).**

| Rule | Finding |
|---|---|
| Every schematic symbol instance with a component has exactly one BOM line refdes, and vice versa (except DNP) | BOM_SCHEMATIC_MISMATCH |
| Every assigned design object of role with `bom_required` has a line | ASSIGNMENT_NOT_IN_BOM |
| Component revision status APPROVED_FOR_DESIGN for RELEASED BOM | PART_NOT_APPROVED_FOR_DESIGN |
| No OBSOLETE lifecycle in RELEASED BOM without waiver | LIFECYCLE_BLOCKED |
| Alternates have approval records | ALTERNATE_UNAPPROVED |
| Effectivity predicates resolve to T/F for every released variant | EFFECTIVITY_CONFLICT |

**Approval and release.** A BOM revision is part of its design revision's content. Releasing the design revision (a release record) releases its BOM. A RELEASED-kind BOM is generated at release and is immutable. AS_BUILT BOMs are created per serial range from manufacturing data and reference the released BOM.

## H.11 BOM acceptance tests

| ID | Test | Expected |
|---|---|---|
| T-BOM-01 | Generate BOM from 6 assignments + gate-drive schematic | Lines and refdes match; quantities per rule |
| T-BOM-02 | Remove a symbol in schematic | BOM_SCHEMATIC_MISMATCH until regenerated |
| T-BOM-03 | Change component revision of S_* | PART_CHANGED; impact report lists loss, SG-ET, TC-03, footprint, driver timing, tests |
| T-BOM-04 | Release with an OBSOLETE part | LIFECYCLE_BLOCKED unless an approved waiver exists |
| T-BOM-05 | Alternate without approval | ALTERNATE_UNAPPROVED |
| T-BOM-06 | 4W effectivity on 3W variant | Neutral-leg lines excluded |
| T-BOM-07 | UNKNOWN configuration option | EFFECTIVITY_CONFLICT blocks release |
| T-BOM-08 | Diff two BOM revisions with the same price snapshot | Cost delta attributed to design change only |
| T-BOM-09 | Edit RELEASED BOM | Rejected REVISION_FROZEN |
| T-BOM-10 | AI proposes an alternate | Stored as proposal only; cannot set approval |
