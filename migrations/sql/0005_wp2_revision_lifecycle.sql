-- 0005 — WP2 revision lifecycle, freeze evaluation storage, revision copy support (task CL-11e)
-- Compatibility: EXPAND (new columns, one new table). Forward-only (Rev 3.0 M.9).
-- Sources: S1 Rev 0.2 §4.6, §4.9, §6.3 (copy), §7.2 I-1; CP §3.5; Rev 1.1 §6.1–6.2, §7.1–7.2.
-- Requirement IDs refer to tasks/CL-11e/TASK_PACKET.md.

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

-- ======================================================================= R-05 freeze evaluation: idempotency and assessment
-- request_freeze(…, idempotency_key) (S1 §7.2 I-1). The key is unique per revision; a replay with the same class returns
-- the stored evaluation, a different class is IDEMPOTENCY_KEY_REUSED. Columns are nullable so that rows written by
-- earlier code (tests of CL-11a) stay valid.
ALTER TABLE wp2.freeze_evaluation
  ADD COLUMN idempotency_key  text CHECK (idempotency_key IS NULL OR length(idempotency_key) BETWEEN 1 AND 200),
  -- S1 §4.9 "Assessment: recorded as UNKNOWN with basis (no WP5 evaluation in S1, Rev 1.1 §6.2)". NEW (N-79): stored on
  -- the evaluation until WP5 owns an assessment record.
  ADD COLUMN assessment       text CHECK (assessment IS NULL OR assessment IN ('UNKNOWN','PASS','FAIL','CONDITIONAL')),
  ADD COLUMN assessment_basis text,
  ADD COLUMN content_hash     char(64) CHECK (content_hash IS NULL OR content_hash ~ '^[0-9a-f]{64}$'),
  ADD COLUMN lockfile_hash    char(64) CHECK (lockfile_hash IS NULL OR lockfile_hash ~ '^[0-9a-f]{64}$'),
  ADD CONSTRAINT freeze_evaluation_assessment_basis CHECK ((assessment IS NULL) = (assessment_basis IS NULL));
CREATE UNIQUE INDEX ux_freeze_idempotency ON wp2.freeze_evaluation (design_revision_id, idempotency_key)
  WHERE idempotency_key IS NOT NULL;

-- ======================================================================= R-02 lifecycle transition records
-- return_to_draft(comments) and reject(reason) carry text that no existing column holds (S1 §7.2 I-1). NEW (N-77):
-- one RECORD row per transition, written in the same transaction before the state changes (a REJECTED revision accepts
-- no RECORD rows, S1 §6.3 matrix).
CREATE TABLE wp2.revision_transition (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  design_revision_id uuid NOT NULL,
  from_state         text NOT NULL CHECK (from_state IN ('DRAFT','IN_REVIEW','FROZEN')),
  to_state           text NOT NULL CHECK (to_state IN ('IN_REVIEW','DRAFT','FROZEN','REJECTED','SUPERSEDED')),
  note               text,
  actor_id           uuid NOT NULL,
  occurred_at        timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  CHECK (to_state NOT IN ('DRAFT','REJECTED') OR length(btrim(coalesce(note, ''))) > 0)
);
CREATE INDEX ix_revision_transition_rev ON wp2.revision_transition (design_revision_id, occurred_at);

CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON wp2.revision_transition FOR EACH ROW
  EXECUTE FUNCTION platform.tr6_tenant_consistency();
CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON wp2.revision_transition FOR EACH ROW
  EXECUTE FUNCTION platform.tr3_mutability('RECORD');
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp2.revision_transition FOR EACH STATEMENT
  EXECUTE FUNCTION wp2.tr_package_immutable();
ALTER TABLE wp2.revision_transition ENABLE ROW LEVEL SECURITY;
ALTER TABLE wp2.revision_transition FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON wp2.revision_transition USING (tenant_id = platform.current_tenant())
  WITH CHECK (tenant_id = platform.current_tenant());

GRANT SELECT, INSERT ON wp2.revision_transition TO peep_wp2;
GRANT SELECT ON wp2.revision_transition TO peep_wp3, peep_wp4a, peep_wp5, peep_ai, peep_integrity;

-- ======================================================================= R-04 content_hash covers the instantiation records
-- wp4a.structure_operation is a CONTENT table (0003), so the revision content_hash covers it (S1 §4.6); WP2 reads it like
-- the other WP4A instance tables (0003 grants them already).
GRANT SELECT ON wp4a.structure_operation TO peep_wp2, peep_wp3, peep_wp5, peep_integrity;

RESET ROLE;
