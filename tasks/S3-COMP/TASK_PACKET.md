# S3-COMP — task packet (component library, assignments, lockfile section D, read-through, P-16)

| Field | Value |
|---|---|
| Task | S3-COMP: component library (`comp.*`), manual reviewed datasheet entry, curves, assignment service with multiplicity, lockfile section D, read-through of spec facts as DATASHEET parameter values, TC-03 on the six switch positions (P-16) |
| Packet status | Revision 0.1 **PROPOSED** (Claude, 2026-12-09). Not approved. Row 3 of `tasks/S3-entry/S3_PLAN_AND_PACKET.md`; the open questions S3-Q2, S3-Q3, S3-Q5 are built to their recommended option (a) and stay PROPOSED (`DECISIONS.md`) |
| Branch | `task/S3-COMP`, stacked on `task/S3-PLAN` (0c9d556) |
| Author / reviewer / approver | Claude / independent Claude agent (DR-061) / Owner |
| Sources | Rev 3.0 H_components_bom H.2 (taxonomy, typed test conditions), H.3 (identity, datasheet, status lifecycle), H.4, H.6; C_architecture MOD-07 (data owned, errors MISSING_COMPONENT_DATA / OUT_OF_MODEL_RANGE, lifecycle), MOD-05 MM-05.09; B_concepts B.8 (ComponentRevision, ComponentAssignment, read-through, NOT_SETTABLE DATASHEET), B.164 (TC-03 UNKNOWN without a component); D_methods_framework D.3.2 (binds `child:slot`), D.8 (curves: typed axes, interpolation, extrapolation FORBIDDEN by default); E_parameters E.4 row `pos.switch.v_block_rated`; F_topology TC-03; G_methods G-07…G-11 (data requirements); M_data `wp2.lockfile_component_pin`; N_contracts I-10; S_roadmap S.3 "S3"; T_governance OD-08; `contracts/schemas/domain/lockfile.schema.json` section D; register OI-070 (P-16, S1 T2-06), OI-063, OI-074 (renumbered OI-080 by S3-PLAN after the S2-ST merge) |

## 0. Review contract

As `tasks/README.md` (EWO §8.3). Independent review findings `PR-S3COMP-nnn`; author self-findings `CL-S3COMP-nnn`.

## 1. Scope

| In | Out |
|---|---|
| MM-07.01 registry: manufacturer, component (manufacturer + normalised MPN), ordering-code aliases, component revision (component + spec revision), datasheet record (sha256, retrieval date, source URL, revision label; no PDF stored) | MM-07.05 lifecycle and sourcing snapshots; MM-07.06 selection (S3-SEL); package/footprint/pin maps (S6) |
| MM-07.02 manual, reviewed entry through the API only (S3-Q5 a): every entered fact starts REVIEW_REQUIRED; VERIFIED_FROM_DATASHEET only by a human, with a datasheet page; CHARACTERIZED with an evidence reference; APPROVED_FOR_DESIGN for a locked revision whose facts and curves are all verified | AI extraction and the dual-extraction gate (H.3 REV §10.3): S9 with the other AI use cases |
| MM-07.03 normaliser: units parsed and converted to the canonical unit of the fact key; typed test conditions (T_j, T_c, V, I, R_g, f, V_GE …) with min/typ/max designator | Unit-library extension (var etc.) |
| MM-07.04 curve store: typed axes with units and interpolation (LINEAR, LOG), rectilinear grid, extrapolation FORBIDDEN by default (CLAMP or LINEAR only by declaration), source page/figure, digitisation method and uncertainty; an out-of-range query is OUT_OF_MODEL_RANGE without a value | Parquet artefacts (curves are canonical JSON rows); SPLINE interpolation |
| MM-05.09 assignment service: a locked component revision assigned to a leaf design position whose slot role accepts the component type, with a multiplicity (OD-08 a / S3-Q3 a: equal current sharing); DRAFT edits with If-Match, refused on frozen revisions | Explicit per-device objects (OD-08 b), asymmetric sharing |
| Lockfile section D (I-10): one pin per assignment with the component revision reference, multiplicity and content hash; freeze P1 checks it; RELEASE needs APPROVED_FOR_DESIGN (H.3); verify/replay recompute the content hashes, a mismatch quarantines the revision with a security event (as S2-ST) | Plan document version 3 (D reaches runs through the input snapshot, decision C-04) |
| Read-through: a parameter definition may declare `read_through` (a spec fact, designator, conditions, parallel combination, or the multiplicity); a run binds it at the assigned position with provenance DATASHEET, its source naming the component revision and content hash; assignment without the fact → MISSING_COMPONENT_DATA; no assignment → UNKNOWN (B.164); methods read it through the `child:<slot>` bind (D.3.2) | Curve read-through into kernels (S3-LOSS reads curves with `peep.components.ports.curve`) |
| P-16 / OI-070: TC-03 in `topo.inverters` 2.6.0, instantiated per CONTROLLED_SWITCH position (OBJECT scope) and evaluated on all six switches of the reference inverter with FIXTURE devices | Derating rule packages (`rules.derating`): k_v is an entered stage parameter with a validity range |
| FIXTURE devices (S3-Q2 a): IGBT switch with conduction and switching-energy curves and Foster data, diode, DC-link capacitor with ESR, magnetic core — illustrative, from the worksheet FIXTURE models; labelled FIXTURE; fictitious manufacturer and part numbers | Real devices, real manufacturers, standard values |
| HTTP API for all of the above, OpenAPI file equal to the served schema | UI screens |

## 2. Acceptance criteria

1. Library identity per H.3: a component is unique per (manufacturer, normalised MPN); an ordering code maps to one component; a component revision is unique per (component, spec revision) and names its datasheet record (sha256, retrieval date, source URL). Another tenant sees none of it (forced RLS).
2. A spec fact stores value, canonical unit, min/typ/max designator, typed test conditions (each a number with a unit of the right dimension) and a datasheet source with page; a fact in a unit of the wrong dimension, an untyped condition or a free-text condition is refused.
3. Status lifecycle per H.3: manual entry gives REVIEW_REQUIRED; VERIFIED_FROM_DATASHEET only by a human actor (an AI actor is refused), never set automatically; CHARACTERIZED needs evidence; APPROVED_FOR_DESIGN only for a LOCKED revision with every fact and curve verified or characterised, never for FIXTURE data; illegal transitions refused.
4. Immutability: facts and curves are insert/delete only while the revision is OPEN; a LOCKED revision's content cannot change (database triggers); review records are insert-only; the content hash is fixed at lock.
5. Curves per D.8: typed axes and units, LINEAR/LOG interpolation exact on grid points and bilinear between; a query outside the grid with the default policy FORBIDDEN gives OUT_OF_MODEL_RANGE and no value; CLAMP / LINEAR only when declared, still flagged.
6. Assignment (MM-05.09): a locked revision on a leaf position whose slot role accepts the component type, multiplicity ≥ 1, current sharing EQUAL; wrong role, open revision, unknown path refused; If-Match checked; refused on a frozen revision; copied with a draft copy and part of the content hash.
7. Lockfile section D lists exactly the assignments with reference, multiplicity and content hash; the lockfile hash covers it; revisions without assignments keep their hash; P1 finds a D pin that differs from the assignments or from the library content; RELEASE P1 needs APPROVED_FOR_DESIGN; WORKING lists unapproved parts.
8. Replay verifies section D: a changed fact of a pinned revision (direct database change) gives INTEGRITY_FAILURE, quarantine and a SECURITY audit event; an unchanged revision reproduces.
9. Read-through: a run binds a read-through definition at the assigned position with the fact value (× / ÷ multiplicity where declared) and source DATASHEET with the component revision and content hash; an assignment without the fact gives MISSING_COMPONENT_DATA (method output and rule), no assignment gives UNKNOWN; a method input bound through `child:<slot>` reads it.
10. P-16: TC-03 instantiated on the six switch positions of the reference inverter (FIXTURE IGBT) gives six results, PASS with the expected margin; a FIXTURE device with a lower rating gives FAIL on its positions; an unassigned position gives UNKNOWN; the verdict's coverage no longer lists TC-03.
11. FIXTURE devices load through the API and carry exactly the facts and curves listed in `RESULT_r1.md` §FIXTURE; every value is labelled FIXTURE with its worksheet origin.
12. `PEEP_REQUIRE_DB=1 pytest -q` and ruff pass; the OpenAPI file equals the served schema; runs stored before this task replay unchanged.
13. RESULT report with requirement checklist, self-check and mutation check; independent review until ACCEPT (not the author's step).

## 3. Risks

- Content hashes of existing revisions must not change: section D, assignments and position rule instances enter documents only when present.
- Plan and input hashes of existing runs must not change: read-through adds bindings only where assignments exist.
- A parallel fix branch of S3-PLAN may touch `runs.py` / `planner.py`: changes there are kept to the read-through call in `gather_inputs`, the `child:` bind and the coverage of position instances.
- Migration numbers: S2-ST used 0014, a parallel fix branch may add 0015; this task uses 0016.
