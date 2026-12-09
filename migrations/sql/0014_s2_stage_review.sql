-- 0014 — S2 stage review fixes (task S2-ST; tasks/S2/REVIEW_claude_S2ST_r1.md PR-S2ST-001, -002, -010, -012).
-- Sources: AIB Rev 1.1 §8.2 (lock stages are milestones recorded on the design by WP2), §16 I-1 `record_milestone`;
-- S1 Rev 0.2 §7.2 I-1 `record_milestone(rev, lock_stage)` (precondition DRAFT, error LOCK_STAGE_PASSED), T2-19 (N-14),
-- T2-11 (P-23, P-24: "links to the result, element path and context"); Rev 3.0 M_data table lists
-- (`wp2.evidence_link`, `wp5.constraint_definition_version`) and S_roadmap S2 "DB changes"; DR-058 item 3 (no run,
-- result, assessment or evidence on a FROZEN revision except replay).
-- Rev 3.0 names the two tables without columns: every column below is NEW (S2-ST), PROPOSED, pending the owner's
-- answer (tasks/S2/DECISIONS.md D-1; proposals S2ST-N-01…03).
-- Compatibility: EXPAND (new tables, new nullable columns, new triggers). Forward-only (Rev 3.0 M.9).

SET ROLE peep_owner;

-- ======================================================================= N-14: lock-stage milestones (WP2)
-- One row per milestone passed on a design revision. RECORD (a fact, insert-only, never copied to a child draft);
-- registry-less like wp2.replay_quarantine. The service records it on a DRAFT only (S1 §7.2 I-1).
CREATE TABLE wp2.revision_milestone (
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  lock_stage           text NOT NULL CHECK (lock_stage IN ('PRODUCT_CONFIGURATION','REQUIREMENTS_BASELINE',
                                                           'ARCHITECTURE_SELECTION','DESIGN_FREEZE')),
  actor_id             uuid NOT NULL,
  recorded_at          timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (design_revision_id, lock_stage),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id)
);

-- ======================================================================= P-24: evidence links (WP2)
-- What an evidence reference supports: one row per stored rule result or method output of the producing run, with
-- the design element path and the operating context (S1 T2-11). RECORD, registry-less. Paths and context keys are the
-- revision-stable identities (ID-3); no FK to CONTENT rows, as wp5.constraint_result (a DRAFT may delete them later).
CREATE TABLE wp2.evidence_link (
  tenant_id            uuid NOT NULL,
  evidence_id          uuid NOT NULL,
  evidence_kind        text NOT NULL DEFAULT 'EVIDENCE_REFERENCE' CHECK (evidence_kind = 'EVIDENCE_REFERENCE'),
  design_revision_id   uuid NOT NULL,
  link_no              integer NOT NULL CHECK (link_no >= 0),
  target_kind          text NOT NULL CHECK (target_kind IN ('CONSTRAINT_RESULT','METHOD_OUTPUT')),
  result_id            uuid,                                         -- CONSTRAINT_RESULT: the stored rule result
  result_kind          text CHECK (result_kind = 'CONSTRAINT_RESULT'),
  binding_key          text,                                         -- METHOD_OUTPUT: <stage>::<ANALYSIS>
  output               text,                                         -- METHOD_OUTPUT: manifest output name
  definition           text,                                         -- METHOD_OUTPUT: parameter definition key
  element_path         text NOT NULL CHECK (length(element_path) BETWEEN 1 AND 1000),
  element_kind         text NOT NULL CHECK (element_kind IN ('DESIGN_OBJECT','PORT_INSTANCE','NET_INSTANCE')),
  context_key          text,                                         -- NULL: one result over the envelope
  governing_context_key text,                                        -- the context that decided an envelope result
  PRIMARY KEY (evidence_id, link_no),
  FOREIGN KEY (tenant_id, evidence_id, evidence_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, result_id, result_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  CHECK ((target_kind = 'CONSTRAINT_RESULT') = (result_id IS NOT NULL)),
  CHECK ((result_id IS NULL) = (result_kind IS NULL)),
  CHECK ((target_kind = 'METHOD_OUTPUT') = (binding_key IS NOT NULL)),
  CHECK ((binding_key IS NULL) = (output IS NULL)),
  CHECK ((binding_key IS NULL) = (definition IS NULL)),
  CHECK (target_kind = 'CONSTRAINT_RESULT' OR context_key IS NOT NULL)
);
CREATE INDEX ix_evidence_link_element ON wp2.evidence_link (design_revision_id, element_path);

-- ======================================================================= constraint definition versions (WP5)
-- The exact definition a rule result was evaluated with: key, version, canonical hash and content. Insert-only,
-- stored once per tenant, key and hash (content-addressed, like wp2.artifact); written by the run. Rule definitions
-- stay published in their topology package (wp4a.topology_revision.constraints); a DERIVED allocation's generated
-- rule exists only here and in its constraint instance.
CREATE TABLE wp5.constraint_definition_version (
  tenant_id            uuid NOT NULL,
  id                   uuid PRIMARY KEY,
  constraint_key       text NOT NULL CHECK (length(constraint_key) BETWEEN 1 AND 200),
  version              text,
  definition_hash      char(64) NOT NULL CHECK (definition_hash ~ '^[0-9a-f]{64}$'),
  severity             text NOT NULL CHECK (severity IN ('HARD','SOFT','PREFERENCE')),
  source_kind          text,
  definition           jsonb NOT NULL CHECK (jsonb_typeof(definition) = 'object'),
  created_at           timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id) REFERENCES platform.tenant(tenant_id),
  UNIQUE (tenant_id, constraint_key, definition_hash),
  UNIQUE (tenant_id, id)
);
ALTER TABLE wp5.constraint_result
  ADD COLUMN constraint_definition_version_id uuid,                  -- NULL: stored before 0014
  ADD CONSTRAINT constraint_result_definition_fk FOREIGN KEY (tenant_id, constraint_definition_version_id)
      REFERENCES wp5.constraint_definition_version(tenant_id, id);

-- ======================================================================= PR-S2ST-002: what the verdict covers
-- {"scope": "ALLOCATED_RULES_ONLY", "unevaluated_hard_rules": [...]}; NULL: stored before 0014.
ALTER TABLE wp2.assessment_record
  ADD COLUMN coverage jsonb CHECK (coverage IS NULL OR jsonb_typeof(coverage) = 'object');

-- ======================================================================= PR-S2ST-010: DR-058 item 3 in the database
-- No calculation run, method output, rule result, assessment, evidence or evidence link is inserted for a FROZEN or
-- SUPERSEDED revision. Replay is not affected: it writes wp2.replay_report and wp2.replay_quarantine only (DR-063
-- item 3). A freeze names the latest run in wp2.freeze_evaluation, which is written while the revision is IN_REVIEW.
-- SECURITY DEFINER, owned by peep_integrity, FOR SHARE on the revision row: as platform.tr3_mutability.
CREATE FUNCTION wp2.tr_no_result_when_frozen() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE st text;
BEGIN
  SELECT state INTO st FROM wp2.design_revision WHERE id = NEW.design_revision_id FOR SHARE;
  IF st IN ('FROZEN','SUPERSEDED') THEN
    PERFORM platform.raise_code('REVISION_FROZEN',
      format('revision %s is %s: no new %s rows (DR-058; replay writes its report only)', NEW.design_revision_id, st,
             TG_TABLE_NAME));
  END IF;
  RETURN NEW;
END $$;

-- A milestone is recorded on a DRAFT only (S1 §7.2 I-1 precondition), also at database level
CREATE FUNCTION wp2.tr_milestone_draft_only() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE st text;
BEGIN
  SELECT state INTO st FROM wp2.design_revision WHERE id = NEW.design_revision_id FOR SHARE;
  IF st IN ('FROZEN','SUPERSEDED') THEN
    PERFORM platform.raise_code('REVISION_FROZEN', format('revision %s is %s', NEW.design_revision_id, st));
  ELSIF st IS DISTINCT FROM 'DRAFT' THEN
    PERFORM platform.raise_code('REVISION_NOT_EDITABLE', format('revision %s is %s', NEW.design_revision_id, st));
  END IF;
  RETURN NEW;
END $$;

-- An insert-only table without a design revision (tenant knowledge written by runs)
CREATE FUNCTION wp5.tr_insert_only() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  PERFORM platform.raise_code('RECORD_IMMUTABLE', format('%s rows are records (%s)', TG_TABLE_NAME, TG_OP));
  RETURN NULL;
END $$;

GRANT CREATE ON SCHEMA wp2 TO peep_integrity;                      -- needed only to take ownership; revoked below
ALTER FUNCTION wp2.tr_no_result_when_frozen() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_milestone_draft_only() OWNER TO peep_integrity;
REVOKE CREATE ON SCHEMA wp2 FROM peep_integrity;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['wp2.revision_milestone','wp2.evidence_link'] LOOP
    EXECUTE format('CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr6_tenant_consistency()', t);
    EXECUTE format('CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr3_mutability(''RECORD'')', t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['wp2.revision_milestone','wp2.evidence_link','wp5.constraint_definition_version'] LOOP
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION wp2.tr_insert_only()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
  -- PR-S2ST-010
  FOREACH t IN ARRAY ARRAY['wp5.calculation_run','wp5.run_output','wp5.constraint_result','wp2.assessment_record',
                           'wp2.evidence','wp2.evidence_link'] LOOP
    EXECUTE format('CREATE TRIGGER tr4_no_result_when_frozen BEFORE INSERT ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION wp2.tr_no_result_when_frozen()', t);
  END LOOP;
END $$;
CREATE TRIGGER tr4_draft_only BEFORE INSERT ON wp2.revision_milestone
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_milestone_draft_only();
CREATE TRIGGER tr_insert_only BEFORE UPDATE OR DELETE ON wp5.constraint_definition_version
  FOR EACH ROW EXECUTE FUNCTION wp5.tr_insert_only();

-- ======================================================================= PR-S2ST-012
-- wp2.lockfile_runtime_pin was the only revision-scoped S2 table without a TRUNCATE guard (migration 0013)
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp2.lockfile_runtime_pin
  FOR EACH STATEMENT EXECUTE FUNCTION wp2.tr_insert_only();

-- ======================================================================= grants
GRANT SELECT, INSERT ON wp2.revision_milestone, wp2.evidence_link TO peep_wp2;
GRANT SELECT, INSERT ON wp5.constraint_definition_version TO peep_wp5;
GRANT SELECT ON wp2.revision_milestone, wp2.evidence_link, wp5.constraint_definition_version TO peep_integrity;

RESET ROLE;
