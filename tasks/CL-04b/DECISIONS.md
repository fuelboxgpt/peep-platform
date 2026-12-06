# CL-04b — Owner decisions

**Channel:** owner question cards in the Claude session, 2026-12-06, answered before 15:21 IST (recorded on `task/S2-entry` in `77ac217`, 15:21:03), relayed to the author by the coordinating session. *(Corrected in round 2: round 1 said "about 15:30 IST", which is later than the recording commit.)* The answers below are transcribed word for word as relayed. The author recorded them; only the owner decides.

## Packet approval

| Item | Decision |
|---|---|
| Task packet `tasks/CL-04b/TASK_PACKET.md` (PROPOSED author draft, commit `c796de1`) | APPROVED (owner, 2026-12-06, question card) |

## Questions before work (packet §9)

| ID | Question as asked | Owner answer (word for word) | Effect |
|---|---|---|---|
| Q-1 | Where do the D-16 corrections come from? (a) give the task read access to the EWO repo, or copy the lineage sections into `tasks/CL-04b/evidence/`; (b) the owner states the corrections; (c) do the change sheet now and move D-16 to a follow-up task | "Give access to the EWO repo" | The EWO repo was provided read-only at `/home/claude/engineering-workflow-orchestrator`. D-16 corrections cite the lineage comparison Rev 0.1 (C-01/V-03, C-02, C-03) and the v2.3 master PDF with page numbers |
| Q-2 | WP4A source text: (a) make WP4A available to the task; (b) accept second-hand citations marked "WP4A wording not verified" | "Give access to the EWO repo" (one card answered Q-1 and Q-2). Instruction with it: "Quote WP4A from the PDF (cite page/section); do not commit the PDFs" | Every change-sheet row quotes WP4A from `projects/PEEP/source/baseline/PEEP WP4A — Topology Knowledge Structure Specification.pdf` with page and section. No PDF is committed |
| Q-3 | What counts as a "superseded WP4A rule"? (a) departures only (W-01…W-09); (b) departures plus recorded refinements and gap-fills (C-01…C-09); (c) the full original D-07 list | "Departures + refinements (Recommended)". With it: the 9 recorded departures plus the recorded refinements/gap-fills (W-01…W-09 + C-01…C-09; C-09 may be excluded with a stated reason). Also check the full original D-07 list in the disagreement register and state for each of its items whether a row covers it | CS-001 has W rows and C-01…C-08. C-09 is excluded, with the reason stated. The D-07 item list (register, consolidated assessment, Claude review F-07, AIB §A.5) produced rows W-10…W-18 and a coverage table |
| Q-4 | Part M residual and Rev 3.1 consolidation: (a) errata rows only; (b) consolidate Rev 3.1 now; (c) edit only the M.3/M.4 DDL sketch | "Correction rows only (Recommended)" — errata rows, architecture text untouched | Erratum RC-065. `M_data.md` is unchanged |
| Q-5 | How to correct an Appendix A row: (a) edit in place, the reason noting "corrected in CL-04b, lineage <item>"; (b) keep the row and add a superseding erratum row | The owner approved the recommended option: correct Appendix A rows in place, the reason noting "corrected in CL-04b, lineage <item>" | RC-003, 006, 029, 030, 033, 035, 046 corrected in place. The same defect class (wrong v2.3 section) was also corrected in place in RC-040; wrong Rev 3.0 section references in RC-028 and RC-031 |
| Q-6 | Status of the k_mod correction (W-07): (a) approve now; (b) keep it as PROPOSED | "Approve exact values (Recommended)" — record in register_data.py (RC-031 / W-07 consequence) as APPROVED (owner, 2026-12-06, tasks/CL-04b/DECISIONS.md) | RC-028, RC-031 consequences and erratum RC-067 say APPROVED (owner, 2026-12-06, tasks/CL-04b/DECISIONS.md). The RECON Status column holds the status of the *source* statement at intake (Appendix A legend), so the approval is pinned by `tests/contracts/test_wp4a_change_sheet_index.py::test_exact_k_mod_values_are_recorded_as_owner_approved` instead of OWNER_RECORD (which compares status columns) |

## Questions raised by round 1 (`RESULT_r1.md` OQ-1…OQ-4)

**Channel:** owner question cards in the Claude session, 2026-12-06, answered before 19:40 IST, relayed by the coordinating session. Time rule: the commit that records an answer is its upper bound.

| ID | Question as asked | Owner answer (word for word) | Effect |
|---|---|---|---|
| OQ-1 | A configuration can put display aliases into paths (`PHASE=["U","V","W"]` gives `leg[U]`), against AIB §5.3 rule 2 and D-09. Options: (a) packages declare a canonical value set and the configuration selects among them (separate task); (b) accept it as a refinement; (c) defer to S4 | "Fix later: canonical values (Recommended)" — "Packages declare a fixed internal value set; display names become labels only. Separate small task, done before more topologies arrive (S4)." | W-16 is marked `not enforced: OQ-1 (fixed-values task)`; its tests are labelled "fixture default only" (PR-CL04B-001). The fixed-values task is to be scheduled before S4 |
| OQ-2 | Lineage OD-F also asks for a disposition of every WEAKENED or OMITTED capability (cybersecurity, Standards & Compliance, network segmentation, ER-001…012) and raises BOM phasing (C-06). Options: (a) D-16 closes with this task; (b) a follow-up task | "Follow-up task (Recommended)" — "A small task lists each one with a disposition (keep, defer to a stage, drop) for your decision. Fits with the planned cybersecurity task CL-08." | Not done in CL-04b. D-16 is not fully closed by this task (see the clarification below) |
| OQ-3 | DR-002 "Alternatives" says "48 deployable modules (v2.3)", the premise the lineage found false. Options: (a) correct the wording; (b) leave it | "Add a correction note (Recommended)" — "Leave your approved decision unchanged; add a dated note that the alternative's premise was wrong." | Dated note in `docs/adr/DR-002.md`; erratum RC-069. DR-002's decision, status and gate are unchanged |
| OQ-4 | Confirm the RC-063 S.1 mapping (PROPOSED) and the D-07/D-16 states in DCP-001 §7 | "Approve the phase mapping (RC-063)" and "Close D-07 and D-16 on merge" | RC-063 Consequence: "Corrected mapping APPROVED (owner, 2026-12-06, tasks/CL-04b/DECISIONS.md, OQ-4 …)"; Status stays REJECTED (status of the Rev 3.0 statement, per the legend). Pinned in `test_registers_in_sync.py` OWNER_CHOICES and in the index test. The closure part is refined by the next card |
| OQ-4a (clarification, asked because of pre-review findings PR-CL04B-001 and PR-CL04B-004) | How should D-07 and D-16 be closed, given W-16 is not enforced and the OD-F dispositions go to a follow-up task? | "Partly closed now, fully after follow-ups (Recommended)" — "D-07: closed except the path-names row (closes with the fixed-values task). D-16: corrections done; closes when the lost-capabilities follow-up is decided." | **This later answer governs** over "Close D-07 and D-16 on merge". The author does not edit DCP-001 §7; the states to record at merge are given in `RESULT_r2.md` |

## Question raised by round 2 (`RESULT_r2.md` OQ-5)

**Channel:** owner question card in the Claude session, 2026-12-07, relayed by the coordinating session. Time rule: the commit that records this answer is its upper bound.

| ID | Question as asked | Owner answer (word for word) | Effect |
|---|---|---|---|
| OQ-5 | Three WP4A §16.1 storage departures that no decision records: applicability rules inline (no `applicability_rule` entity with key and version); cell interlocks inside `object_type.content`; port-type members as JSON. Options: (a) list them as N-items for approval in a small follow-up; (b) record them now as interim; (c) treat them as implementation detail | "Interlocks interim now, others for approval (Recommended)" — "Record interlocks now as a temporary choice until S2 (like the other JSON tables); list the other two as proposals for your approval in a small follow-up." | CS-001 row W-21 (interim until S2). Applicability rules inline and port-type members as JSON are listed as PROPOSED items P-01 and P-02 in `RESULT_r2.md` §"Addendum (OQ-5)" for a follow-up. D-07 stays: closed except W-16 and these two open proposals |
