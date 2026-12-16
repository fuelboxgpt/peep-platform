# RESPONSE_r1 — answers to REV-WP-05-002-STANDARDS-R1 (fix round 1)

Author side. Branch `task/WT-2-STANDARDS`. Code commit `158d105`; records commit is the one that adds this file
(`git log -- tasks/WP-05-002-STANDARDS/RESPONSE_r1.md`); `origin/dev/PH-05` was merged in before them. I did not edit
the review. Nothing here is an approval. Owner answers: `tasks/PH-05/OWNER-ANSWERS-R1.md`.

| Finding | Severity | Answer | Where |
|---|---|---|---|
| FND-001 | Major | Closed. OWNER-ANSWERS-R1 A-07: the owner stated the ASIL B and C values. Rows stay `OWNER_STATED`; `source_ref` now points at that record and says the licensed ISO 26262-5 text has not been checked. No value changed | `158d105` (`packages/standards/iso26262.v2018.json:186-187`) |
| FND-002 | Major | Answered. The owner's rule is that CI on the pull request is the full run (ADR-091). The pull request carries the CI result; the two `test_ops_ci_timeout.py` cases fail only on this computer | pull request into `dev/PH-05`; commit messages state which tests ran |
| FND-003 | Major | Closed. A-09 confirms WT2-Q1 and WT2-Q2; recorded in `DECISIONS.md`. The "speed rule" is replaced by the CI rule (FND-002). The register row / ADR for them belongs to the records session on `dev/PH-05` (ADR-091), not to this branch | `tasks/WP-05-002-STANDARDS/DECISIONS.md`; package `licence_note` cites A-09 |
| FND-004 | Minor | Closed. A-10: kept, recorded as the owner's mapping, not ISO text | `licence_note`; `DECISIONS.md` |
| FND-005 | Minor | Fixed. Content hash of both shipped files pinned (`SHIPPED_CONTENT_HASH`); a content change needs a deliberate update and a new version. Planted D14 now fails; D15 and D17 change the hash and fail the same way | `158d105` (`tests/contracts/test_wp05_002_standard_packages.py`) |
| FND-006 | Minor | Fixed. Two tests: empty or missing directory is `PACKAGE_SCHEMA_INVALID`; the tenant's own package wins over a SYSTEM one of the same id and version (the test removes its SYSTEM row afterwards). Planted D09 and D13 now fail | `158d105` (contract test; `tests/db/test_wp05_002_standards_api.py`) |
| FND-007 | Minor | Fixed (instead of the follow-up the review suggested, as the owner asked): `COPY packages/standards ./packages/standards`, with a test that pins the line. Still open, not in scope: `--prepare` does not publish the standards (OP-5) | `158d105` (`Dockerfile`) |
| FND-008 | Minor | Closed. A-08: ID `WP-05-002-STANDARDS`; records and review moved with `git mv`; references fixed (`tasks/HANDOFF.md`, test docstrings, `ROUTE_MAP` text). Branch name `task/WT-2-STANDARDS` is unchanged | records commit |
| FND-009 | Minor | Recorded as a discrepancy, not fixed (contract is locked): `RESULT_r1.md` section 7. Decision on a contract amendment is the owner's | `RESULT_r1.md` §7 |
| FND-010 | Minor | Corrected: 17 tests at `26b2341` (21 now), not 18 | `RESULT_r1.md` §1 |
| FND-011 | Minor | Recorded: `tests/db/test_ph05_api.py` was edited outside the write list, why, and the note for the stage plan | `RESULT_r1.md` §1 |

## Tests run for this round

Windows, `PYTHONPATH=src`, throwaway `postgres:16` (own container, port 55443):

| Command | Result |
|---|---|
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| `pytest -q` on `tests/contracts/test_wp05_002_standard_packages.py tests/db/test_wp05_002_standards_api.py tests/db/test_ph05_api.py tests/api/test_api_contract.py` (first run, before the cleanup fix of the new SYSTEM-row test) | 304 passed, 1 error: the new SYSTEM row stayed in the shared database and broke the next test's empty-list check |
| `pytest -q` on the two WP test files after the fix | 25 passed |
| Planted D09, D13, D14 against the two WP test files | each fails 1 test (24 passed, 1 failed) |
| Full suite | not run locally; CI on the pull request |

Records commit `6a83dd5` ran (its message said "see below"; this is the result): `pytest -q tests/contracts tests/golden`
= 1040 passed, 1 skipped, 2 failed (the two known `tests/contracts/test_ops_ci_timeout.py` cases, which fail only on this
computer); `python tools/dashboard/status.py <tmp-dir>` exit 0.
