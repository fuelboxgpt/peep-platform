-- 0024 — S3-SEL: component selection records (MM-07.06, schema comp; task S3-SEL, DR-072 PROPOSED).
-- Sources: Rev 3.0 M_data schema comp ("selection_report (RECORD) … candidate_evaluation"); H.5 ("Results are stored as
-- RECORD-kind candidate_evaluation rows linked to a selection report and to the knowledge versions used. Selecting a
-- candidate is a command that creates a component assignment in DRAFT, with the decision record attached"); O.7 WF-06
-- (comp.selection_report RECORD); B.9 (DesignDecision); D.13 (candidate set hash).
-- Rev 3.0 names the tables without columns: every column is NEW (S3-SEL), PROPOSED (DR-072). The decision record of an
-- applied selection is its own RECORD table (comp.selection_decision, NEW) so the report rows stay insert-only.
-- Ownership: MOD-07 (role peep_wp6). The rows link to a design revision but are not revision content: they are not
-- registered in platform.entity, not copied to a child draft and not part of the content hash, so no selection record
-- reaches the freeze, the release check, the lockfile or replay (H.5 "candidate evaluation never mutates the design
-- revision"). Numbered 0024; revises 0023 (S3-ENV). Compatibility: EXPAND (new tables only). Forward-only (M.9).

SET ROLE peep_owner;

CREATE TABLE comp.selection_report (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  design_revision_id   uuid NOT NULL,
  idempotency_key      text NOT NULL CHECK (length(idempotency_key) BETWEEN 1 AND 200),
  request_hash         char(64) NOT NULL CHECK (request_hash ~ '^[0-9a-f]{64}$'),
  request              jsonb NOT NULL,
  candidate_set_hash   char(64) NOT NULL CHECK (candidate_set_hash ~ '^[0-9a-f]{64}$'),   -- D.13
  design_version       integer NOT NULL CHECK (design_version >= 1),
  design_snapshot      jsonb NOT NULL,                     -- input, plan and lockfile hashes the candidates were copied from
  status               text NOT NULL CHECK (status IN ('COMPLETED','EMPTY_FEASIBLE_SET')),
  counts               jsonb NOT NULL,
  artifact_id          uuid NOT NULL,
  artifact_sha256      char(64) NOT NULL CHECK (artifact_sha256 ~ '^[0-9a-f]{64}$'),
  software             jsonb NOT NULL,
  actor_id             uuid NOT NULL,
  started_at           timestamptz NOT NULL,
  completed_at         timestamptz NOT NULL,
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, artifact_id) REFERENCES wp2.artifact(tenant_id, id),
  UNIQUE (design_revision_id, idempotency_key),
  UNIQUE (tenant_id, id)
);
CREATE INDEX ix_selection_revision ON comp.selection_report (design_revision_id, completed_at DESC);

-- One row per candidate of a report (H.5). outcome: REJECTED (hard screen), DOMINATED or PARETO (feasible).
CREATE TABLE comp.candidate_evaluation (
  tenant_id             uuid NOT NULL,
  id                    uuid PRIMARY KEY,
  selection_report_id   uuid NOT NULL,
  component_revision_id uuid NOT NULL,
  ordinal               integer NOT NULL CHECK (ordinal >= 1),        -- position in the request
  stage                 text NOT NULL CHECK (stage IN ('PRE_SCREEN','EVALUATION')),
  outcome               text NOT NULL CHECK (outcome IN ('REJECTED','DOMINATED','PARETO')),
  front_rank            integer CHECK (front_rank IS NULL OR front_rank >= 1),
  rejections            jsonb NOT NULL DEFAULT '[]',
  objectives            jsonb NOT NULL DEFAULT '{}',
  dominated_by          jsonb NOT NULL DEFAULT '[]',
  result_digest         char(64) CHECK (result_digest IS NULL OR result_digest ~ '^[0-9a-f]{64}$'),
  run_hashes            jsonb,
  component_content_hash char(64) CHECK (component_content_hash IS NULL OR component_content_hash ~ '^[0-9a-f]{64}$'),  -- NULL: OPEN
  approval              text NOT NULL CHECK (approval IN ('NONE','APPROVED_FOR_DESIGN')),
  fixture               boolean NOT NULL,
  FOREIGN KEY (tenant_id, selection_report_id) REFERENCES comp.selection_report(tenant_id, id),
  FOREIGN KEY (tenant_id, component_revision_id) REFERENCES comp.component_revision(tenant_id, id),
  UNIQUE (selection_report_id, component_revision_id),
  UNIQUE (selection_report_id, ordinal),
  CHECK ((outcome = 'REJECTED') = (jsonb_array_length(rejections) > 0)),
  CHECK ((outcome = 'PARETO') = (front_rank IS NOT NULL)),
  CHECK (outcome = 'REJECTED' OR stage = 'EVALUATION')
);

-- The decision record attached to an applied selection (H.5, B.9): at most one per report.
CREATE TABLE comp.selection_decision (
  tenant_id             uuid NOT NULL,
  id                    uuid PRIMARY KEY,
  selection_report_id   uuid NOT NULL UNIQUE,
  component_revision_id uuid NOT NULL,
  positions             jsonb NOT NULL,
  rationale             text NOT NULL CHECK (length(btrim(rationale)) BETWEEN 1 AND 4000),
  on_front              boolean NOT NULL,
  design_version        integer NOT NULL CHECK (design_version >= 1),   -- the version the assignment produced
  findings              jsonb NOT NULL DEFAULT '[]',     -- e.g. WINDING_NOT_DESIGNED_FOR_CORE (PR-S3SEL-001)
  actor_id              uuid NOT NULL,
  decided_at            timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, selection_report_id) REFERENCES comp.selection_report(tenant_id, id),
  FOREIGN KEY (tenant_id, component_revision_id) REFERENCES comp.component_revision(tenant_id, id),
  -- PR-S3SEL-003: a decision names a candidate of its own report
  FOREIGN KEY (selection_report_id, component_revision_id)
      REFERENCES comp.candidate_evaluation(selection_report_id, component_revision_id)
);

-- PR-S3SEL-003: never a decision for a candidate the hard screen rejected (the service checks the verified artefact
-- first; this guard holds even if a service check is bypassed)
CREATE FUNCTION comp.tr_decision_feasible() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  IF EXISTS (SELECT 1 FROM comp.candidate_evaluation e WHERE e.selection_report_id = NEW.selection_report_id
              AND e.component_revision_id = NEW.component_revision_id AND e.outcome = 'REJECTED') THEN
    PERFORM platform.raise_code('SELECTION_CANDIDATE_REJECTED',
                                format('candidate %s of selection %s was rejected', NEW.component_revision_id,
                                       NEW.selection_report_id));
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER tr_decision_feasible BEFORE INSERT ON comp.selection_decision
  FOR EACH ROW EXECUTE FUNCTION comp.tr_decision_feasible();

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['comp.selection_report','comp.candidate_evaluation','comp.selection_decision'] LOOP
    EXECUTE format('CREATE TRIGGER tr_insert_only BEFORE UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION comp.tr_insert_only()', t);
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION wp2.tr_package_immutable()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
END $$;

GRANT SELECT, INSERT ON comp.selection_report, comp.candidate_evaluation, comp.selection_decision TO peep_wp6;
GRANT SELECT ON comp.selection_report, comp.candidate_evaluation, comp.selection_decision TO peep_integrity;

RESET ROLE;
