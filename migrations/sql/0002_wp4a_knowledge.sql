-- 0002 — WP4A topology knowledge tables (task CL-11b)
-- Compatibility: EXPAND (new schema only). Forward-only (Rev 3.0 M.9).
-- Sources: WP4A §5.1, §16.3, §17; S1 Rev 0.2 §6.4 (port tables); Part V.3 rules 1, 2, 4, 6; D.9 immutability.
-- Every knowledge row carries the publishing package's scope and tenant (set by trigger from package_version_id),
-- so RLS and the cross-tenant reference rule apply row by row. Requirement IDs refer to tasks/CL-11b/TASK_PACKET.md.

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
CREATE SCHEMA wp4a;


CREATE TABLE wp4a.topology_definition (
  id uuid PRIMARY KEY, scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  key text NOT NULL,
  conversion_function text NOT NULL CHECK (conversion_function IN ('AC_DC','DC_DC','DC_AC','AC_AC','DC_LINK')),
  family text NOT NULL,
  level_count smallint CHECK (level_count >= 2),
  isolation text NOT NULL CHECK (isolation IN ('NONE','GALVANIC')),
  power_flow_capability text NOT NULL CHECK (power_flow_capability IN ('UNI','BI')),
  UNIQUE NULLS NOT DISTINCT (tenant_id, key)
);
CREATE TABLE wp4a.topology_variant (
  id uuid PRIMARY KEY, scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  definition_id uuid NOT NULL REFERENCES wp4a.topology_definition(id),
  variant_key text NOT NULL CHECK (variant_key ~ '^[a-z0-9_]+$'),
  UNIQUE (definition_id, variant_key)
);
CREATE TABLE wp4a.object_type (
  id uuid PRIMARY KEY, scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  key text NOT NULL,
  kind text NOT NULL CHECK (kind IN ('LEAF','COMPOSITE')),
  is_switching_cell boolean NOT NULL DEFAULT false,
  is_isolation_barrier boolean NOT NULL DEFAULT false,
  content jsonb NOT NULL,                        -- full authored type (parameters, interlocks, labels)
  UNIQUE (package_version_id, key),
  UNIQUE (id, package_version_id)
);
CREATE TABLE wp4a.index_domain (
  id uuid PRIMARY KEY, scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  key text NOT NULL,
  kind text NOT NULL CHECK (kind IN ('ENUM','RANGE')),
  bound_to text,
  default_values jsonb,
  UNIQUE (package_version_id, key)
);
CREATE TABLE wp4a.topology_revision (
  id uuid PRIMARY KEY, scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  variant_id uuid NOT NULL REFERENCES wp4a.topology_variant(id),
  semver text NOT NULL CHECK (semver ~ '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$'),
  root_object_type_id uuid NOT NULL REFERENCES wp4a.object_type(id),
  state text NOT NULL DEFAULT 'PUBLISHED' CHECK (state IN ('DRAFT','PUBLISHED','DEPRECATED','RETIRED')),
  change_class text NOT NULL CHECK (change_class IN ('PATCH','MINOR','MAJOR')),
  structure_hash char(64) CHECK (structure_hash ~ '^[0-9a-f]{64}$'),
  content_hash char(64) CHECK (content_hash ~ '^[0-9a-f]{64}$'),
  operating_modes jsonb NOT NULL DEFAULT '[]',
  constraints jsonb NOT NULL DEFAULT '[]',
  method_bindings jsonb NOT NULL DEFAULT '[]',
  UNIQUE (variant_id, semver),
  UNIQUE (id, package_version_id),
  CHECK (state = 'DRAFT' OR (structure_hash IS NOT NULL AND content_hash IS NOT NULL))
);
CREATE TABLE wp4a.port_type (
  id uuid PRIMARY KEY, scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  key text NOT NULL CHECK (key ~ '^[A-Z][A-Z0-9_]*$'),
  members jsonb NOT NULL,
  UNIQUE (package_version_id, key),
  UNIQUE (id, package_version_id)
);
-- Both orders stored, plus each type with itself. A row may only be written by the package that defines one of
-- its two types (tr_compat_own_side), so no tenant can relate two foreign or SYSTEM types (PR-CL-11b-001).
CREATE TABLE wp4a.port_type_compatibility (
  scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  a_type_id uuid NOT NULL REFERENCES wp4a.port_type(id),
  b_type_id uuid NOT NULL REFERENCES wp4a.port_type(id),
  PRIMARY KEY (a_type_id, b_type_id)
);
CREATE TABLE wp4a.terminal_def (
  id uuid PRIMARY KEY, scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  object_type_id uuid NOT NULL,
  name text NOT NULL CHECK (name ~ '^[A-Za-z][A-Za-z0-9_]{0,63}$'),
  nature text NOT NULL CHECK (nature IN ('POWER','SIGNAL','THERMAL')),
  domain_kind text,
  direction text CHECK (direction IN ('IN','OUT','BIDIR','PASSIVE')),   -- NULL = not stated; never defaulted (N-40)
  required boolean NOT NULL DEFAULT true,
  is_boundary boolean NOT NULL DEFAULT false,
  index_domain_id uuid REFERENCES wp4a.index_domain(id),       -- one terminal per value, e.g. AC[p]
  reference_terminal_id uuid,
  internal_tie_to_id uuid,
  isolation_group text,
  FOREIGN KEY (object_type_id, package_version_id) REFERENCES wp4a.object_type(id, package_version_id),
  -- a reference or Kelvin tie names a terminal of the same type (PR-CL-11b-003)
  FOREIGN KEY (reference_terminal_id, object_type_id) REFERENCES wp4a.terminal_def(id, object_type_id),
  FOREIGN KEY (internal_tie_to_id, object_type_id) REFERENCES wp4a.terminal_def(id, object_type_id),
  UNIQUE (object_type_id, name),
  UNIQUE (id, object_type_id)
);
CREATE TABLE wp4a.slot_def (
  id uuid PRIMARY KEY, scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  parent_type_id uuid NOT NULL,
  slot_name text NOT NULL CHECK (slot_name ~ '^[A-Za-z][A-Za-z0-9_]{0,63}$'),
  child_type_id uuid NOT NULL REFERENCES wp4a.object_type(id),
  component_role text,
  index_domain_id uuid REFERENCES wp4a.index_domain(id),
  min_count smallint NOT NULL DEFAULT 1,
  max_count smallint NOT NULL DEFAULT 1,
  applicability jsonb,                                         -- neutral AST (OD-01a)
  ordinal smallint NOT NULL,
  FOREIGN KEY (parent_type_id, package_version_id) REFERENCES wp4a.object_type(id, package_version_id),
  UNIQUE (parent_type_id, slot_name),
  UNIQUE (parent_type_id, ordinal),
  UNIQUE (id, parent_type_id),
  UNIQUE (id, parent_type_id, child_type_id),
  CHECK (parent_type_id <> child_type_id),
  CHECK (min_count >= 0 AND max_count >= min_count)
);
CREATE TABLE wp4a.port_def (
  id uuid PRIMARY KEY, scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  object_type_id uuid NOT NULL,
  name text NOT NULL CHECK (name ~ '^[A-Za-z][A-Za-z0-9_]{0,63}$'),
  port_type_id uuid NOT NULL REFERENCES wp4a.port_type(id),
  index_domain_id uuid REFERENCES wp4a.index_domain(id),
  power_flow text CHECK (power_flow IN ('IN','OUT','BIDIR')),
  FOREIGN KEY (object_type_id, package_version_id) REFERENCES wp4a.object_type(id, package_version_id),
  UNIQUE (object_type_id, name),
  UNIQUE (id, object_type_id),
  UNIQUE (id, port_type_id)
);
CREATE TABLE wp4a.port_def_terminal (
  scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  port_def_id uuid NOT NULL,
  owner_type_id uuid NOT NULL,                               -- the port's object type
  member_role text NOT NULL,
  member_slot_def_id uuid,                                   -- NULL = terminal of the port's own object (GC-04)
  member_slot_index_expr text,                               -- index variable or literal of the member slot
  member_object_type_id uuid NOT NULL,                       -- type that owns the terminal
  terminal_def_id uuid NOT NULL,
  terminal_index_expr text,                                  -- index variable or literal of an indexed terminal
  PRIMARY KEY (port_def_id, member_role),
  -- the terminal belongs to the member's type, and the member slot belongs to the port's type (PR-CL-11b-016)
  FOREIGN KEY (port_def_id, owner_type_id) REFERENCES wp4a.port_def(id, object_type_id),
  FOREIGN KEY (member_slot_def_id, owner_type_id, member_object_type_id)
      REFERENCES wp4a.slot_def(id, parent_type_id, child_type_id),
  FOREIGN KEY (terminal_def_id, member_object_type_id) REFERENCES wp4a.terminal_def(id, object_type_id),
  CHECK (member_slot_def_id IS NOT NULL OR member_object_type_id = owner_type_id),
  CHECK ((member_slot_def_id IS NULL) = (member_slot_index_expr IS NULL) OR member_slot_def_id IS NOT NULL)
);
CREATE TABLE wp4a.net_def (
  id uuid PRIMARY KEY, scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  composite_type_id uuid NOT NULL,
  name_pattern text NOT NULL,
  index_variable text,
  index_domain_id uuid REFERENCES wp4a.index_domain(id),
  domain_kind text NOT NULL,
  expected_potential text CHECK (expected_potential IN ('P','N','NP','SWITCHING','FLOATING')),
  applicability jsonb,
  FOREIGN KEY (composite_type_id, package_version_id) REFERENCES wp4a.object_type(id, package_version_id),
  UNIQUE (composite_type_id, name_pattern),
  UNIQUE (id, composite_type_id),
  CHECK ((index_variable IS NULL) = (index_domain_id IS NULL))
);
CREATE TABLE wp4a.net_def_member (
  id uuid PRIMARY KEY, scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  net_def_id uuid NOT NULL,
  composite_type_id uuid NOT NULL,
  slot_def_id uuid,                                           -- NULL = boundary terminal of the composite itself
  slot_index_expr text,                                       -- 'p', '*' or a literal; NULL for single slots
  member_object_type_id uuid NOT NULL,
  terminal_def_id uuid NOT NULL,
  terminal_index_expr text,
  ordinal smallint NOT NULL,
  UNIQUE (net_def_id, ordinal),
  FOREIGN KEY (net_def_id, composite_type_id) REFERENCES wp4a.net_def(id, composite_type_id),
  FOREIGN KEY (slot_def_id, composite_type_id, member_object_type_id)
      REFERENCES wp4a.slot_def(id, parent_type_id, child_type_id),
  FOREIGN KEY (terminal_def_id, member_object_type_id) REFERENCES wp4a.terminal_def(id, object_type_id),
  CHECK (slot_def_id IS NOT NULL OR member_object_type_id = composite_type_id)
);
CREATE TABLE wp4a.switching_state_def (
  id uuid PRIMARY KEY, scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  cell_type_id uuid NOT NULL,
  state_key text NOT NULL,
  class text NOT NULL CHECK (class IN ('VALID','TRANSITIONAL','PROHIBITED')),
  hazard text CHECK (hazard IN ('SHOOT_THROUGH','DC_CAPACITOR_SHORT','UNEQUAL_VOLTAGE_SHARING','UNDEFINED_OUTPUT')),
  gate_vector jsonb NOT NULL,
  output_connection text,
  conduction_paths jsonb NOT NULL DEFAULT '{}',
  FOREIGN KEY (cell_type_id, package_version_id) REFERENCES wp4a.object_type(id, package_version_id),
  UNIQUE (cell_type_id, state_key),
  CHECK ((class = 'PROHIBITED') = (hazard IS NOT NULL)),                        -- R-10
  CHECK (class = 'PROHIBITED' OR output_connection IS NOT NULL)                -- N-31
);
CREATE TABLE wp4a.state_transition (
  id uuid PRIMARY KEY, scope text NOT NULL, tenant_id uuid, package_version_id uuid NOT NULL,
  cell_type_id uuid NOT NULL,
  from_state text NOT NULL, to_state text NOT NULL,
  sequence jsonb NOT NULL,
  FOREIGN KEY (cell_type_id, package_version_id) REFERENCES wp4a.object_type(id, package_version_id),
  FOREIGN KEY (cell_type_id, from_state) REFERENCES wp4a.switching_state_def(cell_type_id, state_key),
  FOREIGN KEY (cell_type_id, to_state) REFERENCES wp4a.switching_state_def(cell_type_id, state_key),
  UNIQUE (cell_type_id, from_state, to_state)
);


-- ======================================================================= scope from the package (R-03)
CREATE FUNCTION wp4a.tr_scope_from_package() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE s text; t uuid; ptype text; same_tx boolean;
BEGIN
  SELECT scope, tenant_id, package_type, (xmin::text = pg_current_xact_id()::text::xid::text)
    INTO s, t, ptype, same_tx
    FROM wp2.package_version WHERE id = NEW.package_version_id;
  -- One message for "unknown" and "not yours", so the check does not reveal other tenants' ids (PR-CL-11b-019)
  IF s IS NULL OR (s = 'TENANT' AND t IS DISTINCT FROM platform.current_tenant())
     OR (s = 'SYSTEM' AND NOT pg_has_role(session_user, 'peep_release', 'MEMBER') AND current_user <> 'peep_release'
         AND NOT (SELECT rolsuper FROM pg_roles WHERE rolname = session_user)) THEN
    PERFORM platform.raise_code('PACKAGE_SCHEMA_INVALID', format('%s row names an unknown package version', TG_TABLE_NAME));
  END IF;
  -- A published package is closed: its projection is written only in the transaction that published it
  -- (PR-CL-11b-002). A package published inside a savepoint is refused here as well (fails closed).
  IF NOT same_tx THEN
    PERFORM platform.raise_code('PACKAGE_IMMUTABLE', format('package %s is published; its projection is closed', NEW.package_version_id));
  END IF;
  -- Vocabulary packages carry port types, compatibility and index domains only (PR-CL-11b-002)
  IF ptype = 'VOCABULARY' AND TG_TABLE_NAME NOT IN ('port_type','port_type_compatibility','index_domain') THEN
    PERFORM platform.raise_code('PACKAGE_SCHEMA_INVALID', format('a VOCABULARY package cannot hold %s rows', TG_TABLE_NAME));
  END IF;
  NEW.scope := s;
  NEW.tenant_id := t;
  RETURN NEW;
END $$;

-- port_type_compatibility: one side must be defined by the row's own package (PR-CL-11b-001)
CREATE FUNCTION wp4a.tr_compat_own_side() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp4a AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM wp4a.port_type p WHERE p.package_version_id = NEW.package_version_id
                    AND p.id IN (NEW.a_type_id, NEW.b_type_id)) THEN
    PERFORM platform.raise_code('PACKAGE_SCHEMA_INVALID',
      'port_type_compatibility rows must involve a port type of their own package');
  END IF;
  RETURN NEW;
END $$;

-- ======================================================================= cross-tenant knowledge references (R-04)
-- TG_ARGV: 'column:table' pairs. The referenced row must be SYSTEM or of the row's own tenant. Runs as peep_integrity
-- (BYPASSRLS) so the check does not depend on what the session can see.
CREATE FUNCTION wp4a.tr_scope_ref() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp4a AS $$
DECLARE pair text; col text; tbl regclass; strict_scope boolean; ref uuid; ref_tenant uuid; ref_scope text; found_it boolean;
BEGIN
  FOREACH pair IN ARRAY TG_ARGV LOOP
    col := split_part(pair, ':', 1);
    tbl := split_part(pair, ':', 2)::regclass;                -- resolved, never spliced as text (PR-CL-11b-018)
    strict_scope := split_part(pair, ':', 3) = 'strict';
    EXECUTE format('SELECT ($1).%I', col) INTO ref USING NEW;
    CONTINUE WHEN ref IS NULL;
    EXECUTE format('SELECT true, tenant_id, scope FROM %s WHERE id = $1', tbl) INTO found_it, ref_tenant, ref_scope USING ref;
    IF found_it AND ref_tenant IS NOT NULL AND ref_tenant IS DISTINCT FROM NEW.tenant_id THEN
      PERFORM platform.raise_code('TENANT_MISMATCH', format('%s.%s references a %s row of another tenant', TG_TABLE_NAME, col, tbl));
    END IF;
    -- 'strict': same scope and tenant only. Tenants cannot add variants or revisions to SYSTEM topologies (N-41)
    IF found_it AND strict_scope AND ref_scope IS DISTINCT FROM NEW.scope THEN
      PERFORM platform.raise_code('TENANT_MISMATCH', format('%s.%s must reference a %s row of the same scope', TG_TABLE_NAME, col, tbl));
    END IF;
  END LOOP;
  RETURN NEW;
END $$;
CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.topology_definition FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.topology_definition ADD CONSTRAINT topology_definition_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.topology_definition ADD CONSTRAINT topology_definition_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.topology_definition ADD CONSTRAINT topology_definition_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.topology_definition FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.topology_definition FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.topology_definition ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.topology_definition FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.topology_definition FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.topology_definition FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.topology_definition FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.topology_variant FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.topology_variant ADD CONSTRAINT topology_variant_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.topology_variant ADD CONSTRAINT topology_variant_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.topology_variant ADD CONSTRAINT topology_variant_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr07_scope_ref BEFORE INSERT ON wp4a.topology_variant FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_ref('definition_id:wp4a.topology_definition:strict');
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.topology_variant FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.topology_variant FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.topology_variant ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.topology_variant FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.topology_variant FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.topology_variant FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.topology_variant FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.object_type FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.object_type ADD CONSTRAINT object_type_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.object_type ADD CONSTRAINT object_type_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.object_type ADD CONSTRAINT object_type_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.object_type FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.object_type FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.object_type ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.object_type FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.object_type FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.object_type FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.object_type FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.index_domain FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.index_domain ADD CONSTRAINT index_domain_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.index_domain ADD CONSTRAINT index_domain_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.index_domain ADD CONSTRAINT index_domain_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.index_domain FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.index_domain FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.index_domain ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.index_domain FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.index_domain FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.index_domain FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.index_domain FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.topology_revision FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.topology_revision ADD CONSTRAINT topology_revision_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.topology_revision ADD CONSTRAINT topology_revision_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.topology_revision ADD CONSTRAINT topology_revision_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr07_scope_ref BEFORE INSERT ON wp4a.topology_revision FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_ref('variant_id:wp4a.topology_variant:strict', 'root_object_type_id:wp4a.object_type');
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.topology_revision FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.topology_revision FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.topology_revision ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.topology_revision FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.topology_revision FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.topology_revision FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.topology_revision FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.port_type FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.port_type ADD CONSTRAINT port_type_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.port_type ADD CONSTRAINT port_type_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.port_type ADD CONSTRAINT port_type_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.port_type FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.port_type FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.port_type ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.port_type FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.port_type FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.port_type FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.port_type FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.port_type_compatibility FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.port_type_compatibility ADD CONSTRAINT port_type_compatibility_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.port_type_compatibility ADD CONSTRAINT port_type_compatibility_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.port_type_compatibility ADD CONSTRAINT port_type_compatibility_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr07_scope_ref BEFORE INSERT ON wp4a.port_type_compatibility FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_ref('a_type_id:wp4a.port_type', 'b_type_id:wp4a.port_type');
CREATE TRIGGER tr08_compat_own_side BEFORE INSERT ON wp4a.port_type_compatibility FOR EACH ROW EXECUTE FUNCTION wp4a.tr_compat_own_side();
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.port_type_compatibility FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.port_type_compatibility FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.port_type_compatibility ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.port_type_compatibility FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.port_type_compatibility FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.port_type_compatibility FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.port_type_compatibility FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.terminal_def FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.terminal_def ADD CONSTRAINT terminal_def_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.terminal_def ADD CONSTRAINT terminal_def_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.terminal_def ADD CONSTRAINT terminal_def_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr07_scope_ref BEFORE INSERT ON wp4a.terminal_def FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_ref('index_domain_id:wp4a.index_domain', 'reference_terminal_id:wp4a.terminal_def', 'internal_tie_to_id:wp4a.terminal_def');
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.terminal_def FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.terminal_def FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.terminal_def ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.terminal_def FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.terminal_def FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.terminal_def FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.terminal_def FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.slot_def FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.slot_def ADD CONSTRAINT slot_def_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.slot_def ADD CONSTRAINT slot_def_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.slot_def ADD CONSTRAINT slot_def_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr07_scope_ref BEFORE INSERT ON wp4a.slot_def FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_ref('child_type_id:wp4a.object_type', 'index_domain_id:wp4a.index_domain');
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.slot_def FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.slot_def FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.slot_def ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.slot_def FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.slot_def FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.slot_def FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.slot_def FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.port_def FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.port_def ADD CONSTRAINT port_def_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.port_def ADD CONSTRAINT port_def_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.port_def ADD CONSTRAINT port_def_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr07_scope_ref BEFORE INSERT ON wp4a.port_def FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_ref('port_type_id:wp4a.port_type', 'index_domain_id:wp4a.index_domain');
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.port_def FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.port_def FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.port_def ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.port_def FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.port_def FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.port_def FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.port_def FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.port_def_terminal FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.port_def_terminal ADD CONSTRAINT port_def_terminal_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.port_def_terminal ADD CONSTRAINT port_def_terminal_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.port_def_terminal ADD CONSTRAINT port_def_terminal_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr07_scope_ref BEFORE INSERT ON wp4a.port_def_terminal FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_ref('port_def_id:wp4a.port_def', 'member_slot_def_id:wp4a.slot_def', 'terminal_def_id:wp4a.terminal_def');
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.port_def_terminal FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.port_def_terminal FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.port_def_terminal ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.port_def_terminal FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.port_def_terminal FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.port_def_terminal FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.port_def_terminal FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.net_def FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.net_def ADD CONSTRAINT net_def_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.net_def ADD CONSTRAINT net_def_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.net_def ADD CONSTRAINT net_def_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr07_scope_ref BEFORE INSERT ON wp4a.net_def FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_ref('index_domain_id:wp4a.index_domain');
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.net_def FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.net_def FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.net_def ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.net_def FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.net_def FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.net_def FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.net_def FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.net_def_member FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.net_def_member ADD CONSTRAINT net_def_member_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.net_def_member ADD CONSTRAINT net_def_member_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.net_def_member ADD CONSTRAINT net_def_member_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr07_scope_ref BEFORE INSERT ON wp4a.net_def_member FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_ref('net_def_id:wp4a.net_def', 'slot_def_id:wp4a.slot_def', 'terminal_def_id:wp4a.terminal_def');
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.net_def_member FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.net_def_member FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.net_def_member ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.net_def_member FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.net_def_member FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.net_def_member FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.net_def_member FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.switching_state_def FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.switching_state_def ADD CONSTRAINT switching_state_def_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.switching_state_def ADD CONSTRAINT switching_state_def_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.switching_state_def ADD CONSTRAINT switching_state_def_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.switching_state_def FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.switching_state_def FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.switching_state_def ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.switching_state_def FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.switching_state_def FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.switching_state_def FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.switching_state_def FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);

CREATE TRIGGER tr05_scope BEFORE INSERT ON wp4a.state_transition FOR EACH ROW EXECUTE FUNCTION wp4a.tr_scope_from_package();
ALTER TABLE wp4a.state_transition ADD CONSTRAINT state_transition_scope_tenant CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL));
ALTER TABLE wp4a.state_transition ADD CONSTRAINT state_transition_scope_values CHECK (scope IN ('SYSTEM','TENANT'));
ALTER TABLE wp4a.state_transition ADD CONSTRAINT state_transition_package FOREIGN KEY (package_version_id) REFERENCES wp2.package_version(id);
CREATE TRIGGER tr_immutable BEFORE UPDATE OR DELETE ON wp4a.state_transition FOR EACH ROW EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp4a.state_transition FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp4a.state_transition ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp4a.state_transition FORCE ROW LEVEL SECURITY;
CREATE POLICY k_read ON wp4a.state_transition FOR SELECT USING (tenant_id IS NULL OR tenant_id = platform.current_tenant());
CREATE POLICY k_write_tenant ON wp4a.state_transition FOR INSERT TO peep_wp4a WITH CHECK (scope = 'TENANT' AND tenant_id = platform.current_tenant());
CREATE POLICY k_write_system ON wp4a.state_transition FOR INSERT TO peep_release WITH CHECK (scope = 'SYSTEM' AND tenant_id IS NULL);


-- ======================================================================= privileges
GRANT USAGE ON SCHEMA wp4a TO peep_wp2, peep_wp3, peep_wp4a, peep_wp5, peep_ai, peep_release, peep_integrity;
GRANT SELECT ON ALL TABLES IN SCHEMA wp4a TO peep_wp2, peep_wp3, peep_wp4a, peep_wp5, peep_ai, peep_release, peep_integrity;
GRANT INSERT ON ALL TABLES IN SCHEMA wp4a TO peep_wp4a, peep_release;
GRANT EXECUTE ON FUNCTION wp2.tr_package_immutable() TO peep_integrity;

GRANT CREATE ON SCHEMA wp4a TO peep_integrity;
ALTER FUNCTION wp4a.tr_scope_from_package() OWNER TO peep_integrity;
ALTER FUNCTION wp4a.tr_scope_ref() OWNER TO peep_integrity;
ALTER FUNCTION wp4a.tr_compat_own_side() OWNER TO peep_integrity;
REVOKE CREATE ON SCHEMA wp4a FROM peep_integrity;

RESET ROLE;
