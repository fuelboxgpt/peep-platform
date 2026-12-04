# CL-03-06 — Result r2

| Field | Value |
|---|---|
| Outcome claimed | Review findings fixed; owner decisions recorded; ready to merge |
| Tests | `pytest -q`: 66 passed. `ruff check src tests`: clean. `evidence/entity_rls_check.sql`: 11/11 as expected |

## Changes since r1

- DCP-001 rev 0.2:
  - GA-03 evidence corrected (D-001).
  - §6 wording corrected (D-002).
  - §10 owner decision record added.
- New evidence: `evidence/entity_rls_check.sql` and `evidence/entity_rls_check_output.md`.
- Part V.3 policy sketch: `NULLIF(…, '')::uuid` and `FORCE ROW LEVEL SECURITY` (RC-058).
- Registers:
  - DR-002, 010, 011, 016, 017, 018, 019, 030, 031, 045 and 046 set to APPROVED;
  - OD-02, 03, 04 and 14 set to APPROVED;
  - OD-01 split (01a and 01c APPROVED, 01b open);
  - OI-031…034 CLOSED;
  - RC-058 added.
- ADR files added for the approved decisions that had none: DR-002, 010, 011, 016, 017, 018, 019, 030, 031.

## Self-findings

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| CL-03-06-001 | MINOR | `dcl.2w` oracle invented | Owner did not approve GC-07; S1 Q-10 stays open for WP4A |
| CL-03-06-002 | MINOR | Pint performance target not measured | S1 week 1 |
| CL-03-06-003 | INFO | OD-01b open by design | Gate GD |
| CL-03-06-004 | MAJOR (fixed) | Part V.3 policy cast failed on an empty tenant setting | Fixed in Part V.3 (RC-058); the regression is covered by E-01/E-08 and must become an S1 test |

## Still open after this task

- GC-07 / Q-10 (WP4A).
- OD-01b (gate GD).
- Gates GE/GF items.
- CL-04b, CL-07, CL-08, CL-09, CL-11.
