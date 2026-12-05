# S1-R — result of the round 3 fix pass (answer to `REVIEW_claude_r3.md`)

Owner decision after round 3 (`DECISIONS.md`, round 3): short fix pass, then one quick check by a fresh reviewer.
Branch `task/S1-R`. Suite: 708 passed; ruff clean on `src`, `tests`, `migrations`.

## Findings fixed

| Finding | Fix | Proof (each test fails with its fix removed — checked by reverting) |
|---|---|---|
| PR-S1-201 | `declare_not_connected` refreshes the sys findings and the stage-scope connection findings (CV-02, PORT_UNBOUND), as `bind_ports` does. | `test_201_declarations_and_bindings_in_either_order_give_the_same_findings_and_content` (NC-then-bind vs bind-then-NC: no stored CV-02, equal serialisation) |
| PR-S1-202 (owner: same fingerprint) | (a) `_normalise_unified_net` gives a unified net the smallest (domain, expected potential, isolation group) triple of its merged stage nets — the minimum over all of them whatever the order. (b) `bind:` scopes are kept as a log but left out of `serialise` and of P5's open findings; the sys run reports the same CV-03/CV-04 from the final structure. | `test_202_conflicting_bindings_give_the_same_content_in_either_order` (reviewer's swapped/dual/plain case; CV-04 still reported). Removing (a) or (b) alone makes it fail. |
| PR-S1-203 | Tests added for the `create_system_root` half. | `test_203_create_system_root_pins_are_replay_only_and_must_match` (FORBIDDEN on the public path; PATH_NOT_FOUND on the replay for another type or an unknown id); `test_203_the_verification_replay_passes_the_pinned_root_type` (removing the pin from the replay call fails it) |
| PR-S1-207 (owner: only if the stage port is required) | The N-96 coverage counts only a required enclosing port. | `test_207_an_optional_stage_gate_port_does_not_hide_the_position_gate_ports` (FIXTURE inverter 2.3.1 with optional GATE_HI/GATE_LO: the 6 position GATE ports are reported) |
| PR-S1-208 (owner: remove now) | Migration 0008 revokes `peep_wp5` SELECT on `wp2.design_revision`. | `test_004_…` case `("peep_wp5", "wp2.design_revision")` |
| PR-S1-206 | Both stale comments corrected (`test_revision.py`, 0006). | Text |

## Observations

- PR-S1-204 (copy verification does not see merged markers): unchanged. The copy copies them (same code path as every
  other WP4A row); a marker check in the copy verification would only add a safety net. Recorded here, not hidden.
- PR-S1-205: already resolved at `c965ef1`.

## Records

- DR-049 now APPROVED in full (items 1–6: module ports, stage-level gates, E.8 refinement, N-96 round 3 wording, same
  fingerprint for faulty designs, WP5 grant); register, `T_governance.md`, `PEEP_Registers.xlsx` rebuilt.
- Still waiting for the owner: the decision times in `DECISIONS.md`/DCP-001 and the GC-07 line in
  `tasks/CL-03-06/DECISIONS.md`.

## Author self-check (tasks/README.md)

1. Requirements vs sources: each fix traced to its finding in `REVIEW_claude_r3.md` and to the round 3 owner answers.
2. Claims vs code: every row re-read against the diff.
3. Tests through the public path: `declare_not_connected`, `bind_ports`, `validate_structure`, `create_system_root`,
   `verify_lockfile`; each test reverted against its fix.
4. Owner decisions word for word: N-96 now carries the round 3 wording; nothing marked APPROVED without an answer.
5. Defect classes swept: every writer that can clear a connection finding (`bind_ports`, `declare_not_connected`;
   `validate_structure` refreshes sys); every stored finding scope that depends on call order (`bind:` only);
   module roles WP2, WP3, WP4A, WP5 holding a read grant on another module's instance table (none left, `test_004`;
   the AI and integrity readers stay as documented in 0006: N-01, N-68, TR-1).
