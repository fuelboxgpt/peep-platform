# Review — CL-11a — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6, 2026-12-05) |
| Reviewed branch / commit | task/CL-11a / 1ea4e52cc479adbc602291cf712d631f0fb80791 |
| Inputs read | tasks/CL-11a/TASK_PACKET.md; tasks/CL-11a/RESULT_r1.md; tasks/CL-11a/RESULT_r2.md; tasks/CL-11a/PREREVIEW_claude_r1.md; tasks/CL-11a/RESPONSE_prereview_r1.md; tasks/templates/REVIEW_TEMPLATE.md; migrations/sql/0001_platform_ws_wp2_baseline.sql; migrations/versions/0001_baseline.py; src/peep/db/session.py; tests/db/conftest.py; tests/db/test_baseline.py; tests/db/test_hardening.py; contracts/errors/error_codes.json; docs/architecture/src/V_tenancy_deployment.md; docs/architecture/src/M_data.md; docs/decisions/DCP-001_S1_Decision_Closure_Pack.md; S1 Rev 0.2 extracted text for §§6.2–6.4, 4.9 and 7.1–7.2 |
| Outcome | **REWORK_REQUIRED** |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-11a-D-001 | MAJOR | migrations/sql/0001_platform_ws_wp2_baseline.sql line 176 | R-13 does not enforce that each freeze hash is absent outside FROZEN/SUPERSEDED. The single equivalence compares the lifecycle state with the conjunction of both hash columns. In DRAFT or IN_REVIEW, setting only lockfile_hash (or only content_hash) makes both sides false, so the CHECK passes. TR-4 then treats a non-NULL freeze field as write-once, potentially preventing a later correct freeze. | design_revision has independent nullable lockfile_hash and content_hash columns at lines 164–165. The CHECK at line 176 accepts a partial pair outside frozen states. tests/db/test_hardening.py lines 352–360 tests a missing content hash during a FROZEN transition, but not an individual hash set on a DRAFT/IN_REVIEW row. | Require each hash to be NULL when state is not FROZEN/SUPERSEDED, and require both to be non-NULL when it is; add negative tests for setting each hash individually before freeze. | — | NEW |
| CX-CL-11a-D-002 | MAJOR | migrations/sql/0001_platform_ws_wp2_baseline.sql lines 251–260; tests/db/test_baseline.py lines 527–537 | R-17 permits an incomplete freeze evaluation. The table limits precondition names and prevents duplicates, but nothing requires the expected precondition rows to exist before the evaluation is accepted. The test inserts P1–P6 and tests an invalid P10 and duplicate P1; it never asserts completeness. An evaluation can therefore commit with no checks or with only a subset, despite the checklist requiring one row per applicable precondition P1…P9. | RESULT_r2 claims R-17 met and describes one row per precondition. S1 I-1 varies the set by freeze class (WORKING P1–P5, RELEASE P1–P9); the database currently stores no class-specific completeness rule. | Enforce, at the transaction boundary for a completed evaluation, the full expected set for its freeze class (reconciling whether P6 is included as a non-blocking report row), and test missing rows for both WORKING and RELEASE evaluations. | — | NEW |
| CX-CL-11a-D-003 | MAJOR | migrations/sql/0001_platform_ws_wp2_baseline.sql lines 516–533; tests/db/test_hardening.py lines 282–294 | R-18 verification can report a deleted audit history as intact. If all audit_event rows for a tenant are removed while its audit_chain_head remains, the loop leaves n=0 and the head has last_seq > 0. The guard IF n > 0 skips the head comparison and the function returns (0, NULL), meaning no break. | The existing regression test removes only the last of two events and checks that the remaining row exposes the gap. It does not test removal of all rows. The per-tenant head is independent at migrations/sql/0001_platform_ws_wp2_baseline.sql lines 287–291 and retains the nonzero sequence. | Compare head_seq and head_hash with the scanned chain even when zero rows remain; treat a missing head as valid only for a genuinely empty chain. Add a regression test that removes all events but leaves the head and expects a broken-chain result. | — | NEW |
| CX-CL-11a-D-004 | MINOR | migrations/sql/0001_platform_ws_wp2_baseline.sql line 270; tests/db/test_hardening.py lines 207–215 | The audit ID is not strictly server-assigned. PostgreSQL permits an INSERT into a GENERATED ALWAYS identity column when the caller uses OVERRIDING SYSTEM VALUE. The current regression test checks only that a plain explicit ID is rejected, so a module role with INSERT on audit_event can still supply an ID deliberately. | PostgreSQL 16 INSERT documentation confirms OVERRIDING SYSTEM VALUE accepts caller-supplied identity values: https://www.postgresql.org/docs/16/sql-insert.html. The chain sequence no longer depends on id, so the prior ordering exploit is mitigated, but the r2 claim that callers cannot choose IDs is not fully enforced or tested. | Either overwrite id in a trigger / restrict writes through a controlled interface, or explicitly document that SQL clients with table INSERT may choose IDs and remove the stronger claim. Add a test using OVERRIDING SYSTEM VALUE for the intended policy. | — | NEW |

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| R-01 | MET | Tenant columns, SYSTEM/TENANT package rule, and scoped policies are present; dependency rows derive their tenant from the depender (N-25). |
| R-02 | MET | Tenant-scoped keys are present on tenant-owned entity tables; audit_chain_head uses tenant_id as its one-row-per-tenant primary key. |
| R-03 | MET | Tenant-to-tenant references use composite keys; package-version references are guarded by tenant-check triggers and covered by catalogue tests. |
| R-04 | MET | Registry typed key and revision tenant key are present; TR-6 is owned by the RLS-bypassing integrity role and directly tested. |
| R-05 | MET | SYSTEM package reads and release-only writes are constrained by policies and tested, including SYSTEM dependency writes. |
| R-06 | MET | Tenant tables use ENABLE + FORCE RLS and NULLIF-based tenant lookup; unset-tenant behavior is tested. |
| R-07 | MET | Entity kind, typed foreign key and revision-scoped CHECK are present and tested. |
| R-08 | MET | Module-specific restrictive registry policies use role USAGE; a real peep_app login test checks behavior without SET ROLE. |
| R-09 | MET | Deferred TR-1 checks the subtype at commit and runs under peep_integrity; bypass attempts are covered. |
| R-10 | MET | Deferred TR-2 removes the registry row with its subtype and detects failed deletion; tests cover the mechanism. |
| R-11 | MET | TR-3 implements CONTENT/RECORD behavior and revision row locking; the pre-review regressions added update/delete and state coverage. |
| R-12 | MET | TR-4 enforces lifecycle transitions, write-once fields and DRAFT-only deletion; regression coverage is broad. |
| R-13 | PARTIAL | The CHECKs cover the main state equivalences, but the combined hash predicate accepts one hash set alone outside frozen states (D-001). |
| R-14 | MET | Partial unique index enforces one DRAFT per variant and the conflict maps to REVISION_CONFLICT. |
| R-15 | MET | Package rows are immutable after publication; row and TRUNCATE guards plus duplicate-version handling are tested. |
| R-16 | MET | Lockfile A pin carries content_hash, participates in CONTENT mutability and checks tenant compatibility with the package reference. |
| R-17 | NOT_MET | Allowed names and uniqueness are enforced, but missing precondition rows are accepted (D-002). |
| R-18 | PARTIAL | Append-only triggers, per-tenant chain head and chain hashing are implemented; verification misses deletion of the entire event history (D-003). |
| R-19 | MET | peep_ai has read-only grants; negative write tests cover registry, revision, package and audit. |
| R-20 | MET (CI evidence) | Alembic applies the baseline on an empty PostgreSQL 16 service; downgrade raises as required. CI run 47443317747 succeeded. |

## NEW-item audit (N-15…N-28)

All are implementation proposals beyond the source detail and require owner disposition. The implementations are generally reasonable for this baseline; the caveats below should be resolved with the findings and owner decisions.

| Item | Assessment |
|---|---|
| N-15 — SQLSTATE P0001 and stable error prefix | Reasonable transport choice; session.py maps the prefix to PortError. No conflict with S1’s stable error codes. |
| N-16 — role layout | Fits the module boundaries and keeps the release process outside peep_app. Role memberships use INHERIT FALSE and SET TRUE. |
| N-17 — tenant bootstrap by peep_identity | Coherent bootstrap rule; authenticated identity and first-tenant creation remain deployment concerns. |
| N-18 — DRAFT-only revision deletion and identity fields write-once | Consistent with immutable revision identity and the stated lifecycle extension. |
| N-19 (extended) — REJECTED record writes use REVISION_NOT_EDITABLE | Consistent with rejected revisions being non-editable; the code is catalogued and tested. |
| N-20 — database-computed audit chain | Sound placement for the chain; the row-head implementation addresses concurrent writers. D-003 identifies an uncovered destructive-verification case. |
| N-21 — additional stable error codes | Appropriate to express S1 integrity failures and tenancy checks; codes are present in the catalogue. |
| N-22 — peep_integrity owner with BYPASSRLS | Necessary for integrity checks independent of tenant session state; privileges are narrow. The disclosed peep_owner SET membership remains an owner-level trust decision. |
| N-23 — wp2.lockfile header is authoritative | Reasonable reconciliation for the header absent from S1 §6.4; freeze checks compare the stored header hash. |
| N-24 — peep_app role switching without inheritance | Directly addresses R-08 privilege inheritance; behavior is tested through a real login. |
| N-25 — tenant on package_dependency | Makes dependency visibility tenant-aware and limits SYSTEM dependencies to release; trigger and RLS paths are tested. |
| N-26 — per-tenant audit head and chain fields | Good concurrency design and session-scoped verification; D-003 and D-004 identify remaining audit-verification and ID-policy gaps. |
| N-27 — module DELETE on platform.entity | Needed by invoker TR-2; restrictive owner-module policy still gates deletion. |
| N-28 — abort on unsafe pre-existing roles | Sensible cluster safety check; migration checks the stated high-risk role attributes before proceeding. |

## Validation-claims check

RESULT_r2 reports 342 passing tests and clean Ruff. GitHub Actions run 47443317747 for commit 1ea4e52 completed successfully; the test job shows both ruff check src tests migrations and pytest -q succeeded. This supports the CI claim. I did not run the suite locally. The current tests do not cover the partial-hash, incomplete-freeze-evaluation, or empty-audit-chain cases above.

## Items the reviewer could not verify

- The architecture sources label Part V.3 and the new database design as proposed. This review checks implementation against the requested rules; it does not make the pending owner approvals.
- The self-finding CL-11a-006 records that peep_owner can SET ROLE peep_integrity. The database tests do not assess the operational controls over who can assume the migration-owner role.
- PostgreSQL identity override behavior is documented and the test does not exercise it; local runtime confirmation was not performed.

## Decisions the reviewer believes need the owner

- Approve or revise NEW items N-15…N-28, including the trust boundary for peep_integrity and the added lockfile header.
- Confirm the expected freeze_check row set for WORKING and RELEASE evaluations, especially treatment of P6.
- Decide whether audit IDs must be unconditionally server-assigned despite PostgreSQL’s override syntax.
