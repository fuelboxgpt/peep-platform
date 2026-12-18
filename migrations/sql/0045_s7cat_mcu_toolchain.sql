-- 0045 — S7-CAT: package type MCU_CATALOGUE (MM-04.09) and the toolchain registry fw.toolchain (MM-10.09; task S7-CAT, ADR-114).
-- Sources: Rev 3.0 J.2 (device capability is knowledge stored as packages of type MCU_CATALOGUE), J.11 (fw.toolchain:
-- compiler, version, target flags, linker, SDK version, analyzer versions, container image digest, licence status),
-- M_data schema fw; lockfile section E (0013: container_image_digest).
-- The catalogue itself is package content (wp2.package_version.content), as the STANDARD packages are (0026): no table
-- per J.2 entity (RC-236). Field set of fw.toolchain beyond J.11: id, tenant_id, flags (the ordered list), flags_hash,
-- fixture, registered_by/at (NEW, S7-CAT).
-- Compatibility: EXPAND (a widened CHECK, a new schema and table). Forward-only (Rev 3.0 M.9).
-- Numbered 0045 on the stage branch dev/S7; streams that add package types (SYMBOL_LIBRARY, SIM_TEMPLATE) widen the same
-- CHECK: this migration adds its value to whatever list the constraint holds, so the order of merging does not matter.

SET ROLE peep_owner;

-- ======================================================================= package type
DO $$
DECLARE def text;
BEGIN
  SELECT pg_get_constraintdef(oid) INTO def FROM pg_constraint
   WHERE conrelid = 'wp2.package_version'::regclass AND conname = 'package_version_package_type_check';
  IF def IS NULL THEN
    RAISE EXCEPTION 'package_version_package_type_check not found';
  END IF;
  IF def NOT LIKE '%MCU_CATALOGUE%' THEN
    ALTER TABLE wp2.package_version DROP CONSTRAINT package_version_package_type_check;
    EXECUTE 'ALTER TABLE wp2.package_version ADD CONSTRAINT package_version_package_type_check '
            || replace(def, ']', ', ''MCU_CATALOGUE''::text]');
  END IF;
END $$;

-- ======================================================================= MM-10.09 toolchain registry
CREATE SCHEMA fw;

CREATE FUNCTION fw.tr_insert_only() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  PERFORM platform.raise_code('RECORD_IMMUTABLE', format('%s rows are records (%s)', TG_TABLE_NAME, TG_OP));
  RETURN NULL;
END $$;

-- One registered toolchain (J.11): identity = name, version, target and the hash of the ordered flag list.
CREATE TABLE fw.toolchain (
  tenant_id              uuid NOT NULL,
  id                     uuid PRIMARY KEY,
  name                   text NOT NULL CHECK (length(name) BETWEEN 1 AND 100),
  version                text NOT NULL CHECK (length(version) BETWEEN 1 AND 100),
  target                 text NOT NULL CHECK (length(target) BETWEEN 1 AND 100),
  flags                  jsonb NOT NULL CHECK (jsonb_typeof(flags) = 'array'),
  flags_hash             char(64) NOT NULL CHECK (flags_hash ~ '^[0-9a-f]{64}$'),
  linker                 text CHECK (linker IS NULL OR length(linker) BETWEEN 1 AND 200),
  sdk_version            text CHECK (sdk_version IS NULL OR length(sdk_version) BETWEEN 1 AND 100),
  analyzer_versions      jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(analyzer_versions) = 'object'),
  container_image_digest text CHECK (container_image_digest ~ '^sha256:[0-9a-f]{64}$'),   -- same pattern as section E
  licence_status         text NOT NULL CHECK (licence_status IN ('UNKNOWN','LICENSED','OPEN_SOURCE','EVALUATION','RESTRICTED')),
  fixture                boolean NOT NULL,
  registered_by          uuid NOT NULL,
  registered_at          timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, name, version, target, flags_hash),
  UNIQUE (tenant_id, id)
);
CREATE INDEX ix_toolchain_name ON fw.toolchain (tenant_id, name, version, target);

CREATE TRIGGER tr_insert_only BEFORE UPDATE OR DELETE ON fw.toolchain
  FOR EACH ROW EXECUTE FUNCTION fw.tr_insert_only();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON fw.toolchain
  FOR EACH STATEMENT EXECUTE FUNCTION fw.tr_insert_only();
ALTER TABLE fw.toolchain ENABLE ROW LEVEL SECURITY;
ALTER TABLE fw.toolchain FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON fw.toolchain USING (tenant_id = platform.current_tenant())
  WITH CHECK (tenant_id = platform.current_tenant());

-- ======================================================================= privileges (MOD-10 = role peep_wp10)
GRANT USAGE ON SCHEMA platform TO peep_wp10;
GRANT EXECUTE ON FUNCTION platform.current_tenant(), platform.raise_code(text, text) TO peep_wp10;
GRANT USAGE ON SCHEMA fw TO peep_wp10, peep_integrity;
GRANT SELECT, INSERT ON fw.toolchain TO peep_wp10;
GRANT SELECT ON fw.toolchain TO peep_integrity;

RESET ROLE;
