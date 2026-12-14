# S4-DCDC pre-build check (G-06 DC–DC methods, DR-083) — PROPOSED, waiting for the owner card

Written 2026-12-14 ~20:30 IST in the Duet channel "peep-platform" after PR #62 (S4-BAT) merged. No code yet.

## What is left in S4

| Task | What it does | State |
|---|---|---|
| S4-DCDC | S4_PLAN row 8, second half: G-06 `dcdc.*` methods (DR-083, OI-186…191, RC-186…191) | this card |
| S4-FIX | S4_PLAN row 9: OI-152, OI-153, OI-156, PR-S4LOUT-006 test isolation, SG-7 `vsi2l` strings in `src/`; plus OI-178 (rule selects positions by class, so TC-04 can reach the T-type) handed on by S4VAR-N-02 (DR-086, OI-194…196) | brief not written |
| S4-REVIEW | Stage review (DR-061) against S4_PLAN §6 exit criteria 1–5 | after S4-DCDC and S4-FIX |
| Owner answers still open | S4NPCW-N-01…05, S4REC-N-01…04, S4VAR-N-01, N-03…05 (all recommended (a)) | before S4-REVIEW |
| Owner input IN-S4-01 | WP4A test text for AT-02, AT-06, AT-17, NT-04, NT-05, NT-09…NT-11 (SG-4), or "map as not checkable" | at S4-REVIEW |

Exit criterion 1 asks for an **independent** review ACCEPT of every S4 task. The reviews done in the Duet chat are not
independent (each RESULT/REVIEW file says so), so S4-REVIEW must either run independent reviews or record an owner
decision for that.

## What the sources say

- `G_methods.md` G-06: three methods `dcdc.boost_ccm`, `dcdc.buck_ccm`, `dcdc.dab_phase_shift`; CCM, ideal switches,
  ripple fraction as a design variable; errors MODEL_NOT_APPLICABLE (boost V_out ≤ V_in; DCM detected); vector
  TV-G06-001; device stresses go to G-07; inductor design to G-10.
- Formulas given: boost D = 1 − V_in/V_out, L = V_in·D/(f_sw·ΔI), I_L,rms = √(I_in² + ΔI²/12); DAB
  P = n·V1·V2·φ(1 − |φ|/π)/(2π f_sw L_σ). **No buck formula and no DAB vector** in the spec.
- Worksheet `worksheets/peep_methods.py::boost_ccm` is the only DC–DC code; `run_worksheets.py` checks only D = 0.36
  (TV-G06-001) on 480 V → 750 V, 104.2 kW, 20 kHz, 30 % ripple. Full worksheet output: D 0.36, I_in 217.083 A,
  ΔI 65.125 A, L 132.668 µH, I_pk 249.646 A, I_L,rms 217.896 A.
- RC-151: TV-G06-001 is checked only at worksheet level; it moves with S4.
- No DC–DC topology or stage exists. Reusable parts: `cell.halfbridge` (topo.cells), `pos.inductor`
  (topo.inverters 2.10.0 family), port type `DC_BUS_2W`, conversion function `DC_DC` (allowed by the schema).
- OI-174: values do not pass across port bindings, so V_in cannot come from the battery stage.
- OI-185 (from S4-BAT): battery current and end-of-discharge voltage checks may come "with the DC-DC interface".

## Owner card (recommended answer first)

| Q | Question | (a) recommended | (b) | (c) |
|---|---|---|---|---|
| Q1 | Which G-06 methods now | `dcdc.boost_ccm` only (the one with a worksheet and TV-G06-001); buck and DAB → OI-186 | boost + buck (buck has no source formula or vector: we write both) | all three incl. DAB (isolated topology, transformer; no vector) |
| Q2 | Where the method attaches | new `topo.dcdc` 1.0.0: `dcdc/boost` 1.0.0, DC_DC, stage `dcdc.boost.stage` with slots `cell` (cell.halfbridge) and `l_in` (pos.inductor), ports `DC_LO` and `DC_HI` (DC_BUS_2W) | a bare stage with the two ports and no slots (like `bat.string.stage`) | attach to `bat.string.stage` (method-only, no DC–DC object) |
| Q3 | Outputs | one method, six outputs: D, I_in, ΔI, L, I_pk, I_L,rms (all worksheet values) | D and L only | — |
| Q4 | Errors | MODEL_NOT_APPLICABLE for V_out ≤ V_in and for DCM (ripple fraction ≥ 2, valley current ≤ 0) with a note | V_out ≤ V_in only (worksheet behaviour) | — |
| Q5 | Rules | none now; inductor and device checks go to G-10/G-07, battery current/voltage stays OI-185 | one SOFT rule: CCM margin | — |
| Q6 | Inputs | stage definitions entered on the stage (`dcdc.boost.v_lo`, `v_hi`, `p`, `f_sw`, `ripple_frac`); cross-port passing stays OI-174 | wait for cross-port passing | — |
| Q7 | Checks | TV-G06-001 as a method vector with all six worksheet values, edge vectors (V_out ≤ V_in, DCM), a FIXTURE design through the API; RC-151 updated | method vectors only | — |
| Q8 | Process | build and review in the chat; the PR's full CI is the proof | independent review first | — |

## Scope if all (a)

- New: `tools/packages/build_s4dcdc_packages.py`; `packages/fixtures/topo.dcdc@1.0.0.json`,
  `methods.dcdc@1.0.0.json`, `params.core@1.13.0.json` (about 11 `dcdc.boost.*` definitions);
  `src/peep/analysis/methods/kernels/dcdc_boost_ccm_v1_0_0.py` (one new frozen kernel, as S4-NP Q5 allows);
  `tests/contracts/test_s4dcdc_packages.py`; `tests/db/test_s4dcdc_api.py`.
- Changed: `packages/fixtures/HASHES.json`; `tests/db/api_support.py` (PACKAGES); `tests/contracts/test_shipped_packages.py`
  (count 54 → 57).
- Records: DR-083, OI-186…191, RC-151 note, `tasks/S4-DCDC/{TASK_BRIEF,DECISIONS,RESULT_r1,REVIEW_claude_S4DCDC_r1}.md`,
  HANDOFF, status.py.
- No migration and no change to existing `src/` files.
