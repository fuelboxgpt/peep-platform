-- Executable check of the Part V.3 / U.9 tenancy rules (answers CX-CL0102-D-001).
-- Representative subset of the PROPOSED DDL, not the full schema. Run with psql -v ON_ERROR_STOP=0
-- against an empty PostgreSQL >= 15 database; every "EXPECT" line states the expected outcome.
-- The application role 'peep_app' is not a superuser and not the table owner, so RLS applies to it.

\set QUIET on
DROP SCHEMA IF EXISTS platform, ws, kb, lib CASCADE;
DROP ROLE IF EXISTS peep_app;
CREATE ROLE peep_app LOGIN;
CREATE SCHEMA platform; CREATE SCHEMA ws; CREATE SCHEMA kb; CREATE SCHEMA lib;
GRANT USAGE ON SCHEMA platform, ws, kb, lib TO peep_app;

-- ---------------------------------------------------------------- V.3 tenant, organisation, membership
CREATE TABLE platform.tenant (
  tenant_id uuid PRIMARY KEY,
  name text NOT NULL,
  data_location text NOT NULL DEFAULT 'UNSPECIFIED');

CREATE TABLE platform.organisation (
  tenant_id uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  organisation_id uuid NOT NULL,
  name text NOT NULL,
  PRIMARY KEY (organisation_id),
  UNIQUE (tenant_id, organisation_id),               -- tenant-scoped key, target of composite FKs
  UNIQUE (tenant_id, name));

CREATE TABLE platform.user_account (
  user_id uuid PRIMARY KEY,
  display_name text NOT NULL);

CREATE TABLE platform.membership (
  tenant_id uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  user_id uuid NOT NULL REFERENCES platform.user_account(user_id),
  organisation_id uuid,
  roles text[] NOT NULL,
  PRIMARY KEY (tenant_id, user_id),
  FOREIGN KEY (tenant_id, organisation_id)            -- the organisation must belong to the same tenant
      REFERENCES platform.organisation(tenant_id, organisation_id));

-- ---------------------------------------------------------------- tenant-owned domain table with RLS
CREATE TABLE ws.project (
  tenant_id uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  project_id uuid NOT NULL PRIMARY KEY,
  organisation_id uuid NOT NULL,
  project_code text NOT NULL,
  UNIQUE (tenant_id, project_id),
  UNIQUE (tenant_id, project_code),
  FOREIGN KEY (tenant_id, organisation_id) REFERENCES platform.organisation(tenant_id, organisation_id));
ALTER TABLE ws.project ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON ws.project
  USING (tenant_id = current_setting('peep.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('peep.tenant_id', true)::uuid);
GRANT SELECT, INSERT, UPDATE, DELETE ON ws.project TO peep_app;

-- ---------------------------------------------------------------- knowledge table with the SYSTEM exception
CREATE TABLE kb.package_version (
  package_version_id uuid PRIMARY KEY,
  scope text NOT NULL CHECK (scope IN ('SYSTEM','TENANT')),
  tenant_id uuid REFERENCES platform.tenant(tenant_id),
  ref text NOT NULL,
  CHECK ((scope = 'SYSTEM') = (tenant_id IS NULL)));   -- NULL tenant if and only if SYSTEM scope
ALTER TABLE kb.package_version ENABLE ROW LEVEL SECURITY;
CREATE POLICY read_own_or_system ON kb.package_version FOR SELECT
  USING (tenant_id IS NULL OR tenant_id = current_setting('peep.tenant_id', true)::uuid);
CREATE POLICY write_own ON kb.package_version FOR INSERT
  WITH CHECK (tenant_id = current_setting('peep.tenant_id', true)::uuid);
CREATE POLICY update_own ON kb.package_version FOR UPDATE
  USING (tenant_id = current_setting('peep.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('peep.tenant_id', true)::uuid);
GRANT SELECT, INSERT, UPDATE ON kb.package_version TO peep_app;

-- ---------------------------------------------------------------- U.9 library tables with composite FKs
CREATE TABLE lib.block (
  tenant_id uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  block_id uuid NOT NULL PRIMARY KEY,
  block_key text NOT NULL,
  UNIQUE (tenant_id, block_id));
CREATE TABLE lib.block_version (
  tenant_id uuid NOT NULL,
  block_version_id uuid PRIMARY KEY,
  block_id uuid NOT NULL,
  semver text NOT NULL,
  FOREIGN KEY (tenant_id, block_id) REFERENCES lib.block(tenant_id, block_id));

-- ---------------------------------------------------------------- data (as owner, RLS not applied)
INSERT INTO platform.tenant VALUES ('00000000-0000-0000-0000-00000000000a','Tenant A','LOCAL'),
                                   ('00000000-0000-0000-0000-00000000000b','Tenant B','LOCAL');
INSERT INTO platform.organisation VALUES
  ('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000a1','Org A'),
  ('00000000-0000-0000-0000-00000000000b','00000000-0000-0000-0000-0000000000b1','Org B');
INSERT INTO platform.user_account VALUES ('00000000-0000-0000-0000-0000000000f1','User 1');
INSERT INTO ws.project VALUES
  ('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000c1','00000000-0000-0000-0000-0000000000a1','PRJ-A'),
  ('00000000-0000-0000-0000-00000000000b','00000000-0000-0000-0000-0000000000c2','00000000-0000-0000-0000-0000000000b1','PRJ-B');
INSERT INTO kb.package_version VALUES
  ('00000000-0000-0000-0000-0000000000d0','SYSTEM',NULL,'units.base'),
  ('00000000-0000-0000-0000-0000000000d1','TENANT','00000000-0000-0000-0000-00000000000a','pkg.a'),
  ('00000000-0000-0000-0000-0000000000d2','TENANT','00000000-0000-0000-0000-00000000000b','pkg.b');
INSERT INTO lib.block VALUES ('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000e1','leg.a');

\set QUIET off
\echo '== T-TEN-07 EXPECT ERROR (FK): membership in tenant A pointing at an organisation of tenant B'
INSERT INTO platform.membership VALUES ('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000f1','00000000-0000-0000-0000-0000000000b1','{ENGINEER}');
\echo '== T-TEN-07b EXPECT INSERT 0 1: same-tenant membership'
INSERT INTO platform.membership VALUES ('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000f1','00000000-0000-0000-0000-0000000000a1','{ENGINEER}');
\echo '== T-TEN-08 EXPECT ERROR (check): SYSTEM row with a tenant'
INSERT INTO kb.package_version VALUES ('00000000-0000-0000-0000-0000000000d9','SYSTEM','00000000-0000-0000-0000-00000000000a','bad');
\echo '== T-TEN-08b EXPECT ERROR (check): TENANT row without a tenant'
INSERT INTO kb.package_version VALUES ('00000000-0000-0000-0000-0000000000d8','TENANT',NULL,'bad');
\echo '== T-TEN-09 EXPECT ERROR (FK): block version in tenant B for a block of tenant A'
INSERT INTO lib.block_version VALUES ('00000000-0000-0000-0000-00000000000b','00000000-0000-0000-0000-0000000000e9','00000000-0000-0000-0000-0000000000e1','1.0.0');
\echo '== T-TEN-10 EXPECT ERROR (FK): project in tenant A for an organisation of tenant B'
INSERT INTO ws.project VALUES ('00000000-0000-0000-0000-00000000000a','00000000-0000-0000-0000-0000000000c9','00000000-0000-0000-0000-0000000000b1','PRJ-X');

SET ROLE peep_app;
\echo '== T-TEN-03 EXPECT 0 rows: tenant not set, project query fails closed'
SELECT count(*) AS visible_projects_without_tenant FROM ws.project;
SET peep.tenant_id = '00000000-0000-0000-0000-00000000000a';
\echo '== T-TEN-01 EXPECT 1 (PRJ-A only)'
SELECT count(*) AS visible_projects_tenant_a, string_agg(project_code, ',') FROM ws.project;
\echo '== T-TEN-01b EXPECT ERROR (RLS): tenant A inserting a tenant-B project'
INSERT INTO ws.project VALUES ('00000000-0000-0000-0000-00000000000b','00000000-0000-0000-0000-0000000000c8','00000000-0000-0000-0000-0000000000b1','PRJ-Y');
\echo '== T-TEN-04 EXPECT 2 (units.base SYSTEM + pkg.a)'
SELECT count(*) AS visible_packages, string_agg(ref, ',' ORDER BY ref) FROM kb.package_version;
\echo '== T-TEN-04b EXPECT UPDATE 0: SYSTEM row not writable by a tenant'
UPDATE kb.package_version SET ref = 'tampered' WHERE scope = 'SYSTEM';
\echo '== T-TEN-04c EXPECT ERROR (RLS): tenant inserting a SYSTEM row'
INSERT INTO kb.package_version VALUES ('00000000-0000-0000-0000-0000000000d7','SYSTEM',NULL,'fake.system');
RESET ROLE;
