-- 0016 — S3-COMP: component library (MOD-07, schema comp), component assignments (MM-05.09, WP4A), lockfile section D
-- (WP2) and OBJECT-scoped topology rule instances (WP5, P-16 / OI-070).
-- Sources: Rev 3.0 C_architecture MOD-07 "Data owned" (comp.manufacturer, component, component_revision, spec_fact,
-- curve_artifact, datasheet), MOD-05 (wp4a component_assignment); H.2 (typed test conditions), H.3 (identity,
-- datasheet record, spec-fact status lifecycle); D.8 (curves); M_data wp2.lockfile_component_pin; N_contracts I-10
-- ("component revisions immutable"); OD-08 option (a) (multiplicity on the assignment, S3-Q3 a).
-- Rev 3.0 names most tables without columns: columns not in M_data are NEW (S3-COMP), PROPOSED (DR-066).
-- Number 0016 after 0014 (S2-ST): no 0015 is created (lead, 2026-12-09; OI-079 closed).
-- Compatibility: EXPAND (new schema and tables; wp5.constraint_instance gains columns and its allocation becomes
-- optional for TOPOLOGY_RULE instances only; existing rows keep their meaning). Forward-only (Rev 3.0 M.9).

SET ROLE peep_owner;

CREATE SCHEMA comp;

-- ======================================================================= insert-only helper and revision guards
CREATE FUNCTION comp.tr_insert_only() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  PERFORM platform.raise_code('RECORD_IMMUTABLE', format('%s rows are records (%s)', TG_TABLE_NAME, TG_OP));
  RETURN NULL;
END $$;

-- ======================================================================= MM-07.01 registry (tenant knowledge)
CREATE TABLE comp.manufacturer (
  tenant_id   uuid NOT NULL,
  id          uuid PRIMARY KEY,
  key         text NOT NULL CHECK (key ~ '^[A-Z0-9][A-Z0-9_-]{1,39}$'),
  name        text NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
  fixture     boolean NOT NULL,                     -- FIXTURE: illustrative, not a real manufacturer
  created_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, key),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, id, fixture)                   -- children inherit the flag through their keys (PR-S3COMP-017)
);

-- H.3: component = (manufacturer, normalised MPN)
CREATE TABLE comp.component (
  tenant_id       uuid NOT NULL,
  id              uuid PRIMARY KEY,
  manufacturer_id uuid NOT NULL,
  mpn             text NOT NULL CHECK (length(mpn) BETWEEN 1 AND 100),
  mpn_normalised  text NOT NULL CHECK (mpn_normalised ~ '^[A-Z0-9]+$'),
  component_class text NOT NULL CHECK (component_class IN ('POWER_SEMICONDUCTOR','CAPACITOR','MAGNETIC','GATE_DRIVER',
                                                           'SENSOR','CONTROLLER','PROTECTION','INTERCONNECT')),
  component_type  text NOT NULL CHECK (component_type ~ '^[A-Z][A-Z0-9_]{1,39}$'),
  description     text CHECK (description IS NULL OR length(description) BETWEEN 1 AND 1000),
  fixture         boolean NOT NULL,
  created_at      timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, manufacturer_id) REFERENCES comp.manufacturer(tenant_id, id),
  -- PR-S3COMP-017: a component is FIXTURE exactly when its manufacturer is (inherited in the database, not only by
  -- the service)
  FOREIGN KEY (tenant_id, manufacturer_id, fixture) REFERENCES comp.manufacturer(tenant_id, id, fixture),
  UNIQUE (tenant_id, manufacturer_id, mpn_normalised),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, id, manufacturer_id),
  UNIQUE (tenant_id, id, fixture)
);

-- H.3: "Ordering-code aliases map to one component"
CREATE TABLE comp.ordering_code (
  tenant_id       uuid NOT NULL,
  manufacturer_id uuid NOT NULL,
  component_id    uuid NOT NULL,
  code            text NOT NULL CHECK (length(code) BETWEEN 1 AND 100),
  code_normalised text NOT NULL CHECK (code_normalised ~ '^[A-Z0-9]+$'),
  FOREIGN KEY (tenant_id, component_id, manufacturer_id) REFERENCES comp.component(tenant_id, id, manufacturer_id),
  PRIMARY KEY (tenant_id, manufacturer_id, code_normalised)
);

-- H.3: datasheet record (sha256, retrieval date, source URL, internal revision label); the PDF itself is not stored here
CREATE TABLE comp.datasheet (
  tenant_id      uuid NOT NULL,
  id             uuid PRIMARY KEY,
  component_id   uuid NOT NULL,
  revision_label text NOT NULL CHECK (length(revision_label) BETWEEN 1 AND 60),
  sha256         char(64) NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
  retrieved_on   date NOT NULL,
  source_url     text CHECK (source_url IS NULL OR length(source_url) BETWEEN 1 AND 2000),
  fixture        boolean NOT NULL,
  FOREIGN KEY (tenant_id, component_id) REFERENCES comp.component(tenant_id, id),
  FOREIGN KEY (tenant_id, component_id, fixture) REFERENCES comp.component(tenant_id, id, fixture),   -- PR-S3COMP-017
  UNIQUE (tenant_id, component_id, revision_label),
  UNIQUE (tenant_id, id, component_id)
);

-- H.3: component_revision = (component, spec_revision). OPEN while facts are entered; LOCKED = content fixed and hashed
-- (I-10 "component revisions immutable"); approval APPROVED_FOR_DESIGN only on a LOCKED revision.
CREATE TABLE comp.component_revision (
  tenant_id     uuid NOT NULL,
  id            uuid PRIMARY KEY,
  component_id  uuid NOT NULL,
  spec_revision text NOT NULL CHECK (spec_revision ~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$'),
  datasheet_id  uuid NOT NULL,
  state         text NOT NULL DEFAULT 'OPEN' CHECK (state IN ('OPEN','LOCKED')),
  approval      text NOT NULL DEFAULT 'NONE' CHECK (approval IN ('NONE','APPROVED_FOR_DESIGN')),
  content_hash  char(64) CHECK (content_hash IS NULL OR content_hash ~ '^[0-9a-f]{64}$'),
  version       integer NOT NULL DEFAULT 1 CHECK (version >= 1),
  fixture       boolean NOT NULL,
  created_by    uuid NOT NULL,
  created_at    timestamptz NOT NULL DEFAULT now(),
  locked_at     timestamptz,
  approved_by   uuid,
  approved_at   timestamptz,
  CHECK ((state = 'LOCKED') = (content_hash IS NOT NULL)),
  CHECK ((state = 'LOCKED') = (locked_at IS NOT NULL)),
  CHECK (approval = 'NONE' OR state = 'LOCKED'),
  CHECK ((approval = 'APPROVED_FOR_DESIGN') = (approved_by IS NOT NULL)),
  CHECK (approval = 'NONE' OR NOT fixture),           -- FIXTURE data is never approved for design (DR-066)
  FOREIGN KEY (tenant_id, datasheet_id, component_id) REFERENCES comp.datasheet(tenant_id, id, component_id),
  FOREIGN KEY (tenant_id, component_id, fixture) REFERENCES comp.component(tenant_id, id, fixture),   -- PR-S3COMP-017
  UNIQUE (tenant_id, component_id, spec_revision),
  UNIQUE (tenant_id, id)
);

CREATE FUNCTION comp.tr_revision_guard() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    PERFORM platform.raise_code('COMPONENT_REVISION_LOCKED', 'component revisions are never deleted');
  END IF;
  -- PR-S3COMP-017: a new revision starts OPEN, unapproved, unhashed, at version 1, so locking and approval (and the
  -- approval check below) always go through an UPDATE
  IF TG_OP = 'INSERT' THEN
    IF NEW.state <> 'OPEN' OR NEW.approval <> 'NONE' OR NEW.content_hash IS NOT NULL OR NEW.locked_at IS NOT NULL
       OR NEW.approved_by IS NOT NULL OR NEW.approved_at IS NOT NULL OR NEW.version <> 1 THEN
      PERFORM platform.raise_code('STATUS_NOT_PERMITTED',
                                  'a component revision is created OPEN and unapproved at version 1');
    END IF;
    RETURN NEW;
  END IF;
  IF (NEW.tenant_id, NEW.id, NEW.component_id, NEW.spec_revision, NEW.datasheet_id, NEW.fixture, NEW.created_by,
      NEW.created_at) IS DISTINCT FROM (OLD.tenant_id, OLD.id, OLD.component_id, OLD.spec_revision, OLD.datasheet_id,
      OLD.fixture, OLD.created_by, OLD.created_at) THEN
    PERFORM platform.raise_code('COMPONENT_REVISION_LOCKED', 'the identity of a component revision cannot change');
  END IF;
  IF OLD.state = 'LOCKED' AND (NEW.state <> 'LOCKED' OR NEW.content_hash IS DISTINCT FROM OLD.content_hash
                               OR NEW.locked_at IS DISTINCT FROM OLD.locked_at) THEN
    PERFORM platform.raise_code('COMPONENT_REVISION_LOCKED', format('component revision %s is LOCKED', OLD.id));
  END IF;
  IF OLD.approval = 'APPROVED_FOR_DESIGN' AND NEW.approval <> OLD.approval THEN
    PERFORM platform.raise_code('COMPONENT_REVISION_LOCKED', 'an approval is not withdrawn by an update');
  END IF;
  -- H.3 APPROVED_FOR_DESIGN also in the database (PR-S3COMP-006): every fact and curve's latest review is
  -- VERIFIED_FROM_DATASHEET or CHARACTERIZED
  IF NEW.approval = 'APPROVED_FOR_DESIGN' AND OLD.approval = 'NONE' AND EXISTS (
       SELECT 1 FROM (SELECT f.id FROM comp.spec_fact f WHERE f.component_revision_id = NEW.id
                      UNION ALL SELECT k.id FROM comp.curve k WHERE k.component_revision_id = NEW.id) t
        WHERE coalesce((SELECT r.status FROM comp.review r WHERE r.spec_fact_id = t.id OR r.curve_id = t.id
                         ORDER BY r.seq DESC LIMIT 1), 'REVIEW_REQUIRED')
              NOT IN ('VERIFIED_FROM_DATASHEET', 'CHARACTERIZED')) THEN
    PERFORM platform.raise_code('STATUS_NOT_PERMITTED',
                                format('component revision %s has facts or curves that are not verified', OLD.id));
  END IF;
  IF NEW.version <> OLD.version + 1 THEN
    PERFORM platform.raise_code('COMPONENT_REVISION_CONFLICT', 'every change raises the version by one');
  END IF;
  RETURN NEW;
END $$;

-- content rows of a revision (facts, curves): insert and delete only while the revision is OPEN, never updated
CREATE FUNCTION comp.tr_content_open_only() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
DECLARE st text; r record;
BEGIN
  IF TG_OP = 'UPDATE' THEN
    PERFORM platform.raise_code('COMPONENT_REVISION_LOCKED', format('%s rows are never updated; delete and re-enter '
                                'while the revision is OPEN', TG_TABLE_NAME));
  END IF;
  r := CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
  SELECT state INTO st FROM comp.component_revision WHERE id = r.component_revision_id FOR SHARE;
  IF st IS DISTINCT FROM 'OPEN' THEN
    PERFORM platform.raise_code('COMPONENT_REVISION_LOCKED',
                                format('component revision %s is %s', r.component_revision_id, coalesce(st, 'missing')));
  END IF;
  RETURN r;
END $$;

-- H.2 / H.3 spec fact: value in the canonical unit of its key, designator, typed test conditions, datasheet source
CREATE TABLE comp.spec_fact (
  tenant_id             uuid NOT NULL,
  id                    uuid PRIMARY KEY,
  component_revision_id uuid NOT NULL,
  key                   text NOT NULL CHECK (key ~ '^[a-z][a-z0-9_]{0,63}$'),
  designator            text NOT NULL CHECK (designator IN ('MIN','TYP','MAX','NOM')),
  value                 double precision NOT NULL CHECK (value <> 'NaN' AND value NOT IN ('Infinity','-Infinity')),
  unit                  text NOT NULL,
  conditions            jsonb NOT NULL CHECK (jsonb_typeof(conditions) = 'object'),
  conditions_hash       char(64) NOT NULL CHECK (conditions_hash ~ '^[0-9a-f]{64}$'),
  source                jsonb NOT NULL CHECK (jsonb_typeof(source) = 'object'),
  entered_by            uuid NOT NULL,
  entered_at            timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, component_revision_id) REFERENCES comp.component_revision(tenant_id, id),
  UNIQUE (component_revision_id, key, designator, conditions_hash),
  UNIQUE (tenant_id, id, component_revision_id)
);

-- D.8 curve: typed axes, interpolation per axis, rectilinear grid, extrapolation policy, conditions, source
CREATE TABLE comp.curve (
  tenant_id             uuid NOT NULL,
  id                    uuid PRIMARY KEY,
  component_revision_id uuid NOT NULL,
  key                   text NOT NULL CHECK (key ~ '^[a-z][a-z0-9_]{0,63}$'),
  document              jsonb NOT NULL CHECK (jsonb_typeof(document) = 'object'),
  conditions_hash       char(64) NOT NULL CHECK (conditions_hash ~ '^[0-9a-f]{64}$'),
  entered_by            uuid NOT NULL,
  entered_at            timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, component_revision_id) REFERENCES comp.component_revision(tenant_id, id),
  UNIQUE (component_revision_id, key, conditions_hash),
  UNIQUE (tenant_id, id, component_revision_id)
);

-- H.3 status lifecycle: one insert-only review record per status change of a fact or curve of a LOCKED revision.
-- No record = REVIEW_REQUIRED (manual entry, S3-Q5 a). VERIFIED_FROM_DATASHEET is written by a human only (service).
CREATE TABLE comp.review (
  tenant_id             uuid NOT NULL,
  id                    uuid PRIMARY KEY,
  seq                   bigint GENERATED ALWAYS AS IDENTITY,
  component_revision_id uuid NOT NULL,
  spec_fact_id          uuid,
  curve_id              uuid,
  status                text NOT NULL CHECK (status IN ('REVIEW_REQUIRED','VERIFIED_FROM_DATASHEET','CHARACTERIZED')),
  actor_id              uuid NOT NULL,
  actor_kind            text NOT NULL CHECK (actor_kind IN ('USER','SERVICE')),
  note                  text CHECK (note IS NULL OR length(note) BETWEEN 1 AND 2000),
  evidence_ref          text CHECK (evidence_ref IS NULL OR length(evidence_ref) BETWEEN 1 AND 500),
  created_at            timestamptz NOT NULL DEFAULT now(),
  CHECK ((spec_fact_id IS NULL) <> (curve_id IS NULL)),
  CHECK (status <> 'VERIFIED_FROM_DATASHEET' OR actor_kind = 'USER'),
  CHECK (status <> 'CHARACTERIZED' OR evidence_ref IS NOT NULL),
  FOREIGN KEY (tenant_id, spec_fact_id, component_revision_id) REFERENCES comp.spec_fact(tenant_id, id, component_revision_id),
  FOREIGN KEY (tenant_id, curve_id, component_revision_id) REFERENCES comp.curve(tenant_id, id, component_revision_id)
);

CREATE FUNCTION comp.tr_review_locked_only() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
DECLARE st text;
BEGIN
  SELECT state INTO st FROM comp.component_revision WHERE id = NEW.component_revision_id FOR SHARE;
  IF st IS DISTINCT FROM 'LOCKED' THEN
    PERFORM platform.raise_code('COMPONENT_REVISION_OPEN', 'facts are reviewed once their revision is LOCKED');
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER tr_guard BEFORE INSERT OR UPDATE OR DELETE ON comp.component_revision FOR EACH ROW EXECUTE FUNCTION comp.tr_revision_guard();
CREATE TRIGGER tr_open_only BEFORE INSERT OR UPDATE OR DELETE ON comp.spec_fact FOR EACH ROW EXECUTE FUNCTION comp.tr_content_open_only();
CREATE TRIGGER tr_open_only BEFORE INSERT OR UPDATE OR DELETE ON comp.curve FOR EACH ROW EXECUTE FUNCTION comp.tr_content_open_only();
CREATE TRIGGER tr_locked_only BEFORE INSERT ON comp.review FOR EACH ROW EXECUTE FUNCTION comp.tr_review_locked_only();

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['comp.manufacturer','comp.component','comp.ordering_code','comp.datasheet','comp.review'] LOOP
    EXECUTE format('CREATE TRIGGER tr_insert_only BEFORE UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION comp.tr_insert_only()', t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['comp.manufacturer','comp.component','comp.ordering_code','comp.datasheet',
                           'comp.component_revision','comp.spec_fact','comp.curve','comp.review'] LOOP
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION wp2.tr_package_immutable()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
END $$;

-- ======================================================================= MM-05.09 component assignment (WP4A CONTENT)
-- B.8: design data assigning a component revision to a design object with a component role; OD-08 (a): multiplicity
-- (parallel devices), currents shared equally.
CREATE TABLE wp4a.component_assignment (
  tenant_id             uuid NOT NULL,
  id                    uuid PRIMARY KEY,
  kind                  text NOT NULL DEFAULT 'COMPONENT_ASSIGNMENT' CHECK (kind = 'COMPONENT_ASSIGNMENT'),
  design_revision_id    uuid NOT NULL,
  design_object_id      uuid NOT NULL,
  element_path          text NOT NULL,
  component_revision_id uuid NOT NULL,
  multiplicity          integer NOT NULL CHECK (multiplicity BETWEEN 1 AND 1000),
  current_sharing       text NOT NULL DEFAULT 'EQUAL' CHECK (current_sharing = 'EQUAL'),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, design_object_id, design_revision_id) REFERENCES wp4a.design_object(tenant_id, id, design_revision_id),
  FOREIGN KEY (tenant_id, component_revision_id) REFERENCES comp.component_revision(tenant_id, id),
  UNIQUE (design_revision_id, design_object_id),
  UNIQUE (design_revision_id, element_path)
);

-- ======================================================================= lockfile section D (WP2; M_data, I-10)
CREATE TABLE wp2.lockfile_component_pin (
  tenant_id             uuid NOT NULL,
  design_revision_id    uuid NOT NULL,
  assignment_path       text NOT NULL,
  component_revision_id uuid NOT NULL,
  multiplicity          integer NOT NULL CHECK (multiplicity BETWEEN 1 AND 1000),
  content_hash          char(64) NOT NULL CHECK (content_hash ~ '^[0-9a-f]{64}$'),
  PRIMARY KEY (design_revision_id, assignment_path),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, component_revision_id) REFERENCES comp.component_revision(tenant_id, id)
);

INSERT INTO platform.entity_kind VALUES ('COMPONENT_ASSIGNMENT', 'WP4A', true, 'CONTENT', 'wp4a.component_assignment');

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['wp4a.component_assignment','wp2.lockfile_component_pin'] LOOP
    EXECUTE format('CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr6_tenant_consistency()', t);
    EXECUTE format('CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr3_mutability(''CONTENT'')', t);
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION wp2.tr_package_immutable()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
END $$;
CREATE TRIGGER tr2_registry AFTER DELETE ON wp4a.component_assignment FOR EACH ROW
  EXECUTE FUNCTION platform.tr2_delete_registry_row();

-- ======================================================================= P-16: OBJECT-scoped topology rule instances (WP5)
-- A topology rule with scope_kind OBJECT (TC-03) is instantiated once per selected design object of a stage, without a
-- requirement allocation (OI-070). stage_path then holds the object's path (the rule's ``self``); rule_stage_path the
-- stage it belongs to.
ALTER TABLE wp5.constraint_instance ALTER COLUMN allocation_id DROP NOT NULL;
ALTER TABLE wp5.constraint_instance ADD COLUMN origin text NOT NULL DEFAULT 'ALLOCATION'
  CHECK (origin IN ('ALLOCATION','TOPOLOGY_RULE'));
ALTER TABLE wp5.constraint_instance ADD COLUMN rule_stage_path text;
ALTER TABLE wp5.constraint_instance ADD CONSTRAINT constraint_instance_origin_check2
  CHECK ((origin = 'ALLOCATION') = (allocation_id IS NOT NULL) AND (origin = 'TOPOLOGY_RULE') = (rule_stage_path IS NOT NULL));

-- ======================================================================= privileges
GRANT USAGE ON SCHEMA platform TO peep_wp6;
GRANT EXECUTE ON FUNCTION platform.current_tenant(), platform.raise_code(text, text) TO peep_wp6;
GRANT USAGE ON SCHEMA comp TO peep_wp6, peep_integrity;
GRANT SELECT, INSERT ON comp.manufacturer, comp.component, comp.ordering_code, comp.datasheet, comp.component_revision,
  comp.spec_fact, comp.curve, comp.review TO peep_wp6;
GRANT UPDATE ON comp.component_revision TO peep_wp6;
GRANT DELETE ON comp.spec_fact, comp.curve TO peep_wp6;
GRANT SELECT ON ALL TABLES IN SCHEMA comp TO peep_integrity;
-- WP4A writes its assignments; others use WP4A's port
GRANT SELECT, INSERT, UPDATE, DELETE ON wp4a.component_assignment TO peep_wp4a;
GRANT SELECT ON wp4a.component_assignment TO peep_integrity;
-- WP2 owns section D; WP4A pins through WP2's lockfile port
GRANT SELECT, INSERT, UPDATE, DELETE ON wp2.lockfile_component_pin TO peep_wp2;
GRANT SELECT ON wp2.lockfile_component_pin TO peep_integrity;

RESET ROLE;
