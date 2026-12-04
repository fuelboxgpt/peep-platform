# CL-03-06 — Decision closure pack for S0/S1

| Field | Value |
|---|---|
| Task | CL-03 (OD-01 reframing), CL-04 part 1 (D-01…D-22 dispositions, errata), CL-05 (document precedence), CL-06 (gate GA/GB/GC decision pack) |
| Branch | `task/CL-03-06` |
| Author | Claude |
| Reviewer | Codex (milestone review, manual, per OD-RES-1 option 1) |
| Approver | Owner |

## Objective

Put every decision that blocks S1 implementation on one page, with options and a recommendation for each, so the owner can approve them in one step.

## Deliverables

1. `docs/decisions/DCP-001_S1_Decision_Closure_Pack.md`.
2. `docs/adr/DR-045.md` (precedence) and `docs/adr/DR-046.md` (OD-01 split), both PROPOSED.
3. Register updates in `register_data.py`:
   - DR-016 retitled;
   - DR-045 and DR-046 added;
   - RC-056 and RC-057 added;
   - OI-031…034 gate changed from GB to GC.

   Regenerate `T_governance.md`, `Y_appendix_A.md`, the xlsx and the CSVs.
4. `DECISIONS.md` (owner sign-off record) and `RESULT_r1.md`.

## Out of scope

- No code or schema changes.
- No Rev 3.0 text edits (errata are recorded only).
- No Appendix A corrections; those belong to CL-04b.

## Acceptance

- `pytest -q` and `ruff check src tests` pass.
- Every recommendation is labelled PROPOSED.
- Nothing is marked APPROVED without an owner decision.
- Every DCP item cites its source (S1 §, CP §, Rev 3.x Part, or DR id).
