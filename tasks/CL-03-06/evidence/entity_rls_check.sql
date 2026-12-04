-- Executable check for DCP-001 GA-01/GA-02/GA-03 on platform.entity (answers CX-CL-03-06-D-001, D-003).
-- Representative subset of the PROPOSED DDL (Part V.3 rule 5, S1 §6.2), not the full schema.
-- Run as a superuser against a fresh, empty database (roles are cluster-wide, so drop them first):
--   dropdb --if-exists peep_entity_check; psql -c 'DROP ROLE IF EXISTS peep_ent_app' -c 'DROP ROLE IF EXISTS peep_ent_owner'
--   createdb peep_entity_check; psql -X -d peep_entity_check -v ON_ERROR_STOP=0 -f entity_rls_check.sql
-- Superusers bypass RLS even when it is forced, so every test runs under SET ROLE:
--   peep_ent_owner : owns the tables (not a superuser)  -> shows the effect of FORCE ROW LEVEL SECURITY
--   peep_ent_app   : application role (not the owner)  -> ordinary RLS
-- Each "EXPECT" line states the expected outcome.

\set QUIET on
\pset footer off
CREATE ROLE peep_ent_owner; CREATE ROLE peep_ent_app;
CREATE SCHEMA platform AUTHORIZATION peep_ent_owner;
CREATE SCHEMA ws AUTHORIZATION peep_ent_owner;
GRANT USAGE ON SCHEMA platform, ws TO peep_ent_app;

SET ROLE peep_ent_owner;

CREATE TABLE platform.design_revision (
  tenant_id uuid NOT NULL,
  design_revision_id uuid NOT NULL,
  PRIMARY KEY (tenant_id, design_revision_id),       -- V.3 rule 5: revision key includes the tenant
  UNIQUE (design_revision_id));

CREATE TABLE platform.entity (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  kind text NOT NULL,
  design_revision_id uuid NOT NULL,
  PRIMARY KEY (id, design_revision_id),
  UNIQUE (id, kind, design_revision_id),             -- triple key (DR-010)
  UNIQUE (tenant_id, id, kind, design_revision_id),  -- tenant-scoped target of typed references (V.3 rule 4)
  FOREIGN KEY (tenant_id, design_revision_id)
      REFERENCES platform.design_revision(tenant_id, design_revision_id));

-- TR-6: tenant consistency, BEFORE trigger so it reports before the composite FK does.
CREATE FUNCTION platform.tr6_tenant_consistency() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE rev_tenant uuid;
BEGIN
  SELECT tenant_id INTO rev_tenant FROM platform.design_revision
   WHERE design_revision_id = NEW.design_revision_id;
  IF rev_tenant IS DISTINCT FROM NEW.tenant_id THEN
    RAISE EXCEPTION 'TR-6: entity tenant % differs from design revision tenant %', NEW.tenant_id, rev_tenant;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER tr6 BEFORE INSERT OR UPDATE ON platform.entity
  FOR EACH ROW EXECUTE FUNCTION platform.tr6_tenant_consistency();

ALTER TABLE platform.entity ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform.entity FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform.entity
  -- NULLIF: after SET then RESET the setting is '' (not NULL); a bare ::uuid cast would raise an error
  -- on every query instead of returning no rows (self-finding CL-03-06-004, RC-058).
  USING (tenant_id = NULLIF(current_setting('peep.tenant_id', true), '')::uuid)
  WITH CHECK (tenant_id = NULLIF(current_setting('peep.tenant_id', true), '')::uuid);

-- A typed reference from a domain table: triple FK plus tenant_id (DR-010 + Part V.3 rule 4; CX-CL-03-06-D-003).
CREATE TABLE ws.design_object (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  kind text NOT NULL CHECK (kind = 'OBJECT'),
  design_revision_id uuid NOT NULL,
  PRIMARY KEY (id, design_revision_id),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id));

GRANT SELECT, INSERT, UPDATE ON platform.entity, platform.design_revision, ws.design_object TO peep_ent_app;

-- Fixture rows (tenants T1 = ...01, T2 = ...02; revisions R1 in T1, R2 in T2).
INSERT INTO platform.design_revision VALUES
  ('00000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000001'),
  ('00000000-0000-0000-0000-000000000002','10000000-0000-0000-0000-000000000002');
SET peep.tenant_id = '00000000-0000-0000-0000-000000000001';
INSERT INTO platform.entity VALUES ('00000000-0000-0000-0000-000000000001','a0000000-0000-0000-0000-000000000001','OBJECT','10000000-0000-0000-0000-000000000001');
SET peep.tenant_id = '00000000-0000-0000-0000-000000000002';
INSERT INTO platform.entity VALUES ('00000000-0000-0000-0000-000000000002','a0000000-0000-0000-0000-000000000002','OBJECT','10000000-0000-0000-0000-000000000002');
\set QUIET off

\echo '== E-01 owner, FORCE on, tenant unset. EXPECT 0 rows visible'
RESET peep.tenant_id;
SELECT count(*) AS visible FROM platform.entity;

\echo '== E-02 owner, FORCE on, tenant T1. EXPECT 1 row (T1 only)'
SET peep.tenant_id = '00000000-0000-0000-0000-000000000001';
SELECT tenant_id FROM platform.entity;

\echo '== E-03 owner, FORCE temporarily off, tenant unset. EXPECT 2 rows: shows FORCE is what binds the owner'
ALTER TABLE platform.entity NO FORCE ROW LEVEL SECURITY;
RESET peep.tenant_id;
SELECT count(*) AS visible FROM platform.entity;
ALTER TABLE platform.entity FORCE ROW LEVEL SECURITY;

SET ROLE peep_ent_app;
\echo '== E-04 app, tenant T1. EXPECT 1 row (T1 only)'
SET peep.tenant_id = '00000000-0000-0000-0000-000000000001';
SELECT tenant_id FROM platform.entity;

\echo '== E-05 app, tenant T1, insert a T2 row. EXPECT ERROR: violates row-level security policy'
INSERT INTO platform.entity VALUES ('00000000-0000-0000-0000-000000000002','a0000000-0000-0000-0000-000000000009','OBJECT','10000000-0000-0000-0000-000000000002');

\echo '== E-06 app, tenant T1, entity tagged T1 but in T2 revision R2. EXPECT ERROR: TR-6'
INSERT INTO platform.entity VALUES ('00000000-0000-0000-0000-000000000001','a0000000-0000-0000-0000-000000000008','OBJECT','10000000-0000-0000-0000-000000000002');

\echo '== E-07a app, tenant T1, retag own row as T2 within R1. EXPECT ERROR: TR-6 (fires before the policy check)'
UPDATE platform.entity SET tenant_id = '00000000-0000-0000-0000-000000000002';

\echo '== E-07b app, tenant T1, move own row to T2 and revision R2 (TR-6 satisfied). EXPECT ERROR: violates row-level security policy'
UPDATE platform.entity SET tenant_id = '00000000-0000-0000-0000-000000000002', design_revision_id = '10000000-0000-0000-0000-000000000002';

\echo '== E-08 app, tenant unset. EXPECT 0 rows visible'
RESET peep.tenant_id;
SELECT count(*) AS visible FROM platform.entity;

\echo '== E-09 app, tenant T1, typed reference with matching (id, kind, revision). EXPECT INSERT 0 1'
SET peep.tenant_id = '00000000-0000-0000-0000-000000000001';
INSERT INTO ws.design_object VALUES ('00000000-0000-0000-0000-000000000001','a0000000-0000-0000-0000-000000000001','OBJECT','10000000-0000-0000-0000-000000000001');

\echo '== E-10 app, typed reference to the same id in another revision. EXPECT ERROR: foreign key'
INSERT INTO ws.design_object VALUES ('00000000-0000-0000-0000-000000000001','a0000000-0000-0000-0000-000000000001','OBJECT','10000000-0000-0000-0000-000000000002');

\echo '== E-11 app, tenant T1, T1-tagged reference to the valid T2 entity triple. EXPECT ERROR: foreign key'
INSERT INTO ws.design_object VALUES ('00000000-0000-0000-0000-000000000001','a0000000-0000-0000-0000-000000000002','OBJECT','10000000-0000-0000-0000-000000000002');

\echo '== E-12 control: same reference with the tenant-less triple FK. EXPECT INSERT 0 1 (shows the gap D-003 found)'
RESET ROLE;
CREATE TABLE ws.design_object_triple_only (LIKE ws.design_object);
ALTER TABLE ws.design_object_triple_only ADD FOREIGN KEY (id, kind, design_revision_id)
    REFERENCES platform.entity(id, kind, design_revision_id);
INSERT INTO ws.design_object_triple_only VALUES ('00000000-0000-0000-0000-000000000001','a0000000-0000-0000-0000-000000000002','OBJECT','10000000-0000-0000-0000-000000000002');

RESET ROLE;
