# CL-11e — Response to Codex review r2

| Field | Value |
|---|---|
| Review answered | `REVIEW_codex_r2.md` (commit `2b506c1`, reviewed `b609a9c`, outcome REWORK_REQUIRED) |

| Item | Response | Fix | Sweep | Tests |
|---|---|---|---|---|
| CX-CL-11e-D-006 (NOT_CLOSED) | **Agreed.** A binding that reconnected an already unified net returned early, so its candidate was never considered, and the alias set depended on the intermediate names | `bind_ports` now normalises every touched net after the binding row is stored: the name, owner and aliases are computed from all bindings that reach the net (`_normalise_unified_net`, `binding_candidate`, `unified_net_name`). A redundant binding contributes its candidate like any other | Writing the database test exposed a second, older defect (from CL-11c): renaming a merged net changes the stored `instantiated_structure_hash` of every stage with a member on that net, but only the two bound stages were refreshed. Now every such stage is refreshed | `test_d006_net_names_owners_aliases_and_hashes_do_not_depend_on_binding_order`: a FIXTURE test package (a DC link with two DC_BUS_2W ports on the same nets), three DC links bound in a triangle (the third binding is always redundant), all 6 binding orders in separate revisions: equal net paths, owner objects, alias sets and stored hashes; stored hashes equal a fresh recomputation for every stage |
| CX-CL-11e-D-005 / N-81 | **Owner decided** (2026-12-05, about 22:45 IST): keep refusing in S1 | Recorded in `tasks/CL-11e/DECISIONS.md` | — | `test_r06_copy_refuses_adopted_values` |
| Observation (`artifact_ref` is a UUID in the serialisation) | **Agreed** on the wording: "no UUIDs" means no revision-row UUIDs; an external, stable reference is kept | N-84 already says `artifact_ref` is kept as stored | — | — |

Local result: `pytest -q` 642 passed (PostgreSQL 16); ruff clean.
