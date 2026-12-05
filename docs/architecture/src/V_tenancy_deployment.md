# Part V — Tenancy, identity and the Windows-local-to-cloud deployment path (Rev 3.1 delta)

## V.1 Purpose, status and sources

**Purpose.** The owner requires the following deployment path (OWN §2.1):

1. a personal platform on the owner's Windows PC;
2. then an affordable cloud deployment for collaboration and expert review;
3. then a commercial-grade product.

Multi-user and multi-project support are mandatory directions, even if the first implementation is single-user (OWN §2.2). Rev 3.0 had no tenancy model and no Windows path:

- lineage gap G-C2 (CRITICAL) and verification V-04;
- lineage gap G-M3 (MAJOR), verification V-08 and finding X-02.

v2.3 had tenancy items that Rev 3.0 dropped: OD-003, OD13-02 and `tenant_id` (v2.3 §12.3, §12.22, §13.3, §13.14, §13.16). This Part restores them as a designed model.

**Executed so far.** T-TEN-01, 01b, 03, 04, 04b, 04c and 07…10 were executed against PostgreSQL 16 on a representative DDL subset (`tasks/CL-01-02/evidence/tenancy_ddl_check.sql`, output alongside): all behaved as expected. This verifies the key and policy rules, not a full schema.

**Status.** These owner decisions were accepted on 2026-12-05:

- **OD-B:** single tenant now, with tenant-ready keys and row-level security;
- **OD-E:** containerised stack on a Windows container runtime, prototyped before commitment;
- **OD-RES-1:** no data-residency requirement now; data location configurable.

The detailed design in this Part is **PROPOSED**. Nothing here has been tested on the owner's PC; V.6 gives the prototype test plan that must pass first.

## V.2 Tenancy options (V-AC-01)

| Criterion | Option 1: one organisation per deployment | Option 2: multi-tenant shared deployment from day one | Option 3: single tenant now, tenant-ready keys and RLS |
|---|---|---|---|
| Isolation strength | Physical: separate database per deployment | Logical: row-level security and tenant keys must be right everywhere | Logical model built in from the start; exercised with one tenant locally and in tests with two |
| Cost now | Lowest | Highest: isolation tests, tenant administration, noisy-neighbour controls | Low: one extra key column and policies |
| Migration effort to multi-tenant cloud | High: every table, key and query gains a tenant dimension later; data must be re-keyed | None | Low: turn on tenant administration; data already keyed |
| Effect on library scopes (Part U) | Organisation and public libraries need cross-deployment exchange only | Native | Personal and organisation scopes native; public scope via signed archive exchange or a later shared tenant |
| Effect on the local Windows deployment | Natural | Unnecessary complexity | Natural: one tenant, one organisation |
| Rework risk | High (schema-wide) | Low | Low |

**Decision (ACCEPTED, OD-B): option 3.** It is recorded as DR-039.

## V.3 Data model (V-AC-02)

**Hierarchy.**

| Level | Entity | Notes |
|---|---|---|
| Tenant | `platform.tenant` | Isolation boundary: one tenant per customer organisation in the cloud; exactly one locally. Carries `data_location` (V.9) |
| Organisation | `platform.organisation` | Legal or business entity inside a tenant. 1:1 with the tenant for now; a tenant may hold several organisations later (group companies) |
| User | `platform.user_account`, `platform.membership` | A user belongs to a tenant through a membership with roles (A.3). Personal library scope is (tenant, user) |
| Workspace | — | Not introduced. Rev 3.0's project already plays this role; a separate level would add nothing now |
| Project → product → variant → design revision | `ws.project`, `ws.product`, `ws.product_variant`, `wp2.design_revision` | Unchanged from Rev 3.0, gaining `tenant_id` |

**Keys and references.**

1. **Tenant-owned tables carry `tenant_id uuid NOT NULL`.** This applies to every domain, record and audit table. The key is denormalised on purpose, so that every row-level security policy is one simple predicate and every index can lead with it.
2. **One exception: platform-provided knowledge.** Knowledge-package tables have a `scope` column. A SYSTEM-scope row (for example the base unit catalogue) has `tenant_id` NULL; a TENANT-scope row has its tenant. A check constraint enforces `(scope = 'SYSTEM') = (tenant_id IS NULL)`. The policy on these tables lets every tenant **read** its own rows and SYSTEM rows, but **write** only its own rows. SYSTEM rows are written only by the platform release process, as a role outside the application. No other table may have a NULL `tenant_id`.
3. **Every tenant-owned table has a tenant-scoped key** `UNIQUE (tenant_id, <id>)`. Business keys lead with `tenant_id`, for example `UNIQUE (tenant_id, project_code)` and `UNIQUE (tenant_id, scope, scope_owner_id, block_key)`.
4. **Every foreign key between tenant-owned tables is composite and includes `tenant_id`.** Example: `membership (tenant_id, organisation_id)` references `organisation (tenant_id, organisation_id)`. This makes a cross-tenant reference impossible at the database level, independently of the application and of row-level security. It answers review finding CX-CL0102-D-001: a membership of tenant A can no longer point to an organisation of tenant B.
5. **The entity registry joins the tenant without breaking the triple FK.** `platform.entity` gains `tenant_id`. The triple key (id, kind, design_revision_id) stays unique. Following rule 4, every typed reference carries `tenant_id` and its foreign key is `(tenant_id, id, kind, design_revision_id)`, targeting `UNIQUE (tenant_id, id, kind, design_revision_id)` on `platform.entity`. The design revision's own key becomes `(tenant_id, design_revision_id)`. A typed reference therefore cannot point at another tenant's entity, even with a valid triple (verified by `tasks/CL-03-06/evidence/entity_rls_check.sql`, E-11; RC-059). A trigger (TR-6, new) rejects any row whose `tenant_id` differs from its design revision's tenant, as a second line of defence.
6. **References to SYSTEM-scope packages** are the only foreign keys allowed to point at a row with a NULL tenant. They use the package's single-column key, and the referencing row keeps its own tenant.

**DDL sketch (PROPOSED).** The rules above were executed against PostgreSQL 16 with a representative subset of this DDL: `tasks/CL-01-02/evidence/tenancy_ddl_check.sql`, with its output in `tenancy_ddl_check_output.md`.

```sql
CREATE TABLE platform.tenant (
  tenant_id     uuid PRIMARY KEY,
  name          text NOT NULL,
  data_location text NOT NULL DEFAULT 'UNSPECIFIED'   -- V.9; e.g. 'LOCAL', 'cloud:<provider>:<region>'
);
CREATE TABLE platform.organisation (
  tenant_id       uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  organisation_id uuid PRIMARY KEY,
  name            text NOT NULL,
  UNIQUE (tenant_id, organisation_id),                -- tenant-scoped key (rule 3)
  UNIQUE (tenant_id, name)
);
CREATE TABLE platform.user_account (
  user_id      uuid PRIMARY KEY,
  display_name text NOT NULL,
  auth_mode    text NOT NULL CHECK (auth_mode IN ('LOCAL_SINGLE_USER','OIDC')),
  oidc_issuer  text, oidc_subject text,
  UNIQUE (oidc_issuer, oidc_subject)
);
CREATE TABLE platform.membership (
  tenant_id       uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  user_id         uuid NOT NULL REFERENCES platform.user_account(user_id),
  organisation_id uuid,
  roles           text[] NOT NULL,
  PRIMARY KEY (tenant_id, user_id),
  FOREIGN KEY (tenant_id, organisation_id)            -- composite (rule 4)
      REFERENCES platform.organisation(tenant_id, organisation_id)
);

-- tenant-owned domain table, e.g.
CREATE TABLE ws.project (
  tenant_id       uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  project_id      uuid PRIMARY KEY,
  organisation_id uuid NOT NULL,
  project_code    text NOT NULL,
  UNIQUE (tenant_id, project_id),
  UNIQUE (tenant_id, project_code),
  FOREIGN KEY (tenant_id, organisation_id) REFERENCES platform.organisation(tenant_id, organisation_id)
);
ALTER TABLE ws.project ENABLE ROW LEVEL SECURITY;
ALTER TABLE ws.project FORCE ROW LEVEL SECURITY;   -- DCP-001 GA-03: RLS also binds the table owner
CREATE POLICY tenant_isolation ON ws.project
  USING (tenant_id = NULLIF(current_setting('peep.tenant_id', true), '')::uuid)
  WITH CHECK (tenant_id = NULLIF(current_setting('peep.tenant_id', true), '')::uuid);

-- knowledge table with the SYSTEM exception (rule 2)
CREATE TABLE wp2.package_version_scope_sketch (
  package_version_id uuid PRIMARY KEY,
  scope     text NOT NULL CHECK (scope IN ('SYSTEM','TENANT')),
  tenant_id uuid REFERENCES platform.tenant(tenant_id),
  CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL))
);
-- policies: SELECT USING (tenant_id IS NULL OR tenant_id = current tenant);
--           INSERT/UPDATE WITH CHECK (tenant_id = current tenant)
```

**How the tenant is set.**

- The application sets `peep.tenant_id` per transaction (`SET LOCAL`) from the authenticated session. It never takes the tenant from request input.
- Module roles (M.4) keep their existing grants. The tenant policy is additional, and both must allow access.
- Workers receive the tenant in the signed job envelope (N.9) and set it in the same way.
- A test suite runs every repository query with two tenants and asserts that no row leaks across (V.10, T-TEN-01…10).
- If `peep.tenant_id` is not set, the policies compare against NULL: every query on a tenant-owned table returns no rows and every write is rejected (fails closed).

**Migration from the Rev 3.0 DDL.** This is an expand–contract migration (M.9):

1. Add `tenant_id` as nullable.
2. Back-fill it with the single local tenant.
3. Set it NOT NULL.
4. Add the policies and unique keys.

S1 has not been implemented, so the S1 schema simply starts with `tenant_id`.

![D32 — Tenancy hierarchy and the deployment path from the Windows PC to the cloud: same containers, same schema, adapters switched by configuration.](../img/D32_tenancy_deploy.png){width=17cm}

## V.4 Identity (V-AC-03)

**One authorisation interface, two authentication adapters.**

| Mode | Authentication | Use | Authorisation |
|---|---|---|---|
| LOCAL_SINGLE_USER | Local account created at install. Default: bound to the Windows user running the stack, with an optional passkey or password for the web UI. API bound to `127.0.0.1` only | Owner's PC (OWN §2.1, step 1) | The same RBAC/ABAC engine as Q.2; the one user holds all roles of the one tenant |
| OIDC | External identity provider (OD13-03), MFA for privileged roles | Cloud and team use (steps 2–3) | Same engine |

**Separation of duties in single-user mode.** Rev 3.0 gates require approver ≠ author (Q.2, O.17). One person cannot satisfy that, and the platform must not pretend otherwise. Proposed rule:

- In LOCAL_SINGLE_USER mode the owner may approve their own work. The approval record is marked `SELF_APPROVED`.
- `SELF_APPROVED` satisfies gates whose policy allows it: DESIGN-class and lower freezes, PERSONAL-scope maturity up to PROJECT_VERIFIED.
- It never satisfies gates that require independent review: G-VER, G-REL, G-LIB (ORGANISATION_APPROVED) and INDEPENDENTLY_REVIEWED. Those wait until a second human reviewer exists (cloud step 2), and the waiting state is visible.
- An AI review never counts as the second human.

This rule is decision OD-TEN-4, APPROVED by the owner on 2026-12-05 (V.4 rule as written).

**Local-to-cloud identity remapping.**

- On migration (V.8), each local user is mapped to an OIDC identity in the target tenant through `platform.identity_map` (local_user_id → issuer, subject), confirmed by the owner.
- Records keep their original actor ID. The map makes them resolvable.
- Audit entries are never rewritten.

## V.5 Storage, runtime and adapters (V-AC-05)

| Concern | Local (Windows PC) | Cloud | Status and source |
|---|---|---|---|
| Database | PostgreSQL ≥ 15 container, volume on local disk, port bound to 127.0.0.1 | Managed or self-run PostgreSQL ≥ 15 | Carried from Rev 3.0 DR-031 (PROPOSED). The same engine in both modes keeps RLS, triggers and migrations identical |
| Object store | **Filesystem adapter**: content-addressed directory (`/data/objects/<sha256>`), on a Docker volume | S3-compatible adapter | PROPOSED, DR-042. One `ObjectStore` port with contract tests run against both adapters. MinIO is not needed locally, which avoids the licence question OI-050 on the PC |
| Application and workers | `peep-app` (API + UI) and `peep-worker-calc` containers | Same images | Carried from DR-030 (PROPOSED) |
| Job queue | PostgreSQL-backed queue (R.2) | Same; broker only if R.2 triggers | Carried from R.2 (PROPOSED) |
| Secrets | Stored with Windows protection: DPAPI-protected file mounted read-only into containers, or Docker secrets | Cloud secret manager | PROPOSED, DR-042. Never in the database, images, lockfiles or the repository |
| Signing key (freeze records, Q.6) | Local key file under DPAPI, generated at install | KMS/HSM key per tenant | PROPOSED. Local freeze signatures are verifiable after migration (V.8) |
| Tool agents (MOD-16) | Optional; same agent runs natively on Windows for KiCad etc. | Same, on engineering hosts | Rev 3.0 N.9 (PROPOSED) |
| Backups | Nightly `pg_dump` plus object-directory copy to an owner-chosen folder or drive; restore drill monthly | R.6 | PROPOSED |
| Identity | LOCAL_SINGLE_USER adapter | OIDC adapter | V.4 (PROPOSED) |

## V.6 Windows-local-first deployment (V-AC-04)

**Options.**

| Criterion | (1) Containers on a Windows container runtime (Docker Desktop or Podman Desktop with WSL2) | (2) Native Windows install (PostgreSQL Windows service, Python virtual environment, local folders) | (3) Cloud-only, PC as browser |
|---|---|---|---|
| Install effort | Medium: install the runtime once, then one compose command | Medium–high: several installers and service configuration; Windows-specific scripts | Low locally; needs hosting from day one |
| Reliability | Good once the runtime is healthy; depends on WSL2 and virtualisation being enabled | Good; fewer moving parts at runtime, more at install | Depends on hosting |
| Backup / restore | Volumes plus `pg_dump`; scriptable the same way as in the cloud | `pg_dump` plus folder copy; Windows-specific scripts | Hosting's |
| Resource use | WSL2 VM memory (cap configurable); idle footprint to be measured | Lower | Minimal locally |
| Licence | Docker Desktop licence terms must be checked for the owner's company size and use; Podman Desktop is an open-source alternative | PostgreSQL and Python open source | Hosting cost from day one (OWN §2.3: budget not fixed) |
| Parity with cloud | **Identical images, schema and adapters**; only configuration differs | Divergent packaging; two install paths to maintain | Full parity |
| Fit to OWN §2.1 | Good: local first, no throwaway design | Partial: risks becoming the "throwaway desktop-only design" OWN §2.1 warns against | Skips step 1 |

**Decision (ACCEPTED as direction, OD-E): option 1.**

- It is recorded as DR-040 and **remains unverified until the prototype test plan below passes on the owner's PC**.
- If the prototype fails on a criterion that cannot be fixed, the fallback is option 2 with the same application code and adapters. Only the packaging differs.

**Local deployment layout (PROPOSED).** `docker compose` runs these services:

- `db` (PostgreSQL);
- `app` (API and UI, published only on `127.0.0.1:8080`);
- `worker-calc`.

Volumes: `pgdata`, `objects`, `backups`. One configuration file selects the adapters: `PEEP_MODE=local`, the filesystem object store and LOCAL_SINGLE_USER. Upgrades pull new images and run forward-only migrations (M.9) after an automatic pre-upgrade backup.

**Prototype test plan (to run in S0 before the direction is committed).**

| Test | Procedure | Pass criterion |
|---|---|---|
| PT-01 Install | From a clean user account on the owner's PC: install the runtime, clone the repository, run compose | Running stack in ≤ 60 min of hands-on time, following written steps only |
| PT-02 Health | Start the stack; open UI and API health endpoints | All services healthy within 2 min of start |
| PT-03 Function | Run the golden-vector suite and one calculation through the API | All checks pass; results identical to CI |
| PT-04 Persistence | Restart the PC; restart the stack | Data intact; no manual repair |
| PT-05 Backup / restore | Back up, delete volumes, restore | Restored database and objects; content hashes and freeze signatures verify |
| PT-06 Resources | Measure idle and calculation-load memory and CPU | Idle ≤ 3 GB RAM total for runtime + stack (target to be confirmed by owner) |
| PT-07 Sleep / hibernate | Sleep and resume the PC with the stack running | Stack recovers without data loss; in-flight jobs resume or fail cleanly (N.6) |
| PT-08 File performance | Import a 200 MB artefact set into the object store | Completes; throughput recorded |
| PT-09 Network exposure | Port scan from another device on the LAN | No PEEP port reachable |

The results are recorded as evidence, and DR-040 changes status only by owner decision after PT-01…09.

## V.7 Cloud step (outline, for completeness)

The same images run on a container platform with managed PostgreSQL and S3-compatible storage. The OIDC adapter is enabled, and so is tenant administration (create tenant, organisation, memberships). The hosting choice stays open (OD-R-1). This Part fixes only what the cloud step needs from the local design:

- identical schema with `tenant_id`;
- identical adapters selected by configuration;
- the export/import path in V.8.

## V.8 Local-to-cloud migration (V-AC-06)

**Export archive `peep-export/0.1` (PROPOSED).**

| Part | Content |
|---|---|
| `manifest.json` | Source tenant, PEEP version, schema migration level, list of projects, revisions, packages and evidence with SHA-256 for every file; exporter signature |
| `db/` | Per-module logical dump in JSON Lines, in dependency order, with all IDs preserved |
| `objects/` | Artefact blobs named by SHA-256 |
| `keys/` | Public part of the local signing key, so freeze signatures stay verifiable |
| `audit/` | The local audit chain as a sealed segment, with its head hash |

**Import procedure.**

1. Quarantine and validate (Q.5).
2. Check that the schema level is compatible; migrate forward if needed.
3. Map the source tenant to the target tenant (`tenant_id` rewritten on every row in one transaction).
4. Map identities (V.4).
5. Import the records with their original IDs, content hashes and freeze signatures unchanged.
6. Verify every hash and signature, and that the RLS isolation test passes for the target tenant.
7. Record an import attestation as evidence.

**Preserved:** content hashes, freeze and release records, lockfiles, evidence links, the trace graph and the audit history (as a sealed, verifiable segment).

**Not migrated:**

- secrets and the local private signing key (the cloud tenant gets a new key, and old signatures stay verifiable through the exported public key);
- agent registrations;
- in-flight jobs (they are completed or cancelled before export);
- local backups;
- UI preferences.

## V.9 Data residency (V-AC-07)

Decision OD-RES-1, option 1, was ACCEPTED on 2026-12-05 and is recorded as DR-044.

- **No residency requirement now.**
- **Data location is configuration, not design.** `platform.tenant.data_location` records where a tenant's data lives (`LOCAL`, or a cloud provider and region). Storage adapters and database placement read it.
- Backups follow the same location rule.

**Revisit trigger:** the first cloud deployment, or the first external customer, whichever comes first. A later residency requirement becomes a hosting and configuration choice, not a redesign. The local single-user deployment is unaffected.

## V.10 Verification (PROPOSED tests)

| Test | Purpose |
|---|---|
| T-TEN-01 | Every repository query run as tenant A returns no tenant-B rows (two-tenant fixture) |
| T-TEN-02 | An insert with a mismatching `tenant_id` against its design revision is rejected (TR-6) |
| T-TEN-03 | `peep.tenant_id` unset → every query on a tenant table returns no rows and writes are rejected (fails closed) |
| T-TEN-04 | SYSTEM-scope packages are readable by every tenant and writable by none (no update, no insert) |
| T-TEN-05 | Export → import into a fresh tenant: all hashes and freeze signatures verify; identity map applied |
| T-TEN-06 | SELF_APPROVED approvals do not satisfy independent-review gates |
| T-TEN-07 | A membership whose organisation belongs to another tenant is rejected (composite FK) |
| T-TEN-08 | A SYSTEM row with a tenant, or a TENANT row without one, is rejected (check constraint) |
| T-TEN-09 | A library block version referencing another tenant's block is rejected (composite FK) |
| T-TEN-10 | A project referencing another tenant's organisation is rejected (composite FK) |
| T-ADP-01 | Object-store contract tests pass for both the filesystem and the S3 adapters |

## V.11 Traceability (V-AC-08)

| Source | Item | Disposition |
|---|---|---|
| OWN §2.1 | Local Windows first, then affordable cloud, then commercial; no throwaway desktop design | V.6 (same images in both modes), V.7, V.8 |
| OWN §2.2 | Multi-user, multi-project mandatory in direction; ownership, isolation, permissions, audit, collaboration boundaries designed in from the start | V.2 option 3, V.3, V.4 |
| OWN §2.3 | Prefer open source when adequate; paid tools justified | V.5 filesystem adapter avoids MinIO locally; V.6 licence row (Docker Desktop terms vs Podman) |
| v2.3 §12.22 OD-003 | Single organisation vs multi-tenant, deployment, data residency | Restored as DR-039 (tenancy), DR-040 (deployment) and DR-044 (residency) |
| v2.3 §13.14 OD13-02 | Tenant model: single organisation vs multi-tenant SaaS | Restored: DR-039 option 3 |
| v2.3 §12.3, §13.3 `tenant_id` | Tenant in contract envelope and project table | Restored and extended: `tenant_id` on every table (V.3) and in the job and event envelopes (N.5, N.9 gain `tenant_id`) |
| v2.3 §13.16 | Tenant scope as remaining proof | T-TEN-01…10 (subset executed, V.1) |
| Lineage G-C2, V-04 | No tenancy model in Rev 3.0 | Closed by this Part (PROPOSED design; direction ACCEPTED) |
| Lineage G-M3, V-08, X-02 | No Windows-local-first path | Closed by V.6 and V.8, subject to prototype PT-01…09 |

## V.12 Effects on Rev 3.0 Parts (to apply when Rev 3.1 is consolidated)

| Part | Change |
|---|---|
| C.4 nodes, R.1 environments | Add a "local" environment: Windows PC, compose stack, filesystem object store, LOCAL_SINGLE_USER |
| M.3, M.4 | `tenant_id` on all tables; `platform.tenant`, `organisation`, `user_account`, `membership`, `identity_map`; TR-6 |
| N.5, N.9 | `tenant_id` in the event envelope and the signed job envelope |
| Q.2 | Two authentication adapters; SELF_APPROVED rule (OD-TEN-4) |
| R.2 | Object store row: filesystem adapter locally, S3 in the cloud |
| S | S0: prototype PT-01…09 and the tenant-keyed S1 schema |

These are listed, not applied: this task does not rewrite Rev 3.0 text (task packet §4).

## V.13 Open decisions

| ID | Decision | Options | Recommendation |
|---|---|---|---|
| OD-TEN-1 | Container runtime on the owner's PC | Docker Desktop (licence check); Podman Desktop; Rancher Desktop | Decide after PT-01…09; prefer Podman Desktop if Docker Desktop licence terms do not fit |
| OD-TEN-2 | Local UI authentication | Windows user binding only; plus passkey; plus password | Windows user binding plus optional passkey |
| OD-TEN-3 | Export archive format | Defined `peep-export/0.1` (V.8); database-native dump only | `peep-export/0.1` (portable, hash-verifiable) |
| OD-TEN-4 | Self-approval in single-user mode | V.4 rule; no self-approval at all | V.4 rule |
