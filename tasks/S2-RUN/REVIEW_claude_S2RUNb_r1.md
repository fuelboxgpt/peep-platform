# S2-RUN-b — independent Claude review r1

Reviewer: independent Claude agent (review only), 2026-12-08. Diff `05c1575..0ab2da8`, PR #30.
Verdict: **REWORK** (2 MAJOR, 5 MINOR, 3 NOTE). Reviewer runs: full suite 2216 passed, 267 skipped; new tests 27 passed;
both MAJOR findings reproduced with a probe test.

| ID | Severity | Finding | Disposition (r2) |
|---|---|---|---|
| PR-S2RUNB-001 | MAJOR | Artefact `inputs` was the live bindings, so it included method outputs and did not hash to `input_snapshot_hash` | Fixed: input and plan documents frozen (canonical JSON copy) before the methods run, the same objects hashed and embedded; test asserts both hashes |
| PR-S2RUNB-002 | MAJOR | Concurrent runs: same key or same artefact → unhandled UniqueViolation (500) | Fixed: advisory transaction lock per revision and key before the key lookup; artefact insert `ON CONFLICT DO NOTHING` + re-read; concurrency test (same key 201/200, different keys share one artefact) |
| PR-S2RUNB-003 | MINOR | A stored run could not be fetched again by its key after a freeze | Fixed: key looked up first, only new runs refused; test |
| PR-S2RUNB-004 | MINOR | Severity PREFERENCE (constraint schema) would fail the result CHECK | Fixed: CHECK allows PREFERENCE; treated like SOFT (a reason); unit test |
| PR-S2RUNB-005 | MINOR | OUT_OF_MODEL_RANGE values dropped, against D.11.3 | Fixed in the record (value kept, CHECK relaxed); rules still see the status until OI-066 decides propagation; test |
| PR-S2RUNB-006 | MINOR | M_data deviations of `constraint_result` not recorded; unused `context_ids` | Recorded in RESULT_b_r2 §3 (text context keys, double precision, no instance FK); unused field removed |
| PR-S2RUNB-007 | MINOR | Hashed list order came from SQL text ordering (collation-dependent) | Fixed: operating points, allocations, resolutions and instances sorted in Python (code-point order) |
| PR-S2RUNB-008 | NOTE | "Current" ignored definition-version changes | Fixed: the plan document carries each rule's signature (units of the definition versions in use); lockfile hash not compared because submit pins packages |
| PR-S2RUNB-009 | NOTE | No quarantine/alert on ARTIFACT_HASH_MISMATCH | Recorded as deferred (RESULT_b_r2 §3) |
| PR-S2RUNB-010 | NOTE | NAMED_CONTEXTS and DESIGN_ONLY evaluated once over the envelope | Recorded in S2RB-N-05 |
