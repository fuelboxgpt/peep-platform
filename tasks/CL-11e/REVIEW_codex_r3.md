# Review — CL-11e — deliverables — round 3

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6; 5 Dec 2026) |
| Reviewed branch / commit | `task/CL-11e` / `ccd4989` |
| Inputs read | `CLAUDE.md`; `tasks/CL-11e/REVIEW_codex_r2.md`; `tasks/CL-11e/RESPONSE_r2.md`; `tasks/CL-11e/DECISIONS.md`; `tasks/CL-11e/RESULT_r1.md`; `tasks/templates/REVIEW_TEMPLATE.md`; scoped CL-11e fix `2b506c1..36a8121`; `src/peep/design_model/structure.py`; `tests/db/test_revision.py`; CI run `47547644385`. Branch head verified identical to `ccd4989`; the CL-11d merge was not reviewed. |
| Outcome | ACCEPT |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-11e-D-001 | — | `src/peep/revision/content.py:93-102`; `tests/db/test_revision.py:276-294` | Closed in round 2. `artifact_ref` is included in the parameter serialization; the content-table serialization remains free of revision-row UUIDs and copy-invariant. | Prior round’s code and mutation test were verified; this round changes neither. | None. | CX-CL-11e-D-001 | VERIFIED_CLOSED |
| CX-CL-11e-D-002 | — | `src/peep/revision/service.py:107-116, 228-238, 262-280`; `tests/db/test_revision.py:296-306`; DCP-001 GC-06 | Closed in round 2. GC-06 is enforced for submit and WORKING freeze by the author; RELEASE uses its separate approver rule. | Prior round’s service and tests were verified; this round changes neither. | None. | CX-CL-11e-D-002 | VERIFIED_CLOSED |
| CX-CL-11e-D-003 | — | `src/peep/revision/service.py:262-279`; `tests/db/test_revision.py:308-326` | Closed in round 2. Freeze idempotency lookup follows the revision lock, and concurrent calls return one stored evaluation. | Prior round’s locking implementation and four-session test were verified; this round changes neither. | None. | CX-CL-11e-D-003 | VERIFIED_CLOSED |
| CX-CL-11e-D-004 | — | `src/peep/revision/audit.py:22-58`; structure and parameter write paths; `tests/db/test_revision.py:244-273` | Closed in round 2. Rejected frozen writes are audited after rollback without masking the original error; scratch replay is excluded. | Prior round’s decorator, call sites and public-write tests were verified; this round changes neither. | None. | CX-CL-11e-D-004 | VERIFIED_CLOSED |
| CX-CL-11e-D-005 | OBSERVATION | `src/peep/revision/service.py:135-145`; `tasks/CL-11e/DECISIONS.md`; `tests/db/test_revision.py:410-423` | The S1 copy refusal for adopted values and DERIVED values is now an explicit owner-approved limitation (N-81), not an unresolved defect. The copy path fails closed; the negative test exercises an adopted value and verifies that no child revision remains. | DECISIONS.md records “Keep refusing in S1”; the code checks both `derivation_run_id` and `adopted_from`. | None for S1. Retain the limitation until the S2 policy is decided. | CX-CL-11e-D-005 | VERIFIED_CLOSED |
| CX-CL-11e-D-006 | — | `src/peep/design_model/structure.py:583-596, 608-637, 653-670, 804-815`; `tests/db/test_revision.py:446-493`; `tasks/CL-11e/RESULT_r1.md` N-88 | Closed. After persisting each binding, `bind_ports` normalizes every touched net from the full set of recorded binding candidates. A redundant edge still contributes because normalization runs after `_unify` returns. The selected name is a total-order minimum; owner is resolved from its prefix; aliases retain previous names and all noncanonical candidates. | The database fixture uses a dual-port DC link and a three-edge cycle; all six binding orders are exercised in separate revisions. It compares net paths, owner paths, alias sets and lockfile hashes, and verifies each stored stage hash against a fresh `instantiated_hash` recomputation. The redundant third edge is included regardless of order. | No correction required. | CX-CL-11e-D-006 | VERIFIED_CLOSED |
| CX-CL-11e-D-007 | — | `migrations/sql/0005_wp2_revision_lifecycle.sql:64, 69` | Closed in round 2. The transition-table and structure-operation grants are limited to WP2. | Prior round’s migration review was verified; this round changes neither. | None. | CX-CL-11e-D-007 | VERIFIED_CLOSED |

## Observations

- The hash refresh now queries every object with a membership in any touched net, then refreshes the enclosing stage hashes as well as the two bound stage owners (`structure.py:590-596`). This addresses the stale-hash defect exposed by the new triangle test.
- In the scoped structure service, instantiation creates net rows and memberships and pins the stage hash after those writes (`structure.py:470-505`). The post-instantiation net changes occur in `bind_ports`; that path now normalizes touched nets and refreshes affected stage hashes. I found no other net-mutating operation in this service that bypasses the refresh.
- The test compares the entire alias set across all six orders and checks the expected canonical net paths and owners. The helper-only ordering test remains supplementary; the database permutation test now covers the integration behavior that was missing in round 2.
- N-81 is recorded as an owner decision. The adopted-value test is direct evidence for the refusal; the DERIVED-value refusal is also present in the shared pre-copy guard.

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| R-01 | MET | Unchanged by this round; closed in prior review. |
| R-02 | MET | GC-06 submit and freeze restrictions were verified in round 2. |
| R-03 | MET | Unchanged by this round; closed in prior review. |
| R-04 | MET | Artifact reference serialization was verified in round 2. |
| R-05 | MET | Freeze locking and idempotency were verified in round 2. |
| R-06 | MET | N-81’s S1 refusal is explicitly approved and remains fail-closed and tested for adopted values. |
| R-07 | MET | Unchanged by this round; closed in prior review. |
| R-08 | MET | N-88 normalization and hash refresh are verified by the six-order database test. |
| R-09 | MET | Frozen-write auditing was verified in round 2. |

## Validation-claims check

I did not run `pytest -q` or `ruff check src tests migrations` locally: this review environment provided repository access through GitHub and no local checkout or PostgreSQL test DSN. CI run `47547644385` completed successfully; its `ruff check src tests migrations` and `pytest -q` steps both passed. The response reports 642 PostgreSQL 16 tests passed locally, which I did not independently reproduce.

## Items the reviewer could not verify

- I could not independently reproduce the author’s local PostgreSQL 16 test run. CI run `47547644385` is the available execution evidence.
- I did not review CL-11d changes included through the normal merge at `ccd4989`; that work was reviewed separately.

## Decisions the reviewer believes need the owner

- None for this round. N-81 has an explicit S1 owner decision; its future S2 treatment remains open as recorded.
