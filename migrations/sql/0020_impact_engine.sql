-- 0020 — Impact engine v1: input fingerprints per result and the staleness cache (task S3-IMP, DR-067 PROPOSED).
-- Sources: Rev 3.0 P_traceability P.1 ("persisted per run as `wp5.run_input` rows (RECORD)"), P.2 (input fingerprints,
-- ST-1 "Staleness is computed, never stored as a mutable flag on RECORD rows. A materialised view `wp5.stale_index`
-- caches it and is rebuilt on change events"), S_roadmap S.3 "S3" DB changes; DR-033 (PROPOSED).
-- Numbered 0020 so that 0015 (S2-ST fix) and 0016… (S3-COMP) stay free; down_revision is re-pointed at merge.
-- Ownership: WP5 (MOD-06). Compatibility: EXPAND (new tables only). Forward-only (Rev 3.0 M.9).

SET ROLE peep_owner;

-- One fingerprint per (result, input read, context). A result is a method output of one analysis in one context
-- (consumer_kind METHOD, consumer_key = binding key) or a rule result (RULE, consumer_key = constraint instance id,
-- consumer_context NULL = one result over the envelope). input_kind: VALUE (an entered or requirement value read in
-- read_context), PRODUCED (the output of another method of the same run, producer_key), PLAN (the consumer's plan entry:
-- method and kernel; rule definition, inputs, units, ranges, operating points). RECORD: insert-only.
CREATE TABLE wp5.run_input (
  tenant_id            uuid NOT NULL,
  run_id               uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  consumer_kind        text NOT NULL CHECK (consumer_kind IN ('METHOD','RULE')),
  consumer_key         text NOT NULL CHECK (length(consumer_key) BETWEEN 1 AND 400),
  consumer_context     text,
  input_kind           text NOT NULL CHECK (input_kind IN ('VALUE','PRODUCED','PLAN')),
  input_key            text NOT NULL CHECK (length(input_key) BETWEEN 1 AND 600),
  read_context         text NOT NULL,
  producer_key         text,
  fingerprint          char(64) NOT NULL CHECK (fingerprint ~ '^[0-9a-f]{64}$'),
  FOREIGN KEY (tenant_id, run_id, design_revision_id) REFERENCES wp5.calculation_run(tenant_id, id, design_revision_id),
  UNIQUE NULLS NOT DISTINCT (run_id, consumer_kind, consumer_key, consumer_context, input_kind, input_key, read_context),
  CHECK ((input_kind = 'PRODUCED') = (producer_key IS NOT NULL)),
  CHECK (consumer_kind = 'RULE' OR consumer_context IS NOT NULL)
);
CREATE INDEX ix_run_input_key ON wp5.run_input (design_revision_id, input_key, read_context);

-- The staleness computed for one state of the revision (state_fingerprint = hash of every fingerprint the current
-- state supplies). One RUN row per run and state (header, also when nothing is stale), one row per stale method output
-- group (METHOD: binding key and context) and per stale rule result (RULE: constraint result id). A cache: rows are
-- inserted and deleted (rebuilt), never updated, and only while the revision is DRAFT or IN_REVIEW (ST-8).
CREATE TABLE wp5.stale_index (
  tenant_id            uuid NOT NULL,
  design_revision_id   uuid NOT NULL,
  state_fingerprint    char(64) NOT NULL CHECK (state_fingerprint ~ '^[0-9a-f]{64}$'),
  run_id               uuid NOT NULL,
  target_kind          text NOT NULL CHECK (target_kind IN ('RUN','METHOD','RULE')),
  target_key           text NOT NULL,                    -- RUN: ''; METHOD: binding key; RULE: constraint result id
  context_key          text NOT NULL,                    -- '' for RUN and for a rule result over the envelope
  reasons              jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(reasons) = 'array'),
  computed_at          timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, run_id, design_revision_id) REFERENCES wp5.calculation_run(tenant_id, id, design_revision_id),
  PRIMARY KEY (design_revision_id, state_fingerprint, run_id, target_kind, target_key, context_key)
);

-- A cache row exists only for a DRAFT or IN_REVIEW revision (P.2 ST-8: frozen revisions are never staled) and is
-- never updated. SECURITY DEFINER, owned by peep_integrity, FOR SHARE on the revision row, as tr_no_result_when_frozen.
CREATE FUNCTION wp5.tr_stale_index_guard() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE st text; r record;
BEGIN
  IF TG_OP = 'UPDATE' THEN
    PERFORM platform.raise_code('RECORD_IMMUTABLE', 'wp5.stale_index rows are rebuilt (insert and delete), never updated');
  END IF;
  r := CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
  SELECT state INTO st FROM wp2.design_revision WHERE id = r.design_revision_id FOR SHARE;
  IF st IN ('FROZEN','SUPERSEDED') THEN
    PERFORM platform.raise_code('REVISION_FROZEN',
      format('revision %s is %s: it is never staled (P.2 ST-8)', r.design_revision_id, st));
  ELSIF st IS DISTINCT FROM 'DRAFT' AND st IS DISTINCT FROM 'IN_REVIEW' THEN
    PERFORM platform.raise_code('REVISION_NOT_EDITABLE', format('revision %s is %s', r.design_revision_id, st));
  END IF;
  RETURN r;
END $$;

GRANT CREATE ON SCHEMA wp5 TO peep_integrity;                      -- needed only to take ownership; revoked below
ALTER FUNCTION wp5.tr_stale_index_guard() OWNER TO peep_integrity;
REVOKE CREATE ON SCHEMA wp5 FROM peep_integrity;

CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON wp5.run_input
  FOR EACH ROW EXECUTE FUNCTION platform.tr6_tenant_consistency();
CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON wp5.run_input
  FOR EACH ROW EXECUTE FUNCTION platform.tr3_mutability('RECORD');
CREATE TRIGGER tr4_no_result_when_frozen BEFORE INSERT ON wp5.run_input
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_no_result_when_frozen();
CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON wp5.stale_index
  FOR EACH ROW EXECUTE FUNCTION platform.tr6_tenant_consistency();
CREATE TRIGGER tr_guard BEFORE INSERT OR UPDATE OR DELETE ON wp5.stale_index
  FOR EACH ROW EXECUTE FUNCTION wp5.tr_stale_index_guard();

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['wp5.run_input','wp5.stale_index'] LOOP
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION wp2.tr_insert_only()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
END $$;

GRANT SELECT, INSERT ON wp5.run_input TO peep_wp5;
GRANT SELECT, INSERT, DELETE ON wp5.stale_index TO peep_wp5;
GRANT SELECT ON wp5.run_input, wp5.stale_index TO peep_integrity;

RESET ROLE;
