-- 0031 — PH-05 stage review R1 fix round (task PH-05-STAGE-R1-FIX1; tasks/PH-05/STAGE-REVIEW-R1.md FND-002, FND-007;
-- owner answers A-53 and A-56 of 2026-12-17 in tasks/PH-05/OWNER-ANSWERS-R1.md).
--
-- 1. A-53 (FND-002): whoever writes a change of a work product's ASIL — every wp2.work_product_tag_change RECORD, setting,
--    raising or lowering it — counts as an author of that work product, so in Mode B that person is neither its
--    independent reviewer nor its approver (the 0029 review and approval checks read wp2.work_product_author). Each
--    tag-change record writes one author row of the new basis ASIL_CHANGED (decision N-02: its own basis, so the record
--    of why the person is an author stays readable; the 0029 AUTHOR-role check of CREATED / CHANGED rows does not apply
--    to it, because the tag-change record's own trigger already asked for AUTHOR in Mode B, A-30). Tag-change records
--    written before 0031 get their author row here, once (they exist only on databases that ran 0029; nothing of PH-05
--    is on main yet). A child draft copies these rows as INHERITED like every other author row. One person may still be
--    reviewer, approver and safety manager of one item (A-53, unchanged).
--    A writer of the ASIL only is not an author of the content: an item with no creator, changer or inheritor recorded
--    (a kind without change producer) stays REVIEW_AUTHOR_UNKNOWN in Mode B (wp2.tr_review_check replaced; N-04).
-- 2. A-56 (FND-007): the sign-in mode of a user account (platform.user_account.auth_mode) is recorded once; an UPDATE
--    that changes it is refused (RECORD_IMMUTABLE), also for the identity module's own role. The INSTALL_ROLES rule of
--    0030 ("the account signs in LOCAL_SINGLE_USER") is then a database guarantee.
--
-- Compatibility: EXPAND (one widened CHECK, one new trigger on each of two tables, one trigger function replaced with a
-- narrower REVIEW_AUTHOR_UNKNOWN condition, author rows added for existing tag-change records). Forward-only.

SET ROLE peep_owner;

-- ======================================================================= 1. the ASIL writer is an author (A-53)
ALTER TABLE wp2.work_product_author DROP CONSTRAINT work_product_author_basis_check;
ALTER TABLE wp2.work_product_author ADD CONSTRAINT work_product_author_basis_check
  CHECK (basis IN ('CREATED','CHANGED','INHERITED','ASIL_CHANGED'));

CREATE FUNCTION wp2.tr_tag_change_author() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
BEGIN
  INSERT INTO wp2.work_product_author (tenant_id, id, design_revision_id, entity_kind, entity_id, user_id, basis)
  VALUES (NEW.tenant_id, gen_random_uuid(), NEW.design_revision_id, NEW.entity_kind, NEW.entity_id, NEW.changed_by,
          'ASIL_CHANGED');
  RETURN NULL;
END $$;

RESET ROLE;
-- The 0029 review check with one change (N-04): REVIEW_AUTHOR_UNKNOWN unless an author of the content (CREATED, CHANGED,
-- INHERITED) is recorded; the derived author_ids still include the ASIL writers, so they are refused as reviewers. The
-- owner (peep_integrity, set by 0029) is kept by CREATE OR REPLACE, run as the migration runner.
CREATE OR REPLACE FUNCTION wp2.tr_review_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE last_round integer; authors uuid[];
BEGIN
  IF NOT EXISTS (SELECT 1 FROM platform.entity e WHERE e.id = NEW.subject_id AND e.kind = NEW.subject_kind
                    AND e.tenant_id = NEW.tenant_id AND e.design_revision_id = NEW.design_revision_id) THEN
    PERFORM platform.raise_code('RESOURCE_NOT_FOUND',
      format('review subject %s %s not found in revision %s', NEW.subject_kind, NEW.subject_id, NEW.design_revision_id));
  END IF;
  PERFORM pg_advisory_xact_lock(hashtextextended(NEW.design_revision_id::text || NEW.subject_id::text, 0));
  SELECT max(round) INTO last_round FROM wp2.review
   WHERE design_revision_id = NEW.design_revision_id AND subject_id = NEW.subject_id;
  IF NEW.round <> coalesce(last_round, 0) + 1 THEN
    PERFORM platform.raise_code('REVIEW_ROUND_INVALID',
      format('review of %s: round %s given, next round is %s', NEW.subject_id, NEW.round, coalesce(last_round, 0) + 1));
  END IF;
  SELECT coalesce(array_agg(DISTINCT a.user_id ORDER BY a.user_id), '{}'::uuid[]) INTO authors
    FROM wp2.work_product_author a
   WHERE a.tenant_id = NEW.tenant_id AND a.design_revision_id = NEW.design_revision_id AND a.entity_id = NEW.subject_id;
  NEW.author_ids := authors;
  NEW.author_id := NULL;
  -- A-25: the ASIL the round judged; a later change of the tag's ASIL makes the round and its sign-offs STALE
  NEW.subject_asil := (SELECT t.asil FROM wp2.work_product_tag t
                        WHERE t.design_revision_id = NEW.design_revision_id AND t.entity_id = NEW.subject_id);
  IF platform.revision_mode_b(NEW.tenant_id, NEW.design_revision_id) THEN
    PERFORM platform.require_person(NEW.reviewer_id, 'reviewing');                                       -- A-26
    -- 0031 (N-04): a writer of the item's ASIL (ASIL_CHANGED, A-53) is an author but says nothing of who wrote its
    -- content; without a recorded creator, changer or inheritor the item is still not reviewable in Mode B
    IF NOT EXISTS (SELECT 1 FROM wp2.work_product_author a
                    WHERE a.tenant_id = NEW.tenant_id AND a.design_revision_id = NEW.design_revision_id
                      AND a.entity_id = NEW.subject_id AND a.basis <> 'ASIL_CHANGED') THEN
      PERFORM platform.raise_code('REVIEW_AUTHOR_UNKNOWN',
        format('no author of the content is recorded for %s %s; it cannot be reviewed in Mode B', NEW.subject_kind,
               NEW.subject_id));
    END IF;
    IF NEW.reviewer_id = ANY (authors) THEN
      PERFORM platform.raise_code('REVIEW_INDEPENDENCE_VIOLATION',
        format('I3 independence: user %s created or changed %s and cannot review it (ADR-089 §4)',
               NEW.reviewer_id, NEW.subject_id));
    END IF;
    IF NOT (platform.has_role(NEW.tenant_id, NEW.reviewer_id, 'REVIEWER')
            OR platform.has_role(NEW.tenant_id, NEW.reviewer_id, 'SAFETY_MANAGER')) THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION', 'a reviewer holds REVIEWER or SAFETY_MANAGER (Mode B)');
    END IF;
  END IF;
  RETURN NEW;
END $$;
SET ROLE peep_owner;

-- ======================================================================= 2. auth_mode recorded once (A-56)
CREATE FUNCTION platform.tr_auth_mode_once() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  IF NEW.auth_mode IS DISTINCT FROM OLD.auth_mode THEN
    PERFORM platform.raise_code('RECORD_IMMUTABLE',
      format('user account %s: auth_mode %s is recorded once (A-56)', OLD.user_id, OLD.auth_mode));
  END IF;
  RETURN NEW;
END $$;

-- ======================================================================= ownership, grants, triggers
GRANT CREATE ON SCHEMA wp2 TO peep_integrity;                      -- needed only to take ownership; revoked below
ALTER FUNCTION wp2.tr_tag_change_author() OWNER TO peep_integrity;
REVOKE CREATE ON SCHEMA wp2 FROM peep_integrity;

CREATE TRIGGER tr_change_author AFTER INSERT ON wp2.work_product_tag_change
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_tag_change_author();
CREATE TRIGGER tr_auth_mode_once BEFORE UPDATE OF auth_mode ON platform.user_account
  FOR EACH ROW EXECUTE FUNCTION platform.tr_auth_mode_once();

RESET ROLE;

-- the author rows of the tag-change records written before 0031 (as the migration runner; RECORD rows are inserted only).
-- Not in a REJECTED design (task review r1 PR-001; decision N-12): it is final — no transition leaves REJECTED, no child
-- draft is made from it, no review or approval can be written in it — and it refuses every RECORD insert
-- (platform.tr3_mutability, REVISION_NOT_EDITABLE), which would stop this upgrade. Every other state accepts RECORD rows
-- (FROZEN and SUPERSEDED designs are read by the release gate and by child drafts), so they get their rows.
INSERT INTO wp2.work_product_author (tenant_id, id, design_revision_id, entity_kind, entity_id, user_id, basis, recorded_at)
SELECT x.tenant_id, gen_random_uuid(), x.design_revision_id, x.entity_kind, x.entity_id, x.changed_by, 'ASIL_CHANGED',
       x.changed_at
  FROM wp2.work_product_tag_change x
  JOIN wp2.design_revision d ON d.id = x.design_revision_id AND d.tenant_id = x.tenant_id
 WHERE d.state <> 'REJECTED'
   AND NOT EXISTS (SELECT 1 FROM wp2.work_product_author a
                    WHERE a.design_revision_id = x.design_revision_id AND a.entity_id = x.entity_id
                      AND a.user_id = x.changed_by AND a.basis = 'ASIL_CHANGED');
