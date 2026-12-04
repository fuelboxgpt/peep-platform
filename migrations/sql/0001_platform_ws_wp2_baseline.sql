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
  FOREACH r IN ARRAY ARRAY['peep_owner','peep_wp2','peep_wp3','peep_wp4a','peep_wp5','peep_ws',
                           'peep_identity','peep_ai','peep_release','peep_app'] LOOP
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
      EXECUTE format('CREATE ROLE %I NOLOGIN', r);
    END IF;
  END LOOP;
END $$;
-- The application connects as peep_app (LOGIN is set by deployment) and switches to a module role
-- per call (SET LOCAL ROLE), so current_user identifies the writing module (R-08). peep_app itself
-- has no table privileges.
GRANT peep_wp2, peep_wp3, peep_wp4a, peep_wp5, peep_ws, peep_identity, peep_ai TO peep_app;
DO $$ BEGIN EXECUTE format('GRANT CREATE ON DATABASE %I TO peep_owner', current_database()); END $$;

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
  CHECK ((auth_mode = 'OIDC') = (oidc_issuer IS NOT NULL AND oidc_subject IS NOT NULL)),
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
  CHECK ((state IN ('FROZEN','SUPERSEDED')) = (lockfile_hash IS NOT NULL AND content_hash IS NOT NULL)),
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
  id             bigserial PRIMARY KEY,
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
  UNIQUE (tenant_id, id)                                        -- R-02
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

-- ======================================================================= TR-3 mutability matrix (S1 §6.3)
-- TG_ARGV[0] = 'CONTENT' | 'RECORD' for registry-less tables; on platform.entity the row's own
-- mutability_class is used. SECURITY DEFINER so FOR SHARE (needs UPDATE privilege) works for every
-- module role; FORCE RLS still applies to the owner, so the tenant policy still holds.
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
  IF rev IS NULL THEN RETURN r; END IF;                         -- not revision-scoped
  SELECT state INTO st FROM wp2.design_revision WHERE id = rev FOR SHARE;
  IF st IS NULL THEN
    PERFORM platform.raise_code('REVISION_NOT_FOUND', format('design revision %s not visible', rev));
  END IF;

  IF cls = 'RECORD' THEN
    IF TG_OP <> 'INSERT' THEN
      PERFORM platform.raise_code('RECORD_IMMUTABLE', format('%s rows are records (%s)', TG_TABLE_NAME, TG_OP));
    ELSIF st = 'REJECTED' THEN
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
  LANGUAGE plpgsql SET search_path = pg_catalog, wp2, platform AS $$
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
  IF NEW.state = OLD.state AND OLD.state IN ('FROZEN','SUPERSEDED','REJECTED') AND NEW IS DISTINCT FROM OLD THEN
    PERFORM platform.raise_code('REVISION_FROZEN', format('revision in state %s cannot change', OLD.state));
  END IF;
  RETURN NEW;
END $$;

-- ======================================================================= package immutability (R-15)
CREATE FUNCTION wp2.tr_package_immutable() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  PERFORM platform.raise_code('PACKAGE_IMMUTABLE', format('%s rows cannot be changed or deleted', TG_TABLE_NAME));
  RETURN NULL;
END $$;

-- ======================================================================= audit append-only and hash chain (R-18)
CREATE FUNCTION platform.audit_row_hash(e platform.audit_event) RETURNS char(64)
  LANGUAGE sql IMMUTABLE AS $$
  SELECT encode(sha256(convert_to(concat_ws('|', coalesce(e.prev_hash, ''), e.tenant_id::text,
           to_char(e.occurred_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'), e.actor_id::text, e.actor_kind,
           e.action, e.object_kind, e.object_id::text, coalesce(e.before_hash, ''), coalesce(e.after_hash, ''),
           e.correlation_id::text), 'UTF8')), 'hex')::char(64) $$;

CREATE FUNCTION platform.tr_audit_chain() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform AS $$
BEGIN
  PERFORM pg_advisory_xact_lock(hashtext('peep.audit:' || NEW.tenant_id::text));
  SELECT row_hash INTO NEW.prev_hash FROM platform.audit_event
   WHERE tenant_id = NEW.tenant_id ORDER BY id DESC LIMIT 1;
  NEW.row_hash := platform.audit_row_hash(NEW);
  RETURN NEW;
END $$;

CREATE FUNCTION platform.tr_audit_append_only() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  PERFORM platform.raise_code('RECORD_IMMUTABLE', 'audit events are append-only');
  RETURN NULL;
END $$;

-- Returns the id of the first event whose chain does not verify, or NULL when the chain is intact.
CREATE FUNCTION platform.verify_audit_chain(p_tenant uuid) RETURNS bigint
  LANGUAGE plpgsql STABLE SET search_path = pg_catalog, platform AS $$
DECLARE e platform.audit_event; prev char(64) := NULL;
BEGIN
  FOR e IN SELECT * FROM platform.audit_event WHERE tenant_id = p_tenant ORDER BY id LOOP
    IF e.prev_hash IS DISTINCT FROM prev OR e.row_hash IS DISTINCT FROM platform.audit_row_hash(e) THEN
      RETURN e.id;
    END IF;
    prev := e.row_hash;
  END LOOP;
  RETURN NULL;
END $$;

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
      'wp2.freeze_evaluation','wp2.freeze_check','platform.audit_event','platform.outbox_event'] LOOP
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
CREATE POLICY pkg_write_tenant ON wp2.package_version FOR INSERT
  WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY pkg_write_system ON wp2.package_version FOR INSERT TO peep_release
  WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);
ALTER TABLE wp2.package_dependency ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp2.package_dependency FORCE ROW LEVEL SECURITY;
CREATE POLICY dep_visible ON wp2.package_dependency
  USING (EXISTS (SELECT 1 FROM wp2.package_version p WHERE p.id = package_version_id))
  WITH CHECK (EXISTS (SELECT 1 FROM wp2.package_version p WHERE p.id = package_version_id));

-- registry writes only by the owning module role (S1 §6.3), in addition to the tenant policy.
-- Invoker function: current_user is the module role the application switched to (R-08).
CREATE FUNCTION platform.may_write_kind(p_kind text) RETURNS boolean
  LANGUAGE sql STABLE SET search_path = pg_catalog, platform AS $$
  SELECT EXISTS (SELECT 1 FROM platform.entity_kind k
                  WHERE k.kind = p_kind
                    AND pg_has_role(current_user, 'peep_' || lower(k.owner_wp), 'MEMBER')) $$;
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
GRANT USAGE ON SEQUENCE platform.audit_event_id_seq TO peep_wp2, peep_wp3, peep_wp4a, peep_wp5, peep_ws, peep_identity;
-- AI identities read only (N-01; proposals arrive with WP3 in CL-11c)
GRANT SELECT ON wp2.design_revision, wp2.package_version, platform.entity TO peep_ai;

RESET ROLE;
