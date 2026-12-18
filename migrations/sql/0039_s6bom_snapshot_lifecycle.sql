-- 0039 — S6-BOM: BOM module data, part 2: component lifecycle events (MOD-07, schema comp) and procurement snapshots
-- (MOD-08 MM-08.06). Task S6-BOM, ADR-106, ADR-107; owner A-71 (card B-3).
-- Sources: Rev 3.0 H.4 (lifecycle properties), H.9 (time-stamped snapshots, "never immutable truth"), H.10 (LIFECYCLE_BLOCKED
-- for OBSOLETE), MM-08.06. Columns that Rev 3.0 does not name are NEW (S6-BOM), PROPOSED.
-- Lifecycle events and snapshots are tenant knowledge, not revision content: insert-only, forced RLS.
-- Compatibility: EXPAND (new tables). Forward-only (Rev 3.0 M.9).

SET ROLE peep_owner;

CREATE FUNCTION bom.tr_insert_only() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  PERFORM platform.raise_code('RECORD_IMMUTABLE', format('%s rows are records (%s)', TG_TABLE_NAME, TG_OP));
  RETURN NULL;
END $$;

-- ======================================================================= comp.lifecycle_event (MOD-07)
-- One event states the lifecycle status of a component from a date on; the current status is the newest event whose
-- date has come. No event = UNKNOWN (never defaulted to production).
CREATE TABLE comp.lifecycle_event (
  tenant_id        uuid NOT NULL,
  id               uuid PRIMARY KEY,
  seq              bigint GENERATED ALWAYS AS IDENTITY,
  component_id     uuid NOT NULL,
  lifecycle_status text NOT NULL CHECK (lifecycle_status IN ('PRODUCTION','NRND','LAST_TIME_BUY','OBSOLETE')),
  effective_on     date NOT NULL,
  source_note      text NOT NULL CHECK (length(source_note) BETWEEN 1 AND 500),
  fixture          boolean NOT NULL,
  recorded_by      uuid NOT NULL,
  recorded_by_kind text NOT NULL CHECK (recorded_by_kind IN ('USER','SERVICE')),
  created_at       timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, component_id) REFERENCES comp.component(tenant_id, id),
  FOREIGN KEY (tenant_id, component_id, fixture) REFERENCES comp.component(tenant_id, id, fixture)
);
CREATE INDEX ix_lifecycle_component ON comp.lifecycle_event (component_id, effective_on DESC, seq DESC);

-- ======================================================================= MM-08.06 procurement snapshots (H.9)
CREATE TABLE bom.sourcing_snapshot (
  tenant_id     uuid NOT NULL,
  id            uuid PRIMARY KEY,
  label         text NOT NULL CHECK (length(label) BETWEEN 1 AND 120),
  provider      text NOT NULL CHECK (provider IN ('MANUAL_CSV')),         -- provider adapters come later (card B-3)
  retrieved_at  timestamptz NOT NULL,                                    -- when the data were taken, as stated
  currency      text NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
  fixture       boolean NOT NULL,
  source_sha256 char(64) NOT NULL CHECK (source_sha256 ~ '^[0-9a-f]{64}$'),
  upload_ref    text CHECK (upload_ref IS NULL OR length(upload_ref) BETWEEN 1 AND 500),   -- S6-INTEG upload, when given
  imported_by   uuid NOT NULL,
  created_at    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, label),
  UNIQUE (tenant_id, id)
);

CREATE TABLE bom.sourcing_price (
  tenant_id       uuid NOT NULL,
  snapshot_id     uuid NOT NULL,
  manufacturer_key text NOT NULL CHECK (manufacturer_key ~ '^[A-Z0-9][A-Z0-9_-]{1,39}$'),
  mpn_normalised  text NOT NULL CHECK (mpn_normalised ~ '^[A-Z0-9]+$'),
  price_breaks    jsonb NOT NULL CHECK (jsonb_typeof(price_breaks) = 'array' AND jsonb_array_length(price_breaks) BETWEEN 1 AND 20),
  stock           integer CHECK (stock IS NULL OR stock >= 0),
  lead_time_days  integer CHECK (lead_time_days IS NULL OR lead_time_days >= 0),
  PRIMARY KEY (snapshot_id, manufacturer_key, mpn_normalised),
  FOREIGN KEY (tenant_id, snapshot_id) REFERENCES bom.sourcing_snapshot(tenant_id, id)
);

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['comp.lifecycle_event','bom.sourcing_snapshot','bom.sourcing_price'] LOOP
    EXECUTE format('CREATE TRIGGER tr_insert_only BEFORE UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION bom.tr_insert_only()', t);
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION wp2.tr_package_immutable()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
END $$;

GRANT SELECT, INSERT ON comp.lifecycle_event TO peep_wp6;
GRANT SELECT ON comp.lifecycle_event TO peep_integrity;
GRANT SELECT, INSERT ON bom.sourcing_snapshot, bom.sourcing_price TO peep_bom;
GRANT SELECT ON bom.sourcing_snapshot, bom.sourcing_price TO peep_integrity;

RESET ROLE;
