-- 0003 — WP4A design structure: instances, ports, nets, bindings; lockfile section B (task CL-11c)
-- Compatibility: EXPAND (new tables only). Forward-only (Rev 3.0 M.9).
-- Sources: S1 Rev 0.2 §4.3–4.7, §6.2–6.4; WP4A §7.5, §16.3, §16.5; DR-019 (GC-03); N-32 (terminal index in keys);
-- Part V.3 tenancy. Requirement IDs refer to tasks/CL-11c/TASK_PACKET.md.
--
-- Terminals are virtual (S1 §6.3 row 6.3): a terminal is (design object, terminal definition, terminal index).
-- terminal_index is '' for a non-indexed terminal and the index value (for example 'A') for AC[p] (N-32), so it can
-- sit in primary keys without NULL special cases.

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

-- ======================================================================= design objects (R-01, R-02)
CREATE TABLE wp4a.design_object (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'DESIGN_OBJECT' CHECK (kind = 'DESIGN_OBJECT'),
  design_revision_id   uuid NOT NULL,
  path                 text NOT NULL,
  parent_id            uuid,
  parent_type_id       uuid,                                   -- the parent's object type (slot consistency)
  object_type_id       uuid NOT NULL REFERENCES wp4a.object_type(id),
  slot_def_id          uuid,                                   -- NULL for the system root and stage roots
  index_values         jsonb NOT NULL DEFAULT '{}',
  topology_revision_id uuid REFERENCES wp4a.topology_revision(id),   -- stage roots only
  configuration        jsonb,                                  -- system and stage roots: the configuration used
  index_domains        jsonb,                                  -- system and stage roots: resolved index-domain values
  FOREIGN KEY (tenant_id, id, kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  UNIQUE (design_revision_id, path),
  UNIQUE (id, design_revision_id),
  UNIQUE (id, object_type_id),
  UNIQUE (tenant_id, id, design_revision_id),
  FOREIGN KEY (parent_id, design_revision_id) REFERENCES wp4a.design_object(id, design_revision_id),
  FOREIGN KEY (parent_id, parent_type_id) REFERENCES wp4a.design_object(id, object_type_id),
  -- a template child sits in a slot of its parent's type and has the slot's child type
  FOREIGN KEY (slot_def_id, parent_type_id, object_type_id) REFERENCES wp4a.slot_def(id, parent_type_id, child_type_id),
  CHECK ((parent_id IS NULL) = (parent_type_id IS NULL)),
  CHECK (parent_id IS NOT NULL OR path = 'sys'),               -- only the system root has no parent
  CHECK (slot_def_id IS NOT NULL OR topology_revision_id IS NOT NULL OR path = 'sys'),
  CHECK ((topology_revision_id IS NOT NULL OR path = 'sys') = (configuration IS NOT NULL AND index_domains IS NOT NULL)),
  CHECK (path ~ '^sys(/[A-Za-z][A-Za-z0-9_]{0,63}(\[[A-Za-z0-9_-]+(,[A-Za-z0-9_-]+)*\])?)*$')
);
CREATE INDEX ix_design_object_parent ON wp4a.design_object (parent_id);
CREATE INDEX ix_design_object_type ON wp4a.design_object (design_revision_id, object_type_id);

-- ======================================================================= ports (R-07)
CREATE TABLE wp4a.port_instance (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'PORT_INSTANCE' CHECK (kind = 'PORT_INSTANCE'),
  design_revision_id   uuid NOT NULL,
  owner_object_id      uuid NOT NULL,
  owner_object_type_id uuid NOT NULL,
  port_def_id          uuid NOT NULL,
  port_type_id         uuid NOT NULL,
  port_index           text NOT NULL DEFAULT '',               -- '' or the index value of GATE_HI[p]
  path                 text NOT NULL,                          -- sys/inverter[1]:GATE_HI[A]
  FOREIGN KEY (tenant_id, id, kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (owner_object_id, design_revision_id) REFERENCES wp4a.design_object(id, design_revision_id),
  FOREIGN KEY (owner_object_id, owner_object_type_id) REFERENCES wp4a.design_object(id, object_type_id),
  FOREIGN KEY (port_def_id, owner_object_type_id) REFERENCES wp4a.port_def(id, object_type_id),
  FOREIGN KEY (port_def_id, port_type_id) REFERENCES wp4a.port_def(id, port_type_id),
  UNIQUE (design_revision_id, path),
  UNIQUE (owner_object_id, port_def_id, port_index),
  UNIQUE (id, design_revision_id),
  UNIQUE (id, port_type_id, design_revision_id)
);

CREATE TABLE wp4a.port_instance_terminal (                    -- resolved member terminals of a port instance
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  port_instance_id     uuid NOT NULL,
  member_role          text NOT NULL,
  design_object_id     uuid NOT NULL,
  object_type_id       uuid NOT NULL,
  terminal_def_id      uuid NOT NULL,
  terminal_index       text NOT NULL DEFAULT '',               -- N-32
  PRIMARY KEY (port_instance_id, member_role),
  FOREIGN KEY (port_instance_id, design_revision_id) REFERENCES wp4a.port_instance(id, design_revision_id),
  FOREIGN KEY (design_object_id, design_revision_id) REFERENCES wp4a.design_object(id, design_revision_id),
  FOREIGN KEY (design_object_id, object_type_id) REFERENCES wp4a.design_object(id, object_type_id),
  FOREIGN KEY (terminal_def_id, object_type_id) REFERENCES wp4a.terminal_def(id, object_type_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id)
);

-- ======================================================================= nets (R-06; T-1, T-2)
CREATE TABLE wp4a.net_instance (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'NET_INSTANCE' CHECK (kind = 'NET_INSTANCE'),
  design_revision_id   uuid NOT NULL,
  owner_object_id      uuid NOT NULL,                          -- the composite whose template names the net
  net_path             text NOT NULL,                          -- sys/inverter[1]#MID[A]
  net_def_id           uuid REFERENCES wp4a.net_def(id),       -- NULL for inter-stage nets (DR-019)
  domain_kind          text NOT NULL,
  expected_potential   text CHECK (expected_potential IN ('P','N','NP','SWITCHING','FLOATING')),
  isolation_group      text,
  FOREIGN KEY (tenant_id, id, kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (owner_object_id, design_revision_id) REFERENCES wp4a.design_object(id, design_revision_id),
  UNIQUE (design_revision_id, net_path),
  UNIQUE (id, design_revision_id)
);

CREATE TABLE wp4a.net_membership (
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  net_instance_id      uuid NOT NULL,
  design_object_id     uuid NOT NULL,
  object_type_id       uuid NOT NULL,
  terminal_def_id      uuid NOT NULL,
  terminal_index       text NOT NULL DEFAULT '',               -- N-32
  is_boundary          boolean NOT NULL,
  PRIMARY KEY (design_object_id, terminal_def_id, terminal_index),   -- CV-01 / T-1: one net per terminal
  FOREIGN KEY (net_instance_id, design_revision_id) REFERENCES wp4a.net_instance(id, design_revision_id),
  FOREIGN KEY (design_object_id, design_revision_id) REFERENCES wp4a.design_object(id, design_revision_id),
  FOREIGN KEY (design_object_id, object_type_id) REFERENCES wp4a.design_object(id, object_type_id),
  FOREIGN KEY (terminal_def_id, object_type_id) REFERENCES wp4a.terminal_def(id, object_type_id),   -- T-2
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id)
);
CREATE INDEX ix_net_membership_net ON wp4a.net_membership (net_instance_id);

-- Pre-binding net paths keep resolving after unification (DR-019, GC-03)
CREATE TABLE wp4a.net_alias (
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  alias_path           text NOT NULL,
  net_instance_id      uuid NOT NULL,
  PRIMARY KEY (design_revision_id, alias_path),
  FOREIGN KEY (net_instance_id, design_revision_id) REFERENCES wp4a.net_instance(id, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id)
);

-- ======================================================================= port bindings (R-09)
CREATE TABLE wp4a.port_binding (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'PORT_BINDING' CHECK (kind = 'PORT_BINDING'),
  design_revision_id   uuid NOT NULL,
  port_a_id            uuid NOT NULL,
  port_a_type_id       uuid NOT NULL,
  port_b_id            uuid NOT NULL,
  port_b_type_id       uuid NOT NULL,
  FOREIGN KEY (tenant_id, id, kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (port_a_id, port_a_type_id, design_revision_id) REFERENCES wp4a.port_instance(id, port_type_id, design_revision_id),
  FOREIGN KEY (port_b_id, port_b_type_id, design_revision_id) REFERENCES wp4a.port_instance(id, port_type_id, design_revision_id),
  FOREIGN KEY (port_a_type_id, port_b_type_id) REFERENCES wp4a.port_type_compatibility(a_type_id, b_type_id),   -- CV-07
  CHECK (port_a_id < port_b_id),
  UNIQUE (port_a_id, port_b_id),
  UNIQUE (port_a_id),                                          -- a port is bound at most once (BINDING_EXISTS)
  UNIQUE (port_b_id)
);
-- One endpoint row per bound port: a port is bound at most once on either side, enforced atomically by the primary
-- key (concurrent bindings of the same port: the second waits on the key and fails; CX-CL-11c-D-004).
ALTER TABLE wp4a.port_binding ADD CONSTRAINT port_binding_id_rev UNIQUE (id, design_revision_id);
CREATE TABLE wp4a.port_binding_endpoint (
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  port_instance_id     uuid NOT NULL,
  port_binding_id      uuid NOT NULL,
  CONSTRAINT port_binding_endpoint_port_once PRIMARY KEY (port_instance_id),
  FOREIGN KEY (port_instance_id, design_revision_id) REFERENCES wp4a.port_instance(id, design_revision_id),
  FOREIGN KEY (port_binding_id, design_revision_id) REFERENCES wp4a.port_binding(id, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id)
);
-- At commit every binding has exactly its two endpoint rows, checked from both sides: after any change to a binding
-- and after any INSERT, UPDATE or DELETE of an endpoint row (old and new binding). A binding and its endpoints can be
-- deleted together (DRAFT edit); an endpoint alone cannot be removed or moved (CX-CL-11c-D-005).
CREATE FUNCTION wp4a.check_binding_endpoints(bid uuid) RETURNS void
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp4a AS $$
DECLARE b record; n int;
BEGIN
  SELECT * INTO b FROM wp4a.port_binding WHERE id = bid;
  IF NOT FOUND THEN
    IF EXISTS (SELECT 1 FROM wp4a.port_binding_endpoint e WHERE e.port_binding_id = bid) THEN
      PERFORM platform.raise_code('BINDING_EXISTS', format('endpoint rows of deleted binding %s remain', bid));
    END IF;
    RETURN;
  END IF;
  SELECT count(*) INTO n FROM wp4a.port_binding_endpoint e
   WHERE e.port_binding_id = b.id AND e.port_instance_id IN (b.port_a_id, b.port_b_id);
  IF n <> 2 OR EXISTS (SELECT 1 FROM wp4a.port_binding_endpoint e WHERE e.port_binding_id = b.id
                         AND e.port_instance_id NOT IN (b.port_a_id, b.port_b_id)) THEN
    PERFORM platform.raise_code('BINDING_EXISTS', format('binding %s must have exactly its two endpoint rows', b.id));
  END IF;
END $$;

CREATE FUNCTION wp4a.tr_binding_endpoints() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp4a AS $$
BEGIN
  IF TG_TABLE_NAME = 'port_binding' THEN
    PERFORM wp4a.check_binding_endpoints(CASE WHEN TG_OP = 'DELETE' THEN OLD.id ELSE NEW.id END);
    IF TG_OP = 'UPDATE' AND OLD.id <> NEW.id THEN PERFORM wp4a.check_binding_endpoints(OLD.id); END IF;
  ELSE
    IF TG_OP IN ('UPDATE', 'DELETE') THEN PERFORM wp4a.check_binding_endpoints(OLD.port_binding_id); END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN PERFORM wp4a.check_binding_endpoints(NEW.port_binding_id); END IF;
  END IF;
  RETURN NULL;
END $$;

-- ======================================================================= NOT_CONNECTED declarations (R-11)
CREATE TABLE wp4a.terminal_nc_declaration (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'TERMINAL_NC_DECLARATION' CHECK (kind = 'TERMINAL_NC_DECLARATION'),
  design_revision_id   uuid NOT NULL,
  design_object_id     uuid NOT NULL,
  object_type_id       uuid NOT NULL,
  terminal_def_id      uuid NOT NULL,
  terminal_index       text NOT NULL DEFAULT '',
  reason               text NOT NULL CHECK (length(btrim(reason)) > 0),
  actor_id             uuid NOT NULL,
  FOREIGN KEY (tenant_id, id, kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (design_object_id, design_revision_id) REFERENCES wp4a.design_object(id, design_revision_id),
  FOREIGN KEY (design_object_id, object_type_id) REFERENCES wp4a.design_object(id, object_type_id),
  FOREIGN KEY (terminal_def_id, object_type_id) REFERENCES wp4a.terminal_def(id, object_type_id),
  UNIQUE (design_object_id, terminal_def_id, terminal_index)
);

-- ======================================================================= findings and idempotency (R-05, R-10)
-- Findings are data (S1 §4.7): stored per revision and per run scope ('sys/inverter[1]' for an instantiation,
-- 'sys' for a whole-design validation). CONTENT class: replaced while DRAFT, frozen with the revision.
CREATE TABLE wp4a.structure_finding (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  design_revision_id   uuid NOT NULL,
  run_scope            text NOT NULL,
  code                 text NOT NULL CHECK (code ~ '^[A-Z][A-Z0-9_-]*$'),
  severity             text NOT NULL CHECK (severity IN ('ERROR','WARNING','INFO')),
  element_path         text,
  message              text NOT NULL DEFAULT '',
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id)
);
CREATE INDEX ix_structure_finding_rev ON wp4a.structure_finding (design_revision_id, run_scope);

CREATE TABLE wp4a.structure_operation (                       -- idempotency record of instantiate (I-8)
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  idempotency_key      text NOT NULL CHECK (length(idempotency_key) BETWEEN 1 AND 200),
  request_hash         char(64) NOT NULL,
  result               jsonb NOT NULL,
  PRIMARY KEY (design_revision_id, idempotency_key),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id)
);

-- ======================================================================= lockfile section B (R-12; S1 §4.6, §6.4)
CREATE TABLE wp2.lockfile_topology_pin (
  tenant_id                   uuid NOT NULL,
  design_revision_id          uuid NOT NULL,
  stage_object_id             uuid NOT NULL,
  stage_path                  text NOT NULL,
  topology_revision_id        uuid NOT NULL,
  package_version_id          uuid NOT NULL,
  structure_hash              char(64) NOT NULL CHECK (structure_hash ~ '^[0-9a-f]{64}$'),
  instantiated_structure_hash char(64) NOT NULL CHECK (instantiated_structure_hash ~ '^[0-9a-f]{64}$'),
  PRIMARY KEY (design_revision_id, stage_object_id),
  UNIQUE (design_revision_id, stage_path),
  FOREIGN KEY (stage_object_id, design_revision_id) REFERENCES wp4a.design_object(id, design_revision_id),
  -- a B pin is covered by an A pin of its package (S1 §6.4)
  FOREIGN KEY (tenant_id, design_revision_id, package_version_id)
      REFERENCES wp2.lockfile_package_pin(tenant_id, design_revision_id, package_version_id),
  FOREIGN KEY (topology_revision_id, package_version_id) REFERENCES wp4a.topology_revision(id, package_version_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id)
);

-- ======================================================================= registry kinds (S1 §6.2)
INSERT INTO platform.entity_kind VALUES
  ('DESIGN_OBJECT',           'WP4A', true, 'CONTENT', 'wp4a.design_object'),
  ('PORT_INSTANCE',           'WP4A', true, 'CONTENT', 'wp4a.port_instance'),
  ('PORT_BINDING',            'WP4A', true, 'CONTENT', 'wp4a.port_binding'),
  ('NET_INSTANCE',            'WP4A', true, 'CONTENT', 'wp4a.net_instance'),
  ('TERMINAL_NC_DECLARATION', 'WP4A', true, 'CONTENT', 'wp4a.terminal_nc_declaration');

-- ======================================================================= knowledge references from instances (V.3 rules 4, 6)
-- TG_ARGV: 'column:table' pairs. A referenced knowledge row must be SYSTEM or of the instance row's own tenant.
CREATE FUNCTION wp4a.tr_instance_knowledge_ref() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp4a AS $$
DECLARE pair text; col text; tbl regclass; ref uuid; ref_tenant uuid; found_it boolean;
BEGIN
  FOREACH pair IN ARRAY TG_ARGV LOOP
    col := split_part(pair, ':', 1);
    tbl := split_part(pair, ':', 2)::regclass;
    EXECUTE format('SELECT ($1).%I', col) INTO ref USING NEW;
    CONTINUE WHEN ref IS NULL;
    EXECUTE format('SELECT true, tenant_id FROM %s WHERE id = $1', tbl) INTO found_it, ref_tenant USING ref;
    IF found_it AND ref_tenant IS NOT NULL AND ref_tenant IS DISTINCT FROM NEW.tenant_id THEN
      PERFORM platform.raise_code('TENANT_MISMATCH', format('%s.%s references a %s row of another tenant', TG_TABLE_NAME, col, tbl));
    END IF;
  END LOOP;
  RETURN NEW;
END $$;

-- ======================================================================= trigger attachments, RLS, privileges
-- Order of BEFORE triggers is by name: tr06_tenant, then tr07_ref, then tr3_mutability.
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['wp4a.design_object','wp4a.port_instance','wp4a.port_instance_terminal','wp4a.net_instance',
      'wp4a.net_membership','wp4a.net_alias','wp4a.port_binding','wp4a.port_binding_endpoint','wp4a.terminal_nc_declaration',
      'wp4a.structure_finding','wp4a.structure_operation','wp2.lockfile_topology_pin'] LOOP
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
  -- registry rows go with their subtype rows (TR-2)
  FOREACH t IN ARRAY ARRAY['wp4a.design_object','wp4a.port_instance','wp4a.net_instance','wp4a.port_binding',
      'wp4a.terminal_nc_declaration'] LOOP
    EXECUTE format('CREATE TRIGGER tr2_registry AFTER DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr2_delete_registry_row()', t);
  END LOOP;
END $$;

CREATE TRIGGER tr07_ref BEFORE INSERT OR UPDATE ON wp4a.design_object FOR EACH ROW EXECUTE FUNCTION
  wp4a.tr_instance_knowledge_ref('object_type_id:wp4a.object_type', 'slot_def_id:wp4a.slot_def',
                                 'topology_revision_id:wp4a.topology_revision');
CREATE TRIGGER tr07_ref BEFORE INSERT OR UPDATE ON wp4a.port_instance FOR EACH ROW EXECUTE FUNCTION
  wp4a.tr_instance_knowledge_ref('port_def_id:wp4a.port_def', 'port_type_id:wp4a.port_type');
CREATE TRIGGER tr07_ref BEFORE INSERT OR UPDATE ON wp4a.port_instance_terminal FOR EACH ROW EXECUTE FUNCTION
  wp4a.tr_instance_knowledge_ref('terminal_def_id:wp4a.terminal_def');
CREATE TRIGGER tr07_ref BEFORE INSERT OR UPDATE ON wp4a.net_instance FOR EACH ROW EXECUTE FUNCTION
  wp4a.tr_instance_knowledge_ref('net_def_id:wp4a.net_def');
CREATE TRIGGER tr07_ref BEFORE INSERT OR UPDATE ON wp4a.net_membership FOR EACH ROW EXECUTE FUNCTION
  wp4a.tr_instance_knowledge_ref('terminal_def_id:wp4a.terminal_def');
CREATE TRIGGER tr07_ref BEFORE INSERT OR UPDATE ON wp4a.terminal_nc_declaration FOR EACH ROW EXECUTE FUNCTION
  wp4a.tr_instance_knowledge_ref('terminal_def_id:wp4a.terminal_def');
CREATE TRIGGER tr07_ref BEFORE INSERT OR UPDATE ON wp2.lockfile_topology_pin FOR EACH ROW EXECUTE FUNCTION
  wp4a.tr_instance_knowledge_ref('topology_revision_id:wp4a.topology_revision');
CREATE TRIGGER tr07_knowledge_ref BEFORE INSERT OR UPDATE ON wp2.lockfile_topology_pin
  FOR EACH ROW EXECUTE FUNCTION platform.tr_knowledge_ref('package_version_id');
CREATE CONSTRAINT TRIGGER tr08_endpoints AFTER INSERT OR UPDATE OR DELETE ON wp4a.port_binding
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION wp4a.tr_binding_endpoints();
CREATE CONSTRAINT TRIGGER tr08_endpoints AFTER INSERT OR UPDATE OR DELETE ON wp4a.port_binding_endpoint
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION wp4a.tr_binding_endpoints();

-- WP4A writes its instance tables; WP2 owns lockfile section B (other modules use its port, never its table)
GRANT SELECT, INSERT, UPDATE, DELETE ON wp4a.design_object, wp4a.port_instance, wp4a.port_instance_terminal,
  wp4a.net_instance, wp4a.net_membership, wp4a.net_alias, wp4a.port_binding, wp4a.port_binding_endpoint,
  wp4a.terminal_nc_declaration, wp4a.structure_finding, wp4a.structure_operation TO peep_wp4a;
GRANT SELECT, INSERT, UPDATE, DELETE ON wp2.lockfile_topology_pin TO peep_wp2;
GRANT SELECT ON wp2.lockfile_topology_pin TO peep_wp3, peep_wp4a, peep_wp5, peep_integrity;
GRANT SELECT ON wp4a.design_object, wp4a.port_instance, wp4a.port_instance_terminal, wp4a.net_instance,
  wp4a.net_membership, wp4a.net_alias, wp4a.port_binding, wp4a.port_binding_endpoint, wp4a.terminal_nc_declaration,
  wp4a.structure_finding TO peep_wp2, peep_wp3, peep_wp5, peep_ai, peep_integrity;

GRANT CREATE ON SCHEMA wp4a TO peep_integrity;
ALTER FUNCTION wp4a.tr_instance_knowledge_ref() OWNER TO peep_integrity;
ALTER FUNCTION wp4a.tr_binding_endpoints() OWNER TO peep_integrity;
ALTER FUNCTION wp4a.check_binding_endpoints(uuid) OWNER TO peep_integrity;
REVOKE ALL ON FUNCTION wp4a.check_binding_endpoints(uuid) FROM PUBLIC;
REVOKE CREATE ON SCHEMA wp4a FROM peep_integrity;

RESET ROLE;
