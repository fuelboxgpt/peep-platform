# S2-EVAL — result report r3 (response to REVIEW_claude_S2EVAL_r2)

| Field | Value |
|---|---|
| Review answered | `REVIEW_claude_S2EVAL_r2.md` (ACCEPT_WITH_CHANGES; 4 MINOR, 1 NOTE; all r1 MAJOR closed) |
| Tests | `pytest -q` with DB: 1970 passed, 267 skipped; evaluator tests 368; ruff clean |

| ID | Sev. | Disposition | Change |
|---|---|---|---|
| PR-S2EVAL-017 | NOTE | **Fixed** | HANDOFF counts and speed now from r2/r3 (RESULT_r1's "351" and "111,615/s" are r1 figures; superseded by RESULT_r2/r3 and SPEED_r2) |
| PR-S2EVAL-020 | MINOR | **Fixed** | Relative margin computed from SI values (absolute scale, kelvin for temperatures): 125 ≤ 150 degC gives 25/423.15 in degC, degF and K alike. S2E-N-09 card text: "margin ÷ \|limit\|, both in SI" |
| PR-S2EVAL-021 | MINOR | **Fixed** | A context layer that is present but not a mapping → ERROR `EXPR_TYPE_ERROR` (no fallback to the design-wide value) |
| PR-S2EVAL-022 | MINOR | **Fixed in part; rest on the card** | An envelope aggregation nested in another envelope's lambda no longer sets the field (only aggregations outside every lambda do). The logic-branch case (`or(T, max_over(…) ≥ …)` still names the aggregation's context) is stated in S2E-N-01 as a known limit: tracking which branch decided needs a decision-path trace, proposed for S2-RUN's evidence work |
| PR-S2EVAL-023 | MINOR | **Fixed** | Docstrings of `values.py`/`engine.py` separate DR-053 changes from proposed ones; focused tests for S2E-N-08 (a)–(f) |
| PR-S2EVAL-024 | NOTE | **Fixed** | Unhashable status → `EXPR_TYPE_ERROR` (no internal fault); audit snapshot taken after TC-12-V4; stale numbers (see -017) |

S2E-N-01 (card text, widened): the governing-context field is the first envelope aggregation outside every lambda; per
object or nested per context there is none (trace and `check_scope` carry them); known limit: a top-level aggregation in a
non-deciding logic branch is still named.

## Addendum after REVIEW_claude_S2EVAL_r3 (ACCEPT)

| ID | Sev. | Disposition | Change |
|---|---|---|---|
| PR-S2EVAL-025 | NOTE | **Fixed** | A context layer that is `null` (or any non-mapping) is ERROR `EXPR_TYPE_ERROR`, not "absent"; a context is either a mapping or not bound at all. Test extended; corpus 245/245 |
