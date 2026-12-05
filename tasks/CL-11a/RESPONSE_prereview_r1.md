# CL-11a — Response to the independent pre-review r1

| Field | Value |
|---|---|
| Review answered | `PREREVIEW_claude_r1.md` (step 6a, reviewed `dc9186c`, outcome REWORK_REQUIRED: 6 MAJOR, 10 MINOR, 5 INFO) |
| Sweep | For each finding I looked for the same class of defect elsewhere. The extra items found are listed under "Sweep" |

Each fixed finding has a regression test in `tests/db/test_hardening.py` (named `test_0nn_…`) that reproduces the reviewer's break and asserts one exact outcome.

| Finding | Response | Fix | Test |
|---|---|---|---|
| 001 MAJOR, `peep_app` inherits module privileges | Agreed. PG16 grants with INHERIT TRUE by default | Memberships are granted `WITH INHERIT FALSE, SET TRUE`, and the re-grant also updates memberships that already exist in the cluster. `may_write_kind` uses `pg_has_role(…,'USAGE')`, which respects INHERIT | `test_001_app_role_without_set_role_has_no_access` (a real `peep_app` login over the network: write, read and `may_write_kind` all denied); `test_001_app_role_can_switch_to_a_module_role`; `test_001_memberships_do_not_inherit` |
| 002 MAJOR, dependency rows on SYSTEM and other tenants' packages | Agreed | `package_dependency.tenant_id` is set from the depender by trigger. Writes are allowed only for the depender's own tenant (`dep_write_tenant TO peep_wp2`), and for SYSTEM dependers only by the release role. Reads are own plus SYSTEM. `tr07_knowledge_ref` rejects a resolved package of another tenant | `test_002_…` (2 tests) |
| 003 MAJOR, lockfile pin to another tenant's package | Agreed: V.3 rule 6 allows the single-column FK for SYSTEM packages only | `tr07_knowledge_ref` (owned by `peep_integrity`, independent of RLS) rejects a reference to a package of another tenant. The R-03 catalogue test now requires a tenant check on every FK to `package_version` | `test_003_…`; `test_r03_all_fks_…` |
| 004 MAJOR, audit chain forks under concurrency | Agreed | New `platform.audit_chain_head` (one row per tenant). The trigger locks it `FOR UPDATE`, assigns `chain_seq` and links `prev_hash` from the head. Under READ COMMITTED writers serialise; under REPEATABLE READ and SERIALIZABLE the second writer gets a serialization failure. Verification orders by `chain_seq` | `test_004_read_committed_…` (the reviewer's interleaving: A1, B waits, A2); `test_004_snapshot_isolation_…` (RR and SERIALIZABLE). Each passed 3 runs out of 3 |
| 005 MAJOR, caller-chosen audit id | Agreed | `id GENERATED ALWAYS AS IDENTITY`; the trigger overwrites `occurred_at` (`clock_timestamp()`), `chain_seq`, `prev_hash` and `row_hash` | `test_005_…` (2 tests) |
| 006 MAJOR, TR-1 bypass by changing the tenant before commit | Agreed | New NOLOGIN role `peep_integrity` with BYPASSRLS and minimal SELECT grants. It owns TR-1, TR-3, TR-4, TR-6, the knowledge-reference check, the dependency-tenant trigger and the audit chain functions, so their lookups do not depend on the session tenant. This also resolves self-finding CL-11a-001: TR-6 now compares real tenants | `test_006_tr1_cannot_be_bypassed_…` (tenant cleared and tenant switched); `test_006_tr6_compares_real_tenants` |
| 007 MINOR, `unit_of_work` inside an open transaction | Agreed | Raises unless the connection is idle | `test_007_…` |
| 008 MINOR, `peep_release` in MODULE_ROLES | Agreed | Removed. `release_unit_of_work()` is for the release tooling's own login | `test_008_…`; `test_001_app_role_can_switch…` (`peep_app` cannot become `peep_release`) |
| 009 MINOR, release role writes TENANT packages | Agreed | `pkg_write_tenant TO peep_wp2` | `test_009_…` |
| 010 MINOR, WP6 and WP10 roles missing | Agreed | `peep_wp6` and `peep_wp10` are created. `may_write_kind` also checks that the role exists | `test_010_every_owner_wp_value_has_a_role` |
| 011 MINOR, ambiguous hash input | Agreed | Hash input is `jsonb_build_array(…)::text`; the function is marked STABLE | `test_011_…` (`'A\|B','C'` and `'A','B\|C'` hash differently) |
| 012 MINOR, verification of an invisible tenant reported as intact | Agreed | `verify_audit_chain` refuses any tenant other than the session's (FORBIDDEN). It returns `(verified_rows, first_broken_seq)` and checks the head, so rows removed from the end are detected | `test_012_…` (2 tests); `test_r18_…` |
| 013 MINOR, test gaps on R-11 and R-13 | Agreed | Added: UPDATE and DELETE of existing CONTENT in 4 states; CONTENT registry rows on a frozen revision; the two CHECKs that had no negative test | `test_013_…` (7 tests) |
| 014 MINOR, assertions accepting several outcomes | Agreed. Swept the whole file | Every negative assertion now names one code or one error class. Where two layers apply (privilege, then trigger), each layer has its own test | `test_baseline.py` (r04, r10, r12, r15) |
| 015 MINOR, REJECTED same-state code | Agreed | REVISION_NOT_EDITABLE, recorded as NEW item N-19 (extended) | `test_015_…` |
| 016 MINOR, unlisted deviations | Agreed | (a) `wp2.lockfile` header: the stored header is authoritative, and TR-4 refuses a freeze whose `lockfile_hash` differs from it (FREEZE_POLICY_UNMET, P1). (b) DELETE on `platform.entity` for module roles, needed for TR-2. Both are listed as NEW items N-23 and N-27 | `test_016_…` (header missing; hash differs) |
| 017 INFO, TRUNCATE on package tables | Agreed | Statement-level TRUNCATE guards on `package_version`, `package_dependency`, `freeze_evaluation` and `freeze_check` | `test_017_…` (4 tables, superuser) |
| 018 INFO, RECORD rule after the revision check | Agreed | The RECORD update/delete rule now runs before the revision lookup | Covered by `test_r11_record_…` |
| 019 INFO, existing roles not checked | Agreed | The migration aborts (MIGRATION_ROLE_UNSAFE) if any `peep_*` role has SUPERUSER, CREATEROLE, CREATEDB or BYPASSRLS (except `peep_integrity`), or if `peep_integrity` can log in | `test_019_…` (temporarily gives `peep_ai` BYPASSRLS, then restores it) |
| 020 INFO, `op.execute` bind parameters | Agreed. `exec_driver_sql` was tried first and failed on the `%I` in `format()`, which shows the risk was real | The SQL runs on the raw psycopg cursor with no parameters | The migration runs in every test session |
| 021 INFO, UniqueViolation instead of REVISION_CONFLICT | Agreed, done now rather than in CL-11b | `CONSTRAINT_CODES` maps `ux_one_draft_per_variant` to REVISION_CONFLICT and the package version key to PACKAGE_IMMUTABLE | `test_r14_…`; `test_r15_duplicate_…` |

## Sweep (same class, found beyond the listed findings)

- **Other SECURITY DEFINER functions that depended on the session tenant:** TR-4 (it now reads `wp2.lockfile`) and the dependency-tenant trigger. Both are owned by `peep_integrity` now.
- **Subtype tables added later must grant SELECT to `peep_integrity`,** because TR-1 reads them. This is noted in the migration, and the test-only kind does it.
- **`audit_chain_head` is tenant-owned,** so it gets RLS (ENABLE + FORCE) and is included in the R-03 FK scan.
