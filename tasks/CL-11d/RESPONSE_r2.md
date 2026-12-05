# CL-11d — Response to Codex review r2

| Field | Value |
|---|---|
| Review answered | `REVIEW_codex_r2.md` (commit `709e116`, reviewed `e3328c4`, outcome HUMAN_DECISION_REQUIRED) |

| Item | Response | Fix | Tests |
|---|---|---|---|
| CX-CL-11d-D-001 note (stale comment) | **Agreed** | The migration comment now says envelopes are registered rows of the NEW kind OPERATING_ENVELOPE | — |
| CX-CL-11d-D-002 (PARTIALLY_CLOSED: test breadth) | **Agreed** | — | `test_d002_database_checks_every_value_form` adds BOOLEAN with a stray column, BOOLEAN without `bool_val`, and an UNKNOWN row that still carries a value (7 cases); new `test_d002_database_checks_the_enum_form` (ENUM with a stray `num`, ENUM without `enum_val`, SCALAR carrying only `enum_val`) |
| N-66, N-62 (owner) | For the owner; put on the decision card with N-60…N-74, N-86, N-87 | — | — |
