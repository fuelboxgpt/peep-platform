# Review — CL-03-06 — DELIVERABLES — round 2

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6, 2026-12-05) |
| Reviewed branch / commit | `task/CL-03-06` / `467db3a8bde9203e8994552de10293d9e5bd712f` |
| Inputs read | `tasks/CL-03-06/RESPONSE_r1.md`; `tasks/CL-03-06/RESULT_r2.md`; `tasks/CL-03-06/REVIEW_codex_r1.md`; `tasks/CL-03-06/evidence/entity_rls_check.sql`; `tasks/CL-03-06/evidence/entity_rls_check_output.md`; `tasks/CL-03-06/DECISIONS.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `docs/decisions/DCP-001_S1_Decision_Closure_Pack.md` rev 0.2; `docs/architecture/src/V_tenancy_deployment.md` |
| Outcome | **REWORK_REQUIRED** |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-03-06-D-001 | MAJOR | `docs/decisions/DCP-001_S1_Decision_Closure_Pack.md` §3 GA-03 (line 53); `tasks/CL-03-06/evidence/entity_rls_check.sql` | **Verified closed.** The corrected GA-03 wording accurately identifies the new representative check and distinguishes the earlier CL-01-02 check. The new SQL creates `platform.entity`, enables and forces RLS, sets the fail-closed tenant policy, and exercises it as a non-superuser owner and application role. | The output documents E-01…E-10, including owner isolation with FORCE enabled, a FORCE-off control, app isolation, cross-tenant write rejection, TR-6 consistency checks, and typed-reference checks; all expected results are reported. The evidence explicitly limits itself to a representative subset. | None for this finding. Keep the representative-subset limitation visible; it does not demonstrate the full schema. | CX-CL-03-06-D-001 | VERIFIED_CLOSED |
| CX-CL-03-06-D-002 | MINOR | `docs/decisions/DCP-001_S1_Decision_Closure_Pack.md` §6 (lines 109–110) | **Verified closed.** The former “Accepted” wording is replaced with “This pack proposes,” and the text distinguishes the owner-approved OD-01a/OD-01c from OD-01b, which remains open. | The response identifies this correction; §6 now separates recommendation from approval. `DECISIONS.md` records the owner decision. | None for this finding. | CX-CL-03-06-D-002 | VERIFIED_CLOSED |
| CX-CL-03-06-D-003 | MAJOR | `tasks/CL-03-06/evidence/entity_rls_check.sql` lines 59–66 | The typed-reference test does not enforce tenant consistency on the reference. `ws.design_object` has a `tenant_id`, but its foreign key references `platform.entity` only by `(id, kind, design_revision_id)`; the reference row’s tenant is not part of that FK and is not otherwise checked against the revision/entity. A tenant A row can therefore point to a tenant B entity if it supplies that entity’s valid triple. This contradicts Part V.3 rule 4, which requires tenant-owned foreign keys to include `tenant_id`, and means E-09/E-10 do not establish cross-tenant reference rejection. | The fixture defines tenant T1 and T2 entities, but E-10 tests the same T1 entity ID against another revision, not a T1 reference to the T2 entity. The SQL FK at line 65 omits tenant. Part V.3 §V.3 rule 4 requires tenant-scoped composite foreign keys. | Add a tenant-scoped uniqueness target for the entity and include `tenant_id` in the typed-reference FK (or enforce an equivalent database constraint). Add a negative test where a T1 reference targets the valid T2 entity triple and show it is rejected. | — | NEW |

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| Response addresses CX-CL-03-06-D-001 and D-002 | MET | Both are agreed, corrected, and claimed FIXED; independent review verifies both closures. |
| New evidence substantiates GA-03 on `platform.entity` | PARTIAL | The evidence demonstrates FORCE RLS, policy behavior, TR-6, and the triple FK in a representative schema. It does not enforce tenant equality on typed references from tenant-owned tables (D-003). |
| Result accurately reports evidence and test outcome | MET | The output records all 11 expected checks and PostgreSQL 16.15; CI for the reviewed commit passed `ruff check src tests` and `pytest -q`. I did not run tests locally. |
| Owner decisions recorded | MET | `DECISIONS.md` records “approve all except GC-07”; GC-07 remains proposed/open. |
| Overall acceptance | NOT_MET | New MAJOR tenant-reference integrity gap remains open (D-003). |

## Validation-claims check

The response and result claim 11/11 SQL checks. The evidence output lists E-01 through E-10 (with E-07 split into E-07a and E-07b), yielding 11 checks, and reports the expected outcomes. It describes the database and run context. GitHub Actions run 47428388234 for this commit completed successfully; its job shows both `ruff check src tests` and `pytest -q` passing. I did not reproduce either run locally.

The SQL evidence is representative, not a full schema check. Its claimed cases pass, but the typed-reference cases do not test a tenant-mismatched reference, as noted in D-003.

## Items the reviewer could not verify

- The SQL run was not independently reproduced locally; the output and successful CI run are the available evidence.
- Full-schema RLS and tenant-FK coverage is outside this representative evidence.

## Decisions the reviewer believes need the owner

- No new owner decision is needed for the two closed findings.
- The owner should decide the corrected tenant-scoped typed-reference rule after the D-003 correction is proposed, and keep GC-07 open as already recorded.
