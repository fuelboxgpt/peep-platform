# CL-11a — Result r2 (after the independent pre-review)

| Field | Value |
|---|---|
| Outcome claimed | All 21 pre-review findings fixed (see `RESPONSE_prereview_r1.md`); ready for the Codex review |
| Tests (local, PostgreSQL 16.15) | `pytest -q`: 342 passed (236 non-database plus 106 database: 69 in `test_baseline.py`, 37 in `test_hardening.py`). The database tests also passed over TCP with a password, as CI connects. The concurrency tests passed 3 runs out of 3 |
| Lint | `ruff check src tests migrations`: clean |

## Requirement checklist (r2)

| Req | Status | Change since r1 | Tests |
|---|---|---|---|
| R-01, R-02 | Met | `audit_chain_head` added | `test_r01_r02_…` |
| R-03 | Met | Knowledge references are tenant-checked (`tr07_knowledge_ref`) | `test_r03_…` (2), `test_003_…` |
| R-04 | Met | TR-6 now compares real tenants (`peep_integrity`) | `test_r04_…` (3), `test_006_tr6_…` |
| R-05 | Met | Dependency rows have a tenant and write policies; release role writes SYSTEM only | `test_r05_…` (2), `test_002_…` (2), `test_009_…` |
| R-06 | Met | — | `test_r06_…` (4) |
| R-07 | Met | — | `test_r07_…` (2) |
| R-08 | Met | INHERIT FALSE; check uses USAGE; tested with a real `peep_app` login | `test_r08_…` (2), `test_001_…` (3) |
| R-09 | Met | TR-1 does not depend on the session tenant | `test_r09_…` (2), `test_006_tr1_…` (2) |
| R-10 | Met | — | `test_r10_…` (2) |
| R-11 | Met | RECORD rule runs first; UPDATE and DELETE coverage added | `test_r11_…` (11), `test_013_…` (5) |
| R-12 | Met | REJECTED same-state code changed (N-19) | `test_r12_…` (19), `test_015_…` |
| R-13 | Met | All five CHECKs have negative tests | `test_r13_…` (5), `test_013_…` (2) |
| R-14 | Met | Mapped to REVISION_CONFLICT | `test_r14_…` |
| R-15 | Met | TRUNCATE guard; duplicate mapped to PACKAGE_IMMUTABLE | `test_r15_…` (3), `test_017_…` |
| R-16 | Met | Tenant check on the pin | `test_r16_…`, `test_003_…` |
| R-17 | Met | TRUNCATE guards on RECORD tables | `test_r17_…`, `test_017_…` |
| R-18 | Met | Chain head, identity id, server time, JSON hash input, head check, refusal of foreign tenants | `test_r18_…` (2), `test_004_…` (3), `test_005_…` (2), `test_011_…`, `test_012_…` (2) |
| R-19 | Met | — | `test_r19_…` (4) |
| R-20 | Met | SQL runs unparsed on the raw cursor; unsafe pre-existing roles abort the migration | `test_r20_…`, `test_019_…` |

## NEW items (N-15…N-21 in RESULT_r1, plus)

| ID | Item | Why |
|---|---|---|
| N-19 (extended) | A REJECTED revision cannot change: REVISION_NOT_EDITABLE | PR-CL-11a-015 |
| N-22 | Role `peep_integrity` (NOLOGIN, BYPASSRLS, SELECT on the tables the integrity triggers read, UPDATE(state) on `design_revision` only so FOR SHARE is permitted) owns the integrity trigger functions | Integrity checks must not depend on the session tenant (PR-CL-11a-006) |
| N-23 | `wp2.lockfile` (header) is authoritative; a freeze whose `lockfile_hash` differs from it is refused (FREEZE_POLICY_UNMET, P1) | S1 §4.6 has a header but no table; avoids two disagreeing hashes (PR-CL-11a-016) |
| N-24 | `peep_app` holds module roles `WITH INHERIT FALSE, SET TRUE` | Write boundaries cannot be skipped (PR-CL-11a-001) |
| N-25 | `package_dependency.tenant_id` mirrors the depender. Tenants write dependencies of their own packages only; SYSTEM packages depend only on SYSTEM packages | V.3 rules 2 and 6 (PR-CL-11a-002) |
| N-26 | Audit chain: per-tenant head row, `chain_seq`, identity id, server-assigned time, JSON-array hash input; verification only for the session tenant | M.12 needs a chain that survives concurrency (PR-CL-11a-004, -005, -011, -012) |
| N-27 | Module roles have DELETE on `platform.entity`, limited by the owner-module policy, because TR-2 runs as the deleting module | S1 TR-2 (PR-CL-11a-016) |
| N-28 | The migration aborts if pre-existing `peep_*` roles carry unsafe attributes | PR-CL-11a-019 |

## Self-findings (open)

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| CL-11a-002 | MINOR | TR-5 (application audit row after a rejected frozen write) | CL-11b |
| CL-11a-003 | MINOR | Revision copy (S1 §6.3) | CL-11b |
| CL-11a-006 | MINOR | `peep_owner` is a member of `peep_integrity` (SET, no INHERIT), so a migration author could act with BYPASSRLS. It is needed so later migrations can assign function ownership | Accepted for now. Could be revoked and re-granted per migration |
| CL-11a-007 | INFO | The test fixture `app_conn` gives `peep_app` LOGIN with a throwaway password and removes it afterwards. Roles are cluster-wide, so this briefly affects the local development cluster | Test-only |

CL-11a-001 (TR-6 seeing only the session tenant) is **resolved** by N-22.
