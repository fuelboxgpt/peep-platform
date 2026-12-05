"""Generic row copy for the revision copy (S1 §6.3) — shared infrastructure, used by each module for its own tables.

Each module copies only the tables it owns, under its own role, through these helpers (PR-S1-004). The helpers know
nothing of any module's tables beyond what the caller passes.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

JSONB_OID = 3802


def copy_registry(c, tenant: UUID, source: UUID, target: UUID, id_map: dict[UUID, UUID], owner_wp: str) -> int:
    """Insert the target revision's registry rows for every CONTENT entity of ``owner_wp`` in the source revision."""
    rows = c.execute(
        "SELECT e.id, e.kind FROM platform.entity e JOIN platform.entity_kind k ON k.kind = e.kind "
        "WHERE e.design_revision_id = %s AND k.mutability_class = 'CONTENT' AND k.owner_wp = %s ORDER BY e.id",
        (source, owner_wp)).fetchall()
    for eid, kind in rows:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,%s,true,'CONTENT',%s)", (tenant, id_map[eid], kind, target))
    return len(rows)


def copy_table(c, table: str, order: str, source: UUID, target: UUID, id_map: dict[UUID, UUID],
               rewrite: Callable[[str, Any], Any] | None = None) -> int:
    """Copy every row of ``table`` from ``source`` to ``target``: UUID values found in ``id_map`` are remapped (revision-
    scoped references), every other value is kept (knowledge references, tenant, actors). ``rewrite(column, value)``
    may adjust a value after remapping."""
    cur = c.execute(f"SELECT * FROM {table} WHERE design_revision_id = %s ORDER BY {order}", (source,))
    cols = [d.name for d in cur.description]
    jsonb = {d.name for d in cur.description if d.type_code == JSONB_OID}
    rows = cur.fetchall()
    sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})"
    for row in rows:
        vals = []
        for name, v in zip(cols, row, strict=True):
            if isinstance(v, UUID) and name != "tenant_id":
                v = id_map.get(v, v)
            if rewrite is not None:
                v = rewrite(name, v)
            if name in jsonb and v is not None:
                v = Jsonb(v)
            vals.append(v)
        c.execute(sql, vals)
    return len(rows)
