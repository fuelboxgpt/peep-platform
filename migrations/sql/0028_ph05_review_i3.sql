-- 0028 — PH-05 contract lock (3/3): universal review rounds, findings and approval records with the I3 independence
-- rules checked in the database. Task PH-05-CONTRACT.
-- Sources: Rev 3.0 C MOD-15 (data owned: approval_record, review_item), M_data M.1 (`wp2.approval_record`,
-- `wp2.review_item`); ADR-089 §2 (REV-<WP_ID>-R<N>, FND-<NNN>, severities Blocker / Major / Minor; PASS needs 0 Blocker
-- and 0 Major), §4 Mode B ("Author != Reviewer for every review, and Author != Safety approver …, checked in the
-- database (insert-time check on the approval record) … SELF_APPROVED is refused"), §8 (sign-off judges the latest
-- round and needs an accepting verdict, owner answer Q3 a); T.2 OD-TEN-4 / RK-17 (Mode A self-approval is shown as
-- SELF_APPROVED and never counts as independent). The table `wp2.review` (one review round) is NEW.
-- The independence degree a work product needs (ISO 26262-2 confirmation measures) comes from the iso26262 standard
-- package (WT-2); this migration enforces only the rules ADR-089 states.
-- Ownership: WP2 (MOD-15). Numbered 0028; revises 0027. Compatibility: EXPAND (new tables only). Forward-only (M.9).

SET ROLE peep_owner;

-- ======================================================================= review round (RECORD)
-- subject_kind/subject_id: the reviewed entity of the revision (checked at insert, not a FK: a DRAFT subject may be
-- deleted later, the record stays). subject_fingerprint: the content reviewed (an approval on a changed subject is
-- APPROVAL_STALE, P.2 ST-6, computed by MOD-14). Rounds of one subject are numbered 1, 2, 3 … without gaps.
CREATE TABLE wp2.review (
  tenant_id           uuid NOT NULL,
  id                  uuid PRIMARY KEY,
  design_revision_id  uuid NOT NULL,
  subject_kind        text NOT NULL,
  subject_id          uuid NOT NULL,
  subject_fingerprint char(64) NOT NULL CHECK (subject_fingerprint ~ '^[0-9a-f]{64}$'),
  round               integer NOT NULL CHECK (round >= 1),
  review_ref          text CHECK (review_ref ~ '^REV-WP-[0-9]{2}-[0-9]{3,}-[A-Z0-9]+(-[A-Z0-9]+)*-R[0-9]+$'),
  author_id           uuid NOT NULL REFERENCES platform.user_account(user_id),
  reviewer_id         uuid NOT NULL REFERENCES platform.user_account(user_id),
  verdict             text NOT NULL CHECK (verdict IN ('ACCEPT','ACCEPT_WITH_OBSERVATIONS','REWORK_REQUIRED','REJECT')),
  summary             text CHECK (length(summary) BETWEEN 1 AND 4000),
  reviewed_at         timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  UNIQUE (design_revision_id, subject_id, round),
  UNIQUE (tenant_id, id),
  UNIQUE (id, design_revision_id),
  UNIQUE (tenant_id, id, design_revision_id)                  -- target of the tenant-scoped FKs (S1 rule 012)
);

-- ======================================================================= findings of a review round (RECORD)
CREATE TABLE wp2.review_item (
  tenant_id          uuid NOT NULL,
  design_revision_id uuid NOT NULL,
  review_id          uuid NOT NULL,
  finding_id         text NOT NULL CHECK (finding_id ~ '^FND-[0-9]{3,}$'),
  severity           text NOT NULL CHECK (severity IN ('Blocker','Major','Minor')),
  statement          text NOT NULL CHECK (length(statement) BETWEEN 1 AND 4000),
  required_fix       text CHECK (length(required_fix) BETWEEN 1 AND 4000),
  PRIMARY KEY (review_id, finding_id),
  UNIQUE (tenant_id, review_id, finding_id),
  FOREIGN KEY (tenant_id, review_id, design_revision_id) REFERENCES wp2.review(tenant_id, id, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id)
);

-- ======================================================================= approval / sign-off (RECORD)
-- review_id: the round the approval rests on (required in Mode B; in Mode A an approval without a review can only be
-- SELF_APPROVED or REJECTED).
CREATE TABLE wp2.approval_record (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  design_revision_id uuid NOT NULL,
  subject_kind       text NOT NULL,
  subject_id         uuid NOT NULL,
  review_id          uuid,
  approver_id        uuid NOT NULL REFERENCES platform.user_account(user_id),
  approval_role      text NOT NULL CHECK (approval_role IN ('APPROVER','SAFETY_MANAGER')),
  decision           text NOT NULL CHECK (decision IN ('APPROVED','SELF_APPROVED','REJECTED')),
  rationale          text CHECK (length(rationale) BETWEEN 1 AND 4000),
  decided_at         timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, review_id, design_revision_id) REFERENCES wp2.review(tenant_id, id, design_revision_id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  UNIQUE (tenant_id, id)
);
CREATE INDEX ix_approval_subject ON wp2.approval_record (design_revision_id, subject_id);

-- ======================================================================= integrity triggers
-- BEFORE INSERT on review: subject exists in the revision; round = previous + 1; Mode B: author != reviewer, the author
-- holds AUTHOR, the reviewer holds REVIEWER or SAFETY_MANAGER.
CREATE FUNCTION wp2.tr_review_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE last_round integer;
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
  IF platform.revision_profile(NEW.tenant_id, NEW.design_revision_id) = 'AUTOMOTIVE_ISO26262_ASPICE' THEN
    IF NEW.author_id = NEW.reviewer_id THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        'I3 independence: the author cannot review their own work product (ADR-089 §4)');
    END IF;
    IF NOT platform.has_role(NEW.tenant_id, NEW.author_id, 'AUTHOR') THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION', 'the author of a reviewed work product holds AUTHOR (Mode B)');
    END IF;
    IF NOT (platform.has_role(NEW.tenant_id, NEW.reviewer_id, 'REVIEWER')
            OR platform.has_role(NEW.tenant_id, NEW.reviewer_id, 'SAFETY_MANAGER')) THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION', 'a reviewer holds REVIEWER or SAFETY_MANAGER (Mode B)');
    END IF;
  END IF;
  RETURN NEW;
END $$;

-- Deferred to commit (the round and its findings are written in one transaction): an accepting verdict has 0 Blocker
-- and 0 Major findings (ADR-089 §2). Fires for the review row and for each finding row.
CREATE FUNCTION wp2.tr_review_verdict_consistent() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE rid uuid; v text; n integer;
BEGIN
  IF TG_TABLE_NAME = 'review' THEN rid := NEW.id; ELSE rid := NEW.review_id; END IF;
  SELECT verdict INTO v FROM wp2.review WHERE id = rid;
  SELECT count(*) INTO n FROM wp2.review_item WHERE review_id = rid AND severity IN ('Blocker','Major');
  IF v IN ('ACCEPT','ACCEPT_WITH_OBSERVATIONS') AND n > 0 THEN
    PERFORM platform.raise_code('REVIEW_VERDICT_INCONSISTENT',
      format('review %s: verdict %s with %s open Blocker/Major findings', rid, v, n));
  END IF;
  RETURN NULL;
END $$;

-- BEFORE INSERT on approval_record (ADR-089 §4, §8; OD-TEN-4 / RK-17).
CREATE FUNCTION wp2.tr_approval_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE rv record; latest integer; mode_b boolean;
BEGIN
  mode_b := platform.revision_profile(NEW.tenant_id, NEW.design_revision_id) = 'AUTOMOTIVE_ISO26262_ASPICE';
  IF NEW.review_id IS NULL THEN
    IF mode_b THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION', 'an approval rests on a review round (Mode B)');
    ELSIF NEW.decision = 'APPROVED' THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        'without a review round an approval is SELF_APPROVED or REJECTED (RK-17)');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM platform.entity e WHERE e.id = NEW.subject_id AND e.kind = NEW.subject_kind
                      AND e.tenant_id = NEW.tenant_id AND e.design_revision_id = NEW.design_revision_id) THEN
      PERFORM platform.raise_code('RESOURCE_NOT_FOUND', format('approval subject %s not found', NEW.subject_id));
    END IF;
    RETURN NEW;
  END IF;

  SELECT * INTO rv FROM wp2.review WHERE id = NEW.review_id AND tenant_id = NEW.tenant_id;
  IF rv.subject_id IS DISTINCT FROM NEW.subject_id OR rv.subject_kind IS DISTINCT FROM NEW.subject_kind THEN
    PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION', 'the review round is of another subject');
  END IF;
  SELECT max(round) INTO latest FROM wp2.review
   WHERE design_revision_id = NEW.design_revision_id AND subject_id = NEW.subject_id;
  IF rv.round <> latest THEN
    PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
      format('approval must rest on the latest review round (%s), not round %s (ADR-089 §8)', latest, rv.round));
  END IF;
  IF NEW.decision IN ('APPROVED','SELF_APPROVED') AND rv.verdict NOT IN ('ACCEPT','ACCEPT_WITH_OBSERVATIONS') THEN
    PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
      format('review round %s has verdict %s; approval needs ACCEPT or ACCEPT_WITH_OBSERVATIONS', rv.round, rv.verdict));
  END IF;
  IF mode_b THEN
    IF NEW.decision = 'SELF_APPROVED' THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION', 'SELF_APPROVED is refused in Mode B (ADR-089 §4)');
    END IF;
    IF NEW.approver_id = rv.author_id THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        'I3 independence: the author cannot approve their own work product (ADR-089 §4)');
    END IF;
    IF NOT platform.has_role(NEW.tenant_id, NEW.approver_id, NEW.approval_role) THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        format('the approver does not hold %s (Mode B)', NEW.approval_role));
    END IF;
  ELSIF NEW.decision = 'APPROVED' AND NEW.approver_id = rv.author_id THEN
    PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
      'the author approving their own work product records SELF_APPROVED (RK-17)');
  END IF;
  RETURN NEW;
END $$;

GRANT CREATE ON SCHEMA wp2 TO peep_integrity;                      -- needed only to take ownership; revoked below
ALTER FUNCTION wp2.tr_review_check() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_review_verdict_consistent() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_approval_check() OWNER TO peep_integrity;
REVOKE CREATE ON SCHEMA wp2 FROM peep_integrity;
GRANT SELECT ON wp2.review, wp2.review_item, wp2.approval_record TO peep_integrity;

CREATE TRIGGER tr_check BEFORE INSERT ON wp2.review
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_review_check();
CREATE CONSTRAINT TRIGGER tr_verdict AFTER INSERT ON wp2.review
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION wp2.tr_review_verdict_consistent();
CREATE CONSTRAINT TRIGGER tr_verdict AFTER INSERT ON wp2.review_item
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION wp2.tr_review_verdict_consistent();
CREATE TRIGGER tr_check BEFORE INSERT ON wp2.approval_record
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_approval_check();

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['wp2.review','wp2.review_item','wp2.approval_record'] LOOP
    EXECUTE format('CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr6_tenant_consistency()', t);
    EXECUTE format('CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr3_mutability(''RECORD'')', t);
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION platform.tr_audit_append_only()', t);
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
END $$;

GRANT SELECT, INSERT ON wp2.review, wp2.review_item, wp2.approval_record TO peep_wp2;

RESET ROLE;
