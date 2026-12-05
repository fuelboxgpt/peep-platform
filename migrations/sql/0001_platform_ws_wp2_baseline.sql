-- 0001 — S1 database baseline: platform, ws and wp2 core (task CL-11a)
-- Compatibility: INITIAL (empty database). Forward-only (Rev 3.0 M.9).
-- Sources: S1 Rev 0.2 §6.2–6.4, §4.6, §4.9; Rev 3.1 Part V.3 (tenancy); DCP-001 GA-01…GA-05;
--          RC-058 (NULLIF policy), RC-059 (tenant-scoped typed references); Rev 3.0 M.4, M.11, M.12.
-- Trigger errors raise SQLSTATE P0001 with the message '<ERROR_CODE>: …' (NEW, CL-11a N-15).
-- Requirement IDs R-nn refer to tasks/CL-11a/TASK_PACKET.md.

-- ======================================================================= roles (cluster-wide)
DO $$
DECLARE r text;
BEGIN
  FOREACH r IN ARRAY ARRAY['peep_owner','peep_wp2','peep_wp3','peep_wp4a','peep_wp5','peep_wp6','peep_wp10',
                           'peep_ws','peep_identity','peep_ai','peep_release','peep_app'] LOOP
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
      EXECUTE format('CREATE ROLE %I NOLOGIN', r);
    END IF;
  END LOOP;
  -- integrity role: owns the integrity trigger functions and reads across tenants (PR-CL-11a-006)
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'peep_integrity') THEN
    CREATE ROLE peep_integrity NOLOGIN BYPASSRLS;
  END IF;
END $$;
-- Roles that already exist in the cluster must not carry privileges that weaken RLS (PR-CL-11a-019).
DO $$
DECLARE bad text;
BEGIN
  SELECT string_agg(rolname, ', ') INTO bad FROM pg_roles
   WHERE rolname LIKE 'peep\_%' AND (rolsuper OR rolcreaterole OR rolcreatedb
         OR (rolbypassrls AND rolname <> 'peep_integrity') OR (rolname = 'peep_integrity' AND rolcanlogin));
  IF bad IS NOT NULL THEN
    RAISE EXCEPTION 'MIGRATION_ROLE_UNSAFE: roles % have SUPERUSER, CREATEROLE, CREATEDB, BYPASSRLS or LOGIN where not allowed', bad;
  END IF;
END $$;
-- The application connects as peep_app (LOGIN is set by deployment) and must switch to a module role per call
-- (SET LOCAL ROLE). INHERIT FALSE: peep_app holds none of the module roles' privileges itself, so skipping SET ROLE
-- gives no access (R-08, PR-CL-11a-001). Re-granting updates the option of an existing membership.
GRANT peep_wp2, peep_wp3, peep_wp4a, peep_wp5, peep_wp6, peep_wp10, peep_ws, peep_identity, peep_ai TO peep_app
  WITH INHERIT FALSE, SET TRUE;
DO $$ BEGIN EXECUTE format('GRANT CREATE ON DATABASE %I TO peep_owner', current_database()); END $$;
GRANT peep_integrity TO peep_owner WITH INHERIT FALSE, SET TRUE;   -- lets the owner assign function ownership

SET ROLE peep_owner;

CREATE SCHEMA platform;
CREATE SCHEMA ws;
CREATE SCHEMA wp2;

-- ======================================================================= shared helper
-- Current tenant from the session; NULL when unset or reset (RC-058). Fails closed.
CREATE FUNCTION platform.current_tenant() RETURNS uuid
  LANGUAGE sql STABLE AS $$ SELECT NULLIF(current_setting('peep.tenant_id', true), '')::uuid $$;

CREATE FUNCTION platform.raise_code(code text, msg text) RETURNS void
  LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = code || ': ' || msg; END $$;

-- ======================================================================= tenancy (V.3)
CREATE TABLE platform.tenant (
  tenant_id     uuid PRIMARY KEY,
  name          text NOT NULL,
  data_location text NOT NULL DEFAULT 'UNSPECIFIED'          -- V.9, DR-044
);

CREATE TABLE platform.organisation (
  tenant_id       uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  organisation_id uuid PRIMARY KEY,
  name            text NOT NULL,
  UNIQUE (tenant_id, organisation_id),                         -- R-02
  UNIQUE (tenant_id, name)
);

CREATE TABLE platform.user_account (                           -- global identity (V.4)
  user_id      uuid PRIMARY KEY,
  display_name text NOT NULL,
  auth_mode    text NOT NULL CHECK (auth_mode IN ('LOCAL_SINGLE_USER','OIDC')),
  oidc_issuer  text,
  oidc_subject text,
  -- each column on its own: a conjunction would let one of the pair through (CX-CL-11a-D-001 sweep)
  CHECK ((auth_mode = 'OIDC') = (oidc_issuer IS NOT NULL)),
  CHECK ((auth_mode = 'OIDC') = (oidc_subject IS NOT NULL)),
  UNIQUE (oidc_issuer, oidc_subject)
);

CREATE TABLE platform.membership (
  tenant_id       uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  user_id         uuid NOT NULL REFERENCES platform.user_account(user_id),
  organisation_id uuid,
  roles           text[] NOT NULL,
  PRIMARY KEY (tenant_id, user_id),
  FOREIGN KEY (tenant_id, organisation_id)                     -- R-03
      REFERENCES platform.organisation(tenant_id, organisation_id)
);

-- ======================================================================= workspace (Rev 3.0 M.3, MOD-02)
CREATE TABLE ws.project (
  tenant_id       uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  project_id      uuid PRIMARY KEY,
  organisation_id uuid NOT NULL,
  project_code    text NOT NULL,
  name            text NOT NULL,
  UNIQUE (tenant_id, project_id),
  UNIQUE (tenant_id, project_code),
  FOREIGN KEY (tenant_id, organisation_id) REFERENCES platform.organisation(tenant_id, organisation_id)
);

CREATE TABLE ws.product (
  tenant_id    uuid NOT NULL,
  product_id   uuid PRIMARY KEY,
  project_id   uuid NOT NULL,
  product_code text NOT NULL,
  name         text NOT NULL,
  UNIQUE (tenant_id, product_id),
  UNIQUE (tenant_id, project_id, product_code),
  FOREIGN KEY (tenant_id, project_id) REFERENCES ws.project(tenant_id, project_id)
);

CREATE TABLE ws.product_variant (
  tenant_id    uuid NOT NULL,
  variant_id   uuid PRIMARY KEY,
  product_id   uuid NOT NULL,
  variant_code text NOT NULL,
  UNIQUE (tenant_id, variant_id),
  UNIQUE (tenant_id, product_id, variant_code),
  FOREIGN KEY (tenant_id, product_id) REFERENCES ws.product(tenant_id, product_id)
);

-- ======================================================================= knowledge packages (MOD-04 data in wp2, S1 §6.4)
CREATE TABLE wp2.package_version (
  id                    uuid PRIMARY KEY,
  scope                 text NOT NULL CHECK (scope IN ('SYSTEM','TENANT')),
  tenant_id             uuid REFERENCES platform.tenant(tenant_id),
  package_id            text NOT NULL CHECK (package_id ~ '^[a-z][a-z0-9_]*(\.[a-z0-9_*]+)*$'),
  version               text NOT NULL CHECK (version ~ '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$'),
  package_type          text NOT NULL CHECK (package_type IN
                          ('VOCABULARY','PARAMETER','TOPOLOGY','METHOD','RULE','COMPONENT','BLOCK')),
  declared_change_class text NOT NULL CHECK (declared_change_class IN ('PATCH','MINOR','MAJOR')),
  content               jsonb NOT NULL,
  content_hash          char(64) NOT NULL CHECK (content_hash ~ '^[0-9a-f]{64}$'),
  structure_hash        char(64) CHECK (structure_hash ~ '^[0-9a-f]{64}$'),
  status                text NOT NULL DEFAULT 'PUBLISHED' CHECK (status IN ('PUBLISHED')),
  published_at          timestamptz NOT NULL DEFAULT now(),
  published_by          uuid NOT NULL,
  CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL)),            -- R-01
  CHECK ((package_type = 'TOPOLOGY') = (structure_hash IS NOT NULL)),
  UNIQUE NULLS NOT DISTINCT (tenant_id, package_id, version)
);

CREATE TABLE wp2.package_dependency (
  package_version_id          uuid NOT NULL REFERENCES wp2.package_version(id),
  resolved_package_version_id uuid NOT NULL REFERENCES wp2.package_version(id),
  tenant_id                   uuid REFERENCES platform.tenant(tenant_id),   -- the depender's tenant (NULL = SYSTEM)
  PRIMARY KEY (package_version_id, resolved_package_version_id),
  CHECK (package_version_id <> resolved_package_version_id)
);

-- ======================================================================= design revision (S1 §6.4, DR-017)
CREATE TABLE wp2.design_revision (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  variant_id         uuid NOT NULL,
  parent_revision_id uuid,
  state              text NOT NULL DEFAULT 'DRAFT'
                       CHECK (state IN ('DRAFT','IN_REVIEW','FROZEN','SUPERSEDED','REJECTED')),
  freeze_class       text CHECK (freeze_class IN ('WORKING','RELEASE')),
  frozen_at          timestamptz,
  rejected_at        timestamptz,
  superseded_by      uuid,
  lockfile_hash      char(64) CHECK (lockfile_hash ~ '^[0-9a-f]{64}$'),
  content_hash       char(64) CHECK (content_hash ~ '^[0-9a-f]{64}$'),
  created_at         timestamptz NOT NULL DEFAULT now(),
  created_by         uuid NOT NULL,
  UNIQUE (tenant_id, id),                                       -- R-04 revision key
  FOREIGN KEY (tenant_id, variant_id) REFERENCES ws.product_variant(tenant_id, variant_id),
  FOREIGN KEY (tenant_id, parent_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, superseded_by) REFERENCES wp2.design_revision(tenant_id, id),
  CHECK (parent_revision_id IS DISTINCT FROM id),
  -- R-13 (S1 §6.4, with the CP §3.7 relaxation)
  CHECK ((state IN ('FROZEN','SUPERSEDED')) = (frozen_at IS NOT NULL)),
  CHECK ((freeze_class IS NOT NULL) = (state IN ('FROZEN','SUPERSEDED'))),
  CHECK ((state IN ('FROZEN','SUPERSEDED')) = (lockfile_hash IS NOT NULL)),   -- one CHECK per column (CX-CL-11a-D-001)
  CHECK ((state IN ('FROZEN','SUPERSEDED')) = (content_hash IS NOT NULL)),
  CHECK ((state = 'SUPERSEDED') = (superseded_by IS NOT NULL)),
  CHECK ((state = 'REJECTED') = (rejected_at IS NOT NULL))
);
CREATE UNIQUE INDEX ux_one_draft_per_variant ON wp2.design_revision (tenant_id, variant_id)
  WHERE state = 'DRAFT';                                         -- R-14

-- ======================================================================= registry (S1 §6.2, V.3 rule 5)
CREATE TABLE platform.entity_kind (
  kind             text PRIMARY KEY,
  owner_wp         text NOT NULL CHECK (owner_wp IN ('WP2','WP3','WP4A','WP5','WP6','WP10')),
  revision_scoped  boolean NOT NULL,
  mutability_class text NOT NULL CHECK (mutability_class IN ('CONTENT','RECORD')),
  subtype_table    regclass NOT NULL,
  UNIQUE (kind, revision_scoped, mutability_class)
);

CREATE TABLE platform.entity (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  kind               text NOT NULL,
  revision_scoped    boolean NOT NULL,
  mutability_class   text NOT NULL,
  design_revision_id uuid,
  created_at         timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (kind, revision_scoped, mutability_class)
      REFERENCES platform.entity_kind(kind, revision_scoped, mutability_class),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id) REFERENCES platform.tenant(tenant_id),
  CHECK (revision_scoped = (design_revision_id IS NOT NULL)),   -- R-07
  UNIQUE (id, kind),
  UNIQUE (id, design_revision_id),
  UNIQUE (id, kind, design_revision_id),                        -- DR-010 triple key
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, id, kind, design_revision_id)              -- R-04 target of typed references
);

-- ======================================================================= lockfile (S1 §4.6, §6.4)
CREATE TABLE wp2.lockfile (                                      -- header; CONTENT, one per revision
  tenant_id          uuid NOT NULL,
  design_revision_id uuid PRIMARY KEY,
  lockfile_schema    text NOT NULL DEFAULT 'peep-lockfile/0.1',
  generated_at       timestamptz NOT NULL DEFAULT now(),
  generator_version  text NOT NULL,
  lockfile_hash      char(64) NOT NULL CHECK (lockfile_hash ~ '^[0-9a-f]{64}$'),
  UNIQUE (tenant_id, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id)
);

CREATE TABLE wp2.lockfile_package_pin (                          -- section A; CONTENT (R-16)
  tenant_id          uuid NOT NULL,
  design_revision_id uuid NOT NULL,
  package_version_id uuid NOT NULL REFERENCES wp2.package_version(id),   -- V.3 rule 6
  content_hash       char(64) NOT NULL CHECK (content_hash ~ '^[0-9a-f]{64}$'),
  PRIMARY KEY (design_revision_id, package_version_id),
  UNIQUE (tenant_id, design_revision_id, package_version_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id)
);

-- ======================================================================= freeze evaluation (S1 §4.9; RECORD)
CREATE TABLE wp2.freeze_evaluation (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  kind               text NOT NULL DEFAULT 'FREEZE_EVALUATION' CHECK (kind = 'FREEZE_EVALUATION'),
  design_revision_id uuid NOT NULL,
  freeze_class       text NOT NULL CHECK (freeze_class IN ('WORKING','RELEASE')),
  passed             boolean NOT NULL,
  evaluated_at       timestamptz NOT NULL DEFAULT now(),
  actor_id           uuid NOT NULL,
  UNIQUE (tenant_id, id, design_revision_id),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id)
);

CREATE TABLE wp2.freeze_check (                                  -- registry-less RECORD rows
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  freeze_evaluation_id uuid NOT NULL,
  precondition         text NOT NULL CHECK (precondition ~ '^P[1-9]$'),
  passed               boolean NOT NULL,
  blocking             boolean NOT NULL DEFAULT true,           -- P6 is reported, not blocking (S1 §4.9)
  findings             jsonb NOT NULL DEFAULT '[]',
  PRIMARY KEY (freeze_evaluation_id, precondition),
  UNIQUE (tenant_id, freeze_evaluation_id, precondition),        -- R-02
  FOREIGN KEY (tenant_id, freeze_evaluation_id, design_revision_id)
      REFERENCES wp2.freeze_evaluation(tenant_id, id, design_revision_id)
);

INSERT INTO platform.entity_kind VALUES
  ('FREEZE_EVALUATION', 'WP2', true, 'RECORD', 'wp2.freeze_evaluation');

-- ======================================================================= audit, outbox, inbox (M.4)
CREATE TABLE platform.audit_event (
  id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,   -- callers cannot choose ids (PR-CL-11a-005)
  chain_seq      bigint NOT NULL,                                   -- position in the tenant's chain, set by the trigger
  tenant_id      uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  occurred_at    timestamptz NOT NULL DEFAULT now(),
  actor_id       uuid NOT NULL,
  actor_kind     text NOT NULL CHECK (actor_kind IN ('USER','SERVICE','AI')),
  action         text NOT NULL,
  object_kind    text NOT NULL,
  object_id      uuid NOT NULL,                                -- unvalidated by design (CP §5.5 note 3)
  before_hash    char(64),
  after_hash     char(64),
  correlation_id uuid NOT NULL,
  prev_hash      char(64),
  row_hash       char(64) NOT NULL,
  UNIQUE (tenant_id, id),                                       -- R-02
  UNIQUE (tenant_id, chain_seq)
);

-- Per-tenant chain head. Its row lock serialises audit writers of one tenant in every isolation level; under
-- REPEATABLE READ or SERIALIZABLE a concurrent writer gets a serialization failure instead of forking (PR-CL-11a-004).
CREATE TABLE platform.audit_chain_head (
  tenant_id uuid PRIMARY KEY REFERENCES platform.tenant(tenant_id),
  last_seq  bigint NOT NULL,
  last_hash char(64) NOT NULL
);

CREATE TABLE platform.outbox_event (
  tenant_id      uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  id             uuid PRIMARY KEY,
  event_type     text NOT NULL,
  schema_version int NOT NULL CHECK (schema_version >= 1),
  aggregate_kind text NOT NULL,
  aggregate_id   uuid NOT NULL,
  payload        jsonb NOT NULL,
  actor_id       uuid NOT NULL,
  actor_kind     text NOT NULL CHECK (actor_kind IN ('USER','SERVICE')),   -- CX-CL-07-D-003
  correlation_id uuid NOT NULL,
  causation_id   uuid,
  occurred_at    timestamptz NOT NULL DEFAULT now(),
  published_at   timestamptz,
  UNIQUE (tenant_id, id)                                        -- R-02
);
CREATE INDEX ix_outbox_unpublished ON platform.outbox_event (occurred_at) WHERE published_at IS NULL;

CREATE TABLE platform.inbox (
  consumer     text NOT NULL,
  event_id     uuid NOT NULL,
  processed_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer, event_id)
);

-- ======================================================================= TR-6 tenant consistency (V.3 rule 5)
CREATE FUNCTION platform.tr6_tenant_consistency() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE rev_tenant uuid;
BEGIN
  IF NEW.design_revision_id IS NULL THEN RETURN NEW; END IF;
  SELECT tenant_id INTO rev_tenant FROM wp2.design_revision WHERE id = NEW.design_revision_id;
  IF rev_tenant IS DISTINCT FROM NEW.tenant_id THEN
    PERFORM platform.raise_code('TENANT_MISMATCH',
      format('row tenant %s differs from design revision tenant %s', NEW.tenant_id, rev_tenant));
  END IF;
  RETURN NEW;
END $$;

-- ======================================================================= knowledge references (V.3 rules 4 and 6)
-- A single-column FK to wp2.package_version is allowed only to a SYSTEM package or a package of the row's own
-- tenant; RI checks ignore RLS, so this trigger enforces it (PR-CL-11a-002, -003). TG_ARGV lists the columns to check.
CREATE FUNCTION platform.tr_knowledge_ref() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE col text; ref uuid; ref_tenant uuid; ref_found boolean;
BEGIN
  FOREACH col IN ARRAY TG_ARGV LOOP
    EXECUTE format('SELECT ($1).%I', col) INTO ref USING NEW;
    SELECT true, tenant_id INTO ref_found, ref_tenant FROM wp2.package_version WHERE id = ref;
    IF ref_found AND ref_tenant IS NOT NULL AND ref_tenant IS DISTINCT FROM NEW.tenant_id THEN
      PERFORM platform.raise_code('TENANT_MISMATCH', format('%s.%s references a package of another tenant', TG_TABLE_NAME, col));
    END IF;
  END LOOP;
  RETURN NEW;
END $$;

-- package_dependency: the row's tenant is the depender's tenant
CREATE FUNCTION wp2.tr_dependency_tenant() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
BEGIN
  SELECT tenant_id INTO NEW.tenant_id FROM wp2.package_version WHERE id = NEW.package_version_id;
  RETURN NEW;
END $$;

-- ======================================================================= TR-3 mutability matrix (S1 §6.3)
-- TG_ARGV[0] = 'CONTENT' | 'RECORD' for registry-less tables; on platform.entity the row's own
-- mutability_class is used. SECURITY DEFINER, owned by peep_integrity (BYPASSRLS): the state lookup does not
-- depend on the session tenant, and FOR SHARE (needs UPDATE privilege) works for every module role.
CREATE FUNCTION platform.tr3_mutability() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE
  cls   text;
  rev   uuid;
  st    text;
  r     record;
BEGIN
  r   := CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
  IF TG_NARGS > 0 THEN cls := TG_ARGV[0]; ELSE cls := r.mutability_class; END IF;
  rev := r.design_revision_id;
  IF TG_OP = 'UPDATE' AND NEW.design_revision_id IS DISTINCT FROM OLD.design_revision_id THEN
    PERFORM platform.raise_code('REVISION_NOT_EDITABLE', 'rows cannot move between revisions');
  END IF;
  IF cls = 'RECORD' AND TG_OP <> 'INSERT' THEN                  -- before the revision lookup (PR-CL-11a-018)
    PERFORM platform.raise_code('RECORD_IMMUTABLE', format('%s rows are records (%s)', TG_TABLE_NAME, TG_OP));
  END IF;
  IF rev IS NULL THEN RETURN r; END IF;                         -- not revision-scoped
  SELECT state INTO st FROM wp2.design_revision WHERE id = rev FOR SHARE;
  IF st IS NULL THEN
    PERFORM platform.raise_code('REVISION_NOT_FOUND', format('design revision %s does not exist', rev));
  END IF;

  IF cls = 'RECORD' THEN
    IF st = 'REJECTED' THEN
      PERFORM platform.raise_code('REVISION_NOT_EDITABLE', 'revision is REJECTED');
    END IF;
    RETURN r;
  END IF;

  -- CONTENT
  IF st = 'DRAFT' THEN RETURN r;
  ELSIF st IN ('FROZEN','SUPERSEDED') THEN
    PERFORM platform.raise_code('REVISION_FROZEN', format('revision %s is %s', rev, st));
  ELSE
    PERFORM platform.raise_code('REVISION_NOT_EDITABLE', format('revision %s is %s', rev, st));
  END IF;
  RETURN r;
END $$;

-- ======================================================================= TR-1 subtype exists (S1 §6.3)
CREATE FUNCTION platform.tr1_subtype_exists() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform AS $$
DECLARE tbl regclass; found_it boolean;
BEGIN
  -- owned by peep_integrity (BYPASSRLS): the check sees the row whatever tenant the session has at commit
  IF NOT EXISTS (SELECT 1 FROM platform.entity WHERE id = NEW.id) THEN RETURN NULL; END IF;  -- deleted since
  SELECT subtype_table INTO tbl FROM platform.entity_kind WHERE kind = NEW.kind;
  EXECUTE format('SELECT EXISTS (SELECT 1 FROM %s WHERE id = $1)', tbl) INTO found_it USING NEW.id;
  IF NOT found_it THEN
    PERFORM platform.raise_code('ENTITY_SUBTYPE_MISSING', format('%s %s has no row in %s', NEW.kind, NEW.id, tbl));
  END IF;
  RETURN NULL;
END $$;

-- ======================================================================= TR-2 delete registry row with its subtype row (S1 §6.3)
-- Runs as the deleting module role (invoker), so the registry DELETE policy (R-08) applies.
CREATE FUNCTION platform.tr2_delete_registry_row() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  DELETE FROM platform.entity WHERE id = OLD.id;
  IF EXISTS (SELECT 1 FROM platform.entity WHERE id = OLD.id) THEN
    PERFORM platform.raise_code('ENTITY_ORPHAN', format('registry row %s left without subtype row', OLD.id));
  END IF;
  RETURN NULL;
END $$;

-- ======================================================================= TR-4 lifecycle (S1 §6.3, DR-017)
CREATE FUNCTION wp2.tr4_lifecycle() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, wp2, platform AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    IF OLD.state <> 'DRAFT' THEN
      PERFORM platform.raise_code('ILLEGAL_TRANSITION', format('only a DRAFT revision may be deleted (state %s)', OLD.state));
    END IF;
    RETURN OLD;
  END IF;
  IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id OR NEW.variant_id IS DISTINCT FROM OLD.variant_id
     OR NEW.parent_revision_id IS DISTINCT FROM OLD.parent_revision_id
     OR NEW.created_at IS DISTINCT FROM OLD.created_at OR NEW.created_by IS DISTINCT FROM OLD.created_by THEN
    PERFORM platform.raise_code('FREEZE_FIELD_IMMUTABLE', 'identity fields of a design revision are write-once');
  END IF;
  IF (OLD.freeze_class IS NOT NULL AND NEW.freeze_class IS DISTINCT FROM OLD.freeze_class)
     OR (OLD.frozen_at IS NOT NULL AND NEW.frozen_at IS DISTINCT FROM OLD.frozen_at)
     OR (OLD.lockfile_hash IS NOT NULL AND NEW.lockfile_hash IS DISTINCT FROM OLD.lockfile_hash)
     OR (OLD.content_hash IS NOT NULL AND NEW.content_hash IS DISTINCT FROM OLD.content_hash) THEN
    PERFORM platform.raise_code('FREEZE_FIELD_IMMUTABLE', 'freeze_class, frozen_at, lockfile_hash and content_hash are write-once');
  END IF;
  IF NEW.state IS DISTINCT FROM OLD.state AND NOT (
       (OLD.state = 'DRAFT'     AND NEW.state = 'IN_REVIEW') OR
       (OLD.state = 'IN_REVIEW' AND NEW.state IN ('DRAFT','FROZEN','REJECTED')) OR
       (OLD.state = 'FROZEN'    AND NEW.state = 'SUPERSEDED')) THEN
    PERFORM platform.raise_code('ILLEGAL_TRANSITION', format('%s → %s', OLD.state, NEW.state));
  END IF;
  IF NEW.state = OLD.state AND OLD.state IN ('FROZEN','SUPERSEDED') AND NEW IS DISTINCT FROM OLD THEN
    PERFORM platform.raise_code('REVISION_FROZEN', format('revision in state %s cannot change', OLD.state));
  END IF;
  IF NEW.state = OLD.state AND OLD.state = 'REJECTED' AND NEW IS DISTINCT FROM OLD THEN
    PERFORM platform.raise_code('REVISION_NOT_EDITABLE', 'a REJECTED revision cannot change');
  END IF;
  -- "A freeze stores a freeze evaluation" (S1 §4.9): freezing needs a passing evaluation of the same class
  -- for this revision (CX-CL-11a-D-002 sweep, N-29).
  IF NEW.state = 'FROZEN' AND OLD.state = 'IN_REVIEW' AND NEW.freeze_class IS NOT NULL AND NOT EXISTS (
       SELECT 1 FROM wp2.freeze_evaluation f
        WHERE f.design_revision_id = NEW.id AND f.freeze_class = NEW.freeze_class AND f.passed) THEN
    PERFORM platform.raise_code('FREEZE_POLICY_UNMET', format('no passing %s freeze evaluation stored', NEW.freeze_class));
  END IF;
  -- The stored lockfile header is authoritative; the hash written at freeze must equal it (PR-CL-11a-016, N-23).
  IF NEW.state = 'FROZEN' AND OLD.state = 'IN_REVIEW' AND NEW.lockfile_hash IS NOT NULL AND NOT EXISTS (
       SELECT 1 FROM wp2.lockfile l WHERE l.design_revision_id = NEW.id AND l.lockfile_hash = NEW.lockfile_hash) THEN
    PERFORM platform.raise_code('FREEZE_POLICY_UNMET', 'P1: lockfile header missing or its hash differs from lockfile_hash');
  END IF;
  RETURN NEW;
END $$;

-- ======================================================================= freeze evaluation completeness (R-17, CX-CL-11a-D-002)
-- Expected rows per class (S1 §4.9 table; S1 I-1 "P1…P5 (WORKING) or P1…P9"; GC-08 analogy):
--   WORKING: P1–P5 blocking, P6 reported non-blocking.  RELEASE: P1–P9, all blocking (NEW, N-29).
-- At commit, an evaluation must have exactly that set, the blocking flags must match, and `passed` must equal
-- "every blocking check passed".
CREATE FUNCTION wp2.expected_preconditions(p_class text) RETURNS TABLE (precondition text, blocking boolean)
  LANGUAGE sql IMMUTABLE AS $$
  SELECT 'P' || g, NOT (p_class = 'WORKING' AND g = 6)
    FROM generate_series(1, CASE WHEN p_class = 'WORKING' THEN 6 ELSE 9 END) AS g $$;

CREATE FUNCTION wp2.tr_freeze_evaluation_complete() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE missing text; extra text; wrong_flag text; all_blocking_passed boolean;
BEGIN
  SELECT string_agg(e.precondition, ',' ORDER BY e.precondition) INTO missing
    FROM wp2.expected_preconditions(NEW.freeze_class) e
   WHERE NOT EXISTS (SELECT 1 FROM wp2.freeze_check c WHERE c.freeze_evaluation_id = NEW.id
                        AND c.precondition = e.precondition);
  SELECT string_agg(c.precondition, ',' ORDER BY c.precondition) INTO extra
    FROM wp2.freeze_check c WHERE c.freeze_evaluation_id = NEW.id
     AND c.precondition NOT IN (SELECT precondition FROM wp2.expected_preconditions(NEW.freeze_class));
  SELECT string_agg(c.precondition, ',' ORDER BY c.precondition) INTO wrong_flag
    FROM wp2.freeze_check c JOIN wp2.expected_preconditions(NEW.freeze_class) e USING (precondition)
   WHERE c.freeze_evaluation_id = NEW.id AND c.blocking IS DISTINCT FROM e.blocking;
  IF missing IS NOT NULL OR extra IS NOT NULL OR wrong_flag IS NOT NULL THEN
    PERFORM platform.raise_code('FREEZE_EVALUATION_INCOMPLETE',
      format('%s evaluation %s: missing [%s], unexpected [%s], wrong blocking flag [%s]',
             NEW.freeze_class, NEW.id, coalesce(missing,''), coalesce(extra,''), coalesce(wrong_flag,'')));
  END IF;
  SELECT coalesce(bool_and(c.passed), true) INTO all_blocking_passed
    FROM wp2.freeze_check c WHERE c.freeze_evaluation_id = NEW.id AND c.blocking;
  IF NEW.passed IS DISTINCT FROM all_blocking_passed THEN
    PERFORM platform.raise_code('FREEZE_EVALUATION_INCOMPLETE',
      format('evaluation %s: passed=%s but blocking checks give %s', NEW.id, NEW.passed, all_blocking_passed));
  END IF;
  RETURN NULL;
END $$;

-- ======================================================================= package immutability (R-15)
CREATE FUNCTION wp2.tr_package_immutable() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  PERFORM platform.raise_code('PACKAGE_IMMUTABLE', format('%s rows cannot be changed or deleted', TG_TABLE_NAME));
  RETURN NULL;
END $$;

-- ======================================================================= audit append-only and hash chain (R-18)
-- Unambiguous hash input: a JSON array of the fields (PR-CL-11a-011). Timestamp in UTC with microseconds.
CREATE FUNCTION platform.audit_row_hash(e platform.audit_event) RETURNS char(64)
  LANGUAGE sql STABLE SET search_path = pg_catalog, platform AS $$
  SELECT encode(sha256(convert_to(jsonb_build_array(
           e.chain_seq, e.prev_hash, e.tenant_id,
           to_char(e.occurred_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
           e.actor_id, e.actor_kind, e.action, e.object_kind, e.object_id,
           e.before_hash, e.after_hash, e.correlation_id)::text, 'UTF8')), 'hex')::char(64) $$;

CREATE FUNCTION platform.tr_audit_chain() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform AS $$
DECLARE h platform.audit_chain_head;
BEGIN
  NEW.id := nextval('platform.audit_event_id_seq');             -- even OVERRIDING SYSTEM VALUE cannot choose it (CX-CL-11a-D-004)
  NEW.occurred_at := clock_timestamp();                          -- writers cannot backdate events
  INSERT INTO platform.audit_chain_head (tenant_id, last_seq, last_hash)
    VALUES (NEW.tenant_id, 0, repeat('0', 64)) ON CONFLICT (tenant_id) DO NOTHING;
  SELECT * INTO h FROM platform.audit_chain_head WHERE tenant_id = NEW.tenant_id FOR UPDATE;
  NEW.chain_seq := h.last_seq + 1;
  NEW.prev_hash := CASE WHEN h.last_seq = 0 THEN NULL ELSE h.last_hash END;
  NEW.row_hash  := platform.audit_row_hash(NEW);
  UPDATE platform.audit_chain_head SET last_seq = NEW.chain_seq, last_hash = NEW.row_hash
   WHERE tenant_id = NEW.tenant_id;
  RETURN NEW;
END $$;

CREATE FUNCTION platform.tr_audit_append_only() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  PERFORM platform.raise_code('RECORD_IMMUTABLE', format('%s rows are append-only', TG_TABLE_NAME));
  RETURN NULL;
END $$;

-- Verifies the session tenant's chain. Refuses any other tenant, so "nothing visible" is never read as intact
-- (PR-CL-11a-012). Also checks the head matches the last row.
CREATE FUNCTION platform.verify_audit_chain(p_tenant uuid)
  RETURNS TABLE (verified_rows bigint, first_broken_seq bigint)
  LANGUAGE plpgsql STABLE SET search_path = pg_catalog, platform AS $$
DECLARE e platform.audit_event; prev char(64) := NULL; n bigint := 0; head_seq bigint; head_hash char(64);
BEGIN
  IF p_tenant IS NULL OR p_tenant IS DISTINCT FROM platform.current_tenant() THEN
    PERFORM platform.raise_code('FORBIDDEN', 'verify_audit_chain verifies the session tenant only');
  END IF;
  FOR e IN SELECT * FROM platform.audit_event WHERE tenant_id = p_tenant ORDER BY chain_seq LOOP
    n := n + 1;
    IF e.chain_seq <> n OR e.prev_hash IS DISTINCT FROM prev OR e.row_hash IS DISTINCT FROM platform.audit_row_hash(e) THEN
      verified_rows := n - 1; first_broken_seq := e.chain_seq; RETURN NEXT; RETURN;
    END IF;
    prev := e.row_hash;
  END LOOP;
  SELECT last_seq, last_hash INTO head_seq, head_hash FROM platform.verify_audit_head(p_tenant);
  -- The head must agree with the scanned chain whatever its length (CX-CL-11a-D-003): rows deleted from the end,
  -- all rows deleted while the head remains, or the head deleted while rows remain are all breaks.
  -- Only a tenant with neither rows nor head has a genuinely empty chain.
  IF (head_seq IS NULL AND n > 0)
     OR (head_seq IS NOT NULL AND (head_seq <> n OR (n > 0 AND head_hash IS DISTINCT FROM prev))) THEN
    verified_rows := n; first_broken_seq := n + 1; RETURN NEXT; RETURN;
  END IF;
  verified_rows := n; first_broken_seq := NULL; RETURN NEXT;
END $$;

-- Read-only view of the head for the verifier (the head table itself is not granted to module roles).
CREATE FUNCTION platform.verify_audit_head(p_tenant uuid) RETURNS TABLE (last_seq bigint, last_hash char(64))
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform AS $$
  SELECT h.last_seq, h.last_hash FROM platform.audit_chain_head h
   WHERE h.tenant_id = p_tenant AND p_tenant = platform.current_tenant() $$;

-- ======================================================================= trigger attachments
-- PostgreSQL fires BEFORE row triggers in name order: tr06_tenant (TR-6) runs before tr3_mutability (TR-3),
-- so a tenant mismatch is reported as such and not as an invisible revision.
CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON platform.entity
  FOR EACH ROW EXECUTE FUNCTION platform.tr6_tenant_consistency();
CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON platform.entity
  FOR EACH ROW EXECUTE FUNCTION platform.tr3_mutability();
CREATE CONSTRAINT TRIGGER tr1 AFTER INSERT ON platform.entity
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION platform.tr1_subtype_exists();

CREATE TRIGGER tr4 BEFORE UPDATE OR DELETE ON wp2.design_revision
  FOR EACH ROW EXECUTE FUNCTION wp2.tr4_lifecycle();

CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON wp2.lockfile
  FOR EACH ROW EXECUTE FUNCTION platform.tr3_mutability('CONTENT');
CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON wp2.lockfile
  FOR EACH ROW EXECUTE FUNCTION platform.tr6_tenant_consistency();
CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON wp2.lockfile_package_pin
  FOR EACH ROW EXECUTE FUNCTION platform.tr3_mutability('CONTENT');
CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON wp2.lockfile_package_pin
  FOR EACH ROW EXECUTE FUNCTION platform.tr6_tenant_consistency();
CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON wp2.freeze_evaluation
  FOR EACH ROW EXECUTE FUNCTION platform.tr3_mutability('RECORD');
CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON wp2.freeze_evaluation
  FOR EACH ROW EXECUTE FUNCTION platform.tr6_tenant_consistency();
CREATE CONSTRAINT TRIGGER tr_complete AFTER INSERT ON wp2.freeze_evaluation
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION wp2.tr_freeze_evaluation_complete();
CREATE CONSTRAINT TRIGGER tr2 AFTER DELETE ON wp2.freeze_evaluation
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION platform.tr2_delete_registry_row();
CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON wp2.freeze_check
  FOR EACH ROW EXECUTE FUNCTION platform.tr3_mutability('RECORD');
CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON wp2.freeze_check
  FOR EACH ROW EXECUTE FUNCTION platform.tr6_tenant_consistency();

CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp2.package_version
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp2.package_dependency
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr05_dependency_tenant BEFORE INSERT ON wp2.package_dependency
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_dependency_tenant();
CREATE TRIGGER tr07_knowledge_ref BEFORE INSERT ON wp2.package_dependency
  FOR EACH ROW EXECUTE FUNCTION platform.tr_knowledge_ref('resolved_package_version_id');
CREATE TRIGGER tr07_knowledge_ref BEFORE INSERT OR UPDATE ON wp2.lockfile_package_pin
  FOR EACH ROW EXECUTE FUNCTION platform.tr_knowledge_ref('package_version_id');
-- statement-level TRUNCATE guards: row triggers do not fire on TRUNCATE (PR-CL-11a-017)
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp2.package_version
  FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp2.package_dependency
  FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp2.freeze_evaluation
  FOR EACH STATEMENT EXECUTE FUNCTION platform.tr_audit_append_only();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp2.freeze_check
  FOR EACH STATEMENT EXECUTE FUNCTION platform.tr_audit_append_only();

CREATE TRIGGER tr_chain BEFORE INSERT ON platform.audit_event
  FOR EACH ROW EXECUTE FUNCTION platform.tr_audit_chain();
CREATE TRIGGER tr_append_only BEFORE UPDATE OR DELETE ON platform.audit_event
  FOR EACH ROW EXECUTE FUNCTION platform.tr_audit_append_only();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON platform.audit_event
  FOR EACH STATEMENT EXECUTE FUNCTION platform.tr_audit_append_only();

-- ======================================================================= row-level security (R-06, R-05, R-08)
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['platform.organisation','platform.membership','ws.project','ws.product',
      'ws.product_variant','wp2.design_revision','platform.entity','wp2.lockfile','wp2.lockfile_package_pin',
      'wp2.freeze_evaluation','wp2.freeze_check','platform.audit_event','platform.outbox_event',
      'platform.audit_chain_head'] LOOP
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
END $$;

ALTER TABLE platform.tenant ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform.tenant FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_self ON platform.tenant USING (tenant_id = platform.current_tenant());

-- packages: own and SYSTEM rows readable; tenant roles write own TENANT rows; release role writes SYSTEM rows
ALTER TABLE wp2.package_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp2.package_version FORCE ROW LEVEL SECURITY;
CREATE POLICY pkg_read ON wp2.package_version FOR SELECT
  USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY pkg_write_tenant ON wp2.package_version FOR INSERT TO peep_wp2          -- PR-CL-11a-009
  WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY pkg_write_system ON wp2.package_version FOR INSERT TO peep_release
  WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);
ALTER TABLE wp2.package_dependency ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp2.package_dependency FORCE ROW LEVEL SECURITY;
CREATE POLICY dep_read ON wp2.package_dependency FOR SELECT
  USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
-- the depender must be the writer's own package: a tenant's TENANT package, or a SYSTEM package for the release role
CREATE POLICY dep_write_tenant ON wp2.package_dependency FOR INSERT TO peep_wp2           -- PR-CL-11a-002
  WITH CHECK (tenant_id IS NOT NULL AND tenant_id = platform.current_tenant());
CREATE POLICY dep_write_system ON wp2.package_dependency FOR INSERT TO peep_release
  WITH CHECK (tenant_id IS NULL);

-- registry writes only by the owning module role (S1 §6.3), in addition to the tenant policy.
-- Invoker function: current_user is the module role the application switched to (R-08). 'USAGE' respects
-- INHERIT FALSE, so peep_app without SET ROLE has no kind (PR-CL-11a-001).
CREATE FUNCTION platform.may_write_kind(p_kind text) RETURNS boolean
  LANGUAGE sql STABLE SET search_path = pg_catalog, platform AS $$
  SELECT EXISTS (SELECT 1 FROM platform.entity_kind k
                  WHERE k.kind = p_kind
                    AND EXISTS (SELECT 1 FROM pg_roles r WHERE r.rolname = 'peep_' || lower(k.owner_wp))
                    AND pg_has_role(current_user, 'peep_' || lower(k.owner_wp), 'USAGE')) $$;
CREATE POLICY owner_module_insert ON platform.entity AS RESTRICTIVE FOR INSERT
  WITH CHECK (platform.may_write_kind(kind));
CREATE POLICY owner_module_update ON platform.entity AS RESTRICTIVE FOR UPDATE
  USING (platform.may_write_kind(kind)) WITH CHECK (platform.may_write_kind(kind));
CREATE POLICY owner_module_delete ON platform.entity AS RESTRICTIVE FOR DELETE
  USING (platform.may_write_kind(kind));

-- ======================================================================= privileges (M.1 DA-7; S1 §7.2 write boundaries)
GRANT USAGE ON SCHEMA platform, ws, wp2 TO peep_wp2, peep_wp3, peep_wp4a, peep_wp5, peep_ws, peep_identity, peep_ai, peep_release;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA platform TO peep_wp2, peep_wp3, peep_wp4a, peep_wp5, peep_ws, peep_identity, peep_ai;
GRANT SELECT ON platform.tenant, platform.entity_kind TO peep_wp2, peep_wp3, peep_wp4a, peep_wp5, peep_ws, peep_identity, peep_ai;

-- identity module: tenancy tables
GRANT SELECT, INSERT, UPDATE ON platform.organisation, platform.membership, platform.user_account TO peep_identity;
GRANT INSERT ON platform.tenant TO peep_identity;
CREATE POLICY tenant_create ON platform.tenant FOR INSERT TO peep_identity WITH CHECK (tenant_id = platform.current_tenant());
-- workspace module (MOD-02)
GRANT SELECT ON platform.organisation TO peep_ws;
GRANT SELECT, INSERT, UPDATE ON ws.project, ws.product, ws.product_variant TO peep_ws;
GRANT SELECT ON ws.project, ws.product, ws.product_variant TO peep_wp2, peep_wp3, peep_wp4a, peep_wp5;
-- WP2 (MOD-14/15 and package registry data)
GRANT SELECT, INSERT, UPDATE, DELETE ON wp2.design_revision, wp2.lockfile, wp2.lockfile_package_pin TO peep_wp2;
GRANT SELECT, INSERT ON wp2.package_version, wp2.package_dependency, wp2.freeze_evaluation, wp2.freeze_check TO peep_wp2;
GRANT SELECT, INSERT, DELETE ON platform.entity TO peep_wp2, peep_wp3, peep_wp4a, peep_wp5;
-- other modules read the revision core; they never write it
GRANT SELECT ON wp2.design_revision, wp2.package_version, wp2.package_dependency, wp2.lockfile,
                wp2.lockfile_package_pin TO peep_wp3, peep_wp4a, peep_wp5;
-- release process writes SYSTEM packages only
GRANT SELECT, INSERT ON wp2.package_version, wp2.package_dependency TO peep_release;
-- audit and outbox: every writing module appends
GRANT SELECT, INSERT ON platform.audit_event, platform.outbox_event TO peep_wp2, peep_wp3, peep_wp4a, peep_wp5, peep_ws, peep_identity;
-- identity column: no sequence grant needed and none given (callers cannot set ids)
-- AI identities read only (N-01; proposals arrive with WP3 in CL-11c)
GRANT SELECT ON wp2.design_revision, wp2.package_version, platform.entity TO peep_ai;

-- integrity functions run as peep_integrity (BYPASSRLS, NOLOGIN, minimal grants) — PR-CL-11a-006
GRANT USAGE ON SCHEMA platform, wp2 TO peep_integrity;
GRANT SELECT ON platform.entity, platform.entity_kind, wp2.package_version, wp2.lockfile TO peep_integrity;
GRANT SELECT, UPDATE (state) ON wp2.design_revision TO peep_integrity;   -- UPDATE only so FOR SHARE is allowed
GRANT SELECT, INSERT, UPDATE ON platform.audit_chain_head TO peep_integrity;
GRANT SELECT ON platform.audit_event TO peep_integrity;
GRANT EXECUTE ON FUNCTION platform.raise_code(text, text), platform.audit_row_hash(platform.audit_event),
  platform.current_tenant() TO peep_integrity;
GRANT CREATE ON SCHEMA platform, wp2 TO peep_integrity;          -- needed only to take ownership; revoked below
ALTER FUNCTION platform.tr1_subtype_exists() OWNER TO peep_integrity;
ALTER FUNCTION platform.tr3_mutability() OWNER TO peep_integrity;
ALTER FUNCTION platform.tr6_tenant_consistency() OWNER TO peep_integrity;
ALTER FUNCTION platform.tr_knowledge_ref() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_dependency_tenant() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr4_lifecycle() OWNER TO peep_integrity;
ALTER FUNCTION platform.tr_audit_chain() OWNER TO peep_integrity;
ALTER FUNCTION platform.verify_audit_head(uuid) OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_freeze_evaluation_complete() OWNER TO peep_integrity;
REVOKE CREATE ON SCHEMA platform, wp2 FROM peep_integrity;
-- subtype tables of future kinds must GRANT SELECT to peep_integrity (TR-1 reads them); done per migration
GRANT SELECT ON wp2.freeze_evaluation, wp2.freeze_check TO peep_integrity;
GRANT USAGE ON SEQUENCE platform.audit_event_id_seq TO peep_integrity;   -- id assigned in tr_audit_chain
GRANT EXECUTE ON FUNCTION wp2.expected_preconditions(text) TO peep_integrity, peep_wp2;

RESET ROLE;
