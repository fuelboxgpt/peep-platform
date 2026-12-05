-- 0004 — WP3 parameters: definitions, operating contexts, parameter instances, proposals (task CL-11d)
-- Compatibility: EXPAND (new schema and tables only). Forward-only (Rev 3.0 M.9).
-- Sources: S1 Rev 0.2 §4.5, §6.2–6.4 (DDL), Rev 1.1 ID-5, §8.3, §9.2, §9.4, §17.3; GB-01…GB-04; N-01, N-12.
-- Requirement IDs refer to tasks/CL-11d/TASK_PACKET.md.

DO $$
DECLARE bad text;
BEGIN
  SELECT string_agg(rolname, ', ') INTO bad FROM pg_roles
   WHERE rolname LIKE 'peep\_%' AND (rolsuper OR rolcreaterole OR rolcreatedb
         OR (rolbypassrls AND rolname <> 'peep_integrity') OR (rolname = 'peep_integrity' AND rolcanlogin));
  IF bad IS NOT NULL THEN
    RAISE EXCEPTION 'MIGRATION_ROLE_UNSAFE: roles % have unsafe attributes', bad;
  END IF;
END $$;

SET ROLE peep_owner;
CREATE SCHEMA wp3;

-- ======================================================================= definitions (R-01): published knowledge
CREATE TABLE wp3.parameter_definition_version (
  id                   uuid PRIMARY KEY,
  scope                text NOT NULL CHECK (scope IN ('SYSTEM','TENANT')),
  tenant_id            uuid,
  package_version_id   uuid NOT NULL REFERENCES wp2.package_version(id),
  key                  text NOT NULL,
  bindable_kind        text NOT NULL CHECK (bindable_kind IN ('DESIGN_OBJECT','PORT_INSTANCE','NET_INSTANCE')),
  applies_to           jsonb NOT NULL CHECK (jsonb_typeof(applies_to) = 'array' AND jsonb_array_length(applies_to) > 0),
  quantity_identity    text NOT NULL,
  unit                 text NOT NULL DEFAULT '',
  value_forms          jsonb NOT NULL,
  enum_values          jsonb,
  contexts             jsonb NOT NULL,
  behaviour            text NOT NULL CHECK (behaviour IN ('INPUT','DERIVED','DESIGN_VARIABLE','CONSTRAINT','MEASURED')),
  configurability      text NOT NULL CHECK (configurability IN ('FIXED','SELECTABLE','ENTERED','NOT_SETTABLE')),
  content              jsonb NOT NULL,
  CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL)),
  UNIQUE (package_version_id, key),
  UNIQUE (id, bindable_kind)                                     -- S1 §6.4: the definition declares its bindable type
);

CREATE TABLE wp3.operating_variable (                           -- N-12: variables an operating context may carry
  scope                text NOT NULL CHECK (scope IN ('SYSTEM','TENANT')),
  tenant_id            uuid,
  package_version_id   uuid NOT NULL REFERENCES wp2.package_version(id),
  name                 text NOT NULL CHECK (name ~ '^[a-z][a-z0-9_]*$'),
  CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL)),
  PRIMARY KEY (package_version_id, name)
);

-- Scope copied from the package; written only by the transaction that published a PARAMETER package
CREATE FUNCTION wp3.tr_scope_from_package() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE s text; t uuid; ptype text; same_tx boolean;
BEGIN
  SELECT scope, tenant_id, package_type, (xmin::text = pg_current_xact_id()::text::xid::text)
    INTO s, t, ptype, same_tx
    FROM wp2.package_version WHERE id = NEW.package_version_id;
  IF s IS NULL OR (s = 'TENANT' AND t IS DISTINCT FROM platform.current_tenant())
     OR (s = 'SYSTEM' AND NOT pg_has_role(session_user, 'peep_release', 'MEMBER') AND current_user <> 'peep_release'
         AND NOT (SELECT rolsuper FROM pg_roles WHERE rolname = session_user)) THEN
    PERFORM platform.raise_code('PACKAGE_SCHEMA_INVALID', format('%s row names an unknown package version', TG_TABLE_NAME));
  END IF;
  IF NOT same_tx THEN
    PERFORM platform.raise_code('PACKAGE_IMMUTABLE', format('package %s is published; its projection is closed', NEW.package_version_id));
  END IF;
  IF ptype <> 'PARAMETER' THEN
    PERFORM platform.raise_code('PACKAGE_SCHEMA_INVALID', format('a %s package cannot hold %s rows', ptype, TG_TABLE_NAME));
  END IF;
  NEW.scope := s;
  NEW.tenant_id := t;
  RETURN NEW;
END $$;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['wp3.parameter_definition_version','wp3.operating_variable'] LOOP
    EXECUTE format('CREATE TRIGGER tr05_scope BEFORE INSERT ON %s FOR EACH ROW EXECUTE FUNCTION wp3.tr_scope_from_package()', t);
    EXECUTE format('CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON %s FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable()', t);
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY k_read ON %s FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant())', t);
    EXECUTE format('CREATE POLICY k_write_tenant ON %s FOR INSERT TO peep_wp3 WITH CHECK (scope = ''TENANT'' AND tenant_id = platform.current_tenant())', t);
    EXECUTE format('CREATE POLICY k_write_system ON %s FOR INSERT TO peep_release WITH CHECK (scope = ''SYSTEM'' AND tenant_id IS NULL)', t);
  END LOOP;
END $$;

-- ======================================================================= operating contexts (R-02)
-- Envelopes group named points (Rev 1.1 §9.4). Registered CONTENT rows of the NEW kind OPERATING_ENVELOPE (R-08; N-62 revised
-- after CX-CL-11d-D-001: S1 names no kind for them).
CREATE TABLE wp3.operating_envelope (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'OPERATING_ENVELOPE' CHECK (kind = 'OPERATING_ENVELOPE'),   -- R-08 (CX-CL-11d-D-001)
  design_revision_id   uuid NOT NULL,
  key                  text NOT NULL CHECK (key ~ '^[A-Z][A-Z0-9_-]*$'),
  variables            jsonb NOT NULL DEFAULT '{}',
  FOREIGN KEY (tenant_id, id, kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  UNIQUE (design_revision_id, key),
  UNIQUE (id, design_revision_id)
);

CREATE TABLE wp3.operating_context (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'OPERATING_CONTEXT' CHECK (kind = 'OPERATING_CONTEXT'),
  design_revision_id   uuid NOT NULL,
  context_type         text NOT NULL CHECK (context_type IN ('DESIGN_WIDE','OPERATING_POINT','MODE_AGGREGATE',
                                                             'ENVELOPE_AGGREGATE','TEST_CONDITION','SOLVER_RESULT')),
  envelope_id          uuid,
  key                  text NOT NULL,                          -- 'ENV-INV-001/OP-008', 'DESIGN_WIDE'
  legacy_key           text,                                   -- 'OP-008' (never an identity)
  variables            jsonb NOT NULL DEFAULT '{}',            -- operating variables; undefined ones are "UNKNOWN"
  FOREIGN KEY (tenant_id, id, kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (envelope_id, design_revision_id) REFERENCES wp3.operating_envelope(id, design_revision_id),
  UNIQUE (design_revision_id, key),
  UNIQUE (design_revision_id, legacy_key),
  CHECK (context_type <> 'DESIGN_WIDE' OR (key = 'DESIGN_WIDE' AND envelope_id IS NULL AND legacy_key IS NULL))
);
CREATE UNIQUE INDEX ux_one_design_wide ON wp3.operating_context (design_revision_id) WHERE context_type = 'DESIGN_WIDE';

-- ======================================================================= proposals (R-07)
-- Which value columns a value form may use (N-73 revised after CX-CL-11d-D-002). UNKNOWN rows carry none (separate CHECK).
CREATE FUNCTION wp3.value_columns_match(form text, num numeric, lo numeric, hi numeric, b boolean, e text, s jsonb, a uuid)
  RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE form
    WHEN 'SCALAR'     THEN num_nonnulls(lo, hi, b, e, s, a) = 0
    WHEN 'INTERVAL'   THEN num_nonnulls(num, b, e, s, a) = 0
    WHEN 'BOOLEAN'    THEN num_nonnulls(num, lo, hi, e, s, a) = 0
    WHEN 'ENUM'       THEN num_nonnulls(num, lo, hi, b, s, a) = 0
    WHEN 'STRUCTURED' THEN num_nonnulls(num, lo, hi, b, e, a) = 0
    WHEN 'ARTIFACT'   THEN num_nonnulls(num, lo, hi, b, e, s) = 0
    ELSE false END $$;

CREATE TABLE wp3.parameter_proposal (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'PARAMETER_PROPOSAL' CHECK (kind = 'PARAMETER_PROPOSAL'),
  design_revision_id   uuid NOT NULL,
  bindable_id          uuid NOT NULL,
  bindable_kind        text NOT NULL CHECK (bindable_kind IN ('DESIGN_OBJECT','PORT_INSTANCE','NET_INSTANCE')),
  definition_version_id uuid NOT NULL,
  context_id           uuid NOT NULL,
  context_kind         text NOT NULL DEFAULT 'OPERATING_CONTEXT' CHECK (context_kind = 'OPERATING_CONTEXT'),
  value_form           text NOT NULL CHECK (value_form IN ('SCALAR','INTERVAL','BOOLEAN','ENUM','STRUCTURED','ARTIFACT')),
  num numeric, lo numeric, hi numeric, bool_val boolean, enum_val text, unit text,
  rationale            text NOT NULL CHECK (length(btrim(rationale)) > 0),
  citations            jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(citations) = 'array'),
  proposer_id          uuid NOT NULL,
  proposer_kind        text NOT NULL CHECK (proposer_kind IN ('USER','AI','SERVICE')),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, bindable_id, bindable_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, context_id, context_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (definition_version_id, bindable_kind) REFERENCES wp3.parameter_definition_version(id, bindable_kind),
  UNIQUE (id, design_revision_id),
  -- a proposal always carries a complete value of its form (CX-CL-11d-D-005); S1 proposals use four forms (N-86)
  CHECK (value_form IN ('SCALAR','INTERVAL','BOOLEAN','ENUM')),
  CHECK (value_form <> 'SCALAR' OR num IS NOT NULL),
  CHECK (value_form <> 'INTERVAL' OR (lo IS NOT NULL AND hi IS NOT NULL AND lo <= hi)),
  CHECK (value_form <> 'BOOLEAN' OR bool_val IS NOT NULL),
  CHECK (value_form <> 'ENUM' OR enum_val IS NOT NULL),
  CONSTRAINT proposal_value_columns_match_form CHECK (wp3.value_columns_match(value_form, num, lo, hi, bool_val, enum_val,
                                                                            NULL, NULL))
);

-- ======================================================================= parameter instances (R-03; S1 §6.4 DDL)
CREATE TABLE wp3.parameter_instance (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'PARAMETER_INSTANCE' CHECK (kind = 'PARAMETER_INSTANCE'),
  design_revision_id   uuid NOT NULL,
  bindable_id          uuid NOT NULL,
  bindable_kind        text NOT NULL CHECK (bindable_kind IN ('DESIGN_OBJECT','PORT_INSTANCE','NET_INSTANCE')),
  definition_version_id uuid NOT NULL,
  quantity_identity    text NOT NULL,                          -- copied from the definition (DUPLICATE_QUANTITY_BINDING)
  context_id           uuid NOT NULL,                          -- GB-03: DESIGN_WIDE is an explicit context row
  context_kind         text NOT NULL DEFAULT 'OPERATING_CONTEXT' CHECK (context_kind = 'OPERATING_CONTEXT'),
  behaviour            text NOT NULL CHECK (behaviour IN ('INPUT','DERIVED','DESIGN_VARIABLE','CONSTRAINT','MEASURED')),
  configurability      text NOT NULL CHECK (configurability IN ('FIXED','SELECTABLE','ENTERED','NOT_SETTABLE')),
  fixed_level          text CHECK (fixed_level IN ('PLATFORM','FAMILY','TOPOLOGY')),
  lock_stage           text NOT NULL CHECK (lock_stage IN ('NONE','PRODUCT_CONFIGURATION','REQUIREMENTS_BASELINE',
                                                         'ARCHITECTURE_SELECTION','DESIGN_FREEZE')),
  epistemic_status     text NOT NULL CHECK (epistemic_status IN ('UNKNOWN','ASSUMED','SPECIFIED','CALCULATED','SIMULATED',
                                                                 'MEASURED','VERIFIED')),
  provenance           text NOT NULL CHECK (length(btrim(provenance)) > 0),
  source_ref           text,
  value_form           text NOT NULL CHECK (value_form IN ('SCALAR','INTERVAL','BOOLEAN','ENUM','STRUCTURED','ARTIFACT')),
  num numeric, lo numeric, hi numeric, bool_val boolean, enum_val text,
  structured jsonb, artifact_ref uuid, unit text,
  missing_data_reason  text, override_reason text,
  derivation_run_id    uuid,
  derivation_run_kind  text CHECK (derivation_run_kind = 'CALCULATION_RUN'),
  adopted_from         uuid,
  adopting_actor_id    uuid,
  FOREIGN KEY (tenant_id, id, kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, bindable_id, bindable_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, context_id, context_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, derivation_run_id, derivation_run_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (definition_version_id, bindable_kind) REFERENCES wp3.parameter_definition_version(id, bindable_kind),
  FOREIGN KEY (adopted_from, design_revision_id) REFERENCES wp3.parameter_proposal(id, design_revision_id),
  CONSTRAINT uq_param_key UNIQUE (design_revision_id, bindable_id, definition_version_id, context_id),
  CHECK ((derivation_run_id IS NULL) = (derivation_run_kind IS NULL)),
  CHECK ((configurability = 'FIXED') = (fixed_level IS NOT NULL)),
  CHECK (epistemic_status <> 'UNKNOWN' OR (num_nonnulls(num, lo, hi, bool_val, enum_val, structured, artifact_ref) = 0
                                           AND missing_data_reason IS NOT NULL)),
  CHECK (epistemic_status = 'UNKNOWN' OR num_nonnulls(num, lo, hi, bool_val, enum_val, structured, artifact_ref) > 0),
  CHECK (behaviour NOT IN ('DERIVED','MEASURED') OR configurability = 'NOT_SETTABLE'),
  CHECK (behaviour <> 'DERIVED' OR epistemic_status IN ('UNKNOWN','CALCULATED','SIMULATED','VERIFIED','ASSUMED')),
  CHECK (behaviour <> 'DERIVED' OR epistemic_status = 'UNKNOWN' OR derivation_run_id IS NOT NULL
         OR (epistemic_status = 'ASSUMED' AND override_reason IS NOT NULL)),
  CHECK (provenance <> 'ADOPTED_PROPOSAL' OR (adopted_from IS NOT NULL AND adopting_actor_id IS NOT NULL)),
  CHECK (value_form <> 'INTERVAL' OR epistemic_status = 'UNKNOWN' OR (lo IS NOT NULL AND hi IS NOT NULL AND lo <= hi)),
  CHECK (value_form <> 'SCALAR' OR epistemic_status = 'UNKNOWN' OR num IS NOT NULL),
  CHECK (value_form <> 'ENUM' OR epistemic_status = 'UNKNOWN' OR enum_val IS NOT NULL),
  CHECK (value_form <> 'BOOLEAN' OR epistemic_status = 'UNKNOWN' OR bool_val IS NOT NULL),
  CHECK (value_form <> 'STRUCTURED' OR epistemic_status = 'UNKNOWN' OR structured IS NOT NULL),   -- CX-CL-11d-D-002
  CHECK (value_form <> 'ARTIFACT' OR epistemic_status = 'UNKNOWN' OR artifact_ref IS NOT NULL),
  -- exclusivity: only the form's own columns carry a value (CX-CL-11d-D-002, N-73)
  CONSTRAINT param_value_columns_match_form CHECK (wp3.value_columns_match(value_form, num, lo, hi, bool_val, enum_val,
                                                                         structured, artifact_ref))
);
CREATE INDEX ix_param_quantity ON wp3.parameter_instance (design_revision_id, context_id, quantity_identity);

-- ======================================================================= registry kinds (S1 §6.2; ids.KIND_INFO)
INSERT INTO platform.entity_kind VALUES
  ('OPERATING_ENVELOPE', 'WP3', true, 'CONTENT', 'wp3.operating_envelope'),
  ('OPERATING_CONTEXT',  'WP3', true, 'CONTENT', 'wp3.operating_context'),
  ('PARAMETER_INSTANCE', 'WP3', true, 'CONTENT', 'wp3.parameter_instance'),
  ('PARAMETER_PROPOSAL', 'WP3', true, 'RECORD',  'wp3.parameter_proposal');

-- ======================================================================= triggers, RLS, privileges
DO $$
DECLARE t text; cls text;
BEGIN
  FOREACH t IN ARRAY ARRAY['wp3.operating_envelope','wp3.operating_context','wp3.parameter_instance','wp3.parameter_proposal'] LOOP
    cls := CASE WHEN t = 'wp3.parameter_proposal' THEN 'RECORD' ELSE 'CONTENT' END;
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
  FOREACH t IN ARRAY ARRAY['wp3.operating_envelope','wp3.operating_context','wp3.parameter_instance'] LOOP
    EXECUTE format('CREATE TRIGGER tr2_registry AFTER DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr2_delete_registry_row()', t);
  END LOOP;
END $$;
CREATE TRIGGER tr07_ref BEFORE INSERT OR UPDATE ON wp3.parameter_instance FOR EACH ROW EXECUTE FUNCTION
  wp4a.tr_instance_knowledge_ref('definition_version_id:wp3.parameter_definition_version');
CREATE TRIGGER tr07_ref BEFORE INSERT OR UPDATE ON wp3.parameter_proposal FOR EACH ROW EXECUTE FUNCTION
  wp4a.tr_instance_knowledge_ref('definition_version_id:wp3.parameter_definition_version');

GRANT USAGE ON SCHEMA wp3 TO peep_wp2, peep_wp3, peep_wp4a, peep_wp5, peep_ai, peep_release, peep_integrity;
GRANT SELECT ON ALL TABLES IN SCHEMA wp3 TO peep_wp2, peep_wp3, peep_wp4a, peep_wp5, peep_ai, peep_release, peep_integrity;
GRANT INSERT ON wp3.parameter_definition_version, wp3.operating_variable TO peep_wp3, peep_release;
GRANT INSERT, UPDATE, DELETE ON wp3.operating_envelope, wp3.operating_context, wp3.parameter_instance TO peep_wp3;
GRANT INSERT ON wp3.parameter_proposal TO peep_wp3;            -- proposals are RECORD rows: insert only
-- N-01: AI identities read but never write WP3 values; proposals reach WP3 through its port
REVOKE INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA wp3 FROM peep_ai;

GRANT CREATE ON SCHEMA wp3 TO peep_integrity;
ALTER FUNCTION wp3.tr_scope_from_package() OWNER TO peep_integrity;
REVOKE CREATE ON SCHEMA wp3 FROM peep_integrity;

RESET ROLE;
