# S9-REL — Release service, release record, released BOM, effectivity, signing request

| Field | Value |
|---|---|
| Stage / stream | S9 / B |
| Branch | `task/S9-REL` from `dev/S9` (from `dev/S8`, with `dev/S5` merged) after S8-PCB and S8-VV merged |
| Risk / build / review | medium / `builder-light` (Sonnet) / `task-reviewer` (Opus) · 1.3 d |
| Reserved | ADR-126–127 · OI-301–305 · RC-254–256 · migrations 0056–0057 |
| Brief status | DRAFT — needs card B-5 (signing) and G-4 (what is released) |

## Goal
S9 exit: "First product revision released through PEEP with complete evidence". MM-14.05: a release record on a FROZEN
revision that gathers the release checks (XG-1…XG-6, BOM rules, Mode B gates where the profile says so) and generates
the immutable RELEASED-kind BOM (H.10).

## Scope in (sources)
- `wp2.release_record` (registry kind, RECORD): revision, scope (hardware revision, BOM revision, firmware build,
  manufacturing package), approvals, checks digest; created only on a FROZEN revision with every check PASS or an
  approved waiver; refusal lists each failing check.
- H.10: releasing the design revision releases its BOM; the RELEASED BOM is generated at release and immutable
  (T-BOM-09); effectivity predicates must resolve T/F for every released variant (`EFFECTIVITY_CONFLICT`).
- Q.6: firmware and package signing outside PEEP — a signing request (hash, release record id) and the returned
  signature recorded; per card B-5 the signer is a FIXTURE stub or a manual record. Released package manifest hashed.
- Release checks wired: XG-1/2 (S6), XG-3/4 (S7), XG-5 (S8-PCB), XG-6 (S8-VV), LIFECYCLE_BLOCKED, REQ_TRACE_GAP.

## Scope out
AS_BUILT BOMs, serial-range effectivity, ERP push.

## Files
`src/peep/revision/release.py`, release hooks in the freeze path, `src/peep/bom/released.py`, routes
`releases.py`, migrations 0056–0057, `tests/db/test_s9rel_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 release with one failing XG check | LS-09 | `tests/db/test_s9rel_api.py::test_each_failing_check_blocks_release` (parametrised XG-1…6) | `POST /revisions/{id}:release` | refused, check named |
| KB-2 released BOM editable or regenerated | LS-14 | `...::test_released_bom_immutable` | PATCH / regenerate | `REVISION_FROZEN` |
| KB-3 release record hash misses a scope item | LS-03 | `...::test_release_digest_covers_scope` | change firmware build id | different digest |
| KB-4 two releases of one revision | LS-13 | `...::test_concurrent_release_one_record` | parallel POSTs | one record |
| KB-5 waiver by the author (Mode B) | LS-14 | `...::test_mode_b_waiver_needs_independent_approver` | POST waiver | `APPROVAL_POLICY_VIOLATION` |
| KB-6 UNKNOWN effectivity released | LS-10 | `...::test_unknown_effectivity_blocks_release` | POST release | `EFFECTIVITY_CONFLICT` |

## Probes
P1, P3 (change after release → child draft only), P4, P6, P8 (whole chain on the reference revision).

## Done when
1. End-to-end test: FIXTURE reference revision → all checks → release record → RELEASED BOM → signing request recorded.
2. Six shared tests pass; planted defects KILLED; DR-027 row from the owner answer.
