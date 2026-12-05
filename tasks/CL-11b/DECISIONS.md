# CL-11b — Owner decisions

**Owner decision:** options chosen in the Claude session: "Approve all 12" (N-30…N-39, N-42, N-43), "Approve NULL, record deviation" (N-40), "Approve: tenants keep their own" (N-41).
**Date:** 2026-12-05, about 16:15 IST.
**Context:** Codex review r1 (REWORK_REQUIRED). D-001, D-002 and the N-39 test gap are answered in `RESPONSE_r1.md` / `RESULT_r3.md` (commit `e866238`, CI run 47510450804 passed). D-003 and D-004 asked for these decisions.

| Item | Decision |
|---|---|
| N-30 … N-39 (RESULT_r1, N-34 as restated and N-39 in RESULT_r2) | APPROVED |
| N-40: unstated terminal direction and domain_kind stay NULL | APPROVED. **Recorded deviation** from WP4A §16.3 (NOT NULL): PEEP never defaults an unknown value (CLAUDE.md). To be listed in the WP4A change sheet (CL-04b, register D-07) |
| N-41: tenants cannot add variants or revisions to SYSTEM topologies; the same key creates the tenant's own definition | APPROVED (new product policy) |
| N-42: the S1 "8 ports" counts stage-owned ports; F-S1 has 14 port instances | APPROVED; CL-11c tests both counts |
| N-43: D-08 transition rules (at most one gate change, gate commands tied to the change, wait parameter not validated) | APPROVED |

Codex review r2 of `e866238` is still needed before the merge.
