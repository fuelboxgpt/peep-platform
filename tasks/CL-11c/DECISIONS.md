# CL-11c — Owner decisions

**Owner decision:** options chosen in the Claude session question card on 2026-12-05, about 21:05 IST.
**Context:** Codex review r3 (`REVIEW_codex_r3.md`, commit `24f7c8a`): D-001…D-005 VERIFIED_CLOSED, no new finding, outcome HUMAN_DECISION_REQUIRED for N-47, N-54 and N-56.

| Item | Decision |
|---|---|
| N-47: index-domain values from the configuration, else the package's declared default, else IDX_UNRESOLVED | APPROVED ("Use package default") |
| N-54: two ports that are both IN or both OUT cannot be bound (PORT_TYPE_INCOMPATIBLE) | APPROVED ("Refuse, as built") |
| N-56: port name of the proposed `dcl.2w` | **DC_2W, as S1 §4.1 says.** Implemented: `packages/fixtures/topo.dclinks@1.0.0.json` and `tests/db/test_structure.py` renamed (the fixture stays PROPOSED until GC-07 is decided) |
| N-44 (as restated in RESULT_r2), N-45, N-46, N-48, N-49, N-50, N-51, N-52, N-53, N-55, N-57, N-58, N-59 | APPROVED ("Approve all 13") |

GC-07 itself (the `dcl.2w` structure oracle) remains PROPOSED and is needed before S1 exit.
