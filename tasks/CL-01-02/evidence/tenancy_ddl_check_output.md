# Output of tenancy_ddl_check.sql

PostgreSQL 16.15, run on 2026-12-05 in the Claude cloud workspace with `psql -X -f tasks/CL-01-02/evidence/tenancy_ddl_check.sql` (ON_ERROR_STOP off, so expected errors are shown).

```text
== T-TEN-07 EXPECT ERROR (FK): membership in tenant A pointing at an organisation of tenant B
psql:tasks/CL-01-02/evidence/tenancy_ddl_check.sql:103: ERROR:  insert or update on table "membership" violates foreign key constraint "membership_tenant_id_organisation_id_fkey"
DETAIL:  Key (tenant_id, organisation_id)=(00000000-0000-0000-0000-00000000000a, 00000000-0000-0000-0000-0000000000b1) is not present in table "organisation".
== T-TEN-07b EXPECT INSERT 0 1: same-tenant membership
INSERT 0 1
== T-TEN-08 EXPECT ERROR (check): SYSTEM row with a tenant
psql:tasks/CL-01-02/evidence/tenancy_ddl_check.sql:107: ERROR:  new row for relation "package_version" violates check constraint "package_version_check"
DETAIL:  Failing row contains (00000000-0000-0000-0000-0000000000d9, SYSTEM, 00000000-0000-0000-0000-00000000000a, bad).
== T-TEN-08b EXPECT ERROR (check): TENANT row without a tenant
psql:tasks/CL-01-02/evidence/tenancy_ddl_check.sql:109: ERROR:  new row for relation "package_version" violates check constraint "package_version_check"
DETAIL:  Failing row contains (00000000-0000-0000-0000-0000000000d8, TENANT, null, bad).
== T-TEN-09 EXPECT ERROR (FK): block version in tenant B for a block of tenant A
psql:tasks/CL-01-02/evidence/tenancy_ddl_check.sql:111: ERROR:  insert or update on table "block_version" violates foreign key constraint "block_version_tenant_id_block_id_fkey"
DETAIL:  Key (tenant_id, block_id)=(00000000-0000-0000-0000-00000000000b, 00000000-0000-0000-0000-0000000000e1) is not present in table "block".
== T-TEN-10 EXPECT ERROR (FK): project in tenant A for an organisation of tenant B
psql:tasks/CL-01-02/evidence/tenancy_ddl_check.sql:113: ERROR:  insert or update on table "project" violates foreign key constraint "project_tenant_id_organisation_id_fkey"
DETAIL:  Key (tenant_id, organisation_id)=(00000000-0000-0000-0000-00000000000a, 00000000-0000-0000-0000-0000000000b1) is not present in table "organisation".
SET
== T-TEN-03 EXPECT 0 rows: tenant not set, project query fails closed
 visible_projects_without_tenant 
---------------------------------
                               0
(1 row)

SET
== T-TEN-01 EXPECT 1 (PRJ-A only)
 visible_projects_tenant_a | string_agg 
---------------------------+------------
                         1 | PRJ-A
(1 row)

== T-TEN-01b EXPECT ERROR (RLS): tenant A inserting a tenant-B project
psql:tasks/CL-01-02/evidence/tenancy_ddl_check.sql:122: ERROR:  new row violates row-level security policy for table "project"
== T-TEN-04 EXPECT 2 (units.base SYSTEM + pkg.a)
 visible_packages |    string_agg    
------------------+------------------
                2 | pkg.a,units.base
(1 row)

== T-TEN-04b EXPECT UPDATE 0: SYSTEM row not writable by a tenant
UPDATE 0
== T-TEN-04c EXPECT ERROR (RLS): tenant inserting a SYSTEM row
psql:tasks/CL-01-02/evidence/tenancy_ddl_check.sql:128: ERROR:  new row violates row-level security policy for table "package_version"
RESET
```
