"""Install-time identity commands (ADR-092 §2.3; WP-05-001-CORE decision N-05; WP-05-001-CORE-FIX1, owner 2026-12-17).

    python -m peep.identity.install administrator [--user-id UUID] [--account-kind PERSON|SERVICE|AI]
    python -m peep.identity.install account-kind --user-id UUID --account-kind PERSON|SERVICE|AI
    python -m peep.identity.install roles [--user-id UUID] --roles AUTHOR,REVIEWER,APPROVER,...

``administrator`` grants ADMINISTRATOR to the first holder of the install's tenant (default: the local user of
``PEEP_LOCAL_USER_ID``); it is refused once the tenant has an APPROVER or ADMINISTRATOR. ``account-kind`` records once
whether a user account is a person (A-22: only people count toward the two people Mode B needs). ``roles`` replaces the
role set of the one account of a single-user install (``PEEP_AUTH_MODE`` LOCAL_SINGLE_USER, the account signs in
LOCAL_SINGLE_USER, the tenant has exactly one user account); an APPROVER or ADMINISTRATOR must stay. Reads the install's
settings from the environment (``peep.api.settings.Settings.from_env``). Never run by the API. A refusal is printed to
standard error with its code and the command ends with exit code 1.
"""

from __future__ import annotations

import argparse
import os
import sys
from uuid import UUID

import psycopg

from peep.identity import rbac
from peep.identity.local import AUTH_MODE
from peep.shared.errors import PortError


def parse_roles(text: str) -> list[str]:
    """``AUTHOR, REVIEWER`` -> ``["AUTHOR", "REVIEWER"]``; names are not rewritten (an unknown name is refused later)."""
    return [r.strip() for r in text.split(",") if r.strip()]


def main(argv: list[str]) -> int:
    from peep.api.settings import Settings, SettingsError

    p = argparse.ArgumentParser(prog="python -m peep.identity.install")
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("administrator", help="grant ADMINISTRATOR to the first holder of the tenant")
    a.add_argument("--user-id", type=UUID)
    a.add_argument("--account-kind", choices=rbac.ACCOUNT_KINDS)
    k = sub.add_parser("account-kind", help="record once whether a user account is a person")
    k.add_argument("--user-id", type=UUID, required=True)
    k.add_argument("--account-kind", choices=rbac.ACCOUNT_KINDS, required=True)
    r = sub.add_parser("roles", help="replace the role set of the one account of a single-user install")
    r.add_argument("--user-id", type=UUID)
    r.add_argument("--roles", required=True, type=parse_roles,
                   help=f"comma-separated, from {','.join(rbac.ROLES)}; APPROVER or ADMINISTRATOR must stay")
    args = p.parse_args(argv)

    try:
        if args.command == "roles" and os.environ.get("PEEP_AUTH_MODE", "").strip() != AUTH_MODE:
            raise PortError("ROLE_CHANGE_REFUSED", f"the roles command runs only on an install whose PEEP_AUTH_MODE is "
                            f"{AUTH_MODE}", details={"rule": "single-user install only"})
        settings = Settings.from_env()
        tenant = settings.identity.tenant_id
        user = args.user_id or settings.identity.user_id
        with psycopg.connect(settings.database_dsn) as conn:
            if getattr(args, "account_kind", None):
                rbac.record_account_kind(conn, tenant, user, args.account_kind)
            if args.command == "administrator":
                m = rbac.install_administrator(conn, tenant, user)
            elif args.command == "roles":
                m = rbac.install_roles(conn, tenant, user, args.roles)
            else:
                print(f"{user}: account kind {args.account_kind}")
                return 0
        print(f"{m.user_id} ({m.display_name}): {', '.join(m.roles)}")
    except (PortError, SettingsError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
