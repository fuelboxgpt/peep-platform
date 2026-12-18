"""MOD-01 RBAC: the tenant's members and their roles (``platform.membership.roles``) — PH-05 WP-05-001-CORE (ADR-089 §4,
ADR-090, ADR-092 §2.3).

Roles: AUTHOR, REVIEWER, SAFETY_MANAGER, APPROVER and ADMINISTRATOR (CHECK of migration 0029). The module role
``peep_identity`` owns ``platform.membership``, ``platform.user_account`` and ``platform.role_change``; other modules
ask through the port functions at the end of this file (``has_role``, ``require_role``), which call the database helper
``platform.has_role`` and need no table grant.

Who may change roles (OWNER-ANSWERS-R1 A-03, A-19; ADR-092 §2.3): a member holding APPROVER or ADMINISTRATOR, never
for their own membership, never an AI actor, and never so that the tenant is left without an APPROVER or
ADMINISTRATOR. Refusals are 403 ``ROLE_CHANGE_REFUSED``. Every change writes a ``platform.role_change`` RECORD; the
database (migration 0029) applies the same rules and refuses a role change without its record. The first holder
(ADMINISTRATOR) is granted by the install command ``python -m peep.identity.install`` (``install_administrator``), only
while the tenant has no APPROVER or ADMINISTRATOR. On a single-user install the install command also replaces the role
set of the tenant's one account (``install_roles``, record type INSTALL_ROLES, migration 0030; WP-05-001-CORE-FIX1, owner
2026-12-17), the only way that account gets AUTHOR, REVIEWER, SAFETY_MANAGER or APPROVER; the route keeps A-03.

People (A-22): ``platform.user_account.account_kind`` records PERSON, SERVICE or AI once (``record_account_kind``,
install-time). An account whose kind is not recorded is UNKNOWN and never counts as a person. In Mode B only people
hold REVIEWER, APPROVER and SAFETY_MANAGER and sign (A-26). A new member is an account of the tenant: its recorded
``home_tenant_id`` (written by the local bootstrap) is this tenant (A-31).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.identity.local import AUTH_MODE, Principal
from peep.shared.actors import ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError

ROLES = ("AUTHOR", "REVIEWER", "SAFETY_MANAGER", "APPROVER", "ADMINISTRATOR")
ADMINISTERS = ("APPROVER", "ADMINISTRATOR")                       # roles that may change other members' roles (A-03)
ACCOUNT_KINDS = ("PERSON", "SERVICE", "AI")
SIGNING = ("REVIEWER", "APPROVER", "SAFETY_MANAGER")             # held only by people in Mode B (A-26)


@dataclass(frozen=True)
class Member:
    user_id: UUID
    display_name: str
    roles: tuple[str, ...]


def _ordered(roles) -> tuple[str, ...]:
    return tuple(r for r in ROLES if r in set(roles))


def _refused(rule: str, **details) -> PortError:
    return PortError("ROLE_CHANGE_REFUSED", f"role change refused: {rule}", details={"rule": rule, **details})


def _check_role_names(roles) -> None:
    if len(set(roles)) != len(roles) or not set(roles) <= set(ROLES):
        raise PortError("REQ_SCHEMA_INVALID", f"roles are distinct values of {', '.join(ROLES)}",
                        details={"field": "roles"})


def _check_signing(c, tenant: UUID, user_id: UUID, roles: tuple[str, ...]) -> None:
    if set(roles) & set(SIGNING) and tenant_has_mode_b(c, tenant) and not is_person(c, user_id):
        raise _refused("in Mode B the roles REVIEWER, APPROVER and SAFETY_MANAGER are held only by an account "
                       "recorded as a person (A-26)")


_NO_HOLDER_LEFT = "the change would leave the tenant with no member holding APPROVER or ADMINISTRATOR"


class RbacServiceImpl:
    """Role ``peep_identity``; one transaction per operation."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_identity", self.tenant)

    def list_members(self, ctx: CallContext) -> list[Member]:
        """The tenant's memberships by display name, then user id. Timeout: 5 s."""
        ctx.with_budget(5).check("list_memberships")
        with self._uow() as c:
            rows = c.execute("SELECT m.user_id, u.display_name, m.roles FROM platform.membership m "
                             "JOIN platform.user_account u ON u.user_id = m.user_id WHERE m.tenant_id = %s "
                             "ORDER BY u.display_name, m.user_id", (self.tenant,)).fetchall()
        return [Member(r[0], r[1], _ordered(r[2])) for r in rows]

    def set_roles(self, ctx: CallContext, caller: Principal, user_id: UUID, roles: list[str]) -> Member:
        """Replace the member's role set (creates the membership when the user has none in this tenant).

        Timeout: 5 s. Errors: REQ_SCHEMA_INVALID (unknown or repeated role), ROLE_CHANGE_REFUSED (AI actor; the caller
        holds neither APPROVER nor ADMINISTRATOR; the caller's own roles; no APPROVER or ADMINISTRATOR would be left),
        RESOURCE_NOT_FOUND (no such user account). A new member is an account of this tenant (A-31); in a tenant
        working in Mode B the roles REVIEWER, APPROVER and SAFETY_MANAGER go only to an account recorded as a person
        (A-26); both are ROLE_CHANGE_REFUSED and database rules too.
        """
        ctx.with_budget(5).check("put_membership_roles")
        if ctx.actor.kind == ActorKind.AI:
            raise _refused("an AI actor cannot change roles")
        _check_role_names(roles)
        if user_id == caller.user_id:
            raise _refused("a member never changes their own roles (A-03)")
        with self._uow() as c:
            if not any(has_role(c, self.tenant, caller.user_id, r) for r in ADMINISTERS):
                raise _refused("changing roles needs APPROVER or ADMINISTRATOR (A-03)")
            user = c.execute("SELECT display_name FROM platform.user_account WHERE user_id = %s", (user_id,)).fetchone()
            if user is None:
                raise PortError("RESOURCE_NOT_FOUND", f"user {user_id} not found", details={"kind": "user", "id": str(user_id)})
            stored = _ordered(roles)
            member = c.execute("SELECT 1 FROM platform.membership WHERE tenant_id = %s AND user_id = %s",
                               (self.tenant, user_id)).fetchone()
            home = c.execute("SELECT home_tenant_id FROM platform.user_account WHERE user_id = %s", (user_id,)).fetchone()[0]
            if member is None and home != self.tenant:                                         # A-31
                raise _refused("only accounts of the own tenant are added as members (A-31); the account's tenant is "
                               + ("not recorded" if home is None else "another tenant"))
            _check_signing(c, self.tenant, user_id, stored)
            left = c.execute("SELECT 1 FROM platform.membership WHERE tenant_id = %s AND user_id <> %s "
                             "AND roles && %s::text[] LIMIT 1", (self.tenant, user_id, list(ADMINISTERS))).fetchone()
            if left is None and not set(stored) & set(ADMINISTERS):
                raise _refused(_NO_HOLDER_LEFT)
            _record(c, self.tenant, user_id, caller.user_id, "MEMBER", stored)
            _audit(c, self.tenant, ctx.actor.id, ctx.actor.kind.value, user_id, ctx.correlation_id)
        return Member(user_id, user[0], stored)


def _record(c, tenant: UUID, user_id: UUID, changed_by: UUID | None, basis: str, roles: tuple[str, ...]) -> None:
    """The role_change RECORD first (its trigger reads the old roles), then the membership row."""
    c.execute("INSERT INTO platform.role_change (tenant_id, id, user_id, changed_by, basis, old_roles, new_roles, txid) "
              "VALUES (%s,%s,%s,%s,%s,'{}',%s,0)", (tenant, uuid.uuid4(), user_id, changed_by, basis, list(roles)))
    c.execute("INSERT INTO platform.membership (tenant_id, user_id, roles) VALUES (%s,%s,%s) "
              "ON CONFLICT (tenant_id, user_id) DO UPDATE SET roles = EXCLUDED.roles", (tenant, user_id, list(roles)))


def _audit(c, tenant: UUID, actor_id: UUID, actor_kind: str, user_id: UUID, correlation_id: UUID) -> None:
    """The SET_MEMBERSHIP_ROLES audit event of a role change (the chain trigger sets chain_seq and row_hash)."""
    c.execute("INSERT INTO platform.audit_event (tenant_id, actor_id, actor_kind, action, object_kind, object_id, "
              "correlation_id, chain_seq, row_hash) VALUES (%s,%s,%s,'SET_MEMBERSHIP_ROLES','MEMBERSHIP',%s,%s,0,'')",
              (tenant, actor_id, actor_kind, user_id, correlation_id))


# ---------------------------------------------------------------------- install-time operations (no route)
def install_administrator(conn: psycopg.Connection, tenant: UUID, user_id: UUID) -> Member:
    """Grant ADMINISTRATOR to the first holder of the tenant (ADR-092 §2.3, install). Refused with ROLE_CHANGE_REFUSED
    once the tenant has an APPROVER or ADMINISTRATOR. The user's other roles, if any, are kept. Recorded as a
    ``platform.role_change`` of basis INSTALL and a SET_MEMBERSHIP_ROLES audit event whose actor is the account itself."""
    with unit_of_work(conn, "peep_identity", tenant) as c:
        user = c.execute("SELECT display_name FROM platform.user_account WHERE user_id = %s", (user_id,)).fetchone()
        if user is None:
            raise PortError("RESOURCE_NOT_FOUND", f"user {user_id} not found", details={"kind": "user", "id": str(user_id)})
        if c.execute("SELECT 1 FROM platform.membership WHERE tenant_id = %s AND roles && %s::text[] LIMIT 1",
                     (tenant, list(ADMINISTERS))).fetchone():
            raise _refused("the install grant is allowed only while the tenant has no APPROVER or ADMINISTRATOR")
        old = c.execute("SELECT roles FROM platform.membership WHERE tenant_id = %s AND user_id = %s",
                        (tenant, user_id)).fetchone()
        roles = _ordered(set(old[0] if old else ()) | {"ADMINISTRATOR"})
        _record(c, tenant, user_id, None, "INSTALL", roles)
        # every install-time role change writes its audit event too, as install_roles does (stage review R1 FND-012);
        # the actor is the account itself, the person at the PC
        _audit(c, tenant, user_id, ActorKind.USER.value, user_id, uuid.uuid4())
    return Member(user_id, user[0], roles)


def install_roles(conn: psycopg.Connection, tenant: UUID, user_id: UUID, roles: list[str]) -> Member:
    """Replace the role set of the one account of a single-user install (creates the membership when there is none);
    WP-05-001-CORE-FIX1, owner decision 2026-12-17; install command only, never a route (A-03 stays for the route).

    Allowed only for an account signing in LOCAL_SINGLE_USER, in a tenant whose accounts (accounts whose home tenant is
    this tenant, plus any other members) are exactly this account. The rules of every role change apply: the roles are
    distinct known roles (REQ_SCHEMA_INVALID), APPROVER or ADMINISTRATOR stays, A-26 in Mode B (ROLE_CHANGE_REFUSED).
    Recorded as a ``platform.role_change`` of basis INSTALL_ROLES without a changer (migration 0030 applies the same
    rules) and a SET_MEMBERSHIP_ROLES audit event whose actor is the account itself, the person at the PC. A-22 is
    unchanged: one account is one person, so Mode B two-person approval stays impossible on such an install.
    """
    roles = list(roles)
    _check_role_names(roles)
    stored = _ordered(roles)
    with unit_of_work(conn, "peep_identity", tenant) as c:
        user = c.execute("SELECT display_name, auth_mode, home_tenant_id FROM platform.user_account WHERE user_id = %s",
                         (user_id,)).fetchone()
        if user is None:
            raise PortError("RESOURCE_NOT_FOUND", f"user {user_id} not found", details={"kind": "user", "id": str(user_id)})
        if user[1] != AUTH_MODE:
            raise _refused(f"the install command changes roles only of an account signing in {AUTH_MODE} "
                           f"(the account signs in {user[1]})")
        accounts = {r[0] for r in c.execute(
            "SELECT user_id FROM platform.user_account WHERE home_tenant_id = %s "
            "UNION SELECT user_id FROM platform.membership WHERE tenant_id = %s", (tenant, tenant)).fetchall()}
        if not accounts and user[2] is None:
            # an install created before migration 0029: the account has no recorded tenant and no membership yet, so
            # the tenant has no account at all (stage review R1 FND-008); `administrator` makes it the first member
            raise _refused("the account has no recorded tenant and is not a member yet (an install created before "
                           "migration 0029); run `python -m peep.identity.install administrator` first, then `roles`",
                           accounts=0)
        if accounts != {user_id}:
            e = _refused("the install command changes roles only when the tenant has exactly one user account "
                         "(accounts of the tenant plus members)", accounts=len(accounts))
            e.message += f"; the tenant has {len(accounts)}" + ("" if user_id in accounts else ", not including this one")
            raise e
        _check_signing(c, tenant, user_id, stored)
        if not set(stored) & set(ADMINISTERS):                    # the one account is the only member there can be
            raise _refused(_NO_HOLDER_LEFT)
        _record(c, tenant, user_id, None, "INSTALL_ROLES", stored)
        _audit(c, tenant, user_id, ActorKind.USER.value, user_id, uuid.uuid4())
    return Member(user_id, user[0], stored)


def record_account_kind(conn: psycopg.Connection, tenant: UUID, user_id: UUID, kind: str) -> None:
    """Record once whether a user account is a PERSON, a SERVICE or an AI account (A-22). An account already recorded
    with another kind is refused (RECORD_IMMUTABLE); the same kind again is a no-op."""
    if kind not in ACCOUNT_KINDS:
        raise PortError("REQ_SCHEMA_INVALID", f"account kind must be one of {', '.join(ACCOUNT_KINDS)}",
                        details={"field": "account_kind"})
    with unit_of_work(conn, "peep_identity", tenant) as c:
        if c.execute("UPDATE platform.user_account SET account_kind = %s WHERE user_id = %s RETURNING 1",
                     (kind, user_id)).fetchone() is None:
            raise PortError("RESOURCE_NOT_FOUND", f"user {user_id} not found", details={"kind": "user", "id": str(user_id)})


# ---------------------------------------------------------------------- MOD-01's role port (other modules)
def has_role(c, tenant: UUID, user: UUID, role: str) -> bool:
    """True when the user's membership in the tenant holds the role. Callable under any module role."""
    return bool(c.execute("SELECT platform.has_role(%s,%s,%s)", (tenant, user, role)).fetchone()[0])


def require_role(c, tenant: UUID, user: UUID, roles: tuple[str, ...], what: str) -> None:
    """APPROVAL_POLICY_VIOLATION unless the user holds one of ``roles`` (the code the database rules use)."""
    if not any(has_role(c, tenant, user, r) for r in roles):
        raise PortError("APPROVAL_POLICY_VIOLATION", f"{what} needs the role {' or '.join(roles)}",
                        details={"required_roles": list(roles)})


def person_member_count(c, tenant: UUID) -> int:
    """Members of the tenant whose account is recorded as PERSON (A-22). Callable under any module role."""
    return int(c.execute("SELECT platform.person_member_count(%s)", (tenant,)).fetchone()[0])


def is_person(c, user: UUID) -> bool:
    """True when the user account is recorded as PERSON (A-22, A-26); an UNKNOWN kind is never a person. Callable under
    any module role."""
    return bool(c.execute("SELECT platform.account_is_person(%s)", (user,)).fetchone()[0])


def require_person(c, user: UUID, what: str) -> None:
    """A-26: in Mode B a reviewer, approver, safety manager, confirmer or re-tracer is an account recorded as a person
    (APPROVAL_POLICY_VIOLATION otherwise; the database refuses it too). The caller decides that Mode B applies."""
    if not is_person(c, user):
        raise PortError("APPROVAL_POLICY_VIOLATION", f"{what} in Mode B is done only by an account recorded as a person "
                        "(A-26)", details={"rule": "account_kind PERSON (A-26)"})


def tenant_has_mode_b(c, tenant: UUID) -> bool:
    """True when a variant of the tenant has the profile AUTOMOTIVE_ISO26262_ASPICE (database helper; N-16)."""
    return bool(c.execute("SELECT platform.tenant_has_mode_b(%s)", (tenant,)).fetchone()[0])
