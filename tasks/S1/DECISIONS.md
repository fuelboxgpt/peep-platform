# S1 rework (S1-R) — Owner decisions

**Owner decision:** options chosen in the Claude session question cards on 2026-12-06, answered before 00:43 IST (git time of commit `9a3e16f`, which records them).
**Context:** independent Claude pre-review of S1 (`tasks/S1/PREREVIEW_claude_r1.md`, `main` at `b631ace`), outcome REWORK_REQUIRED.

| Item | Decision |
|---|---|
| PR-S1-001: a parameter proposal on a net that a binding absorbs | **Keep the absorbed net as a "merged into" marker** so the proposal stays valid; adopting it applies the value to the net it was merged into |
| PR-S1-002: P4 bypass through instance configurability | **Approved fix**: an instance keeps its definition's configurability; P4 is evaluated from the definition |
| PR-S1-003: GC-08 "required port" | **Every port is required unless the topology package marks it optional** (new `optional` flag per port; NEW item). Unbound required ports: reported for WORKING, blocking for RELEASE (GC-08) |
| PR-S1-004: module-boundary rule | **Refactor**: WP3 and WP4A provide copy, serialise and check functions that WP2 calls in the same transaction; SELECT grants narrowed |
| PR-S1-010: dropped deferrals | **Fix both now**: `StageInstance.ports`; the stage configuration moves to a WP3-owned record (GB-04), read by WP4A through WP3's function |
| PR-S1-012: V.3 rule 4 (tenant_id in FKs) | **Add tenant_id** to the revision-scoped foreign keys in a new migration (0006) |

The other findings (PR-S1-005…009, 011, 013…017) need no owner decision and are fixed in the same task.

## Round 2 — owner decisions on 2026-12-06 (question card after `REVIEW_claude_r2.md`)

**Owner decision:** options chosen in the Claude session question card on 2026-12-06, answered before 03:05 IST (git time of commit `c965ef1`, which records them).

| Item | Decision (option chosen) |
|---|---|
| N-90…N-95 (proposals in `RESULT_r1.md` and `RESULT_r2.md`) | **Approve all** |
| Position-level GATE ports when the stage's own GATE ports expose the same switches | **Stage level only**: per-position gate ports become optional, no duplicate warnings |
| PR-S1-104: WP3 and WP4A still read other modules' tables | **Fix now in S1**, before the S1 Codex review |
| Configurability vs E.8 (E.8 calls the definition's setting a default) | **Yes, record refinement**: the owner's decision on PR-S1-002 is recorded as a refinement of E.8 |

## Round 3 — owner decisions on 2026-12-06 (question card after `REVIEW_claude_r3.md`)

**Owner decision:** options chosen in the Claude session question card on 2026-12-06, answered before 03:20 IST (git time of commit `1ae22b6`, which records them).

| Item | Decision (option chosen) |
|---|---|
| Next step after round 3 (four MINOR findings) | **Short fix pass**, then one quick check by a fresh reviewer, then the owner merges |
| N-96 gate rule (PR-S1-207) | **Yes, only if stage port required**: a position port is exempt only when the enclosing port that covers it is required. N-96 APPROVED with this wording |
| Content identity of faulty designs (PR-S1-202) | **Yes, same fingerprint** whatever the order of the bindings |
| WP5 read grant on `wp2.design_revision` (PR-S1-208) | **Remove now** |

## Record corrections — owner decision on 2026-12-06 after the S1-R merge (question card, answered after 03:42 IST)

| Item | Decision (option chosen) |
|---|---|
| Decision times (review r2 obs. PR-S1-110) | **Yes, use git times**: each decision time is recorded as "answered before" the git time of the commit that records it; GC-07 marked APPROVED in `tasks/CL-03-06/DECISIONS.md` |
| Stage-end Codex review finds defects | **Approve this loop**: fix branch → self-check → independent Claude check → owner merge → Codex re-checks the fixed findings; at most 3 rounds, then the owner decides (`tasks/README.md`) |
