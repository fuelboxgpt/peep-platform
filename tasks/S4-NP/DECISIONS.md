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

## Pre-build answers (owner, 2026-12-14 00:39 IST: "Approved: 1a 2a 3a 4a 5a")

| # | Answer | What is built |
|---|---|---|
| 1 | **(a)** | the NPC rules and method bindings in a new topology revision inv.npc3l/diode_clamped 1.1.0 in topo.inverters 2.16.0 (1.0.0 is published once and stays as it is) |
| 2 | **(a)** | TC-04 uses the entered ΔV_np,max, not the computed ripple; TC-08 keeps the ripple below that limit |
| 3 | **(a)** | OI-159 (position_class as data) stays open to S4-NPCW; TC-04 binds by role (CONTROLLED_SWITCH, CLAMP_PATH) |
| 4 | **(a)** | OI-157 (NP_SENSE / ANALOG_SENSE) stays open to the S4 exit |
| 5 | **(a)** | tests read the newest params.core from the package list (`tests/db/api_support.newest`), never a hardcoded version |

## Builder proposals (N-xx), for the end-of-task card

| ID | Proposal | Recommendation |
|---|---|---|
| S4NP-N-01 | The NP capacitance `port.dc_bus.c_np` is entered on DC_IN of the NPC stage, because a method cannot bind to the dcl.split stage (no cross-stage bind) | (a) keep; (b) a cross-stage bind in a later schema version |
| S4NP-N-02 | The TC-04 clamp rule has key `npc.tc04_clamp` (the key pattern allows `TC-nn` or a dotted name, not `TC-04.clamp`) | (a) keep |
| S4NP-N-03 | `np.balance_3l` reads V_dc,lo (worst case: highest modulation index, highest ripple), not a nominal V_dc | (a) keep |
| S4NP-N-04 | TC-08 is STAGE-scoped, so a requirement allocation (DIRECT, `port.dc_bus.dv_np_max` at `self:DC_IN`) instantiates it, as for TC-05 | (a) keep; (b) an OBJECT-scoped form in a later revision |
| S4NP-N-05 | With an NP requirement allocated, its value replaces the entered ΔV_np,max at DC_IN for every rule there, TC-04 included, and the run says so (one NP limit per design) | (a) keep, it is the platform's rule for allocations |

**End-of-task card (owner, 2026-12-14 01:41 IST):** S4NP-N-01 to N-05 **APPROVED**, (a) as built: C_np on DC_IN,
the clamp rule key `npc.tc04_clamp`, V_dc,lo for the worst-case ripple, TC-08 by requirement allocation, one NP limit
per design. S4-NP merged in PR #51 (main `2cf1211`).
