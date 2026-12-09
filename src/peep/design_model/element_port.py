"""WP4A port: structure lookups for the parameter module (WP3), PR-S1-104.

WP4A owns the instance tables (design objects, ports, nets, memberships, aliases). WP3 calls these functions inside its
own transaction under ``as_module(c, "peep_wp4a")``; it holds no grant on those tables (migration 0007).
"""

from __future__ import annotations

from uuid import UUID

from peep.shared.paths import ElementClass

_TABLE = {ElementClass.PORT: ("wp4a.port_instance", "path", ""),
          ElementClass.NET: ("wp4a.net_instance", "net_path", " AND merged_into IS NULL")}


def find_bindable(c, revision: UUID, element_class: ElementClass, path: str) -> UUID | None:
    """The id of the design object, port or active net at ``path``; a net is also found by an alias path."""
    table, col, active = _TABLE.get(element_class, ("wp4a.design_object", "path", ""))
    row = c.execute(f"SELECT id FROM {table} WHERE design_revision_id = %s AND {col} = %s{active}", (revision, path)).fetchone()
    if not row and element_class == ElementClass.NET:
        row = c.execute("SELECT net_instance_id FROM wp4a.net_alias WHERE design_revision_id = %s AND alias_path = %s",
                        (revision, path)).fetchone()
    return row[0] if row else None


def resolve_bindable(c, revision: UUID, path: str) -> UUID | None:
    """The id of the bindable that ``path`` names now (an object, a port, an active net, or a net alias; a net merged by
    a binding resolves to the net it was merged into), or None (NEW, S3-ENV PR-S3ENV-001/013)."""
    from peep.shared.paths import PathSyntaxError
    from peep.shared.paths import parse as parse_path
    try:
        cls = parse_path(path).element_class
    except PathSyntaxError:
        return None
    bid = find_bindable(c, revision, cls, path)
    if bid is None:
        return None
    described = describe_bindable(c, revision, bid)
    return None if described is None else described[0]


def canonical_path(c, revision: UUID, path: str) -> str | None:
    """The current path of the bindable that ``path`` names (``resolve_bindable``), or None when it names nothing (NEW,
    S3-ENV PR-S3ENV-001: a value keyed by a typed path must be keyed by the bindable's current path, as entered values
    are)."""
    bid = resolve_bindable(c, revision, path)
    return None if bid is None else element_paths(c, revision).get(bid)


def describe_bindable(c, revision: UUID, bid: UUID) -> tuple[UUID, str, str] | None:
    """(id, kind, element key) of a bindable in the revision: object type key, port type key or net domain. A net that a
    binding merged resolves to the net it was merged into (PR-S1-001; ``merged_into`` is always the final net)."""
    row = c.execute(
        "SELECT 'DESIGN_OBJECT', t.key, NULL::uuid FROM wp4a.design_object o JOIN wp4a.object_type t ON t.id = o.object_type_id "
        "WHERE o.id = %(i)s AND o.design_revision_id = %(r)s "
        "UNION ALL SELECT 'PORT_INSTANCE', pt.key, NULL FROM wp4a.port_instance p JOIN wp4a.port_type pt "
        "ON pt.id = p.port_type_id WHERE p.id = %(i)s AND p.design_revision_id = %(r)s "
        "UNION ALL SELECT 'NET_INSTANCE', n.domain_kind, n.merged_into FROM wp4a.net_instance n "
        "WHERE n.id = %(i)s AND n.design_revision_id = %(r)s", {"i": bid, "r": revision}).fetchone()
    if not row:
        return None
    return (row[2] or bid), row[0], row[1]


def location(c, bid: UUID, kind: str) -> set[UUID]:
    """Nets at a bindable's electrical location (S1 §4.5 'overlapping location')."""
    if kind == "NET_INSTANCE":
        return {bid}
    if kind == "PORT_INSTANCE":
        q = ("SELECT DISTINCT m.net_instance_id FROM wp4a.port_instance_terminal pt JOIN wp4a.net_membership m "
             "ON (m.design_object_id, m.terminal_def_id, m.terminal_index) = (pt.design_object_id, pt.terminal_def_id, "
             "pt.terminal_index) WHERE pt.port_instance_id = %s")
    else:
        q = "SELECT DISTINCT net_instance_id FROM wp4a.net_membership WHERE design_object_id = %s"
    return {r[0] for r in c.execute(q, (bid,))}


def element_paths(c, revision: UUID) -> dict[UUID, str]:
    """Path of every design object, port and net of the revision, by id (for WP3 serialisation and findings)."""
    q = {"r": revision}
    return {r[0]: r[1] for r in c.execute(
        "SELECT id, path FROM wp4a.design_object WHERE design_revision_id = %(r)s UNION ALL "
        "SELECT id, path FROM wp4a.port_instance WHERE design_revision_id = %(r)s UNION ALL "
        "SELECT id, net_path FROM wp4a.net_instance WHERE design_revision_id = %(r)s", q)}
