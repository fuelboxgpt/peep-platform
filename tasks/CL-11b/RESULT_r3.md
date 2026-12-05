# CL-11b — Result r3 (after Codex review r1)

| Field | Value |
|---|---|
| Outcome claimed | D-001, D-002 and the N-39 test gap fixed, with sweeps (see `RESPONSE_r1.md`). D-003 (N-40) and D-004 (N-41) wait for the owner |
| Tests (local, PostgreSQL 16.15) | `pytest -q`: 459 passed (82 in `test_knowledge.py`, up from 73) |
| Lint | `ruff check src tests migrations`: clean |
| Golden hashes | `packages/fixtures/HASHES.json` unchanged (fixtures unchanged) |

## Checklist changes since r2

| Req | Change | Tests added |
|---|---|---|
| R-07 | Transition gate commands must match the gate-vector change; VALID and TRANSITIONAL states need `output` (schema) | 7 mutations, 1 publication test |
| R-06 | Caller role restored only while the transaction is usable, so the real error code reaches the caller | 1 (N-39 savepoint) |

The other requirements are unchanged from RESULT_r2.

## Owner decisions still open

N-30 to N-43 (RESULT_r1, RESULT_r2). Codex recommends approving N-30, N-32 to N-38 and N-42. N-39 now has its test. N-43's sequence rule now also ties commands to gate changes. **N-40 and N-41 need an explicit owner decision** (Codex D-003, D-004).
