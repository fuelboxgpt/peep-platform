# S4-NP — owner decisions

Asked on one question card before the build (2026-12-12, `tasks/README.md` §"Process from S4" step 2). Questions as written in `TASK_BRIEF.md` §3. Owner pressed "Accept all recommended" on 2026-12-12 20:28 IST.

| Q | Owner answer (2026-12-12) | What is built |
|---|---|---|
| Q1 | **(a)** | published analytic NP model, named by Claude and confirmed by the owner before build, PROPOSED, vectors from an independent script |
| Q2 | **(a)** | TC-08 HARD |
| Q3 | **(a)** | ΔV_np,max entered in volts on DC_IN of each design, required, no default |
| Q4 | **(a)** | dc.min_voltage_3l, stress.blocking_npc + TC-04, np.balance_3l + TC-08 now; waveforms/losses in S4-NPCW |
| Q5 | **(a)** | a new frozen kernel file is a plugin, not a core change; the exit check allows new files only in the kernels folder |
| Q6 | **(a)** | sine carrier modulation, phase disposition only; others MODEL_NOT_APPLICABLE |

Proposals the builder makes while building (N-xx) are added below and asked on a card at the end of the task.

**Q1 source confirmed (owner, 2026-12-13 ~01:10 IST):** N1 of `tasks/S4-entry/T2_N1_PROPOSAL.md` §2, points N1-1…N1-4
APPROVED (`tasks/S4-entry/DECISIONS.md`). The builder implements `np.balance_3l` 1.0.0 to that formula and validity
domain; DR-078 cites it.
