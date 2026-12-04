# Output of `entity_rls_check.sql` (CL-03-06, answers CX-CL-03-06-D-001 and D-003)

| Field | Value |
|---|---|
| Server | PostgreSQL 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1), local cluster in the Claude workspace |
| Database | fresh `peep_entity_check`, created for this run |
| Date | 2026-12-05 |
| Scope | Representative subset: `platform.design_revision`, `platform.entity` (ENABLE + FORCE RLS, TR-6), `ws.design_object` (typed reference: triple FK plus `tenant_id`). It is **not** the full S1 schema |

## Result summary

| Test | What it checks | Expected | Observed |
|---|---|---|---|
| E-01 | FORCE binds the table owner; unset tenant | 0 rows | 0 rows ✔ |
| E-02 | Owner with tenant T1 | T1 row only | T1 row only ✔ |
| E-03 | Control: FORCE off → owner bypasses RLS | 2 rows | 2 rows ✔ |
| E-04 | Application role with tenant T1 | T1 row only | T1 row only ✔ |
| E-05 | Insert into another tenant | RLS error | RLS error ✔ |
| E-06 | Entity tenant ≠ revision tenant | TR-6 error | TR-6 error ✔ |
| E-07a | Retag own row to another tenant | rejected (TR-6 fires first) | TR-6 error ✔ |
| E-07b | Move row to another tenant and revision (TR-6 satisfied) | RLS error | RLS error ✔ |
| E-08 | Application role after RESET of the tenant setting | 0 rows | 0 rows ✔ |
| E-09 | Typed reference, matching (tenant, id, kind, revision) | insert succeeds | INSERT 0 1 ✔ |
| E-10 | Typed reference to the same id in another revision | FK error | FK error ✔ |
| E-11 | T1 reference to the valid T2 entity triple (D-003) | FK error | FK error ✔ |
| E-12 | Control: the same reference through a tenant-less triple FK | insert succeeds (shows the gap) | INSERT 0 1 ✔ |

**Defect found while running (CL-03-06-004).** The first run used the Part V.3 policy text exactly as written, `current_setting('peep.tenant_id', true)::uuid`. After a session sets the tenant and then resets it, the setting holds `''`, not NULL. E-01 and E-08 then failed with `invalid input syntax for type uuid: ""` instead of returning 0 rows. The policy now uses `NULLIF(current_setting('peep.tenant_id', true), '')::uuid`. Part V.3 has been corrected (RC-058). The CL-01-02 evidence script still has the old form; it is kept unchanged as the historical record, and its tests never reset the setting, so their results are unaffected.

**Rework r3 (CX-CL-03-06-D-003).** The r2 version referenced `platform.entity` by the triple `(id, kind, design_revision_id)` only, so the referencing row's tenant was never checked (Codex r2). The typed-reference FK now includes `tenant_id` and targets `UNIQUE (tenant_id, id, kind, design_revision_id)` on the entity. E-11 shows the cross-tenant reference rejected; control E-12 shows the same row accepted by the old tenant-less FK.

## Raw psql output (third run, r3)

```text
== E-01 owner, FORCE on, tenant unset. EXPECT 0 rows visible
RESET
 visible 
---------
       0

== E-02 owner, FORCE on, tenant T1. EXPECT 1 row (T1 only)
SET
              tenant_id               
--------------------------------------
 00000000-0000-0000-0000-000000000001

== E-03 owner, FORCE temporarily off, tenant unset. EXPECT 2 rows: shows FORCE is what binds the owner
ALTER TABLE
RESET
 visible 
---------
       2

ALTER TABLE
SET
== E-04 app, tenant T1. EXPECT 1 row (T1 only)
SET
              tenant_id               
--------------------------------------
 00000000-0000-0000-0000-000000000001

== E-05 app, tenant T1, insert a T2 row. EXPECT ERROR: violates row-level security policy
psql:entity_rls_check.sql:101: ERROR:  new row violates row-level security policy for table "entity"
== E-06 app, tenant T1, entity tagged T1 but in T2 revision R2. EXPECT ERROR: TR-6
psql:entity_rls_check.sql:104: ERROR:  TR-6: entity tenant 00000000-0000-0000-0000-000000000001 differs from design revision tenant 00000000-0000-0000-0000-000000000002
CONTEXT:  PL/pgSQL function platform.tr6_tenant_consistency() line 7 at RAISE
== E-07a app, tenant T1, retag own row as T2 within R1. EXPECT ERROR: TR-6 (fires before the policy check)
psql:entity_rls_check.sql:107: ERROR:  TR-6: entity tenant 00000000-0000-0000-0000-000000000002 differs from design revision tenant 00000000-0000-0000-0000-000000000001
CONTEXT:  PL/pgSQL function platform.tr6_tenant_consistency() line 7 at RAISE
== E-07b app, tenant T1, move own row to T2 and revision R2 (TR-6 satisfied). EXPECT ERROR: violates row-level security policy
psql:entity_rls_check.sql:110: ERROR:  new row violates row-level security policy for table "entity"
== E-08 app, tenant unset. EXPECT 0 rows visible
RESET
 visible 
---------
       0

== E-09 app, tenant T1, typed reference with matching (id, kind, revision). EXPECT INSERT 0 1
SET
INSERT 0 1
== E-10 app, typed reference to the same id in another revision. EXPECT ERROR: foreign key
psql:entity_rls_check.sql:121: ERROR:  insert or update on table "design_object" violates foreign key constraint "design_object_tenant_id_id_kind_design_revision_id_fkey"
DETAIL:  Key (tenant_id, id, kind, design_revision_id)=(00000000-0000-0000-0000-000000000001, a0000000-0000-0000-0000-000000000001, OBJECT, 10000000-0000-0000-0000-000000000002) is not present in table "entity".
== E-11 app, tenant T1, T1-tagged reference to the valid T2 entity triple. EXPECT ERROR: foreign key
psql:entity_rls_check.sql:124: ERROR:  insert or update on table "design_object" violates foreign key constraint "design_object_tenant_id_id_kind_design_revision_id_fkey"
DETAIL:  Key (tenant_id, id, kind, design_revision_id)=(00000000-0000-0000-0000-000000000001, a0000000-0000-0000-0000-000000000002, OBJECT, 10000000-0000-0000-0000-000000000002) is not present in table "entity".
== E-12 control: same reference with the tenant-less triple FK. EXPECT INSERT 0 1 (shows the gap D-003 found)
RESET
CREATE TABLE
ALTER TABLE
INSERT 0 1
RESET
```
