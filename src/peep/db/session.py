"""Tenant- and role-scoped transactions on PostgreSQL (psycopg 3).

Every unit of work runs in one transaction that first sets the module role and the tenant
with transaction scope (``SET LOCAL``), so neither leaks to the next use of a pooled
connection (Part V.3 "How the tenant is set"; S1 §7.2 module write boundaries).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

import psycopg

from peep.shared.errors import PortError

MODULE_ROLES = frozenset({"peep_wp2", "peep_wp3", "peep_wp4a", "peep_wp5", "peep_ws", "peep_identity", "peep_ai",
                          "peep_release"})
_CODE = re.compile(r"^([A-Z][A-Z0-9_]+): (.*)$", re.DOTALL)


@contextmanager
def unit_of_work(conn: psycopg.Connection, role: str, tenant_id: UUID | None) -> Iterator[psycopg.Connection]:
    """Open a transaction as ``role`` for ``tenant_id``; commit on success, roll back on error.

    Trigger errors (SQLSTATE P0001, message ``CODE: text``) are re-raised as ``PortError``.
    """
    if role not in MODULE_ROLES:
        raise ValueError(f"unknown module role {role!r}")
    try:
        with conn.transaction():
            conn.execute(f'SET LOCAL ROLE "{role}"')
            conn.execute("SELECT set_config('peep.tenant_id', %s, true)", (str(tenant_id) if tenant_id else "",))
            yield conn
    except psycopg.errors.RaiseException as exc:
        raise to_port_error(exc) from exc


def to_port_error(exc: psycopg.Error) -> PortError:
    msg = exc.diag.message_primary or str(exc)
    m = _CODE.match(msg)
    if m:
        return PortError(m.group(1), m.group(2))
    return PortError("INTERNAL_ERROR", msg)
