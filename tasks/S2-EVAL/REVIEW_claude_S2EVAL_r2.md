# S2-EVAL — independent review r2 (Claude)

| Field | Value |
|---|---|
| Reviewed | `task/S2-EVAL` at `67b4564` ("S2-EVAL r2: answer review r1"); response `RESULT_r2.md` |
| Reviewer | Claude (independent). Review only: no file other than this report was changed |
| Verified locally | `python3 -m pytest -q tests/analysis/evaluator tests/contracts`: **695 passed**. Full `pytest -q` without DB: 1472 passed, 754 skipped. `ruff check src tests tools`: clean. Evaluator tests collected: 357 |
| Probes run | degC/degF/K/mV margins and relative margins; unit linearity over 60+ unit strings; dB refusal and its callers; `MappingProxyType` contexts and layers; a non-Mapping layer; governing context with nested `forall`/`max_over`, a non-deciding branch, envelope inside envelope, set aggregation; unhashable op and function names in `compile_ast` and `typecheck`; status pass-through incl. an unhashable status; schema id and example tests in `tests/contracts`; the widened audit-hook child; the S2E-N-04 numbers |

**Verdict: ACCEPT_WITH_CHANGES**

All four r1 MAJOR findings are closed in the scenario that was reported. What remains:
- three MINOR residuals of the r1 requested changes (PR-S2EVAL-020…022);
- one MINOR records gap (PR-S2EVAL-023);
- notes (PR-S2EVAL-024).

The r2 changes introduce no new defect:
- `obj_depth` is kept in `try/finally` and lives per evaluation.
- `to_unit(difference=True)` is used for the margin only.
- The linearity test with `rel_tol=1e-12` accepts every ordinary unit tried, including V, mV, uV, kV, us, ns, ps, kHz, MHz, GHz, percent, ppm, degC, degF, degR, K, mK, mohm, pF, nH, V/us, A/us, K/W, W/(m*K), rad, deg, rpm, Wh, kWh, eV, "1", "" and dimensionless.
- It refuses dB, dBm, decibel, bel, neper and octave. `ppb` and `mdegC` are refused too, but as unknown to pint, not by the new check.
- `unit_info` has no caller outside `peep.analysis.evaluator`. No corpus case, package or fixture uses a logarithmic unit, so the refusal breaks nothing.

## 1. r1 findings

| ID | r1 sev | Status | Evidence |
|---|---|---|---|
| PR-S2EVAL-002 | MAJOR | **VERIFIED_CLOSED** (margins); dB **ACCEPTED_AS_LISTED** (S2E-N-07); residual → PR-S2EVAL-020 | `tj = 125 ≤ 150 degC` → PASS, margin 25 degC (r1: −248.15). Same rule in degF → 45, in K → 25; values in K with a degC rule → 25. `GE` −10 vs −40 degC → 30. `q(3, dB) ≥ q(0, dB)` → ERROR `EXPR_TYPE_ERROR`; typecheck of a "dB" signature → `PortError` "not linear". Tests `test_margin_in_affine_units_is_a_difference` and `test_logarithmic_units_are_refused_not_converted` pass |
| PR-S2EVAL-003 | MAJOR | **VERIFIED_CLOSED** (Mapping layers); residual → PR-S2EVAL-021 | `MappingProxyType` contexts and layers: `max_over` = 900 V, governing OP1 (r1: 500 V). `contexts`, `structure` and barrier `paths` accept any `Mapping` |
| PR-S2EVAL-004 | MAJOR | **VERIFIED_CLOSED** (nested quantifier; S2E-N-01 widened); residual → PR-S2EVAL-022 | The r1 nested-`forall` scenario now gives F with `governing_context = None`, and both object contexts stay in the trace. Set aggregation over objects with an envelope in its body → None |
| PR-S2EVAL-005 | MAJOR | **ACCEPTED_AS_LISTED** (S2E-N-08 (a)–(f)); docstrings and tests not done → PR-S2EVAL-023 | All six changes are listed with a reason for the owner |
| PR-S2EVAL-006 | MINOR | **ACCEPTED_AS_LISTED** (S2E-N-09) | — |
| PR-S2EVAL-007 | MINOR | **ACCEPTED_AS_LISTED** (S2E-N-05 widened) | The rationale (stage ports through an explicit `stage:` bind, as the TC rules do) is sound |
| PR-S2EVAL-008 | MINOR | **ACCEPTED_AS_LISTED** (S2E-N-10) | — |
| PR-S2EVAL-009 | MINOR | **VERIFIED_CLOSED** | `compile_ast` of `{"op": ["and"]}`, `{"call": {"x": 1}}` and `{"op": {"a": 1}}` returns a `Compiled`; evaluate → `EXPR_UNKNOWN_FUNCTION`; typecheck → `PortError` `EXPR_UNKNOWN_FUNCTION` |
| PR-S2EVAL-010 | MINOR | **VERIFIED_CLOSED** | `{"status": "FOO", "code": "BOGUS"}` → `EXPR_TYPE_ERROR`; `OUT_OF_MODEL_RANGE` passes through. For an unhashable status see PR-S2EVAL-024 (b) |
| PR-S2EVAL-011 | MINOR | **VERIFIED_CLOSED** | `$id` is now under `https://peep.local/contracts/schemas/`. `test_id_matches_file_location` and `test_every_new_schema_has_valid_and_invalid_examples` now cover it: 3 valid and 3 invalid examples, each with a `.why.txt`. I checked that each invalid example becomes valid once its stated reason is fixed, so each fails for that reason only. Role-union AST examples: 1 valid, 2 invalid. `contracts/README.md` has the rows |
| PR-S2EVAL-012 | MINOR | **VERIFIED_CLOSED** (fuzz and `check_scope` under the hook); residual → PR-S2EVAL-024 (c) | The child process runs the 10,000-AST fuzz, the TC-04 scope check and the scope edge cases under the hook, with an identical warm-up outside it; the test passes |
| PR-S2EVAL-013 | MINOR | **VERIFIED_CLOSED** | `test_k3_quantifier_and_result_mapping_rows_of_the_fixture` covers every `quantifiers` and `result_mapping` row, ACTIVATE included |
| PR-S2EVAL-014 | NOTE | **ACCEPTED_AS_LISTED** (on the S2E card) | — |
| PR-S2EVAL-015 | NOTE | **VERIFIED_CLOSED** | `and(U, max_over(...) ≥ 1)` → U with governing None; test `test_unknown_result_has_no_governing_context` |
| PR-S2EVAL-016 | NOTE | **ACCEPTED_AS_LISTED** (RESULT_r2 states that `context_mode` and the run budget belong to S2-RUN) | — |
| PR-S2EVAL-017 | NOTE | **NOT_CLOSED** (NOTE) | RESULT_r2 has 357, which is correct, but `tasks/HANDOFF.md:45` still says "351 tests" and "111,615 checks/s", and `RESULT_r1.md:22` keeps 351 |
| PR-S2EVAL-018 | NOTE | **ACCEPTED_AS_LISTED** (S2E-N-11) | — |
| PR-S2EVAL-019 | NOTE | **VERIFIED_CLOSED** | Reproduced: TC-03-V1 40 V → 20 V and TC-04-V1 200 V → 100 V (k_v 0.5) |

## 2. New findings

| ID | Sev | Where | Defect | Failure scenario (verified) | Requested change |
|---|---|---|---|---|---|
| PR-S2EVAL-020 | MINOR | `constraint.py:134-140` (limit converted without `difference`); `values.py:180-192` | The margin is now a correct difference, but the relative margin in an affine unit divides by the limit measured from that unit's zero. So the same physical result gives different relative margins depending on the declared unit, and a limit near 0 °C inflates it. This was the second half of the r1 request for PR-S2EVAL-002 and is not listed for the owner | `tj = 125 degC ≤ 150 degC`, a 25 K margin: relative margin **0.167** with units degC, **0.149** with degF, **0.059** with K. `GE` −10 vs −40 degC → 0.75. A limit of 0 °C → no relative margin at all | Compute the relative margin against the limit in SI (kelvin), or do not report it for affine units and say so in the trace. Or add it to S2E-N-09/N-07 for the owner. Add a test |
| PR-S2EVAL-021 | MINOR | `values.py:266-271` (`Bindings.lookup`) | A context layer that is present but not a `Mapping` (a list, a string, a number) is still skipped, and the design-wide value is used silently. r1 asked for ERROR in this case | `__contexts__ = {"OP1": ["junk"], "OP2": {v@s: 100 V}}`, design-wide `v@s = 500 V` → `max_over` = **500 V**, governing OP1, trace `v@s[OP1] = 500 V`. A malformed run input becomes a plausible value | A layer that exists but is not a `Mapping` → `Err(EXPR_TYPE_ERROR, "context layer … is not a mapping")`. Likewise `__contexts__`/`__structure__` present but not a Mapping (today they become `{}`/None and give a generic error later) |
| PR-S2EVAL-022 | MINOR | `engine.py:322-331` | The governing context is still taken from the first envelope aggregation to complete, even when that aggregation did not decide the result. r1 asked for "only for a branch that decides" | (a) `or(T, max_over(...) ≥ 1e6)` → T with governing **OP2**, but the `max_over` branch is F and did not decide. (b) `max_over(c -> min_over(d -> v@b))`: the outer aggregation decides at OP1, but the field says **OP2**, from the first inner `min_over`. Inner envelope aggregations should be excluded the same way `obj_depth` excludes per-object ones | Count context lambdas too: set the field only when no enclosing lambda over contexts or objects is active. Either clear it when the top-level result does not depend on the aggregation, or list "a branch that does not decide may still report it" under S2E-N-01 for the owner. Add tests (a) and (b) |
| PR-S2EVAL-023 | MINOR | `engine.py:5-6`, `values.py:3-10` | Docstrings still say "Semantics are unchanged against the spike except for the DR-053 items" and "Changes against the spike, all approved in DR-053". S2E-N-02/03/07/08 are unapproved changes, so both statements are false. r1 also asked for one test per S2E-N-08 change; none was added (JUNK in the fuzz covers (a) and (d) only as "no escape") | — | Update both docstrings to say the changes are PROPOSED S2E-N-… items. Add focused tests for S2E-N-08 (a)–(e), so the owner's answer can be enforced or reversed |
| PR-S2EVAL-024 | NOTE | various | (a) HANDOFF and RESULT_r1 numbers (see PR-S2EVAL-017). (b) An unhashable upstream status (`{"status": ["x"]}`) gives ERROR with trace "internal fault: TypeError" (inherited from the spike; `s in STATUS_CODES` raises). (c) The audit snapshot is still taken before TC-12-V4, so that one case is not audited | — | (a) Correct the numbers. (b) Guard with `isinstance(s, str)`. (c) Take the snapshot after TC-12-V4 |

## 3. Acceptance criteria (TASK_PACKET §3)

| # | Criterion | r2 |
|---|---|---|
| 1 | Corpus 245; K3 fixture 100 %; identical on every run | **Met** (now including the quantifier and result-mapping rows) |
| 2 | Fuzz 10,000: no escape; audit hook; limits | **Met** (fuzz and `check_scope` under the hook; TC-12-V4 snapshot NOTE) |
| 3 | TC-01…TC-05; TC-04 on clamps via role-union | **Met** |
| 4 | Contract + ports + test; codes; every NEW item listed | **Met for listing**: every r1 behaviour change is now an S2E-N item. The owner's answers on S2E-N-01…11 are still pending, which is expected after ACCEPT. PR-S2EVAL-020 and -022 should be fixed or added to the card |
| 5 | Speed reported | **Met** (`SPEED_r2.json`: 105,758/s prepared, about 5 % below r1) |
| 6 | Suite, ruff, CI; review until ACCEPT | Suite and ruff green locally; CI not re-checked for `67b4564`; review ACCEPT_WITH_CHANGES |

## 4. Before ACCEPT

Fix PR-S2EVAL-021 (it is the last silent-default path), and either fix PR-S2EVAL-020 and -022 or add them to the S2E card. Then PR-S2EVAL-023 and the PR-S2EVAL-024 notes. These are small changes; I expect r3 to be a short verification.
