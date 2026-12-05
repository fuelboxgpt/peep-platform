# CL-11a — S1 database baseline: platform, workspace and revision core

| Field | Value |
|---|---|
| Task | CL-11 part a, the first S1 implementation increment |
| Branch | `task/CL-11a` |
| Author | Claude |
| Pre-reviewer | Independent Claude agent (step 6a) |
| Reviewer | Codex |
| Approver | Owner |
| Baseline | DCP-001 (GA-01…GA-09 approved), CL-07 contracts (approved), Part V.3 tenancy |

## Objective

The first forward-only Alembic migration. It creates the tenancy, registry, revision, package and lockfile tables S1 needs before structure (CL-11b) and parameters (CL-11c). It enforces the S1 §6.2–6.3 database rules and Part V.3 tenancy at the database level, and tests every rule positively and negatively against a real PostgreSQL database, both locally and in CI.

## Scope

| In | Out (later increments) |
|---|---|
| Roles: owner, one per module, AI, release, application | WP4A tables and instantiation (CL-11b) |
| `platform`: tenant, organisation, user_account, membership, entity_kind, entity, audit_event (hash chain), outbox_event, inbox | WP3 tables and parameters (CL-11c) |
| `ws`: project, product, product_variant | Python services (CL-11b onwards) |
| `wp2`: package_version, package_dependency, design_revision, lockfile, lockfile_package_pin, freeze_evaluation, freeze_check | Lockfile B, which needs WP4A (CL-11b) |
| Triggers: TR-1, TR-2, TR-3, TR-4, TR-6; package immutability; audit append-only and hash chain | TR-5: written by the application after a rollback (CL-11b) |
| RLS: tenant policy on every tenant-owned table (ENABLE + FORCE), SYSTEM-scope package rule, per-module registry insert policy | Copy algorithm (needs content kinds, CL-11b) |
| CI: a PostgreSQL 16 service runs the migration and the database tests | — |

## Requirement checklist (the source of the tests)

| Req | Rule | Source |
|---|---|---|
| R-01 | Every tenant-owned table has `tenant_id NOT NULL`; only SYSTEM-scope knowledge has NULL, with `(scope='SYSTEM') = (tenant_id IS NULL)` | V.3 rules 1–2 |
| R-02 | Tenant-scoped key `UNIQUE (tenant_id, id)` on every tenant-owned table | V.3 rule 3 |
| R-03 | Every FK between tenant-owned tables includes `tenant_id`; a cross-tenant reference is rejected | V.3 rule 4 |
| R-04 | Registry: `(tenant_id, id, kind, design_revision_id)` is unique; the design revision key is `(tenant_id, id)`; TR-6 rejects a tenant different from the revision's | V.3 rule 5; RC-059 |
| R-05 | SYSTEM packages are readable by every tenant and writable only by the release role | V.3 rules 2, 6 |
| R-06 | ENABLE + FORCE RLS with the NULLIF tenant policy; an unset tenant sees 0 rows and cannot write | GA-03; RC-058 |
| R-07 | `entity_kind (kind, owner_wp, revision_scoped, mutability_class, subtype_table)`; entity FK to `(kind, revision_scoped, mutability_class)`; `revision_scoped = (design_revision_id IS NOT NULL)` | S1 §6.2 |
| R-08 | Registry INSERT/UPDATE/DELETE only by the owning module's role (`peep_<owner_wp>`) | S1 §6.3 RLS; §7.2 write boundaries |
| R-09 | TR-1: a registry row without its subtype row fails at commit with ENTITY_SUBTYPE_MISSING | S1 §6.3 |
| R-10 | TR-2: deleting a subtype row deletes its registry row in the same transaction; otherwise ENTITY_ORPHAN | S1 §6.3 |
| R-11 | TR-3 mutability matrix for every state × {CONTENT write, RECORD insert, RECORD update/delete}, with the S1 error codes; revision row read FOR SHARE | S1 §6.3 |
| R-12 | TR-4: only DRAFT→IN_REVIEW, IN_REVIEW→DRAFT, IN_REVIEW→FROZEN, IN_REVIEW→REJECTED, FROZEN→SUPERSEDED; freeze_class, frozen_at, lockfile_hash and content_hash are write-once | S1 §6.3; DR-017 |
| R-13 | design_revision CHECKs: frozen ⇔ frozen_at; freeze_class ⇔ FROZEN or SUPERSEDED; hashes ⇔ FROZEN or SUPERSEDED; SUPERSEDED ⇔ superseded_by; REJECTED ⇔ rejected_at | S1 §6.4 |
| R-14 | One DRAFT per variant (partial unique index) | S1 §6.4; M.11 |
| R-15 | Package versions are immutable after publication (PACKAGE_IMMUTABLE) | S1 §7.2 I-1 |
| R-16 | Lockfile A pins reference package versions and carry the content hash; they are CONTENT (TR-3) | S1 §4.6, §6.4 |
| R-17 | Freeze evaluation (RECORD, registry kind FREEZE_EVALUATION) with one freeze_check row per precondition P1…P9 | S1 §4.9, §6.2 |
| R-18 | audit_event is append-only (no UPDATE or DELETE, owner included) and hash-chained per tenant; a verification function detects a break | M.4, M.12 |
| R-19 | The AI role cannot write the registry, revisions or packages | S1 §6.3 (N-01) |
| R-20 | The migration is forward-only (downgrade raises) and applies cleanly to an empty database | M.9 |

**Precedence notes (DR-045).**
- S1 §6.4 references `wp2.product_variant`; Rev 3.0 M.3 places product_variant in `ws` (MOD-02). Rev 3.x wins: the table is `ws.product_variant`.
- S1 names no SQLSTATE for trigger errors. Triggers raise SQLSTATE `P0001` with the message prefixed `<ERROR_CODE>:` (NEW, N-15).
