# S4-NPCW-FIX — owner decisions

## Pre-build card, owner answers 2026-12-15 ~08:10 IST

- **A (a):** NPC designs on `inv.npc3l/diode_clamped` 1.2.0 stay as they are (their switching losses keep reading
  V_dc,lo; replay unchanged). New open issue "upgrade a design to a newer topology revision", gate S5. No core code.
- **B (a):** the records of the stage-review answers Q-2…Q-7 (`tasks/S4/DECISIONS.md`) go into this PR as one
  records-only commit.

Stage-review answers Q-1…Q-7 (all (a)): `tasks/S4/DECISIONS.md`.

## Proposals while building (S4NPCWFIX-N-xx)

Proposed while building for the end-of-task card; both APPROVED by the owner on that card (2026-12-15 ~10:40 IST,
(a) as built). Neither changes an owner answer; N-01 is what keeps answer A true.

| N | Question | Options (recommended first) | Impact | Status |
|---|---|---|---|---|
| S4NPCWFIX-N-01 | Version number of the new NPC switching method. The brief says `loss.switching_npc3l` **1.1.0**. Revision 1.2.0 binds the method with the range `^1.0`, and resolution takes the highest version in the range, so a 1.1.0 would be taken by every design on 1.2.0 whose SWITCHING_LOSS is resolved after the packages are published: those designs would read V_dc,hi, against owner answer A ("1.2.0 designs keep reading V_dc,lo"). Checked: with 1.1.0 (plant 12b) the test `test_owner_answer_a_a_design_on_revision_1_2_0_keeps_reading_the_lower_voltage` fails (`loss.switching_npc3l@1.1.0` resolved on a 1.2.0 design) | **(a) as built: 2.0.0** (kernel `loss_switching_npc3l_v2_0_0.py`, revision 1.3.0 binds `^2.0`); a new required input is also an interface change. (b) 1.1.0 as the brief says, accepting that 1.2.0 designs resolved after publication take the new method | (a) answer A holds for every 1.2.0 design, old or new; the number differs from the brief. (b) a design on 1.2.0 changes its switching loss when SWITCHING_LOSS is resolved again; answer A would have to be reworded | APPROVED (a) as built (owner, 2026-12-15, end-of-task card after review r1) |
| S4NPCWFIX-N-02 | V_dc,hi below V_dc,lo (or not > 0) on one operating point | **(a) as built: the new kernel refuses it with PARAM_RANGE_VIOLATION and a note** (vector TV-S4NPCWFIX-S-N2); (b) compute with whatever is entered | (a) an inconsistent entry never gives a loss that is too low; entry itself does not check hi ≥ lo today. (b) a typo in V_dc,hi silently lowers the switching loss | APPROVED (a) as built (owner, 2026-12-15, end-of-task card after review r1) |

Recorded for owner answer A: OI-206 "upgrade a design to a newer topology revision" (gate S5). Records of Q-2…Q-7 and
DR-079 item 2: the records-only commit of this task (owner answer B a).

## End-of-task card after review r1, owner answers 2026-12-15 (~10:40 IST), all (a)

- **S4NPCWFIX-N-01 (a)** and **N-02 (a):** APPROVED as built (method `loss.switching_npc3l` 2.0.0; V_dc,hi below
  V_dc,lo or not > 0 → PARAM_RANGE_VIOLATION with a note).
- **R1 (a)** (PR-S4NPCWFIX-003): revision 1.2.0 stays selectable for new designs; recorded in OI-206 (a design on 1.2.0
  computes switching losses at V_dc,lo, ~15 % low on the test design, with no note). Warning or hiding is S5 work.
- **R2 (a)** (PR-S4NPCWFIX-004): OI-082, OI-086, OI-087, OI-099, OI-130, OI-131, OI-142, OI-145, OI-146 re-gated to S5
  planning in this PR, records only, like the eighteen of Q-3.
- **R3 (a)** (PR-S4NPCWFIX-006): new open issue, gate S5: check whether `ripple.dc_current_3l` must evaluate both
  V_dc,lo and V_dc,hi (worst case not shown to be at V_dc,lo).
- PR-S4NPCWFIX-001 (MINOR, DR-079 records) is fixed in the r1 fix round (records only).

## Card after review r2, owner answers 2026-12-15, all (a)

- **PR-S4NPCWFIX-007 (a):** DR-079 item 1 corrected before the PR is opened (`methods.npc` 1.3.0 holds only
  `loss.switching_npc3l` 2.0.0; the other five NPC methods stay in 1.1.0).
- **OI-134 (b) (a)** (PR-S4NPCWFIX-008): re-gated to S5 planning, same wording as R2.
- **Register test gaps (a)** (PR-S4NPCWFIX-010): added to OI-195 (closure gate cut back to an older text passes;
  a duplicated register ID passes `test_registers_in_sync.py`).

## Card after review r3, owner answer 2026-12-15 11:21 IST, (a); PR #72 merged by the owner (`ef0cfb3`)

- **PR-S4NPCWFIX-011 (a):** added to OI-195: tests pinning the owner-answered re-gates (OI-134 and the nine of R2) and
  the record corrections of this task (DR-079 item 1 in file and register, OI-207 text) in
  `test_register_rows_match_the_owner_record` or an equivalent check. Recorded in the first records commit of the
  S4-REVIEW round 2 chat (`task/S4-REVIEW-r2`).
