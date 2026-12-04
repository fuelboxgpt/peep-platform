# CL-03-06 — Result r1

| Field | Value |
|---|---|
| Outcome claimed | Deliverables complete; awaiting owner decision and Codex milestone review |
| Tests | `pytest -q`: see the commit; no code changed |

## Delivered

- DCP-001 rev 0.1, containing:
  - document precedence (§2);
  - GA-01…09 (§3), GB-01…04 (§4) and GC-01…09 (§5);
  - the OD-01a/b/c split (§6);
  - D-01…D-22 dispositions (§7);
  - errata RC-055…057 (§8).
- DR-045 and DR-046 (PROPOSED). DR-016 retitled.
- Register: OI-031…034 gate changed from GB to GC (RC-057).

## Self-findings

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| CL-03-06-001 | MINOR | The `dcl.2w` oracle (GC-07) is invented by the author because no source defines it; it is labelled PROPOSED and needs WP4A confirmation | Owner or WP4A to confirm |
| CL-03-06-002 | MINOR | The GB-01 Pint performance target (1,000 values ≤ 500 ms) has not been measured | Measure in S1 week 1 |
| CL-03-06-003 | INFO | OD-01b engine choice stays open by design (gate GD) | — |

## Not done

- Appendix A corrections and the p.187 layout fix (CL-04b).
