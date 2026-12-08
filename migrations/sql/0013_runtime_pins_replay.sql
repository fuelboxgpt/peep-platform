-- 0013 — Lockfile section E (runtime pins), replay report and replay quarantine (task S2-REL, DR-062).
-- Sources: Rev 3.0 M_data (`wp2.lockfile_runtime_pin`, "required only when OD-06 is approved": OD-06 APPROVED by DR-062);
-- AIB Rev 1.1 §7.1 (section E fields), §7.2 items 3–4 (verification before any replay; quarantine for replay; deterministic
-- replay of every calculation run); S1 Rev 0.2 §7.2 I-9 (`replay(rev) → ReplayReport`), tests T2-13…T2-16.
-- Columns beyond M_data: python_version and container_image_digest (DR-062 item 1: Python pinned; container digest
-- information only, NULL outside a container). The replay report and the quarantine are NEW (S2-REL).
-- Compatibility: EXPAND. Forward-only (Rev 3.0 M.9).

SET ROLE peep_owner;

-- Section E; CONTENT, one row per revision, written with the lockfile header at submit (DR-062 item 1)
CREATE TABLE wp2.lockfile_runtime_pin (
  tenant_id                    uuid NOT NULL,
  design_revision_id           uuid PRIMARY KEY,
  evaluator_version            text NOT NULL CHECK (length(evaluator_version) BETWEEN 1 AND 100),
  unit_library_version         text NOT NULL CHECK (length(unit_library_version) BETWEEN 1 AND 100),
  instantiation_engine_version text NOT NULL CHECK (length(instantiation_engine_version) BETWEEN 1 AND 100),
  planner_version              text NOT NULL CHECK (length(planner_version) BETWEEN 1 AND 100),
  python_version               text NOT NULL CHECK (length(python_version) BETWEEN 1 AND 100),
  numeric_stack                jsonb NOT NULL CHECK (jsonb_typeof(numeric_stack) = 'object'),
  container_image_digest       text CHECK (container_image_digest ~ '^sha256:[0-9a-f]{64}$'),
  UNIQUE (tenant_id, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.lockfile(tenant_id, design_revision_id) ON DELETE CASCADE
);

-- One replay of a frozen revision (RECORD): integrity verification, runtime comparison and every run's comparison
CREATE TABLE wp2.replay_report (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'REPLAY_REPORT' CHECK (kind = 'REPLAY_REPORT'),
  design_revision_id   uuid NOT NULL,
  outcome              text NOT NULL CHECK (outcome IN ('REPRODUCED','REPRODUCED_WITHIN_TOLERANCE','NOT_REPRODUCED',
                                                        'PARTLY_REPLAYED','NOTHING_TO_REPLAY','INTEGRITY_FAILURE')),
  lockfile_hash        char(64) CHECK (lockfile_hash ~ '^[0-9a-f]{64}$'),
  integrity            jsonb NOT NULL,
  runtime              jsonb NOT NULL,
  runs                 jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(runs) = 'array'),
  actor_id             uuid NOT NULL,
  created_at           timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  UNIQUE (tenant_id, id)
);

-- A revision whose integrity verification failed is quarantined for replay (AIB §7.2 item 3); registry-less RECORD rows.
-- Lifting a quarantine is not part of S2 (S2REL-N-07).
CREATE TABLE wp2.replay_quarantine (
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  replay_report_id     uuid NOT NULL,
  code                 text NOT NULL CHECK (code IN ('LOCKFILE_INTEGRITY_FAILURE','STRUCTURE_HASH_MISMATCH')),
  mismatches           jsonb NOT NULL CHECK (jsonb_typeof(mismatches) = 'array'),
  created_at           timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (design_revision_id, replay_report_id),
  FOREIGN KEY (tenant_id, replay_report_id) REFERENCES wp2.replay_report(tenant_id, id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id)
);

INSERT INTO platform.entity_kind VALUES ('REPLAY_REPORT', 'WP2', true, 'RECORD', 'wp2.replay_report');

CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON wp2.lockfile_runtime_pin
  FOR EACH ROW EXECUTE FUNCTION platform.tr3_mutability('CONTENT');
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['wp2.replay_report','wp2.replay_quarantine'] LOOP
    EXECUTE format('CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr3_mutability(''RECORD'')', t);
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION wp2.tr_insert_only()', t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['wp2.lockfile_runtime_pin','wp2.replay_report','wp2.replay_quarantine'] LOOP
    EXECUTE format('CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr6_tenant_consistency()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
END $$;

-- WORKING freezes now also report P7 (AIB §6.3: P7 "— (reported)" for WORKING; S1 T2-12 / N-02 "a WORKING freeze
-- succeeds and records the stale list"). Evaluations stored before 0013 keep P1–P6: the check runs at insert only.
CREATE OR REPLACE FUNCTION wp2.expected_preconditions(p_class text) RETURNS TABLE (precondition text, blocking boolean)
  LANGUAGE sql IMMUTABLE AS $$
  SELECT 'P' || g, NOT (p_class = 'WORKING' AND g IN (6, 7))
    FROM generate_series(1, CASE WHEN p_class = 'WORKING' THEN 7 ELSE 9 END) AS g $$;

GRANT SELECT, INSERT, DELETE ON wp2.lockfile_runtime_pin TO peep_wp2;
GRANT SELECT, INSERT ON wp2.replay_report, wp2.replay_quarantine TO peep_wp2;
GRANT SELECT ON wp2.lockfile_runtime_pin, wp2.replay_report, wp2.replay_quarantine TO peep_integrity;

RESET ROLE;
