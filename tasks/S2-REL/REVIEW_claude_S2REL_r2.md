# S2-REL — independent review, round 2

| Field | Value |
|---|---|
| Task | S2-REL — RELEASE freeze policy, runtime pins (section E), interlock checks, replay with integrity verification |
| Branch / commit reviewed | `task/S2-REL` @ `bee88cd` (round-2 fixes, diff `25294f9..bee88cd`, 19 files); author response `tasks/S2-REL/RESULT_r2.md` |
| Reviewer | independent Claude agent |
| Date | 2026-12-09 |
| Test result (own clone, fresh PostgreSQL 16 data dir, port 5545) | `pytest -q`: **2276 passed, 267 skipped**, exit 0 (231.6 s); `ruff check src tests migrations tools`: all checks passed; UI lint and typecheck clean, `npm test` 30/30 passed. Playwright not run. |
| Probes | 4 throw-away tests run against `bee88cd`, deleted afterwards. The round-1 probes for 001 and 002 are now permanent tests in the suite, and both pass. |

## Verdict

**ACCEPT**

The MAJOR finding (001) and four of the six MINOR findings are fixed and tested. 003 is fixed, with only a wording point
left (014). 004 is only partly fixed: one case is still open and is now PR-S2REL-013. I am not holding the task for it,
because it needs a FAILED run (only a kernel-verification failure), then an input change, then a freeze. It reports
NOT_REPRODUCED, which is the cautious direction, not a false pass. The author should fix 013 or record it before the S2
stage review.

## Round-1 findings

| ID | Severity (r1) | Status | Evidence |
|---|---|---|---|
| PR-S2REL-001 | MAJOR | **Fixed** | `analysis/revision_port.py:89-113` `method_pin_findings`: recomputes `method_hash(manifest)` for every section C pin and compares it with the pinned and registered hashes; the plan's resolutions must equal section C. Called from `verify_lockfile` (`service.py:601-606`) under `peep_wp5`, where WP2 reads only its own `lockfile_method_pin`. New flag `method_hashes_ok` is part of the replay `ok` test, so a mismatch leads to quarantine + `SECURITY:` audit. My round-1 tamper (tolerance widened to rel 0.5 / abs 1000) is now `test_a_tampered_method_manifest_fails_integrity_before_replay`: 409 LOCKFILE_INTEGRITY_FAILURE, and verify reports `method_hashes_ok=false`. Resolution tamper: `test_a_resolution_that_differs_from_section_c_fails_integrity`. Round-trip check: all 3 stored method manifests give back their registered hash, so untampered revisions get no false mismatches. The packet omission is recorded as RC-086. |
| PR-S2REL-002 | MINOR | **Fixed** | `service.py:676-682`: LOCKFILE_INTEGRITY_FAILURE / STRUCTURE_HASH_MISMATCH raised inside verification now goes through the quarantine + report + audit path. Test `test_a_missing_lockfile_header_quarantines_and_audits`: 1 quarantine row, last audit action `SECURITY:LOCKFILE_INTEGRITY_FAILURE`. See OBS 015 on the flags this path stores. |
| PR-S2REL-003 | MINOR | **Fixed** | `_replay_outcome` (`service.py:727-736`): PLAN_NOT_IN_FROZEN_CONTENT or NO_STORED_OUTPUT gives PARTLY_REPLAYED, never plain REPRODUCED. Test `test_a_run_with_another_plan_makes_the_replay_partly_replayed`. UI text added. RC-085 recorded. Wording point when nothing was compared: OBS 014. |
| PR-S2REL-004 | MINOR | **Partly fixed** | A FAILED run with the frozen inputs now gives NO_STORED_OUTPUT (or REPRODUCED if it fails again with the same text), and each run entry carries `named_by_freeze`. Test `test_an_old_failed_run_does_not_make_the_replay_not_reproduced`. Still open: a FAILED run made **before an input change** still gives NOT_REPRODUCED → PR-S2REL-013. |
| PR-S2REL-005 | MINOR | **Fixed** | `runs.py:649-652` appends to the differences list. Test `test_a_kernel_note_is_kept_on_the_tolerance_path`. |
| PR-S2REL-006 | MINOR | **Fixed** | `test_p7_fails_when_the_run_ran_on_other_software_than_section_e`, `test_the_release_check_stores_nothing` (also checks the revision version). |
| PR-S2REL-007 | MINOR | **Fixed** | RC-083 (replay location, no replay runs, new tables), RC-084 (section E table: FK, BLAS, extra columns), RC-085, RC-086 added to `register_data.py`, `Y_appendix_A.md` and `Reconciliation.csv`, all open. The DR-058 quote is corrected in the replay docstring (`service.py:656-660`) and in N-09. |
| PR-S2REL-008 | OBS | **Fixed** | `Replay.tsx:67-69` picks its wording by case. It matches on the detail text "quarantined for replay since", which works but is fragile; `details.quarantined` would be a sturdier test. |
| PR-S2REL-009 | OBS | **Recorded** | RC-086 (verification on load reports but does not quarantine). |
| PR-S2REL-010 | OBS | **Fixed** | A within-tolerance run now says "output hash differs; …" (test updated). |
| PR-S2REL-011 | OBS | **Fixed, checked** | `service.py:711-719` re-runs inside `c.transaction(force_rollback=True)` nested in the WP2 unit of work, with `as_module(peep_wp5)` inside it. On exit `as_module` restores the role, then the savepoint rollback undoes both `SET LOCAL`s, so the role is back to `peep_wp2` either way. The report is then inserted as WP2: XS2 still counts 1 run, the audit shows `REPLAY:REPRODUCED`, and the role tests pass. If `replay_run` raises, the savepoint and the unit of work both roll back and no report is stored, as intended. |
| PR-S2REL-012 | OBS | **Fixed** | Constant moved below the imports in `structure.py`. |

## New findings

| ID | Severity | File:lines | Finding | Required fix |
|---|---|---|---|---|
| PR-S2REL-013 | MINOR | `src/peep/analysis/runs.py:585-592` (input-source branch) vs `:605-617` (new FAILED branch) | What remains of 004. A FAILED run stores no evidence artefact (`runs.py` start: `art_id` only on success). If the inputs changed after it, the input-source branch returns NOT_REPRODUCED ("the run's input snapshot is neither the frozen content nor stored in its evidence") before the new FAILED rule is reached. **Probe:** FAILED run (kernel check patched), then change `headroom`, then a good run, submit, freeze. Replay → `NOT_REPRODUCED` for the revision, although the run named by the freeze reproduces. | Classify a stored FAILED run before the input lookup: with no stored inputs and no stored output, give NO_STORED_OUTPUT with that reason, so the outcome is PARTLY_REPLAYED. Add the probe as a test. |
| PR-S2REL-014 | OBS | `src/peep/revision/service.py:727-736`; `ui/src/design/Replay.tsx:9` | If every run is PLAN_NOT_IN_FROZEN_CONTENT or NO_STORED_OUTPUT, the outcome is PARTLY_REPLAYED with nothing compared. **Probe:** a single run made before the allocation gives `PARTLY_REPLAYED ['PLAN_NOT_IN_FROZEN_CONTENT']`. The screen then says "the compared calculations reproduced", although none were compared. Reporting it is fine (better than NOTHING_TO_REPLAY), but the wording overstates. | Word it for the zero-compared case, for example "no calculation could be compared", or add a compared count to the report. |
| PR-S2REL-015 | OBS | `src/peep/revision/service.py:680-681` | When verification raises (for example the header is missing), the stored integrity block sets `package_hashes_ok`, `content_hash_ok` and `method_hashes_ok` to false although they were never checked. Being cautious is right, but a reader of the report cannot tell "not checked" from "differs". The mismatch line names the real cause. | Optional: store `null` or a `not_checked` list for flags that were not evaluated. |

Counts (new findings): BLOCKER 0, MAJOR 0, MINOR 1, OBS 2.
Round-1 status: 10 fixed, 1 recorded (009), 1 partly fixed (004 → 013).
