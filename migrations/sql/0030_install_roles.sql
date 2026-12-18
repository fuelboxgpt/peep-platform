-- 0030 — the install command `python -m peep.identity.install roles` on a single-user install (task WP-05-001-CORE-FIX1;
-- owner decision 2026-12-17 in chat, option 1, recorded in tasks/WP-05-001-CORE-FIX1/DECISIONS.md D-01 … D-03).
--
-- On a LOCAL_SINGLE_USER install the tenant has one user account. 0029 lets the install grant only the first
-- ADMINISTRATOR (basis INSTALL) and refuses a member changing their own roles (basis MEMBER, A-03), so that account
-- could never hold AUTHOR, REVIEWER, APPROVER or SAFETY_MANAGER. A new record type INSTALL_ROLES (no changer) replaces
-- the role set of that one account, only when
--   * the account signs in LOCAL_SINGLE_USER, and
--   * the tenant has exactly one user account: the accounts whose home tenant is this tenant plus any other members,
--     together, are that one account (owner 2026-12-17).
-- The rules that apply to every role change stay: A-26 (in Mode B the signing roles only for a PERSON) in this trigger,
-- and "an APPROVER or ADMINISTRATOR is left" plus "every role change has its record" in the deferred membership check
-- of 0029 (unchanged). INSTALL, MEMBER and A-03 are unchanged. A-22 (Mode B needs two people) is unchanged: a
-- single-user install still cannot pass Mode B two-person approval, by design.
--
-- Compatibility: EXPAND (one widened CHECK, one CHECK replaced by a wider one with a new name, one trigger function
-- replaced with an added branch). Forward-only.

ALTER TABLE platform.role_change DROP CONSTRAINT role_change_basis_check;
ALTER TABLE platform.role_change ADD CONSTRAINT role_change_basis_check
  CHECK (basis IN ('INSTALL','INSTALL_ROLES','MEMBER'));
ALTER TABLE platform.role_change DROP CONSTRAINT role_change_check;            -- (basis = 'INSTALL') = (changed_by IS NULL)
ALTER TABLE platform.role_change ADD CONSTRAINT role_change_changer_check
  CHECK ((basis IN ('INSTALL','INSTALL_ROLES')) = (changed_by IS NULL));

-- The 0029 function with the INSTALL_ROLES branch added; the INSTALL, MEMBER and A-26 parts are as in 0029. The owner
-- (peep_integrity, set by 0029) is kept by CREATE OR REPLACE.
CREATE OR REPLACE FUNCTION platform.tr_role_change_check() RETURNS trigger
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, platform AS $$
DECLARE accounts uuid[];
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
  ELSIF NEW.basis = 'INSTALL_ROLES' THEN
    -- 0030: the one account of a single-user install (owner 2026-12-17)
    IF NOT EXISTS (SELECT 1 FROM platform.user_account u WHERE u.user_id = NEW.user_id
                      AND u.auth_mode = 'LOCAL_SINGLE_USER') THEN
      PERFORM platform.raise_code('ROLE_CHANGE_REFUSED',
        format('INSTALL_ROLES changes the roles only of an account signing in LOCAL_SINGLE_USER; user %s does not',
               NEW.user_id));
    END IF;
    SELECT array_agg(a.user_id) INTO accounts
      FROM (SELECT u.user_id FROM platform.user_account u WHERE u.home_tenant_id = NEW.tenant_id
            UNION
            SELECT m.user_id FROM platform.membership m WHERE m.tenant_id = NEW.tenant_id) a;
    IF accounts IS DISTINCT FROM ARRAY[NEW.user_id] THEN
      PERFORM platform.raise_code('ROLE_CHANGE_REFUSED',
        format('INSTALL_ROLES needs a tenant with exactly one user account (accounts of the tenant plus members), '
               'user %s; the tenant has %s', NEW.user_id, coalesce(cardinality(accounts), 0)));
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
