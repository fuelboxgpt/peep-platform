"""Install-time identity commands (ADR-092 §2.3; WP-05-001-CORE decision N-05, PROPOSED).

    python -m peep.identity.install administrator [--user-id UUID] [--account-kind PERSON|SERVICE|AI]
    python -m peep.identity.install account-kind --user-id UUID --account-kind PERSON|SERVICE|AI

``administrator`` grants ADMINISTRATOR to the first holder of the install's tenant (default: the local user of
``PEEP_LOCAL_USER_ID``); it is refused once the tenant has an APPROVER or ADMINISTRATOR. ``account-kind`` records once
whether a user account is a person (A-22: only people count toward the two people Mode B needs). Reads the install's
settings from the environment (``peep.api.settings.Settings.from_env``). Never run by the API.
"""

from __future__ import annotations

import argparse
import sys
from uuid import UUID

import psycopg

from peep.identity import rbac


def main(argv: list[str]) -> int:
    from peep.api.settings import Settings

    p = argparse.ArgumentParser(prog="python -m peep.identity.install")
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("administrator", help="grant ADMINISTRATOR to the first holder of the tenant")
    a.add_argument("--user-id", type=UUID)
    a.add_argument("--account-kind", choices=rbac.ACCOUNT_KINDS)
    k = sub.add_parser("account-kind", help="record once whether a user account is a person")
    k.add_argument("--user-id", type=UUID, required=True)
    k.add_argument("--account-kind", choices=rbac.ACCOUNT_KINDS, required=True)
    args = p.parse_args(argv)

    settings = Settings.from_env()
    tenant = settings.identity.tenant_id
    user = args.user_id or settings.identity.user_id
    with psycopg.connect(settings.database_dsn) as conn:
        if args.account_kind:
            rbac.record_account_kind(conn, tenant, user, args.account_kind)
        if args.command == "administrator":
            m = rbac.install_administrator(conn, tenant, user)
            print(f"{m.user_id} ({m.display_name}): {', '.join(m.roles)}")
        else:
            print(f"{user}: account kind {args.account_kind}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
