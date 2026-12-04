# CL-03-06 — Response to Codex review r2

| Field | Value |
|---|---|
| Review answered | `REVIEW_codex_r2.md` (commit `ce76f49`, outcome REWORK_REQUIRED) |
| Note | The owner merged PR #2 (`532b7b3`) before this rework. This rework goes to `main` as a follow-up PR from the same branch |

| Finding | Response | Action | Claimed closure |
|---|---|---|---|
| CX-CL-03-06-D-001, D-002 | Verified closed by the reviewer | — | VERIFIED_CLOSED |
| CX-CL-03-06-D-003 (MAJOR) | **Agreed.** The typed-reference FK in the evidence omitted `tenant_id`, which contradicts Part V.3 rule 4. Part V.3 rule 5 itself argued tenant safety only through the revision key, and that argument does not hold for a referencing row whose own tenant is unchecked | (1) Evidence: `platform.entity` gains `UNIQUE (tenant_id, id, kind, design_revision_id)`, and `ws.design_object` now references it with a four-column FK. (2) New test E-11 (T1 reference to the valid T2 entity triple) is rejected. Control E-12 shows the old tenant-less FK accepting the same row. All 13 tests behave as expected. (3) Part V.3 rule 5 corrected (RC-059) | FIXED |

**Known residual.** The Rev 3.0 Part M DDL sketch (`M_data.md` line 72) still shows the pre-tenancy keys. It is superseded by Part V, and the consolidation is scheduled for CL-04b (Rev 3.1, applying V.12).
