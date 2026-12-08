-- 0011 — Requirements, allocations and constraint instances (task S2-RUN-a, DR-057).
-- Sources: Rev 3.0 FR-REQ-003, WF-02 steps 5–7 (I-11: an allocation compiles to a constraint instance), M_data `req`
-- schema and `wp5.constraint_instance`; S1 §6.2 entity kinds REQUIREMENT_REVISION (WP2, CONTENT), REQUIREMENT_ALLOCATION
-- and CONSTRAINT_INSTANCE (WP5, CONTENT). Ownership follows S1 §6.2 (Rev 3.0 names MOD-03 as owner of allocations:
-- discrepancy recorded, S2R-N-01). Field sets beyond M_data: NEW (S2-RUN-a).
-- Compatibility: EXPAND (new schema, tables and entity kinds). Forward-only (Rev 3.0 M.9).

SET ROLE peep_owner;

CREATE SCHEMA req;

-- A requirement as part of the design revision (snapshot model A, REV §8.2). Written by WP2 (REQUIREMENT_REVISION).
CREATE TABLE req.requirement (
  tenant_id           uuid NOT NULL,
  id                  uuid PRIMARY KEY,
  kind                text NOT NULL DEFAULT 'REQUIREMENT_REVISION' CHECK (kind = 'REQUIREMENT_REVISION'),
  design_revision_id  uuid NOT NULL,
  key                 text NOT NULL CHECK (key ~ '^REQ-[A-Z0-9][A-Z0-9_.-]{0,62}$'),
  statement           text NOT NULL CHECK (length(statement) BETWEEN 1 AND 4000),
  rationale           text CHECK (rationale IS NULL OR length(rationale) BETWEEN 1 AND 4000),
  priority            text CHECK (priority IS NULL OR length(priority) BETWEEN 1 AND 40),
  acceptance_criterion text CHECK (acceptance_criterion IS NULL OR length(acceptance_criterion) BETWEEN 1 AND 4000),
  relation            text NOT NULL CHECK (relation IN ('MIN','MAX','NOMINAL','RANGE','NONE')),
  value               numeric,
  lo                  numeric,
  hi                  numeric,
  unit                text,
  unknown_reason      text CHECK (unknown_reason IS NULL OR length(unknown_reason) BETWEEN 1 AND 1000),
  verification_method text NOT NULL CHECK (verification_method IN ('ANALYSIS','SIMULATION','TEST','INSPECTION','DEMONSTRATION')),
  source              text NOT NULL CHECK (length(source) BETWEEN 1 AND 1000),          -- REQ_SOURCE_REQUIRED
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  UNIQUE (design_revision_id, key),
  UNIQUE (id, design_revision_id),
  -- the value columns match the relation; an UNKNOWN value carries a reason instead (WF-02 step 5; never defaulted)
  CHECK (CASE relation
           WHEN 'NONE'  THEN value IS NULL AND lo IS NULL AND hi IS NULL AND unit IS NULL AND unknown_reason IS NULL
           WHEN 'RANGE' THEN value IS NULL AND ((lo IS NOT NULL AND hi IS NOT NULL AND lo <= hi AND unit IS NOT NULL
                                                 AND unknown_reason IS NULL)
                                                OR (lo IS NULL AND hi IS NULL AND unknown_reason IS NOT NULL))
           ELSE lo IS NULL AND hi IS NULL AND ((value IS NOT NULL AND unit IS NOT NULL AND unknown_reason IS NULL)
                                               OR (value IS NULL AND unknown_reason IS NOT NULL))
         END)
);

-- An allocation of a requirement to a rule input (DIRECT) or to a method output checked against a quantity (DERIVED),
-- DR-057 item 2. Written by WP5 (REQUIREMENT_ALLOCATION).
CREATE TABLE req.requirement_allocation (
  tenant_id           uuid NOT NULL,
  id                  uuid PRIMARY KEY,
  kind                text NOT NULL DEFAULT 'REQUIREMENT_ALLOCATION' CHECK (kind = 'REQUIREMENT_ALLOCATION'),
  design_revision_id  uuid NOT NULL,
  requirement_id      uuid NOT NULL,
  allocation_kind     text NOT NULL CHECK (allocation_kind IN ('DIRECT','DERIVED')),
  stage_path          text NOT NULL,
  constraint_key      text CHECK (constraint_key ~ '^TC-[0-9]{2}$|^[a-z][a-z0-9_.]*$'),  -- DIRECT: the rule
  analysis_key        text CHECK (analysis_key ~ '^[A-Z][A-Z0-9_]*$'),           -- DERIVED: the analysis of the plan
  input_definition    text NOT NULL,                                             -- the quantity the requirement gives
  input_bind          text NOT NULL CHECK (input_bind ~ '^self(:[A-Z][A-Z0-9_]*)?$'),  -- expression bind form
  checked_definition  text,                                                       -- DERIVED: quantity checked
  checked_bind        text CHECK (checked_bind ~ '^self(:[A-Z][A-Z0-9_]*)?$'),
  comparator          text CHECK (comparator IN ('GE','LE')),                    -- DERIVED: checked GE|LE method output
  severity            text CHECK (severity IN ('HARD','SOFT')),                  -- DERIVED: severity of the compiled rule
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (requirement_id, design_revision_id) REFERENCES req.requirement(id, design_revision_id),
  CHECK ((allocation_kind = 'DIRECT') = (constraint_key IS NOT NULL AND analysis_key IS NULL AND checked_definition IS NULL
                                         AND checked_bind IS NULL AND comparator IS NULL AND severity IS NULL)),
  CHECK ((allocation_kind = 'DERIVED') = (analysis_key IS NOT NULL AND constraint_key IS NULL AND checked_definition IS NOT NULL
                                          AND checked_bind IS NOT NULL AND comparator IS NOT NULL AND severity IS NOT NULL)),
  UNIQUE (design_revision_id, stage_path, constraint_key, input_definition, input_bind),
  UNIQUE (design_revision_id, stage_path, analysis_key, input_definition, input_bind),
  UNIQUE (id, design_revision_id)
);

-- The rule an allocation compiles to (I-11; WF-02 step 7): one constraint instance per allocation.
CREATE TABLE wp5.constraint_instance (
  tenant_id           uuid NOT NULL,
  id                  uuid PRIMARY KEY,
  kind                text NOT NULL DEFAULT 'CONSTRAINT_INSTANCE' CHECK (kind = 'CONSTRAINT_INSTANCE'),
  design_revision_id  uuid NOT NULL,
  allocation_id       uuid NOT NULL,
  stage_path          text NOT NULL,
  constraint_key      text NOT NULL CHECK (constraint_key ~ '^TC-[0-9]{2}$|^[a-z][a-z0-9_.]*$'),
  definition          jsonb NOT NULL,              -- constraint definition (contracts/schemas/domain/constraint_definition)
  inputs              jsonb NOT NULL,              -- binding key -> source {"requirement": key} or {"method": key@version}
  definition_hash     char(64) NOT NULL CHECK (definition_hash ~ '^[0-9a-f]{64}$'),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id) REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (allocation_id, design_revision_id) REFERENCES req.requirement_allocation(id, design_revision_id)
      ON DELETE CASCADE,
  UNIQUE (allocation_id),
  UNIQUE (design_revision_id, stage_path, constraint_key),   -- one instance per rule and stage (S2R-N-12)
  UNIQUE (id, design_revision_id)
);

INSERT INTO platform.entity_kind VALUES
  ('REQUIREMENT_REVISION',   'WP2', true, 'CONTENT', 'req.requirement'),
  ('REQUIREMENT_ALLOCATION', 'WP5', true, 'CONTENT', 'req.requirement_allocation'),
  ('CONSTRAINT_INSTANCE',    'WP5', true, 'CONTENT', 'wp5.constraint_instance');

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['req.requirement','req.requirement_allocation','wp5.constraint_instance'] LOOP
    EXECUTE format('CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr6_tenant_consistency()', t);
    EXECUTE format('CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr3_mutability(''CONTENT'')', t);
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION wp2.tr_package_immutable()', t);
    EXECUTE format('CREATE TRIGGER tr2_registry AFTER DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr2_delete_registry_row()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
END $$;

GRANT USAGE ON SCHEMA req TO peep_wp2, peep_wp5, peep_integrity;
-- WP2 writes requirements; WP5 writes allocations and constraint instances; each reads the other only through ports
GRANT SELECT, INSERT, UPDATE, DELETE ON req.requirement TO peep_wp2;
GRANT SELECT, INSERT, UPDATE, DELETE ON req.requirement_allocation, wp5.constraint_instance TO peep_wp5;
GRANT SELECT ON req.requirement, req.requirement_allocation, wp5.constraint_instance TO peep_integrity;

RESET ROLE;
