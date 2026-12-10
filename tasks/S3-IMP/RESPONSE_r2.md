# S3-IMP — response to review round 2 (note)

| Field | Value |
|---|---|
| Review | `tasks/S3-IMP/REVIEW_claude_S3IMP_r2.md` (ACCEPT; PR-S3IMP-009 MINOR, PR-S3IMP-010 OBS) |
| Where fixed | `task/S3-LOSS`, after merging `task/S3-IMP` ffacf78 (lead instruction); details in `tasks/S3-LOSS/RESPONSE_r1.md` |
| Status | Claims of the author; PROPOSED |

| ID | Response | Fix | Proof |
|---|---|---|---|
| PR-S3IMP-009 | **ACCEPTED** (option a) | `runs.check_rules` passes the contexts the evaluator reads — `rule_read_contexts(ck, aggregates_over_envelope(definition), op_keys)`: DESIGN_WIDE and every point for a result over the envelope, the own point and (when aggregating) every point for EACH_CONTEXT — to `_range_errors` and `_flagged`. Both functions moved from `impact.py` to `runs.py`; `impact` keeps them as aliases. DR-067 item 7. The round-1 sentence "a missing defence-in-depth check, not a wrong result" (`RESPONSE_r1.md` §2) was wrong: on the PR-S2ST-013 path a new run could PASS on an out-of-range value | `tests/db/test_s3imp_api.py::test_a_value_outside_a_range_published_after_its_entry_never_gives_pass` (the reviewer's RANGE2 probe → ERROR naming DESIGN_WIDE; an aggregating EACH_CONTEXT rule → ERROR in both points). Fails with the fix removed. One stored trace in the suite gains its DESIGN_WIDE line (`test_s2st_api.py`, result already ERROR); no golden hash changed; frozen revisions replay unchanged (DR-062) |
| PR-S3IMP-010 | **ACCEPTED** | `impact.fingerprint_rows` fingerprints component-curve inputs (their `curve:…` source carries the curve digest) | `tests/db/test_s3loss_api.py::test_a_changed_curve_stales_exactly_the_results_that_read_it`. Fails with the fix removed |
