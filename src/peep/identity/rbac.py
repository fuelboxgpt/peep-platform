"""MOD-01 RBAC: the tenant's members and their roles (``platform.membership.roles``) — PH-05 WT-1 (ADR-089 §4, ADR-090).

Roles: AUTHOR, REVIEWER, SAFETY_MANAGER, APPROVER (CHECK of migration 0026). The module role ``peep_identity`` owns
``platform.membership`` and ``platform.user_account``; other modules ask through the port functions at the end of this
file (``has_role``, ``require_role``), which call the database helper ``platform.has_role`` and need no table grant.

Who may change roles (NEW, PROPOSED — WT-1 N-01): the account of a LOCAL_SINGLE_USER install administers its own
tenant (Part V.4: the local account is created at install); any other caller needs a membership that holds APPROVER.
The role rules of reviews, approvals and suspect-link confirmations are checked again by the database triggers of
migrations 0027 and 0028; the checks here give the refusal before any row is written.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.identity.local import AUTH_MODE, Principal
from peep.shared.actors import ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError

ROLES = ("AUTHOR", "REVIEWER", "SAFETY_MANAGER", "APPROVER")


@dataclass(frozen=True)
class Member:
    user_id: UUID
    display_name: str
    roles: tuple[str, ...]


def _ordered(roles) -> tuple[str, ...]:
    return tuple(r for r in ROLES if r in set(roles))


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

        Timeout: 5 s. Errors: REQ_SCHEMA_INVALID (unknown or repeated role), STATUS_NOT_PERMITTED (AI actor),
        APPROVAL_POLICY_VIOLATION (the caller may not administer roles), RESOURCE_NOT_FOUND (no such user account).
        """
        ctx.with_budget(5).check("put_membership_roles")
        if ctx.actor.kind == ActorKind.AI:
            raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot change roles")
        if len(set(roles)) != len(roles) or not set(roles) <= set(ROLES):
            raise PortError("REQ_SCHEMA_INVALID", f"roles are distinct values of {', '.join(ROLES)}",
                            details={"field": "roles"})
        with self._uow() as c:
            if caller.auth_mode != AUTH_MODE and not has_role(c, self.tenant, caller.user_id, "APPROVER"):
                raise PortError("APPROVAL_POLICY_VIOLATION", "changing roles needs the APPROVER role")
            user = c.execute("SELECT display_name FROM platform.user_account WHERE user_id = %s", (user_id,)).fetchone()
            if user is None:
                raise PortError("RESOURCE_NOT_FOUND", f"user {user_id} not found", details={"kind": "user", "id": str(user_id)})
            stored = _ordered(roles)
            c.execute("INSERT INTO platform.membership (tenant_id, user_id, roles) VALUES (%s,%s,%s) "
                      "ON CONFLICT (tenant_id, user_id) DO UPDATE SET roles = EXCLUDED.roles",
                      (self.tenant, user_id, list(stored)))
            c.execute("INSERT INTO platform.audit_event (tenant_id, actor_id, actor_kind, action, object_kind, object_id, "
                      "correlation_id, chain_seq, row_hash) VALUES (%s,%s,%s,'SET_MEMBERSHIP_ROLES','MEMBERSHIP',%s,%s,0,'')",
                      (self.tenant, ctx.actor.id, ctx.actor.kind.value, user_id, ctx.correlation_id))
        return Member(user_id, user[0], stored)


# ---------------------------------------------------------------------- MOD-01's role port (other modules)
def has_role(c, tenant: UUID, user: UUID, role: str) -> bool:
    """True when the user's membership in the tenant holds the role. Callable under any module role."""
    return bool(c.execute("SELECT platform.has_role(%s,%s,%s)", (tenant, user, role)).fetchone()[0])


def require_role(c, tenant: UUID, user: UUID, roles: tuple[str, ...], what: str) -> None:
    """APPROVAL_POLICY_VIOLATION unless the user holds one of ``roles`` (the code the database rules use)."""
    if not any(has_role(c, tenant, user, r) for r in roles):
        raise PortError("APPROVAL_POLICY_VIOLATION", f"{what} needs the role {' or '.join(roles)}",
                        details={"required_roles": list(roles)})
