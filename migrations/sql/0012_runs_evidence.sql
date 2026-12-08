-- 0012 — Calculation run, method outputs, rule results, assessment, artefact and evidence (task S2-RUN-b, DR-057/058).
-- Sources: Rev 3.0 M_data (`wp5.calculation_run`, `wp5.constraint_result`, `wp5.run_output`, `wp2.artifact`,
-- `wp2.evidence`, `wp2.assessment_record`), D.7 (assessment), D.11.2/D.11.3 (execution, status per context), B (fidelity).
-- RECORD rows: insert-only (TR-3 'RECORD'); allowed in DRAFT and IN_REVIEW (DR-058 Q-17, checked by the run service).
-- Ownership: runs, outputs and rule results WP5 (M_data; S1 §6.2 lists CALCULATION_RUN under WP2: discrepancy S2RB-N-01);
-- artefacts, evidence and assessments WP2 (M_data and S1 §6.2). Columns beyond M_data: NEW (S2-RUN-b).
-- Compatibility: EXPAND. Forward-only (Rev 3.0 M.9).

SET ROLE peep_owner;

CREATE FUNCTION wp2.tr_insert_only() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  PERFORM platform.raise_code('RUN_IMMUTABLE', format('%s rows are records (%s)', TG_TABLE_NAME, TG_OP));
  RETURN NULL;
END $$;

-- Content-addressed artefact; the bytes are kept in the database in S2 (DR-057 item 4). Tenant-scoped (RLS).
CREATE TABLE wp2.artifact (
  tenant_id        uuid NOT NULL,
  id               uuid PRIMARY KEY,
  sha256           char(64) NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
  size_bytes       bigint NOT NULL CHECK (size_bytes >= 0),
  media_type       text NOT NULL,
  storage_uri      text NOT NULL,                                     -- 'db:sha256:<hash>'
  classification   text NOT NULL CHECK (classification IN ('PUBLIC','INTERNAL','CONFIDENTIAL','CUSTOMER_IP','SECRET_REF')),
  retention_class  text NOT NULL,
  content          bytea NOT NULL,
  created_at       timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id) REFERENCES platform.tenant(tenant_id),
  UNIQUE (tenant_id, sha256),
  UNIQUE (tenant_id, id),
  CHECK (size_bytes = octet_length(content))
);

CREATE TABLE wp5.calculation_run (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'CALCULATION_RUN' CHECK (kind = 'CALCULATION_RUN'),
  design_revision_id   uuid NOT NULL,
  plan_hash            char(64) NOT NULL CHECK (plan_hash ~ '^[0-9a-f]{64}$'),
  input_snapshot_hash  char(64) NOT NULL CHECK (input_snapshot_hash ~ '^[0-9a-f]{64}$'),
  lockfile_hash        char(64) NOT NULL CHECK (lockfile_hash ~ '^[0-9a-f]{64}$'),
  runtime_manifest     jsonb NOT NULL,
  idempotency_key      text NOT NULL CHECK (length(idempotency_key) BETWEEN 1 AND 200),
  status               text NOT NULL CHECK (status IN ('COMPLETED','COMPLETED_WITH_FINDINGS','FAILED')),
  outputs_artifact_id  uuid,
  output_hash          char(64) CHECK (output_hash ~ '^[0-9a-f]{64}$'),
  findings             jsonb NOT NULL DEFAULT '[]',
  revision_state       text NOT NULL CHECK (revision_state IN ('DRAFT','IN_REVIEW')),
  actor_id             uuid NOT NULL,
  started_at           timestamptz NOT NULL,
  completed_at         timestamptz NOT NULL,
  replay_of            uuid,
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, outputs_artifact_id) REFERENCES wp2.artifact(tenant_id, id),
  FOREIGN KEY (tenant_id, replay_of) REFERENCES wp5.calculation_run(tenant_id, id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  UNIQUE (design_revision_id, idempotency_key),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, id, design_revision_id),
  CHECK ((status = 'FAILED') = (output_hash IS NULL)),
  CHECK ((output_hash IS NULL) = (outputs_artifact_id IS NULL))
);
CREATE INDEX ix_run_latest ON wp5.calculation_run (design_revision_id, completed_at DESC);

-- One method output per analysis, output and operating context (D.11.3: status per context).
CREATE TABLE wp5.run_output (
  tenant_id            uuid NOT NULL,
  run_id               uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  binding_key          text NOT NULL,                                -- <stage>::<ANALYSIS>
  method               text NOT NULL,                                -- key@version
  output               text NOT NULL,                                -- manifest output name
  definition           text NOT NULL,
  context_key          text NOT NULL,                                -- operating context key or DESIGN_WIDE
  value                double precision,
  unit                 text,
  status               text NOT NULL,                                -- OK or the catalogued method status
  FOREIGN KEY (tenant_id, run_id, design_revision_id) REFERENCES wp5.calculation_run(tenant_id, id, design_revision_id),
  PRIMARY KEY (run_id, binding_key, output, context_key),
  CHECK (status IN ('OK','OUT_OF_MODEL_RANGE') OR value IS NULL),          -- D.11.3: out-of-range values are kept
  CHECK (status <> 'OK' OR value IS NOT NULL)
);

CREATE TABLE wp5.constraint_result (
  tenant_id              uuid NOT NULL,
  id                     uuid PRIMARY KEY,
  kind                   text NOT NULL DEFAULT 'CONSTRAINT_RESULT' CHECK (kind = 'CONSTRAINT_RESULT'),
  design_revision_id     uuid NOT NULL,
  run_id                 uuid NOT NULL,
  constraint_instance_id uuid NOT NULL,             -- no FK: a DRAFT may delete the allocation; the record stays
  constraint_key         text NOT NULL,
  stage_path             text NOT NULL,
  severity               text NOT NULL CHECK (severity IN ('HARD','SOFT','PREFERENCE')),   -- constraint schema enum
  context_key            text,                                       -- NULL: one result over the envelope
  result                 text NOT NULL CHECK (result IN ('PASS','FAIL','UNKNOWN','ERROR','NOT_APPLICABLE')),
  code                   text,
  margin                 double precision,
  margin_unit            text,
  relative_margin        double precision,
  governing_context_key  text,
  explanation            jsonb NOT NULL,
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, run_id, design_revision_id) REFERENCES wp5.calculation_run(tenant_id, id, design_revision_id),
  UNIQUE (run_id, constraint_instance_id, context_key),
  CHECK (result IN ('PASS','FAIL') OR margin IS NULL),
  CHECK ((margin IS NULL) = (margin_unit IS NULL))
);
CREATE INDEX ix_cr_open ON wp5.constraint_result (design_revision_id, constraint_instance_id)
  WHERE result IN ('FAIL','UNKNOWN','ERROR');

CREATE TABLE wp2.assessment_record (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'ASSESSMENT_RECORD' CHECK (kind = 'ASSESSMENT_RECORD'),
  design_revision_id   uuid NOT NULL,
  run_id               uuid NOT NULL,
  run_kind             text NOT NULL DEFAULT 'CALCULATION_RUN' CHECK (run_kind = 'CALCULATION_RUN'),
  assessment           text NOT NULL CHECK (assessment IN ('FEASIBLE','INCOMPLETE','INFEASIBLE')),
  counts               jsonb NOT NULL,
  reasons              jsonb NOT NULL DEFAULT '[]',
  created_at           timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, run_id, run_kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  UNIQUE (run_id)
);

CREATE TABLE wp2.evidence (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  kind                 text NOT NULL DEFAULT 'EVIDENCE_REFERENCE' CHECK (kind = 'EVIDENCE_REFERENCE'),
  design_revision_id   uuid NOT NULL,
  evidence_type        text NOT NULL CHECK (evidence_type IN ('CALCULATION','SIMULATION','BUILD','ANALYSIS','TEST','REVIEW',
                                                              'MANUAL_IMPORT')),
  fidelity             text NOT NULL CHECK (fidelity IN ('L0','L1','L2','L3','L4','L5','L6')),
  status               text NOT NULL CHECK (status IN ('REVIEW_REQUIRED','ACCEPTED','REJECTED','STALE','IMPORTED_MANUAL')),
  producer_id          uuid NOT NULL,
  producer_kind        text NOT NULL,
  artifact_id          uuid,
  created_at           timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, artifact_id) REFERENCES wp2.artifact(tenant_id, id),
  FOREIGN KEY (tenant_id, producer_id, producer_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  UNIQUE (producer_id, evidence_type)
);

INSERT INTO platform.entity_kind VALUES
  ('CALCULATION_RUN',    'WP5', true, 'RECORD', 'wp5.calculation_run'),
  ('CONSTRAINT_RESULT',  'WP5', true, 'RECORD', 'wp5.constraint_result'),
  ('ASSESSMENT_RECORD',  'WP2', true, 'RECORD', 'wp2.assessment_record'),
  ('EVIDENCE_REFERENCE', 'WP2', true, 'RECORD', 'wp2.evidence');

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['wp5.calculation_run','wp5.run_output','wp5.constraint_result','wp2.assessment_record',
                           'wp2.evidence'] LOOP
    EXECUTE format('CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr6_tenant_consistency()', t);
    EXECUTE format('CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr3_mutability(''RECORD'')', t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['wp5.calculation_run','wp5.run_output','wp5.constraint_result','wp2.assessment_record',
                           'wp2.evidence','wp2.artifact'] LOOP
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION wp2.tr_insert_only()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
END $$;
CREATE TRIGGER tr_insert_only BEFORE UPDATE OR DELETE ON wp2.artifact FOR EACH ROW EXECUTE FUNCTION wp2.tr_insert_only();

-- The freeze evaluation names the revision's latest run and whether it was current (packet PR b "freeze link")
ALTER TABLE wp2.freeze_evaluation
  ADD COLUMN run_id      uuid,
  ADD COLUMN run_current boolean,
  ADD CONSTRAINT freeze_evaluation_run CHECK ((run_id IS NULL) = (run_current IS NULL)),
  ADD CONSTRAINT freeze_evaluation_run_fk FOREIGN KEY (tenant_id, run_id) REFERENCES wp5.calculation_run(tenant_id, id);

-- WP5 writes runs, outputs and rule results; WP2 artefacts, evidence and assessments (WP5 through WP2's evidence port)
GRANT SELECT, INSERT ON wp5.calculation_run, wp5.run_output, wp5.constraint_result TO peep_wp5;
GRANT SELECT, INSERT ON wp2.artifact, wp2.evidence, wp2.assessment_record TO peep_wp2;
GRANT SELECT ON wp5.calculation_run, wp5.run_output, wp5.constraint_result, wp2.artifact, wp2.evidence,
  wp2.assessment_record TO peep_integrity;

RESET ROLE;
