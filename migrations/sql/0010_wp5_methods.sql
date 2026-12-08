-- 0010 — WP5 method knowledge, analysis plan and method resolution; WP2 lockfile section C (task S2-METH, DR-055).
-- Sources: Part D D.3 (method package), D.11.1 (resolution modes); M_data wp5 tables and wp2.lockfile_method_pin;
-- GC-01 (section C = resolutions of the analysis plan; empty plan → empty C). Field sets beyond M_data: NEW (S2-METH).
-- Compatibility: EXPAND (new schema, tables and entity kinds; nothing existing changes). Forward-only (Rev 3.0 M.9).

SET ROLE peep_owner;

CREATE SCHEMA wp5;

-- ======================================================================= knowledge: method versions (D.3)
CREATE TABLE wp5.method_version (
  id                 uuid PRIMARY KEY,
  scope              text NOT NULL CHECK (scope IN ('SYSTEM','TENANT')),
  tenant_id          uuid,
  package_version_id uuid NOT NULL REFERENCES wp2.package_version(id),
  method_key         text NOT NULL CHECK (method_key ~ '^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$'),
  semver             text NOT NULL CHECK (semver ~ '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$'),
  status             text NOT NULL CHECK (status IN ('DRAFT','PUBLISHED','DEPRECATED','RETIRED')),
  kind               text NOT NULL,
  fidelity           text NOT NULL CHECK (fidelity IN ('L0','L1','L2','L3','L4','L5','L6')),   -- DR-015
  object_type        text NOT NULL,
  manifest           jsonb NOT NULL,
  method_hash        char(64) NOT NULL CHECK (method_hash ~ '^[0-9a-f]{64}$'),
  CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL)),
  UNIQUE NULLS NOT DISTINCT (tenant_id, method_key, semver),
  UNIQUE (id, package_version_id)
);
CREATE TRIGGER tr05_scope BEFORE INSERT ON wp5.method_version FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp5.method_version FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp5.method_version FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp5.method_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp5.method_version FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp5.method_version FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp5.method_version FOR INSERT TO peep_wp5 WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp5.method_version FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

-- ======================================================================= content: analysis plan and resolutions
-- One analysis the engineer asked for, on one instantiated stage (DR-055 item 3).
CREATE TABLE wp5.analysis_request (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  kind               text NOT NULL DEFAULT 'ANALYSIS_REQUEST' CHECK (kind = 'ANALYSIS_REQUEST'),
  design_revision_id uuid NOT NULL,
  stage_path         text NOT NULL,
  analysis_key       text NOT NULL CHECK (analysis_key ~ '^[A-Z][A-Z0-9_]*$'),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  UNIQUE (design_revision_id, stage_path, analysis_key),
  UNIQUE (id, design_revision_id)
);

-- The method that answers one requested analysis, and why (D.11.1).
CREATE TABLE wp5.method_resolution (
  tenant_id           uuid NOT NULL,
  id                  uuid PRIMARY KEY,
  kind                text NOT NULL DEFAULT 'METHOD_RESOLUTION' CHECK (kind = 'METHOD_RESOLUTION'),
  design_revision_id  uuid NOT NULL,
  analysis_request_id uuid NOT NULL,
  method_version_id   uuid NOT NULL REFERENCES wp5.method_version(id),
  resolution_mode     text NOT NULL CHECK (resolution_mode IN ('FIXED_BY_TOPOLOGY','AUTO_SINGLE_CANDIDATE','ENGINEER_SELECTED')),
  candidate_set_hash  char(64) NOT NULL CHECK (candidate_set_hash ~ '^[0-9a-f]{64}$'),
  selected_by         uuid,
  CHECK ((resolution_mode = 'ENGINEER_SELECTED') = (selected_by IS NOT NULL)),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (analysis_request_id, design_revision_id) REFERENCES wp5.analysis_request(id, design_revision_id) ON DELETE CASCADE,
  UNIQUE (analysis_request_id),
  UNIQUE (id, design_revision_id)
);

-- registry kinds (S1 §6.2), after their tables (entity_kind.table_name is a regclass)
INSERT INTO platform.entity_kind VALUES
  ('ANALYSIS_REQUEST',  'WP5', true, 'CONTENT', 'wp5.analysis_request'),
  ('METHOD_RESOLUTION', 'WP5', true, 'CONTENT', 'wp5.method_resolution');

-- ======================================================================= WP2 lockfile section C (M_data)
CREATE TABLE wp2.lockfile_method_pin (
  tenant_id              uuid NOT NULL,
  design_revision_id     uuid NOT NULL,
  method_resolution_id   uuid NOT NULL,
  method_resolution_kind text NOT NULL DEFAULT 'METHOD_RESOLUTION' CHECK (method_resolution_kind = 'METHOD_RESOLUTION'),
  binding_key            text NOT NULL CHECK (binding_key ~ '^.+::[A-Z][A-Z0-9_]*$'),
  method_version_id      uuid NOT NULL,
  package_version_id     uuid NOT NULL,
  method_hash            char(64) NOT NULL CHECK (method_hash ~ '^[0-9a-f]{64}$'),
  resolution_mode        text NOT NULL CHECK (resolution_mode IN ('FIXED_BY_TOPOLOGY','AUTO_SINGLE_CANDIDATE','ENGINEER_SELECTED')),
  PRIMARY KEY (design_revision_id, method_resolution_id),
  UNIQUE (design_revision_id, binding_key),
  FOREIGN KEY (tenant_id, method_resolution_id, method_resolution_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id) ON DELETE CASCADE,
  FOREIGN KEY (method_version_id, package_version_id) REFERENCES wp5.method_version(id, package_version_id),
  -- a C pin is covered by an A pin of its package (as B, S1 §6.4)
  FOREIGN KEY (tenant_id, design_revision_id, package_version_id)
      REFERENCES wp2.lockfile_package_pin(tenant_id, design_revision_id, package_version_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id)
);

-- ======================================================================= triggers, RLS, privileges
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['wp5.analysis_request','wp5.method_resolution','wp2.lockfile_method_pin'] LOOP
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
  FOREACH t IN ARRAY ARRAY['wp5.analysis_request','wp5.method_resolution'] LOOP
    EXECUTE format('CREATE TRIGGER tr2_registry AFTER DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr2_delete_registry_row()', t);
  END LOOP;
END $$;
CREATE TRIGGER tr07_ref BEFORE INSERT OR UPDATE ON wp5.method_resolution FOR EACH ROW EXECUTE FUNCTION
  wp4a.tr_instance_knowledge_ref('method_version_id:wp5.method_version');
CREATE TRIGGER tr07_ref BEFORE INSERT OR UPDATE ON wp2.lockfile_method_pin FOR EACH ROW EXECUTE FUNCTION
  wp4a.tr_instance_knowledge_ref('method_version_id:wp5.method_version');
CREATE TRIGGER tr07_knowledge_ref BEFORE INSERT OR UPDATE ON wp2.lockfile_method_pin
  FOR EACH ROW EXECUTE FUNCTION platform.tr_knowledge_ref('package_version_id');

GRANT USAGE ON SCHEMA wp5 TO peep_wp2, peep_wp3, peep_wp4a, peep_wp5, peep_ai, peep_release, peep_integrity;
GRANT SELECT ON wp5.method_version TO peep_wp2, peep_wp3, peep_wp4a, peep_wp5, peep_ai, peep_release, peep_integrity;
GRANT INSERT ON wp5.method_version TO peep_wp5, peep_release;
-- WP5 writes its plan and resolutions; others use WP5's port (CLAUDE.md module ownership)
GRANT SELECT, INSERT, UPDATE, DELETE ON wp5.analysis_request, wp5.method_resolution TO peep_wp5;
GRANT SELECT ON wp5.analysis_request, wp5.method_resolution TO peep_integrity;
-- WP2 owns section C; WP5 pins through WP2's lockfile port
GRANT SELECT, INSERT, UPDATE, DELETE ON wp2.lockfile_method_pin TO peep_wp2;
GRANT SELECT ON wp2.lockfile_method_pin TO peep_integrity;

RESET ROLE;
