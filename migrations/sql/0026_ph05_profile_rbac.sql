-- 0026 — PH-05 contract lock (1/3): compliance profile and ASIL level on the product variant; RBAC roles on the
-- membership. Task PH-05-CONTRACT.
-- Sources: ADR-089 §4 (APPROVED: compliance_profile on ws.product_variant, default GENERAL_PE; Mode B → Mode A only with
-- an owner decision record, Q-4 a); owner request 2026-12-16 (asil_level QM / ASIL_A…D / SEooC; membership roles
-- AUTHOR, REVIEWER, SAFETY_MANAGER, APPROVER) — the variant-level asil_level is NEW, recorded as ADR-090 (PROPOSED).
-- Package type STANDARD for the iso26262 / aspice packages (ADR-089 §4).
-- Every existing variant becomes GENERAL_PE with no ASIL level, so S0–S4 behaviour and the golden vectors are unchanged.
-- Numbered 0026; revises 0025 (S3-ST). Compatibility: EXPAND (three nullable/defaulted columns, CHECKs, a widened
-- package-type CHECK, one trigger, two read helpers). Forward-only (Rev 3.0 M.9).

-- The membership role check would fail with a bare CHECK violation on a database that already holds other role names.
-- Checked first, before SET ROLE: the migration runner bypasses RLS, peep_owner (FORCE RLS) would see no rows.
DO $$
DECLARE bad bigint;
BEGIN
  SELECT count(*) INTO bad FROM platform.membership
   WHERE NOT (roles <@ ARRAY['AUTHOR','REVIEWER','SAFETY_MANAGER','APPROVER']::text[]);
  IF bad > 0 THEN
    RAISE EXCEPTION 'MIGRATION_DATA_INVALID: % membership rows carry roles outside AUTHOR, REVIEWER, SAFETY_MANAGER, '
                    'APPROVER; map them (owner decision) before migration 0026', bad;
  END IF;
END $$;

SET ROLE peep_owner;

-- ======================================================================= compliance profile (ADR-089 §4)
-- asil_level: the integrity level the variant is developed to; SEooC = developed as a safety element out of context
-- (its assumed ASIL and assumptions of use are recorded per safety requirement, WT-1). Mode A carries no ASIL level;
-- Mode B always carries one (UNKNOWN is never defaulted: the caller states it when switching to Mode B).
-- profile_decision_ref: the owner decision record that allowed the last Mode B → Mode A change (Q-4 a).
ALTER TABLE ws.product_variant
  ADD COLUMN compliance_profile text NOT NULL DEFAULT 'GENERAL_PE'
    CONSTRAINT product_variant_compliance_profile_check
    CHECK (compliance_profile IN ('GENERAL_PE','AUTOMOTIVE_ISO26262_ASPICE')),
  ADD COLUMN asil_level text
    CONSTRAINT product_variant_asil_level_check
    CHECK (asil_level IN ('QM','ASIL_A','ASIL_B','ASIL_C','ASIL_D','SEooC')),
  ADD COLUMN profile_decision_ref text
    CONSTRAINT product_variant_profile_decision_ref_check
    CHECK (profile_decision_ref ~ '^(ADR|DR)-[0-9]{3,}$'),
  ADD CONSTRAINT product_variant_asil_iff_mode_b
    CHECK ((compliance_profile = 'AUTOMOTIVE_ISO26262_ASPICE') = (asil_level IS NOT NULL));

-- Mode B → Mode A needs a new owner decision reference in the same UPDATE (ADR-089 §4, Q-4 a).
CREATE FUNCTION ws.tr_profile_change() RETURNS trigger
  LANGUAGE plpgsql SET search_path = pg_catalog, platform AS $$
BEGIN
  IF OLD.compliance_profile = 'AUTOMOTIVE_ISO26262_ASPICE' AND NEW.compliance_profile = 'GENERAL_PE'
     AND (NEW.profile_decision_ref IS NULL OR NEW.profile_decision_ref IS NOT DISTINCT FROM OLD.profile_decision_ref) THEN
    PERFORM platform.raise_code('COMPLIANCE_PROFILE_CHANGE_REFUSED',
      format('variant %s: AUTOMOTIVE_ISO26262_ASPICE -> GENERAL_PE needs a new owner decision record (ADR-089 Q-4)',
             OLD.variant_id));
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER tr_profile_change BEFORE UPDATE OF compliance_profile ON ws.product_variant
  FOR EACH ROW EXECUTE FUNCTION ws.tr_profile_change();

-- ======================================================================= RBAC roles (MOD-01)
-- Role names of the PH-05 review and approval rules. The column already existed (0001) without a value set; no
-- service wrote it (LOCAL_SINGLE_USER has no membership row and works in Mode A only).
ALTER TABLE platform.membership
  ADD CONSTRAINT membership_roles_check
  CHECK (roles <@ ARRAY['AUTHOR','REVIEWER','SAFETY_MANAGER','APPROVER']::text[]);

-- ======================================================================= standard packages (ADR-089 §4)
-- iso26262 and aspice are versioned knowledge packages pinned in lockfile section A like any other package: one more
-- package type. File format contracts/schemas/domain/standard_package.schema.json (loader: WT-2).
ALTER TABLE wp2.package_version DROP CONSTRAINT package_version_package_type_check;
ALTER TABLE wp2.package_version ADD CONSTRAINT package_version_package_type_check CHECK (package_type IN
  ('VOCABULARY','PARAMETER','TOPOLOGY','METHOD','RULE','COMPONENT','BLOCK','STANDARD'));

-- ======================================================================= read helpers for the integrity triggers
-- SECURITY DEFINER, owned by peep_integrity (BYPASSRLS): the tenant is passed explicitly and always compared.
CREATE FUNCTION platform.has_role(p_tenant uuid, p_user uuid, p_role text) RETURNS boolean
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform AS $$
  SELECT EXISTS (SELECT 1 FROM platform.membership m
                  WHERE m.tenant_id = p_tenant AND m.user_id = p_user AND p_role = ANY (m.roles)) $$;

-- The compliance profile in force for a design revision: its variant's profile (the lockfile pin at freeze is
-- written by MOD-14, WT-1). NULL when the revision does not exist in that tenant.
CREATE FUNCTION platform.revision_profile(p_tenant uuid, p_revision uuid) RETURNS text
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, platform, ws, wp2 AS $$
  SELECT v.compliance_profile FROM wp2.design_revision r
    JOIN ws.product_variant v ON v.variant_id = r.variant_id AND v.tenant_id = r.tenant_id
   WHERE r.id = p_revision AND r.tenant_id = p_tenant $$;

GRANT USAGE ON SCHEMA ws TO peep_integrity;
GRANT SELECT ON ws.product_variant, platform.membership TO peep_integrity;
GRANT CREATE ON SCHEMA platform TO peep_integrity;                 -- needed only to take ownership; revoked below
ALTER FUNCTION platform.has_role(uuid, uuid, text) OWNER TO peep_integrity;
ALTER FUNCTION platform.revision_profile(uuid, uuid) OWNER TO peep_integrity;
REVOKE CREATE ON SCHEMA platform FROM peep_integrity;
GRANT EXECUTE ON FUNCTION platform.has_role(uuid, uuid, text), platform.revision_profile(uuid, uuid)
  TO peep_wp2, peep_ws, peep_identity, peep_integrity;

RESET ROLE;
