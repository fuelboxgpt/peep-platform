# S4-REC decisions

## Pre-build card (owner, 2026-12-14 03:28 IST: "Approved: all (a) (1a 2a 3a 4a 5a 6a 7a)")

| Q | Answer | Built as |
|---|---|---|
| Q1 Topology | (a) diode bridge only, own package and leg type | `topo.rectifiers` 1.0.0: `cell.diode_leg`, `rec.b6.stage`, `rec.b6/diode` 1.0.0 |
| Q2 AFE | (a) method only, unbound | `rec.afe_boost` 1.0.0 in `methods.rectifier` 1.1.0, kernel of `dc.min_voltage_2l` |
| Q3 Placement | (a) 1.1.0 on the rectifier stage, frozen kernels | same implementation and vectors as 1.0.0; 1.0.0 unchanged |
| Q4 Root | (a) `sys.product_root` unchanged, AC not required | AC terminals `required: false`; OI-173 |
| Q5 Rule | (a) one HARD rule `rec.tc01_dc_out` | STAGE scope, GE, EACH_CONTEXT (see N-01); OI-174 for the link to TC-05 |
| Q6 Losses | (a) none | OI-175 |
| Q7 Process | (a) build and review in the chat | review r1 not independent; FIXTURE params.core copies moved to 1.99.x |

## End-of-task notes for the owner (S4REC-N-xx), recommended answer (a)

- **S4REC-N-01 The rule takes its limit from a requirement.** A STAGE-scoped rule is only created by a DIRECT
  allocation of a requirement (the rule-instance service refuses it). So `rec.tc01_dc_out` compares V_d with the
  value of a MIN requirement allocated to `port.dc_bus.v_dc_lo` at DC_OUT, not with an entered v_dc_lo, as TC-05 and
  TC-08 do. (a) keep; (b) make it an OBJECT-scoped rule on the stage so it can be instantiated without a requirement
  (needs a role on the stage object).
- **S4REC-N-02 Diode positions take no component.** The slot role `RECTIFIER_DIODE` is not in `ROLE_TYPES`, so no
  diode can be assigned to the six positions yet. Nothing reads a diode fact while there are no losses (Q6 a).
  (a) keep and record OI-172 for the task that adds bridge losses; (b) use the role CLAMP_PATH (diodes assignable now,
  but the role's name is wrong for a bridge).
- **S4REC-N-03 The AFE input voltage is its own definition.** `rec.afe_boost` reads `rec.afe.v_ll_in` (DESIGN_OBJECT,
  > 0) rather than `port.ac_3ph.v_ll_rms`, because the shipped-package check requires a method's validity limit to be
  declared on the definition it reads, and existing definitions cannot change. (a) keep; (b) add a range to a new
  revision of the port definition in a later params.core.
- **S4REC-N-04 Overlap method required.** DC_SOURCE_VOLTAGE (`rec.six_pulse_with_overlap`) is required, so a design
  without L_c and I_d is never FEASIBLE; enter L_c = 0 for an ideal bridge. DC_SOURCE_RECTIFIER_IDEAL is optional.
  (a) keep; (b) make the ideal method the required one.

## Owner answers to the end-of-task notes (2026-12-14 21:01 IST)

Owner: "Remaining S4 builder notes sign-off: Approved (a) / keep as built". **S4REC-N-01…04: all (a), as built.**
DR-080 stays PROPOSED until the S4 stage review (as DR-077, DR-078, DR-082).
