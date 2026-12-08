# S2-RUN-a — independent Claude review r1

Reviewer: independent Claude agent (review only), 2026-12-08. Diff `63f806c..dc9efa9`, PR #29.
Verdict: **REWORK** (1 MAJOR, 5 MINOR, 4 NOTE). Reviewer runs: new tests 27 passed; full suite 2173 passed, 267 skipped.

| ID | Severity | Finding | Disposition (r2) |
|---|---|---|---|
| PR-S2RUNA-001 | MAJOR | UNKNOWN requirement hid a stale instance from P1 (UNKNOWN note returned before the stale compare; freeze filtered by substring) | Fixed: stale/compile check always runs; findings carry a blocking flag; test stale + UNKNOWN blocks the freeze |
| PR-S2RUNA-002 | MINOR | Unit dimension skipped for UNKNOWN requirements with a unit | Fixed: any given unit is checked; test |
| PR-S2RUNA-003 | MINOR | Huge JSON int → OverflowError 500 | Fixed: REQ_SCHEMA_INVALID; test |
| PR-S2RUNA-004 | MINOR | DERIVED checked_bind not checked against the stage's ports | Fixed: binds must reach a port (or the root) the definition applies to, at allocation and in findings; tests |
| PR-S2RUNA-005 | MINOR | Definition lookup ignored lockfile section A | Fixed: a version from a pinned package first, else WP3's rule; WP2 port `pinned_package_ids`; test |
| PR-S2RUNA-006 | MINOR | Generated rule keys could collide (two instances, same rule and stage) | Fixed: one instance per rule and stage (service check + UNIQUE in 0011); NEW S2R-N-12; test |
| PR-S2RUNA-007 | NOTE | Serialisation order fell back to row ids | Fixed: full content sort key |
| PR-S2RUNA-008 | NOTE | Dead copy code in allocations.py | Fixed: removed |
| PR-S2RUNA-009 | NOTE | PUT ignored a different body key | Fixed: REQ_SCHEMA_INVALID; test |
| PR-S2RUNA-010 | NOTE | UNKNOWN inputs absent from the freeze result | Fixed: shown as P1 notes without failing it; test |
