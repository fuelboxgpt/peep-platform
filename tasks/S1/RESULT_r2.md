# S1-R — result of round 2 fixes (answer to `REVIEW_claude_r2.md`)

Branch `task/S1-R`. Suite: 682 passed (`PEEP_REQUIRE_DB=1 python3 -m pytest -q`); ruff clean on `src`, `tests`,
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

## Not changed — needs the owner

| Item | Why it waits |
|---|---|
| PR-S1-104 (WP3/WP4A still read other modules' tables; some grants wider than needed) | Owner choice: extend the port refactor to WP3 and WP4A now, or record an exception to the module rule. |
| Configurability vs E.8 (E.8 calls the definition's value a *default*) | The owner decided "configurability equals the definition's" (PR-S1-002); recording it as a refinement of E.8 needs the owner's OK. |
| Decision times (DECISIONS.md, DCP-001) and `tasks/CL-03-06/DECISIONS.md` still saying GC-07 NOT APPROVED | Only the owner can confirm when he answered; then the records are corrected. |
| N-90 detail: do position-level GATE ports count as required when the stage's own GATE ports expose the same cells? (14 PORT_UNBOUND on the bound R fixture) | Owner choice. |
| N-90…N-95 | Proposals; each needs the owner's answer. |

## Observations kept as they are (with reason)

- 0006 data-present guard works only for a migration login that bypasses RLS. The test set-up migrates as superuser;
  the 0006 header now states this condition. No deployment exists yet; the deployment login must meet it (handoff note).
- The quantity recheck runs one query per parameter value on each binding. Correct today; a set-based query is a
  performance item for S2 profiling, not an S1 requirement.

## NEW proposal for the owner

| ID | Proposal |
|---|---|
| N-95 | Merged-net markers stay as rows (owner decision on PR-S1-001) but are not part of the content identity (`content_hash`); their pre-merge names are already in the net aliases. |

## Author self-check (tasks/README.md)

1. Requirements vs sources: each fix traced to its finding in `REVIEW_claude_r2.md`.
2. Claims vs code: every row above re-read against the diff.
3. Tests through the public path: `bind_ports`, `instantiate`, `create_draft`, `verify_lockfile`, `freeze`.
4. Owner decisions word for word: nothing is marked APPROVED that the owner did not answer.
5. Defect classes swept: other `_pinned` uses (only the two methods); other stored findings a binding can clear
   (only CV-02, PORT_UNBOUND); other APPROVED claims for N-items (DR-048, register, 0006 — all corrected).
