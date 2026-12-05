# Review — CL-11e — deliverables — round 2

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6; 5 Dec 2026) |
| Reviewed branch / commit | `task/CL-11e` / `b609a9c` |
| Inputs read | `CLAUDE.md`; `tasks/CL-11e/REVIEW_codex_r1.md`; `tasks/CL-11e/RESPONSE_r1.md`; `tasks/CL-11e/TASK_PACKET.md`; `tasks/CL-11e/RESULT_r1.md`; `docs/decisions/DCP-001_S1_Decision_Closure_Pack.md` (GC-06); `src/peep/revision/content.py`; `src/peep/revision/service.py`; `src/peep/revision/audit.py`; `src/peep/design_model/structure.py`; `src/peep/parameters/service.py`; `migrations/sql/0005_wp2_revision_lifecycle.sql`; `migrations/sql/0003_wp4a_structure.sql`; `migrations/sql/0004_wp3_parameters.sql`; `tests/db/test_revision.py`; scoped comparison `ae54787...b609a9c`; CI run `47545956220`. |
| Outcome | REWORK_REQUIRED |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-11e-D-001 | — | `src/peep/revision/content.py:93-102`; `tests/db/test_revision.py:276-294` | Closed. The parameter serialization now includes `artifact_ref::text`; the test changes it twice and proves each change alters the recomputed hash. I compared the remaining serialized fields with the revision-scoped CONTENT tables in migrations 0003 and 0004: their content is represented by path/key, value, stable knowledge identity, or lockfile section. RECORD-row and actor UUID columns are intentionally excluded or represented as presence flags. | The parameter SELECT includes all six value fields, unit, source/provenance attributes and `artifact_ref`; bindable, definition and context identifiers are replaced by stable references. | No correction required. Keep the rule that the external artifact reference is stable and not remapped explicit. | CX-CL-11e-D-001 | VERIFIED_CLOSED |
| CX-CL-11e-D-002 | — | `src/peep/revision/service.py:107-116, 228-238, 262-280`; `tests/db/test_revision.py:296-306`; DCP-001 GC-06 | Closed. GC-06 is applied to both submit and WORKING freeze: only the revision author may perform either. RELEASE uses the separate-author rule. This matches GC-06’s wording, “who may submit and freeze a WORKING revision”; return and reject remain reviewer actions. | The test refuses another actor at submit and WORKING freeze, then confirms the author can submit and freeze. The existing RELEASE test checks the other-approver rule. | No correction required. | CX-CL-11e-D-002 | VERIFIED_CLOSED |
| CX-CL-11e-D-003 | — | `src/peep/revision/service.py:262-279`; `tests/db/test_revision.py:308-326` | Closed. The revision row is locked before the idempotency lookup. A concurrent retry therefore waits, then sees and returns the first stored evaluation instead of failing on the now-frozen state. | The four-connection test asserts that all four calls return equal successful evaluations and that exactly one evaluation row exists. | No correction required. | CX-CL-11e-D-003 | VERIFIED_CLOSED |
| CX-CL-11e-D-004 | — | `src/peep/revision/audit.py:22-58`; `src/peep/design_model/structure.py:372, 417, 535, 673, 682`; `src/peep/parameters/service.py:228, 246, 272, 394`; `tests/db/test_revision.py:244-273` | Closed for the public structure and parameter write paths. The decorator catches only `REVISION_FROZEN`; the service transaction has rolled back before it writes the audit event in a new WP2 unit of work. If that audit attempt fails, it logs the failure and re-raises the original PortError. Scratch structure services are explicitly skipped. The unwrapped parameter `propose` path writes an allowed RECORD row and does not reject a frozen revision. | The frozen-revision test invokes nine real public operations and checks one matching event per rejected operation; the draft test checks that a different failure is not audited. The wrapper is applied to the public write methods. | No correction required. | CX-CL-11e-D-004 | VERIFIED_CLOSED |
| CX-CL-11e-D-005 | OBSERVATION | `src/peep/revision/service.py:135-145`; `tasks/CL-11e/RESULT_r1.md` N-81; `tests/db/test_revision.py:320-330` | The copy refusal for parents with adopted or DERIVED values is intentionally retained and disclosed as N-81. I agree this is not a defect to resolve by guessing: the copy cannot carry the referenced proposal/run RECORD rows under the current copy rule. The owner decision itself is still pending. | The code fails closed before creating a partial copy; the test confirms no child revision remains after refusal. RESPONSE_r1 explicitly leaves the policy to the owner. | Record an owner decision to keep refusing or define how the references are transformed/copied. Until then, describe the copy capability as limited for these parents. | CX-CL-11e-D-005 | PARTIALLY_CLOSED |
| CX-CL-11e-D-006 | MAJOR | `src/peep/design_model/structure.py:612-628, 650-659`; `tests/db/test_revision.py:427-436`; `tasks/CL-11e/RESULT_r1.md` N-88 | Not closed. `unified_net_name` is a minimum under a total order, but the database algorithm does not feed it every binding candidate. If a binding joins terminals already in the same net, `_unify` returns at lines 621-622 before incorporating that binding’s candidate. For a cyclic set of bindings, the edge processed after connectivity is already unified is ignored; a different edge can be the ignored one under another order. The final net name, and potentially the alias set, can then differ. The helper-only permutation test cannot expose this integration behavior. | `net_of` reads the current memberships; aliases are not considered as candidates. The test permutes four strings through `unified_net_name` only; RESPONSE_r1 confirms no database fixture has multiple bindings on one net. | Preserve and compare the full canonical candidate set even when an edge is redundant, and normalize aliases deterministically. Add a database fixture with multiple bindings that form a cycle/reconnect an already-unified net; run binding permutations and compare final net path, owner object and alias set. | CX-CL-11e-D-006 | NOT_CLOSED |
| CX-CL-11e-D-007 | — | `migrations/sql/0005_wp2_revision_lifecycle.sql:64, 69` | Closed. The unnecessary SELECT grants to other module roles have been removed. Only WP2 receives the transition-table read/write grant and the structure-operation SELECT grant used by WP2’s content hash. | The migration now grants SELECT/INSERT on `wp2.revision_transition` only to `peep_wp2`, and SELECT on `wp4a.structure_operation` only to `peep_wp2`. | No correction required. | CX-CL-11e-D-007 | VERIFIED_CLOSED |

## Observations

- N-84 and the `content.py` documentation now distinguish copy-invariant serialization from the final `content_hash`, which also includes a revision-specific `lockfile_hash`. This resolves the round 1 wording concern.
- `artifact_ref` is included as the stable external reference and is not remapped on copy. The serialization contains this UUID as text; the intended “no UUIDs” rule therefore needs to mean no unstable revision-row UUIDs, not no UUID-form identifiers at all.
- N-81 is honestly disclosed and fail-closed. No owner decision was included in RESPONSE_r1 or RESULT_r1.
- The CL-11d merge and the one-line copy adjustment precede this review’s baseline. I did not review those changes; the comparison `ae54787...b609a9c` contains the CL-11e round 2 changes listed in the response.
- The net-name rule is not proven order-independent for the full binding operation until D-006’s database case is exercised.

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| R-01 | MET | Unchanged by this round’s CL-11e diff. |
| R-02 | MET | GC-06 now correctly restricts submit and WORKING freeze to the author. |
| R-03 | MET | Unchanged by this round’s CL-11e diff. |
| R-04 | MET | Artifact references are included; serialization remains UUID-independent for revision row identities and copy-invariant. |
| R-05 | MET | Freeze evaluation lookup now follows the row lock; concurrent same-key retries return one evaluation. |
| R-06 | PARTIAL | N-81’s fail-closed copy limitation is disclosed and awaits an owner decision. |
| R-07 | MET | Unchanged by this round’s CL-11e diff. |
| R-08 | PARTIAL | Re-instantiation remains covered, but order independence of actual multi-binding net naming is not proven and the code has a redundant-edge short circuit (D-006). |
| R-09 | MET | Public structure and parameter write rejections are audited after rollback; scratch replay is skipped; the original error is preserved. |

## Validation-claims check

RESPONSE_r1 reports 641 PostgreSQL 16 tests passed and Ruff clean. I did not run either command locally because this workspace has no repository checkout or PostgreSQL test DSN. I verified CI run `47545956220`: its test job completed successfully, including `ruff check src tests migrations` and `pytest -q`.

## Items the reviewer could not verify

- Local PostgreSQL 16 test execution and the reported local test count; CI is the available execution evidence.
- The owner’s disposition of N-81 and the final database-level order-invariance behavior required by D-006.

## Decisions the reviewer believes need the owner

- Decide the N-81 policy for copying adopted and DERIVED values that reference RECORD rows. This is a disclosed capability decision, not a code defect.
