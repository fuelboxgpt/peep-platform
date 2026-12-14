# S4-VAR decisions

## Pre-build card (owner, 2026-12-14 13:59 IST: "All (a), S4-VAR first")

| Q | Answer | Built as |
|---|---|---|
| Q1 Scope | (a) structure and DC-link checks; losses and thermal later | no loss or thermal binding; OI-177 |
| Q2 S5/S6 role | (a) CONTROLLED_SWITCH, ACTIVE_SWITCH in the label | `pos.switch` slots S5, S6 in `cell.anpc3l`; OI-179 |
| Q3 Stage types | (a) two new stages in one `topo.inverters` 2.18.0 | `inv.npc3l.anpc_stage`, `inv.ttype3l.stage`; 2.18.0 holds the two new topologies only |
| Q4 Methods | (a) 3L methods on both stages, frozen kernels | `methods.npc` 1.2.0: `dc.min_voltage_3l` 1.1.0/1.2.0, `np.balance_3l` 1.1.0/1.2.0, `stress.blocking_npc` 1.1.0 |
| Q5 T-type blocking | (a) `stress.blocking_ttype` with one new kernel | 1.0.0, vectors TV-S4VAR-BT-01…04; TC-04 see N-02 |
| Q6 Stage settings | (a) new definitions in `params.core` 1.11.0 | 16 definitions; FIXTURE test copies stay at 1.99.x |
| Q7 NP balance | (a) N1 formula unchanged on the T-type | `np.balance_3l` 1.2.0 on the T-type stage; TC-08 |
| Q8 Process | (a) build and review in the chat | review r1 not independent |

## End-of-task notes for the owner (S4VAR-N-xx), recommended answer first

- **S4VAR-N-01 PROHIBITED rows are the vectors that break an interlock.** The switching check requires every
  PROHIBITED state to break an interlock and every other state to keep all of them. So each new cell lists as
  PROHIBITED only the gate vectors that break one (active NPC 44 of 54 states, T-type 8 of 14), not every
  unlisted vector (F.14 for the diode-clamped NPC happened to cover all 16). The other unlisted vectors are
  undeclared (OI-180). (a) keep; (b) a core task adds an UNDECLARED class.
- **S4VAR-N-02 T-type TC-04 — owner answer 2026-12-14 15:22 IST: option 1 ("leave TC-04 off the T-type for now and open an OI for S4-FIX"), as built.** A rule selects positions by role only and
  every gated switch is CONTROLLED_SWITCH, so TC-04 cannot tell the T-type outer from inner positions. (1) leave TC-04
  off the T-type; `stress.blocking_ttype` still reports both values; OI-178 hands position-class selection to
  S4-FIX (built so); (2) one TC-04 on all 12 switches at the outer value (one switch in the builder, no core change;
  fails sound 650 V inner devices); (3) add slot selection to the rule selector now (two `src/` files).
- **S4VAR-N-03 Active clamps by label.** `pos.switch` has no `clamp_impl` parameter, so ACTIVE_SWITCH and the
  position class are stated in the cell label (OI-179). (a) keep; (b) add a position-class attribute later.
- **S4VAR-N-04 O_UL lists one branch per direction.** In O_UL both parallel branches conduct; the state lists the
  upper branch for positive and the lower for negative current. (a) keep; (b) a core task allows parallel paths.
- **S4VAR-N-05 T-type hazard names.** NOT(S1 AND S4) is SHOOT_THROUGH and the two others DC_CAPACITOR_SHORT, from the
  existing hazard list. (a) keep.

## Owner answers to the end-of-task notes (2026-12-14 21:01 IST)

Owner: "Remaining S4 builder notes sign-off: Approved (a) / keep as built". **S4VAR-N-01, N-03…05 (N-02 answered 15:22 IST): all (a), as built.**
DR-081 stays PROPOSED until the S4 stage review (as DR-077, DR-078, DR-082).
