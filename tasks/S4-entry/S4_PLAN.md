# S4 — stage plan (Generalisation: NPC, rectifier, split link)

| Field | Value |
|---|---|
| Stage | S4 (started 10 Dec; S4-QC PR #39 and S4-LOUT PR #41 merged) |
| Branch | `task/S4-PLAN` from `main` at `789e54d` (merge of PR #42) |
| Written by | the lead acting as stage-planner (Opus), in the owner's chat of 2026-12-12. Owner answer S4-LOUT Q4 (a) said: plan in its own new chat with `stage-planner` (Fable). Owner instruction 2026-12-12 (chat): "Execute the S4 Stage Plan (in this chat): act as the stage planner … and draft the briefs for S4-TOPO and S4-NP" — recorded here and in `tasks/S4-entry/DECISIONS.md` |
| Plan status | **PROPOSED**; owner card answered 2026-12-12 (all recommended options, `DECISIONS.md`). Briefs S4-TOPO and S4-NP: OWNER DECISIONS ANSWERED |
| Sources | `docs/architecture/src/S_roadmap.md` §S4; `F_topology.md` F.1, F.3, TC-01…TC-12 table, F.12, F.14; `G_methods.md` G-02, G-04 ("3L NPC"), G-05, G-06, G-17; `A_product.md` NFR-010; `T_governance.md` NFR-010 row; registers (OI-152…156, RC-154, DR-074…076); `tasks/S4-LOUT/REVIEW_claude_S4LOUT_r1.md` PR-S4LOUT-004…006; `tasks/README.md` "Process from S4" (DR-074) |

## 1. What S4 must deliver (source)

S_roadmap §S4:

> Scope: `dcl.split`, `inv.npc3l` (both variants), T-type, rectifier packages; DC_BUS_3W conformance; NP-balance
> method; G-02, G-05, G-06 complete.
> DB changes: None structural (packages only); a demonstration of the knowledge-only extension (NFR-010).
> Tests: NPC counts (22/114/12+24/102/14, F.12); WP4A AT-02, AT-06, AT-17; NT-04, NT-05, NT-09…NT-11.
> Exit gate: NFR-010 demonstrated: new topologies added without core code change.

NFR-010 (A_product): "New topology, method, component class, adapter or rule added as a package or plugin without
core change."

## 2. Source gaps found while planning (to be settled before or during the tasks — never invented)

| # | Gap | Where it matters | Proposed handling |
|---|---|---|---|
| SG-1 | Rev 3.0 gives the full structure only for `inv.npc3l/diode_clamped` (F.14). The second NPC variant (`active_npc`, named in F.1) and T-type have **no structure in the sources** | S4-TOPO | Owner question S4-TOPO Q1/Q2 |
| SG-2 | `np.balance_3l` is named (F.12) and TC-08 is stated (`ripple_pp/2 ≤ ΔV_np,max`), but **no G-section gives its equations, inputs, validity or vectors** | S4-NP | Owner question S4-NP Q1 |
| SG-3 | `dc.min_voltage_3l`, `stress.blocking_npc`, `wave.npc3l_carrier_based`, `ripple.dc_current_3l` are named only (F.12; G-04 gives one sentence for 3L) | S4-NP, S4-NPCW | G-04 3L sentence is enough for `dc.min_voltage_3l`; the others are owner question S4-NP Q4 |
| SG-4 | The test IDs AT-02, AT-06, AT-17, NT-04, NT-05, NT-09…NT-11 are WP4A IDs; their text is **not in this repository** (grep of `docs/` and `tests/`, 2026-12-12) | S4 exit | Real-world input IN-S4-01: the owner supplies WP4A §… test text, or the stage reviewer maps them as "not checkable" |
| SG-5 | `dcl.split` has no structure in the sources beyond its name and the DC_BUS_3W port type (vocab.porttypes 1.1.0) | S4-TOPO | Owner question S4-TOPO Q4 |
| SG-6 | Method kernels live in `src/peep/analysis/methods/kernels/` (frozen, one file per version). Whether a new kernel file counts as "core change" for NFR-010 is not stated | S4 exit | Owner question S4-NP Q5 |
| SG-7 | The string `vsi2l` is in product code in four places: `components/selection.py:370` reads `inv.vsi2l.stage.l_f_a_cu` (code); `shared/ids.py:116`, `components/selection.py:33`, `design_model/catalogue.py:47`, `analysis/allocations.py:11` (docstrings/comments). F-intro: "no string `vsi2l` may appear outside package files and tests" (AT-01) | S4 exit (NFR-010) | Fixed in S4-FIX; recorded as a new OI in S4-TOPO's range |
| SG-8 | Port binding refuses any pair whose member roles differ (`structure.py` bind_ports, CV-07), so the F.1 rule "DC_BUS_3W conforms to DC_BUS_2W" is not built and cannot be added as packages only | S4-TOPO | Owner question S4-TOPO Q8 |

## 3. Task list in build order

Stacked branches as before; one task per pull request; owner merges in order. A task starts only when its brief is
OWNER DECISIONS ANSWERED.

| # | Task | What it delivers | Depends on | Parallel with | Brief |
|---|---|---|---|---|---|
| 1 | S4-QC | done (PR #39) | — | — | — |
| 2 | S4-LOUT | done (PR #41) | — | — | — |
| 2a | **S4-LDR** | OI-155 loader fix: project all types and terminals first, then slots, ports and nets; test publishing a package in both orders (owner S4-TOPO Q3 a) | main | — | written when it starts |
| 3 | **S4-TOPO** | Packages only: `pos.clamp`, `cell.npc3l`, `inv.npc3l/diode_clamped` 1.0.0, `dcl.split` 1.0.0; F.14 counts 22/114/12+24/102/14; state table and interlocks; DC_BUS_3W conformance at port binding; a FIXTURE NPC reference design; guard that the change set touches no `src/` or `migrations/` file | S4-LDR | — | `tasks/S4-TOPO/TASK_BRIEF.md` (answered) |
| 4 | **S4-NP** | Methods `dc.min_voltage_3l`, `stress.blocking_npc` + TC-04, `np.balance_3l` + TC-08 (to the Q1 answer); NP-related parameter definitions; first FEASIBLE/INCOMPLETE verdict on the NPC reference design | S4-TOPO | — | `tasks/S4-NP/TASK_BRIEF.md` (answered) |
| 5 | S4-NPCW | NPC device current waveforms and losses: `wave.npc3l_carrier_based` (PD/POD), `ripple.dc_current_3l`, switching loss at V_dc/2 per commutation loop, thermal reuse | S4-NP | S4-REC | written when S4-NP is merged |
| 6 | S4-REC | Rectifier packages: rectifier topology (six-pulse diode bridge; AFE if the owner asks), G-02 complete (`rec.afe_boost` is the missing method; `rec.six_pulse_*` exist since S3-PLAN) | S4-TOPO | S4-NPCW | written later |
| 7 | S4-VAR | Second NPC variant and T-type, if S4-TOPO Q1 answer is (a) (later in S4) | S4-NP | S4-REC | written later |
| 8 | S4-BAT / S4-DCDC | G-05 `bat.*`, G-06 `dcdc.*` method packages (method-only; DC-DC topology only if the owner asks) | S4-TOPO | S4-REC | written later |
| 9 | S4-FIX | Carry-overs: OI-155 (if not taken in S4-TOPO), OI-156, OI-152, OI-153, PR-S4LOUT-006 test isolation, SG-7 topology string in selection.py | main | any | written later |
| 10 | S4-ST | Stage review (stage-reviewer, DR-061) incl. RC-154 / PR-S4LOUT-004 and -005, NFR-010 demonstration, NPC counts | all above | — | — |

## 4. Register ID ranges (reserved, no overlaps)

Highest IDs on `main` `789e54d`: DR-076, OI-156, RC-154 (RC-155/156 reserved by S4-LOUT, unused — left free), migration head 0025 (0026 reserved by S4-LOUT, unused).

| Task | DR | OI | RC | Migration |
|---|---|---|---|---|
| S4-TOPO | DR-077 | OI-157…161 | RC-157…161 | none expected (packages only); 0026 only if the owner allows it |
| S4-NP | DR-078 | OI-162…166 | RC-162…166 | none expected |
| S4-NPCW | DR-079 | OI-167…171 | RC-167…171 | 0027 reserved |
| S4-REC | DR-080 | OI-172…176 | RC-172…176 | 0028 reserved |
| S4-VAR | DR-081 | OI-177…181 | RC-177…181 | — |
| S4-BAT / S4-DCDC | DR-082 / DR-083 | OI-182…191 | RC-182…191 | — |
| S4-FIX | DR-086 (DR-084 taken by S4-LDR, owner answer S4-LDR Q1 (a), 2026-12-13; OI-192…193 and RC-192…193 with it) | OI-194…196 | RC-194…196 | 0029 reserved |
| S4-ST | DR-085 | OI-197…201 | RC-197…201 | — |

Package versions reserved: topo.cells 1.5.0, topo.inverters 2.15.0 (vsi2l unchanged at 1.14.0 + `inv.npc3l/diode_clamped` 1.0.0), topo.dclinks 1.2.0 (`dcl.split` 1.0.0), params.core 1.7.0 (S4-TOPO, NPC configuration), params.core 1.8.0 + methods.npc 1.0.0 + topo.inverters 2.16.0 if new NPC method bindings need it (S4-NP).

## 5. Carried into S4 (open on `main`)

| Item | What | Where handled |
|---|---|---|
| OI-155 | Loader projects types in file order; a composite listed before a same-package type it references crashes publication | S4-TOPO Q3 (the NPC cell references `pos.clamp`, so S4-TOPO meets it first) |
| OI-156 | NOT_CONNECTED accepts an index value outside the domain | S4-FIX |
| OI-152 | A run shown current while one rule result is stale | S4-FIX |
| OI-153 | Allocation pin loop untested with two parameter packages | S4-FIX (S4-NP's params.core 1.8.0 may give the second package) |
| OI-154 | TH_CASE in no net (no heatsink model) | stays OPEN; the NPC design declares its 12 TH_CASE NOT_CONNECTED as F.14 counts |
| PR-S4LOUT-004 | RC-154 leaves out the inductor drop (~+2 % bridge voltage, m 0.904 → 0.921) | S4-ST |
| PR-S4LOUT-005 | P1 expectation: UNKNOWN_INPUT, not MISSING_COMPONENT_DATA | applied in the S4-TOPO and S4-NP briefs (P1 rows) |
| PR-S4LOUT-006 | `test_knowledge.py` r03/r04/r06 fail when `test_ui01b_api.py` runs first | S4-FIX |

## 6. Stage exit criteria (proposed)

1. Every S4 task merged with an independent review ACCEPT (or an owner decision after 3 rounds).
2. NPC counts on the diode-clamped reference design equal F.14: 22 objects, 114 terminals, 12 power + 24 gate nets,
   102 memberships, 14 ports (+1 optional), 12 terminals in no net.
3. NFR-010 demonstrated: the change sets of S4-TOPO, S4-REC and S4-VAR touch no file under `src/` or `migrations/`
   except new frozen kernel files where the S4-NP Q5 answer allows them (CI guard), and `grep -r "npc3l\|vsi2l" src/`
   finds nothing (all four SG-7 places fixed). *Note (S4-FIX Q7 a, DR-086, owner 2026-12-14):* the grep excludes the
   frozen method kernels in `src/peep/analysis/methods/kernels/` (frozen files allowed by S4-NP Q5, which cannot be
   edited): `grep -rE "vsi2l|npc3l|ttype3l" src/ --exclude-dir=kernels` (generated `*.egg-info` is not source);
   checked by `tests/contracts/test_s4fix_no_topology_strings.py`. *Note (S4 stage review Q-2 a, owner 2026-12-15):*
   S4 is accepted with two named core exceptions in S4-TOPO, each with an owner answer: `CLAMP_PATH` in
   `src/peep/design_model/assignments.py` (answer 1b of 2026-12-13) and the system-root query in
   `src/peep/design_model/catalogue.py` (owner "option 1" of 2026-12-13 23:49 IST); DR-077 item 4. Component roles as
   package data: OI-203.
4. TC-04 and TC-08 evaluated on the NPC reference design through the public API, with the five result states.
5. Stage review (DR-061) ACCEPT incl. the carried observations; WP4A test IDs mapped or listed as not checkable (SG-4).

*Note (S4 stage review Q-3 a, owner 2026-12-15):* the eighteen open issues gated "S4 exit" (OI-154 "S4", OI-157, OI-158,
OI-167, OI-168, OI-172…175, OI-177, OI-179, OI-180, OI-182…187) are re-gated to S5 planning; the S5 stage planner
proposes a stage for each on one owner card. S4 exits with G-06 not complete (no dual-active-bridge method, OI-186),
recorded. Q-4 a: the output-inductor drop stays as built (RC-154), a later method version adds it (OI-204). Q-6 a: the
run-engine guard is OI-205 (S5 entry). Q-7 a: four carried findings join the OI-195 test-maintenance task.

## 7. Owner card questions for the stage

Grouped per task; each is written in full in the brief.

- **S4-TOPO** (brief §3): Q1 which NPC variants now; Q2 where the structure of variants without a source comes from;
  Q3 loader order (OI-155); Q4 what the split DC link contains; Q5 clamp terminals; Q6 NPC reference design;
  Q7 how NFR-010 is proved; Q8 3-wire/2-wire DC bus binding.
- **S4-NP** (brief §3): Q1 NP-balance model source; Q2 TC-08 HARD or SOFT; Q3 how the allowed NP deviation is entered;
  Q4 which 3L methods in this task; Q5 do new kernel files count as core change; Q6 modulation scope.
- **Stage**: S-1 write the remaining briefs (S4-NPCW … S4-FIX) now or each when its task starts (recommended: when
  it starts, so each uses the answers before it).
