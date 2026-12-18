"""MOD-08's port for WP2's revision operations: copy, content serialisation and release findings (S6-BOM, ADR-106).

WP2 calls these inside its own transaction under ``as_module(c, "peep_bom")``. They are the only code that reads or
writes the BOM tables on WP2's behalf (CLAUDE.md module ownership). The BOM is CONTENT of the design revision (H.1,
H.7): the content hash covers it, a child draft copies it, a frozen revision refuses every write.

Copied: ``bom.bom``, ``bom_item``, ``bom_line``, ``bom_effectivity``, ``bom_alternate`` (row ids are new, references to
a row of the same revision are remapped). Not copied: proposals, approval records and lifecycle waivers (records of
the parent revision; an alternate's ``approval_record_id`` still points to its approval record, which stays).
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from peep.components import ports as comp_port
from peep.db.copying import copy_table
from peep.db.session import as_module

COPY_TABLES: tuple[tuple[str, str], ...] = (
    ("bom.bom", "bom_kind"),
    ("bom.bom_item", "bom_id, length(item_path), item_path"),                  # parents before children
    ("bom.bom_line", "bom_id, bom_item_id, component_revision_id"),
    ("bom.bom_effectivity", "bom_line_id"),
    ("bom.bom_alternate", "bom_line_id, alternate_component_revision_id"),
)


def own_row_ids(c, revision: UUID) -> list[UUID]:
    """Ids of the BOM rows that have their own id (they need new ids in a copy); bom_effectivity is keyed by its line."""
    q = (revision,)
    out: list[UUID] = []
    for table in ("bom.bom", "bom.bom_item", "bom.bom_line", "bom.bom_alternate"):
        out += [r[0] for r in c.execute(f"SELECT id FROM {table} WHERE design_revision_id = %s", q)]
    return out


def copy_rows(c, tenant: UUID, source: UUID, target: UUID, id_map: dict[UUID, UUID]) -> None:
    """Copy the BOM rows. In a target that applies the Mode B rules an approved alternate stays APPROVED only if its
    approval record meets A-84 (an APPROVER, a person, not the member who added it, a record of that alternate); every
    other approval is not carried over: the alternate is copied UNAPPROVED (A-91). The database refuses an INSERT that
    breaks the rule (``bom.tr_modeb_alternate``)."""
    mode_b = bool(c.execute("SELECT platform.revision_mode_b(%s,%s)", (tenant, target)).fetchone()[0])
    lapsed: set[UUID] = set()
    if mode_b:
        lapsed = {id_map[r[0]] for r in c.execute(
            "SELECT id FROM bom.bom_alternate WHERE design_revision_id = %s AND status = 'APPROVED' AND "
            "bom.alternate_approval_problem(tenant_id, approval_record_id, added_by, bom_line_id, "
            "alternate_component_revision_id) IS NOT NULL", (source,)).fetchall()}
    current: list[Any] = [None]

    def rewrite(column: str, value: Any) -> Any:
        if column == "id":
            current[0] = value                                    # the new id of the row being copied (id precedes status)
        if current[0] in lapsed and column == "status":
            return "UNAPPROVED"
        if current[0] in lapsed and column == "approval_record_id":
            return None
        return value
    for table, order in COPY_TABLES:
        if table == "bom.bom_alternate":
            copy_table(c, table, order, source, target, id_map, rewrite)
        else:
            copy_table(c, table, order, source, target, id_map)


def _lapsing(c, revision: UUID, copied_to: UUID | None) -> set[UUID]:
    """Ids of the APPROVED alternates of ``revision`` that a copy into ``copied_to`` would not carry as approved: the
    draft applies the Mode B rules and the approval does not meet them (A-91)."""
    if copied_to is None or not c.execute("SELECT platform.revision_mode_b(platform.current_tenant(), %s)",
                                          (copied_to,)).fetchone()[0]:
        return set()
    return {r[0] for r in c.execute(
        "SELECT id FROM bom.bom_alternate WHERE design_revision_id = %s AND status = 'APPROVED' AND "
        "bom.alternate_approval_problem(tenant_id, approval_record_id, added_by, bom_line_id, "
        "alternate_component_revision_id) IS NOT NULL", (revision,)).fetchall()}


def serialise(c, revision: UUID, copied_to: UUID | None = None) -> dict[str, Any]:
    """The revision's BOMs by kind, item path and component (no row ids, no actors, no timestamps); {} when it has none,
    so the content hash of a revision without a BOM keeps the value it had before S6-BOM. Call as ``peep_bom``.
    ``copied_to``: the BOMs as a copy into that draft carries them (a lapsing approval shown UNAPPROVED, A-91)."""
    lapsing = _lapsing(c, revision, copied_to)
    boms = c.execute("SELECT id, bom_kind, root_path FROM bom.bom WHERE design_revision_id = %s ORDER BY bom_kind",
                     (revision,)).fetchall()
    if not boms:
        return {}
    comp_ids = {r[0] for r in c.execute("SELECT component_revision_id FROM bom.bom_line WHERE design_revision_id = %s "
                                        "UNION SELECT alternate_component_revision_id FROM bom.bom_alternate "
                                        "WHERE design_revision_id = %s", (revision, revision)).fetchall()}
    with as_module(c, "peep_wp6"):
        parts = comp_port.part_views(c, sorted(comp_ids, key=str))

    def ref(cid: UUID) -> dict[str, Any]:
        p = parts[cid]
        return {"component": p.reference, "component_hash": p.content_hash}
    out = []
    for bom_id, kind, root in boms:
        items = [{"path": r[0], "type": r[1], "parent": r[2]} for r in c.execute(
            "SELECT i.item_path, i.item_type, p.item_path FROM bom.bom_item i LEFT JOIN bom.bom_item p "
            "ON p.id = i.parent_item_id WHERE i.bom_id = %s ORDER BY i.item_path", (bom_id,)).fetchall()]
        alts: dict[UUID, list[dict[str, Any]]] = {}
        for lid, alt, scope, status, review_ref, alt_id in c.execute(
                "SELECT bom_line_id, alternate_component_revision_id, scope, status, impact_review_ref, id "
                "FROM bom.bom_alternate WHERE bom_id = %s", (bom_id,)).fetchall():
            alts.setdefault(lid, []).append({**ref(alt), "scope": scope,
                                             "status": "UNAPPROVED" if alt_id in lapsing else status,
                                             "impact_review_ref": review_ref})
        lines = []
        for r in c.execute(
                "SELECT l.id, i.item_path, l.component_revision_id, l.quantity, l.quantity_unit, l.quantity_rule, "
                "l.quantity_factor, l.formula_ref, l.source, l.assignment_path, l.note, e.predicate FROM bom.bom_line l "
                "JOIN bom.bom_item i ON i.id = l.bom_item_id LEFT JOIN bom.bom_effectivity e ON e.bom_line_id = l.id "
                "WHERE l.bom_id = %s", (bom_id,)).fetchall():
            lines.append({"item_path": r[1], **ref(r[2]), "quantity": format(r[3], "f"), "unit": r[4], "rule": r[5],
                          "factor": r[6], "formula_ref": r[7], "source": r[8], "assignment_path": r[9], "note": r[10],
                          "effectivity": r[11],
                          "alternates": sorted(alts.get(r[0], []), key=lambda a: a["component"])})
        lines.sort(key=lambda x: (x["item_path"], x["component"]))
        out.append({"kind": kind, "root_path": root, "items": items, "lines": lines})
    return {"boms": out}
