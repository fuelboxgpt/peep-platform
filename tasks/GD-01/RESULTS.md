# GD-01 — Comparison results (OD-01c), candidate A vs candidate B

**Status:** evidence for the owner's OD-01b decision. The owner approved option A on 2026-12-07 (DR-050 APPROVED; `DECISIONS.md`). Round 2 (`RESULT_r2.md`) added the review corrections below.

**Re-run:** `PYTHONPATH=src python3 -m spikes.gd01.harness.measure`. This writes `spikes/gd01/results/results.json`; the committed file is the run cited here. CI runs `--quick` in the GD-01 spike step.

**Corpus:** `spikes/gd01/corpus/`, 245 cases with expected results fixed by `SHA256SUMS`:
- the 94 vectors of CP Rev 1.1 §2.6 as amended by S1 Rev 0.2 §4.8: 72 V1–V6, 8 V7, 14 interlocks;
- 3 extra TC cases (`TC-03-V1b` margin 0, `TC-03-P3` 1,000 contexts, `TC-07-V1b`);
- 148 semantic cases (truth tables, quantifiers, aggregation, intervals, errors, units, type-check, structure, sandbox, result mapping).

**Machine:** Linux x86_64, Python 3.13.18, single thread. CI uses Python 3.12.

## Candidates

| | A — PEEP evaluator | B — CEL with PEEP extensions |
|---|---|---|
| Code | `spikes/gd01/engine_a/evaluator.py` | `spikes/gd01/engine_b/evaluator.py` (+ `SCREENING.md`) |
| Dispatch | Recursive descent over the AST | AST compiled to CEL source; every operator is a registered PEEP extension function; quantifiers and aggregation through the CEL `map` macro |
| Engine | — | `common-expression-language` 0.10.0 (chosen by the screening; owner answer Q1) |
| Shared (charged to both) | `common/semantics.py` (value model, K3 + E, quantities, structure, folds, aggregation, limits), `common/typecheck.py` (type and dimension pre-pass) | same |

Both reach the harness only through the I-6 `Evaluator` protocol.

## Owner gates (answer Q3): must pass

| Gate | A | B | Evidence |
|---|---|---|---|
| 100 % match with the K3 fixture | **PASS** (52/52 rows) | **PASS** (52/52) | `C1_k3_conformance.k3_fixture_rows` |
| No exception escapes | **PASS** (0 in 245 corpus cases + 10,000 fuzz ASTs; 0 from type-check) | **PASS** (0; 0) | `C3_error_channel.fuzz` |
| Identical results on every run | **PASS** (3 runs × 2 processes, PYTHONHASHSEED 1 and 2, binding order reversed in the second) | **PASS** | `C4_determinism` |
| No file or network access | **PASS** (0 audit events: open, socket, subprocess, os.system/exec/spawn, import, urllib, ctypes, os.remove, shutil) | **PASS** (0) | `C6_sandbox.events` |

Both candidates pass every gate. Under the owner's rule the decision then rests on speed, units and upkeep.

## Results table C1–C7

| # | Criterion | A | B |
|---|---|---|---|
| C1 | K3 conformance: whole corpus | 245/245 | 245/245 |
| C1 | … of which: 94 CP/S1 vectors | 94/94 | 94/94 |
| C2 | Units and dimensions: unit cases (units, type-check, V6, V7) | 35/35 | 35/35 |
| C2 | V6 mutants rejected at type-check, before evaluation (CP G3) | 12/12 | 12/12 |
| C3 | ERROR masked as FAIL/UNKNOWN/PASS | 0 | 0 |
| C3 | ERROR without a catalogue code (corpus; fuzz) | 0; 0 | 0; 0 |
| C3 | Fuzz: 10,000 seeded ASTs, exceptions escaping | 0 | 0 |
| C3 | Hidden internal faults (catch-all conversions to EXPR_TYPE_ERROR: "internal / extension / engine / compile fault"; corpus; fuzz) | 0; 0 | 0; 0 |
| C3 | Fuzz: A and B results identical | 10,000/10,000 | (same) |
| C4 | Determinism (hash-identical across runs, seeds, binding order) | yes | yes |
| C5 | Warm evaluations/s, median over the 13 TC V1 / interlock expressions | 40,633 (cited run; 3 earlier runs of the same engine code: 39,578–40,119) | 23,437 (earlier: 22,221–22,999) |
| C5 | Expressions at or above the 100k/s target (a target, not a gate) | 3 of 13 (TC-09, TC-10, TC-12) | 3 of 13 (TC-09, TC-10, TC-12) |
| C5 | Slowest expression | TC-04 21,053/s | TC-04 13,847/s |
| C5 | TC-03 over 1,000 contexts (OD01-P3; governing context correct) | 4.3 ms | 64–72 ms |
| C6 | Sandbox cases (depth, size, injection, unknown call) | 5/5 | 5/5 |
| C6 | CPU-time limit: TC-12 V4 → ERROR EXPR_RESOURCE_LIMIT, time to limit | 1.04 s | 1.00 s |
| C6 | File/network/process audit events during the corpus | 0 | 0 |
| C6 | AST strings in engine source (injection surface) | none (no source text) | none: keys, filters and enums go to side tables by integer index (test) |
| C7 | PEEP-owned SLOC (shared 598 + engine) | 731 (598 + 133) | 884 (598 + 286) |
| C7 | Extension functions to maintain | — | 23 |
| C7 | Third-party packages added | 0 | 16 (`common-expression-language` and its declared dependency tree: typer, rich, prompt-toolkit, pygments, pydantic …; all MIT/BSD/Apache/PSF/ISC per metadata). **Caveat:** this belongs to the chosen library, mostly its CLI; `colorama` is Windows-only and counted because environment markers were not evaluated. `cel-expr-python` declares 0 dependencies (`SCREENING.md`), so it is not a property of CEL |
| C7 | Touch points to add one function (counted, not timed) | 3 | 4 |

**Deviation from packet §6 C7 (PR-GD01-005).** The packet asks for the effort to add one function to be "measured by actually adding one sample function to both". It was counted from the code structure instead and is recorded here as a deviation, not as a measurement.
| C7 | Lockfile section E pins | PEEP evaluator version | PEEP extension version + CEL library version (CP §2.4) |
| G7 | Constraint results without an explanation trace (CP §2.6 G7) | 0 | 0 |

**B-native side run (owner answer Q2).** These rows were checked with CEL's own `&&`, `||` and `!`:
- **Checked:** 30 rows of the K3 table that native CEL can represent (T, F, E).
- **Mismatches: 6.** `F && E` → F, `E && F` → F, `T || E` → T, `E || T` → T, `!F || E` → T and `!E || T` → T. In each case the fixture requires E.
- **Not representable:** 22 rows contain U, which has no native CEL literal.

This is why B routes all logic through PEEP functions.

## Reading the numbers

1. **Semantics.** Both candidates give the same results, because the semantics are PEEP code in both. In B, CEL parses the generated program and dispatches extension calls. Each call passes integer handles, and the PEEP functions do the work.
   - This is the shape CP Rev 1.1 §2.3 and §2.4 predicted: "Plain CEL is assumed insufficient", and UNKNOWN "must be emulated".
   - CEL's own type system, operators and sandbox are not exercised on PEEP values. B's resource limit and injection safety come from the PEEP wrapper, not from CEL.
2. **Speed.** A is about 1.7× faster per expression and about 15× faster on the 1,000-context envelope. B's map macro crosses the Python–engine boundary once per element.
   - Neither candidate reaches 100k/s on the median expression. Both reach it on the three simplest.
   - **With a prepared program the gap narrows to about 1.4×** (PR-GD01-011). B pays a `json.dumps` cache key on every call, because the harness passes the raw AST; A pays a per-call limits walk. The reviewer timed TC-03 at A 40.8k/s, B 24.0k/s through `evaluate` and 28.8k/s precompiled. The conclusion does not change.
   - A's time goes into binding conversion and Pint-free quantity arithmetic in pure Python. It is the obvious S2 optimisation target, for example converting bindings once per run.
3. **Units.** There is no difference: the dimension pre-pass and the quantity type are shared PEEP code (CP §2.3 option B as written). CEL adds no unit capability.
4. **Upkeep.** B carries about 21 % more PEEP code, 23 extension functions, an engine version to pin and 16 third-party packages (from this library; see the C7 caveat). It is also exposed to upstream semantic changes (CP §2.4). A carries none of these. A's risk is that PEEP must prove its own sandbox (CP §2.4); the G6-style tests here are the start of that proof.

## Recommendation (approved by the owner on 2026-12-07: DR-050)

**Select option A (PEEP evaluator over the neutral AST)** for the S2 full evaluator. The owner's rule is gates first, then speed, units and upkeep:
- both candidates pass every gate;
- A is faster;
- units are equal;
- A has lower upkeep and dependency risk.

CP §2.6's decision rule points the same way: when scores are close, it favours the option with lower maintenance risk.

The decision record is `docs/adr/DR-050.md` (APPROVED, owner, 2026-12-07).

## Limits of the C6 sandbox evidence (PR-GD01-007)

- **(a)** The audit hook is installed after a warm-up pass over the corpus, so imports done lazily during warm-up (unit registry, engine) are not counted. The counted pass is the second one.
- **(b)** Audit hooks see Python-level events only. B's native CEL code is not observed. The reviewer's positive control (an `open()` planted in `k3_not` gave 94 events for both candidates) shows the hook works at Python level.
- **(c)** The CEL library prints extension failures to stdout (for example "Python function 'p_getv' failed: ResourceLimit …" when the CPU limit aborts an evaluation). This is console output, not file or network access.
- **(d)** The CPU-time limit is 1 s per expression. The test accepts a time to limit of up to 1.5 s (0.5 s tolerance in `measure.py`).

## Scope notes added in round 2

- **TC-04 reduced scope (PR-GD01-001).** TC-04 is checked on CONTROLLED_SWITCH positions only. The CP "role union (switch + clamp)" cannot be written as one scope-selector filter. Owner decision 2026-12-07: a role-union selector in the S2 evaluator task, with TC-04 tested on clamps too.
- **TC-03 and TC-04 rewrite (PR-GD01-002).** Both are written as `v_block_rated ≥ (stress + v_overshoot)/k_v`. This scales the margin by 1/k_v compared with the WP4A form; states are unchanged. NEW item GD01-N-14, settled with the S2 margin definitions.
- **Per-case results (PR-GD01-012).** `results.json` now holds the per-case result of every corpus case for both candidates (`per_case_results`, traces omitted), including the 94 vectors.
- **Interlock expressions (PR-GD01-013).** The four NPC interlocks are one AND expression (2 interlock expressions, not S1's 5). No split was made, because the CP review steps that counted expressions were dropped by the owner on 2026-12-07.

## Limits of this evidence (stated, not hidden)

- **Not CP's full method.** The owner's Q3 rule was applied, not CP §2.6's G1–G7 gates and weighted scoring (G1–G7 were measured where possible; G1 is not fully met for TC-04). The CP items needing people were not done: the independent second-engineer oracle, the blind readability review by two power-electronics engineers, and the equal logged time budget per option. The owner dropped them for this decision on 2026-12-07 (RC-071).
- **The oracle is the author's.** The candidates are also the author's, and A extends the author's own v0 (author-bias risk). Mitigations: the corpus was committed before any candidate (commit `c966d31`), the oracle shares no code (test), and an independent review follows.
- **One B design only.** B was built in one design: integer handles, PEEP semantics. A B that represents quantities as CEL values and uses CEL's type checker was not built. It could use more of CEL, but CP §2.4 lists its risk ("gaps where the engine's own operators bypass the checks").
- **Performance** was measured on one sandbox machine. Medians varied by a few per cent between the three cited runs; an earlier run of the same code before the last fix gave A 32,685/s (machine noise).
- **Fixtures are in memory.** F-NPC and F-ISO are not real packages (S1 §4.8: NPC does not enter S1).
