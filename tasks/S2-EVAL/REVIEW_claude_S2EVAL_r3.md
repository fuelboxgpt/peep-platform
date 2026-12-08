# S2-EVAL — independent review r3 (Claude)

| Field | Value |
|---|---|
| Reviewed | `task/S2-EVAL` at `7174379` (commits `7793749` r3 answer and `7174379` handoff test line); response `RESULT_r3.md` |
| Reviewer | Claude (independent). Review only: no file other than this report was changed |
| Verified locally | `python3 -m pytest -q tests/analysis/evaluator tests/contracts`: **706 passed** (evaluator tests 368). Full `pytest -q` without DB: 1483 passed, 754 skipped. `ruff check src tests tools`: clean |
| CI | `gh api …/actions/runs?branch=task/S2-EVAL`: both latest `ci` runs on `7174379` **completed / success** |

**Verdict: ACCEPT**

Every r2 finding is either closed or on the owner's card. The fixes add no new defect. One NOTE, PR-S2EVAL-025, is optional.

## 1. r2 findings

| ID | Status | Evidence (run) |
|---|---|---|
| PR-S2EVAL-017 | **VERIFIED_CLOSED** | `tasks/HANDOFF.md`: "368 evaluator tests; median 105,758 checks/s (SPEED_r2)"; suite line r3. 368 tests are collected. RESULT_r1 keeps its r1 figures, marked as superseded in RESULT_r3, which is acceptable |
| PR-S2EVAL-020 | **VERIFIED_CLOSED** | `tj = 125 ≤ 150 degC`, units degC / degF / K → margin 25 / 45 / 25 and relative margin **0.059081 in all three** (25 K / 423.15 K). Non-temperature units are unchanged: V values with a kV rule give margin 0.1, relative 0.125. Negative limit: relative margin 2.125, i.e. \|limit\| (S2E-N-09). The "both in SI" wording is on the S2E-N-09 card |
| PR-S2EVAL-021 | **VERIFIED_CLOSED** | A layer of `["junk"]`, `"x"` or `5` → ERROR `EXPR_TYPE_ERROR`, with no design-wide fallback. Test `test_context_layer_that_is_not_a_mapping_is_an_error_not_a_fallback` |
| PR-S2EVAL-022 | **VERIFIED_CLOSED** (nested envelope); **ACCEPTED_AS_LISTED** (logic branch, S2E-N-01 "known limit") | `max_over(c -> min_over(d -> v@b))` → governing OP1 (the outer aggregation's context; r2: OP2). A top-level `min_over(...) ≥ 1` still gives its own context (OP2). The `or(T, …)` limit is stated in the RESULT_r3 S2E-N-01 card text and in the `engine.py` comment |
| PR-S2EVAL-023 | **VERIFIED_CLOSED** | `values.py` separates "approved in DR-053" from "proposed to the owner (S2E-N-07/08)". `engine.py` points to both. `test_s2e_n08_behaviour_changes_against_the_spike` covers (a) inf binding and NaN literal, (b) `max()`, (c) mixed-dimension `max_over`, (d) `bind: 7`, (e) a list `paths`. `test_s2e_n08_f_trace_labels` covers (f) |
| PR-S2EVAL-024 | **VERIFIED_CLOSED** | `{"status": ["x"]}`, `{"status": {...}}` and `{"status": None}` → `EXPR_TYPE_ERROR`, trace "upstream status …", no internal fault. The audit snapshot (`snap = dict(events)`) is now taken after TC-12-V4. Numbers: see -017 |

## 2. Did the fixes add new defects?

- **`obj_depth` now also counts context lambdas.** All 22 corpus cases that expect a governing context still match: `corpus.run` vs `expect.governing`, 0 mismatches. The TC-03/TC-04 WP4A tests and the TC-04 clamp scope test pass, governing equality included. A top-level aggregation still sets the field, because the counter is back to 0 when `aggregate` returns. `try/finally` keeps the counter right on `ResourceLimit`.
- **Relative margin evaluates the margin and limit ASTs again in SI.**
  - Correct: the margin is a difference in SI, the limit an absolute SI value. Neither depends on the declared unit (checked above).
  - Cost: two extra `evaluate` calls, each with its own budget, only for RELATIVE_TO_LIMIT rules on PASS/FAIL. That matches the PR-S2EVAL-016 note.
  - If either value is missing or the limit is 0, nothing is reported, with a trace line.
  - The extra calls do not touch `governing` or `margin`.
- **Lookup with a bad layer.** The ERROR is cached under `(ctx, key)` only. Design-wide lookups (`ctx = None`) are unaffected, which is correct.

## 3. New finding

| ID | Sev | Where | Note | Suggested change |
|---|---|---|---|---|
| PR-S2EVAL-025 | NOTE | `values.py:271-276` | A context layer that is JSON `null` (`{"OP1": null}`) is treated like an absent layer: the context's values fall back to design-wide (`max_over` → 500 V, no error). This is defensible, because absent and null both mean "no per-context data", and the context-first-then-design-wide layering is the defined rule. But it is the one shape left that does not raise | Optional: treat `null` like any other non-mapping (ERROR), or state in S2-RUN's binding contract that a context's layer is either a mapping or absent |

## 4. Acceptance criteria (TASK_PACKET §3)

| # | Criterion | r3 |
|---|---|---|
| 1 | Corpus 245; K3 fixture 100 %; identical on every run | **Met** |
| 2 | Fuzz 10,000: no escape; audit hook; limits | **Met** (audit covers corpus, fuzz, `check_scope` and TC-12-V4) |
| 3 | TC-01…TC-05; TC-04 on clamps via role-union | **Met** |
| 4 | Contract + ports + test; codes; every NEW item listed | **Met** (S2E-N-01…11 listed for the owner's card; the answers come after ACCEPT, as planned) |
| 5 | Speed reported | **Met** (SPEED_r2: 105,758/s prepared) |
| 6 | Suite, ruff, CI; review until ACCEPT | **Met** (local suite and ruff green; CI success on `7174379`; this review ACCEPT) |

Before merge, the owner still needs to answer S2E-N-01…11 by question card, as the packet requires.
