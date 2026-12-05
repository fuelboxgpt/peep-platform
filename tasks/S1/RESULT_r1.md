# S1-R — S1 rework after the independent S1 pre-review — Result r1

| Field | Value |
|---|---|
| Branch | `task/S1-R`, stacked on `task/owner-decisions-2026-12-05` |
| Inputs | `tasks/S1/PREREVIEW_claude_r1.md` (17 findings), `tasks/S1/DECISIONS.md` (owner, 2026-12-06) |
| Tests (local, PostgreSQL 16) | `pytest -q`: 677 passed (29 new in `tests/db/test_s1_rework.py`); ruff clean |

## Author self-check (tasks/README.md)

1. Requirements against sources: each finding was checked against the clause it cites (GC-03, GC-06, GC-08, GB-04, E.8, V.3 rule 4, CLAUDE.md module rule, S1 §4.9 P4 as quoted in DCP-001). Where no source decides (what "required port" means, P4's lock-stage scope, the migration on existing data), the item is a NEW item below or an owner decision.
2. Claims against code: every row below names the code and the test; I re-read each after the full run.
3. Real paths: every new test goes through the public service, the database or the migration; none calls a helper by hand except `test_008` (the replay plan is the WP4A port the service calls).
4. Owner decisions applied word for word: see `tasks/S1/DECISIONS.md`.
5. Sweeps: listed per finding.

## Findings

| Finding | Fix | Sweep | Tests |
|---|---|---|---|
| PR-S1-001 MAJOR | `net_instance.merged_into` (0006); `_unify` keeps the absorbed net as a marker, re-points older markers, and keeps the net with the smaller path so markers never depend on UUID order; `resolve_path` and WP3 `_bindable` use active nets; adopting a proposal on a marker writes to the merged net | Every reader of `net_instance` checked: members, hashes and checks go through `net_membership` (markers have none); copy orders kept nets before markers | `test_001_…` (both binding orders) |
| PR-S1-002 MAJOR | Instance configurability must equal the definition's; P4 reads the definition and checks every SELECTABLE instance whatever its lock stage (N-91) | Adopt already used the definition | `test_002_…` (2) |
| PR-S1-003 MAJOR | `port_def.optional` (0006, schema, loader); finding PORT_UNBOUND (WARNING) in `run_checks`; P6 = CV-02 + PORT_UNBOUND, reported for WORKING, blocking for RELEASE (N-90) | Catalogue entry added | `test_003_…` (2); `test_r05_defective_draft…` now expects the unbound DC ports |
| PR-S1-004 MAJOR | New ports `peep.design_model.revision_port`, `peep.parameters.revision_port`, shared copier `peep.db.copying`; WP2 calls them via `as_module`; `required_contents` made public; grants narrowed in 0006 | Every WP2 statement on `wp3.*`/`wp4a.*` instance tables moved (copy, content hash, P1, P3–P6, replay, section A refresh) | `test_004_…` (7) |
| PR-S1-005 | E.8 provenance list in `_write`; ADOPTED_PROPOSAL only via adopt; CALCULATION/SIMULATION/MEASUREMENT refused in S1 (N-92); DB CHECK | — | `test_005_…` (5) |
| PR-S1-006 | GC-06 before the key lookup; a replayed refusal raises the same code and details | — | `test_006_…` |
| PR-S1-007 | `verify_lockfile` compares the stored structure with B and, once frozen, recomputes `content_hash`; `VerificationReport.content_hash_ok` (N-94) | — | `test_007_…` |
| PR-S1-008 | Replay instantiates from the pinned `topology_revision_id` and object type id | — | `test_008_…` |
| PR-S1-009 | `recheck_quantity_overlaps` (WP3 port) after all memberships are written | — | `test_009_…` (FIXTURE definition) |
| PR-S1-010a | `StageInstance.ports` (`StagePort`) | Idempotent replay returns it | `test_010a_…` (schema-validated) |
| PR-S1-010b | `wp3.stage_configuration` (kind STAGE_CONFIGURATION); `design_object.configuration` dropped; WP4A writes and reads through `peep.parameters.configuration` | Validation, replay, content hash | `test_010b_…`, `test_004_wp4a_cannot_write…` |
| PR-S1-011 | DR-047 (N-30…N-89), DR-048 (S1-R); RC-024 updated; registers rebuilt | — | — |
| PR-S1-012 | 0006 rebuilds every FK between tenant-owned tables with `tenant_id` | Generic over wp2, wp3, wp4a | `test_012_…` |
| PR-S1-013 | TRANSITION_NOTE_REQUIRED; SERIALIZABLE copy retried 3 times, then REVISION_CONFLICT; 001 and 005 now catalogued | — | `test_r02_reject_and_return_need_text` |
| PR-S1-014 | — | — | `test_014_…` (3) |
| PR-S1-015 | Docstring corrected | — | — |
| PR-S1-016 | Documented on I-8 `validate_structure`, on `instantiate` and in P3 | — | — |
| PR-S1-017 | The audit looks up the proposal's stored revision | — | `test_017_…` |

## Gaps (not claimed)

| Gap | Note |
|---|---|
| The SERIALIZABLE retry has no test (needs two writers racing one copy) | Code path reviewed only |
| Migration 0006 refuses to run on a database that holds S1 instance data | No such database exists (N-93) |

## NEW items for the owner

| ID | Item |
|---|---|
| N-90 | PORT_UNBOUND finding code (WARNING); `optional` flag per port in topology packages; sys-root and GATE ports count as required |
| N-91 | P4 checks every SELECTABLE instance present in the revision, whatever its lock stage; an option with no instance is listed by P5 only if it exists as UNKNOWN |
| N-92 | Provenance CALCULATION, SIMULATION and MEASUREMENT are refused in S1 (same reason as N-66) |
| N-93 | Migration 0006 refuses to run where S1 instance data exists (TR-3 forbids moving data in frozen revisions without a reviewed backfill) |
| N-94 | `VerificationReport.content_hash_ok` (contract addition with default True) |
