-- 0042 — S6-SCH: the canonical electrical design model (MOD-09, Rev 3.0 Part I.3) as CONTENT of the design revision,
-- the native ERC results and the scaffolds as RECORDs, and the module role peep_sch.
-- Sources: Rev 3.0 I.1 (MOD-09 "Data owned: sch.* tables"), I.2 (concepts, pin electrical types), I.3 (tables and
-- integrity rules), I.5 (topology-net realisation), I.6 (power domains, isolation boundaries), I.7 (ERC), I.10 (DR-021
-- scaffolds only: "cannot be cited as evidence"), I.11 ("CONTENT of its design revision and is frozen with it"),
-- M_data (`sch.net_member` PK (symbol_instance_id, pin_number)), M.4 TR-3 mutability matrix.
-- Columns not named by I.3 are NEW (S6-SCH), PROPOSED (tasks/S6-SCH/DECISIONS.md N-rows). `sch.eda_mapping` and
-- `sch.sync_snapshot` are created here and written by S6-KICAD (3-way sync, DR-024).
-- Compatibility: EXPAND (new role, new schema and tables, five registry kinds, one CHECK widened by one value, one
-- trigger on wp2.trace_link). Forward-only (Rev 3.0 M.9).

-- ======================================================================= module role (cluster-wide), as 0001
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'peep_sch') THEN
    CREATE ROLE peep_sch NOLOGIN;
  END IF;
END $$;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'peep_sch'
              AND (rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls OR rolcanlogin)) THEN
    RAISE EXCEPTION 'MIGRATION_ROLE_UNSAFE: role peep_sch has SUPERUSER, CREATEROLE, CREATEDB, BYPASSRLS or LOGIN';
  END IF;
END $$;
GRANT peep_sch TO peep_app WITH INHERIT FALSE, SET TRUE;

SET ROLE peep_owner;

-- registry owner value SCH (role peep_sch), appended to the CHECK as it stands (other streams append their own)
DO $$
DECLARE def text;
BEGIN
  SELECT pg_get_constraintdef(oid) INTO def FROM pg_constraint
   WHERE conrelid = 'platform.entity_kind'::regclass AND conname = 'entity_kind_owner_wp_check';
  IF position('''SCH''' IN def) = 0 THEN
    EXECUTE 'ALTER TABLE platform.entity_kind DROP CONSTRAINT entity_kind_owner_wp_check';
    EXECUTE 'ALTER TABLE platform.entity_kind ADD CONSTRAINT entity_kind_owner_wp_check '
            || replace(def, '::text])', '::text, ''SCH''::text])');
  END IF;
END $$;

CREATE SCHEMA sch;

-- ======================================================================= MM-09.01 electrical design (CONTENT)
CREATE TABLE sch.electrical_design (
  tenant_id                  uuid NOT NULL,
  id                         uuid PRIMARY KEY,
  kind                       text NOT NULL DEFAULT 'ELECTRICAL_DESIGN' CHECK (kind = 'ELECTRICAL_DESIGN'),
  design_revision_id         uuid NOT NULL,
  name                       text NOT NULL CHECK (name ~ '^[A-Za-z][A-Za-z0-9_.-]{0,63}$'),
  assembly_ref               text CHECK (assembly_ref IS NULL OR length(assembly_ref) BETWEEN 1 AND 300),
  native_project_artifact_id uuid,
  sync_snapshot_id           uuid,
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, native_project_artifact_id) REFERENCES wp2.artifact(tenant_id, id),
  UNIQUE (design_revision_id, name),
  UNIQUE (design_revision_id, assembly_ref),                  -- I.3 "One per assembly per revision"
  UNIQUE (id, design_revision_id)
);

-- ======================================================================= I.4 hierarchy
CREATE TABLE sch.hier_block_def (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  name                 text NOT NULL CHECK (name ~ '^[A-Za-z][A-Za-z0-9_]{0,63}$'),
  sheet_ports          jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(sheet_ports) = 'array'),
  FOREIGN KEY (electrical_design_id, design_revision_id) REFERENCES sch.electrical_design(id, design_revision_id),
  UNIQUE (electrical_design_id, name),
  UNIQUE (id, electrical_design_id)
);

CREATE TABLE sch.hier_block_inst (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  block_def_id         uuid NOT NULL,
  parent_block_inst_id uuid,
  instance_path        text NOT NULL CHECK (instance_path ~ '^(/[A-Za-z][A-Za-z0-9_]{0,63}(\[[A-Za-z0-9_]{1,32}\])?){1,16}$'),
  design_object_id     uuid,
  design_object_kind   text CHECK (design_object_kind = 'DESIGN_OBJECT'),
  design_object_path   text,
  FOREIGN KEY (electrical_design_id, design_revision_id) REFERENCES sch.electrical_design(id, design_revision_id),
  FOREIGN KEY (block_def_id, electrical_design_id) REFERENCES sch.hier_block_def(id, electrical_design_id),
  FOREIGN KEY (parent_block_inst_id, electrical_design_id) REFERENCES sch.hier_block_inst(id, electrical_design_id),
  FOREIGN KEY (tenant_id, design_object_id, design_object_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id) ON DELETE SET NULL (design_object_id, design_object_kind),
  CHECK ((design_object_id IS NULL) = (design_object_kind IS NULL)),
  CHECK (design_object_id IS NULL OR design_object_path IS NOT NULL),
  UNIQUE (electrical_design_id, instance_path),
  UNIQUE (id, electrical_design_id)
);

CREATE TABLE sch.sheet (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  block_def_id         uuid NOT NULL,
  page_no              integer NOT NULL CHECK (page_no BETWEEN 1 AND 999),
  title                text NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
  FOREIGN KEY (block_def_id, electrical_design_id) REFERENCES sch.hier_block_def(id, electrical_design_id),
  FOREIGN KEY (electrical_design_id, design_revision_id) REFERENCES sch.electrical_design(id, design_revision_id),
  UNIQUE (block_def_id, page_no)
);

-- ======================================================================= I.2 net classes and power domains
CREATE TABLE sch.net_class (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  name                 text NOT NULL CHECK (name ~ '^[A-Za-z][A-Za-z0-9_.-]{0,63}$'),
  -- at most 16 nested levels and 64 KiB (PR-S6-SCH-014: a deeper value made every read of the design fail)
  rules                jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(rules) = 'object' AND octet_length(rules::text) <= 65536
                         AND NOT jsonb_path_exists(rules, 'strict $.**{16 to last} ? (@.type() == "object" || @.type() == "array")')),
  FOREIGN KEY (electrical_design_id, design_revision_id) REFERENCES sch.electrical_design(id, design_revision_id),
  UNIQUE (electrical_design_id, name),
  UNIQUE (id, electrical_design_id)
);

-- v_nom NULL, voltage_class NULL, isolation_group NULL: UNKNOWN (never defaulted; the checks report it)
CREATE TABLE sch.power_domain (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  name                 text NOT NULL CHECK (name ~ '^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$'),
  v_nom                double precision CHECK (v_nom IS NULL OR (v_nom <> 'NaN' AND v_nom NOT IN ('Infinity','-Infinity'))),
  voltage_class        text CHECK (voltage_class IN ('HV','LV')),
  isolation_group      text CHECK (isolation_group ~ '^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$'),
  reference_net_id     uuid,
  supply_net_id        uuid,
  FOREIGN KEY (electrical_design_id, design_revision_id) REFERENCES sch.electrical_design(id, design_revision_id),
  UNIQUE (electrical_design_id, name),
  UNIQUE (id, electrical_design_id)
);

-- ======================================================================= MM-09.04 nets (CONTENT, kind SCH_NET)
CREATE TABLE sch.net (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'SCH_NET' CHECK (kind = 'SCH_NET'),
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  -- "/" allowed (KiCad hierarchical names, topology paths), but no "//", no final "/" or "/members", no "." or ".."
  -- segment (S6SCH-N-20, PR-S6-SCH-016)
  name                 text NOT NULL CHECK (name ~ '^[A-Za-z0-9_+/~.#\[\]-]{1,128}$' AND name !~ '(//|/$|/members$|(^|/)\.{1,2}(/|$))'),
  net_class_id         uuid,
  power_domain_id      uuid,
  -- I.5 realisation: the topology net (registry kind NET_INSTANCE) and its path at the time it was set
  topology_net_id      uuid,
  topology_net_kind    text CHECK (topology_net_kind = 'NET_INSTANCE'),
  topology_net_path    text,
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (electrical_design_id, design_revision_id) REFERENCES sch.electrical_design(id, design_revision_id),
  FOREIGN KEY (net_class_id, electrical_design_id) REFERENCES sch.net_class(id, electrical_design_id),
  FOREIGN KEY (power_domain_id, electrical_design_id) REFERENCES sch.power_domain(id, electrical_design_id),
  FOREIGN KEY (tenant_id, topology_net_id, topology_net_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id) ON DELETE SET NULL (topology_net_id, topology_net_kind),
  CHECK ((topology_net_id IS NULL) = (topology_net_kind IS NULL)),
  CHECK (topology_net_id IS NULL OR topology_net_path IS NOT NULL),
  UNIQUE (electrical_design_id, name),                         -- I.3 "Unique name per design"
  UNIQUE (id, electrical_design_id)
);
ALTER TABLE sch.power_domain ADD FOREIGN KEY (reference_net_id, electrical_design_id)
  REFERENCES sch.net(id, electrical_design_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE sch.power_domain ADD FOREIGN KEY (supply_net_id, electrical_design_id)
  REFERENCES sch.net(id, electrical_design_id) DEFERRABLE INITIALLY DEFERRED;

-- ======================================================================= symbols, pins, membership (CONTENT)
CREATE TABLE sch.symbol_instance (
  tenant_id             uuid NOT NULL,
  id                    uuid PRIMARY KEY,
  kind                  text NOT NULL DEFAULT 'SYMBOL_INSTANCE' CHECK (kind = 'SYMBOL_INSTANCE'),
  design_revision_id    uuid NOT NULL,
  electrical_design_id  uuid NOT NULL,
  block_inst_id         uuid,
  refdes                text NOT NULL CHECK (refdes ~ '^[A-Z]{1,4}[1-9][0-9]{0,4}$'),
  symbol_ref            text NOT NULL
                        CHECK (symbol_ref ~ '^[a-z][a-z0-9_]*(\.[a-z0-9_]+)*@(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*):[A-Z][A-Z0-9_]{0,63}$'),
  component_revision_id uuid,
  unit                  integer NOT NULL DEFAULT 1 CHECK (unit BETWEEN 1 AND 64),
  dnp                   boolean NOT NULL DEFAULT false,
  design_object_id      uuid,
  design_object_kind    text CHECK (design_object_kind = 'DESIGN_OBJECT'),
  design_object_path    text,
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (electrical_design_id, design_revision_id) REFERENCES sch.electrical_design(id, design_revision_id),
  FOREIGN KEY (block_inst_id, electrical_design_id) REFERENCES sch.hier_block_inst(id, electrical_design_id),
  -- I.3: a component revision must provide a pin map for (component revision, symbol definition)
  CONSTRAINT symbol_instance_pin_map_fkey FOREIGN KEY (tenant_id, component_revision_id, symbol_ref)
      REFERENCES comp.pin_map(tenant_id, component_revision_id, symbol_ref),
  FOREIGN KEY (tenant_id, design_object_id, design_object_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id) ON DELETE SET NULL (design_object_id, design_object_kind),
  CHECK ((design_object_id IS NULL) = (design_object_kind IS NULL)),
  CHECK (design_object_id IS NULL OR design_object_path IS NOT NULL),
  -- I.3 "Refdes unique per electrical design (excluding units of the same part)"
  CONSTRAINT symbol_instance_refdes_unit_key UNIQUE (electrical_design_id, refdes, unit),
  UNIQUE (id, electrical_design_id),
  UNIQUE (id, design_revision_id)
);

-- the units of one refdes are one part: same symbol, component revision, DNP flag and realised position. Checked at
-- commit (deferred), so one statement may re-bind every unit of a part; SECURITY DEFINER (owner peep_owner, RLS still
-- applies with the session tenant) because the commit may run under another module's role (the revision copy).
CREATE FUNCTION sch.tr_refdes_one_part() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, sch AS $$
DECLARE n integer;
BEGIN
  SELECT count(DISTINCT (s.symbol_ref, s.component_revision_id, s.dnp, s.design_object_path)) INTO n
    FROM sch.symbol_instance s WHERE s.electrical_design_id = NEW.electrical_design_id AND s.refdes = NEW.refdes;
  IF n > 1 THEN
    PERFORM platform.raise_code('REFDES_CONFLICT',
      format('refdes %s is another part in this electrical design (only units of one part share a refdes)', NEW.refdes));
  END IF;
  RETURN NULL;
END $$;

CREATE TABLE sch.pin_instance (
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  symbol_instance_id   uuid NOT NULL,
  pin_number           text NOT NULL CHECK (pin_number ~ '^[A-Za-z0-9_+-]{1,16}$'),
  pin_name             text NOT NULL CHECK (length(pin_name) BETWEEN 1 AND 64),
  electrical_type      text NOT NULL CHECK (electrical_type IN ('INPUT','OUTPUT','BIDIRECTIONAL','TRISTATE','PASSIVE',
                         'POWER_IN','POWER_OUT','OPEN_COLLECTOR','OPEN_EMITTER','NO_CONNECT','ANALOG_IN','ANALOG_OUT',
                         'UNSPECIFIED')),
  functional_role      text CHECK (functional_role ~ '^[A-Z][A-Z0-9_]{0,31}$'),
  topology_terminal    text CHECK (topology_terminal ~ '^[A-Za-z][A-Za-z0-9_]{0,63}$'),
  PRIMARY KEY (symbol_instance_id, pin_number),
  FOREIGN KEY (symbol_instance_id, electrical_design_id) REFERENCES sch.symbol_instance(id, electrical_design_id)
      ON DELETE CASCADE,
  UNIQUE (symbol_instance_id, pin_number, electrical_design_id)
);

-- M_data: PK (symbol_instance_id, pin_number) — a pin is on at most one net (mirror of T-1)
CREATE TABLE sch.net_member (
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  net_id               uuid NOT NULL,
  symbol_instance_id   uuid NOT NULL,
  pin_number           text NOT NULL,
  CONSTRAINT net_member_pkey PRIMARY KEY (symbol_instance_id, pin_number),
  FOREIGN KEY (net_id, electrical_design_id) REFERENCES sch.net(id, electrical_design_id) ON DELETE CASCADE,
  FOREIGN KEY (symbol_instance_id, pin_number, electrical_design_id)
      REFERENCES sch.pin_instance(symbol_instance_id, pin_number, electrical_design_id) ON DELETE CASCADE
);
CREATE INDEX ix_sch_net_member_net ON sch.net_member (net_id);

CREATE TABLE sch.no_connect (
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  symbol_instance_id   uuid NOT NULL,
  pin_number           text NOT NULL,
  reason               text NOT NULL CHECK (length(btrim(reason)) BETWEEN 1 AND 500),
  actor_id             uuid NOT NULL,
  PRIMARY KEY (symbol_instance_id, pin_number),
  FOREIGN KEY (symbol_instance_id, pin_number, electrical_design_id)
      REFERENCES sch.pin_instance(symbol_instance_id, pin_number, electrical_design_id) ON DELETE CASCADE
);

-- I.3 sch.no_connect: "Pin must not be in net_member" (and a declared pin is not connected later)
CREATE FUNCTION sch.tr_no_connect_exclusive() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform, sch AS $$
BEGIN
  IF TG_TABLE_NAME = 'no_connect' THEN
    PERFORM 1 FROM sch.net_member m WHERE m.symbol_instance_id = NEW.symbol_instance_id AND m.pin_number = NEW.pin_number;
    IF FOUND THEN
      PERFORM platform.raise_code('PIN_ALREADY_CONNECTED',
        format('pin %s of symbol %s is on a net; a no-connect pin must not be', NEW.pin_number, NEW.symbol_instance_id));
    END IF;
  ELSE
    PERFORM 1 FROM sch.no_connect n WHERE n.symbol_instance_id = NEW.symbol_instance_id AND n.pin_number = NEW.pin_number;
    IF FOUND THEN
      PERFORM platform.raise_code('PIN_DECLARED_NO_CONNECT',
        format('pin %s of symbol %s is declared no-connect', NEW.pin_number, NEW.symbol_instance_id));
    END IF;
  END IF;
  RETURN NEW;
END $$;

-- ======================================================================= I.6 isolation boundaries (CONTENT)
CREATE TABLE sch.isolation_boundary (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  group_a              text NOT NULL CHECK (group_a ~ '^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$'),
  group_b              text NOT NULL CHECK (group_b ~ '^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$'),
  required_insulation  text CHECK (required_insulation IN ('FUNCTIONAL','BASIC','SUPPLEMENTARY','REINFORCED','DOUBLE')),
  working_voltage      double precision CHECK (working_voltage IS NULL OR (working_voltage > 0
                         AND working_voltage <> 'Infinity')),
  FOREIGN KEY (electrical_design_id, design_revision_id) REFERENCES sch.electrical_design(id, design_revision_id),
  CHECK (group_a < group_b),
  UNIQUE (electrical_design_id, group_a, group_b),
  UNIQUE (id, electrical_design_id)
);

CREATE TABLE sch.isolation_barrier (
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  boundary_id          uuid NOT NULL,
  symbol_instance_id   uuid NOT NULL,
  PRIMARY KEY (boundary_id, symbol_instance_id),
  FOREIGN KEY (boundary_id, electrical_design_id) REFERENCES sch.isolation_boundary(id, electrical_design_id) ON DELETE CASCADE,
  FOREIGN KEY (symbol_instance_id, electrical_design_id) REFERENCES sch.symbol_instance(id, electrical_design_id) ON DELETE CASCADE
);

-- ======================================================================= EDA mapping and sync snapshot (S6-KICAD writes)
CREATE TABLE sch.sync_snapshot (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  native_hash          char(64) NOT NULL CHECK (native_hash ~ '^[0-9a-f]{64}$'),
  canonical_hash       char(64) NOT NULL CHECK (canonical_hash ~ '^[0-9a-f]{64}$'),
  created_at           timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (electrical_design_id, design_revision_id) REFERENCES sch.electrical_design(id, design_revision_id),
  UNIQUE (id, electrical_design_id)
);
ALTER TABLE sch.electrical_design ADD FOREIGN KEY (sync_snapshot_id, id)
  REFERENCES sch.sync_snapshot(id, electrical_design_id) DEFERRABLE INITIALLY DEFERRED;

CREATE TABLE sch.eda_mapping (
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  peep_entity_id       uuid NOT NULL,
  eda_object_uuid      text NOT NULL CHECK (length(eda_object_uuid) BETWEEN 1 AND 100),
  eda_kind             text NOT NULL CHECK (eda_kind ~ '^[A-Z][A-Z0-9_]{0,31}$'),
  eda_name             text CHECK (eda_name IS NULL OR length(eda_name) BETWEEN 1 AND 200),
  PRIMARY KEY (electrical_design_id, eda_object_uuid),         -- I.3 "Unique per (design, eda_object_uuid)"
  FOREIGN KEY (electrical_design_id, design_revision_id) REFERENCES sch.electrical_design(id, design_revision_id),
  FOREIGN KEY (peep_entity_id, design_revision_id) REFERENCES platform.entity(id, design_revision_id) ON DELETE CASCADE
);

-- ======================================================================= MM-09.06 native ERC results (RECORD)
CREATE TABLE sch.erc_result (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'ERC_RESULT' CHECK (kind = 'ERC_RESULT'),
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  tool                 text NOT NULL CHECK (length(tool) BETWEEN 1 AND 100),
  tool_version         text NOT NULL CHECK (length(tool_version) BETWEEN 1 AND 100),
  ruleset_version      text CHECK (ruleset_version IS NULL OR length(ruleset_version) BETWEEN 1 AND 100),  -- NULL = UNKNOWN
  artifact_id          uuid NOT NULL,
  sha256               char(64) NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
  source_name          text CHECK (source_name IS NULL OR length(source_name) BETWEEN 1 AND 255),
  status               text NOT NULL CHECK (status IN ('PASS','VIOLATIONS')),
  summary              jsonb NOT NULL CHECK (jsonb_typeof(summary) = 'object'),
  actor_id             uuid NOT NULL,
  created_at           timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (electrical_design_id, design_revision_id) REFERENCES sch.electrical_design(id, design_revision_id),
  FOREIGN KEY (tenant_id, artifact_id) REFERENCES wp2.artifact(tenant_id, id),
  UNIQUE (id, design_revision_id)
);

CREATE TABLE sch.erc_finding (
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  erc_result_id        uuid NOT NULL,
  seq                  integer NOT NULL CHECK (seq >= 1),
  code                 text NOT NULL CHECK (length(code) BETWEEN 1 AND 100),
  severity             text NOT NULL CHECK (severity IN ('ERROR','WARNING','EXCLUSION','INFO')),
  description          text NOT NULL CHECK (length(description) BETWEEN 1 AND 2000),
  location             jsonb NOT NULL CHECK (jsonb_typeof(location) = 'object'),
  waived_by            uuid,
  PRIMARY KEY (erc_result_id, seq),
  FOREIGN KEY (erc_result_id, design_revision_id) REFERENCES sch.erc_result(id, design_revision_id)
);

-- ======================================================================= MM-09.08 scaffolds (RECORD, DR-021)
CREATE TABLE sch.scaffold (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'SCH_SCAFFOLD' CHECK (kind = 'SCH_SCAFFOLD'),
  design_revision_id   uuid NOT NULL,
  electrical_design_id uuid NOT NULL,
  artifact_id          uuid NOT NULL,
  sha256               char(64) NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
  maturity             text NOT NULL DEFAULT 'GENERATED' CHECK (maturity = 'GENERATED'),
  review_status        text NOT NULL DEFAULT 'NOT_ELECTRICALLY_REVIEWED' CHECK (review_status = 'NOT_ELECTRICALLY_REVIEWED'),
  from_paths           text[] NOT NULL CHECK (cardinality(from_paths) BETWEEN 1 AND 200),
  actor_id             uuid NOT NULL,
  created_at           timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (electrical_design_id, design_revision_id) REFERENCES sch.electrical_design(id, design_revision_id),
  FOREIGN KEY (tenant_id, artifact_id) REFERENCES wp2.artifact(tenant_id, id)
);

-- ======================================================================= registry kinds
INSERT INTO platform.entity_kind VALUES
  ('ELECTRICAL_DESIGN', 'SCH', true, 'CONTENT', 'sch.electrical_design'),
  ('SCH_NET',           'SCH', true, 'CONTENT', 'sch.net'),
  ('SYMBOL_INSTANCE',   'SCH', true, 'CONTENT', 'sch.symbol_instance'),
  ('ERC_RESULT',        'SCH', true, 'RECORD',  'sch.erc_result'),
  ('SCH_SCAFFOLD',      'SCH', true, 'RECORD',  'sch.scaffold');

-- ======================================================================= triggers, RLS
DO $$
DECLARE t text; cls text;
BEGIN
  FOREACH t IN ARRAY ARRAY['sch.electrical_design','sch.hier_block_def','sch.hier_block_inst','sch.sheet',
                           'sch.net_class','sch.power_domain','sch.net','sch.symbol_instance','sch.pin_instance',
                           'sch.net_member','sch.no_connect','sch.isolation_boundary','sch.isolation_barrier',
                           'sch.sync_snapshot','sch.eda_mapping','sch.erc_result','sch.erc_finding','sch.scaffold'] LOOP
    cls := CASE WHEN t IN ('sch.erc_result','sch.erc_finding','sch.scaffold') THEN 'RECORD' ELSE 'CONTENT' END;
    EXECUTE format('CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr6_tenant_consistency()', t);
    EXECUTE format('CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr3_mutability(%L)', t, cls);
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION wp2.tr_package_immutable()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['sch.electrical_design','sch.net','sch.symbol_instance'] LOOP
    EXECUTE format('CREATE TRIGGER tr2_registry AFTER DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr2_delete_registry_row()', t);
  END LOOP;
END $$;
CREATE CONSTRAINT TRIGGER tr_refdes_one_part AFTER INSERT OR UPDATE ON sch.symbol_instance
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION sch.tr_refdes_one_part();
CREATE TRIGGER tr_no_connect_exclusive BEFORE INSERT OR UPDATE ON sch.no_connect FOR EACH ROW
  EXECUTE FUNCTION sch.tr_no_connect_exclusive();
CREATE TRIGGER tr_no_connect_exclusive BEFORE INSERT OR UPDATE ON sch.net_member FOR EACH ROW
  EXECUTE FUNCTION sch.tr_no_connect_exclusive();

-- ======================================================================= DR-021: a scaffold is never cited as evidence
-- I.10: "It cannot be cited as evidence until an electrical engineer completes and reviews it in the EDA tool and PEEP
-- has re-imported and checked it" — the re-imported design is a new electrical design state, never the scaffold
-- record, so a link that cites a scaffold (EVIDENCED_BY, VERIFIED_BY, SATISFIED_BY, either end) is refused for every
-- writer of wp2.trace_link, whatever service it goes through (LS-14).
CREATE FUNCTION sch.tr_scaffold_not_evidence() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  IF NEW.link_type IN ('EVIDENCED_BY','VERIFIED_BY','SATISFIED_BY')
     AND 'SCH_SCAFFOLD' IN (NEW.source_kind, NEW.target_kind) THEN
    PERFORM platform.raise_code('EVIDENCE_NOT_REVIEWED',
      format('a schematic scaffold is GENERATED and not electrically reviewed; it cannot be cited as evidence (%s, DR-021)',
             NEW.link_type));
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER tr_sch_scaffold_not_evidence BEFORE INSERT OR UPDATE ON wp2.trace_link FOR EACH ROW
  EXECUTE FUNCTION sch.tr_scaffold_not_evidence();

-- ======================================================================= privileges
GRANT USAGE ON SCHEMA platform, wp2 TO peep_sch;
GRANT EXECUTE ON FUNCTION platform.current_tenant(), platform.raise_code(text, text),
  platform.may_write_kind(text) TO peep_sch;
GRANT SELECT ON platform.entity_kind TO peep_sch;
GRANT SELECT, INSERT, DELETE ON platform.entity TO peep_sch;
GRANT USAGE ON SCHEMA sch TO peep_sch, peep_integrity;
GRANT SELECT, INSERT, UPDATE, DELETE ON sch.electrical_design, sch.hier_block_def, sch.hier_block_inst, sch.sheet,
  sch.net_class, sch.power_domain, sch.net, sch.symbol_instance, sch.pin_instance, sch.net_member, sch.no_connect,
  sch.isolation_boundary, sch.isolation_barrier, sch.sync_snapshot, sch.eda_mapping TO peep_sch;
GRANT SELECT, INSERT ON sch.erc_result, sch.erc_finding, sch.scaffold TO peep_sch;
GRANT SELECT ON ALL TABLES IN SCHEMA sch TO peep_integrity;
-- the trigger on wp2.trace_link runs as WP2's role: it reads nothing, it needs the schema only
GRANT USAGE ON SCHEMA sch TO peep_wp2;
GRANT EXECUTE ON FUNCTION sch.tr_scaffold_not_evidence() TO peep_wp2;

RESET ROLE;
