# CL-04b — Owner decisions

**Channel:** owner question cards in the Claude session, 2026-12-06, about 15:30 IST, relayed to the author by the coordinating session. The answers below are transcribed word for word as relayed. The author recorded them; only the owner decides.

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

## Decisions still open (raised by this task; see `RESULT_r1.md`)

None is decided by the author. They are listed for the owner in `RESULT_r1.md` §"Owner questions".
