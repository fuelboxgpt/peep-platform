# S4-NPCW-FIX — response to review r1

| Field | Value |
|---|---|
| Review | `tasks/S4-NPCW-FIX/REVIEW_claude_S4NPCWFIX_r1.md` (on `80512e6`): ACCEPT_WITH_OBSERVATIONS, 0 CRITICAL, 0 MAJOR, 1 MINOR, 5 OBSERVATION |
| Owner answers | `DECISIONS.md` §"End-of-task card after review r1" (2026-12-15 ~10:40 IST, all (a)) |
| Fix round | records only (no code, no packages): one commit on top of `9629346`, the commit that adds this file. Its message says it is records-only (DR-087) |
| Checks | `pytest -q tests/contracts tests/golden`; `python3 tools/dashboard/status.py /tmp/dash` (results in the commit message and the hand-back) |

| Finding / answer | What changed | Where |
|---|---|---|
| PR-S4NPCWFIX-001 (MINOR) | DR-079 brought up to date with S4-NPCW-FIX, the same way in the ADR file and the register row: status "stays PROPOSED until the S4-NPCW-FIX merge and the S4-REVIEW round 2 approval"; closure gate "S4-NPCW merge (items 1-5 as first built); S4-NPCW-FIX merge and S4-REVIEW round 2 approval (item 2 and the S4-NPCW-FIX parts of items 1 and 5)"; Source lists the S4-NPCW-FIX brief, DECISIONS, RESULT_r1, builder, new kernel and both test files; item 1 names methods.npc 1.3.0 and topo.inverters 2.20.0 (revision 1.3.0); item 5 names the seventh kernel `loss_switching_npc3l_v2_0_0.py`; both rewrite item 2 (the register's separate item (6) is folded into item (2), as in the file); the overlong line of item 2 is wrapped. DR-079 stays PROPOSED | `docs/adr/DR-079.md`; `register_data.py` DR-079; regenerated `csv/ADR.csv`, `T_governance.md`, `PEEP_Registers.xlsx` |
| S4NPCWFIX-N-01, N-02 (owner a) | Marked APPROVED (a) as built: new Status column in the N table; DR-079 status and item 2 no longer say PROPOSED for N-01. No register row holds N-rows of this task | `tasks/S4-NPCW-FIX/DECISIONS.md`; DR-079 |
| PR-S4NPCWFIX-003 / R1 (a) | OI-206 records that revision 1.2.0 stays selectable for new designs and computes the switching and recovery losses at V_dc,lo (about 15 % low on the 700/800 V test design) with no note; options (c) run note and (d) mark superseded added; warning or hiding is S5 work. Gate stays S5 | `register_data.py` OI-206 |
| PR-S4NPCWFIX-004 / R2 (a) | OI-082 (was "S4 or later"), OI-086, OI-087, OI-099, OI-130, OI-131, OI-142, OI-145, OI-146 (were "S4") re-gated to "S5 planning (re-gated from S4…, owner S4-NPCW-FIX end-of-task card R2 a, 2026-12-15)"; status gets "; re-gated to S5 planning (…): the S5 stage planner proposes a stage for it on one owner card", the wording of the eighteen of Q-3 | `register_data.py` (9 rows) |
| PR-S4NPCWFIX-006 / R3 (a) | New OI-207 "Which DC voltage(s) the NPC DC-link capacitor ripple current must evaluate", gate S5, OPEN: check whether `ripple.dc_current_3l` must evaluate both V_dc,lo and V_dc,hi (worst case not shown to be at V_dc,lo). DR-079 item 2 points to it | `register_data.py` OI-207; DR-079 item 2 |
| PR-S4NPCWFIX-002 (OBS., 720-sample sum) | No change (reviewer: none now; inherited from 1.0.0, covered by the package tolerance) | — |
| PR-S4NPCWFIX-005 (OBS., no upper limit on V_dc,hi) | No change (reviewer: none in this task; same as 1.0.0 with V_dc,lo). Not on the owner card | — |

Also: `tasks/HANDOFF.md` new top section "0-now".
