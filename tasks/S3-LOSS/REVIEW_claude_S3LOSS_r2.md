# Review — S3-LOSS (G-07 device losses) — DELIVERABLES — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Opus 5.5), no part in the authoring; task review round 2, 2026-12-09 |
| Reviewed branch / commit | `task/S3-LOSS`, head 59a1f7a; rework diff `03dbfb5..59a1f7a` (merge of `task/S3-IMP` ffacf78 as 7c1a4db, fixes c9dd525, response 59a1f7a) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-LOSS/REVIEW_claude_S3LOSS_r1.md`, `RESPONSE_r1.md`, `DECISIONS.md` (diff); `tasks/S3-IMP/RESPONSE_r2.md`, `REVIEW_claude_S3IMP_r2.md` (reviewer copy); `docs/adr/DR-065.md`, `DR-067.md` (item 7), `DR-068.md` (items 1, 11, 12); register rows RC-102…RC-105, OI-090 (diff of `register_data.py`); source diff of the four changed kernels (`wave_2l_carrier_based`, `loss_conduction_generic`, `loss_switching_generic`, `ripple_dc_current_2l`, all `_v1_0_0.py`), the other twelve kernels' docstrings (scheme assumptions), `runs.py` (diff: `_kernel_value`, `rule_read_contexts`, `check_rules`, `_reader`, `_range_errors`, `_flagged`, `replay_run`), `impact.py` (diff), `methods/base.py::verify_kernel`; `packages/fixtures/methods.losses@1.0.0.json`, `methods.dclink@1.0.0.json`, `topo.inverters@2.7.0.json` (bindings); `tests/db/test_s3loss_api.py` (helpers and the new tests), `tests/db/test_s2st_api.py` (TC-05 trace change), `tests/db/test_s3plan_api.py` (`_or_rule`, `fixture_packages`, `SPWM`) |
| Outcome | **ACCEPT** — all six round-1 findings and PR-S3IMP-009/010 are closed and verified through HTTP. Two new items, neither MAJOR: PR-S3LOSS-007 (MINOR: the replay claim in DR-067 item 7 and RESPONSE_r1 §2 is not quite right — a frozen run whose TC-05 was already ERROR replays as REPRODUCED_WITHIN_TOLERANCE, not REPRODUCED or NOT_REPRODUCED) and PR-S3LOSS-008 (OBSERVATION: the stated consequence of the in-place package change is true but understated) |

## Validation runs (by the reviewer)

PostgreSQL 16 at `/tmp/pg5556`, `PEEP_REQUIRE_DB=1`, on scratch copies of 59a1f7a under `/tmp/rev-therm/`
(`loss_copy` for probes, `loss_mut` for planted defects). The full suite was not rerun (instruction; author: 2,773
passed, 267 skipped). Probe files: `loss_copy/tests/db/test_zz_r2_loss.py` (new), `test_zz_r1_loss.py` (the round-1
probes, adapted only to enter SPWM), `test_zz_review_imp.py` / `test_zz_review_imp_r2.py` (the S3-IMP reviewer's
probes); log `/tmp/rev-therm/logs/loss_r1probes.log`.

1. **PR-S3LOSS-001, every scheme through HTTP** (`test_zz_r2_loss.py`, FIXTURE IGBT at six positions; LOSS analyses
   plus DC_LINK_RIPPLE_CURRENT and DC_LINK_ESR_LOSS planned):

   | Modulation entered | Waveform, conduction, switching, ripple | Totals, ESR loss | Findings that name the scheme | Line current, m |
   |---|---|---|---|---|
   | SPWM_3H | MODEL_NOT_APPLICABLE, no value | MODEL_NOT_APPLICABLE (passed on) | 49, each "modulation SPWM_3H: …" | OK |
   | SVPWM | MODEL_NOT_APPLICABLE, no value | MODEL_NOT_APPLICABLE | 49, "modulation SVPWM: …" | OK |
   | DPWM60 | MODEL_NOT_APPLICABLE, no value | MODEL_NOT_APPLICABLE | 49, "modulation DPWM60: …" | OK |
   | not entered at all (no row) | UNKNOWN_INPUT | UNKNOWN_INPUT | 49, "input modulation is UNKNOWN (binding inv.vsi2l.stage.modulation@…)" | OK |
   | SPWM (round-1 probe file) | OK, 263.69 W at the G-07 example | OK | none | OK |

   The ripple finding text names "the G-03 closed form", the loss kernels "the G-07 waveform model". A value outside
   the enum (`SVPWM2`) is refused at entry (422 VALUE_FORM_MISMATCH); a per-point modulation is refused (422
   CONTEXT_TYPE_NOT_ALLOWED: the definition is DESIGN_WIDE only), so a run cannot mix schemes per point.
2. **Sweep claim** ("no other bound method's formula assumes a scheme"): I read the docstrings of all sixteen kernels
   bound by `topo.inverters` 2.7.0. `dc.min_voltage_2l` already takes the modulation (m_max per scheme, DPWM60 →
   MODEL_NOT_APPLICABLE); `mod.index` is the definition of m and leaves the range check to consumers; `cap.esr_loss`
   is P = I²·ESR on the ripple current it is given (it inherits MODEL_NOT_APPLICABLE, item 1); rectifier, AC,
   efficiency, hold-up and precharge do not involve the inverter modulation. The claim holds.
3. **Round-1 probes rerun** (`test_zz_r1_loss.py`, 14 probes, all pass): losses at my two operating points with n = 1
   and 3 still within **0.0028 %** of my own G-07 closed forms (P_semis 3623.260 / 1391.725 W against 3623.282 /
   1391.734 W at n = 3); LINEAR at 160 °C kept and flagged (88.594 W against my 88.594 W); FORBIDDEN boundaries 25 / 150 °C
   inside; TYP + MAX binds TYP, MAX only → MISSING_COMPONENT_DATA; mJ/kA curve gives the same loss; T_j unknown per
   point → UNKNOWN_INPUT in that point only; status precedence as round 1; the round-1 DPWM60 probe now gives
   MODEL_NOT_APPLICABLE with no value; all six tamper cases (axis grid, test condition, deleted curve, designator,
   swapped assignment, swapped pin) → 409 LOCKFILE_INTEGRITY_FAILURE with exactly one security event and quarantine;
   a DRAFT curve change → freeze refused; topology 2.6.0 designs keep `^2.0` unresolved.
4. **PR-S3IMP-009** (the S3-IMP reviewer's RANGE2 probe on 59a1f7a): TC-84 with `v_dc_hi` DESIGN_WIDE 900 V, points
   800 V, newer range 0…850 V → **ERROR PARAM_RANGE_VIOLATION**, trace names context DESIGN_WIDE (was PASS); the old
   run is stale; the control (points UNKNOWN) → ERROR. The S3-IMP round-1 probes C16/C17 still show no false current.
   The TC-05 trace change in `test_s2st_api.py` adds exactly one line (context DESIGN_WIDE) to a result that was
   already ERROR; correct, because `check_constraint(…, DESIGN_WIDE)` reads `headroom` there.
   Side note, no finding: the S3-IMP reviewer's other probe (`v_ll_rms_required` DESIGN_WIDE 650 V, a newer version
   narrowing its range to ≤ 620 V) still gives PASS and no stale run. That is the PR-S2ST-013 design (`_reader`: a
   draft adopts a newer range only when the pinned definition has none; `v_ll_rms_required` already has "> 0"), not
   this rework.
5. **Golden hashes and cross-version replays** (real old software, `/tmp/rev-therm/probes/xv_a.py` / `xv_b.py`):
   built, run, frozen and replayed by **S3-IMP ffacf78**, then replayed by 59a1f7a (no migration; same Alembic head
   0020), before and after publishing every package:
   - S2 reference design: **REPRODUCED**, output hash d3ee97649aba, all integrity flags true.
   - S2 reference design with `headroom` = −0.1 stored past entry (the S2-ST probe; TC-05 ERROR; WORKING freeze):
     **REPRODUCED_WITHIN_TOLERANCE**, stored output hash d9f23fa13b9b, replay c45d7b063398, difference text "output
     hash differs; method outputs within tolerance, rule results and assessment identical". See PR-S3LOSS-007.
   No golden hash of the suite changed: confirmed for the S2 reference design above and by the author's 2,773-test run
   (`worksheets/run_worksheets.py` 36/36 per the response; not rerun by me).
6. **In-place change of `methods.losses@1.0.0` and `methods.dclink@1.0.0`** (`probes/immut_a.py`, `immut_b.py`): an
   install created by the round-0 software (5bdede3) with its own 1.0.0 files, then the new 1.0.0 files published by
   59a1f7a → **PACKAGE_IMMUTABLE** for both. The stated consequence is true; see PR-S3LOSS-008 for what it leaves out.
7. **Planted defects** (`/tmp/rev-therm/mut_loss_r2.py`, log `logs/mut_loss_r2.log`; kernel hashes re-pinned in the
   package for kernel mutations), against `test_s3loss_methods.py`, `test_s3_scalar_methods.py`, `test_s3loss_api.py`,
   `test_s3imp_api.py`, `test_s3plan_api.py`:

   | # | Defect | Result |
   |---|---|---|
   | K06 | switching: V_ref ≤ 0 accepted (round-1 miss) | **caught** (vector TV-G07-S3L-S13 at package load) |
   | F02 | designator ignored (round-1 miss) | **caught** (`test_a_part_with_a_typ_and_a_max_curve…`) |
   | F03 | replay does not list a changed interpolator (round-1 miss) | **caught** (`test_replay_on_another_curve_interpolator…`) |
   | F04 | curve digest includes the datasheet row id (round-1 miss) | **caught** (`test_the_curve_digest_is_the_same_in_two_tenants`) |
   | F05 | stale list ignores curve changes (round-1 miss) | **caught** (`test_a_changed_curve_stales_exactly…`) |
   | F06 | curve value quantity not checked (round-1 miss) | **caught** (`test_a_curve_with_the_right_axes_but_another_value_quantity…`) |
   | M1 | switching: SVPWM computed as SPWM | caught (vectors) |
   | M2 | ripple: SPWM_3H computed as SPWM | caught (`methods.dclink` vectors) |
   | M3 | waveform: unentered modulation defaulted to SPWM | caught (vectors) |
   | M4 | conduction: the MODEL_NOT_APPLICABLE note no longer names the scheme | caught (HTTP modulation test) |
   | M5 | switching: idle-device T_j check removed (PR-S3LOSS-006) | caught (vector S14) |
   | M6 | impact: curve inputs not fingerprinted (PR-S3IMP-010) | caught (curve-change staleness test) |
   | M7 | `check_rules`: range check back to the old contexts (PR-S3IMP-009) | caught (`test_a_value_outside_a_range_published_after_its_entry_never_gives_pass`) |
   | M8 | `check_rules`: OUT_OF_MODEL_RANGE warnings (`_flagged`) back to the old contexts | **missed** (304 passed) |
   | M9 | `rule_read_contexts`: an aggregating EACH_CONTEXT rule reads only its own point | caught (`test_an_each_context_rule_with_an_envelope_aggregation_is_stale_in_every_point`) |
   | M10 | conduction: idle-device T_j check removed | caught (vector C10) |

   **16 planted, 15 caught, 1 missed.** All six round-1 misses are now caught. M8 is the second half of the PR-S3IMP-009 fix (the warnings use the same
   contexts as the range check); no test proves it. It changes only the warnings in a rule's explanation, never a
   verdict, so it is mentioned here and not raised as a finding.

## Closure of round-1 findings

| ID | Severity | Closure | Verification |
|---|---|---|---|
| PR-S3LOSS-001 | MAJOR | **VERIFIED_CLOSED** | Item 1: SPWM_3H, SVPWM, DPWM60 → MODEL_NOT_APPLICABLE with a finding that names the scheme, for the waveform, conduction, switching and ripple methods (totals and ESR loss pass it on); unentered → UNKNOWN_INPUT; SPWM unchanged. Sweep claim holds (item 2). RC-102, OI-090 and card L-13 present. The ENUM path through `_kernel_value` is real (the value reaches the kernel as a string); the round-1 premise that only SCALAR values reach kernels was mine and was wrong |
| PR-S3LOSS-002 | MINOR | **VERIFIED_CLOSED** | RC-103 (L-01 placement), RC-104 (no selection by typed conditions; curve used as given, L-04/L-12), RC-105 (`^2.0` and the capability of the contract example) in `register_data.py` and `Reconciliation.csv`; DR-068 item 1 corrected |
| PR-S3LOSS-003 | MINOR | **VERIFIED_CLOSED** | Each of (a)–(f) is now a test; K06 and F02–F06 re-planted → all caught (item 7); the tamper test asserts one security event and has the condition and deleted-curve cases |
| PR-S3LOSS-004 | MINOR | **VERIFIED_CLOSED** | RESPONSE_r1 corrects the count to 15 (my round-1 count); RESULT_r1 left as a past report, which is the right way |
| PR-S3LOSS-005 | OBS | **VERIFIED_CLOSED** | M6 caught; the author's test stales exactly the switching and totals outputs after a DRAFT curve change |
| PR-S3LOSS-006 | OBS | **VERIFIED_CLOSED** | Vectors C10, C11, S14; M5 caught |
| PR-S3IMP-009 | MINOR (S3-IMP) | **VERIFIED_CLOSED** | Item 4 (RANGE2 → ERROR naming DESIGN_WIDE); M7 caught. The replay sentence in DR-067 item 7 needs a correction (PR-S3LOSS-007) |
| PR-S3IMP-010 | OBS (S3-IMP) | **VERIFIED_CLOSED** | As PR-S3LOSS-005 |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3LOSS-007 | MINOR | `docs/adr/DR-067.md` item 7; `tasks/S3-LOSS/RESPONSE_r1.md` §2 "Golden hashes"; `tasks/S3-IMP/RESPONSE_r2.md` | **The replay consequence of PR-S3IMP-009 is stated too narrowly.** The response says that "only a frozen run that evaluated an out-of-range value would now give a different trace or verdict and be NOT_REPRODUCED". A run frozen by the earlier software whose rule result was *already* ERROR (the S2-ST headroom case) also changes: its trace gains the DESIGN_WIDE line, so its output hash changes. The replay then reports **REPRODUCED_WITHIN_TOLERANCE** with the text "method outputs within tolerance, rule results and assessment identical". The method outputs are in fact identical, and the real difference (a rule explanation) is not named. No verdict changes, so this is a records issue | Cross-version probe (validation item 5): S3-IMP ffacf78 builds and freezes the S2 design with `headroom` −0.1 (TC-05 ERROR, two trace lines; output d9f23fa13b9b). 59a1f7a replays it: REPRODUCED_WITHIN_TOLERANCE, c45d7b063398. The S2 reference design without the bad value: REPRODUCED d3ee97649aba | In DR-067 item 7 (and in a note to RESPONSE_r1 §2), say: "a frozen run whose rule result was already ERROR on such a value gets one more trace line; its output hash changes and the replay reports REPRODUCED_WITHIN_TOLERANCE; a frozen run that evaluated the value into PASS/FAIL now gives ERROR and is NOT_REPRODUCED". Optional, in `replay_run`: when only the explanations differ, write "rule explanations differ (trace or warnings)" instead of the generic "method outputs within tolerance" sentence | — | NEW |
| PR-S3LOSS-008 | OBSERVATION | `docs/adr/DR-068.md` item 11; RESPONSE_r1 §3; the four kernel files (header "FROZEN kernel file: never edit; a change is a new method version") | **The in-place change is recorded honestly, but its consequence is understated.** Confirmed: an install that holds the round-0 1.0.0 files refuses the new ones (PACKAGE_IMMUTABLE, item 6). The record says only that "a revision frozen on such an install would no longer verify its kernel hash". In fact every run on such an install that uses one of the four changed kernels fails `verify_kernel`, frozen or not: its stored 1.0.0 manifests pin the old hashes, and the kernel files changed under the same names. That covers the S3-PLAN chain designs that run `ripple.dc_current_2l`. The kernels also still say "FROZEN … never edit" while they were edited. No owner install exists, so I accept the change on the lead's instruction | Code read: `methods/base.py::verify_kernel` compares the file's sha256 with the manifest pin; item 6 | Extend the consequence sentence in DR-068 item 11: "… and any run of `wave.2l_carrier_based`, the two loss methods or `ripple.dc_current_2l` on such an install fails its kernel check until the package is re-installed". From the first owner publication on, keep the "never edit" rule without exception | — | NEW |

## Items the reviewer could not verify

- The full suite on 59a1f7a (not rerun, by instruction) and CI on GitHub.
- `worksheets/run_worksheets.py` was not rerun in this round (round 1: 36/36; the rework does not touch it).

## Decisions the reviewer believes need the owner

Plain language:

1. **Modulation schemes (L-13, OI-090).** The loss and ripple calculations now refuse SVPWM, SPWM with third
   harmonic and DPWM60 with a clear "not applicable" message instead of quietly using the sine-triangle formulas.
   The owner chooses whether the other schemes are built later (a new method version) or stay refused.
2. **Changing a "frozen" calculation file before first publication (DR-068 item 11).** The lead allowed the four
   calculation files to be edited in place, because nothing has been published to the owner yet. The owner may want to
   confirm that this exception closes at the first owner publication.
