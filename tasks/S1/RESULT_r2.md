# S1-R — result of round 2 fixes (answer to `REVIEW_claude_r2.md`)

Branch `task/S1-R`. Suite: 702 passed (`PEEP_REQUIRE_DB=1 python3 -m pytest -q`); ruff clean on `src`, `tests`,
`migrations` (the 44 remaining ruff items are older, in `docs/architecture/build`, `registers` and `worksheets`).

## Findings fixed

| Finding | Fix | Proof (each test fails with the fix removed — checked by reverting) |
|---|---|---|
| PR-S1-101 MAJOR | `design_model.revision_port.serialise` keeps only active nets; merged markers are left out because every marker's pre-merge path is already an order-independent net alias. Proposal **N-95** (below). | `test_d006_net_names_owners_aliases_and_hashes_do_not_depend_on_binding_order` now compares the **whole** serialisation (markers, operations included) over all 6 binding orders |
| PR-S1-102 | `bind_ports` recomputes the stage-scope connection findings (CV-02, PORT_UNBOUND) of every stage it touches. Instantiation never produces these two codes itself, so they can be recomputed without losing instantiation findings. | `test_102_binding_clears_the_stored_unbound_port_findings_of_the_bound_stages` (stored findings and the freeze P5 record) |
| PR-S1-103 | `_pinned_*` arguments raise FORBIDDEN on a non-scratch service; on the replay the pinned row must match the named reference (key, variant, version / key, package, version), else PATH_NOT_FOUND (no more raw TypeError). | `test_103_pinned_ids_are_refused_outside_the_replay_and_must_match_the_reference` |
| PR-S1-105 | DR-048, the register row (rebuilt `T_governance.md`, `PEEP_Registers.xlsx`) and the 0006 comment now say: items 1–6 APPROVED; N-90…N-95 PROPOSED, awaiting the owner. | Text check |
| PR-S1-106 | New test: a SYSTEM topology is pinned, then the tenant publishes a different structure under the same key@version (wins name resolution, N-30); verification stays clean only because the replay uses the pinned id. | `test_106_verification_replays_the_pinned_topology_not_a_later_shadow` |
| Obs. (013 retry untested) | Test simulates serialization failures: one failure → retried and copied; three → REVISION_CONFLICT, nothing left behind. | `test_013_a_serialization_conflict_in_the_copy_is_retried_then_refused` (2) |

## Owner decisions of round 2, applied (`DECISIONS.md`, DR-049)

| Item | Applied | Proof |
|---|---|---|
| PR-S1-104 "Fix now in S1" | New WP4A port `design_model/element_port.py` (find, describe, location, paths) used by WP3; new WP2 port `revision/state_port.py` used by WP3 and WP4A; migration 0007 removes the read grants the reviewer listed. Sweep: each instance table (`wp2.design_revision`/`lockfile*`/`freeze*`, `wp3.*` instance, `wp4a.*` instance) is now named only in its owner module (grep over `src/peep`). Shared knowledge tables stay readable. | `test_004_…` (24 grant cases; 18 fail without 0007), `test_104_…` (propose by path, frozen refusal) and the whole suite running under the narrowed grants |
| Gate ports "stage level only" | PORT_UNBOUND skips a port whose terminals are all exposed by ports of enclosing objects, directly or through one net (N-96, how it is applied — PROPOSED). Sample design: 14 → 8 warnings. | `test_n96_position_gate_ports_reached_by_the_stage_gate_ports_are_not_required` |
| N-90…N-95 "Approve all" | DR-048 and register now say APPROVED (round 2) | Text |
| E.8 refinement | DR-049 item 3; register row | Text |

## Still waiting for the owner

| Item | Why |
|---|---|
| N-96 (general port-coverage rule used to apply "stage level only") | It is wider than GATE ports, so it needs its own OK. |
| Decision times in `DECISIONS.md` and DCP-001; `tasks/CL-03-06/DECISIONS.md` still says GC-07 NOT APPROVED | Only the owner can confirm when he answered; then the records are corrected. |

## Observations kept as they are (with reason)

- 0006 data-present guard works only for a migration login that bypasses RLS. The test set-up migrates as superuser;
  the 0006 header now states this condition. No deployment exists yet; the deployment login must meet it (handoff note).
- The quantity recheck runs one query per parameter value on each binding. Correct today; a set-based query is a
  performance item for S2 profiling, not an S1 requirement.

## NEW items

| ID | Proposal | Status |
|---|---|---|
| N-95 | Merged-net markers stay as rows (owner decision on PR-S1-001) but are not part of the content identity (`content_hash`); their pre-merge names are already in the net aliases. | APPROVED (round 2) |
| N-96 | A port is not required when each of its terminals is a terminal of a port of an enclosing object, or on one net with one. | PROPOSED |

## Author self-check (tasks/README.md)

1. Requirements vs sources: each fix traced to its finding in `REVIEW_claude_r2.md`.
2. Claims vs code: every row above re-read against the diff.
3. Tests through the public path: `bind_ports`, `instantiate`, `create_draft`, `verify_lockfile`, `freeze`.
4. Owner decisions word for word: nothing is marked APPROVED that the owner did not answer.
5. Defect classes swept: other `_pinned` uses (only the two methods); other stored findings a binding can clear
   (only CV-02, PORT_UNBOUND); other APPROVED claims for N-items (DR-048, register, 0006 — all corrected); the
   module-boundary class across every module (grep of instance-table names over `src/peep`, listed above).
