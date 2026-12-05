-- 0006 — S1 rework after the independent S1 pre-review (task S1-R)
-- Compatibility: CONTRACT for instance tables (FKs rebuilt, one column moved, grants narrowed); EXPAND otherwise.
-- Forward-only (Rev 3.0 M.9). Owner decisions: tasks/S1/DECISIONS.md (2026-12-06).
-- Finding IDs refer to tasks/S1/PREREVIEW_claude_r1.md.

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

-- The stage configuration moves from WP4A to WP3 (GB-04). No deployed database holds S1 instance data yet; a database
-- that does needs a reviewed backfill (TR-3 refuses CONTENT writes to frozen revisions), so this migration refuses to
-- run there instead of moving data silently (N-93). Checked before SET ROLE, so RLS does not hide rows -- this holds
-- only for a migration login that bypasses RLS (superuser or BYPASSRLS), as in the test set-up (review r2).
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM wp4a.design_object) THEN
    RAISE EXCEPTION 'MIGRATION_DATA_PRESENT: 0006 moves stage configurations to WP3 and needs a reviewed backfill';
  END IF;
END $$;

SET ROLE peep_owner;

-- ======================================================================= PR-S1-001 merged-net marker
-- A net absorbed by a binding is kept as a marker that points to the net it was merged into, so registry references
-- to it (parameter proposals, which are immutable RECORD rows) stay valid. Only nets that are not merged carry members
-- and need unique paths.
ALTER TABLE wp4a.net_instance ADD COLUMN merged_into uuid;
ALTER TABLE wp4a.net_instance ADD CONSTRAINT net_instance_tenant_id_rev_key UNIQUE (tenant_id, id, design_revision_id);
ALTER TABLE wp4a.net_instance ADD CONSTRAINT net_instance_merged_into_fkey
  FOREIGN KEY (tenant_id, merged_into, design_revision_id) REFERENCES wp4a.net_instance (tenant_id, id, design_revision_id);
ALTER TABLE wp4a.net_instance ADD CONSTRAINT net_instance_not_merged_into_self CHECK (merged_into IS DISTINCT FROM id);
ALTER TABLE wp4a.net_instance DROP CONSTRAINT net_instance_design_revision_id_net_path_key;
CREATE UNIQUE INDEX ux_net_instance_active_path ON wp4a.net_instance (design_revision_id, net_path) WHERE merged_into IS NULL;

-- ======================================================================= PR-S1-003 optional ports (GC-08)
-- GC-08: an unbound required port is a freeze finding. Every port is required unless its package marks it optional
-- (owner decision on PR-S1-003; the details are proposal N-90, awaiting the owner). Knowledge rows keep their sealed content; existing ports default to required.
ALTER TABLE wp4a.port_def ADD COLUMN optional boolean NOT NULL DEFAULT false;

-- ======================================================================= PR-S1-010b stage configuration owned by WP3 (GB-04)
CREATE TABLE wp3.stage_configuration (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'STAGE_CONFIGURATION' CHECK (kind = 'STAGE_CONFIGURATION'),
  design_revision_id   uuid NOT NULL,
  stage_object_id      uuid NOT NULL,                          -- the system root or a stage root (WP4A design object)
  stage_kind           text NOT NULL DEFAULT 'DESIGN_OBJECT' CHECK (stage_kind = 'DESIGN_OBJECT'),
  configuration        jsonb NOT NULL CHECK (jsonb_typeof(configuration) = 'object'),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, stage_object_id, stage_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  UNIQUE (design_revision_id, stage_object_id)
);
INSERT INTO platform.entity_kind VALUES ('STAGE_CONFIGURATION', 'WP3', true, 'CONTENT', 'wp3.stage_configuration');

CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON wp3.stage_configuration FOR EACH ROW
  EXECUTE FUNCTION platform.tr6_tenant_consistency();
CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON wp3.stage_configuration FOR EACH ROW
  EXECUTE FUNCTION platform.tr3_mutability('CONTENT');
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp3.stage_configuration FOR EACH STATEMENT
  EXECUTE FUNCTION wp2.tr_package_immutable();
CREATE TRIGGER tr2_registry AFTER DELETE ON wp3.stage_configuration FOR EACH ROW
  EXECUTE FUNCTION platform.tr2_delete_registry_row();
ALTER TABLE wp3.stage_configuration ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp3.stage_configuration FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON wp3.stage_configuration USING (tenant_id = platform.current_tenant())
  WITH CHECK (tenant_id = platform.current_tenant());
GRANT SELECT, INSERT, UPDATE, DELETE ON wp3.stage_configuration TO peep_wp3;
GRANT SELECT ON wp3.stage_configuration TO peep_integrity;      -- TR-1 reads subtype tables

-- The configuration column leaves WP4A; the stage-root rule keeps only the index domains.
ALTER TABLE wp4a.design_object DROP COLUMN configuration;       -- drops the CHECK that named it
ALTER TABLE wp4a.design_object ADD CONSTRAINT design_object_roots_have_domains
  CHECK ((topology_revision_id IS NOT NULL OR path = 'sys') = (index_domains IS NOT NULL));

-- ======================================================================= PR-S1-005 provenance kinds (E.8)
ALTER TABLE wp3.parameter_instance ADD CONSTRAINT parameter_instance_provenance_kind CHECK (provenance IN (
  'REQUIREMENT','USER_ENTRY','STANDARD','DATASHEET','ENGINEERING_RULE','PACKAGE_DEFAULT','CALCULATION','SIMULATION',
  'MEASUREMENT','ADOPTED_PROPOSAL'));

-- ======================================================================= PR-S1-012 tenant_id in every FK between tenant-owned tables (V.3 rule 4)
-- Every foreign key of a revision-scoped instance table that references another table whose tenant_id is NOT NULL, and
-- that does not yet include tenant_id, is rebuilt with tenant_id first on both sides. Knowledge tables (nullable
-- tenant_id: SYSTEM rows) are not touched. The referenced keys get a matching UNIQUE constraint when none exists.
DO $$
DECLARE
  fk record; cols text[]; refcols text[]; def text; newdef text; uq text;
BEGIN
  FOR fk IN
    SELECT con.oid, con.conname, con.conrelid::regclass AS tbl, con.confrelid::regclass AS ref, con.conkey, con.confkey
      FROM pg_constraint con
      JOIN pg_class c ON c.oid = con.conrelid JOIN pg_namespace n ON n.oid = c.relnamespace
     WHERE con.contype = 'f' AND n.nspname IN ('wp2', 'wp3', 'wp4a')
       AND EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = con.conrelid AND a.attname = 'tenant_id' AND a.attnotnull)
       AND EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = con.confrelid AND a.attname = 'tenant_id' AND a.attnotnull)
       AND NOT EXISTS (SELECT 1 FROM unnest(con.conkey) k JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = k
                        WHERE a.attname = 'tenant_id')
     ORDER BY con.conname
  LOOP
    SELECT array_agg(a.attname::text ORDER BY k.ord) INTO cols FROM unnest(fk.conkey) WITH ORDINALITY k(num, ord)
      JOIN pg_attribute a ON a.attrelid = fk.tbl AND a.attnum = k.num;
    SELECT array_agg(a.attname::text ORDER BY k.ord) INTO refcols FROM unnest(fk.confkey) WITH ORDINALITY k(num, ord)
      JOIN pg_attribute a ON a.attrelid = fk.ref AND a.attnum = k.num;
    -- a UNIQUE constraint on the referenced (tenant_id, refcols…)
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint u WHERE u.conrelid = fk.ref AND u.contype IN ('u', 'p')
           AND (SELECT array_agg(a.attname::text ORDER BY k.ord) FROM unnest(u.conkey) WITH ORDINALITY k(num, ord)
                  JOIN pg_attribute a ON a.attrelid = fk.ref AND a.attnum = k.num) = ARRAY['tenant_id'] || refcols) THEN
      uq := left(replace(fk.ref::text, '.', '_') || '_t_' || array_to_string(refcols, '_'), 55) || '_key';
      EXECUTE format('ALTER TABLE %s ADD CONSTRAINT %I UNIQUE (%s)', fk.ref, uq,
                     array_to_string(ARRAY['tenant_id'] || refcols, ', '));
    END IF;
    def := pg_get_constraintdef(fk.oid);
    newdef := regexp_replace(def, '^FOREIGN KEY \(', 'FOREIGN KEY (tenant_id, ');
    newdef := regexp_replace(newdef, 'REFERENCES ([^(]+)\(', 'REFERENCES \1(tenant_id, ');
    EXECUTE format('ALTER TABLE %s DROP CONSTRAINT %I', fk.tbl, fk.conname);
    EXECUTE format('ALTER TABLE %s ADD CONSTRAINT %I %s', fk.tbl, left(fk.conname, 59) || '_t', newdef);
  END LOOP;
END $$;

-- ======================================================================= PR-S1-004 least-privilege reads
-- After the refactor, WP2 reaches WP3 and WP4A instance data only through the owners' functions, called under the
-- owner's role inside the same transaction. Remaining consumers: WP3 reads the structure (bindable lookup, locations);
-- AI identities read parameter values (N-01, N-68); integrity reads subtype tables (TR-1).
REVOKE SELECT ON wp4a.design_object, wp4a.port_instance, wp4a.port_instance_terminal, wp4a.net_instance,
  wp4a.net_membership, wp4a.net_alias, wp4a.port_binding, wp4a.port_binding_endpoint, wp4a.terminal_nc_declaration,
  wp4a.structure_finding, wp4a.structure_operation FROM peep_wp2, peep_wp5, peep_ai, peep_release;
REVOKE SELECT ON wp2.lockfile_topology_pin FROM peep_wp3, peep_wp4a, peep_wp5;
REVOKE SELECT ON wp3.operating_envelope, wp3.operating_context, wp3.parameter_instance, wp3.parameter_proposal
  FROM peep_wp2, peep_wp4a, peep_wp5, peep_release;

RESET ROLE;
