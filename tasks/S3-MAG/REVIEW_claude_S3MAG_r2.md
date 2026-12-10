# Review — S3-MAG — DELIVERABLES — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Claude Opus 5.5), no part in the authoring; task review per DR-061; 2026-12-09 |
| Reviewed branch / commit | `task/S3-MAG` at `a9c8048` (fix diff `git diff e25d0fe..a9c8048`) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-MAG/REVIEW_claude_S3MAG_r1.md`, `RESPONSE_r1.md`, `DECISIONS.md` (M-01…M-11); `docs/adr/DR-070.md`; `register_data.py` rows RC-106…RC-110, OI-097…OI-101, DR-070; the fix diff in full for the kernels `filter_lc_standalone_v1_0_0.py`, `mag_core_loss_igse_v1_0_0.py`, `mag_core_choice_envelope_v1_0_0.py`, `mag_winding_loss_v1_0_0.py` (unchanged, read for the range question), `src/peep/revision/service.py`, `src/peep/analysis/runs.py` (status propagation), `src/peep/components/fixtures.py`; the three packages `params.magnetics@1.0.0`, `methods.magnetics@1.0.0`, `topo.inverters@2.10.0`; `packages/components/fixture_devices.json`; `tests/db/test_s3mag_api.py`, `tests/analysis/methods/test_s3mag_methods.py`; Rev 3.0 `F_topology.md` T-3 / CV-02, RC-087 in `Y_appendix_A.md`; for item 2: `fixture_devices.json`, `packages/fixtures/` listings and the commit messages on `main` `fb3ae3f`, `task/S3-COMP` `31773e4`, `task/S3-ENV` `96d134b`, `task/S3-IMP` `ffacf78`, `task/S3-LOSS` `ede04b5`, `task/S3-THERM` `079f8ed` |
| Outcome | **ACCEPT** (with the MINOR findings and observations below; none is MAJOR). Both round-1 MAJOR findings are closed through the real HTTP path: no filter at or near resonance and no over-fluxed inductor comes out OK any more. |

## Summary in plain words

I re-checked every round-1 finding through the API against PostgreSQL, with values entered in µF, nF and mF, on an
exported copy of `a9c8048`. All nine are closed. The four planted defects that round 1's tests missed (Pa, Pb, Pd, Pe)
are now caught. Of 16 new defects planted against the fixes, 14 are caught. The two that survive are a boundary case
(no change needed) and a rule that could read the wrong value without any test noticing (PR-S3MAG-013).

New points, all MINOR or observations:

- OI-097's merge instruction is now out of date. S3-THERM renumbered its version to `topo.inverters` 2.11.0 earlier
  today, and 2.11.0 is the number OI-097 proposes for the merged version (010).
- Declaring the output inductor's terminals "not required" stops the structural check CV-02 from reporting that the
  inductor is connected to nothing. CV-02 blocks a release (011).
- For the inductor as built, only the flux is checked. A winding that needs 298 % of the core window still comes out
  OK (012).

## Validation runs (quoted)

All runs: `PEEP_TEST_DSN="host=/tmp/pg5558 port=5558 user=postgres dbname=postgres"`, `PEEP_REQUIRE_DB=1`, on
`git archive a9c8048` exported to `/tmp/rev-mag/mag2/`. My probe file `tests/db/test_zz_mag_r2_probes.py` exists only in
that copy. After the mutation runs, an md5 comparison of the whole copy against the export showed only my probe file
different.

**V1. S3-MAG test files and every test file that reads `fixture_devices.json`.** I did not rerun the full suite
(author: 2,732 passed + 267 skipped).

```
$ pytest -q tests/analysis/methods/test_s3mag_methods.py tests/db/test_s3mag_api.py tests/db/test_s3comp_api.py \
            tests/contracts/test_shipped_packages.py tests/contracts/test_registers_in_sync.py \
            tests/golden/test_reuse_applicability.py
297 passed in 75.73s
```

**V2. Probes q1–q5 through HTTP (round-1 probes p2–p8 redone on the head).**

```
q1 resonance (L 300 µH, f_out 50 Hz, f_sw 16 kHz)                                   status            kept values
   f_out, C rounded to 6 dp in µF                                                 MODEL_NOT_APPLICABLE  none
   f_out, C·(1+0.9e-6) µF   (inside 1e-6)                                         MODEL_NOT_APPLICABLE  none
   f_out, C·(1±1.1e-6) µF   (just outside)                                        OUT_OF_MODEL_RANGE    gain 909091, finding
   f_out, 3 significant digits: 33800 µF and 33.8 mF                              OUT_OF_MODEL_RANGE    gain 1285.5, finding
   f_sw,  C rounded to 4 dp in nF / C·(1+0.9e-6) nF                               MODEL_NOT_APPLICABLE  none
   f_sw,  C·(1+1.1e-6) nF                                                         OUT_OF_MODEL_RANGE    atten +119.2 dB, finding
   f_sw,  3 significant digits: 330 nF and 0.33 µF                                OUT_OF_MODEL_RANGE    atten +65.3 dB, finding
   50 µF (f_r 1299.5 Hz)                                                          OK                    −43.556 dB, no finding
   f_r 8001 Hz (just above f_sw/2) / 499 Hz (just below 10·f_out)                 OUT_OF_MODEL_RANGE    margins −1.0 Hz
   f_r 501 Hz                                                                     OK                    margin_low +1.0 Hz
q2 inductor as built (B_max 1.2 T unless stated)              b_pk [T]   core-loss status     rule mag.core_choice
   CORE-C N 29                                                1.1722     OK                   PASS
   CORE-C N 29, B_max 1.17 T / 1.18 T                         1.1722     OUT_OF_MODEL_RANGE / OK
   CORE-C N 3                                                 11.3316    OUT_OF_MODEL_RANGE (P_core 3274 W kept)   PASS
   CORE-A N 29                                                2.3445     OUT_OF_MODEL_RANGE (90.48 W kept)         PASS
   CORE-A N 57 (window use 2.98, limit 0.85)                  1.1928     OK, winding OK, no finding                PASS  (012)
   CORE-B N 38 (window use 0.99, limit 0.85)                  1.1928     OK, winding OK, no finding                PASS  (012)
   CORE-C N 2.5                                               —          PARAM_RANGE_VIOLATION (core and winding), assessment INCOMPLETE
q3 envelope and rule
   ΔT_max 20 K, rule instantiated     INFEASIBLE, 'HARD FAIL: mag.core_choice at sys/inverter[1]/l_out in ENV-S3/OP1'
   ΔT_max 20 K, rule not instantiated INCOMPLETE, 'no constraint instance was checked (allocate a requirement first)'
   fringing limit 0.1 (design flagged) design choice 3 OUT_OF_MODEL_RANGE → envelope 3 OUT_OF_MODEL_RANGE → rule PASS
   l_out unassigned                    rule still instantiated at …/l_out and evaluated (PASS)
   candidate 3 unassigned              envelope UNKNOWN_INPUT → rule UNKNOWN → INCOMPLETE (never defaulted)
q4 entry ranges: k_u 1 → 200; k_u 1.0001, k_u 0, fill_max 0, t_winding −273.15 °C, 0 K, J 0, ΔT_max 0, L 0 and −1 µH,
   A_cu 0 mm², f_out −50 Hz → 422 PARAM_RANGE_VIOLATION; N 1 → 200; N 2.5 → 200 at entry, then PARAM_RANGE_VIOLATION
   in the core-loss and winding kernels, assessment INCOMPLETE; T −250 °C (entered as CONSTRAINT) → winding kernel
   PARAM_RANGE_VIOLATION (R(T) ≤ 0), INCOMPLETE
q5 reasons of the worksheet design: only CV-02 for the switches' TH_CASE terminals (from topo.cells, older than this
   task); none for l_out or l_core_k. Rule row: stage_path …/l_out, HARD, PASS, margin 2.0,
   input inv.vsi2l.stage.l_f_core_choice_envelope from mag.core_choice_envelope@1.0.0
```

The round-1 test author's results for 005 (release-check wording) and 007 (role table) are confirmed by the
mutations below.

**V3. Planted defects** (`/tmp/rev-mag/mutm2/run.py`). Each defect alone. Kernel and builder defects were followed by a
rebuild with `tools/packages/build_s3mag_packages.py`, so that the kernel hashes match. Then the two S3-MAG test files
were run with `-x`:

| ID | Defect | Result | Failing test |
|---|---|---|---|
| Pa | `l_out` role CORE_CANDIDATE | caught | `test_the_magnetics_chain_runs_through_the_api_…` |
| Pb | CORE_CANDIDATE accepts INDUCTOR and FILM_CAPACITOR | caught | `test_inductor_parts_go_to_the_output_inductor_and_capacitors_nowhere` |
| Pd | OUTPUT_INDUCTOR refuses INDUCTOR | caught | same |
| Pe | topology 1.10.0 loses DC_LINK_ESR_LOSS | caught | `test_topology_1_10_keeps_every_binding_slot_and_constraint_of_1_5` |
| Pf | invented validity range on read-through `pos.core_candidate.r_th_sa` | missed (as expected; only a review can find an invented attribute) | — |
| N1 | RES_TOL 1e-2 | caught | package load (vectors) |
| N2 | RES_TOL 1e-13 | caught | package load |
| N3 | window: upper bound f_sw/2 not checked | caught | package load |
| N4 | window boundary `<` instead of `<=` | caught | package load |
| N5 | resonance guard only at f_out | caught | package load |
| N6 | b_pk without ΔI/2 | caught | package load |
| N7 | flux flag at equality (`>=`) | **missed** | — (a boundary with no practical effect; no change asked) |
| N8 | flagged core-loss values dropped | caught | `test_the_inductor_as_built_reports_its_peak_flux_…` |
| N9 | envelope: feasible at any point, not every point | caught | `test_the_envelope_choice_is_the_first_core_feasible_at_every_point` |
| N10 | envelope ignores an unknown context | caught | `test_each_kernel_is_vectorised_…[mag.core_choice_envelope]` |
| N11 | rule `GT 1` instead of `GE 1` | caught | chain test |
| N12 | rule SOFT instead of HARD | caught | `test_no_feasible_core_…` |
| N13 | rule reads the per-point `l_f_core_choice` instead of the envelope result | **missed** | — (PR-S3MAG-013) |
| N14 | `n_turns` range removed | caught | package load |
| N15 | candidate-core wording on every release-check finding | caught | `test_the_release_check_names_a_candidate_core_as_a_catalogue_entry` |
| N16 | resonance measure with ω instead of ω² | caught | package load |

Result: 18 of 21 caught. Pf and N7 are expected misses; N13 is a real test gap.

## Closure of the round-1 findings

| ID | Severity r1 | Closure | Evidence |
|---|---|---|---|
| PR-S3MAG-001 | MAJOR | VERIFIED_CLOSED | V2 q1. The tolerance 1e-6 works as stated: values just inside and just outside it behave as expected, in µF, nF and mF. **Is 1e-6 too tight?** Yes, a value typed with 3 significant digits (33800 µF, 330 nF) lies about 1e-3 from resonance and passes the tolerance. That does not matter: any f_r near f_out or f_sw is outside the G-11 window 10·f_out < f_r < f_sw/2, so the result is OUT_OF_MODEL_RANGE with a finding and never OK. The kept values (gain 1285, "+65 dB attenuation") mean nothing physically, but they are flagged, as D.11.3 allows. The tolerance is an owner card (M-11). |
| PR-S3MAG-002 | MAJOR | VERIFIED_CLOSED | V2 q2. b_pk = L·(√2·I_rms + ΔI_pp/2)/(N·A_e) matches the G-10 example (1.1722 T for CORE-C, N 29). Above B_max the result is flagged with the values kept, and the boundary is exact (1.17 / 1.18 T). The rule is still only a warning: an 11.3 T inductor does not change the verdict (OI-081 a, N-03). This follows the narrowest correction round 1 offered, so it is not a defect. Whether it should be a HARD rule is an owner question below. The window and temperature of the inductor as built are still unchecked (012). |
| PR-S3MAG-003 | MINOR | VERIFIED_CLOSED | V2 q3: no feasible core gives INFEASIBLE with a HARD FAIL finding. An unknown candidate is never defaulted, and a flagged choice reaches the rule as a warning. Note: the verdict needs the rule instance. Without it the run is INCOMPLETE ("no constraint instance was checked"), or the rule is listed under coverage when other rules exist (RC-087, framework behaviour). The rule's binding to the envelope result is untested (013). |
| PR-S3MAG-004 | MINOR | VERIFIED_CLOSED | V2 q4: the eight cases and twelve more boundaries. Non-integer N passes entry but is refused by the kernels (PARAM_RANGE_VIOLATION → INCOMPLETE), as the response says. A range cannot express "whole number". T > −273.15 °C is the range of the quantity. The winding kernel refuses a temperature where R(T) ≤ 0, so −250 °C ends as INCOMPLETE, not as a negative resistance. |
| PR-S3MAG-005 | MINOR | VERIFIED_CLOSED | RC-109 is a CONFLICT that cites H.5 and H.7 and lists the four consequences. M-02 recommends (b). OI-101 adds the release-check exclusion. The wording is checked by a test (N15 caught). |
| PR-S3MAG-006 | MINOR | VERIFIED_CLOSED for the round-1 text | Corrected as asked. S3-THERM has since moved to 2.11.0, so OI-097 is out of date again: see 010. |
| PR-S3MAG-007 | MINOR | VERIFIED_CLOSED | Pa, Pb, Pd and Pe are caught (V3). |
| PR-S3MAG-008 | OBS | VERIFIED_CLOSED | RC-110 and the OI-098 unit-convention text are present. |
| PR-S3MAG-009 | OBS | VERIFIED_CLOSED | M-03 says it is stricter than D.14.3. M-07 reads R_th,sa as MAX: the read-through designator is MAX, and the three cores are relabelled MAX with an "author-chosen FIXTURE designator" note. |

## Item 2: side effects

**(a) Core designators TYP → MAX in `packages/components/fixture_devices.json`.**

- `fixture_devices.json` is byte-identical (md5 `8f062fef…`) on `task/S3-COMP` `31773e4`, `task/S3-ENV`, `task/S3-IMP`,
  `task/S3-LOSS` and `task/S3-THERM`, and is absent on `main`. Only S3-MAG changes it, so a three-way merge takes
  S3-MAG's version without a conflict.
- I found no golden content hash, replay hash or test that pins a core's content hash or `r_th_sa` designator on any
  of these branches. `test_s3comp_api.py` (line 597) checks only the set of fact keys of the cores, and the worksheets
  carry no designators. Content hashes are computed when a database loads the fixtures.
- **What the integration must regenerate or re-pin:** no test files, golden vectors or worksheets. It must (1) rebuild
  the merged `topo.inverters` version, including `OUTPUT_INDUCTOR_CORE_CHOICE` and `mag.core_choice` (010), plus the
  usual `api_support.PACKAGES`, the shipped-package count and the registers (`register_data.py` → CSV/XLSX/`T_governance.md`/`Y_appendix_A.md`);
  and (2) re-seed any persistent database (dev, demo, S3-ENV environments) that loaded the FIXTURE cores before
  `a9c8048`. Such a tenant keeps TYP-labelled cores, so the MAX read-through of `pos.core_candidate.r_th_sa` would give
  MISSING_COMPONENT_DATA, and the loader cannot reload the same MPN into the same tenant. Revisions frozen against old
  core rows keep their own pinned content hashes. Only round-1-era test databases could hold such revisions, and those
  are dropped after each run.
- Observation (015): the content changed while the label `FIX-CORE-x#A` and the datasheet record stayed the same. The
  same reference therefore names different content in databases loaded before and after. Section D pins the content
  hash, so integrity is not affected.

**(b) In-place edits under the DR-065 precedent.** `params.magnetics` 1.0.0, `methods.magnetics` 1.0.0 (now five
methods) and `topo.inverters` 2.10.0 are on no other branch and not on `main`. The DR-065 precedent (task packages not
yet merged can be corrected in place) applies. Acceptable.

**(c) CL-S3MAG-002.** For `pos.core_candidate` (a catalogue entry, not a part) "terminal not required" is right; it
need not have a terminal at all. For `pos.inductor` it hides a real gap: the output inductor is a physical part in
series in the AC path, and topology 1.10.0 connects it to nothing (OI-101). Rev 3.0 F T-3 / CV-02 ("every required
terminal belongs to exactly one net or carries a NOT_CONNECTED declaration") is reported for WORKING and blocks RELEASE
(P6). With `required: false`, the release gate no longer sees the floating inductor. The switches' unconnected TH_CASE
terminals keep their CV-02 finding, so this is also inconsistent with the existing practice: see 011.

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3MAG-010 | MINOR | `register_data.py` OI-097; `docs/adr/DR-070.md` item 1; `RESULT_r1.md` §5/§7 | OI-097 says S3-THERM ships `topo.inverters` 2.7.0 and 2.8.0, and proposes the merged version "next free: 2.11.0 / topology 1.11.0". Since `079f8ed` (today) S3-THERM ships 2.11.0 (topology 1.11.0, renumbered from 2.8.0, with S3-LOSS's content merged in). The proposed merged number now collides with a task version. | `git ls-tree origin/task/S3-THERM packages/fixtures/` (2.7.0, 2.11.0; no 2.8.0); S3-THERM commit message "topo.inverters 2.8.0 renumbered to 2.11.0 … 2.10.0 by S3-MAG" | In OI-097 (and DR-070 item 1, RESULT): S3-THERM ships 2.7.0 (S3-LOSS) and 2.11.0 / topology 1.11.0; the merged version is the next free one, **2.12.0 / topology 1.12.0**, built from S3-THERM's 2.11.0 content plus S3-MAG's five analyses, the rule `mag.core_choice`, the two object types and four slots. Regenerate the registers. | PR-S3MAG-006 | NEW |
| PR-S3MAG-011 | MINOR | `topo.inverters@2.10.0` object type `pos.inductor` (terminals A, B `required: false`); `build_s3mag_packages.py`; CL-S3MAG-002; OI-101 | Declaring the output inductor's terminals not required stops CV-02 from reporting that a physical series part is in no net. CV-02 blocks RELEASE (F T-3, P6). The existing practice (switch TH_CASE) leaves CV-02 open. | Package JSON; V2 q5 (no CV-02 for l_out; TH_CASE CV-02 present); F_topology.md T-3, CV-02 | Set `required: true` on `pos.inductor` A and B again (in place, 2.10.0). Keep `pos.core_candidate`'s terminal not required (or remove it). In `test_no_feasible_core_…`, expect CV-02 for `l_out.A`/`l_out.B` and none for `l_core_k`. Say in OI-101 that this finding stays until a topology version puts L into the AC path. The verdict does not change in practice: every design is already INCOMPLETE through TH_CASE CV-02. If the author prefers to keep the suppression, record it as a decision on the owner card (M-01 or a new card) and in OI-101, with the obligation to restore `required: true`. | CL-S3MAG-002 | NEW |
| PR-S3MAG-012 | MINOR | `DECISIONS.md` M-04; OI-098/OI-101; `params.magnetics` (`pos.inductor` has no `a_w`, no `r_th_sa` read-through) | For the inductor as built, only the flux is checked. Its window fill and temperature rise are not checked and cannot be (no A_w, no R_th,sa read for `l_out`). CORE-A with N 57 (window use 2.98 against 0.85) and CORE-B with N 38 (0.99) at `l_out` give all OK, no finding, rule PASS. M-04 names only the flux check, so a reader would think the inductor as built is now checked. Round-1 002 correction (2), a finding when `l_out` differs from the chosen candidate or an explicitly accepted gap, was half done. | V2 q2 | In M-04 add: "window fill and temperature rise of the inductor at `l_out` are not checked; only the chosen candidate is checked against them". Add the same to OI-101 (or a new OI) with the remedy: read `a_w`/`r_th_sa` at `l_out` and check them, or report a finding when the `l_out` core or N differs from candidate `choice` / `c{choice}_n`. Owner question below. | PR-S3MAG-002 (2) | NEW |
| PR-S3MAG-013 | MINOR | `tests/db/test_s3mag_api.py::test_the_choice_over_the_envelope_needs_one_core_feasible_at_every_point` | No test checks that the HARD rule reads the envelope result. If the rule reads the per-point choice `l_f_core_choice` instead, every test passes (N13), although that is exactly the H.5 envelope defect 003 fixed. The fixture cases cannot tell the two apart (per point 3/0 and 3/2). | V3 N13 | In the envelope test, assert that every `mag.core_choice` result names `inv.vsi2l.stage.l_f_core_choice_envelope@sys/inverter[1]` in `explanation.inputs` (the API returns it: V2 q5). Or add a package test that the rule's `lhs.param` is the envelope definition. | PR-S3MAG-003 | NEW |
| PR-S3MAG-014 | OBSERVATION | `tasks/S3-MAG/DECISIONS.md` lines 23–24 (M-11) | The M-11 row comes after a blank line, so it is not part of the owner-card table. Its cell text "\|1 − (f/f_r)²\|" contains unescaped pipes, so it breaks into extra columns when rendered. | File text | Remove the blank line and write `abs(1 − (f/f_r)²)` or escape the pipes as `\|`. | — | NEW |
| PR-S3MAG-015 | OBSERVATION | `packages/components/fixture_devices.json` cores | The content changed (designator) under the unchanged label `#A` and datasheet record. The same reference names different content in old and new databases. Integrity is safe (section D pins the hash). | Item 2 (a) | No change required. Listed for the integration's re-seed note. | PR-S3MAG-009 | NEW |

## Acceptance-criteria check (changes since round 1 only)

| AC | Status | Note |
|---|---|---|
| 5 (filter at resonance) | MET | Through the API, in several units (V2 q1). |
| Flux limit G-10 item 9 for the inductor as built | MET as a warning | Owner question on HARD. |
| No feasible core is a finding | MET | With the rule instance (V2 q3). |
| Others | MET (round 1) | Unchanged; V1 passes. |

## Validation-claims check

RESPONSE_r1 claims 13 of 13 mutants caught; my re-plants of Pa, Pb, Pd and Pe agree. I verified its claimed tests and
behaviour through HTTP (V2) and found no claim that is not supported. I did not rerun the full suite (2,732 + 267), as
instructed.

## Items the reviewer could not verify

- The full suite on this tree; only the six files in V1.
- The merged S3 package set (none exists yet). Item 2 is from branch contents and package listings.
- Whether any persistent (non-test) database already holds the old FIXTURE cores. I could not see one from here.

## Decisions the reviewer believes need the owner

1. **Flux limit as HARD (002 follow-up).** An inductor at 11.3 T (physically impossible: no soft magnetic
   material saturates much above about 2.4 T) is only a warning today, and the verdict can be FEASIBLE (OI-081 a). Recommended: an
   OBJECT-scoped HARD topology rule `pos.inductor.b_pk ≤ inv.vsi2l.stage.l_f_b_max` at `l_out`, the same pattern as
   `mag.core_choice`, because G-10 item 9 states B̂ ≤ B_max as a design constraint.
2. **M-11 tolerance 1e-6.** Acceptable: the G-11 window catches every practical near-resonant entry (V2 q1). The owner
   should still confirm the number.
3. **Inductor as built vs. the chosen core (012).** Check window and temperature at `l_out`, report a finding when it
   differs from the choice, or accept the gap explicitly.
4. **CL-S3MAG-002 (011).** Restore `required: true` on the inductor's terminals (recommended), or keep the suppression
   as a recorded decision.
5. M-01…M-11 otherwise as listed in `DECISIONS.md` (all PROPOSED).
