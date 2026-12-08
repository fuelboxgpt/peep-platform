# S2-REL — independent review, round 3 (round-2 points only)

| Field | Value |
|---|---|
| Task | S2-REL — RELEASE freeze policy, runtime pins (section E), interlock checks, replay with integrity verification |
| Branch / commit reviewed | `task/S2-REL` @ `5679c88` (diff `bee88cd..5679c88`: `runs.py` +5, `service.py` ±23, one new test, UI wording/types); author response `RESULT_r2.md` §3 |
| Reviewer | independent Claude agent |
| Date | 2026-12-09 |
| Test result (own clone, PostgreSQL 16, port 5545) | `tests/db/test_s2rel_api.py`: 30 passed. Full `pytest -q`: **2277 passed, 267 skipped**, exit 0 (243.9 s). `ruff check src tests migrations tools`: clean. UI lint and typecheck clean, `npm test` 30/30 passed. |

## Verdict

**ACCEPT**

PR-S2REL-013, -014 and -015 are fixed. The new null handling leaves the error-code choice correct, and I found no new
defect.

## Status of round-2 points

| ID | Severity (r2) | Status | Evidence |
|---|---|---|---|
| PR-S2REL-013 | MINOR | **Fixed** | `runs.py:589-593`: when the frozen inputs differ from a FAILED run's snapshot and the run stored no evidence, the result is NO_STORED_OUTPUT with a stated reason, and the replay is PARTLY_REPLAYED instead of NOT_REPRODUCED. The check sits after `_run_inputs_document` and applies only to `status == "FAILED"`. A COMPLETED run with missing or mismatched evidence still gives NOT_REPRODUCED (`:594-597`), which is right. The new test `test_a_failed_run_before_an_input_change_is_not_compared` is my round-2 probe and passes: `{failed: NO_STORED_OUTPUT, good: REPRODUCED}`, outcome PARTLY_REPLAYED. |
| PR-S2REL-014 | OBS | **Fixed** | `Replay.tsx:9` now reads "at least one calculation could not be compared (see the table); every calculation that was compared reproduced." It no longer claims that some calculations were compared. When none were, the second clause is vacuously true and the run table shows why, which is acceptable. |
| PR-S2REL-015 | OBS | **Fixed** | `service.py:678-686`: when verification stops with an error, the failed part is `false`, the parts not reached are `null`, and `stopped: <code>` is recorded. The UI shows null as "not checked (verification stopped)", and the TS types allow `null`. The test asserts `lockfile_hash_ok is False` and `package_hashes_ok is None`. |

## Error-code choice with null flags (`service.py:697-701`)

- `ok = all(integrity[k] …)`: `None` is falsy, so a stopped verification is never treated as passing. Quarantine, the
  report and the `SECURITY:` audit event follow (test: 1 quarantine row, last audit action
  `SECURITY:LOCKFILE_INTEGRITY_FAILURE`).
- `code = "STRUCTURE_HASH_MISMATCH" if integrity["structure_hashes_ok"] is False else "LOCKFILE_INTEGRITY_FAILURE"`:
  - Stopped with LOCKFILE_INTEGRITY_FAILURE: structure is `None`, so the code is LOCKFILE_INTEGRITY_FAILURE. Correct.
    Under the old `not …` test, the `None` would have chosen STRUCTURE_HASH_MISMATCH, so `is False` was needed.
  - Stopped with STRUCTURE_HASH_MISMATCH: structure is `False`, so the code is STRUCTURE_HASH_MISMATCH. Correct.
  - Normal path (all booleans): same behaviour as before. N-04 still gives STRUCTURE_HASH_MISMATCH and N-03 still
    gives LOCKFILE_INTEGRITY_FAILURE (both tests pass).
- The quarantine row, the error text and `details.mismatches` now read `integrity["mismatches"]`, which exists on both
  paths. `ver` is used only inside `if ver is not None`, so there is no leftover `ver.` access on the stopped path.

## New findings

None.
