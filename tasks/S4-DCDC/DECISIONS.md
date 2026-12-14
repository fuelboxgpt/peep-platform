# S4-DCDC decisions

## Pre-build card (owner, 2026-12-14 20:13 IST: "Build S4-DCDC (DR-083) with 1b 2a 3a 4a 5a 6a 7a 8a (Boost + Buck included, Dual Active Bridge deferred to an open issue)")

| Q | Answer | Built as |
|---|---|---|
| Q1 Methods | (b) boost + buck; DAB → open issue | `dcdc.boost_ccm` (Rev 3.0, TV-G06-001); `dcdc.buck_ccm` FIXTURE (standard CCM theory); OI-186 |
| Q2 Attachment | (a) new `topo.dcdc` 1.0.0 | boost stage (cell + `l_in`) and buck stage (cell + `l_out`), ports DC_LO/DC_HI (DC_BUS_2W) |
| Q3 Outputs | (a) six | boost D, I_in, ΔI, L, I_pk, I_L,rms; buck D, I_out, ΔI, L, I_pk, I_L,rms |
| Q4 Errors | (a) wrong direction and DCM refused | MODEL_NOT_APPLICABLE with notes STEP_DOWN / STEP_UP / NOT_CCM |
| Q5 Rules | (a) none | no rule in `topo.dcdc` |
| Q6 Inputs | (a) entered on the stage | 5 ENTERED + 6 DERIVED definitions per stage |
| Q7 Checks | (a) vectors, edge cases, design through the API | 11 package vectors; `test_s4dcdc_api.py` |
| Q8 Process | (a) build and review in the chat | review r1 not independent; the PR's full CI is the proof |

## End-of-task notes for the owner (S4DCDC-N-xx), recommended answer first

- **S4DCDC-N-01 The buck is a FIXTURE.** Its equations, sources, assumptions and vectors BU-01/BU-02 are written by us
  from standard CCM theory; the vectors are hand-worked (BU-02: 800 → 600 V, 60 kW, 50 kHz, r 0.4 gives D 0.75,
  I_out 100 A, ΔI 40 A, L 75 µH, I_pk 120 A, I_rms 100.664 A). (a) keep until a source document gives a buck;
  (b) remove the buck.
- **S4DCDC-N-02 The CCM test is the ripple fraction alone (r ≥ 2 refused).** With the ripple set as a fraction of
  the average inductor current, the valley current is zero exactly at r = 2, so r = 1.999 still computes. No light-load
  check across operating points. (a) keep; (b) add a margin (e.g. r ≤ 1.8).
- **S4DCDC-N-03 The DC inductor position has no assignable component type.** `pos.dc_inductor` takes roles
  INPUT_INDUCTOR / OUTPUT_INDUCTOR, which no component class serves yet, so the L value is a method output only.
  (a) keep, OI-187; (b) add the roles to an inductor class now.
- **S4DCDC-N-04 The low-side rail is a FLOATING net in domain DC_RAIL_LO.** The schema has no potential for a second
  positive rail, so `LO_P` is FLOATING. (a) keep; (b) add a potential value (contract change).
- **S4DCDC-N-05 Both stages need `reverse_path_impl` on the half-bridge cell to resolve.** As for every stage built on
  `cell.halfbridge`, the API test sets CO_PACKED_DIODE. (a) keep; (b) give `topo.dcdc` a default.
