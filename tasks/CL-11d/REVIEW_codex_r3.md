# Review — CL-11d — deliverables — round 3

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6; 5 Dec 2026) |
| Reviewed branch / commit | `task/CL-11d` / `7bdd933` |
| Inputs read | `tasks/CL-11d/REVIEW_codex_r2.md`; `tasks/CL-11d/RESPONSE_r2.md`; `tasks/CL-11d/DECISIONS.md`; `migrations/sql/0004_wp3_parameters.sql`; `tests/db/test_parameters.py`; scoped comparison `709e116...7bdd933`; CI run `47546673628`. |
| Outcome | ACCEPT_WITH_OBSERVATIONS |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-11d-D-001 | — | `migrations/sql/0004_wp3_parameters.sql:90-93`; `tasks/CL-11d/DECISIONS.md:9` | The stale comment is corrected: envelopes are described as registered CONTENT rows of the NEW OPERATING_ENVELOPE kind. DECISIONS.md records owner approval of N-62. | Scoped diff changes the old “Registry-less” description and the owner table states “APPROVED (Confirm OPERATING_ENVELOPE).” | No correction required. | CX-CL-11d-D-001 | VERIFIED_CLOSED |
| CX-CL-11d-D-002 | — | `tests/db/test_parameters.py:409-438`; `migrations/sql/0004_wp3_parameters.sql:128-137, 213-231` | The outstanding test breadth is addressed. Direct SQL mutations exercise the BOOLEAN and ENUM arms of `wp3.value_columns_match`, including missing own-form payloads and stray columns, and exercise the UNKNOWN-with-value boundary. The earlier SCALAR, INTERVAL, STRUCTURED and ARTIFACT cases remain. | `test_d002_database_checks_every_value_form` now includes BOOLEAN stray/missing-payload and UNKNOWN-with-value mutations; `test_d002_database_checks_the_enum_form` covers ENUM stray/missing-payload and a SCALAR carrying enum only. Each expects a database CheckViolation. | No correction required. | CX-CL-11d-D-002 | VERIFIED_CLOSED |
| CX-CL-11d-D-003 | — | `tasks/CL-11d/REVIEW_codex_r2.md`; scoped comparison | The prior publication and service refusals for STRUCTURED/ARTIFACT remain unchanged. No regression appears in the scoped diff. | The only implementation/test changes in this round are the D-002 tests and stale comment; no D-003 implementation was changed. | No correction required. | CX-CL-11d-D-003 | VERIFIED_CLOSED |
| CX-CL-11d-D-004 | — | `tasks/CL-11d/REVIEW_codex_r2.md`; `tasks/CL-11d/DECISIONS.md:8` | The E.8 matrix implementation remains unchanged and the N-66 scope deferral is now explicitly owner-approved: these statuses are enabled in S2 together with calculation runs and evidence. | DECISIONS.md records N-66 as APPROVED (“Approve deferral”). No status-matrix code changed in this round. | No correction required. | CX-CL-11d-D-004 | VERIFIED_CLOSED |
| CX-CL-11d-D-005 | — | `tasks/CL-11d/REVIEW_codex_r2.md`; scoped comparison | Complete proposal validation remains unchanged; no regression appears in the scoped diff. | Proposal implementation/tests are outside the four changed files in this comparison. | No correction required. | CX-CL-11d-D-005 | VERIFIED_CLOSED |
| CX-CL-11d-D-006 | — | `tasks/CL-11d/REVIEW_codex_r2.md`; scoped comparison | The two-revision isolation test remains unchanged; no regression appears in the scoped diff. | The revision-independence implementation/test is outside the four changed files in this comparison. | No correction required. | CX-CL-11d-D-006 | VERIFIED_CLOSED |

## Observations

- The diff from `709e116` to `7bdd933` changes only `migrations/sql/0004_wp3_parameters.sql`, `tests/db/test_parameters.py`, `tasks/CL-11d/RESPONSE_r2.md` and `tasks/CL-11d/DECISIONS.md`. None introduces another implementation defect requiring review.
- DECISIONS.md records N-66 and N-62 individually and approves the remaining listed NEW items: N-60, N-61, N-63…N-65, N-67…N-74, N-86 and N-87. This matches the owner’s stated “Approve all” scope; no additional item is listed as approved.
- I could not inspect the original owner question card in the external UI. This review verifies the committed decision record and its consistency with the stated card date/time, but cannot independently authenticate the card contents.

## Validation-claims check

I did not run pytest or Ruff locally because this workspace has no repository checkout or PostgreSQL test DSN. I verified CI run `47546673628`: the job completed successfully, including `ruff check src tests migrations` and `pytest -q`.

## Items the reviewer could not verify

- The original owner question card itself; only its committed transcription in `tasks/CL-11d/DECISIONS.md` was available.
- Local PostgreSQL 16 test execution; CI run `47546673628` is the available validation evidence.
