# Task brief — S4-TOPO — Three-level NPC and split DC link as packages (no core code change)

| Field | Value |
|---|---|
| Stage | S4 (third task, after S4-QC and S4-LOUT) |
| Branch | `task/S4-TOPO` from `main` (after `task/S4-PLAN` is merged) |
| Written by | the lead acting as stage-planner (Opus), 2026-12-12 — see `tasks/S4-entry/S4_PLAN.md` |
| Built by / reviewed by | builder (Opus) / task-reviewer (Opus), each in its own chat or agent |
| Register ID ranges | DR-077; OI-157…161; RC-157…161; no migration (0026 only if the owner allows it) |
| Package versions | topo.cells **1.5.0**, topo.inverters **2.15.0** (inv.vsi2l/3w stays 1.14.0 byte-for-byte; new `inv.npc3l/diode_clamped` **1.0.0**), topo.dclinks **1.2.0** (new `dcl.split` **1.0.0**), params.core **1.7.0** (NPC configuration only). None used on `789e54d` (checked: `ls packages/fixtures`) |
| Brief status | **OWNER DECISIONS ANSWERED (2026-12-12)**: all questions option (a), card "Accept all recommended" |

## 1. Scope

**Why.** S4 must show that a new topology is added as knowledge only (S_roadmap §S4 exit gate: "NFR-010 demonstrated:
new topologies added without core code change"). F.14 gives one complete second topology: the three-phase three-level
diode-clamped NPC. It needs a DC source with a neutral point, which is the split DC link (`dcl.split`, DC_BUS_3W).

**Built** (to the recommended answers of §3; changes if an answer differs):

1. `topo.cells` 1.5.0: new leaf `pos.clamp` (role CLAMP_PATH, terminals A and K only, Q5 a) and new composite
   `cell.npc3l` with slots S1…S4 (`pos.switch`, `position_class` OUTER/INNER), Dc1, Dc2 (`pos.clamp`,
   `clamp_impl = DIODE`), D1…D4 `0..1` (`pos.diode`, when `reverse_path_impl == DISCRETE`); internal nets X1, X2, MID
   and the leg terminals P, NP, N, MID, G_S1…G_S4, GR_S1…GR_S4 — exactly F.14 "Connectivity, verified device by device".
   Switching states P, O, N (VALID), PO_dead, ON_dead, ALL_OFF (TRANSITIONAL), the four PROHIBITED rows, and the
   interlocks NOT(S1 AND S3), NOT(S2 AND S4), S1 IMPLIES S2, S4 IMPLIES S3 (F.14 "Switching cell").
2. `topo.inverters` 2.15.0 = 2.14.0 plus topology `inv.npc3l/diode_clamped` 1.0.0: stage `inv.npc3l.stage` with
   `leg[p]` → `cell.npc3l`, ports DC_IN (DC_BUS_3W: P, NP, N), AC_OUT (AC_3PH_3W), 12 GATE_Sk[p], NP_SENSE optional
   (F.14 "Ports 14 (+1 optional)"). Method bindings in this task: OUTPUT_FILTER (`filter.lc_standalone` via AC_OUT,
   F.12 "shared") only. THERMAL, CONDUCTION_LOSS and SWITCHING_LOSS wait for S4-NPCW (they need the NPC waveform
   method, and switching loss uses V_dc/2 per commutation loop, F.12); 3L-specific bindings come with S4-NP.
3. `topo.dclinks` 1.2.0 = 1.1.0 plus `dcl.split` 1.0.0 (to Q4): a DC link stage that offers a DC_BUS_3W port with an
   explicit NP net.
4. DC_BUS_3W conformance (F.1 PortDef row: "DC_BUS_3W conforms to DC_BUS_2W with NP NC on the 2W side"), to Q8.
   Today port binding refuses any pair whose member roles differ (`src/peep/design_model/structure.py` bind_ports:
   PORT_TYPE_INCOMPATIBLE "member roles do not map one-to-one"), so a 2W↔3W binding cannot be done as packages only.
   Recommended (Q8 a): `dcl.split` offers both a DC_BUS_3W port (P, NP, N) and a DC_BUS_2W port (P, N) on the same
   terminals; a 2L inverter binds to the 2W port, an NPC inverter to the 3W port; an NPC binding to `dcl.2w` is refused
   with PORT_TYPE_INCOMPATIBLE (as today). The general conformance rule in the binding code is left for a core task.
5. `params.core` 1.7.0: the NPC configuration definitions the applicability ASTs read (`reverse_path_impl`,
   `clamp_impl`) on `cell.npc3l` / `inv.npc3l.stage`; no numeric data.
6. Builder scripts `tools/packages/build_s4topo_packages.py` (start from the published previous versions; no copy of
   unchanged versions).
7. A FIXTURE NPC reference design (sys root → `dcl.split` → `inv.npc3l`) built in tests through the public API (Q6).
8. The NFR-010 guard (Q7): a test/CI check that this task's change set touches no file under `src/` or `migrations/`.

**Source clauses** (quoted): F.14 object hierarchy, connectivity table, instance-count table, switching-cell table and
interlocks; F.1 TopologyVariant (`diode_clamped`, `active_npc`), ObjectType (`pos.clamp`, `cell.npc3l`), PortDef
(DC_BUS_3W conformance); F-intro "No topology-specific application code is permitted. The test is WP4A AT-01";
F.14 note "The clamp terminal set (A, K, and whether a thermal terminal exists on `pos.clamp`) is taken from the
package; the count of 114 assumes A and K only (OI-034)"; S_roadmap §S4 tests "NPC counts (22/114/12+24/102/14, F.12)".

## 2. Acceptance criteria

| AC | Criterion (testable) | Source |
|---|---|---|
| AC-1 | Instantiating `inv.npc3l/diode_clamped` 1.0.0 with PHASE = {A,B,C}, `reverse_path_impl` = CO_PACKED_DIODE and no optional elements gives 22 objects, 114 terminals, 12 power nets (`#P` 7, `#N` 7, `#NP` 10, `#X1[p]` 3, `#X2[p]` 3, `#MID[p]` 4), 24 gate nets, 102 memberships (54 + 48), 14 ports, 12 terminals in no net (exactly the 12 TH_CASE) | F.14 counts |
| AC-2 | Every device's HV/LV (K/A) terminal is on the net the F.14 connectivity table names | F.14 connectivity |
| AC-3 | With `reverse_path_impl` = DISCRETE, D1…D4 appear per leg and no new net appears (CV-04) | F.14 hierarchy; F.13 membership check |
| AC-4 | The switching-state table and the four interlocks are stored as in F.14; the switching check refuses S1+S3, S2+S4, S1-without-S2, S4-without-S3 with the stated hazard | F.14 switching cell |
| AC-5 | (Q8 a) A 2L design binds to the DC_BUS_2W port of `dcl.split` and an NPC design to its DC_BUS_3W port; an NPC design binding to `dcl.2w` is refused with PORT_TYPE_INCOMPATIBLE | F.1 DC_BUS_3W conformance; structure.py bind_ports |
| AC-6 | inv.vsi2l/3w 1.14.0 and every earlier package file are byte-identical; old designs replay REPRODUCED | DR-062; S4-LOUT KB-1 precedent |
| AC-7 | The change set touches no file under `src/` or `migrations/` (guard test green) | NFR-010; S_roadmap §S4 exit |
| AC-8 | Full suite passes once; every shared test fails on its planted defect | `tasks/README.md` DR-074 |

## 3. Owner decisions — asked as one question card BEFORE the task is built

| Q | Question in plain words | Options (recommended first) | Impact of each | Owner answer (date) |
|---|---|---|---|---|
| Q1 | The roadmap names two NPC variants and T-type, but the architecture only describes the diode-clamped NPC. Which do we build now? | (a) diode-clamped NPC now; active NPC and T-type in a later S4 task (S4-VAR) once their structure is agreed; (b) diode-clamped and active NPC now; (c) all three now | (a) small, fully sourced, one review; (b)/(c) bigger task and needs Q2's answer for the unsourced variants || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |
| Q2 | For active NPC and T-type there is no structure in our sources. Where should it come from? | (a) I draft it from the standard textbook circuits, marked PROPOSED with a reconciliation row each, and you approve the drawing before it is built; (b) you give me a reference schematic first; (c) leave them out of S4 and record the scope change | (a) keeps S4 on time, needs one extra review of the drawing; (b) most certain, waits for you; (c) S4 exit is narrower than the roadmap || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |
| Q3 | The package loader crashes if a cell is listed before a part it connects to (known issue OI-155). The NPC cell meets this. How do we handle it? | (a) a small separate loader fix first (two-pass loading), then this task; (b) work around it by file order again in this task; (c) fix the loader inside this task | (a) keeps this task "packages only" for the NFR-010 proof, one more small PR; (b) no code change but the weakness stays; (c) mixes a code change into the proof task || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |
| Q4 | What should the split DC link contain? | (a) two capacitor bank positions (top and bottom) and an explicit neutral-point net, nothing else; (b) the same plus optional balancing-resistor positions | (a) minimal and matches what S4-NP needs; (b) adds positions with no method using them yet || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |
| Q5 | Should the clamp diode position have a case-temperature terminal? | (a) no, anode and cathode only, as the architecture's counts assume; (b) yes, add a thermal terminal | (a) counts match the architecture (114 terminals); (b) 120 terminals and 18 unconnected, architecture counts need a correction row || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |
| Q6 | Do we add an NPC example design? | (a) yes, a FIXTURE example built in tests only; (b) also add it to the web UI demo data | (a) enough for the tests and S4-NP; (b) more work and screens not yet designed for 3-level || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |
| Q7 | How do we prove "new topology without core code change"? | (a) an automatic check that fails if the task changes anything under `src/` or `migrations/`; (b) the reviewer states it | (a) repeatable proof for the stage exit; (b) a claim only || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |
| Q8 | The platform today refuses to connect a 3-wire DC bus to a 2-wire one, although the architecture says they are compatible. Fixing that needs a code change, which this task must not contain. What do we do? | (a) the split DC link offers two connection points, a 3-wire one for the NPC inverter and a 2-wire one for a 2-level inverter, so no code change is needed; (b) a small separate code task first that teaches port binding the 3-wire/2-wire rule, then this task; (c) leave 2-level inverters on the split link for later | (a) packages only, keeps the proof clean; the general rule stays unbuilt (recorded as an open issue); (b) builds the architecture's rule properly, one more PR before this task; (c) narrower S4 || **(a)** — owner, 2026-12-12 (card: "Accept all recommended") |

## 4. Known bug types — one shared test each

Written by the builder **before** the package data (they fail or skip first). File `tests/db/test_s4topo_api.py`
unless stated; public path = HTTP API through `tests/db/api_support.Stack` unless stated.

| KB | Bug type (plain words) | Where it was seen before | Shared test (file::name) | Public path | What it asserts |
|---|---|---|---|---|---|
| KB-1 | An older package version is changed in place instead of a new version | S3-INT/S3-ST in-place edits (DR-065, DR-068 item 11); S4-LOUT KB-1 | `tests/contracts/test_s4topo_packages.py::test_older_package_versions_are_byte_identical` | package files + `peep.knowledge.shipped` | topo.cells 1.4.0, topo.inverters 2.3.0…2.7.0 and 2.10.0…2.14.0 (the files in `packages/fixtures`), topo.dclinks 1.0.0/1.1.0, params.core 1.0.0…1.6.0 equal their bytes on `789e54d` (sha256 in the test) |
| KB-2 | Wrong counts: a terminal or net missing or doubled after instantiation | F.13 membership check; PR-S3MAG-011 | `::test_npc_counts_match_f14` | POST stage instantiate → GET structure | AC-1 numbers exactly |
| KB-3 | A device wired to the wrong net (e.g. clamp anode on X1 instead of NP) | F.14 connectivity table; WP4A §9.1 | `::test_every_npc_device_is_on_the_f14_net` | GET structure | AC-2 table, per phase |
| KB-4 | Optional diodes create or short nets | CV-04 (F.13) | `::test_discrete_reverse_diodes_add_no_net` | instantiate with DISCRETE | AC-3 |
| KB-5 | A prohibited state accepted or an interlock missing | S2-REL half-bridge checks (T2-23) | `::test_npc_prohibited_states_are_refused` | switching check route | AC-4, each of the four PROHIBITED rows with its hazard |
| KB-6 | Publication crash on type order | OI-155, S4LOUT-N-01 | `tests/contracts/test_s4topo_packages.py::test_cells_publish_in_any_type_order` (if Q3 a/c) or `::test_npc_cell_listed_after_its_parts` (if Q3 b) | publish route | no TypeError; refusal is PACKAGE_SCHEMA_INVALID only where stated |
| KB-7 | 3W/2W binding wrong in one direction (2L on the 3W port, NPC on a 2W source accepted) | F.1 PortDef row; CV-07 | `::test_dc_bus_ports_of_the_split_link` | POST bind_ports | AC-5; 2L on the 3W port and NPC on `dcl.2w` both PORT_TYPE_INCOMPATIBLE |
| KB-8 | Topology code slips into `src/` | F-intro AT-01; SG-7 (`selection.py`) | `tests/contracts/test_s4topo_packages.py::test_change_set_touches_no_core_code` | `git diff --name-only <base>..HEAD` | AC-7 |
| KB-9 | Old 2L designs change after the new versions are published | S4-QC P5, S4-LOUT KB-6 | `::test_vsi2l_design_survives_the_new_versions` | create + freeze on 1.14.0, publish 2.15.0, replay | REPRODUCED; findings identical |

## 5. Probe types that apply

- **P1** missing/UNKNOWN: set `reverse_path_impl` or `clamp_impl` UNKNOWN → STRUCTURE_UNDETERMINED, never a guessed
  structure (F.2). Expect UNKNOWN_INPUT where a method reads them (PR-S4LOUT-005: not MISSING_COMPONENT_DATA).
- **P2** an unsupported `clamp_impl` value → documented refusal.
- **P3** change PHASE domain or `reverse_path_impl` after instantiation → structure-dependent results stale only.
- **P4** freeze and replay the NPC design; tamper the structure hash → integrity failure.
- **P5** KB-9 plus a frozen 1.12.0 design.
- **P6** instantiate twice at one slot; bind NPC to `dcl.2w`; declare NOT_CONNECTED on an NPC TH_CASE with a bad
  phase letter (records OI-156 behaviour, no fix here).
- **P7** count terminals, nets and memberships by hand from the package JSON (AC-1).
- **P8** lockfile section A pins the new versions; impact engine marks structure-dependent results stale on change.

## 6. Out of scope / deferred in writing

- 3L methods, TC-04, TC-08 (S4-NP); device waveforms and losses for NPC (S4-NPCW).
- Active NPC and T-type unless Q1 says otherwise (S4-VAR).
- Rectifier topology (S4-REC); heatsink/TH_CASE model (OI-154); UI screens for 3-level.
- Any change under `src/` or `migrations/` (the loader fix goes to its own task if Q3 a; the general 3W/2W binding rule
  to a core task if Q8 b).
