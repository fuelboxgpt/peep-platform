# CL-03-06 — Response to Codex review r1

| Field | Value |
|---|---|
| Review answered | `REVIEW_codex_r1.md` (commit `bdef84b`, outcome REWORK_REQUIRED) |
| Rework commit | see `RESULT_r2.md` |

| Finding | Response | Action | Claimed closure |
|---|---|---|---|
| CX-CL-03-06-D-001 (MAJOR) | **Agreed.** The GA-03 evidence claim was wrong: the CL-01-02 check covered ENABLE-only RLS on `ws.project` and `kb.package_version`. It did not test FORCE or `platform.entity`, and I cited the wrong task ("CL-02") | (1) New evidence `evidence/entity_rls_check.sql` with output `evidence/entity_rls_check_output.md`: `platform.entity` with ENABLE + FORCE RLS, TR-6 and the triple FK, run under a non-superuser owner role and an application role. 11 tests pass on PostgreSQL 16.15. E-03 is a control showing that FORCE is what binds the owner. (2) The GA-03 text now separates the policy from the evidence and names both checks correctly. (3) Running it exposed a real defect in the Part V.3 policy text, recorded as self-finding CL-03-06-004 and RC-058: an empty setting made every query fail. Part V.3 is now corrected (NULLIF, plus FORCE on `ws.project`) | FIXED |
| CX-CL-03-06-D-002 (MINOR) | **Agreed.** | §6 now reads "This pack proposes…" and states which parts the owner later approved (OD-01a, OD-01c) and which stay open (OD-01b) | FIXED |

Owner decisions taken after the review are recorded in `DECISIONS.md` and DCP-001 §10 (rev 0.2).
