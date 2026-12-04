# Part M — Data architecture and physical database design

## M.1 Principles

| ID | Principle | Source / status |
|---|---|---|
| DA-1 | PostgreSQL ≥ 15 is the single relational store; S3-compatible object store for artefacts; no graph, document or vector database before a measured need (pgvector inside PostgreSQL for AI retrieval when needed) | v2.3 ADR-002, REV §8; PROPOSED (DR-031) |
| DA-2 | Revision model A for design data (snapshot per design revision, copy-on-write), model B for knowledge (per-package versions pinned by lockfile) | REV §8.2, AIB §7; PROPOSED (DR-008) |
| DA-3 | Entity registry with triple foreign keys (id, kind, design_revision_id) for every typed reference; no unvalidated polymorphic references except the audit log | CP §5 + S1 §6; PROPOSED (DR-010) |
| DA-4 | Mutability classes CONTENT (immutable after DRAFT) and RECORD (append-only in any non-REJECTED state) | S1 §6.3; PROPOSED (DR-011) |
| DA-5 | Relational for anything with a key, uniqueness rule, FK or hot filter; JSONB only for bounded, schema-validated payloads read whole | WP4A §16.2; SOURCE-DERIVED |
| DA-6 | NUMERIC for human-entered source values; float64 in computation; large vectors as Parquet artefacts with summary rows | v2.3 §13.3.2, REV §8.1 |
| DA-7 | Each module role writes only its own schema, plus RLS-limited registry inserts | S1 §7.2 |

## M.2 Conceptual ER model

The conceptual model has six aggregates, connected through the design revision and the entity registry:

1. **Platform**: project, product, variant, user, role.
2. **Knowledge**: package versions and their content.
3. **Design**: design revision and all CONTENT kinds.
4. **Execution**: runs, results, jobs.
5. **Evidence**: artefacts, evidence, releases.
6. **Governance**: approvals, audit, outbox.

Figures D07a (core) and D07b (product-development domains) show the relationships.

## M.3 Logical model — schemas and principal tables

| Schema | Owner | Principal tables |
|---|---|---|
| `platform` | WP2 | `entity_kind`, `entity`, `user`, `role_grant`, `service_identity`, `audit_event`, `outbox_event`, `inbox` |
| `ws` | MOD-02 | `project`, `product`, `product_variant` |
| `wp2` | WP2 (MOD-14/15) | `package_version`, `package_dependency`, `design_revision`, `lockfile`, `lockfile_package_pin`, `lockfile_topology_pin`, `lockfile_method_pin`, `lockfile_component_pin`, `lockfile_runtime_pin`, `freeze_evaluation`, `freeze_check`, `release_record`, `artifact`, `evidence`, `evidence_link`, `job`, `approval_record`, `review_item`, `assessment_record`, `trace_link`, `trace_link_rule` |
| `wp3` | WP3 | `quantity_kind`, `parameter_definition_version`, `parameter_instance`, `operating_context`, `envelope`, `envelope_variable`, `configuration_option_value`, `parameter_proposal`, `legacy_key_map`, `legacy_import_resolution` |
| `wp4a` | WP4A | `topology_definition`, `topology_variant`, `topology_revision`, `object_type`, `slot_def`, `terminal_def`, `port_type`, `port_type_compatibility`, `port_def`, `port_def_terminal`, `net_def`, `net_def_member`, `switching_state_def`, `transition_def`, `index_domain`, `applicability_rule`, `design_object`, `port_instance`, `port_instance_terminal`, `port_binding`, `net_instance`, `net_alias`, `net_membership`, `terminal_nc_declaration`, `component_assignment` |
| `wp5` | WP5 | `method_version`, `method_binding_def`, `constraint_definition_version`, `method_resolution`, `constraint_instance`, `constraint_result`, `calculation_run`, `run_output_summary`, `solver_group_result`, `dependency_edge`, `edge_kind_rule`, `allocation_target_rule`, `plan` (RECORD), `run_input` (RECORD input fingerprint per run, P.2), `run_output`, `stale_index` (materialised view, ST-1) |
| `req` | MOD-03 | `requirement`, `requirement_source_span`, `requirement_allocation` |
| `comp` | MOD-07 | `selection_report` (RECORD), `manufacturer`, `component`, `component_revision`, `datasheet`, `spec_fact`, `curve_artifact`, `pin_map`, `package`, `lifecycle_event`, `sourcing_snapshot`, `selection_report`, `candidate_evaluation` |
| `bom` | MOD-08 | `bom`, `bom_item`, `bom_line`, `bom_line_refdes`, `bom_alternate`, `bom_effectivity`, `bom_validation_finding` |
| `sch` | MOD-09 | per I.3 |
| `fw` | MOD-10 | `mcu_device`, `mcu_silicon_revision`, `mcu_package_pin`, `mcu_pin_function`, `mcu_peripheral`, `peripheral_allocation`, `pin_allocation`, `fw_requirement_ext`, `sw_component`, `fw_interface`, `task_def`, `isr_def`, `state_machine`, `timing_budget`, `memory_budget`, `control_parameter_set`, `toolchain`, `build_configuration`, `source_revision`, `build_run`, `analysis_run`, `test_run`, `fw_artifact` |
| `pcb` | MOD-11 | per K.2 |
| `sim` | MOD-12 | `scenario`, `run`, `result_quantity`, `correlation` |
| `vv` | MOD-13 | per L.8 |
| `integ` | MOD-16 | `tool`, `adapter_version`, `capability`, `agent`, `tool_execution`, `manual_import_package` |
| `ai` | MOD-17 | `proposal`, `prompt_template_version`, `eval_set`, `eval_run` |
| `chg` | MOD-14 (change control, WF-13) | `change_request`, `impact_report` (RECORD), `change_request_item` |

## M.4 Physical model — representative DDL

The DDL below is a specification sketch. It extends S1 §6 (which already specifies the registry, design revision, lockfile A/B, design object, ports, NC declaration, operating context and parameter instance) with the tables needed by the product-development domains. It is not an implemented migration.

```sql
-- ===== Registry (S1 §6.2, retained) =====
CREATE TABLE platform.entity_kind (
  kind             text PRIMARY KEY,
  owner_wp         text NOT NULL,                       -- WP2|WP3|WP4A|WP5|BOM|SCH|FW|PCB|SIM|VV|COMP|REQ
  revision_scoped  boolean NOT NULL,
  mutability_class text NOT NULL CHECK (mutability_class IN ('CONTENT','RECORD')),
  subtype_table    regclass NOT NULL,
  UNIQUE (kind, revision_scoped, mutability_class));

CREATE TABLE platform.entity (
  id uuid PRIMARY KEY,
  kind text NOT NULL, revision_scoped boolean NOT NULL, mutability_class text NOT NULL,
  design_revision_id uuid REFERENCES wp2.design_revision(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (kind, revision_scoped, mutability_class)
      REFERENCES platform.entity_kind(kind, revision_scoped, mutability_class),
  CHECK (revision_scoped = (design_revision_id IS NOT NULL)),
  UNIQUE (id, kind), UNIQUE (id, design_revision_id), UNIQUE (id, kind, design_revision_id));

-- ===== Lockfile sections C, D, E (extends S1 §6.4) =====
CREATE TABLE wp2.lockfile_method_pin (
  design_revision_id uuid NOT NULL REFERENCES wp2.design_revision(id),
  method_resolution_id uuid NOT NULL,
  method_resolution_kind text NOT NULL DEFAULT 'METHOD_RESOLUTION' CHECK (method_resolution_kind = 'METHOD_RESOLUTION'),
  method_version_id uuid NOT NULL REFERENCES wp5.method_version(id),
  package_version_id uuid NOT NULL,
  method_hash char(64) NOT NULL,
  resolution_mode text NOT NULL CHECK (resolution_mode IN ('FIXED_BY_TOPOLOGY','AUTO_SINGLE_CANDIDATE','ENGINEER_SELECTED')),
  PRIMARY KEY (design_revision_id, method_resolution_id),
  FOREIGN KEY (method_resolution_id, method_resolution_kind, design_revision_id)
      REFERENCES platform.entity(id, kind, design_revision_id),
  FOREIGN KEY (design_revision_id, package_version_id)
      REFERENCES wp2.lockfile_package_pin(design_revision_id, package_version_id));

CREATE TABLE wp2.lockfile_component_pin (
  design_revision_id uuid NOT NULL REFERENCES wp2.design_revision(id),
  component_revision_id uuid NOT NULL REFERENCES comp.component_revision(id),
  datasheet_sha256 char(64) NOT NULL,
  PRIMARY KEY (design_revision_id, component_revision_id));

CREATE TABLE wp2.lockfile_runtime_pin (            -- section E; required only when OD-06 is approved
  design_revision_id uuid PRIMARY KEY REFERENCES wp2.design_revision(id),
  evaluator_version text NOT NULL, unit_library_version text NOT NULL,
  instantiation_engine_version text NOT NULL, planner_version text NOT NULL,
  numeric_stack jsonb NOT NULL);                    -- {"numpy":"2.x","scipy":"1.x","blas":"openblas-0.3.x"}

-- ===== Calculation run (RECORD) =====
CREATE TABLE wp5.calculation_run (
  id uuid PRIMARY KEY,
  kind text NOT NULL DEFAULT 'CALCULATION_RUN' CHECK (kind = 'CALCULATION_RUN'),
  design_revision_id uuid NOT NULL,
  plan_hash char(64) NOT NULL,                      -- snapshot + bindings + envelope
  input_snapshot_hash char(64) NOT NULL,
  lockfile_hash char(64) NOT NULL,
  runtime_manifest jsonb NOT NULL,                  -- versions, platform, worker image digest
  idempotency_key text NOT NULL,
  status text NOT NULL CHECK (status IN ('QUEUED','RUNNING','COMPLETED','COMPLETED_WITH_FINDINGS','FAILED','CANCELLED')),
  outputs_artifact_id uuid REFERENCES wp2.artifact(id),   -- Parquet
  output_hash char(64),
  started_at timestamptz, completed_at timestamptz,
  replay_of uuid REFERENCES wp5.calculation_run(id),
  FOREIGN KEY (id, kind, design_revision_id) REFERENCES platform.entity(id, kind, design_revision_id),
  UNIQUE (design_revision_id, idempotency_key),
  CHECK (status NOT IN ('COMPLETED','COMPLETED_WITH_FINDINGS') OR (output_hash IS NOT NULL AND completed_at IS NOT NULL)));

CREATE TABLE wp5.constraint_result (
  id uuid PRIMARY KEY,
  kind text NOT NULL DEFAULT 'CONSTRAINT_RESULT' CHECK (kind = 'CONSTRAINT_RESULT'),
  design_revision_id uuid NOT NULL,
  constraint_instance_id uuid NOT NULL,
  ci_kind text NOT NULL DEFAULT 'CONSTRAINT_INSTANCE' CHECK (ci_kind = 'CONSTRAINT_INSTANCE'),
  context_id uuid, context_kind text CHECK (context_kind = 'OPERATING_CONTEXT'),
  run_id uuid NOT NULL, run_kind text NOT NULL DEFAULT 'CALCULATION_RUN' CHECK (run_kind = 'CALCULATION_RUN'),
  result text NOT NULL CHECK (result IN ('PASS','FAIL','UNKNOWN','ERROR','NOT_APPLICABLE')),
  margin numeric, margin_unit text, governing_context_id uuid,
  explanation jsonb NOT NULL,                        -- operands, units, values (bounded, schema-validated)
  FOREIGN KEY (id, kind, design_revision_id) REFERENCES platform.entity(id, kind, design_revision_id),
  FOREIGN KEY (constraint_instance_id, ci_kind, design_revision_id) REFERENCES platform.entity(id, kind, design_revision_id),
  FOREIGN KEY (context_id, context_kind, design_revision_id) REFERENCES platform.entity(id, kind, design_revision_id),
  FOREIGN KEY (run_id, run_kind, design_revision_id) REFERENCES platform.entity(id, kind, design_revision_id),
  CHECK ((context_id IS NULL) = (context_kind IS NULL)),
  CHECK (result IN ('PASS','FAIL') OR margin IS NULL));
CREATE INDEX ix_cr_open ON wp5.constraint_result (design_revision_id, constraint_instance_id)
  WHERE result IN ('FAIL','UNKNOWN','ERROR');

-- ===== BOM line (CONTENT) =====
CREATE TABLE bom.bom_line (
  id uuid PRIMARY KEY,
  kind text NOT NULL DEFAULT 'BOM_LINE' CHECK (kind = 'BOM_LINE'),
  design_revision_id uuid NOT NULL,
  bom_item_id uuid NOT NULL,
  component_revision_id uuid NOT NULL REFERENCES comp.component_revision(id),
  quantity numeric(18,6) NOT NULL CHECK (quantity > 0),
  quantity_unit text NOT NULL CHECK (quantity_unit IN ('EA','m','kg','L')),
  quantity_rule text NOT NULL CHECK (quantity_rule IN ('FIXED','PER_REFDES','PER_PARALLEL_COUNT','FORMULA_REF')),
  source text NOT NULL CHECK (source IN ('ASSIGNMENT','SCHEMATIC','MANUAL')),
  assignment_id uuid, assignment_kind text CHECK (assignment_kind = 'COMPONENT_ASSIGNMENT'),
  FOREIGN KEY (id, kind, design_revision_id) REFERENCES platform.entity(id, kind, design_revision_id),
  FOREIGN KEY (bom_item_id, design_revision_id) REFERENCES bom.bom_item(id, design_revision_id),
  FOREIGN KEY (assignment_id, assignment_kind, design_revision_id) REFERENCES platform.entity(id, kind, design_revision_id),
  CHECK ((source = 'ASSIGNMENT') = (assignment_id IS NOT NULL)));

-- ===== Schematic pin membership (CONTENT; mirror of T-1) =====
CREATE TABLE sch.net_member (
  design_revision_id uuid NOT NULL,
  net_id uuid NOT NULL,
  symbol_instance_id uuid NOT NULL,
  pin_number text NOT NULL,
  PRIMARY KEY (symbol_instance_id, pin_number),
  FOREIGN KEY (net_id, design_revision_id) REFERENCES sch.net(id, design_revision_id),
  FOREIGN KEY (symbol_instance_id, pin_number) REFERENCES sch.pin_instance(symbol_instance_id, pin_number));

-- ===== MCU pin allocation (CONTENT) =====
CREATE TABLE fw.pin_allocation (
  id uuid PRIMARY KEY,
  kind text NOT NULL DEFAULT 'PIN_ALLOCATION' CHECK (kind = 'PIN_ALLOCATION'),
  design_revision_id uuid NOT NULL,
  mcu_silicon_revision_id uuid NOT NULL REFERENCES fw.mcu_silicon_revision(id),
  package_pin_id uuid NOT NULL REFERENCES fw.mcu_package_pin(id),
  pin_function_id uuid NOT NULL REFERENCES fw.mcu_pin_function(id),
  signal_name text NOT NULL,                                  -- e.g. PWM_A_HI
  symbol_instance_id uuid, sym_kind text CHECK (sym_kind = 'SYMBOL_INSTANCE'),
  FOREIGN KEY (id, kind, design_revision_id) REFERENCES platform.entity(id, kind, design_revision_id),
  FOREIGN KEY (symbol_instance_id, sym_kind, design_revision_id) REFERENCES platform.entity(id, kind, design_revision_id),
  FOREIGN KEY (pin_function_id, package_pin_id) REFERENCES fw.mcu_pin_function(id, package_pin_id),  -- function belongs to pin
  UNIQUE (design_revision_id, package_pin_id),                -- one function per pin
  UNIQUE (design_revision_id, signal_name));

-- ===== Evidence (RECORD) and artefacts =====
CREATE TABLE wp2.artifact (
  id uuid PRIMARY KEY,
  sha256 char(64) NOT NULL, size_bytes bigint NOT NULL CHECK (size_bytes >= 0),
  media_type text NOT NULL, storage_uri text NOT NULL,
  classification text NOT NULL CHECK (classification IN ('PUBLIC','INTERNAL','CONFIDENTIAL','CUSTOMER_IP','SECRET_REF')),
  retention_class text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (sha256));                                            -- content-addressed

CREATE TABLE wp2.evidence (
  id uuid PRIMARY KEY,
  kind text NOT NULL DEFAULT 'EVIDENCE_REFERENCE' CHECK (kind = 'EVIDENCE_REFERENCE'),
  design_revision_id uuid NOT NULL,
  evidence_type text NOT NULL,                                 -- CALCULATION|SIMULATION|BUILD|ANALYSIS|TEST|REVIEW|MANUAL_IMPORT
  fidelity text NOT NULL CHECK (fidelity IN ('L0','L1','L2','L3','L4','L5','L6')),
  status text NOT NULL CHECK (status IN ('REVIEW_REQUIRED','ACCEPTED','REJECTED','STALE','IMPORTED_MANUAL')),
  producer_id uuid NOT NULL, producer_kind text NOT NULL,
  artifact_id uuid REFERENCES wp2.artifact(id),
  FOREIGN KEY (id, kind, design_revision_id) REFERENCES platform.entity(id, kind, design_revision_id),
  FOREIGN KEY (producer_id, producer_kind, design_revision_id) REFERENCES platform.entity(id, kind, design_revision_id));
-- status STALE is recorded as a new evidence_status_event row, never by UPDATE (RECORD kind);
-- the current status is the latest event (view wp2.evidence_current).

-- ===== Outbox / inbox / audit =====
CREATE TABLE platform.outbox_event (
  id uuid PRIMARY KEY, event_type text NOT NULL, schema_version int NOT NULL,
  aggregate_kind text NOT NULL, aggregate_id uuid NOT NULL,
  payload jsonb NOT NULL, correlation_id uuid NOT NULL, causation_id uuid,
  occurred_at timestamptz NOT NULL DEFAULT now(), published_at timestamptz);
CREATE INDEX ix_outbox_unpublished ON platform.outbox_event (occurred_at) WHERE published_at IS NULL;

CREATE TABLE platform.inbox (
  consumer text NOT NULL, event_id uuid NOT NULL, processed_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer, event_id));

CREATE TABLE platform.audit_event (
  id bigserial PRIMARY KEY, occurred_at timestamptz NOT NULL DEFAULT now(),
  actor_id uuid NOT NULL, actor_kind text NOT NULL, action text NOT NULL,
  object_kind text NOT NULL, object_id uuid NOT NULL,           -- unvalidated by design (CP §5.5 note 3)
  before_hash char(64), after_hash char(64), correlation_id uuid NOT NULL,
  prev_hash char(64), row_hash char(64) NOT NULL);              -- hash chain for tamper evidence
REVOKE UPDATE, DELETE ON platform.audit_event FROM PUBLIC;
```

**Mutability trigger (TR-3, S1 §6.3).** One `BEFORE INSERT OR UPDATE OR DELETE` row trigger function is attached to every revision-scoped table. It reads `wp2.design_revision.state` with FOR SHARE and applies the matrix:

| State | CONTENT | RECORD insert | RECORD update or delete |
|---|---|---|---|
| DRAFT | allowed | allowed | rejected |
| IN_REVIEW | rejected | allowed | rejected |
| FROZEN | rejected | allowed | rejected |
| SUPERSEDED | rejected | allowed | rejected |
| REJECTED | rejected | rejected | rejected |

## M.5 Indexing

| Index | Serves |
|---|---|
| `design_object (design_revision_id, path)` unique + `text_pattern_ops` | Path resolution, subtree queries |
| `net_membership (net_instance_id)` | Netlist export, connectivity checks |
| `parameter_instance (design_revision_id, definition_version_id)`; `(bindable_id)` | Cross-object views; object detail |
| `constraint_result` partial on FAIL/UNKNOWN/ERROR | Feasibility dashboards |
| `trace_link (source_id)`, `(target_id)` | Impact closure (WITH RECURSIVE) |
| `outbox_event` partial unpublished | Relay polling |
| `bom_line_refdes (refdes)`, `sch.symbol_instance (electrical_design_id, refdes)` | Cross-probing |
| `spec_fact (component_revision_id, property_key)` | Screening queries |
| `job (status, lease_until)` partial on QUEUED/RUNNING | Worker claim |

Impact traversal uses `WITH RECURSIVE` over `trace_link`. At the expected scale (10⁴–10⁶ edges per design) this is adequate without a graph database (REV §8).

## M.6 Revision and history model

* **Design data (model A).** `create_draft(parent)` copies all CONTENT rows with new UUIDs and identical paths (S1 §6.3 copy algorithm). Diffs between revisions join on canonical path or key, never on UUID (ID-7).
* **Knowledge (model B).** Package versions are immutable and are referenced by lockfile pins.
* **History of mutable draft rows.** A row in DRAFT can be edited, and each edit writes an `audit_event` with before and after hashes. A frozen revision is the durable history point. Fine-grained draft history is available from the audit trail but is not a versioned table (REV §8.2 simplification).
* **Records.** Runs, results, evidence events, release records and approvals are append-only. A "change" is a new row that supersedes the old one by reference.

## M.7 JSON usage policy

JSONB is permitted only when the payload is all of the following: bounded in size, read as a whole, validated against a stored JSON Schema ID, and not used for joins, uniqueness or hot filters (WP4A §16.2). Permitted uses include parsed ASTs (with the source text kept), gate vectors, conduction paths, run manifests, explanation traces, tool-native metadata and MCU peripheral capability blobs. Prohibited uses include parameter values (typed columns are used), relationships, status fields and anything needing a foreign key.

## M.8 Artefact storage

* Content addressed by SHA-256 (`wp2.artifact.sha256` unique).
* Versioned bucket with object lock for retention.
* Server-side encryption.
* Access only through pre-signed URLs issued after authorisation checks.

Uploads are scanned and size-limited, and parsers run in sandboxes (Q.5). Open formats are kept beside native ones: Parquet and HDF5 for data, PDF/A for reports, CSV for tables (REV §8.4).

## M.9 Database migration strategy

* Ordered, immutable migration scripts (Alembic, PROPOSED in v2.3 §14.11), forward-only in production. A downgrade is replaced by a forward fix, and every migration declares its compatibility class.
* CI runs a clean install, an upgrade from the previous supported release with representative data, constraint-rejection tests and RLS tests (v2.3 §14.9).
* **Expand–contract** for breaking changes: (1) add the new column or table, (2) dual-write in code, (3) backfill, (4) switch reads, (5) drop old in a later release.

**Example migration (illustrative).**

```python
"""0012_add_mutability_class

Revision ID: 0012
Revises: 0011
Compatibility: EXPAND (no reader impact)
"""
from alembic import op
import sqlalchemy as sa

def upgrade():
    op.add_column("entity_kind", sa.Column("mutability_class", sa.Text(), nullable=True), schema="platform")
    op.execute("""UPDATE platform.entity_kind SET mutability_class =
                  CASE WHEN kind IN ('CONSTRAINT_RESULT','CALCULATION_RUN','EVIDENCE_REFERENCE',
                                     'FREEZE_EVALUATION','ASSESSMENT_RECORD','PARAMETER_PROPOSAL',
                                     'RELEASE_RECORD') THEN 'RECORD' ELSE 'CONTENT' END""")
    op.alter_column("entity_kind", "mutability_class", nullable=False, schema="platform")
    op.create_check_constraint("ck_mutability_class", "entity_kind",
                               "mutability_class IN ('CONTENT','RECORD')", schema="platform")

def downgrade():
    raise RuntimeError("forward-only: create a forward-fix migration instead")
```

## M.10 Transaction boundaries

| Use case | Transaction content | Isolation |
|---|---|---|
| Set parameter | Instance row + registry row (if new) + duplicate-quantity check (advisory lock) + stale marking + audit + outbox | READ COMMITTED + advisory lock |
| Instantiate stage | All objects, ports, nets, memberships, registry rows, findings, lockfile B pin, audit, outbox (COPY for bulk) | READ COMMITTED; revision row FOR UPDATE |
| Copy revision | Entire copy with id map and verification | SERIALIZABLE |
| Request freeze | Lock revision FOR UPDATE; evaluate P1–P9; write freeze evaluation; state change; hashes; audit; outbox | SERIALIZABLE |
| Record run outputs | Run row update to COMPLETED (once), outputs artefact ref, constraint results, derived values (DRAFT only), outbox | READ COMMITTED; idempotency key unique |
| Release | Release record + approval references + audit + outbox | READ COMMITTED |

## M.11 Concurrency and locking

* **Optimistic concurrency.** Every mutable aggregate carries a revision token. Writes use `If-Match` or `expected_revision`, and a mismatch returns 409 `REVISION_CONFLICT` (v2.3 §13.4).
* **Freeze vs writes.** The mutability trigger takes FOR SHARE on the design revision row and a freeze takes FOR UPDATE, so a write cannot race a freeze.
* **One draft per variant.** Enforced by a partial unique index (WP13 rule). Branching stays off until a decision enables it.
* **Workers.** Jobs are claimed with `SELECT … FOR UPDATE SKIP LOCKED`, leases and heartbeats. Lease expiry returns the job to READY. Idempotent result publication is guarded by a unique (job, attempt) constraint.

## M.12 Data retention and audit

* Audit events are append-only and hash-chained (`prev_hash`, `row_hash`). The chain is verified nightly.
* Engineering records follow retention class (product life plus liability period, OI-012).
* Hard deletion of requirements, decisions, runs, evidence and audit for released baselines is prohibited (v2.3 §13.3.2). Archival and retention policies apply.
* Customer IP is segregated by project; promoting knowledge out of a project requires a review that strips project data (REV §8.4).

![D24 — Database architecture and persistence: one role per module, registry and audit in `platform`, artefacts in the object store with hashes.](../img/D24_db_arch.png){width=17.0cm}
