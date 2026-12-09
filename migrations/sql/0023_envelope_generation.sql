-- 0023 — Generated operating points: the generation specification of an envelope and the generation record of each
-- generated operating context (task S3-ENV, DR-071 PROPOSED).
-- Sources: Rev 3.0 E_parameters E.6 ("An envelope holds variable ranges, generators and named points … Each generated
-- context records its generator and parent envelope version"); N_contracts N.2 POST /envelopes/{id}:generate;
-- C_architecture MM-05.06 Context & envelope service.
-- Numbered 0023; revises 0020 (S3-IMP). Ownership: WP3 (MOD-05). Compatibility: EXPAND (two nullable columns, checks).
-- Forward-only (Rev 3.0 M.9). Both tables keep their row triggers: CONTENT of a FROZEN revision is refused (TR-5),
-- tenant consistency, registry. A NULL column means "not generated": every row written before this migration.

SET ROLE peep_owner;

-- {"spec": {...normalised specification...}, "version": <sha256 of the spec>, "generator_version": "x.y.z",
--  "last_regeneration": {"added": [...], "removed": [...], "reasons": {...}}}
ALTER TABLE wp3.operating_envelope ADD COLUMN generation jsonb;
ALTER TABLE wp3.operating_envelope ADD CONSTRAINT ck_envelope_generation
  CHECK (generation IS NULL OR (jsonb_typeof(generation) = 'object' AND generation ? 'spec' AND generation ? 'version'));

-- {"envelope": key, "envelope_version": sha256, "generator": key, "kind": CORNERS|SWEEP|NAMED,
--  "generator_version": "x.y.z", "coordinates": {variable: {"value", "unit", "at", "binds"}}}
ALTER TABLE wp3.operating_context ADD COLUMN generation jsonb;
ALTER TABLE wp3.operating_context ADD CONSTRAINT ck_context_generation
  CHECK (generation IS NULL OR (jsonb_typeof(generation) = 'object' AND context_type = 'OPERATING_POINT'
                                AND envelope_id IS NOT NULL AND legacy_key IS NULL
                                AND generation ? 'generator' AND generation ? 'coordinates'));
CREATE INDEX ix_context_generated ON wp3.operating_context (envelope_id) WHERE generation IS NOT NULL;

RESET ROLE;
