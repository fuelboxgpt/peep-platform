# S4-NPCW decisions

## Pre-build card (owner, 2026-12-14 01:49 IST: "All (a), go ahead")

| Q | Answer | Built as |
|---|---|---|
| Q1 Scope | (a) six methods | the six methods of `methods.npc` 1.1.0 |
| Q2 OI-159 | (a) close it, methods bind by slot path | binds `child:leg[A]/S1` … `child:leg[C]/Dc2`; OI-159 CLOSED |
| Q3 Shared methods | (a) new NPC kernels as new files | six new frozen kernels; no older kernel changed (KB-5 test) |
| Q4 Modulation | (a) SPWM with PD only | other modulation or carrier → MODEL_NOT_APPLICABLE |
| Q5 Reverse diodes | (a) co-packed only | discrete D1–D4 not modelled; OI-167 |
| Q6 Rules | (a) T_j limits and TC-06 in revision 1.2.0 | `thermal.tj_limit_t`, `thermal.tj_limit_d`, `npc.tj_limit_clamp`, TC-06 (see N-03) |
| Q7 Process | (a) build and review in the chat | review r1 marked not independent; CI runs the full suite |

## End-of-task notes for the owner (S4NPCW-N-xx), recommended answer (a)

- **S4NPCW-N-01 Operating point inside the methods.** m = 2√2·V_LL/(√3·V_dc) and Î = √2·|P|/(√3·V_LL·|pf|) are
  computed in each NPC method, as `np.balance_3l` does (there is no NPC modulation-index or line-current method), and
  V_dc is the context's V_dc,lo (as S4NP-N-03). (a) keep; (b) add separate NPC modulation-index and current methods.
- **S4NPCW-N-02 Discrete reverse path.** Methods cannot read `config.*`, so a design whose `reverse_path_impl` is
  DISCRETE is not refused by the methods; the co-packed diode facts of the switch module are used. (a) record as
  OI-167 and refuse DISCRETE in a later core task; (b) refuse it now with a rule.
- **S4NPCW-N-03 TC-06.** The card wrote "TC-06 current rule"; F TC-06 is phase-leg structural completeness, so
  TC-06 is built as that (each `cell.npc3l` has 4 CONTROLLED_SWITCH and 2 CLAMP_PATH children). Its scope selects
  legs by type, which the rule-instance service cannot instantiate (it selects by role), so, like the 2-level TC-06,
  the run names it as a HARD rule not evaluated (S2-ST D-2). (a) keep and record OI-168 for a core task that
  instantiates type-scoped structural rules; (b) drop TC-06 from 1.2.0.
- **S4NPCW-N-04 Switching energy.** E_sw is the curve's total turn-on plus turn-off energy at the commutation; E_on and
  E_off are not split between the two transitions of a switching period. (a) keep; (b) split when curves give E_on and
  E_off separately.
- **S4NPCW-N-05 Required analyses.** DEVICE_CURRENT_WAVEFORMS, CONDUCTION_LOSS and SWITCHING_LOSS are required in
  1.2.0; DEVICE_LOSS_TOTALS, JUNCTION_TEMPERATURE and DC_LINK_RIPPLE_CURRENT are optional, as for 2L. A design on 1.1.0
  is unchanged. (a) keep; (b) make JUNCTION_TEMPERATURE required too.

## Owner answers to the end-of-task notes (2026-12-14 21:01 IST)

Owner: "Remaining S4 builder notes sign-off: Approved (a) / keep as built". **S4NPCW-N-01…05: all (a), as built.**
DR-079 stays PROPOSED until the S4 stage review (as DR-077, DR-078, DR-082).
