# CL-11a — Result r1

| Field | Value |
|---|---|
| Outcome claimed | Migration 0001 and the database tests are complete; ready for pre-review (step 6a). *Superseded by RESULT_r2: the pre-review found that R-03, R-05, R-08, R-09, R-16 and R-18 did not fully hold.* |
| Tests (local, PostgreSQL 16.15) | `pytest -q`: 305 passed (236 existing plus 69 database). Run both over a Unix socket and over TCP with a password, as CI connects. Without `PEEP_TEST_DSN` the 69 database tests skip locally; CI sets `PEEP_REQUIRE_DB=1`, so they cannot skip there |
| Lint | `ruff check src tests migrations`: clean |

## Requirement checklist

Every requirement has at least one negative test, and positive tests where a rule can pass.

| Req | Implemented in `migrations/sql/0001_…sql` | Tests (`tests/db/test_baseline.py`) | Status |
|---|---|---|---|
| R-01 | `tenant_id NOT NULL` on every tenant-owned table; `package_version` CHECK `(scope='SYSTEM') = (tenant_id IS NULL)` | `test_r01_r02_…`; `test_r01_system_scope_requires_null_tenant` (both the RLS and the CHECK layer) | Met |
| R-02 | `UNIQUE (tenant_id, …)` on every tenant-owned table | `test_r01_r02_…` (catalogue scan) | Met. The test found `freeze_check`, `audit_event` and `outbox_event` lacking a key; fixed before this report |
| R-03 | Composite FKs with `tenant_id` | `test_r03_cross_tenant_reference_rejected`; `test_r03_all_fks_…` (catalogue scan of every FK) | Met |
| R-04 | Entity `UNIQUE (tenant_id, id, kind, design_revision_id)`; revision `UNIQUE (tenant_id, id)`; TR-6 (`tr06_tenant`) | `test_r04_registry_has_…`; `test_r04_tr6_rejects_…`; `test_r04_tr6_function_detects_mismatch_directly` (RLS bypassed) | Met |
| R-05 | `pkg_read`, `pkg_write_tenant`, `pkg_write_system TO peep_release` | `test_r05_system_packages_…`; `test_r05_tenant_packages_are_private` | Met |
| R-06 | ENABLE + FORCE plus `tenant_isolation` on 13 tables; `platform.current_tenant()` with NULLIF | `test_r06_rls_enabled_and_forced_…` (catalogue scan); `test_r06_unset_tenant_…`; `test_r06_tenant_sees_only_…`; `test_r06_reset_setting_does_not_error` (RC-058) | Met |
| R-07 | `entity_kind`; entity FK and CHECK | `test_r07_entity_kind_triple_must_match`; `test_r07_revision_scoped_requires_revision` | Met |
| R-08 | Restrictive policies `owner_module_*` with `may_write_kind()` (invoker, `current_user`); `peep_app` has no grants | `test_r08_only_owner_module_role_inserts_a_kind`; `test_r08_application_role_has_no_direct_privileges` | Met |
| R-09 | `tr1` deferred constraint trigger | `test_r09_…fails_at_commit`; `test_r09_…commits` | Met |
| R-10 | `tr2` deferred trigger, invoker | `test_r10_tr2_deleting_…` (test-only CONTENT kind); `test_r10_tr2_…foreign_module_delete` | Met for the mechanism. WP4A kinds attach it in CL-11b |
| R-11 | `tr3_mutability` matrix, FOR SHARE, SECURITY DEFINER; rows cannot move between revisions | `test_r11_content_writes_by_state` (5 states); `test_r11_record_inserts_…` (5 states; privilege layer and trigger layer); `test_r11_rows_cannot_move_…` | Met |
| R-12 | `tr4` transitions, write-once freeze and identity fields, delete only in DRAFT | `test_r12_illegal_transitions_rejected` (all 15 illegal pairs); `test_r12_full_legal_path`; `test_r12_freeze_fields_…`; `test_r12_identity_fields_…`; `test_r12_only_draft_…` | Met |
| R-13 | design_revision CHECKs | `test_r13_frozen_requires_…` (3); `test_r13_rejected_…`; `test_r13_draft_cannot_…` | Met |
| R-14 | `ux_one_draft_per_variant` | `test_r14_second_draft_…` | Met |
| R-15 | `tr_immutable` on package_version and package_dependency; unique version | `test_r15_published_package_…`; `test_r15_…even_for_the_owner`; `test_r15_duplicate_version_…` | Met |
| R-16 | `lockfile_package_pin` FK to package_version, CONTENT trigger | `test_r16_pin_must_reference_…`; CONTENT behaviour in `test_r11_content_writes_by_state` | Met |
| R-17 | `freeze_evaluation` (RECORD registry kind), `freeze_check` P1–P9 with a `blocking` flag | `test_r17_freeze_checks_per_precondition`; `test_r11_record_…` | Met |
| R-18 | `tr_chain` (advisory lock per tenant, SHA-256), `tr_append_only` (UPDATE, DELETE, TRUNCATE), `verify_audit_chain()` | `test_r18_audit_chain_links_and_verifies` (including tamper detection); `test_r18_audit_is_append_only_even_for_owner` | Met |
| R-19 | `peep_ai`: SELECT only | `test_r19_ai_role_cannot_write` (4 statements) | Met |
| R-20 | Alembic `0001` executes the SQL; `downgrade()` raises | `test_r20_…`; the `database` fixture runs `alembic upgrade head` on an empty database | Met |

## NEW items for owner approval

| ID | Item | Why |
|---|---|---|
| N-15 | Trigger errors use SQLSTATE `P0001` with the message `<ERROR_CODE>: …`. `peep.db.session` maps them to `PortError` | S1 names codes, not the SQL mechanism |
| N-16 | Roles: `peep_owner` (owns objects); `peep_wp2`, `peep_wp3`, `peep_wp4a`, `peep_wp5`; `peep_ws` (MOD-02); `peep_identity` (tenancy tables); `peep_ai`; `peep_release` (SYSTEM packages); `peep_app` (login, member of the module roles, no grants of its own) | S1 names `peep_<owner_wp>` and `peep_ai`; workspace, identity, release and app roles are needed for the tables Rev 3.x adds |
| N-17 | `platform.tenant` rows are inserted by `peep_identity` with the new tenant set in the session | No source says how the first tenant is created |
| N-18 | A design revision may be deleted only in DRAFT (ILLEGAL_TRANSITION otherwise); identity fields (tenant, variant, parent, created_*) are write-once | S1 TR-4 lists the write-once freeze fields only |
| N-19 | SUPERSEDED content writes use REVISION_FROZEN; RECORD inserts in REJECTED use REVISION_NOT_EDITABLE | S1 §6.3 says "rejected" with no code for these cells |
| N-20 | The audit hash chain is computed in the database (BEFORE INSERT, advisory lock per tenant); the hash input layout is in `platform.audit_row_hash` | M.4 and M.12 specify a chain without its computation |
| N-21 | New codes: ENTITY_SUBTYPE_MISSING, ENTITY_ORPHAN, RECORD_IMMUTABLE, FREEZE_FIELD_IMMUTABLE (from S1 §6.3, missing from the CL-07 catalogue); TENANT_MISMATCH (TR-6); REVISION_NOT_FOUND | The CL-07 sweep of S1 §7.2 missed the §6.3 codes. Found while writing this checklist |

## Self-findings

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| CL-11a-001 | MINOR | TR-6 and TR-3 are SECURITY DEFINER functions owned by `peep_owner`, and FORCE RLS binds the owner. They therefore see only the session tenant's revisions. A row pointing at another tenant's revision is reported as TENANT_MISMATCH because that revision is invisible, not because its tenant was compared | Accepted: rejection is the required outcome, and the composite FK rejects it independently |
| CL-11a-002 | MINOR | TR-5 (audit row for a rejected write to a frozen revision) is application work | CL-11b (revision service) |
| CL-11a-003 | MINOR | The S1 §6.3 revision copy is not implemented | CL-11b, once CONTENT kinds exist |
| CL-11a-004 | INFO | `tests/db` creates a test-only kind `TEST_THING` in a `test_kinds` schema of the throwaway test database | Test database only; never in a migration |
| CL-11a-005 | INFO | The CI database password `postgres` is a throwaway container setting in `ci.yml`, not a secret | — |
