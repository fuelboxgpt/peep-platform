# CL-11c — Response to Codex review r2

| Field | Value |
|---|---|
| Review answered | `REVIEW_codex_r2.md` (commit `a879cf4`, reviewed `ff8b582`, outcome REWORK_REQUIRED; D-001…D-004 VERIFIED_CLOSED) |

| Finding | Response | Fix | Sweep | Tests |
|---|---|---|---|---|
| CX-CL-11c-D-005 (MAJOR) | **Agreed.** The endpoint check ran only on changes to `port_binding`, so an endpoint row could be deleted or moved afterwards | `wp4a.check_binding_endpoints(binding)` holds the rule. Deferred constraint triggers call it after INSERT, UPDATE and DELETE on **both** `port_binding` and `port_binding_endpoint`, for the old and the new binding. A binding and its endpoints may still be deleted together in a DRAFT revision; an endpoint alone cannot be removed or moved, and endpoint rows cannot outlive their binding | Searched 0003 for other cross-row invariants checked from one side only. Lockfile B ↔ A and every instance ↔ knowledge link are foreign keys (checked from both sides by PostgreSQL). Port-member completeness (all roles of a port type present) is not claimed as a database invariant: the service writes it and CV-07 checks it | `test_cx_d005_an_endpoint_cannot_be_removed_alone`, `…cannot_be_moved`, `…binding_and_endpoints_deleted_together_frees_the_ports` (TR-2 removes the registry row, and the freed ports bind again), `…a_binding_cannot_be_deleted_leaving_endpoints` |

Result: `pytest -q` 560 passed locally (`test_structure.py` 36); ruff clean. Step 6a is still pending (usage limit until 7 Dec 20:30 IST).
