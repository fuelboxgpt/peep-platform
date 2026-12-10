# Task brief — S4-LOUT — Connect the output inductor into the AC path (new reference topology version)

| Field | Value |
|---|---|
| Stage | S4 (second task, after S4-QC) |
| Branch | `task/S4-LOUT` (from `main` at `2c05262`, merge of PR #40) |
| Written by | the lead (Opus), 2026-12-11. `stage-planner` not run for this task: the change is one owner decision already taken (S3 Q-7 (a), DR-074 item 5), data-only in one package plus tests. Whether to run `stage-planner` for the rest of S4 is owner question Q4 |
| Built by / reviewed by | builder (Opus) / task-reviewer (Opus), each in its own agent |
| Register ID ranges | DR-076; OI-154…156; RC-154…156; migration 0026 reserved, not expected (packages only) |
| Package versions | topo.inverters **2.14.0**, topology inv.vsi2l/3w **1.14.0** (no shipped package or test fixture uses 2.14.x / 1.14.x today; checked on `2c05262`) |
| Brief status | OWNER DECISIONS ANSWERED (2026-12-11, question card): Q1 (a), Q2 (a), Q3 (a), Q4 (a) |

## 1. Scope

**Why.** Since S3-INT (PR-S3MAG-011) the output inductor at `l_out` has two required terminals, but no topology
version puts them into a net. Every design on inv.vsi2l/3w 1.12.0 or 1.13.0 therefore carries two CV-02 findings
("required terminal not connected") at `l_out`, and its verdict is INCOMPLETE for that reason alone (S3 stage review
Q-7, checked on the merged reference design). Component selection works around this by reporting design-level
structural findings to every candidate instead of rejecting them all (DR-072 item 4). Owner answer 2026-12-10, Q-7 (a):
keep the terminals required and connect `l_out` in a new reference topology version, between the leg midpoints and the
AC output (DR-074 item 5).

**Built** (to the recommended answers of §3; changes if an answer differs):

1. New package version **topo.inverters 2.14.0** with topology **inv.vsi2l/3w 1.14.0** = 2.13.0 / 1.13.0 plus the
   connection of the output inductor. Built with a new `tools/packages/build_s4lout_packages.py` that starts from the
   2.13.0 content (no copy of unchanged versions; 2.12.0 and 2.13.0 stay published and byte-for-byte unchanged).
2. **Inductor position (Q1 a): one position for all three phases.** `pos.inductor` in 2.14.0 keeps its key and role
   (OUTPUT_INDUCTOR) and gets per-phase terminals: `A[p]` (bridge side) and `B[p]` (output side), index PHASE, both
   required. The slot `l_out` stays one, un-indexed slot. Reason: G-09/G-10 as built design one phase and state that
   the three phases are identical (2.13.0 label of `pos.inductor`); the magnetics methods bind `child:l_out`; the
   flux-limit rule is OBJECT-scoped over role OUTPUT_INDUCTOR; selection targets one position. All of these stay
   valid unchanged. The parameter definitions bound to `pos.inductor` keep applying because the type key is unchanged.
3. **Nets of the stage (1.14.0):**
   - `MID[p]` (SWITCHING_NODE) = `leg[p].MID` + `l_out.A[p]` — the switching node keeps its name, so values entered on
     it (for example `net.switching.dv_dt_max` at `MID[A]`) keep their meaning;
   - new `OUT[p]` (AC_PHASE) = `self.AC[p]` + `l_out.B[p]` — the stage's AC terminals now sit after the inductor.
   The stage's terminals, ports (DC_IN, AC_OUT, GATE_HI[p], GATE_LO[p]), slots `leg`, `l_core_1…3`, constraints and
   method bindings are unchanged. In 1.13.0 the AC terminal (port member domain AC_PHASE) sits on a SWITCHING_NODE
   net; 1.14.0 removes that mismatch. The builder checks what CV-03 reports on 1.13.0 and 1.14.0 and records it.
4. **Methods unchanged.** The AC-side methods (modulation index, AC current and power, output filter) read the AC_OUT
   port values as today. The voltage drop across the inductor is not added to the modulation index: Rev 3.0 G-04
   item 4 keeps such drops as separate declared margin terms, "never folded silently into k_mod". Recorded as an RC
   row so the S4 stage review sees it.
5. **Existing designs (Q2 a).** A stage is instantiated once with a pinned topology revision; there is no command to
   move a stage to a newer topology version. Designs on 1.12.0 / 1.13.0 stay exactly as built (same structure, same
   findings, replay unchanged); new designs instantiate 1.14.0. No upgrade command in this task.
6. **Selection exception (Q3 a).** The rule that a structural finding the design already has before any part is placed
   is reported to every candidate (not a rejection) is general (DR-072 item 4, `components/selection.py`), not
   specific to `l_out`. It stays as is; on 1.14.0 designs it no longer triggers for `l_out`. Only wording that names
   `l_out` as the reason (docstrings, the 2.13.0-era test comments where they describe current behaviour) is brought
   up to date. DR-074 item 5 ("the exception stays until then") is closed by DR-076.
7. **Reference design and tests.** The S3 reference-design helpers keep 1.13.0 for the existing tests (they prove old
   designs unchanged). New tests build the same reference design on 1.14.0.
8. **Records.** DR-076 (PROPOSED until the owner approves), register rows (OI-101: the inductor half closed by this task; its other half — the candidate-core positions would appear as parts-list positions — stays open; RC row for item
   4; any new open issue in OI-154…156), `T_governance.md` row via the registers build, shipped-package count in
   `tests/contracts/test_shipped_packages.py` (33 → 34), `HASHES.json` only if the S1 golden set must include the new
   version (it does not today for 2.4.0…2.13.0; leave it unless a test requires it).

**Not built:** see §6.

## 2. Acceptance criteria

| AC | Criterion (testable) | Source |
|---|---|---|
| AC-1 | topo.inverters 2.14.0 loads through the normal package publish path (contract schema, semantic checks, no type/port/domain collision); 2.12.0 and 2.13.0 file bytes and content hashes are unchanged | DR-074 item 5; PKG-01; S3-INT precedent |
| AC-2 | Instantiating inv.vsi2l/3w@1.14.0 gives nets `MID[A..C]` with members {leg[p].MID, l_out.A[p]} and `OUT[A..C]` with {self.AC[p], l_out.B[p]}; `l_out` has six terminals, all in a net | S3 Q-7 (a); WP4A §8.1–8.4 net rules |
| AC-3 | On the S3 reference design built on 1.14.0, validation reports **no** CV-02 at `l_out` (the 1.13.0 build reports exactly two); with the switch-case terminals declared not connected (as in the Q-7 check), the run verdict is FEASIBLE, with no reason naming `l_out` | S3 Q-7 evidence |
| AC-4 | All S3-MAG results on the 1.14.0 reference design (G-09 inductor design, core choice, iGSE core loss, winding loss, filter, flux-limit rule) equal those of the same design on 1.13.0 per operating point (same values, statuses, rule results); only structure findings and the verdict reason list differ | item 2, item 4 |
| AC-5 | Binding the stage's AC_OUT port to an outside AC port (bind_ports) joins `OUT[p]`, not `MID[p]`, with the outside net; values entered on `MID[p]` stay on `MID[p]` | item 3; WP4A net unification |
| AC-6 | A design created on `main` before the task (1.13.0) reads, runs, freezes and replays unchanged after upgrade to the branch (REPRODUCED; same findings, two CV-02 at `l_out`) | item 5; P5 |
| AC-7 | Component selection on a 1.14.0 design: no candidate carries the `l_out` design-level finding; on a 1.13.0 design behaviour is unchanged (finding reported to every candidate, no rejection) | item 6; DR-072 item 4 |
| AC-8 | Full suite green; the known-bug shared tests of §4 fail on their planted defect | `tasks/README.md` §"Process from S4" |

## 3. Owner decisions — asked as one question card BEFORE the task is built

| Q | Question in plain words | Options (recommended first) | Impact of each | Owner answer (date) |
|---|---|---|---|---|
| Q1 | How should the output inductor sit in the circuit: one inductor position that covers all three phases, or three separate positions (one per phase)? | (a) one position, three phases (per-phase connection points); (b) three positions, one per phase | (a) methods, rules, selection and stored component data work unchanged; the calculation already treats the three phases as identical; later, the parts list must show quantity 3 for one chosen inductor. (b) physically one part per phase and could later allow unequal phases, but the magnetics methods, the flux rule and selection all need new versions and every inductor value is entered three times — a much larger task || (a) — 2026-12-11 |
| Q2 | Designs already made on the older topology versions (1.12 / 1.13) still show "inductor not connected". What should happen to them? | (a) leave them as they are; new designs use the new version; (b) also build, in this task, a command that moves an existing design to the new version | (a) small task; old designs keep replaying exactly as frozen; to get rid of the two findings the user starts the design on the new version (or declares the terminals not connected). (b) touches freeze, replay and impact; roughly doubles the task and its review || (a) — 2026-12-11 |
| Q3 | Component selection currently ignores structural problems the design already has before any part is placed (so the floating inductor did not reject every candidate). Keep that rule now that the inductor is connected? | (a) keep it as a general rule; (b) limit it to designs on the old topology versions | (a) nothing changes in code; old designs still get usable selections; a design's own wiring gaps are still shown on every candidate as a warning, never hidden. (b) a new design with any wiring gap would have every candidate rejected; needs code and tests in selection || (a) — 2026-12-11 |
| Q4 | The rest of S4 (new topologies NPC 3-level, T-type, split DC link, rectifier) has no stage plan yet. When should the stage planner write it? | (a) after this task is merged, in its own new chat; (b) now, in parallel with this task | (a) one thing at a time, as you asked; uses Fable once, in a fresh chat. (b) faster calendar time, but two chats in parallel cost more usage and the plan cannot use this task's result || (a) — 2026-12-11 |

## 4. Known bug types — one shared test each

Written by the builder **before** the code (they fail or skip first). File for all: `tests/db/test_s4lout_api.py`
unless stated; public path = HTTP API through `tests/db/api_support.Stack` unless stated.

| KB | Bug type (plain words) | Where it was seen before | Shared test (file::name) | Public path | What it asserts |
|---|---|---|---|---|---|
| KB-1 | An older package version is changed in place instead of a new version (hash drift, replay of old designs breaks) | S3-INT / S3-ST in-place edits before publication (DR-065 precedent, DR-068 item 11); OPS-LF kernel pins | `tests/contracts/test_s4lout_packages.py::test_older_inverter_versions_are_byte_identical` | package files + `peep.knowledge.shipped` | 2.12.0 and 2.13.0 files equal the bytes on `2c05262` (sha256 recorded in the test); the 2.13.0 builder still reproduces its file |
| KB-2 | Terminals "required" but not in any net (or in two nets) | PR-S3MAG-011, S3 Q-7 | `::test_every_inductor_terminal_is_in_exactly_one_net` | POST stage instantiate → GET validation | for 1.14.0: each of the six `l_out` terminals in exactly one net, no CV-02 anywhere under `l_out`; for 1.13.0: exactly the two known CV-02 |
| KB-3 | Net renamed or members moved so values entered on an existing net silently detach or move | S3-ENV PR-S3ENV-001/012 (bindings by path), structure `_move_net_parameters` | `::test_values_on_the_switching_node_keep_their_net` | parameter set on `…#MID[A]`, then bind AC_OUT to an outside port | the value stays on `MID[A]` with the same definition; `OUT[A]` carries none; envelope bindings at `MID[A]` re-resolve to the same net |
| KB-4 | A method binding `child:l_out` resolves differently (or to nothing) once the position has indexed terminals | PR-S3MAG-001 (binding at the inverter stage), RC-105 | `::test_magnetics_results_equal_on_1_13_and_1_14` | two designs, same values, run each | every OUTPUT_INDUCTOR_* / OUTPUT_FILTER output and the `mag.flux_limit` / `mag.core_choice` rule results are equal per context (exact for values; same status) |
| KB-5 | Wrong net joined when the stage's AC port is bound outward (bridge node exposed to the grid side) | WP4A unification, PR-S3ENV-011 (merge of nets) | `::test_binding_the_ac_port_joins_the_output_net` | POST bind_ports | after binding, the outside AC net contains `l_out.B[p]` and not `leg[p].MID`; CV-03 reports no domain mismatch on `OUT[p]` |
| KB-6 | Old designs (on 1.13.0) change behaviour after the upgrade: findings, verdict, replay | S4-QC P5; DR-062 item 2 | `::test_design_on_1_13_survives_the_upgrade` | create + freeze on 1.13.0, replay | replay REPRODUCED; findings list identical to before (two CV-02 at `l_out`) |
| KB-7 | Selection rejects or flags wrongly after the change (exception stops working for old designs, or still fires on new ones) | PR-S3SEL-004 | `::test_selection_design_findings_follow_the_topology_version` | POST /revisions/{id}/selections | 1.13.0: the `l_out` CV-02 is a design finding on every candidate, no rejection; 1.14.0: no `l_out` design finding; feasible candidates identical |
| KB-8 | Verdict reason lists still name `l_out` or the verdict stays INCOMPLETE on the connected design | S3 Q-7 check | `::test_reference_design_on_1_14_is_feasible_without_inductor_reasons` | run on the reference design with switch-case terminals declared not connected | assessment FEASIBLE; no reason string contains `l_out` |

## 5. Probe types that apply

- **P1** missing/UNKNOWN: remove the inductor's component assignment and each entered inductor value on 1.14.0; the
  magnetics outputs are UNKNOWN / MISSING_COMPONENT_DATA as on 1.13.0, never a default.
- **P3** change after the fact: change a value at `l_out` and at `MID[A]` after a run on 1.14.0; exactly the dependent
  results are stale.
- **P4** freeze and replay on 1.14.0, then tamper the stored structure hash (superuser): integrity failure as today.
- **P5** old data and upgrade: KB-6 plus a frozen 1.12.0 design.
- **P6** API boundaries: instantiate 1.14.0 twice at the same slot (BINDING_EXISTS); declare-not-connected on an
  `l_out` terminal that is now connected (the documented refusal, or record what happens).
- **P7** hand re-derivation: count nets, memberships and terminals of the 1.14.0 stage by hand from the package JSON
  and compare with the stored structure.
- **P8** cross-feature seam: selection (KB-7), envelopes with a binding at `MID[A]`, the impact engine (stage hash
  change marks structure-dependent results stale), lockfile section A pins 2.14.0.
- **P2** not applicable (no new numeric input); the builder states so in the result.

## 6. Out of scope / deferred in writing

- A command to move an existing design to a newer topology version (Q2 b) — not built; old designs stay on their
  version. If the owner wants it later: a change-control task (S5 hardening or later).
- Three per-phase inductor positions or unequal phases (Q1 b).
- The inductor voltage drop in the modulation index / DC-link minimum (G-04 item 4: a separate declared margin term).
- The switch-case terminals (`TH_CASE`) that are also floating on the reference design (a heatsink connection model);
  no register row exists yet (checked on `2c05262`): recorded as a new open issue in OI-154…156.
- A filter capacitor position and a separate filter stage (G-11 stays `filter.lc_standalone` via AC_OUT, F.12).
- Parts-list quantity 3 for the one inductor position (S6 BOM).
- Screens (UI) for the new nets.
