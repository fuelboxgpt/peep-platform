# Review — CL-11c — deliverables — round 3

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6; 5 Dec 2026) |
| Reviewed branch / commit | `task/CL-11c` / `8dea6aa710f939d476a410c25d524e09a323a770` |
| Inputs read | `tasks/CL-11c/REVIEW_codex_r2.md`; `tasks/CL-11c/RESPONSE_r2.md`; `tasks/templates/REVIEW_TEMPLATE.md`; scoped comparison `a879cf4..8dea6aa`; changed `migrations/sql/0003_wp4a_structure.sql` and relevant additions in `tests/db/test_structure.py`; CI run 47536157401. |
| Outcome | HUMAN_DECISION_REQUIRED |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-11c-D-005 | MAJOR | `migrations/sql/0003_wp4a_structure.sql:181-216, 350-356` | Closed. Deferred endpoint checks now validate the binding/endpoints relationship for INSERT, UPDATE and DELETE on both tables. An endpoint cannot be removed alone or reassigned; an endpoint cannot outlive its binding; deleting the binding and both endpoints in one transaction is permitted and releases the ports. | The endpoint table has a composite FK to the binding and its revision. Both tables have deferred constraint triggers. The shared trigger checks OLD and NEW binding IDs as appropriate. The four added tests exercise each requested outcome, including rebinding after coordinated deletion. | — | CX-CL-11c-D-005 | VERIFIED_CLOSED |

No new finding (D-006) was identified in this diff. I checked the response’s sweep claim across the remaining cross-row constraints in migration 0003: revision/tenant/type relationships use composite foreign keys; lockfile-B coverage of section A is a foreign key; cross-tenant knowledge references are checked on instance writes while referenced knowledge is published/immutable; and port-role completeness is explicitly a service/CV-07 invariant, not claimed as a database constraint. I found no other newly introduced one-sided invariant in the scoped change.

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| R-01 | MET | Composite references and terminal-index keys are unchanged; endpoint changes preserve revision scoping. |
| R-02 | MET | Five registry kinds and their entity rows remain covered by the round-two test. |
| R-03 | MET | Endpoint table remains under tenant RLS and DRAFT mutability controls. |
| R-04 | MET | No evaluator changes in this diff; K3 coverage remains as previously reviewed. |
| R-05 | MET | No applicability changes in this diff; ERROR and UNKNOWN produce the no-structure outcome as previously verified. |
| R-06 | MET | No net expansion changes in this diff. |
| R-07 | MET | No port construction changes in this diff. |
| R-08 | MET | Oracle tests are unchanged; CI passed on this head. |
| R-09 | MET | The binding endpoint invariant is now checked from both sides, including coordinated deletion behavior. |
| R-10 | MET | CV checks are unchanged; CV-12 evidence remains in the prior round’s tests. |
| R-11 | MET | NC behavior is unchanged in this diff. |
| R-12 | MET | Binding/hash behavior is unchanged from the prior round and remains covered by its test. |
| R-13 | PARTIAL | The GC-07 fixture remains proposed; N-47, N-54 and N-56 are still recorded for owner decision in the round-two response/review history. |

## Validation-claims check

RESPONSE_r2 reports `pytest -q`: 560 passed and Ruff clean. I verified GitHub Actions run 47536157401 completed successfully for head SHA `8dea6aa710f939d476a410c25d524e09a323a770`. I did not rerun `pytest -q` locally; this review used GitHub repository access without a PostgreSQL test checkout.

## Items the reviewer could not verify

- Independent Claude pre-review step 6a remains pending per RESPONSE_r2; this review does not substitute for it.
- I did not execute the new database tests or reproduce the endpoint mutations in a live PostgreSQL session. The code and test bodies were inspected, and CI passed on the reviewed head.
- As recorded in the earlier review, the controlled WP4A source text and standalone DR-018/DR-019 documents were not independently available for inspection here.

## Decisions the reviewer believes need the owner

- Resolve the previously recorded N-47 index-domain fallback, N-54 same-direction port-flow rule, and N-56 `DC_OUT` versus S1 `DC_2W` fixture discrepancy. The branch leaves these identified as owner decisions; until recorded, R-13 remains partial and the outcome is HUMAN_DECISION_REQUIRED.
