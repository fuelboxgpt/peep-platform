-- 0032 — S6-INTEG: integration gateway (MOD-16) and the Q.5 file pipeline; schema integ, role peep_integ.
-- Sources: Rev 3.0 M_data `integ` (tool, adapter_version, capability, agent, tool_execution, manual_import_package),
-- C_architecture MOD-16 ("Data owned", error handling), Q.5 steps 1–6, N.6 (job lifecycle and idempotency), N.9 (adapter
-- SDK; "the licence state is observed at execution and reported, never assumed in advance"), N.10 (governed manual
-- import), T_governance OD-006 (licence per tool). Columns not named by M_data are NEW (S6-INTEG), PROPOSED (ADR-096).
-- Not built (owner answer A-70, card A-2): integ.agent and job signing (MM-16.03, MM-16.04) — tools run on this PC only.
-- Quarantine (Q.5 step 1 "write-only prefix") is a table the application role may INSERT into but never read back
-- (S6-INTEG N-03); only peep_integrity (forensics) reads it.
-- Compatibility: EXPAND (new role, schema and tables). Forward-only (Rev 3.0 M.9).

-- ======================================================================= role (cluster-wide, as 0001)
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'peep_integ') THEN
    CREATE ROLE peep_integ NOLOGIN;
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'peep_integ'
                AND (rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls OR rolcanlogin)) THEN
    RAISE EXCEPTION 'MIGRATION_ROLE_UNSAFE: role peep_integ has SUPERUSER, CREATEROLE, CREATEDB, BYPASSRLS or LOGIN';
  END IF;
END $$;
GRANT peep_integ TO peep_app WITH INHERIT FALSE, SET TRUE;

SET ROLE peep_owner;

CREATE SCHEMA integ;

CREATE FUNCTION integ.tr_insert_only() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  PERFORM platform.raise_code('RECORD_IMMUTABLE', format('%s rows are records (%s)', TG_TABLE_NAME, TG_OP));
  RETURN NULL;
END $$;

-- ======================================================================= Q.5 uploads (RECORD)
-- One row per received file, written once when the pipeline has decided: ACCEPTED (bytes promoted to wp2.artifact) or
-- REJECTED (bytes kept in integ.quarantine_blob, reason code shown to the engineer). SHA-256 over the bytes only.
CREATE TABLE integ.upload (
  tenant_id        uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  id               uuid PRIMARY KEY,
  operation        text NOT NULL CHECK (operation ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$' AND length(operation) <= 80),
  filename         text NOT NULL CHECK (length(filename) BETWEEN 1 AND 255),
  sha256           char(64) NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
  size_bytes       bigint NOT NULL CHECK (size_bytes >= 0),
  detected_type    text NOT NULL CHECK (detected_type ~ '^[A-Z][A-Z0-9_]{1,39}$'),
  status           text NOT NULL CHECK (status IN ('ACCEPTED','REJECTED')),
  reason_code      text CHECK (reason_code IS NULL OR reason_code ~ '^[A-Z][A-Z0-9_]+$'),
  reason           text CHECK (reason IS NULL OR length(reason) <= 2000),
  -- Q.5 step 3: a missing scanner is recorded, never a pass (KB-7). NOT_RUN: refused before the scan step.
  scan_status      text NOT NULL CHECK (scan_status IN ('SCAN_NOT_CONFIGURED','NOT_RUN','CLEAN','INFECTED')),
  scan_engine      text CHECK (scan_engine IS NULL OR length(scan_engine) BETWEEN 1 AND 100),
  sandbox          jsonb NOT NULL,                               -- isolation reached and limits used (honest record)
  parsed           jsonb,                                        -- parser summary of an ACCEPTED file
  artifact_id      uuid,
  idempotency_key  text NOT NULL CHECK (length(idempotency_key) BETWEEN 1 AND 200),
  request_hash     char(64) NOT NULL CHECK (request_hash ~ '^[0-9a-f]{64}$'),
  uploaded_by      uuid NOT NULL,
  correlation_id   uuid NOT NULL,
  created_at       timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, artifact_id) REFERENCES wp2.artifact(tenant_id, id),
  UNIQUE (tenant_id, idempotency_key),
  UNIQUE (tenant_id, id),
  CHECK ((status = 'ACCEPTED') = (artifact_id IS NOT NULL)),
  CHECK ((status = 'REJECTED') = (reason_code IS NOT NULL)),
  CHECK ((scan_status IN ('CLEAN','INFECTED')) = (scan_engine IS NOT NULL)),
  CHECK (status = 'REJECTED' OR scan_status IN ('SCAN_NOT_CONFIGURED','CLEAN')),
  CHECK (status = 'REJECTED' OR parsed IS NOT NULL)
);

-- Quarantine of rejected files (Q.5 "rejected files stay quarantined for the forensic retention period"): write-only for
-- the application (INSERT, no SELECT); the purge after the retention period is OI-228.
CREATE TABLE integ.quarantine_blob (
  tenant_id   uuid NOT NULL,
  upload_id   uuid PRIMARY KEY,
  content     bytea NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, upload_id) REFERENCES integ.upload(tenant_id, id)
);

-- ======================================================================= MM-16.01 tool registry
-- One row per external tool known to this install (tenant-scoped). Discovery fills installed_version and install_status;
-- licence_status is what the adapter observed at its last discovery or execution (N.9; OD-006: the licence audit
-- itself is the owner's). UNKNOWN is never replaced by a guess.
CREATE TABLE integ.tool (
  tenant_id            uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  id                   uuid PRIMARY KEY,
  key                  text NOT NULL CHECK (key ~ '^[a-z][a-z0-9_-]{1,39}$'),
  name                 text NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
  licence_model        text NOT NULL CHECK (licence_model IN ('OPEN_SOURCE','FREEWARE','COMMERCIAL','UNKNOWN')),
  licence_status       text NOT NULL CHECK (licence_status IN ('UNKNOWN','NOT_REQUIRED','LICENSED','UNLICENSED')),
  licence_observed_at  timestamptz,
  install_status       text NOT NULL CHECK (install_status IN ('AVAILABLE','UNAVAILABLE')),
  installed_version    text CHECK (installed_version IS NULL OR installed_version ~ '^[0-9]+(\.[0-9]+){0,3}$'),
  discovered_at        timestamptz NOT NULL,
  fixture              boolean NOT NULL,                         -- FIXTURE: a test double, not a real tool
  UNIQUE (tenant_id, key),
  UNIQUE (tenant_id, id),
  CHECK ((install_status = 'AVAILABLE') = (installed_version IS NOT NULL)),
  CHECK ((licence_status = 'UNKNOWN') OR licence_observed_at IS NOT NULL)
);

-- An adapter version and its capability manifest are fixed once registered (manifest_hash; ADAPTER_MANIFEST_CHANGED).
CREATE TABLE integ.adapter_version (
  tenant_id           uuid NOT NULL,
  id                  uuid PRIMARY KEY,
  tool_id             uuid NOT NULL,
  adapter_key         text NOT NULL CHECK (adapter_key ~ '^[a-z][a-z0-9_.-]{1,59}$'),
  version             text NOT NULL CHECK (version ~ '^[0-9]+\.[0-9]+\.[0-9]+$'),
  tool_version_range  text NOT NULL CHECK (length(tool_version_range) BETWEEN 1 AND 200),
  manifest_hash       char(64) NOT NULL CHECK (manifest_hash ~ '^[0-9a-f]{64}$'),
  created_at          timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, tool_id) REFERENCES integ.tool(tenant_id, id),
  UNIQUE (tenant_id, adapter_key, version),
  UNIQUE (tenant_id, id)
);

CREATE TABLE integ.capability (
  tenant_id           uuid NOT NULL,
  adapter_version_id  uuid NOT NULL,
  operation           text NOT NULL CHECK (operation ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$'),
  lossy_fields        jsonb NOT NULL CHECK (jsonb_typeof(lossy_fields) = 'array'),
  FOREIGN KEY (tenant_id, adapter_version_id) REFERENCES integ.adapter_version(tenant_id, id),
  PRIMARY KEY (adapter_version_id, operation)
);

-- ======================================================================= tool executions = the job record (MM-15.01 NEW)
-- Header written once at submission (idempotent on (tenant, key), N.6); its state is the newest row of
-- integ.tool_execution_event, appended in order through the N.6 graph (trigger below).
CREATE TABLE integ.tool_execution (
  tenant_id           uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  id                  uuid PRIMARY KEY,
  operation           text NOT NULL CHECK (operation ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$'),
  requirement         jsonb NOT NULL,                            -- {tool, tool_version_range, adapter_version_range}
  tool_id             uuid,
  adapter_version_id  uuid,
  tool_version        text,
  inputs              jsonb NOT NULL CHECK (jsonb_typeof(inputs) = 'array'),
  parameters          jsonb NOT NULL CHECK (jsonb_typeof(parameters) = 'object'),
  parameters_hash     char(64) NOT NULL CHECK (parameters_hash ~ '^[0-9a-f]{64}$'),
  idempotency_key     text NOT NULL CHECK (length(idempotency_key) BETWEEN 1 AND 200),
  request_hash        char(64) NOT NULL CHECK (request_hash ~ '^[0-9a-f]{64}$'),
  requested_by        uuid NOT NULL,
  correlation_id      uuid NOT NULL,
  created_at          timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, tool_id) REFERENCES integ.tool(tenant_id, id),
  FOREIGN KEY (tenant_id, adapter_version_id) REFERENCES integ.adapter_version(tenant_id, id),
  UNIQUE (tenant_id, idempotency_key),
  UNIQUE (tenant_id, id),
  CHECK ((adapter_version_id IS NULL) OR (tool_id IS NOT NULL AND tool_version IS NOT NULL))
);

CREATE TABLE integ.tool_execution_event (
  tenant_id        uuid NOT NULL,
  execution_id     uuid NOT NULL,
  seq              integer NOT NULL CHECK (seq >= 1),
  state            text NOT NULL CHECK (state IN ('QUEUED','VALIDATING','READY','RUNNING','COMPLETED','FAILED',
                                                  'CANCELLED','BLOCKED','REJECTED')),
  reason_code      text CHECK (reason_code IS NULL OR reason_code ~ '^[A-Z][A-Z0-9_]+$'),
  reason           text CHECK (reason IS NULL OR length(reason) <= 2000),
  licence_status   text CHECK (licence_status IS NULL OR licence_status IN ('UNKNOWN','NOT_REQUIRED','LICENSED',
                                                                            'UNLICENSED')),
  outputs          jsonb CHECK (outputs IS NULL OR jsonb_typeof(outputs) = 'array'),
  at               timestamptz NOT NULL DEFAULT clock_timestamp(),
  FOREIGN KEY (tenant_id, execution_id) REFERENCES integ.tool_execution(tenant_id, id),
  PRIMARY KEY (execution_id, seq),
  CHECK ((state IN ('FAILED','BLOCKED','REJECTED')) = (reason_code IS NOT NULL)),
  CHECK (state <> 'BLOCKED' OR reason_code = 'BLOCKED_TOOL_UNAVAILABLE'),
  CHECK ((state = 'COMPLETED') = (outputs IS NOT NULL))
);

-- N.6 graph (RETRY_WAIT and leases not built: one local runner, N-06). The first event is QUEUED; each later event
-- follows the previous one; a terminal state ends the record. Runs as the writer (RLS: the writer's tenant only, which
-- is the execution's tenant by the foreign key); writers append under a row lock on the execution (service).
CREATE FUNCTION integ.tr_execution_event_check() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform, integ AS $$
DECLARE prev text; prev_seq integer;
BEGIN
  SELECT e.state, e.seq INTO prev, prev_seq FROM integ.tool_execution_event e
   WHERE e.execution_id = NEW.execution_id ORDER BY e.seq DESC LIMIT 1;
  IF prev IS NULL THEN
    IF NEW.state <> 'QUEUED' OR NEW.seq <> 1 THEN
      PERFORM platform.raise_code('TOOL_EXECUTION_STATE_INVALID',
        format('execution %s starts with QUEUED at seq 1, not %s at %s', NEW.execution_id, NEW.state, NEW.seq));
    END IF;
    RETURN NEW;
  END IF;
  IF NEW.seq <> prev_seq + 1 THEN
    PERFORM platform.raise_code('TOOL_EXECUTION_STATE_INVALID',
      format('execution %s: event seq %s does not follow %s', NEW.execution_id, NEW.seq, prev_seq));
  END IF;
  IF NOT (   (prev = 'QUEUED'     AND NEW.state IN ('VALIDATING','CANCELLED'))
          OR (prev = 'VALIDATING' AND NEW.state IN ('READY','REJECTED','CANCELLED'))
          OR (prev = 'READY'      AND NEW.state IN ('RUNNING','BLOCKED','CANCELLED'))
          OR (prev = 'RUNNING'    AND NEW.state IN ('COMPLETED','FAILED','CANCELLED'))) THEN
    PERFORM platform.raise_code('TOOL_EXECUTION_STATE_INVALID',
      format('execution %s: %s cannot follow %s (N.6)', NEW.execution_id, NEW.state, prev));
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER tr_execution_event_check BEFORE INSERT ON integ.tool_execution_event
  FOR EACH ROW EXECUTE FUNCTION integ.tr_execution_event_check();

-- ======================================================================= MM-16.05 governed manual import (N.10)
-- The input package PEEP generates (manifest with the expected output files and the tool version range); the output
-- package the engineer uploads is an integ.upload of operation manual_import.package that names it.
CREATE TABLE integ.manual_import_package (
  tenant_id           uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  id                  uuid PRIMARY KEY,
  operation           text NOT NULL CHECK (operation ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$'),
  tool_key            text NOT NULL CHECK (tool_key ~ '^[a-z][a-z0-9_-]{1,39}$'),
  tool_version_range  text NOT NULL CHECK (length(tool_version_range) BETWEEN 1 AND 200),
  expected_files      jsonb NOT NULL CHECK (jsonb_typeof(expected_files) = 'array' AND jsonb_array_length(expected_files) >= 1),
  manifest            jsonb NOT NULL,
  manifest_hash       char(64) NOT NULL CHECK (manifest_hash ~ '^[0-9a-f]{64}$'),
  created_by          uuid NOT NULL,
  created_at          timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id)
);

ALTER TABLE integ.upload ADD COLUMN manual_package_id uuid,
  ADD CONSTRAINT upload_manual_package_fk FOREIGN KEY (tenant_id, manual_package_id)
      REFERENCES integ.manual_import_package(tenant_id, id),
  ADD CONSTRAINT upload_manual_package_op CHECK (manual_package_id IS NULL OR operation = 'manual_import.package');

-- ======================================================================= RLS, records, truncation
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['integ.upload','integ.quarantine_blob','integ.tool','integ.adapter_version',
                           'integ.capability','integ.tool_execution','integ.tool_execution_event',
                           'integ.manual_import_package'] LOOP
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION integ.tr_insert_only()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
  -- RECORD tables: insert-only (the tool row is mutable: discovery refreshes it)
  FOREACH t IN ARRAY ARRAY['integ.upload','integ.quarantine_blob','integ.adapter_version','integ.capability',
                           'integ.tool_execution','integ.tool_execution_event','integ.manual_import_package'] LOOP
    EXECUTE format('CREATE TRIGGER tr_insert_only BEFORE UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION integ.tr_insert_only()', t);
  END LOOP;
END $$;

-- ======================================================================= privileges
GRANT USAGE ON SCHEMA platform TO peep_integ;
GRANT EXECUTE ON FUNCTION platform.current_tenant(), platform.raise_code(text, text) TO peep_integ;
GRANT USAGE ON SCHEMA integ TO peep_integ, peep_integrity;
GRANT SELECT, INSERT ON integ.upload, integ.adapter_version, integ.capability, integ.tool_execution,
  integ.tool_execution_event, integ.manual_import_package TO peep_integ;
GRANT SELECT, INSERT, UPDATE ON integ.tool TO peep_integ;
GRANT INSERT ON integ.quarantine_blob TO peep_integ;                 -- write-only (Q.5 step 1)
GRANT SELECT ON ALL TABLES IN SCHEMA integ TO peep_integrity;

RESET ROLE;
