-- 0027 — PH-05 contract lock (2/3): authored trace links, suspect-link marking, re-confirmation, V-model tags.
-- Task PH-05-CONTRACT.
-- Sources: Rev 3.0 P.1 (authored trace `wp2.trace_link`, stored, typed; link-type vocabulary PROPOSED), M_data M.1/M.5
-- (`wp2.trace_link`, index on source and target), C MOD-14; ADR-089 §2a (V-model stage labels), §4 Mode B
-- ("every trace link from it is marked is_suspect … a suspect link blocks the RELEASE freeze until a reviewer other than
-- the changer re-confirms or re-traces it; the confirmation is an append-only audit record").
-- ST-1 ("staleness is computed, never stored as a mutable flag on RECORD rows") is not touched: a trace link is CONTENT,
-- and is_suspect is the ADR-089 suspect mark, not run staleness (discrepancy note in tasks/PH-05-CONTRACT/RESULT.md).
-- Ownership: WP2 (MOD-14). Numbered 0027; revises 0026. Compatibility: EXPAND (new tables only). Forward-only (M.9).
--
-- Mechanism. A producer (MOD-03 requirement edit, MOD-14 evidence, …; wired in WT-1) records that an item changed by
-- inserting one wp2.trace_item_change row (RECORD) with the item's new content fingerprint. An AFTER INSERT trigger marks
-- every link whose source is that item, in that revision, and whose recorded source_fingerprint differs, as suspect
-- (direct downstream links). A wp2.trace_link_confirmation row (RECORD) clears the mark; in Mode B it must come from a
-- REVIEWER or SAFETY_MANAGER who is not the user who made the change.

SET ROLE peep_owner;

-- ======================================================================= item change events (RECORD)
-- item_kind/item_id are not a foreign key: a DRAFT item may later be deleted, a record of its change stays
-- (as platform.audit_event.object_id, CP §5.5 note 3).
CREATE TABLE wp2.trace_item_change (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  design_revision_id uuid NOT NULL,
  item_kind          text NOT NULL CHECK (item_kind ~ '^[A-Z][A-Z0-9_]{0,62}$'),
  item_id            uuid NOT NULL,
  new_fingerprint    char(64) NOT NULL CHECK (new_fingerprint ~ '^[0-9a-f]{64}$'),
  changed_by         uuid NOT NULL REFERENCES platform.user_account(user_id),
  changed_at         timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  UNIQUE (tenant_id, id)
);
CREATE INDEX ix_trace_item_change_item ON wp2.trace_item_change (design_revision_id, item_id);

-- ======================================================================= trace links (CONTENT, revision-scoped)
-- Both ends are registry entities of the same revision (typed FK, Rev 3.0 P.1). Deleting an end deletes its links.
-- is_suspect / suspect_change_id / source_fingerprint are changed only by the integrity triggers below; the module role
-- has no UPDATE privilege. A new link starts confirmed at the source's current fingerprint.
CREATE TABLE wp2.trace_link (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  design_revision_id uuid NOT NULL,
  link_type          text NOT NULL CHECK (link_type IN ('DERIVES_FROM','ALLOCATED_TO','SATISFIED_BY','REALISES',
                                                        'IMPLEMENTS','ALLOCATES','VERIFIED_BY','EVIDENCED_BY',
                                                        'SUPERSEDES')),
  source_kind        text NOT NULL,
  source_id          uuid NOT NULL,
  target_kind        text NOT NULL,
  target_id          uuid NOT NULL,
  source_fingerprint char(64) NOT NULL CHECK (source_fingerprint ~ '^[0-9a-f]{64}$'),
  is_suspect         boolean NOT NULL DEFAULT false,
  suspect_change_id  uuid,
  created_by         uuid NOT NULL REFERENCES platform.user_account(user_id),
  created_at         timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, suspect_change_id) REFERENCES wp2.trace_item_change(tenant_id, id),   -- S1 rule 012
  FOREIGN KEY (tenant_id, source_id, source_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, target_id, target_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id) ON DELETE CASCADE,
  CHECK (source_id <> target_id),
  CHECK (is_suspect = (suspect_change_id IS NOT NULL)),
  UNIQUE (design_revision_id, link_type, source_id, target_id),
  UNIQUE (tenant_id, id),
  UNIQUE (id, design_revision_id)
);
CREATE INDEX ix_trace_link_source ON wp2.trace_link (design_revision_id, source_id);
CREATE INDEX ix_trace_link_target ON wp2.trace_link (design_revision_id, target_id);
CREATE INDEX ix_trace_link_suspect ON wp2.trace_link (design_revision_id) WHERE is_suspect;

-- ======================================================================= re-confirmation of a suspect link (RECORD)
-- trace_link_id is checked by trigger, not by FK: the link may later be deleted (re-traced), the record stays.
CREATE TABLE wp2.trace_link_confirmation (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  design_revision_id uuid NOT NULL,
  trace_link_id      uuid NOT NULL,
  change_id          uuid NOT NULL,
  confirmed_by       uuid NOT NULL REFERENCES platform.user_account(user_id),
  rationale          text NOT NULL CHECK (length(rationale) BETWEEN 1 AND 4000),
  confirmed_at       timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, change_id) REFERENCES wp2.trace_item_change(tenant_id, id),           -- S1 rule 012
  UNIQUE (trace_link_id, change_id),
  UNIQUE (tenant_id, id)
);

-- ======================================================================= V-model / ASPICE tags of work products (CONTENT)
-- One tag per entity: V-model stage (ADR-089 §2a), ASPICE process group and base practice (identifiers from the aspice
-- standard package, not validated here), ASIL of a safety work product (ADR-089 §4). Used by the V-model board (WT-3).
CREATE TABLE wp2.work_product_tag (
  tenant_id          uuid NOT NULL,
  design_revision_id uuid NOT NULL,
  entity_id          uuid NOT NULL,
  entity_kind        text NOT NULL,
  v_stage            text NOT NULL CHECK (v_stage ~ '^V-(REQ|ARCH|DESIGN|IMPL|UNIT|INT|SYS)$'),
  process_group      text CHECK (process_group IN ('SYS','HWE','SWE')),
  base_practice      text CHECK (length(base_practice) BETWEEN 1 AND 40),
  asil               text CHECK (asil IN ('QM','ASIL_A','ASIL_B','ASIL_C','ASIL_D')),
  PRIMARY KEY (design_revision_id, entity_id),
  UNIQUE (tenant_id, design_revision_id, entity_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, entity_id, entity_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id) ON DELETE CASCADE,
  CHECK (base_practice IS NULL OR process_group IS NOT NULL)
);

-- ======================================================================= integrity triggers
-- Guard of wp2.trace_link (in place of TR-3): a link is created and deleted only while the revision is DRAFT; only the
-- suspect columns change, and only while DRAFT or IN_REVIEW (a confirmation may come during review).
CREATE FUNCTION wp2.tr_trace_link_guard() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE st text; r record;
BEGIN
  r := CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
  IF TG_OP = 'INSERT' AND (NEW.is_suspect OR NEW.suspect_change_id IS NOT NULL) THEN
    PERFORM platform.raise_code('TRACE_LINK_IMMUTABLE', 'a new trace link starts confirmed (is_suspect false)');
  END IF;
  IF TG_OP = 'UPDATE' AND (NEW.tenant_id, NEW.id, NEW.design_revision_id, NEW.link_type, NEW.source_kind,
        NEW.source_id, NEW.target_kind, NEW.target_id, NEW.created_by, NEW.created_at)
      IS DISTINCT FROM (OLD.tenant_id, OLD.id, OLD.design_revision_id, OLD.link_type, OLD.source_kind,
        OLD.source_id, OLD.target_kind, OLD.target_id, OLD.created_by, OLD.created_at) THEN
    PERFORM platform.raise_code('TRACE_LINK_IMMUTABLE', 'a trace link is deleted and created again, never edited');
  END IF;
  SELECT state INTO st FROM wp2.design_revision WHERE id = r.design_revision_id FOR SHARE;
  IF st IS NULL THEN
    PERFORM platform.raise_code('REVISION_NOT_FOUND', format('design revision %s does not exist', r.design_revision_id));
  ELSIF st IN ('FROZEN','SUPERSEDED') THEN
    PERFORM platform.raise_code('REVISION_FROZEN', format('revision %s is %s', r.design_revision_id, st));
  ELSIF st = 'DRAFT' OR (TG_OP = 'UPDATE' AND st = 'IN_REVIEW') THEN
    RETURN r;
  END IF;
  PERFORM platform.raise_code('REVISION_NOT_EDITABLE', format('revision %s is %s', r.design_revision_id, st));
  RETURN r;
END $$;

-- AFTER INSERT on trace_item_change: mark the direct downstream links of the changed item suspect. A link already
-- suspect takes the newest change (its changer is the one who may not confirm).
CREATE FUNCTION wp2.tr_mark_suspect() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
BEGIN
  UPDATE wp2.trace_link SET is_suspect = true, suspect_change_id = NEW.id
   WHERE tenant_id = NEW.tenant_id AND design_revision_id = NEW.design_revision_id AND source_id = NEW.item_id
     AND source_fingerprint <> NEW.new_fingerprint;
  RETURN NULL;
END $$;

-- BEFORE INSERT on trace_link_confirmation: the link exists in the row's revision and tenant, is suspect, and the
-- confirmation answers its latest change; in Mode B the confirmer holds REVIEWER or SAFETY_MANAGER and is not the
-- changer (ADR-089 §4).
CREATE FUNCTION wp2.tr_confirmation_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE l record; changer uuid;
BEGIN
  SELECT * INTO l FROM wp2.trace_link
   WHERE id = NEW.trace_link_id AND tenant_id = NEW.tenant_id AND design_revision_id = NEW.design_revision_id
   FOR UPDATE;
  IF NOT FOUND THEN
    PERFORM platform.raise_code('RESOURCE_NOT_FOUND', format('trace link %s not found', NEW.trace_link_id));
  END IF;
  IF NOT l.is_suspect OR l.suspect_change_id IS DISTINCT FROM NEW.change_id THEN
    PERFORM platform.raise_code('TRACE_LINK_NOT_SUSPECT',
      format('trace link %s is not suspect for change %s', NEW.trace_link_id, NEW.change_id));
  END IF;
  IF platform.revision_profile(NEW.tenant_id, NEW.design_revision_id) = 'AUTOMOTIVE_ISO26262_ASPICE' THEN
    SELECT changed_by INTO changer FROM wp2.trace_item_change WHERE id = NEW.change_id;
    IF changer = NEW.confirmed_by THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        'I3 independence: the user who changed the source cannot confirm its suspect link (ADR-089 §4)');
    END IF;
    IF NOT (platform.has_role(NEW.tenant_id, NEW.confirmed_by, 'REVIEWER')
            OR platform.has_role(NEW.tenant_id, NEW.confirmed_by, 'SAFETY_MANAGER')) THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        'a suspect link is confirmed by a REVIEWER or SAFETY_MANAGER (Mode B)');
    END IF;
  END IF;
  RETURN NEW;
END $$;

-- AFTER INSERT on trace_link_confirmation: clear the mark and record the confirmed source fingerprint.
CREATE FUNCTION wp2.tr_confirmation_apply() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
BEGIN
  UPDATE wp2.trace_link l SET is_suspect = false, suspect_change_id = NULL, source_fingerprint = c.new_fingerprint
    FROM wp2.trace_item_change c
   WHERE c.id = NEW.change_id AND l.id = NEW.trace_link_id;
  RETURN NULL;
END $$;

GRANT CREATE ON SCHEMA wp2 TO peep_integrity;                      -- needed only to take ownership; revoked below
ALTER FUNCTION wp2.tr_trace_link_guard() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_mark_suspect() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_confirmation_check() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_confirmation_apply() OWNER TO peep_integrity;
REVOKE CREATE ON SCHEMA wp2 FROM peep_integrity;
GRANT SELECT ON wp2.trace_item_change, wp2.trace_link, wp2.trace_link_confirmation TO peep_integrity;
GRANT UPDATE (is_suspect, suspect_change_id, source_fingerprint) ON wp2.trace_link TO peep_integrity;

CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON wp2.trace_item_change
  FOR EACH ROW EXECUTE FUNCTION platform.tr6_tenant_consistency();
CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON wp2.trace_item_change
  FOR EACH ROW EXECUTE FUNCTION platform.tr3_mutability('RECORD');
CREATE TRIGGER tr_mark_suspect AFTER INSERT ON wp2.trace_item_change
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_mark_suspect();

CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON wp2.trace_link
  FOR EACH ROW EXECUTE FUNCTION platform.tr6_tenant_consistency();
CREATE TRIGGER tr_guard BEFORE INSERT OR UPDATE OR DELETE ON wp2.trace_link
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_trace_link_guard();

CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON wp2.trace_link_confirmation
  FOR EACH ROW EXECUTE FUNCTION platform.tr6_tenant_consistency();
CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON wp2.trace_link_confirmation
  FOR EACH ROW EXECUTE FUNCTION platform.tr3_mutability('RECORD');
CREATE TRIGGER tr_check BEFORE INSERT ON wp2.trace_link_confirmation
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_confirmation_check();
CREATE TRIGGER tr_apply AFTER INSERT ON wp2.trace_link_confirmation
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_confirmation_apply();

CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON wp2.work_product_tag
  FOR EACH ROW EXECUTE FUNCTION platform.tr6_tenant_consistency();
CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON wp2.work_product_tag
  FOR EACH ROW EXECUTE FUNCTION platform.tr3_mutability('CONTENT');

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['wp2.trace_item_change','wp2.trace_link_confirmation'] LOOP
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION platform.tr_audit_append_only()', t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['wp2.trace_item_change','wp2.trace_link','wp2.trace_link_confirmation',
                           'wp2.work_product_tag'] LOOP
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
END $$;

-- MOD-14 (peep_wp2) writes; no module role may UPDATE a link (the suspect columns belong to the triggers).
GRANT SELECT, INSERT, DELETE ON wp2.trace_link TO peep_wp2;
GRANT SELECT, INSERT ON wp2.trace_item_change, wp2.trace_link_confirmation TO peep_wp2;
GRANT SELECT, INSERT, UPDATE, DELETE ON wp2.work_product_tag TO peep_wp2;

RESET ROLE;
