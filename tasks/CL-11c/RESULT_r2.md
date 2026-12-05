# CL-11c — Result r2 (after Codex review r1)

| Field | Value |
|---|---|
| Outcome claimed | D-001…D-004 fixed with sweeps; R-02 and R-05 notes addressed (see `RESPONSE_r1.md`) |
| Tests (local, PostgreSQL 16) | `pytest -q`: 556 passed (`test_structure.py` 32, up from 27). The concurrency test passed three times in a row |
| Lint | `ruff check src tests migrations`: clean |
| Step 6a | Still not run (usage limit until 7 Dec 20:30 IST) |

## Checklist changes since r1

| Req | Change | Tests added |
|---|---|---|
| R-02 | All five kinds checked | (extended) |
| R-05 | ERROR applicability → UNDETERMINED | 1 |
| R-09 | Endpoint table and port locks; path-anchored naming | 2 |
| R-10 | CV-12 bonding rule with positive and negative evidence | 1 |
| R-12 | Hash from stored structure, includes bindings, refreshed on bind | 1 |

R-10 is now met for all twelve rules; the CV-12 gap in RESULT_r1 is closed.

## NEW items (in addition to N-44…N-56; N-44 restated)

| ID | Item |
|---|---|
| N-44 (restated) | Inter-stage net path: `<lowest common ancestor>#<role>[<path of the port with the smaller path, below the ancestor, separators as single '-'>]` |
| N-57 | CV-12 "through a bonding object": NEUTRAL and PE nets stay distinct, and only an element in a slot with role `BONDING_OBJECT` may have terminals on both |
| N-58 | Section B `instantiated_structure_hash` covers the stage subtree, all nets with a member in it (with all members) and all bindings touching its ports; it is re-pinned whenever a binding changes it while the revision is DRAFT |
| N-59 | An applicability rule that evaluates to ERROR makes the outcome UNDETERMINED (no structure written), with the evaluator's error code as the finding |
