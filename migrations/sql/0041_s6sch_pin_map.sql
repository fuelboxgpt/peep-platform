-- 0041 — S6-SCH: component pin maps and footprints (MOD-07 data owned by stream C, OI-150; I-10 "pin maps", I-13
-- get_pin_map / get_footprint) and the knowledge package type SYMBOL_LIBRARY (MM-09.02, I.1 "Data owned").
-- Sources: Rev 3.0 I.3 (`sch.symbol_instance` "component revision must provide a pin map matching the symbol (FK to
-- comp.pin_map for (component_revision, symbol_def))"), M_data `comp.pin_map`, N_contracts I-10, I-13, K.2
-- (`pcb.footprint_map`: the pad side is Part K, S8-PCB).
-- Columns are NEW (S6-SCH), PROPOSED (tasks/S6-SCH/DECISIONS.md N-rows).
-- Compatibility: EXPAND (two new tables; one CHECK widened by one value). Forward-only (Rev 3.0 M.9).
-- Parallel stage streams widen the same CHECK (S7-CAT MCU_CATALOGUE, S8-SIM SIM_TEMPLATE): the value is appended to
-- whatever the constraint holds when this migration runs, so the order of the merges does not matter.

SET ROLE peep_owner;

DO $$
DECLARE def text;
BEGIN
  SELECT pg_get_constraintdef(oid) INTO def FROM pg_constraint
   WHERE conrelid = 'wp2.package_version'::regclass AND conname = 'package_version_package_type_check';
  IF position('''SYMBOL_LIBRARY''' IN def) = 0 THEN
    EXECUTE 'ALTER TABLE wp2.package_version DROP CONSTRAINT package_version_package_type_check';
    EXECUTE 'ALTER TABLE wp2.package_version ADD CONSTRAINT package_version_package_type_check '
            || replace(def, '::text])', '::text, ''SYMBOL_LIBRARY''::text])');
  END IF;
END $$;

-- ======================================================================= comp.pin_map (OI-150)
-- One row per (component revision, symbol definition): symbol pin number -> component pin (pad) name. Tenant knowledge
-- like the component revision it belongs to; insert-only (a changed map is a new component revision or symbol
-- version). The FIXTURE flag is copied from the component revision by the database, never chosen by the caller.
CREATE TABLE comp.pin_map (
  tenant_id             uuid NOT NULL,
  component_revision_id uuid NOT NULL,
  symbol_ref            text NOT NULL
                        CHECK (symbol_ref ~ '^[a-z][a-z0-9_]*(\.[a-z0-9_]+)*@(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*):[A-Z][A-Z0-9_]{0,63}$'),
  pins                  jsonb NOT NULL CHECK (jsonb_typeof(pins) = 'object' AND pins <> '{}'::jsonb),
  fixture               boolean NOT NULL,
  created_by            uuid NOT NULL,
  created_at            timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, component_revision_id, symbol_ref),
  FOREIGN KEY (tenant_id, component_revision_id) REFERENCES comp.component_revision(tenant_id, id)
);

-- ======================================================================= comp.footprint (OI-150)
CREATE TABLE comp.footprint (
  tenant_id             uuid NOT NULL,
  id                    uuid PRIMARY KEY,
  component_revision_id uuid NOT NULL,
  footprint_ref         text NOT NULL CHECK (footprint_ref ~ '^[A-Za-z0-9][A-Za-z0-9_.@:-]{0,127}$'),
  pads                  text[] NOT NULL CHECK (cardinality(pads) BETWEEN 1 AND 2000),
  fixture               boolean NOT NULL,
  created_by            uuid NOT NULL,
  created_at            timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, component_revision_id) REFERENCES comp.component_revision(tenant_id, id),
  UNIQUE (tenant_id, component_revision_id, footprint_ref)
);

CREATE FUNCTION comp.tr_fixture_from_revision() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform, comp AS $$
BEGIN
  SELECT r.fixture INTO NEW.fixture FROM comp.component_revision r
   WHERE r.id = NEW.component_revision_id AND r.tenant_id = NEW.tenant_id;
  IF NEW.fixture IS NULL THEN
    PERFORM platform.raise_code('RESOURCE_NOT_FOUND', format('component revision %s not found', NEW.component_revision_id));
  END IF;
  RETURN NEW;
END $$;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['comp.pin_map','comp.footprint'] LOOP
    EXECUTE format('CREATE TRIGGER tr_fixture BEFORE INSERT ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION comp.tr_fixture_from_revision()', t);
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

GRANT SELECT, INSERT ON comp.pin_map, comp.footprint TO peep_wp6;
GRANT SELECT ON comp.pin_map, comp.footprint TO peep_integrity;

RESET ROLE;
