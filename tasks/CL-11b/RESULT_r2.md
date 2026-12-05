# CL-11b — Result r2 (after the independent pre-review)

| Field | Value |
|---|---|
| Outcome claimed | All 21 pre-review findings fixed (`RESPONSE_prereview_r1.md`); ready for the Codex review |
| Tests (local, PostgreSQL 16.15) | `pytest -q`: 450 passed (205 database tests, 73 of them in `test_knowledge.py`). The database tests also passed over TCP with a password. Order independence was checked by running the SYSTEM-publishing tests first |
| Lint | `ruff check src tests migrations`: clean |
| Golden hashes | `packages/fixtures/HASHES.json` regenerated (intended changes: D-08 transitions, GC-05 TH_CASE, porttypes 1.1.0, structural view of PR-010) |

## Requirement checklist (r2)

| Req | Status | Change since r1 |
|---|---|---|
| R-01 | Met | — |
| R-02 | Met | Typed composite FKs on member tables; `net_def` name pattern `MID[p]` |
| R-03 | Met | Writes refused unless the package is being published in the same transaction; VOCABULARY limited to vocabulary tables; one error for unknown and foreign packages |
| R-04 | Met | Reference and tie terminals tenant-checked by composite FK; strict scope for definition → variant → revision; compatibility own-side rule |
| R-05 | Met | Published packages are closed to INSERT as well as UPDATE, DELETE and TRUNCATE |
| R-06 | Met | Caller role checked and restored; pre-checks give stable codes |
| R-07 | Met | 34 mutation cases (23 + 11), including the D-08 regression, collisions across the closure and one revision per variant |
| R-08 | Met | Order-, origin- and prose-insensitive structure; collisions excluded before hashing; requirements read from the database in the test |
| R-09 | Met | Transitive conformance |
| R-10 | Met | — |
| R-11 | Met | Counts updated (state transitions 4) and tenant-scoped |

## NEW items (r2), in addition to N-30…N-38

| ID | Item | Why |
|---|---|---|
| N-34 (restated) | Topology structure hash: identity, sorted behaviour (constraints without justification prose), and sorted structural views of the closure types (no package or version names), plus the port types (with transitive conformance targets) and index domains used. Content hash: the topology and the full closure with origins | PR-CL-11b-010 |
| N-39 | A published package is closed: knowledge rows can be written only in the transaction that inserted the package version (a package published inside a savepoint is refused, which fails closed) | PR-CL-11b-002 |
| N-40 | `terminal_def.direction` and `domain_kind` are NULL when the file does not state them; never defaulted | CLAUDE.md "UNKNOWN is never defaulted"; WP4A §16.3 has NOT NULL. Recorded as a discrepancy |
| N-41 | Tenants cannot add variants or revisions to SYSTEM topologies. Publishing the same topology key creates the tenant's own definition | PR-CL-11b-004 |
| N-42 | The S1 oracle's "8 ports" counts stage-owned ports. Position GATE ports (SRC WP4A §17.1) are additional: 14 port instances for F-S1 | PR-CL-11b-015; to be tested in CL-11c |
| N-43 | Transition rules: no transition into or out of a PROHIBITED state; at most one gate change per transition (D-08). `wait:` arguments name timing parameters resolved at the stage and are not validated in S1 | WP4A §12.2; D-08 |

## Self-findings

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| CL-11b-001 | MAJOR (fixed in r1) | Frozen `PortError` | — |
| CL-11b-002 | MINOR | `net_def.index_variable` is stored as `p` | Unchanged |
| CL-11b-003 | MINOR | One slot level in member references | Unchanged (N-33) |
| CL-11b-004 | INFO (corrected) | The r1 claim that unique ids handled test order was inaccurate (PR-011). Fixed by tenant-scoped counts | — |
| CL-11b-005 | INFO | While reworking, a mis-indented call made port-member checks run only for the last member. The domain-mismatch mutation caught it before commit | Fixed |
