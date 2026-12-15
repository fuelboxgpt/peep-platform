# S4 stage review — owner decisions

## Round 1 (`REVIEW_claude_S4ST_r1.md`), owner answers 2026-12-15 ~07:55 IST, all (a)

- **Q-1 (a):** PR-S4ST-001 is fixed before S4 exits: new NPC method versions use `port.dc_bus.v_dc_hi` for the
  commutation (switching/recovery) voltage and keep `v_dc_lo` for the modulation index and NP ripple; a new
  `inv.npc3l/diode_clamped` topology revision binds them; packages only (kernels are frozen, so new kernel files);
  DR-079 item 2 and the method assumptions state which voltage is used for what; an API test with V_dc,hi ≠ V_dc,lo
  and a hand-worked expected loss; review plant 42 must then be KILLED. Built as a separate fix task (`builder` +
  independent `task-reviewer`) in a new chat. The battery k-factor test (PR-S4ST-007, plant 43) goes into the same
  fix task.
- **Q-2 (a):** S4 accepted with two named core exceptions in S4-TOPO (`design_model/assignments.py` CLAMP_PATH, owner
  answer 1b; `design_model/catalogue.py` root-type query, owner "option 1" of 2026-12-13). Exit criterion 3 and DR-077
  item 4 are reworded to name both; a row for "option 1" is added to `tasks/S4-TOPO/DECISIONS.md`. One new open issue:
  "component roles as package data", joining OI-172, OI-184, OI-187, gate S5 or later.
- **Q-3 (a):** all eighteen open issues gated "S4 exit" (incl. OI-154 "S4") are re-gated to S5 planning; the S5 stage
  planner proposes a stage for each on one owner card. S4 exits with G-06 not complete, recorded.
- **Q-4 (a):** output-inductor drop (PR-S4LOUT-004 / RC-154) stays as built; new open issue: a new method version adds
  the drop as its own declared term, gate S5. Until then the entered headroom must cover it.
- **Q-5 (a):** **APPROVED: DR-077, DR-078, DR-080, DR-081, DR-082, DR-086, DR-084, DR-087**, as built, with the record
  corrections of PR-S4ST-003 and PR-S4ST-005. DR-079 stays PROPOSED until the Q-1 fix is merged.
- **Q-6 (a):** PR-S4ST-002 fixed by one run-engine guard (kernel exception or non-finite output → `INVALID_INPUT` with
  a note, negative test per case) at S5 entry; new open issue, gate S5 entry.
- **Q-7 (a):** PR-S3ST-011, PR-S3ST-014, PR-S4QC-008 (and the OI-151 / migration 0025 comment correction, PR-S3ST-013)
  are added to the OI-195 test-maintenance task.

Register rows, DR status words and the plan wording are applied by a records commit (with the Q-1 fix task or just
before S4-REVIEW round 2); this file is the owner's record until then.

## Round 2 card (`REVIEW_claude_S4ST_r2.md`), owner answers 2026-12-15

- **Q-1 (a)** (PR-S4ST-014, clamp diodes checked at V_dc,lo only): S4 exits as built; OI-207 widened to every NPC
  current, loss, thermal and ripple result, with the reviewer's FIXTURE numbers; one sentence added to DR-079 item 2.
  S5 decides between evaluating both ends and the DC voltage as an envelope variable. Until then a clamp-limited design
  needs a second operating point at the highest voltage.
- **Q-2 (a)** (PR-S4ST-015, no test of the switching-state conduction paths): test added in the OI-195 test-maintenance
  task or with OI-177, whichever comes first; recorded in OI-195 and OI-177.
- **Q-3 (a)** (PR-S4ST-016): OD-07 and OD-09 re-gated to S5 planning (status TBD unchanged).
- **Q-4 (a)** (PR-S4ST-017): PR-S4ST-008, -010, -012, -013 named in OI-195.
- **Q-5 (a)** (asked again, answered 2026-12-15): DR-079 and RC-203 APPROVED as built, with the PR-S4ST-014 sentence of
  Q-1 (a). Every S4 decision record is decided.
- **Q-6 (a)** (asked again, answered 2026-12-15): **S4 closed.** All five exit criteria met on `ef0cfb3` (criterion 1
  through SR-1 a, criterion 3 as reworded by Q-2 a); stage review round 2 ACCEPT_WITH_OBSERVATIONS. Next: S5 entry in a
  new chat (stage planner), with OI-205 (run-engine guard) and OI-195 (test maintenance) first.
- PR-S4ST-018 (observation; sampling at the zero crossing, no upper limit on V_dc,hi): no change, as the reviewer
  recommends.
