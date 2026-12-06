# GD-01 pre-review: independent Claude agent, round 1

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (step 6a). I did not write this work, and I made no edits, commits or pushes in the repository |
| Date | 2026-12-07 |
| Branch / commit | `task/GD-01` @ `77c3176` (code and data from `d0707e0`, then a merge of main `cf877d9`) |
| Inputs read | CLAUDE.md; tasks/README.md; `tasks/GD-01/TASK_PACKET.md` (rev 0.2), `DECISIONS.md`, `RESULTS.md`, `RESULT_r1.md`; `docs/adr/DR-050.md`; register rows DR-050 and RC-070…072; `spikes/gd01/` (corpus, `build_corpus.py`, fixtures, harness, engine_a, engine_b, common, `SCREENING.md`, `results.json`); `tests/spikes/gd01/`; `.github/workflows/ci.yml`; `pyproject.toml`. Sources (read only, via pdftotext): S1 Rev 0.2 §4.8 (pp. 53–54), §5.1 and §9.1 gate GD; CP Rev 1.1 §2.4–2.6 and §2.9; WP4A §11.4 and §12.2–12.3 |
| Verdict | **ACCEPT_WITH_OBSERVATIONS** |

## Validation run (this machine: Linux x86_64, Python 3.13.18)

| Check | Result |
|---|---|
| Full suite: PostgreSQL 16 on port 5551, `PEEP_REQUIRE_DB=1`, `.[dev,spike-gd01]` installed, `PEEP_REQUIRE_SPIKE=1` | **1563 passed, 0 skipped** (72.9 s) |
| `ruff check src tests migrations spikes` | Clean |
| `git diff cf877d9 HEAD --stat -- src contracts migrations` | Empty |
| `pyproject.toml` | Only the new optional extra `spike-gd01 = ["common-expression-language==0.10.0"]`. `[project].dependencies` is unchanged |
| CI step | Correct. It installs the extra after the main step, then runs ruff on `spikes`, the spike tests with `PEEP_REQUIRE_SPIKE=1`, and the `--quick` measurement |
| CI on `77c3176` | Run 47686555027: success. Main step 1296 passed, 267 skipped (1563 in total, which equals my local count). Spike step 785 passed; quick measurement "A gates True corpus [245, 245]", B the same |
| Measurement re-run (`PYTHONPATH=src python3 -m spikes.gd01.harness.measure`, 21 s) | All gates identical to `results.json` (all True for A and B). Corpus 245/245 for both; units 35/35; V6 12/12; fuzz 0 escapes, A = B on 10,000; determinism identical; I/O events 0; time to the CPU limit A 1.046 s, B 1.007 s. Median speed A **39,732/s** (reported 39,724), B **22,779/s** (reported 22,859). Per-expression speeds within a few per cent of the report. TC-03 over 1,000 contexts: A 3.9 ms, B 62.8 ms (reported 4.2 ms and 64–67 ms). SLOC 731 / 884; 23 extension functions; 16 packages; B-native run 30 rows checked / 6 mismatches / 22 not representable. All match |
| Corpus lock | `git diff c966d31 HEAD -- spikes/gd01/corpus` is empty: no expected result changed after the candidates. Changing one expected state in `interlocks.json` makes `test_sha256sums_match…` fail (restored afterwards) |
| Totality (my own check) | Counted hidden internal faults ("internal fault", "extension fault", "engine fault", "compile fault") across the 10,000 seeded fuzz ASTs: **0 for both**. The error codes are identical for A and B |
| Audit hook, positive control | With an `open()` planted in `k3_not`, `sandbox_child` records 94 `open` events for both candidates. So the hook works, and the reported 0 is meaningful at Python level |

**Corpus fidelity checks done**
- K3 table: all 9 rows plus the two E rows of S1 p. 53 match `S1_ROWS`. The test asserts equality with `k3_truth_table.json` (4 NOT, 48 binary).
- Fixture rows: the 4 quantifier rows and the 8 result-mapping rows are mapped by test.
- TC vectors: all 12 TCs × V2–V7 checked against V1 (80 cases). The triggers and expected states match the CP §2.6 table and the S1 §4.8 amendments (TC-10 V3 activated FAIL; TC-12 V4 resource limit; V7 in kV, mA, µs and kHz for the 8 named TCs; margin-0 variant TC-03-V1b).
- Interlocks: all 14 checked against WP4A §12.2–12.3. The 4 prohibited NPC patterns each break exactly one interlock (DERIVED, labelled).
- Every case has a source and a label.
- Acceptable FIXTURE simplifications: TC-02 V3 uses `i_peak` UNKNOWN at the governing point, not PF, because PF is not an operand. TC-09 V4 models "port without declared flow" as an upstream ERROR status.
- The oracle (`build_corpus.py`) imports only hashlib, json, math and pathlib. It has its own SI table and computes expected values by hand formulas.

## Findings

| ID | Severity | Location | Finding | Evidence | Correction |
|---|---|---|---|---|---|
| PR-GD01-001 | MINOR | `RESULT_r1.md` summary, AC 3 and G-7; `corpus/README.md` G-7 | The claim "All 12 TCs and both interlock sets expressed" is overstated. TC-04 is scoped to `CONTROLLED_SWITCH` only. The CP §2.6 special check for TC-04, "role union (switch + clamp)", is not exercised, so clamps are never checked. The README admits the role union "cannot be written as one filter". That is an AST-sufficiency finding (packet G-7: "An insufficiency is reported"), but it is not among the owner questions | `TC-04-V1` `scope_selector` = `objects(role CONTROLLED_SWITCH)`; `build_corpus.py` `SW` | Say TC-04 is expressed with reduced scope (G1 not fully met for TC-04). Add an owner question or S2 item for a role-union scope selector (OD-01a follow-up) |
| PR-GD01-002 | MINOR | `build_corpus.py` `blocking()` (TC-03, TC-04); README G-7 | Both TC-03 and TC-04 are rewritten as `v_block_rated ≥ (stress + overshoot)/k_v`. WP4A writes `v_block_rated·k_v ≥ …`. The rewrite scales the margin by 1/k_v: TC-03-V1 has margin 40 V, where the WP4A form gives 20 V. The README notes the change for TC-03 only, and says nothing about the margin | `rhs = (pk + ov) / k_v`; TC-04 `V1`/`V2` margins 200 / −100 | Record the change for TC-04 too, with its effect on what the margin means. Add it to the NEW items (margin, GD01-N-05) or OQ-7 |
| PR-GD01-003 | MINOR | RC-071; `RESULT_r1` OQ-2 | RC-071 says the owner's Q3 rule takes precedence and that the CP human-review items "were not part of the approved task". But Q3 was answered on packet rev 0.1, before the CP text was available (Q6 was answered on the same cards). S1 §5.1 item 2 and gate GD require "OD-01 comparison per CP §2.6 as amended in §4.8", with "WP4A and WP5 consulted". S1 §4.8 itself re-affirms the blind readability review "over the same 17". RC-071 also lists only G1, G3, G5, G6 and G7 as measured, but G2 and G4 were measured too. The quoted CP items themselves are accurate (second-engineer oracle reviewed by the PE engineer, blind review by two PE engineers, equal logged budgets, 15-day timebox) | CP p. 7–8; S1 pp. 44, 54 and §5.1 | In RC-071, say Q3 was given before the CP text was read. OQ-2 should ask plainly whether Q3 replaces the CP §2.6 gates and weighted score, and whether WP4A/WP5 consultation is needed |
| PR-GD01-004 | MINOR | `RESULTS.md` C7; DR-050 evidence table | "Third-party packages 0 vs 16" belongs to the chosen library's CLI dependencies (typer, rich, pydantic …; `colorama` is Windows-only and counted because markers are not evaluated). It is not a property of CEL in general. `SCREENING.md` shows `cel-expr-python` declares 0 dependencies | `results.json` `third_party_B`; SCREENING table | Add this caveat wherever the 0-vs-16 figure is used as evidence for A |
| PR-GD01-005 | MINOR | `measure.py` `maintenance()`; `RESULTS.md` C7 | Packet §6 C7 requires the "effort to add one new function … measured by actually adding one sample function to both". The figure was counted from the code structure ("counted, not timed"). The `RESULT_r1` checklist does not flag this as a deviation | `"note": "counted from the code structure; not measured by a timed change"` | Do the sample addition, or record it as a deviation from the packet method |
| PR-GD01-006 | OBSERVATION | `engine_a.evaluate`, `engine_b.evaluate` / `_wrap` | The "no exception escapes" gate holds by construction: catch-all `except Exception` blocks turn any internal fault into `EXPR_TYPE_ERROR`, and the gate does not count those. My count found 0 such faults in 10,000 fuzz ASTs, so the claim holds today | My fuzz re-run (above) | Add a "hidden internal faults" count to C3, so a later regression is visible |
| PR-GD01-007 | OBSERVATION | `measure.sandbox_child`; `RESULTS.md` C6 | Limits of the I/O evidence, none of them stated in RESULTS: (a) a warm-up pass is excluded from the hook; (b) audit hooks see Python-level events only, so B's native CEL code is not observed; (c) the CEL library prints extension failures to stdout (my run printed "Python function 'p_getv' failed: ResourceLimit…"); (d) the CPU-limit tolerance is 0.5 s (`≤ 1.5 s` in code) | `measure.py` lines for `sandbox_child` and `limit_ok`; console output | State (a)–(d) under C6 |
| PR-GD01-008 | OBSERVATION | `test_oracle_imports_nothing_from_peep_or_the_candidates` | The banned list covers the engines and pint, but not `spikes.gd01.common` (the shared semantics) or `harness`. No defect today: the oracle imports stdlib only | Test source | Add both strings to the banned list |
| PR-GD01-009 | OBSERVATION | git history; `RESULT_r1` | "Corpus first" is shown by commit order only. The corpus `c966d31` is at 18:35:50; candidates plus about 1,200 lines of shared code (`c96323f`) follow at 18:46:41. That proves the expectations never changed afterwards. It does not prove the corpus was written before the candidates. The 6a corpus pre-review did not come first either (AC 4 "Partly", disclosed). Because both candidates share the semantics, this cannot favour A over B. It bears on how independent the oracle is from the author | `git log` | No change needed. Keep the wording "committed before" (as now), not "built before" |
| PR-GD01-010 | OBSERVATION | Design of B; harness | Both candidates share `common/semantics.py`, `common/typecheck.py` and the constraint layer (result mapping, margin, governing context) in `runner.py`. So C1–C4 cannot tell A and B apart, and "A = B on 10,000 fuzz" is true by construction. Only C5 and C7 discriminate. RESULTS "Reading the numbers" item 1 says this honestly. The design follows packet §5 and owner answer Q2 | Code | None. The owner should read the gates as "the shared PEEP semantics pass", not as an engine property |
| PR-GD01-011 | OBSERVATION | `measure.perf`; `EvaluatorB.program` | Speed fairness. B pays a `json.dumps` cache key on every call (about 3.8 µs), because the harness passes the raw AST rather than a program prepared at type-check time. A pays a per-call `static_limits` walk (about 3 µs). On TC-03: A 40.8k/s; B 24.0k/s through `evaluate` and 28.8k/s precompiled. The gap is 1.4–1.7× either way, so the conclusion stands | My timing script | Note that with a prepared program the gap narrows to about 1.4× |
| PR-GD01-012 | OBSERVATION | `results.json` | It holds counts and failures only, not the per-vector results. CP §2.6 asks for "all 86 × 2 results" and gate GD for "the 94-vector report". With 245/245 matched, every outcome is implied, but it is not recorded | `corpus_run` drops `results` from the report | Write the per-case results for both candidates into `results.json` |
| PR-GD01-013 | OBSERVATION | `interlocks.json` (`il.npc`) | The 4 NPC interlocks are folded into one AND expression. That gives 2 interlock expressions, where S1's G1 count has 5 (12 + 5 = 17), and the blind review covers "the same 17". The vectors themselves are correct | Case constraint | Split `il.npc` into 4 expressions if the CP review items are done |
| PR-GD01-014 | OBSERVATION | `DECISIONS.md` | The file says the answers are card labels "word for word". The Q4 and Q6 entries are paraphrases ("Owner approved the recommended option (a)"; "Owner gave access … (option a)"). The packet and DECISIONS agree in substance | DECISIONS table | Mark Q4 and Q6 as paraphrased relays |

No CRITICAL or MAJOR findings. DR-050 is PROPOSED, and nothing new is marked APPROVED. RC-070 and RC-072 are accurate.

## Revert checks (restored with `git checkout -- .`; `git status` clean after each)

| Fix | Revert | Result |
|---|---|---|
| CL-GD-01-001 (sorted enum sets in `show()`) | Removed `sorted(...)` | `test_identical_results_across_hash_seeds_and_binding_order[A]` and `[B]` **FAIL** |
| CL-GD-01-002 (type-check turns non-PortError faults into EXPR_TYPE_ERROR) | Removed the `except Exception` branch | `test_typecheck_is_total_on_malformed_nodes[A/B-{'interval': 'x'}]` **FAIL**, and also `test_fuzz_never_escapes[A]` and `[B]` (2 type-check escapes). The report says the 500-case fuzz "did not reach this node"; that is now stale, and the fuzz does reach it, so the test evidence is stronger than claimed |
| CL-GD-01-005 (literal types checked in type-check) | `git show d0707e0 -- typecheck.py \| git apply -R` | `test_typecheck_is_total_on_malformed_nodes` **6 FAIL** (`{'bool': 1}`, `{'num': True}`, non-numeric `qty`, for A and B) |

## Note for the owner (plain language)

The evidence supports the recommendation to choose option A, PEEP's own evaluator.
- **Gates.** Both candidates pass all four of your gates. I re-ran everything and got the same results.
- **Corpus.** The 94 test vectors faithfully follow the S1 and CP texts.
- **Speed and upkeep.** A is about 1.4–1.7 times faster per expression and about 15 times faster over 1,000 operating points. It needs less code and no outside engine to pin.

**What the comparison really shows.** In candidate B, CEL only passes calls along to PEEP's own logic. It has to: CEL's built-in logic gets "ERROR is never hidden" wrong in 6 truth-table rows and has no UNKNOWN. So the two candidates behave the same by design, and B is essentially A plus an extra layer. That makes the result close to inevitable. It is honest, but it is not a contest between two independent engines.

**Things to know before approving DR-050:**
1. TC-04 (blocking voltage for NPC switches and clamps) was only tested on the switches. The rule format cannot yet select "switches or clamps" in one rule.
2. The "16 extra packages" against B come from the particular CEL library chosen. Another candidate library declares none.
3. The CP review steps that need people were not done: an independent second engineer writing the expected results, a blind readability review, and equal logged time per option. S1 still asks for them. Your Q3 answer was given before the CP text was available, so please say explicitly whether Q3 replaces them (OQ-2), and whether WP4A/WP5 need to be consulted as gate GD says.
