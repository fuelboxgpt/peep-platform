# CL-11a — Result r3 (after Codex review r1)

| Field | Value |
|---|---|
| Outcome claimed | All four Codex findings fixed, with sweeps (see `RESPONSE_r1.md`) |
| Tests (local, PostgreSQL 16.15) | `pytest -q`: 368 passed (236 non-database plus 132 database). The database tests also passed over TCP with a password |
| Lint | `ruff check src tests migrations`: clean |

## Checklist changes since r2

| Req | Change | Tests added |
|---|---|---|
| R-13 | One CHECK per freeze hash; the same fix for the OIDC pair in `user_account` | 6 |
| R-17 | Completeness and consistency of each freeze evaluation enforced at commit; a freeze needs a passing evaluation of its class | 15 (replacing 1) |
| R-18 | Head checked for every chain length; audit id assigned in the trigger | 4 |

The other requirements are unchanged from RESULT_r2.

## NEW item

| ID | Item | Why |
|---|---|---|
| N-29 | Expected preconditions: WORKING P1–P5 blocking plus P6 non-blocking; RELEASE P1–P9 all blocking. A freeze needs a passing stored evaluation of the same class | S1 I-1 ("P1…P5") and the §4.9 table (P1–P6) differ; RELEASE blocking for P6 is not stated in S1 |

New error code: FREEZE_EVALUATION_INCOMPLETE (catalogue 0.3.1).
