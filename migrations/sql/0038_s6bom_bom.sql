-- 0038 — S6-BOM: BOM module (MOD-08) data, part 1: role, schema bom, BOM, items, lines, effectivity, alternates and
-- the alternate proposal / approval / lifecycle waiver records (task S6-BOM, ADR-106, ADR-107; owner A-71, card B-3).
-- Sources: Rev 3.0 H.1 MOD-08 "Data owned", H.7 data model, H.8 quantities and effectivity, H.10 validation rules,
-- M.4 (bom.bom_line DDL sketch), V.3 (tenant columns, composite keys, RLS ENABLE + FORCE), S1 §6.3 (mutability classes).
-- Columns that Rev 3.0 does not name are NEW (S6-BOM), PROPOSED (ADR-106).
-- BOM rows are registry-less CONTENT rows (tr3_mutability 'CONTENT': FROZEN / SUPERSEDED revisions refuse every write,
-- REVISION_FROZEN); proposals, approvals and waivers are registry-less RECORD rows (insert-only).
-- Compatibility: EXPAND (new role, new schema, new tables). Forward-only (Rev 3.0 M.9).

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'peep_bom') THEN
    CREATE ROLE peep_bom NOLOGIN;
  END IF;
END $$;
GRANT peep_bom TO peep_app WITH INHERIT FALSE, SET TRUE;

SET ROLE peep_owner;

CREATE SCHEMA bom;

-- ======================================================================= H.7 bom
CREATE TABLE bom.bom (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  design_revision_id uuid NOT NULL,
  bom_kind           text NOT NULL CHECK (bom_kind IN ('ENGINEERING','PROTOTYPE','RELEASED','AS_BUILT')),
  root_path          text NOT NULL CHECK (length(root_path) BETWEEN 1 AND 500),   -- the assembly root (system root path)
  inputs_hash        char(64) NOT NULL CHECK (inputs_hash ~ '^[0-9a-f]{64}$'),   -- what the generator read (stale check)
  generated_by       uuid NOT NULL,
  generated_at       timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  UNIQUE (design_revision_id, bom_kind),                  -- H.7: one ENGINEERING BOM per design revision (KB-4)
  UNIQUE (tenant_id, id),
  UNIQUE (id, design_revision_id)
);

-- H.7 bom_item: assembly node; parent in the same BOM (composite FK)
CREATE TABLE bom.bom_item (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  bom_id             uuid NOT NULL,
  design_revision_id uuid NOT NULL,
  parent_item_id     uuid,
  item_type          text NOT NULL CHECK (item_type IN ('ASSEMBLY','SUBASSEMBLY','PCBA','PART','MATERIAL')),
  item_path          text NOT NULL CHECK (length(item_path) BETWEEN 1 AND 500),
  FOREIGN KEY (bom_id, design_revision_id) REFERENCES bom.bom(id, design_revision_id),
  FOREIGN KEY (parent_item_id, bom_id) REFERENCES bom.bom_item(id, bom_id),
  UNIQUE (bom_id, item_path),
  UNIQUE (id, bom_id),
  UNIQUE (tenant_id, id)
);

CREATE UNIQUE INDEX ux_bom_item_one_root ON bom.bom_item (bom_id) WHERE parent_item_id IS NULL;

-- H.7 bom_line: exactly one source; quantity rule FIXED / PER_PARALLEL_COUNT / FORMULA_REF (PER_REFDES comes with
-- S6-BOMSCH and is refused by the service until then)
CREATE TABLE bom.bom_line (
  tenant_id             uuid NOT NULL,
  id                    uuid PRIMARY KEY,
  bom_id                uuid NOT NULL,
  design_revision_id    uuid NOT NULL,
  bom_item_id           uuid NOT NULL,
  component_revision_id uuid NOT NULL,
  quantity              numeric(18,6) NOT NULL CHECK (quantity > 0),
  quantity_unit         text NOT NULL CHECK (quantity_unit IN ('EA','m','kg','L')),
  quantity_rule         text NOT NULL CHECK (quantity_rule IN ('FIXED','PER_REFDES','PER_PARALLEL_COUNT','FORMULA_REF')),
  quantity_factor       integer NOT NULL DEFAULT 1 CHECK (quantity_factor BETWEEN 1 AND 100000),
  formula_ref           jsonb,
  source                text NOT NULL CHECK (source IN ('ASSIGNMENT','SCHEMATIC','MANUAL')),
  assignment_path       text,
  note                  text CHECK (note IS NULL OR length(note) BETWEEN 1 AND 500),
  FOREIGN KEY (bom_id, design_revision_id) REFERENCES bom.bom(id, design_revision_id),
  FOREIGN KEY (bom_item_id, bom_id) REFERENCES bom.bom_item(id, bom_id),
  FOREIGN KEY (tenant_id, component_revision_id) REFERENCES comp.component_revision(tenant_id, id),
  CHECK ((source = 'ASSIGNMENT') = (assignment_path IS NOT NULL)),                       -- exactly one source (H.7)
  CHECK ((quantity_rule = 'FORMULA_REF') = (formula_ref IS NOT NULL)),
  CHECK (quantity_rule <> 'PER_PARALLEL_COUNT' OR source = 'ASSIGNMENT'),
  CHECK (quantity_unit = 'EA' OR quantity_rule IN ('FIXED','FORMULA_REF')),
  CHECK (quantity_unit <> 'EA' OR quantity = trunc(quantity)),                           -- a count is whole
  UNIQUE (bom_item_id, component_revision_id),            -- group by (component revision, item path) (MM-08.01)
  UNIQUE (id, bom_id),
  UNIQUE (tenant_id, id)
);

-- H.7 bom_effectivity: a variant predicate (neutral AST, H.8), one per line
CREATE TABLE bom.bom_effectivity (
  tenant_id          uuid NOT NULL,
  bom_line_id        uuid PRIMARY KEY,
  bom_id             uuid NOT NULL,
  design_revision_id uuid NOT NULL,
  predicate          jsonb NOT NULL CHECK (jsonb_typeof(predicate) = 'object'),
  FOREIGN KEY (bom_line_id, bom_id) REFERENCES bom.bom_line(id, bom_id) ON DELETE CASCADE,
  FOREIGN KEY (bom_id, design_revision_id) REFERENCES bom.bom(id, design_revision_id)
);

-- ======================================================================= records (insert-only, human approvals)
-- An AI actor may only PROPOSE an alternate (N-01; T-BOM-10): the proposal is a RECORD, never content.
CREATE TABLE bom.alternate_proposal (
  tenant_id             uuid NOT NULL,
  id                    uuid PRIMARY KEY,
  design_revision_id    uuid NOT NULL,
  item_path             text NOT NULL,
  component_revision_id uuid NOT NULL,                    -- the line's component
  alternate_component_revision_id uuid NOT NULL,
  scope                 text NOT NULL CHECK (scope IN ('ALL','VARIANT')),
  rationale             text NOT NULL CHECK (length(rationale) BETWEEN 1 AND 2000),
  proposed_by           uuid NOT NULL,
  proposed_by_kind      text NOT NULL CHECK (proposed_by_kind IN ('USER','SERVICE','AI')),
  created_at            timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, component_revision_id) REFERENCES comp.component_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, alternate_component_revision_id) REFERENCES comp.component_revision(tenant_id, id),
  UNIQUE (tenant_id, id)
);

-- H.7 approval_record_id: the approval of an alternate by a person, with the five reviews of v2.3 §6.6 (H.7 rule)
CREATE TABLE bom.alternate_approval (
  tenant_id             uuid NOT NULL,
  id                    uuid PRIMARY KEY,
  design_revision_id    uuid NOT NULL,
  item_path             text NOT NULL,
  component_revision_id uuid NOT NULL,
  alternate_component_revision_id uuid NOT NULL,
  scope                 text NOT NULL CHECK (scope IN ('ALL','VARIANT')),
  impact_review         jsonb NOT NULL CHECK (jsonb_typeof(impact_review) = 'object'
                                              AND impact_review ?& ARRAY['electrical','thermal','mechanical','firmware','compliance']),
  approver_id           uuid NOT NULL,
  approver_kind         text NOT NULL CHECK (approver_kind = 'USER'),     -- a person; never an AI or a service
  decided_at            timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, component_revision_id) REFERENCES comp.component_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, alternate_component_revision_id) REFERENCES comp.component_revision(tenant_id, id),
  UNIQUE (tenant_id, id)
);

-- H.7 bom_alternate (CONTENT): an alternate of a line; APPROVED only with an approval record of a person
CREATE TABLE bom.bom_alternate (
  tenant_id             uuid NOT NULL,
  id                    uuid PRIMARY KEY,
  bom_id                uuid NOT NULL,
  design_revision_id    uuid NOT NULL,
  bom_line_id           uuid NOT NULL,
  alternate_component_revision_id uuid NOT NULL,
  scope                 text NOT NULL DEFAULT 'ALL' CHECK (scope IN ('ALL','VARIANT')),
  status                text NOT NULL DEFAULT 'UNAPPROVED' CHECK (status IN ('UNAPPROVED','APPROVED')),
  approval_record_id    uuid,
  impact_review_ref     text CHECK (impact_review_ref IS NULL OR length(impact_review_ref) BETWEEN 1 AND 500),
  proposal_id           uuid,
  added_by              uuid NOT NULL,                    -- who entered the alternate (A-84: Mode B approver is another person)
  FOREIGN KEY (bom_line_id, bom_id) REFERENCES bom.bom_line(id, bom_id) ON DELETE CASCADE,
  FOREIGN KEY (bom_id, design_revision_id) REFERENCES bom.bom(id, design_revision_id),
  FOREIGN KEY (tenant_id, alternate_component_revision_id) REFERENCES comp.component_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, approval_record_id) REFERENCES bom.alternate_approval(tenant_id, id),
  FOREIGN KEY (tenant_id, proposal_id) REFERENCES bom.alternate_proposal(tenant_id, id),
  CHECK ((status = 'APPROVED') = (approval_record_id IS NOT NULL)),
  UNIQUE (bom_line_id, alternate_component_revision_id),
  UNIQUE (tenant_id, id)
);

-- H.10 / T-BOM-04: an approved waiver lets an OBSOLETE part stay in a released BOM (a person decides, per revision)
CREATE TABLE bom.lifecycle_waiver (
  tenant_id             uuid NOT NULL,
  id                    uuid PRIMARY KEY,
  design_revision_id    uuid NOT NULL,
  component_revision_id uuid NOT NULL,
  reason                text NOT NULL CHECK (length(reason) BETWEEN 1 AND 2000),
  approver_id           uuid NOT NULL,
  approver_kind         text NOT NULL CHECK (approver_kind = 'USER'),
  decided_at            timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, component_revision_id) REFERENCES comp.component_revision(tenant_id, id),
  UNIQUE (tenant_id, id)
);

-- ======================================================================= triggers, RLS
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['bom.bom','bom.bom_item','bom.bom_line','bom.bom_effectivity','bom.bom_alternate'] LOOP
    EXECUTE format('CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr6_tenant_consistency()', t);
    EXECUTE format('CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr3_mutability(''CONTENT'')', t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['bom.alternate_proposal','bom.alternate_approval','bom.lifecycle_waiver'] LOOP
    EXECUTE format('CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr6_tenant_consistency()', t);
    EXECUTE format('CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr3_mutability(''RECORD'')', t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['bom.bom','bom.bom_item','bom.bom_line','bom.bom_effectivity','bom.bom_alternate',
                           'bom.alternate_proposal','bom.alternate_approval','bom.lifecycle_waiver'] LOOP
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION wp2.tr_package_immutable()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
END $$;

-- ======================================================================= Mode B approvals (A-84, A-85, A-91; A-26)
-- In Mode B (platform.revision_mode_b) an alternate approval and a lifecycle waiver are written by a member holding
-- APPROVER, recorded as a person; an alternate counts as APPROVED only on an approval record of that alternate (same
-- main part, same alternate part) given by such a member who did not add it. The rule is checked on every INSERT and on
-- every change of status or approval record, so a child draft cannot carry a Mode A approval into Mode B (A-91). The
-- service checks the same first (peep.identity.rbac; REVIEW_INDEPENDENCE_VIOLATION as wp2.tr_approval_check); the
-- database refuses a path round the service. Mode A: no check. Functions are owned by peep_integrity (below).
CREATE FUNCTION bom.alternate_approval_problem(p_tenant uuid, p_approval uuid, p_added_by uuid, p_line uuid,
                                               p_alternate uuid) RETURNS text
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform, bom AS $$
  SELECT CASE WHEN a.id IS NULL THEN 'NO_RECORD'
              WHEN a.component_revision_id IS DISTINCT FROM l.component_revision_id
                OR a.alternate_component_revision_id IS DISTINCT FROM p_alternate THEN 'OTHER_ALTERNATE'
              WHEN a.approver_id IS NOT DISTINCT FROM p_added_by THEN 'ADDER'
              WHEN NOT platform.has_role(p_tenant, a.approver_id, 'APPROVER') THEN 'ROLE'
              WHEN NOT platform.account_is_person(a.approver_id) THEN 'PERSON'
         END
    FROM (SELECT 1) x
    LEFT JOIN bom.alternate_approval a ON a.tenant_id = p_tenant AND a.id = p_approval
    LEFT JOIN bom.bom_line l ON l.tenant_id = p_tenant AND l.id = p_line $$;

CREATE FUNCTION bom.tr_modeb_approver() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, bom AS $$
BEGIN
  IF platform.revision_mode_b(NEW.tenant_id, NEW.design_revision_id) THEN
    IF NOT platform.has_role(NEW.tenant_id, NEW.approver_id, 'APPROVER') THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        'in Mode B an alternate approval and a lifecycle waiver need the APPROVER role (A-84, A-85)');
    END IF;
    PERFORM platform.require_person(NEW.approver_id, 'approving a BOM alternate or waiving a lifecycle block');   -- A-26
  END IF;
  RETURN NEW;
END $$;

CREATE FUNCTION bom.tr_modeb_alternate() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, bom AS $$
DECLARE why text;
BEGIN
  IF TG_OP = 'UPDATE' AND NEW.added_by IS DISTINCT FROM OLD.added_by THEN
    PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION', 'who added an alternate is never changed (A-84)');
  END IF;
  IF NEW.status = 'APPROVED'
     AND (TG_OP = 'INSERT' OR OLD.status IS DISTINCT FROM 'APPROVED'
          OR NEW.approval_record_id IS DISTINCT FROM OLD.approval_record_id
          OR NEW.bom_line_id IS DISTINCT FROM OLD.bom_line_id
          OR NEW.alternate_component_revision_id IS DISTINCT FROM OLD.alternate_component_revision_id)
     AND platform.revision_mode_b(NEW.tenant_id, NEW.design_revision_id) THEN
    why := bom.alternate_approval_problem(NEW.tenant_id, NEW.approval_record_id, NEW.added_by, NEW.bom_line_id,
                                          NEW.alternate_component_revision_id);
    IF why = 'ADDER' THEN
      PERFORM platform.raise_code('REVIEW_INDEPENDENCE_VIOLATION',
        'in Mode B the member who added an alternate does not approve it (A-84)');
    ELSIF why IS NOT NULL THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        format('in Mode B an alternate is APPROVED only on an approval record of that alternate given by an APPROVER who is a person (A-84, A-91): %s', why));
    END IF;
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER tr_modeb_approver BEFORE INSERT ON bom.alternate_approval FOR EACH ROW EXECUTE FUNCTION bom.tr_modeb_approver();
CREATE TRIGGER tr_modeb_approver BEFORE INSERT ON bom.lifecycle_waiver FOR EACH ROW EXECUTE FUNCTION bom.tr_modeb_approver();
CREATE TRIGGER tr_modeb_alternate BEFORE INSERT OR UPDATE ON bom.bom_alternate FOR EACH ROW
  EXECUTE FUNCTION bom.tr_modeb_alternate();

-- ======================================================================= privileges
GRANT USAGE ON SCHEMA platform TO peep_bom;
GRANT EXECUTE ON FUNCTION platform.current_tenant(), platform.raise_code(text, text) TO peep_bom;
GRANT USAGE ON SCHEMA bom TO peep_bom, peep_integrity;
GRANT SELECT, INSERT, UPDATE, DELETE ON bom.bom, bom.bom_item, bom.bom_line, bom.bom_effectivity, bom.bom_alternate
  TO peep_bom;
GRANT SELECT, INSERT ON bom.alternate_proposal, bom.alternate_approval, bom.lifecycle_waiver TO peep_bom;
GRANT SELECT ON ALL TABLES IN SCHEMA bom TO peep_integrity;
GRANT EXECUTE ON FUNCTION platform.raise_code(text, text) TO peep_integrity;
GRANT EXECUTE ON FUNCTION bom.alternate_approval_problem(uuid, uuid, uuid, uuid, uuid) TO peep_bom;

RESET ROLE;

-- ownership as the other Mode B functions (0029): peep_integrity, which cannot write BOM tables
GRANT CREATE ON SCHEMA bom TO peep_integrity;                       -- needed only to take ownership; revoked below
ALTER FUNCTION bom.alternate_approval_problem(uuid, uuid, uuid, uuid, uuid) OWNER TO peep_integrity;
ALTER FUNCTION bom.tr_modeb_approver() OWNER TO peep_integrity;
ALTER FUNCTION bom.tr_modeb_alternate() OWNER TO peep_integrity;
REVOKE CREATE ON SCHEMA bom FROM peep_integrity;
