"""MOD-01 identity: the LOCAL_SINGLE_USER adapter (Part V.4; OD-TEN-2, owner decision 2026-12-06) — task CL-07b.

V.4: "Local account created at install. Default: bound to the Windows user running the stack, with an optional passkey
or password for the web UI. API bound to 127.0.0.1 only." OD-TEN-2 chose "Windows user + optional passkey"; the passkey
is built in UI-01 (tasks/S2-entry/DECISIONS.md Q-3), not here.

Design (NEW, PROPOSED — RESULT CL-07b). The request credential (DR-051 item 4, "Install key + launcher") is checked at
the API edge in ``peep.api.identity``; this module holds the parts that do not depend on it:

* ``LocalIdentityConfig``: the one local user, tenant and organisation, written at install (``.env``). The Windows
  account name is recorded as the user's display name; it is not a credential.
* ``bootstrap``: writes the tenant, organisation and ``platform.user_account`` (auth_mode LOCAL_SINGLE_USER) once, as
  the identity module role.
* ``check_installed``: read-only probe used by the health endpoint.

N.2/N.3 OIDC bearer tokens apply to the OIDC mode only (RC-081).
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.shared.actors import Actor, ActorKind
from peep.shared.errors import PortError

AUTH_MODE = "LOCAL_SINGLE_USER"


@dataclass(frozen=True)
class LocalIdentityConfig:
    """Written at install (``.env``); never defaulted."""

    windows_user: str
    user_id: UUID
    tenant_id: UUID
    organisation_id: UUID
    tenant_name: str = "local"
    organisation_name: str = "local"

    def __post_init__(self) -> None:
        if not self.windows_user or not self.windows_user.strip():
            raise ValueError("PEEP_LOCAL_USER (the Windows account running the stack) is not configured")


@dataclass(frozen=True)
class Principal:
    """The authenticated caller of one request."""

    user_id: UUID
    tenant_id: UUID
    organisation_id: UUID
    display_name: str
    auth_mode: str = AUTH_MODE

    @property
    def actor(self) -> Actor:
        return Actor(self.user_id, ActorKind.USER)


def _norm(name: str) -> str:
    # Windows account names are case-insensitive; DOMAIN\user and user@domain are not rewritten (no guessing)
    return name.strip().casefold()


def bootstrap(conn: psycopg.Connection, cfg: LocalIdentityConfig) -> bool:
    """Create the local tenant, organisation and user account once (install step). Returns True when it wrote rows.

    Idempotent: a second run with the same configuration writes nothing. A configured user id that is already bound to
    another account (another Windows user name or sign-in mode) is refused (the install is not silently re-bound to
    another account).

    A run with a **different** user id for an existing tenant is not refused: it creates a second user account whose
    home tenant is that tenant (no membership, no roles; it becomes a member only when an ADMINISTRATOR adds it through
    the members route). This is possible but **not supported in PH-05**: PEEP offers no way to add a second person in
    this phase (owner answer A-58, 2026-12-17; a later phase). The PH-05 browser test uses it on the CI runner only, to
    start its second FIXTURE person (task PH-05-STAGE-R1-FIX1 N-01; owner 2026-12-18, review r1 PR-003: wording
    corrected, behaviour unchanged).
    """
    with unit_of_work(conn, "peep_identity", cfg.tenant_id) as c:
        user = c.execute("SELECT display_name, auth_mode FROM platform.user_account WHERE user_id = %s",
                         (cfg.user_id,)).fetchone()
        tenant = c.execute("SELECT 1 FROM platform.tenant WHERE tenant_id = %s", (cfg.tenant_id,)).fetchone()
        org = c.execute("SELECT 1 FROM platform.organisation WHERE organisation_id = %s", (cfg.organisation_id,)).fetchone()
        if user and (user[1] != AUTH_MODE or _norm(user[0]) != _norm(cfg.windows_user)):
            raise PortError("FORBIDDEN", "the configured local user id is bound to another account")
        if tenant and user and org:
            return False
        if not tenant:
            c.execute("INSERT INTO platform.tenant (tenant_id, name) VALUES (%s,%s)", (cfg.tenant_id, cfg.tenant_name))
        if not org:
            c.execute("INSERT INTO platform.organisation (tenant_id, organisation_id, name) VALUES (%s,%s,%s)",
                      (cfg.tenant_id, cfg.organisation_id, cfg.organisation_name))
        if not user:
            # the account belongs to the tenant of the install that creates it (A-31; N-17)
            c.execute("INSERT INTO platform.user_account (user_id, display_name, auth_mode, home_tenant_id) "
                      "VALUES (%s,%s,%s,%s)", (cfg.user_id, cfg.windows_user, AUTH_MODE, cfg.tenant_id))
    return True


def check_installed(conn: psycopg.Connection, cfg: LocalIdentityConfig) -> dict[str, bool]:
    """Health probe: the database answers and the local tenant, organisation and user exist (read only)."""
    with unit_of_work(conn, "peep_identity", cfg.tenant_id) as c:
        return {
            "tenant": bool(c.execute("SELECT 1 FROM platform.tenant WHERE tenant_id = %s", (cfg.tenant_id,)).fetchone()),
            "organisation": bool(c.execute("SELECT 1 FROM platform.organisation WHERE organisation_id = %s",
                                           (cfg.organisation_id,)).fetchone()),
            "user": bool(c.execute("SELECT 1 FROM platform.user_account WHERE user_id = %s AND auth_mode = %s",
                                   (cfg.user_id, AUTH_MODE)).fetchone()),
        }

