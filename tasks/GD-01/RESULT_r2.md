# Result report — GD-01 — round 2

| Field | Value |
|---|---|
| Task ID | GD-01 |
| Round | 2 (answers `PREREVIEW_claude_r1.md`, ACCEPT_WITH_OBSERVATIONS: 5 MINOR, 9 OBSERVATION; records the owner decisions of 2026-12-07) |
| Branch / head commit | `task/GD-01`. The round 2 commit follows `77c3176`; its hash and CI run are given in the final reply |
| status | COMPLETED |
| CI result on head commit | See the final reply. CI on the previous head `77c3176`: run 47686555027, success |

## Owner decisions recorded (2026-12-07; `DECISIONS.md`, word for word)

1. **OD-01b: "A: PEEP's own evaluator (Recommended)".**
   - DR-050 is APPROVED (owner, 2026-12-07) in `docs/adr/DR-050.md` and `register_data.py`.
   - The OD-01 row now states OD-01b APPROVED, so OD-01 is fully decided (OD-01a GA; OD-01b and OD-01c GD). The status vocabulary "SPLIT: …" is unchanged.
   - The decision is pinned in `tests/contracts/test_registers_in_sync.py`: OWNER_RECORD (DR-050 APPROVED, gate GD) and OWNER_CHOICES ("PEEP's own evaluator" in DR-050 and OD-01; "Yes, my rule replaces them" in RC-071).
   - **Gate GD is passed when branch `task/GD-01` is merged.** DCP-001 is not edited.
2. **CP §2.6 human steps: "Yes, my rule replaces them (Recommended)".** RC-071 now records:
   - Q3 was given before the CP text was read;
   - G1 (TC-04 reduced), G2, G3, G4, G5, G6 and G7 were measured;
   - the owner holds the WP4A/WP5 roles, and the human review steps are dropped for this decision.
3. **TC-04: "Add a role-union selector in S2 (Recommended)".** Recorded as an S2-EVAL item.
4. **Small items: "Settle all in the S2 evaluator task (Recommended)".** GD01-N-01…N-13 stay PROPOSED.

**S2-EVAL inputs:** these all come to the owner as proposals in the S2 evaluator task.

| Input | Origin |
|---|---|
| Role-union scope selector; TC-04 tested on clamps | Decision 3 |
| GD01-N-01…N-13 (evaluation conventions, `RESULT_r1.md`) | Decision 4 |
| GD01-N-14: margin meaning of the rewritten TC-03/TC-04 form `v_block_rated ≥ (stress + v_overshoot)/k_v`. The margin is scaled by 1/k_v compared with the WP4A form `v_block_rated · k_v ≥ …` (NEW in round 2, PR-GD01-002) | Decision 4 (margin definitions) |
| Governing-context field in rule results (RC-072) | Decision 4 |
| Error code for division by zero (G-5) | Decision 4 |
| Margin definitions for relative and set comparisons (G-3) | Decision 4 |
| Speed work toward 100,000 checks/s | Decision 4 |
| Error-code name EXPR_UNKNOWN_OPERATOR vs EXPR_UNKNOWN_FUNCTION (RC-070) | Recorded discrepancy |

## finding_responses

| Finding | Severity | Response | Action |
|---|---|---|---|
| PR-GD01-001 | MINOR | ACCEPTED | TC-04 is now stated as expressed **with reduced scope** (CONTROLLED_SWITCH only; G1 not fully met for TC-04) in `corpus/README.md` G-7, `RESULTS.md` (scope notes, limits) and DR-050 (evidence table). The S2 item is per owner decision 3. This corrects the r1 wording "All 12 TCs … expressed" (r1 summary, AC 3, G-7). **Sweep:** I checked the other 11 TCs' special checks against CP §2.6; only TC-04's role union is not exercised |
| PR-GD01-002 | MINOR | ACCEPTED | The TC-03 and TC-04 rewrite and its margin effect are recorded: TC-03-V1 has 40 V vs 20 V in the WP4A form; TC-04-V1/V2 have 200/−100 V vs 100/−50 V; states are unchanged. See `corpus/README.md` G-7 and `RESULTS.md`. NEW item GD01-N-14 is an S2 margin input. Expected results are unchanged (corpus lock) |
| PR-GD01-003 | MINOR | ACCEPTED | RC-071 is rewritten per owner decision 2. It says Q3 preceded reading the CP text, lists G2 and G4 as measured, cites S1 §4.8/§5.1/§9.1, and records the owner's answer. The question was put to the owner (decision 2) |
| PR-GD01-004 | MINOR | ACCEPTED | The 0-vs-16 caveat is added to `RESULTS.md` (C7 row and "Reading the numbers" item 4) and to DR-050 (note under the evidence table). **Sweep:** `RESULT_r1.md` cites the figure in its summary. It is left as the round 1 record and corrected by this report |
| PR-GD01-005 | MINOR | ACCEPTED (recorded deviation) | Added to `RESULTS.md` C7: the "add one sample function" measurement was not done; the touch points were counted. The sample addition was not made (coordinator: prefer recording) |
| PR-GD01-006 | OBSERVATION | ACCEPTED | `measure.py` counts **hidden internal faults** (traces containing "internal / extension / engine / compile fault") in the corpus and the fuzz. Result: 0 / 0 for both. `test_fuzz_never_escapes` now also asserts 0 hidden faults |
| PR-GD01-007 | OBSERVATION | ACCEPTED | `RESULTS.md` has a new section "Limits of the C6 sandbox evidence" (a)–(d) |
| PR-GD01-008 | OBSERVATION | ACCEPTED | The oracle banned list now also has `spikes.gd01.common`, `spikes.gd01.harness` and relative imports (`from .`) |
| PR-GD01-009 | OBSERVATION | Noted, no change | The wording stays "committed before", never "built before". The corpus pre-review came with the branch review (r1 AC 4 "Partly") |
| PR-GD01-010 | OBSERVATION | Noted, no change | Agreed. C1–C4 show that the shared PEEP semantics pass; only C5 and C7 discriminate (`RESULTS.md` "Reading the numbers" item 1) |
| PR-GD01-011 | OBSERVATION | ACCEPTED (note) | `RESULTS.md` now states that with a prepared program the gap narrows to about 1.4×, citing the reviewer's timings |
| PR-GD01-012 | OBSERVATION | ACCEPTED | `results.json` now holds `per_case_results` (all 245 cases, both candidates, traces omitted). A test asserts that every case is present |
| PR-GD01-013 | OBSERVATION | Noted, no split | The CP review steps that counted the 17 expressions were dropped by the owner (decision 2). Noted in `RESULTS.md` |
| PR-GD01-014 | OBSERVATION | ACCEPTED | Q4 and Q6 in `DECISIONS.md` are marked "Relayed paraphrase (no card label relayed)", and the header names the exception |

**Correction to r1 (from the reviewer's revert check).** RESULT_r1 says the 500-case fuzz in the test "did not reach" the CL-GD-01-002 node. With the fix reverted, `test_fuzz_never_escapes` fails as well (2 type-check escapes), so the r1 statement was stale. The test evidence for 002 is stronger than r1 claimed.

## verification_performed

| Kind | What | Evidence |
|---|---|---|
| CALCULATION | Full measurement re-run after the round 2 changes: all gates True for A and B; corpus 245/245; hidden internal faults 0/0; median A 40,633/s, B 23,437/s; TC-03 over 1,000 contexts A 4.3 ms, B 72 ms | `spikes/gd01/results/results.json` |
| UNIT_TEST_RUN | Full suite once before the push (PostgreSQL 16, `PEEP_REQUIRE_DB=1`, CEL extra installed) | count in the final reply |
| UNIT_TEST_RUN | CI on the round 2 head | run id in the final reply |
| BUILD | `ruff check src tests migrations spikes` | clean |

## Author self-check (5 points)

1. **Requirements against source text.** Each finding was checked against its cited source:
   - CP §2.6 TC-04 row "role union (switch + clamp)";
   - WP4A §11.4 TC-03/TC-04 expressions;
   - S1 §4.8, §5.1 and §9.1 for RC-071;
   - packet §6 C7 for 005.

   Nothing is listed as a gap without an owner decision. TC-04 and the margin items are owner-decided S2 items.
2. **Claims against code.**
   - The margin figures (40 vs 20 V; 200/−100 vs 100/−50 V) were recomputed from the fixture values: k_v 0.5; TC-03 v_block 1800, stress + overshoot 880; TC-04 v_block 1200/900, stress + overshoot 500.
   - The C3/C6/C5 figures were copied from the re-run `results.json`.
   - The register and ADR texts were checked against `DECISIONS.md`.
3. **Real public path.**
   - The new checks (hidden faults, per-case results) run inside the real `measure.py` and the I-6 calls.
   - The register pins run the real register generator test.
   - Reverting the DR-050 status to PROPOSED makes `test_register_rows_match_the_owner_record[DR-050]` and `test_adr_file_status_and_gate_match_the_register` fail. This follows from the code: the pinned status word and the file/row comparison.
4. **Owner decisions word for word.** All four 2026-12-07 answers are copied verbatim, label and description, into `DECISIONS.md`. They are applied to DR-050, OD-01, RC-071 and the S2-EVAL list above. GD01-N-01…N-13 stay PROPOSED, and DR-050 is the only item marked APPROVED.
5. **Defect classes swept.**
   - Overstated expressibility (001): all 12 TCs checked.
   - Undisclosed rewrites (002): TC-02, TC-03, TC-04 and TC-10 are all disclosed in G-7.
   - Library-specific evidence used as engine evidence (004): RESULTS, DR-050 and r1 checked.
   - Unrecorded method deviations (005): packet §6 C1–C7 re-read. The only other method deviation is CP-related and covered by RC-071.
