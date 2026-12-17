-- 0029 — PH-05 amendment A1 (ADR-092 §3), written by WP-05-001-CORE (was WT-1) in its fix round 1.
-- Sources: ADR-092 §2.1–§2.5 and §3 items 1–5; tasks/PH-05/OWNER-ANSWERS-R1.md A-01 … A-06, A-17 … A-19, A-21 … A-24
-- (owner, 2026-12-16); review tasks/WP-05-001-CORE/REV-WP-05-001-CORE-R1.md FND-001 … FND-009.
-- Every name and shape ADR-092 marks "Proposal" is implemented as drafted unless the fix round's decisions
-- (tasks/WP-05-001-CORE/DECISIONS.md, N-xx) say otherwise; those rows wait for the owner.
--
-- 1. Revision profile (A-01, A-17, A-23): the variant's profile and ASIL level copied onto every revision created from
--    now on (BEFORE INSERT, immutable). NO BACKFILL: revisions created before 0029 keep NULL = UNKNOWN. The one-time
--    explicit value an APPROVER sets on such a revision is a RECORD row of wp2.revision_profile_set (N-01: a table
--    instead of four more design_revision columns, so the frozen-revision rule of TR-4 stays untouched). Lockfile pin
--    columns for peep-lockfile/0.3 (A-21: 0.2 without a pin while UNKNOWN).
-- 2. platform.revision_profile / revision_asil_level redefined (lockfile pin for a FROZEN 0.3 revision, else the
--    revision's own values, NULL = UNKNOWN; never the variant's current value); platform.revision_mode_b applies the
--    Mode B rules to an UNKNOWN revision whose variant is or has been Mode B. The 0027/0028 triggers use it.
-- 3. Derived review authors (A-02, A-18, A-24): wp2.work_product_author, its row per recorded change, the review
--    columns author_ids / nullable author_id, the replaced review and approval checks.
-- 4. Roles (A-03, A-19, A-22): ADMINISTRATOR, platform.role_change and its rules, the record of which user accounts are
--    people (platform.user_account.account_kind), Mode B needs two or more people.
-- 5. SEooC assumptions of use (A-05): entity kind ASSUMPTION_OF_USE, wp2.assumption_of_use and its guard.
-- Fix round 2 (review REV-WP-05-001-CORE-R2; owner answers A-25 … A-32, 2026-12-17; 0029 was not yet merged, so it is
-- amended in place): ASIL lowering by an APPROVER only and the reviewed ASIL (A-25); signing roles only for people in
-- Mode B (A-26); the re-trace record and the delete guard on suspect links (A-27); new members of the own tenant only
-- (A-31); assumptions of use copied into a child that is no longer SEooC, flagged for review (A-32); the insert trigger
-- refuses a revision whose variant it cannot see (FND-021).
-- Fix round 3 (review REV-WP-05-001-CORE-R3; owner answers A-37, A-38, 2026-12-17; still not merged, amended in place):
-- every changer since the last confirmation is "the changer" of a suspect link (A-37, wp2.suspect_link_changers,
-- wp2.trace_link.copied_from_link); the writer of a trace link or assumption of use holds AUTHOR in Mode B (A-38); the
-- ASIL guard covers delete and insert of a tag row (FND-025).
-- Numbered 0029; revises 0028. Compatibility: EXPAND (nullable columns, new tables, replaced trigger functions, one
-- widened CHECK, one NOT NULL dropped). Forward-only (Rev 3.0 M.9).

SET ROLE peep_owner;

-- ======================================================================= 4a. people (A-22)
-- account_kind: PERSON, SERVICE or AI, recorded once by an install-time command (peep.identity.install); NULL = not
-- recorded = UNKNOWN, which never counts as a person (UNKNOWN is never defaulted).
-- home_tenant_id (A-31, fix round 2; N-17 PROPOSED): the tenant whose install created the account (written by the local
-- bootstrap with the account). NULL = not recorded = UNKNOWN: such an account is never "of" a tenant, so it cannot be
-- added as a new member. Recorded once.
ALTER TABLE platform.user_account
  ADD COLUMN account_kind text CONSTRAINT user_account_account_kind_check CHECK (account_kind IN ('PERSON','SERVICE','AI')),
  ADD COLUMN home_tenant_id uuid REFERENCES platform.tenant(tenant_id);

CREATE FUNCTION platform.tr_account_kind_once() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  IF OLD.account_kind IS NOT NULL AND NEW.account_kind IS DISTINCT FROM OLD.account_kind THEN
    PERFORM platform.raise_code('RECORD_IMMUTABLE',
      format('user account %s: account_kind %s is recorded once', OLD.user_id, OLD.account_kind));
  END IF;
  IF OLD.home_tenant_id IS NOT NULL AND NEW.home_tenant_id IS DISTINCT FROM OLD.home_tenant_id THEN
    PERFORM platform.raise_code('RECORD_IMMUTABLE',
      format('user account %s: home_tenant_id is recorded once', OLD.user_id));
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER tr_account_kind_once BEFORE UPDATE OF account_kind, home_tenant_id ON platform.user_account
  FOR EACH ROW EXECUTE FUNCTION platform.tr_account_kind_once();

-- The account is recorded as a person (A-22, A-26). UNKNOWN (NULL) is never a person.
CREATE FUNCTION platform.account_is_person(p_user uuid) RETURNS boolean
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform AS $$
  SELECT coalesce((SELECT account_kind = 'PERSON' FROM platform.user_account WHERE user_id = p_user), false) $$;

-- The tenant works in Mode B: one of its variants has the profile AUTOMOTIVE_ISO26262_ASPICE now (A-26, N-16 PROPOSED).
CREATE FUNCTION platform.tenant_has_mode_b(p_tenant uuid) RETURNS boolean
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform, ws AS $$
  SELECT EXISTS (SELECT 1 FROM ws.product_variant v
                  WHERE v.tenant_id = p_tenant AND v.compliance_profile = 'AUTOMOTIVE_ISO26262_ASPICE') $$;

-- Mode B signing check (A-26): a reviewer, approver, safety manager, confirmer or re-tracer is an account recorded as a
-- person.
CREATE FUNCTION platform.require_person(p_user uuid, p_what text) RETURNS void
  LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform AS $$
BEGIN
  IF NOT platform.account_is_person(p_user) THEN
    PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
      format('%s in Mode B is done only by an account recorded as a person; user %s is not (A-26)', p_what, p_user));
  END IF;
END $$;

-- ======================================================================= 4b. roles (A-03, A-19)
ALTER TABLE platform.membership DROP CONSTRAINT membership_roles_check;
ALTER TABLE platform.membership ADD CONSTRAINT membership_roles_check
  CHECK (roles <@ ARRAY['AUTHOR','REVIEWER','SAFETY_MANAGER','APPROVER','ADMINISTRATOR']::text[]);

-- One RECORD per role change. INSTALL: the first holder, granted by the install command (changed_by NULL), only while
-- the tenant has no APPROVER or ADMINISTRATOR. MEMBER: a change through PUT /memberships/{user_id}/roles.
CREATE TABLE platform.role_change (
  tenant_id   uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  id          uuid PRIMARY KEY,
  user_id     uuid NOT NULL REFERENCES platform.user_account(user_id),
  changed_by  uuid REFERENCES platform.user_account(user_id),
  basis       text NOT NULL CHECK (basis IN ('INSTALL','MEMBER')),
  old_roles   text[] NOT NULL,
  new_roles   text[] NOT NULL
    CHECK (new_roles <@ ARRAY['AUTHOR','REVIEWER','SAFETY_MANAGER','APPROVER','ADMINISTRATOR']::text[]),
  txid        bigint NOT NULL,
  changed_at  timestamptz NOT NULL DEFAULT now(),
  CHECK ((basis = 'INSTALL') = (changed_by IS NULL)),
  UNIQUE (tenant_id, id)
);
CREATE INDEX ix_role_change_user ON platform.role_change (tenant_id, user_id, txid);

CREATE FUNCTION platform.tr_role_change_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform AS $$
BEGIN
  NEW.txid := txid_current();                                      -- whatever the caller gives
  NEW.old_roles := coalesce((SELECT m.roles FROM platform.membership m
                              WHERE m.tenant_id = NEW.tenant_id AND m.user_id = NEW.user_id), '{}'::text[]);
  IF NEW.basis = 'INSTALL' THEN
    IF EXISTS (SELECT 1 FROM platform.membership m WHERE m.tenant_id = NEW.tenant_id
                  AND m.roles && ARRAY['APPROVER','ADMINISTRATOR']::text[]) THEN
      PERFORM platform.raise_code('ROLE_CHANGE_REFUSED',
        'the install grant is allowed only while the tenant has no APPROVER or ADMINISTRATOR');
    END IF;
    IF NOT ('ADMINISTRATOR' = ANY (NEW.new_roles)) THEN
      PERFORM platform.raise_code('ROLE_CHANGE_REFUSED', 'the install grant names the first ADMINISTRATOR');
    END IF;
  ELSE
    IF NEW.changed_by = NEW.user_id THEN
      PERFORM platform.raise_code('ROLE_CHANGE_REFUSED', 'a member never changes their own roles (A-03)');
    END IF;
    IF NOT (platform.has_role(NEW.tenant_id, NEW.changed_by, 'APPROVER')
            OR platform.has_role(NEW.tenant_id, NEW.changed_by, 'ADMINISTRATOR')) THEN
      PERFORM platform.raise_code('ROLE_CHANGE_REFUSED', 'changing roles needs APPROVER or ADMINISTRATOR (A-03)');
    END IF;
    -- A-31: a new member is an account of this tenant (recorded home tenant); UNKNOWN is never this tenant
    IF NOT EXISTS (SELECT 1 FROM platform.membership m WHERE m.tenant_id = NEW.tenant_id AND m.user_id = NEW.user_id)
       AND NOT EXISTS (SELECT 1 FROM platform.user_account u WHERE u.user_id = NEW.user_id
                         AND u.home_tenant_id = NEW.tenant_id) THEN
      PERFORM platform.raise_code('ROLE_CHANGE_REFUSED',
        format('user %s is not an account of this tenant; only accounts of the own tenant are added as members (A-31)',
               NEW.user_id));
    END IF;
  END IF;
  -- A-26: in Mode B the roles REVIEWER, APPROVER and SAFETY_MANAGER are held only by accounts recorded as a person
  IF NEW.new_roles && ARRAY['REVIEWER','APPROVER','SAFETY_MANAGER']::text[] AND platform.tenant_has_mode_b(NEW.tenant_id)
     AND NOT platform.account_is_person(NEW.user_id) THEN
    PERFORM platform.raise_code('ROLE_CHANGE_REFUSED',
      format('in Mode B the roles REVIEWER, APPROVER and SAFETY_MANAGER are held only by an account recorded as a '
             'person; user %s is not (A-26)', NEW.user_id));
  END IF;
  RETURN NEW;
END $$;

-- At commit: every membership insert or role change has its role_change record of this transaction, and the tenant
-- still has a member who may change roles.
CREATE FUNCTION platform.tr_membership_roles_recorded() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform AS $$
DECLARE cur text[];
BEGIN
  SELECT m.roles INTO cur FROM platform.membership m WHERE m.tenant_id = NEW.tenant_id AND m.user_id = NEW.user_id;
  IF NOT FOUND THEN RETURN NULL; END IF;
  IF NOT EXISTS (SELECT 1 FROM platform.role_change rc
                  WHERE rc.tenant_id = NEW.tenant_id AND rc.user_id = NEW.user_id AND rc.txid = txid_current()
                    AND rc.new_roles @> cur AND rc.new_roles <@ cur) THEN
    PERFORM platform.raise_code('ROLE_CHANGE_REFUSED',
      format('the roles of user %s changed without a platform.role_change record', NEW.user_id));
  END IF;
  IF NOT EXISTS (SELECT 1 FROM platform.membership m WHERE m.tenant_id = NEW.tenant_id
                    AND m.roles && ARRAY['APPROVER','ADMINISTRATOR']::text[]) THEN
    PERFORM platform.raise_code('ROLE_CHANGE_REFUSED',
      'the change would leave the tenant with no member holding APPROVER or ADMINISTRATOR');
  END IF;
  RETURN NULL;
END $$;

-- Members that are people (A-22): membership rows whose user account is recorded as PERSON.
CREATE FUNCTION platform.person_member_count(p_tenant uuid) RETURNS integer
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform AS $$
  SELECT count(*)::integer FROM platform.membership m JOIN platform.user_account u ON u.user_id = m.user_id
   WHERE m.tenant_id = p_tenant AND u.account_kind = 'PERSON' $$;

-- Mode B needs two or more people (A-19, A-22): a variant created as, or changed to, AUTOMOTIVE_ISO26262_ASPICE.
CREATE FUNCTION ws.tr_mode_b_people() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform AS $$
DECLARE n integer;
BEGIN
  IF NEW.compliance_profile = 'AUTOMOTIVE_ISO26262_ASPICE'
     AND (TG_OP = 'INSERT' OR OLD.compliance_profile IS DISTINCT FROM NEW.compliance_profile) THEN
    n := platform.person_member_count(NEW.tenant_id);
    IF n < 2 THEN
      PERFORM platform.raise_code('MODE_B_NEEDS_TWO_MEMBERS',
        format('Mode B needs two or more people: tenant %s has %s member(s) recorded as people', NEW.tenant_id, n));
    END IF;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER tr_mode_b_people BEFORE INSERT OR UPDATE OF compliance_profile ON ws.product_variant
  FOR EACH ROW EXECUTE FUNCTION ws.tr_mode_b_people();

-- ======================================================================= 1. revision profile (A-01, A-17)
ALTER TABLE wp2.design_revision
  ADD COLUMN compliance_profile text CONSTRAINT design_revision_compliance_profile_check
    CHECK (compliance_profile IN ('GENERAL_PE','AUTOMOTIVE_ISO26262_ASPICE')),
  ADD COLUMN asil_level text CONSTRAINT design_revision_asil_level_check
    CHECK (asil_level IN ('QM','ASIL_A','ASIL_B','ASIL_C','ASIL_D','SEooC')),
  ADD CONSTRAINT design_revision_asil_iff_mode_b CHECK (CASE WHEN compliance_profile IS NULL THEN asil_level IS NULL
    ELSE (compliance_profile = 'AUTOMOTIVE_ISO26262_ASPICE') = (asil_level IS NOT NULL) END);

-- The draft-creation value: the variant's values when the revision is created, whatever the caller gives (a child
-- draft takes the variant's values at its own creation, not the parent's: ADR-089 §4). Immutable afterwards.
CREATE FUNCTION wp2.tr_revision_profile() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, ws, wp2 AS $$
BEGIN
  IF TG_OP = 'INSERT' THEN
    SELECT v.compliance_profile, v.asil_level INTO NEW.compliance_profile, NEW.asil_level
      FROM ws.product_variant v WHERE v.variant_id = NEW.variant_id AND v.tenant_id = NEW.tenant_id;
    IF NOT FOUND THEN                  -- never stored as UNKNOWN without a word (review R2 FND-021); the error class is
      RAISE EXCEPTION USING ERRCODE = 'foreign_key_violation',      -- the one the composite FK would raise (S1 R-03)
        MESSAGE = format('RESOURCE_NOT_FOUND: variant %s of revision %s not found in tenant %s: the revision cannot '
                         'take its profile', NEW.variant_id, NEW.id, NEW.tenant_id);
    END IF;
    RETURN NEW;
  END IF;
  IF (NEW.compliance_profile, NEW.asil_level) IS DISTINCT FROM (OLD.compliance_profile, OLD.asil_level) THEN
    PERFORM platform.raise_code('COMPLIANCE_PROFILE_CHANGE_REFUSED',
      format('revision %s: the profile and ASIL level are taken from the variant at creation and never change', OLD.id));
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER tr_revision_profile BEFORE INSERT OR UPDATE ON wp2.design_revision
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_revision_profile();

-- The explicit value of a revision created before 0029 (A-17, A-23): one RECORD per revision, by an APPROVER, only
-- while UNKNOWN. Works on DRAFT, IN_REVIEW and FROZEN revisions (a frozen 0.1/0.2 lockfile is not rewritten).
CREATE TABLE wp2.revision_profile_set (
  tenant_id          uuid NOT NULL,
  design_revision_id uuid PRIMARY KEY,
  compliance_profile text NOT NULL CHECK (compliance_profile IN ('GENERAL_PE','AUTOMOTIVE_ISO26262_ASPICE')),
  asil_level         text CHECK (asil_level IN ('QM','ASIL_A','ASIL_B','ASIL_C','ASIL_D','SEooC')),
  set_by             uuid NOT NULL REFERENCES platform.user_account(user_id),
  set_at             timestamptz NOT NULL DEFAULT now(),
  rationale          text NOT NULL CHECK (length(rationale) BETWEEN 1 AND 4000),
  decision_ref       text CHECK (decision_ref ~ '^(ADR|DR)-[0-9]{3,}$'),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  CHECK ((compliance_profile = 'AUTOMOTIVE_ISO26262_ASPICE') = (asil_level IS NOT NULL)),
  UNIQUE (tenant_id, design_revision_id)
);

-- The variant of the revision is or has been Mode B: Mode B now, or a Mode B → Mode A change recorded its owner
-- decision reference (ADR-089 Q-4 a; ADR-092 §2.1).
CREATE FUNCTION platform.revision_variant_ever_mode_b(p_tenant uuid, p_revision uuid) RETURNS boolean
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform, ws, wp2 AS $$
  SELECT coalesce((SELECT v.compliance_profile = 'AUTOMOTIVE_ISO26262_ASPICE' OR v.profile_decision_ref IS NOT NULL
                     FROM wp2.design_revision r
                     JOIN ws.product_variant v ON v.variant_id = r.variant_id AND v.tenant_id = r.tenant_id
                    WHERE r.id = p_revision AND r.tenant_id = p_tenant), false) $$;

CREATE FUNCTION wp2.tr_revision_profile_set_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE known text;
BEGIN
  SELECT compliance_profile INTO known FROM wp2.design_revision
   WHERE id = NEW.design_revision_id AND tenant_id = NEW.tenant_id;
  IF known IS NOT NULL THEN
    PERFORM platform.raise_code('COMPLIANCE_PROFILE_CHANGE_REFUSED',
      format('revision %s has the profile %s from its creation; it is not UNKNOWN', NEW.design_revision_id, known));
  END IF;
  IF EXISTS (SELECT 1 FROM wp2.revision_profile_set s WHERE s.design_revision_id = NEW.design_revision_id) THEN
    PERFORM platform.raise_code('COMPLIANCE_PROFILE_CHANGE_REFUSED',
      format('the profile of revision %s was already set; it is set only once', NEW.design_revision_id));
  END IF;
  IF NOT platform.has_role(NEW.tenant_id, NEW.set_by, 'APPROVER') THEN
    PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION', 'the profile of an UNKNOWN revision is set by an APPROVER (A-17)');
  END IF;
  IF NEW.compliance_profile = 'AUTOMOTIVE_ISO26262_ASPICE'
     OR platform.revision_variant_ever_mode_b(NEW.tenant_id, NEW.design_revision_id) THEN
    PERFORM platform.require_person(NEW.set_by, 'setting a revision''s profile');                     -- A-26
  END IF;
  IF NEW.compliance_profile = 'GENERAL_PE' AND NEW.decision_ref IS NULL
     AND platform.revision_variant_ever_mode_b(NEW.tenant_id, NEW.design_revision_id) THEN
    PERFORM platform.raise_code('COMPLIANCE_PROFILE_CHANGE_REFUSED',
      'GENERAL_PE on a revision of a variant that is or has been Mode B needs decision_ref, an owner decision record (A-23)');
  END IF;
  RETURN NEW;
END $$;

-- Lockfile pin (peep-lockfile/0.3): present exactly in 0.3; the ASIL level exactly in Mode B (ADR-092 §2.1).
ALTER TABLE wp2.lockfile
  ADD COLUMN compliance_profile text CONSTRAINT lockfile_compliance_profile_check
    CHECK (compliance_profile IN ('GENERAL_PE','AUTOMOTIVE_ISO26262_ASPICE')),
  ADD COLUMN asil_level text CONSTRAINT lockfile_asil_level_check
    CHECK (asil_level IN ('QM','ASIL_A','ASIL_B','ASIL_C','ASIL_D','SEooC')),
  ADD CONSTRAINT lockfile_pin_iff_v03 CHECK ((lockfile_schema = 'peep-lockfile/0.3') = (compliance_profile IS NOT NULL)),
  ADD CONSTRAINT lockfile_asil_iff_mode_b CHECK (CASE WHEN compliance_profile IS NULL THEN asil_level IS NULL
    ELSE (compliance_profile = 'AUTOMOTIVE_ISO26262_ASPICE') = (asil_level IS NOT NULL) END);

-- ======================================================================= 2. the profile in force (gate input)
-- (profile, ASIL level, basis) of a revision: the 0.3 lockfile pin of a FROZEN/SUPERSEDED revision; otherwise the
-- draft-creation value; otherwise the APPROVER's explicit value; otherwise UNKNOWN (NULL, NULL, 'UNKNOWN').
-- No row when the revision does not exist in the tenant. Never the variant's current value.
CREATE FUNCTION platform.revision_profile_of(p_tenant uuid, p_revision uuid)
  RETURNS TABLE (compliance_profile text, asil_level text, basis text)
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
  SELECT CASE WHEN pin THEN l.compliance_profile WHEN r.compliance_profile IS NOT NULL THEN r.compliance_profile
              ELSE s.compliance_profile END,
         CASE WHEN pin THEN l.asil_level WHEN r.compliance_profile IS NOT NULL THEN r.asil_level ELSE s.asil_level END,
         CASE WHEN pin THEN 'LOCKFILE_PIN' WHEN r.compliance_profile IS NOT NULL THEN 'DRAFT_CREATION'
              WHEN s.design_revision_id IS NOT NULL THEN 'SET_EXPLICITLY' ELSE 'UNKNOWN' END
    FROM wp2.design_revision r
    LEFT JOIN wp2.lockfile l ON l.design_revision_id = r.id AND l.tenant_id = r.tenant_id
    LEFT JOIN wp2.revision_profile_set s ON s.design_revision_id = r.id AND s.tenant_id = r.tenant_id
    CROSS JOIN LATERAL (SELECT r.state IN ('FROZEN','SUPERSEDED') AND l.compliance_profile IS NOT NULL AS pin) p
   WHERE r.id = p_revision AND r.tenant_id = p_tenant $$;

RESET ROLE;                     -- replaced as the migration runner: the function keeps its owner peep_integrity
CREATE OR REPLACE FUNCTION platform.revision_profile(p_tenant uuid, p_revision uuid) RETURNS text
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
  SELECT compliance_profile FROM platform.revision_profile_of(p_tenant, p_revision) $$;
SET ROLE peep_owner;

CREATE FUNCTION platform.revision_asil_level(p_tenant uuid, p_revision uuid) RETURNS text
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
  SELECT asil_level FROM platform.revision_profile_of(p_tenant, p_revision) $$;

-- Mode B rules apply: the profile in force is Mode B, or it is UNKNOWN and the variant is or has been Mode B
-- (UNKNOWN never relaxes a Mode B rule; ADR-092 §2.1).
CREATE FUNCTION platform.revision_mode_b(p_tenant uuid, p_revision uuid) RETURNS boolean
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
  SELECT CASE WHEN p IS NOT NULL THEN p = 'AUTOMOTIVE_ISO26262_ASPICE'
              ELSE platform.revision_variant_ever_mode_b(p_tenant, p_revision) END
    FROM (SELECT platform.revision_profile(p_tenant, p_revision) AS p) x $$;

-- A-37 (review R3 FND-022): "the changer" of a suspect link is everyone who changed its source since the link was last
-- confirmed (or, never confirmed, created): every change record of the source item in the link's revision from then
-- on, and the change the link is suspect for. A link copied into a child draft and not confirmed there also carries the
-- changers of the parent's link it was copied from (copied_from_link). None of them confirms or re-traces it.
CREATE FUNCTION wp2.suspect_link_changers(p_link uuid) RETURNS uuid[]
  LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE l record; since timestamptz; confirmed boolean; changers uuid[] := '{}'; hops integer := 0;
BEGIN
  LOOP
    SELECT * INTO l FROM wp2.trace_link WHERE id = p_link;
    EXIT WHEN NOT FOUND OR hops > 100;
    SELECT max(confirmed_at) INTO since FROM wp2.trace_link_confirmation WHERE trace_link_id = l.id;
    confirmed := since IS NOT NULL;
    since := coalesce(since, l.created_at);
    changers := changers || ARRAY(SELECT c.changed_by FROM wp2.trace_item_change c
                                   WHERE c.design_revision_id = l.design_revision_id AND c.item_id = l.source_id
                                     AND c.changed_at >= since)
                         || ARRAY(SELECT c.changed_by FROM wp2.trace_item_change c WHERE c.id = l.suspect_change_id);
    EXIT WHEN confirmed OR l.copied_from_link IS NULL;
    p_link := l.copied_from_link;
    hops := hops + 1;
  END LOOP;
  RETURN ARRAY(SELECT DISTINCT u FROM unnest(changers) u ORDER BY u);
END $$;

-- 0027: a suspect link in Mode B is confirmed by an independent REVIEWER or SAFETY_MANAGER (it now reads
-- platform.revision_mode_b, and "the changer" is every changer since the last confirmation, A-37).
RESET ROLE;                     -- replaced as the migration runner: the function keeps its owner peep_integrity
CREATE OR REPLACE FUNCTION wp2.tr_confirmation_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE l record;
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
  IF platform.revision_mode_b(NEW.tenant_id, NEW.design_revision_id) THEN
    IF NEW.confirmed_by = ANY (wp2.suspect_link_changers(l.id)) THEN                                  -- A-37
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        'I3 independence: a user who changed the source since the link was last confirmed cannot confirm its suspect '
        'link (ADR-089 §4; A-37)');
    END IF;
    IF NOT (platform.has_role(NEW.tenant_id, NEW.confirmed_by, 'REVIEWER')
            OR platform.has_role(NEW.tenant_id, NEW.confirmed_by, 'SAFETY_MANAGER')) THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        'a suspect link is confirmed by a REVIEWER or SAFETY_MANAGER (Mode B)');
    END IF;
    PERFORM platform.require_person(NEW.confirmed_by, 'confirming a suspect link');                    -- A-26
  END IF;
  RETURN NEW;
END $$;
SET ROLE peep_owner;

-- Re-trace of a suspect link (A-27, fix round 2; replaces the service-only rule of N-07): one RECORD per suspect link
-- removed in Mode B, written in the transaction that deletes the link (txid set by the trigger). The delete guard on
-- wp2.trace_link below refuses every delete of a suspect link in Mode B — direct, or by the cascade of deleting an end
-- entity of any kind — that has no such record of its own transaction.
CREATE TABLE wp2.trace_link_retrace (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  design_revision_id uuid NOT NULL,
  trace_link_id      uuid NOT NULL,                      -- no FK: the link is deleted, the record stays
  change_id          uuid NOT NULL,
  retraced_by        uuid NOT NULL REFERENCES platform.user_account(user_id),
  txid               bigint NOT NULL,
  retraced_at        timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, change_id) REFERENCES wp2.trace_item_change(tenant_id, id),
  UNIQUE (tenant_id, id)
);
CREATE INDEX ix_trace_link_retrace_link ON wp2.trace_link_retrace (trace_link_id, txid);

CREATE FUNCTION wp2.tr_retrace_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE l record;
BEGIN
  NEW.txid := txid_current();                                      -- whatever the caller gives
  SELECT * INTO l FROM wp2.trace_link
   WHERE id = NEW.trace_link_id AND tenant_id = NEW.tenant_id AND design_revision_id = NEW.design_revision_id;
  IF NOT FOUND THEN
    PERFORM platform.raise_code('RESOURCE_NOT_FOUND', format('trace link %s not found', NEW.trace_link_id));
  END IF;
  IF NOT l.is_suspect OR l.suspect_change_id IS DISTINCT FROM NEW.change_id THEN
    PERFORM platform.raise_code('TRACE_LINK_NOT_SUSPECT',
      format('trace link %s is not suspect for change %s', NEW.trace_link_id, NEW.change_id));
  END IF;
  IF platform.revision_mode_b(NEW.tenant_id, NEW.design_revision_id) THEN
    IF NEW.retraced_by = ANY (wp2.suspect_link_changers(l.id)) THEN                                   -- A-37
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        'I3 independence: a user who changed the source since the link was last confirmed cannot re-trace its suspect '
        'link (ADR-089 §4; A-27, A-37)');
    END IF;
    IF NOT (platform.has_role(NEW.tenant_id, NEW.retraced_by, 'REVIEWER')
            OR platform.has_role(NEW.tenant_id, NEW.retraced_by, 'SAFETY_MANAGER')) THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        'a suspect link is re-traced by a REVIEWER or SAFETY_MANAGER (Mode B; A-27)');
    END IF;
    IF NOT platform.has_role(NEW.tenant_id, NEW.retraced_by, 'AUTHOR') THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION', 'a Mode B delete needs the AUTHOR role (A-30)');
    END IF;
    PERFORM platform.require_person(NEW.retraced_by, 're-tracing a suspect link');                    -- A-26
  END IF;
  RETURN NEW;
END $$;

CREATE FUNCTION wp2.tr_trace_link_retrace_guard() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
BEGIN
  IF OLD.is_suspect AND platform.revision_mode_b(OLD.tenant_id, OLD.design_revision_id)
     AND NOT EXISTS (SELECT 1 FROM wp2.trace_link_retrace x
                      WHERE x.trace_link_id = OLD.id AND x.change_id = OLD.suspect_change_id
                        AND x.txid = txid_current()) THEN
    PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
      format('trace link %s is suspect: in Mode B it is removed (also by deleting one of its ends) only with a '
             're-trace record of an independent REVIEWER or SAFETY_MANAGER; re-trace it first through '
             'DELETE /revisions/{revision_id}/trace-links/{link_id} (ADR-089 §4; A-27)', OLD.id));
  END IF;
  RETURN OLD;
END $$;

-- ======================================================================= ASIL of a work product (A-25, A-30)
-- One RECORD per change of a tag's ASIL, written in the transaction that changes it (txid and old_asil set by the
-- trigger): names who changed it. Mode B: the writer holds AUTHOR (A-30); lowering a known ASIL (to a lower level, or
-- removing it) needs APPROVER (A-25). The tag guard below refuses a Mode B ASIL update without its record.
CREATE TABLE wp2.work_product_tag_change (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  design_revision_id uuid NOT NULL,
  entity_id          uuid NOT NULL,
  entity_kind        text NOT NULL CHECK (entity_kind ~ '^[A-Z][A-Z0-9_]{0,62}$'),
  old_asil           text CHECK (old_asil IN ('QM','ASIL_A','ASIL_B','ASIL_C','ASIL_D')),
  new_asil           text CHECK (new_asil IN ('QM','ASIL_A','ASIL_B','ASIL_C','ASIL_D')),
  changed_by         uuid NOT NULL REFERENCES platform.user_account(user_id),
  txid               bigint NOT NULL,
  changed_at         timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  UNIQUE (tenant_id, id)
);
CREATE INDEX ix_work_product_tag_change_entity ON wp2.work_product_tag_change (design_revision_id, entity_id, txid);

CREATE FUNCTION platform.asil_rank(p_asil text) RETURNS integer
  LANGUAGE sql IMMUTABLE SET search_path = pg_catalog AS $$
  SELECT CASE p_asil WHEN 'QM' THEN 0 WHEN 'ASIL_A' THEN 1 WHEN 'ASIL_B' THEN 2 WHEN 'ASIL_C' THEN 3
                     WHEN 'ASIL_D' THEN 4 END $$;

CREATE FUNCTION wp2.tr_tag_change_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
BEGIN
  NEW.txid := txid_current();                                      -- whatever the caller gives
  NEW.old_asil := (SELECT t.asil FROM wp2.work_product_tag t
                    WHERE t.design_revision_id = NEW.design_revision_id AND t.entity_id = NEW.entity_id);
  IF platform.revision_mode_b(NEW.tenant_id, NEW.design_revision_id) THEN
    IF NOT platform.has_role(NEW.tenant_id, NEW.changed_by, 'AUTHOR') THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION', 'a Mode B tag write needs the AUTHOR role (A-30)');
    END IF;
    IF NEW.old_asil IS NOT NULL
       AND (NEW.new_asil IS NULL OR platform.asil_rank(NEW.new_asil) < platform.asil_rank(NEW.old_asil))
       AND NOT platform.has_role(NEW.tenant_id, NEW.changed_by, 'APPROVER') THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        format('only an APPROVER lowers the ASIL of a work product (%s to %s; A-25)', NEW.old_asil,
               coalesce(NEW.new_asil, 'none')));
    END IF;
  END IF;
  RETURN NEW;
END $$;

-- Review R3 FND-025: the guard covers the tag row's delete and insert too, so deleting a tag and inserting it again is
-- no way around the record. A delete of a tag with an ASIL while its entity exists is a removal of the ASIL (a
-- lowering, A-25) and needs its record (new_asil NULL); a delete by the cascade of deleting the entity does not (the
-- entity row is gone by then). An insert for an entity whose tag has a change record already needs a record too (the
-- first tag of an entity and the child-draft copy have none).
CREATE FUNCTION wp2.tr_tag_asil_guard() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    IF OLD.asil IS NOT NULL AND platform.revision_mode_b(OLD.tenant_id, OLD.design_revision_id)
       AND EXISTS (SELECT 1 FROM platform.entity e WHERE e.id = OLD.entity_id AND e.tenant_id = OLD.tenant_id)
       AND NOT EXISTS (SELECT 1 FROM wp2.work_product_tag_change x
                        WHERE x.design_revision_id = OLD.design_revision_id AND x.entity_id = OLD.entity_id
                          AND x.txid = txid_current() AND x.new_asil IS NULL) THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        format('the ASIL of %s is removed in Mode B only with its wp2.work_product_tag_change record (A-25; R3 FND-025)',
               OLD.entity_id));
    END IF;
    RETURN OLD;
  END IF;
  IF TG_OP = 'INSERT' THEN
    IF platform.revision_mode_b(NEW.tenant_id, NEW.design_revision_id)
       AND NOT EXISTS (SELECT 1 FROM wp2.work_product_tag t                    -- an upsert of an existing tag: UPDATE
                        WHERE t.design_revision_id = NEW.design_revision_id AND t.entity_id = NEW.entity_id)
       AND EXISTS (SELECT 1 FROM wp2.work_product_tag_change x
                    WHERE x.design_revision_id = NEW.design_revision_id AND x.entity_id = NEW.entity_id
                      AND x.txid <> txid_current())
       AND NOT EXISTS (SELECT 1 FROM wp2.work_product_tag_change x
                        WHERE x.design_revision_id = NEW.design_revision_id AND x.entity_id = NEW.entity_id
                          AND x.txid = txid_current() AND x.new_asil IS NOT DISTINCT FROM NEW.asil) THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        format('the tag of %s had an ASIL recorded; in Mode B it is written again only with its '
               'wp2.work_product_tag_change record (A-25; R3 FND-025)', NEW.entity_id));
    END IF;
    RETURN NEW;
  END IF;
  IF NEW.asil IS DISTINCT FROM OLD.asil AND platform.revision_mode_b(NEW.tenant_id, NEW.design_revision_id)
     AND NOT EXISTS (SELECT 1 FROM wp2.work_product_tag_change x
                      WHERE x.design_revision_id = NEW.design_revision_id AND x.entity_id = NEW.entity_id
                        AND x.txid = txid_current() AND x.new_asil IS NOT DISTINCT FROM NEW.asil) THEN
    PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
      format('the ASIL of %s changes in Mode B only with its wp2.work_product_tag_change record (A-25)', NEW.entity_id));
  END IF;
  RETURN NEW;
END $$;

-- ======================================================================= 3. derived authors (A-02, A-18, A-24)
-- Who created, changed or (in a child draft) inherited an item of a revision. RECORD; item columns are not a foreign
-- key (the record of a deleted DRAFT item stays, as for wp2.trace_item_change).
CREATE TABLE wp2.work_product_author (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  design_revision_id uuid NOT NULL,
  entity_kind        text NOT NULL CHECK (entity_kind ~ '^[A-Z][A-Z0-9_]{0,62}$'),
  entity_id          uuid NOT NULL,
  user_id            uuid NOT NULL REFERENCES platform.user_account(user_id),
  basis              text NOT NULL CHECK (basis IN ('CREATED','CHANGED','INHERITED')),
  recorded_at        timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  UNIQUE (tenant_id, id)
);
CREATE INDEX ix_work_product_author_entity ON wp2.work_product_author (design_revision_id, entity_id);

-- A copied change record (child draft, N-03): the parent's change of the same item, re-recorded so a link suspect in
-- the parent stays suspect in the copy with the same changer. It names no new author (the copy writes INHERITED).
ALTER TABLE wp2.trace_item_change
  ADD COLUMN copied_from uuid,
  ADD CONSTRAINT trace_item_change_copied_from_fkey FOREIGN KEY (tenant_id, copied_from)
    REFERENCES wp2.trace_item_change(tenant_id, id);

-- A copied link (child draft, N-03) names the parent's link it repeats: its changers carry over (A-37), and its writer
-- is the parent link's (A-38 below).
ALTER TABLE wp2.trace_link ADD COLUMN copied_from_link uuid;

-- A-30, A-38: a link is content; in Mode B its writer (created_by) holds AUTHOR. A child-draft copy repeats a link of
-- the parent revision (same type, writer and time) and is not a new write.
CREATE FUNCTION wp2.tr_trace_link_writer_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE src record; parent uuid;
BEGIN
  IF NEW.copied_from_link IS NOT NULL THEN
    SELECT * INTO src FROM wp2.trace_link WHERE id = NEW.copied_from_link AND tenant_id = NEW.tenant_id;
    SELECT parent_revision_id INTO parent FROM wp2.design_revision WHERE id = NEW.design_revision_id;
    IF src.id IS NULL OR src.design_revision_id IS DISTINCT FROM parent OR src.link_type <> NEW.link_type
       OR src.created_by <> NEW.created_by OR src.created_at <> NEW.created_at THEN
      PERFORM platform.raise_code('TRACE_LINK_IMMUTABLE',
        'a copied trace link repeats a link of the parent revision (same type, writer and time)');
    END IF;
  ELSIF platform.revision_mode_b(NEW.tenant_id, NEW.design_revision_id)
        AND NOT platform.has_role(NEW.tenant_id, NEW.created_by, 'AUTHOR') THEN
    PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION', 'a Mode B trace link write needs the AUTHOR role (A-30, A-38)');
  END IF;
  RETURN NEW;
END $$;

CREATE FUNCTION wp2.tr_item_change_copy_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE src record; parent uuid;
BEGIN
  IF NEW.copied_from IS NULL THEN RETURN NEW; END IF;
  SELECT * INTO src FROM wp2.trace_item_change WHERE id = NEW.copied_from AND tenant_id = NEW.tenant_id;
  SELECT parent_revision_id INTO parent FROM wp2.design_revision WHERE id = NEW.design_revision_id;
  IF src.id IS NULL OR src.design_revision_id IS DISTINCT FROM parent OR src.changed_by <> NEW.changed_by
     OR src.new_fingerprint <> NEW.new_fingerprint OR src.item_kind <> NEW.item_kind OR src.changed_at <> NEW.changed_at THEN
    PERFORM platform.raise_code('RECORD_IMMUTABLE',
      'a copied change record repeats a change of the parent revision (same changer, kind, fingerprint and time)');
  END IF;
  RETURN NEW;
END $$;

-- Mode B content writes need the AUTHOR role (A-24): checked on every CREATED or CHANGED author row.
CREATE FUNCTION wp2.tr_author_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
BEGIN
  IF NEW.basis IN ('CREATED','CHANGED') AND platform.revision_mode_b(NEW.tenant_id, NEW.design_revision_id)
     AND NOT platform.has_role(NEW.tenant_id, NEW.user_id, 'AUTHOR') THEN
    PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
      'a Mode B content write needs the AUTHOR role (OWNER-ANSWERS-R1 A-24)');
  END IF;
  IF NEW.basis = 'CREATED' AND NOT EXISTS (SELECT 1 FROM platform.entity e WHERE e.id = NEW.entity_id
        AND e.kind = NEW.entity_kind AND e.design_revision_id = NEW.design_revision_id AND e.tenant_id = NEW.tenant_id) THEN
    PERFORM platform.raise_code('RESOURCE_NOT_FOUND',
      format('%s %s is not an entity of revision %s', NEW.entity_kind, NEW.entity_id, NEW.design_revision_id));
  END IF;
  RETURN NEW;
END $$;

-- Every recorded change names its changer as an author (CHANGED), without a second producer call.
CREATE FUNCTION wp2.tr_change_author() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
BEGIN
  IF NEW.copied_from IS NULL THEN
    INSERT INTO wp2.work_product_author (tenant_id, id, design_revision_id, entity_kind, entity_id, user_id, basis)
    VALUES (NEW.tenant_id, gen_random_uuid(), NEW.design_revision_id, NEW.item_kind, NEW.item_id, NEW.changed_by,
            'CHANGED');
  END IF;
  RETURN NULL;
END $$;

ALTER TABLE wp2.review
  ALTER COLUMN author_id DROP NOT NULL,
  ADD COLUMN subject_asil text CHECK (subject_asil IN ('QM','ASIL_A','ASIL_B','ASIL_C','ASIL_D')),
  ADD COLUMN author_ids uuid[],
  ADD CONSTRAINT review_author_basis_check CHECK ((author_id IS NULL) = (author_ids IS NOT NULL));

-- 0028 rule replaced: the authors are derived (author_ids from wp2.work_product_author, whatever the insert gives;
-- author_id NULL). Mode B: no recorded author → REVIEW_AUTHOR_UNKNOWN; the reviewer among them →
-- REVIEW_INDEPENDENCE_VIOLATION; the reviewer holds REVIEWER or SAFETY_MANAGER. The 0028 check "the author holds
-- AUTHOR" is dropped: A-24 refuses Mode B content writes without AUTHOR instead (ADR-092 §2.2, Proposal).
RESET ROLE;                     -- replaced as the migration runner: the function keeps its owner peep_integrity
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
    IF cardinality(authors) = 0 THEN
      PERFORM platform.raise_code('REVIEW_AUTHOR_UNKNOWN',
        format('no author is recorded for %s %s; it cannot be reviewed in Mode B', NEW.subject_kind, NEW.subject_id));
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

-- 0028 rule replaced: the approver is checked against the round's authors (author_ids, or the declared author of a
-- round stored before 0029) and the subject's current derived authors.
RESET ROLE;                     -- replaced as the migration runner: the function keeps its owner peep_integrity
CREATE OR REPLACE FUNCTION wp2.tr_approval_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE rv record; latest integer; mode_b boolean; authors uuid[];
BEGIN
  mode_b := platform.revision_mode_b(NEW.tenant_id, NEW.design_revision_id);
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
  SELECT coalesce(rv.author_ids, ARRAY[rv.author_id]) || coalesce(array_agg(a.user_id), '{}'::uuid[]) INTO authors
    FROM wp2.work_product_author a
   WHERE a.tenant_id = NEW.tenant_id AND a.design_revision_id = NEW.design_revision_id AND a.entity_id = NEW.subject_id;
  IF mode_b THEN
    IF NEW.decision = 'SELF_APPROVED' THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION', 'SELF_APPROVED is refused in Mode B (ADR-089 §4)');
    END IF;
    IF NEW.approver_id = ANY (authors) THEN
      PERFORM platform.raise_code('REVIEW_INDEPENDENCE_VIOLATION',
        format('I3 independence: user %s created or changed %s and cannot approve it (ADR-089 §4)',
               NEW.approver_id, NEW.subject_id));
    END IF;
    IF NOT platform.has_role(NEW.tenant_id, NEW.approver_id, NEW.approval_role) THEN
      PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
        format('the approver does not hold %s (Mode B)', NEW.approval_role));
    END IF;
    PERFORM platform.require_person(NEW.approver_id, 'signing off');                                     -- A-26
  ELSIF NEW.decision = 'APPROVED' AND NEW.approver_id = ANY (authors) THEN
    PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION',
      'an author approving their own work product records SELF_APPROVED (RK-17)');
  END IF;
  RETURN NEW;
END $$;
SET ROLE peep_owner;

-- ======================================================================= 5. SEooC assumptions of use (A-05)
CREATE TABLE wp2.assumption_of_use (
  tenant_id          uuid NOT NULL,
  id                 uuid PRIMARY KEY,
  kind               text NOT NULL DEFAULT 'ASSUMPTION_OF_USE' CHECK (kind = 'ASSUMPTION_OF_USE'),
  design_revision_id uuid NOT NULL,
  key                text NOT NULL CHECK (key ~ '^AOU-[A-Z0-9][A-Z0-9_.-]{0,62}$'),
  requirement_id     uuid NOT NULL,
  requirement_kind   text NOT NULL DEFAULT 'REQUIREMENT_REVISION' CHECK (requirement_kind = 'REQUIREMENT_REVISION'),
  statement          text NOT NULL CHECK (length(statement) BETWEEN 1 AND 4000),
  created_by         uuid NOT NULL REFERENCES platform.user_account(user_id),
  created_at         timestamptz NOT NULL DEFAULT now(),
  -- A-32: copied into a child draft of a revision that is no longer a SEooC; kept as a record and flagged for review
  flagged_for_review boolean NOT NULL DEFAULT false,
  UNIQUE (design_revision_id, key),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, design_revision_id) REFERENCES wp2.design_revision(tenant_id, id),
  FOREIGN KEY (tenant_id, id, kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id),
  -- "each traced to the requirement it supports" (ADR-089 §4); deleting the requirement deletes its assumptions
  FOREIGN KEY (tenant_id, requirement_id, requirement_kind, design_revision_id)
      REFERENCES platform.entity(tenant_id, id, kind, design_revision_id) ON DELETE CASCADE
);
CREATE INDEX ix_assumption_of_use_requirement ON wp2.assumption_of_use (design_revision_id, requirement_id);
INSERT INTO platform.entity_kind VALUES ('ASSUMPTION_OF_USE', 'WP2', true, 'CONTENT', 'wp2.assumption_of_use');

CREATE FUNCTION wp2.tr_assumption_of_use_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform, wp2 AS $$
DECLARE parent uuid;
BEGIN
  SELECT parent_revision_id INTO parent FROM wp2.design_revision WHERE id = NEW.design_revision_id;
  IF platform.revision_asil_level(NEW.tenant_id, NEW.design_revision_id) IS DISTINCT FROM 'SEooC' THEN
    -- A-32: the child-draft copy of a parent's assumption of use (same key and statement), flagged for review, is the
    -- one insert allowed outside a SEooC revision; it is never changed there
    IF NOT (TG_OP = 'INSERT' AND NEW.flagged_for_review AND EXISTS (
              SELECT 1 FROM wp2.assumption_of_use p WHERE p.design_revision_id = parent AND p.tenant_id = NEW.tenant_id
                 AND p.key = NEW.key AND p.statement = NEW.statement)) THEN
      PERFORM platform.raise_code('SEOOC_ASSUMPTION_REFUSED',
        format('revision %s is not developed as a SEooC (its ASIL level is not SEooC)', NEW.design_revision_id));
    END IF;
  END IF;
  IF TG_OP = 'UPDATE' AND NEW.flagged_for_review IS DISTINCT FROM OLD.flagged_for_review THEN
    PERFORM platform.raise_code('RECORD_IMMUTABLE', 'flagged_for_review of an assumption of use never changes');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM platform.entity e WHERE e.id = NEW.requirement_id AND e.kind = 'REQUIREMENT_REVISION'
                    AND e.design_revision_id = NEW.design_revision_id AND e.tenant_id = NEW.tenant_id) THEN
    PERFORM platform.raise_code('SEOOC_ASSUMPTION_REFUSED',
      format('%s is not a requirement of revision %s', NEW.requirement_id, NEW.design_revision_id));
  END IF;
  IF TG_OP = 'UPDATE' AND (NEW.created_by, NEW.created_at) IS DISTINCT FROM (OLD.created_by, OLD.created_at) THEN
    PERFORM platform.raise_code('RECORD_IMMUTABLE', 'created_by and created_at of an assumption of use never change');
  END IF;
  -- A-30, A-38: the writer of a new assumption holds AUTHOR in Mode B; a child-draft copy (the parent's assumption with
  -- the same key, statement and writer) is not a new write
  IF TG_OP = 'INSERT' AND platform.revision_mode_b(NEW.tenant_id, NEW.design_revision_id)
     AND NOT platform.has_role(NEW.tenant_id, NEW.created_by, 'AUTHOR')
     AND NOT EXISTS (SELECT 1 FROM wp2.assumption_of_use p WHERE p.design_revision_id = parent
                        AND p.tenant_id = NEW.tenant_id AND p.key = NEW.key AND p.statement = NEW.statement
                        AND p.created_by = NEW.created_by) THEN
    PERFORM platform.raise_code('APPROVAL_POLICY_VIOLATION', 'a Mode B assumption-of-use write needs the AUTHOR role (A-30, A-38)');
  END IF;
  RETURN NEW;
END $$;

-- ======================================================================= ownership, grants, triggers
GRANT CREATE ON SCHEMA platform, wp2, ws TO peep_integrity;        -- needed only to take ownership; revoked below
ALTER FUNCTION platform.tr_role_change_check() OWNER TO peep_integrity;
ALTER FUNCTION platform.tr_membership_roles_recorded() OWNER TO peep_integrity;
ALTER FUNCTION platform.person_member_count(uuid) OWNER TO peep_integrity;
ALTER FUNCTION ws.tr_mode_b_people() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_revision_profile() OWNER TO peep_integrity;
ALTER FUNCTION platform.revision_variant_ever_mode_b(uuid, uuid) OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_revision_profile_set_check() OWNER TO peep_integrity;
ALTER FUNCTION platform.revision_profile_of(uuid, uuid) OWNER TO peep_integrity;
ALTER FUNCTION platform.revision_asil_level(uuid, uuid) OWNER TO peep_integrity;
ALTER FUNCTION platform.revision_mode_b(uuid, uuid) OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_item_change_copy_check() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_author_check() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_change_author() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_assumption_of_use_check() OWNER TO peep_integrity;
ALTER FUNCTION platform.account_is_person(uuid) OWNER TO peep_integrity;
ALTER FUNCTION platform.tenant_has_mode_b(uuid) OWNER TO peep_integrity;
ALTER FUNCTION platform.require_person(uuid, text) OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_retrace_check() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_trace_link_retrace_guard() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_tag_change_check() OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_tag_asil_guard() OWNER TO peep_integrity;
ALTER FUNCTION wp2.suspect_link_changers(uuid) OWNER TO peep_integrity;
ALTER FUNCTION wp2.tr_trace_link_writer_check() OWNER TO peep_integrity;
REVOKE CREATE ON SCHEMA platform, wp2, ws FROM peep_integrity;

GRANT SELECT ON platform.user_account, platform.role_change, wp2.lockfile, wp2.revision_profile_set,
  wp2.work_product_author, wp2.assumption_of_use, wp2.trace_link_retrace, wp2.work_product_tag,
  wp2.work_product_tag_change TO peep_integrity;
GRANT INSERT ON wp2.work_product_author TO peep_integrity;
GRANT EXECUTE ON FUNCTION wp2.suspect_link_changers(uuid) TO peep_wp2, peep_integrity;

GRANT EXECUTE ON FUNCTION platform.person_member_count(uuid), platform.revision_variant_ever_mode_b(uuid, uuid),
  platform.revision_profile_of(uuid, uuid), platform.revision_asil_level(uuid, uuid), platform.revision_mode_b(uuid, uuid),
  platform.account_is_person(uuid), platform.tenant_has_mode_b(uuid), platform.require_person(uuid, text),
  platform.asil_rank(text)
  TO peep_wp2, peep_ws, peep_identity, peep_integrity;

CREATE TRIGGER tr_check BEFORE INSERT ON platform.role_change
  FOR EACH ROW EXECUTE FUNCTION platform.tr_role_change_check();
CREATE TRIGGER tr_append_only BEFORE UPDATE OR DELETE ON platform.role_change
  FOR EACH ROW EXECUTE FUNCTION platform.tr_audit_append_only();
CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON platform.role_change
  FOR EACH STATEMENT EXECUTE FUNCTION platform.tr_audit_append_only();
CREATE CONSTRAINT TRIGGER tr_roles_recorded AFTER INSERT OR UPDATE OF roles ON platform.membership
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION platform.tr_membership_roles_recorded();

CREATE TRIGGER tr_check BEFORE INSERT ON wp2.revision_profile_set
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_revision_profile_set_check();

CREATE TRIGGER tr_check BEFORE INSERT ON wp2.trace_link_retrace
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_retrace_check();
CREATE TRIGGER tr_retrace_guard BEFORE DELETE ON wp2.trace_link
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_trace_link_retrace_guard();
CREATE TRIGGER tr_check BEFORE INSERT ON wp2.work_product_tag_change
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_tag_change_check();
CREATE TRIGGER tr_asil_guard BEFORE INSERT OR UPDATE OR DELETE ON wp2.work_product_tag
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_tag_asil_guard();
CREATE TRIGGER tr_writer_check BEFORE INSERT ON wp2.trace_link
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_trace_link_writer_check();

CREATE TRIGGER tr_copy_check BEFORE INSERT ON wp2.trace_item_change
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_item_change_copy_check();
CREATE TRIGGER tr_change_author AFTER INSERT ON wp2.trace_item_change
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_change_author();
CREATE TRIGGER tr_check BEFORE INSERT ON wp2.work_product_author
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_author_check();

CREATE TRIGGER tr_check BEFORE INSERT OR UPDATE ON wp2.assumption_of_use
  FOR EACH ROW EXECUTE FUNCTION wp2.tr_assumption_of_use_check();
CREATE TRIGGER tr2_registry AFTER DELETE ON wp2.assumption_of_use
  FOR EACH ROW EXECUTE FUNCTION platform.tr2_delete_registry_row();

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['wp2.revision_profile_set','wp2.work_product_author','wp2.trace_link_retrace',
                           'wp2.work_product_tag_change'] LOOP
    EXECUTE format('CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr3_mutability(''RECORD'')', t);
    EXECUTE format('CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON %s FOR EACH STATEMENT '
                   'EXECUTE FUNCTION platform.tr_audit_append_only()', t);
  END LOOP;
  EXECUTE 'CREATE TRIGGER tr3_mutability BEFORE INSERT OR UPDATE OR DELETE ON wp2.assumption_of_use FOR EACH ROW '
          'EXECUTE FUNCTION platform.tr3_mutability(''CONTENT'')';
  EXECUTE 'CREATE TRIGGER tr_truncate_forbidden BEFORE TRUNCATE ON wp2.assumption_of_use FOR EACH STATEMENT '
          'EXECUTE FUNCTION wp2.tr_package_immutable()';
  FOREACH t IN ARRAY ARRAY['wp2.revision_profile_set','wp2.work_product_author','wp2.assumption_of_use',
                           'wp2.trace_link_retrace','wp2.work_product_tag_change'] LOOP
    EXECUTE format('CREATE TRIGGER tr06_tenant BEFORE INSERT OR UPDATE ON %s FOR EACH ROW '
                   'EXECUTE FUNCTION platform.tr6_tenant_consistency()', t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['platform.role_change','wp2.revision_profile_set','wp2.work_product_author',
                           'wp2.assumption_of_use','wp2.trace_link_retrace','wp2.work_product_tag_change'] LOOP
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_isolation ON %s USING (tenant_id = platform.current_tenant()) '
                   'WITH CHECK (tenant_id = platform.current_tenant())', t);
  END LOOP;
END $$;

-- MOD-01 (peep_identity) records role changes; MOD-14 / MOD-15 (peep_wp2) write the WP2 tables. No UPDATE on RECORD rows.
GRANT SELECT, INSERT ON platform.role_change TO peep_identity;
GRANT SELECT, INSERT ON wp2.revision_profile_set, wp2.work_product_author, wp2.trace_link_retrace,
  wp2.work_product_tag_change TO peep_wp2;
GRANT SELECT, INSERT, UPDATE, DELETE ON wp2.assumption_of_use TO peep_wp2;

RESET ROLE;
