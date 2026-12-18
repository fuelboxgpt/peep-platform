"""MOD-08 BOM engineering service (task S6-BOM, ADR-106, ADR-107; Rev 3.0 H.1, H.7-H.10, MM-08.01-08.07).

Owns schema ``bom`` (role ``peep_bom``); other modules use ``peep.bom.revision_port``. Every operation is one
transaction. BOM rows are CONTENT of the design revision: a write needs a DRAFT revision (REVISION_FROZEN otherwise,
also in the database), the N-115 If-Match check and, in Mode B, the AUTHOR role. Reads of other modules go through their
ports under their roles: assignments (WP4A), component views and lifecycle (WP6), stage configuration (WP3), stored
method outputs (WP5), the revision state (WP2).

Kinds: ENGINEERING and PROTOTYPE are generated here; RELEASED is generated at release (S9-REL) and AS_BUILT later
(owner A-71, card B-3). Quantity rules: PER_PARALLEL_COUNT (from the assignment multiplicity), FIXED, FORMULA_REF;
PER_REFDES waits for the schematic (S6-BOMSCH) and is refused until then.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from peep.analysis import revision_port as wp5_port
from peep.bom import rules as R
from peep.components import ports as comp_port
from peep.db.session import as_module, unit_of_work
from peep.design_model import revision_port as wp4a_port
from peep.identity import rbac
from peep.parameters import configuration as wp3_config
from peep.parameters import revision_port as wp3_port
from peep.revision import state_port as wp2
from peep.revision import trace as wp2_trace
from peep.revision.audit import audits_frozen_writes
from peep.shared.actors import ActorKind
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

CORE_CANDIDATE = "CORE_CANDIDATE"          # candidate cores of the G-10 search are not design parts (OI-101)


# ------------------------------------------------------------------ result types
@dataclass(frozen=True)
class AlternateInfo:
    id: UUID
    line_id: UUID
    component_revision_id: UUID
    component: str
    scope: str
    status: str
    approval_record_id: UUID | None
    impact_review_ref: str | None
    proposal_id: UUID | None
    part_approval: str
    lifecycle: str


@dataclass(frozen=True)
class LineInfo:
    id: UUID
    item_path: str
    item_type: str
    component_revision_id: UUID
    component: str
    quantity: str
    unit: str
    quantity_rule: str
    quantity_factor: int
    formula_ref: dict[str, Any] | None
    source: str
    assignment_path: str | None
    note: str | None
    effectivity: dict[str, Any] | None           # {"predicate": AST, "truth": "T"|"F"|"U"|"E"}
    alternates: tuple[AlternateInfo, ...]
    part_approval: str
    lifecycle: str
    lifecycle_since: str | None
    fixture: bool


@dataclass(frozen=True)
class ItemInfo:
    id: UUID
    item_path: str
    item_type: str
    parent_path: str | None


@dataclass(frozen=True)
class BomInfo:
    id: UUID
    revision_id: UUID
    kind: str
    root_path: str
    inputs_hash: str
    stale: bool
    stale_reasons: tuple[str, ...]
    generated_at: Any
    items: tuple[ItemInfo, ...]
    lines: tuple[LineInfo, ...]


@dataclass(frozen=True)
class BomSummary:
    id: UUID
    kind: str
    root_path: str
    line_count: int
    stale: bool


@dataclass(frozen=True)
class ProposalInfo:
    id: UUID
    item_path: str
    component: str
    alternate_component: str
    scope: str
    rationale: str
    proposed_by: UUID
    proposed_by_kind: str


@dataclass(frozen=True)
class WaiverInfo:
    id: UUID
    component_revision_id: UUID
    component: str
    reason: str
    approver_id: UUID


@dataclass(frozen=True)
class SnapshotInfo:
    id: UUID
    label: str
    provider: str
    retrieved_at: Any
    currency: str
    fixture: bool
    source_sha256: str
    upload_ref: str | None
    parts: int
    unmatched: tuple[str, ...]


@dataclass
class ValidationReport:
    revision_id: UUID
    kind: str
    stale: bool
    blocks_release: bool
    findings: list[R.Finding] = field(default_factory=list)


@dataclass
class DiffReport:
    revision_a: UUID
    revision_b: UUID
    kind: str
    changes: list[dict[str, Any]]
    cost: dict[str, Any] | None
    impact: list[dict[str, Any]]


def _check_kind(kind: str, *, generate: bool = False) -> None:
    if kind not in ("ENGINEERING", "PROTOTYPE", "RELEASED", "AS_BUILT"):
        raise PortError("REQ_SCHEMA_INVALID", "kind: ENGINEERING, PROTOTYPE, RELEASED or AS_BUILT",
                        details={"field": "kind"})
    if generate and kind not in R.KINDS_GENERATED:
        raise PortError("STATUS_NOT_PERMITTED", f"a {kind} BOM is not generated here: RELEASED is generated at release "
                        "(S9-REL), AS_BUILT comes later (card B-3, A-71)", details={"status": kind})


def _not_ai(ctx: CallContext, what: str) -> None:
    if ctx.actor.kind == ActorKind.AI:
        raise PortError("STATUS_NOT_PERMITTED", f"an AI actor cannot {what}; it may only propose (N-01)",
                        details={"status": "WRITE", "actor_kind": "AI"})


def _person(ctx: CallContext, what: str) -> None:
    if ctx.actor.kind != ActorKind.USER:
        raise PortError("STATUS_NOT_PERMITTED", f"only a person can {what} (H.7, T-BOM-10); a {ctx.actor.kind.value} "
                        "actor may only propose", details={"status": "APPROVE", "actor_kind": ctx.actor.kind.value})


def _ancestors(path: str) -> list[str]:
    parts = path.split("/")
    return ["/".join(parts[:i]) for i in range(1, len(parts) + 1)]


class BomServiceImpl:
    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_bom", self.tenant)

    # ------------------------------------------------------------------ edit gate
    @staticmethod
    def _gate(c, ctx: CallContext, revision: UUID, what: str, *, author: bool = True) -> None:
        """AI refused, DRAFT only (REVISION_FROZEN / REVISION_NOT_EDITABLE), AUTHOR in Mode B, N-115 check. An alternate
        approval passes ``author=False``: in Mode B it needs APPROVER instead (A-84, ``_mode_b_approver``)."""
        _not_ai(ctx, what)
        with as_module(c, "peep_wp2"):
            wp2.require_draft(c, revision)
            if author:
                wp2.require_author(c, revision, ctx.actor.id, "editing the BOM")
            wp2.claim_edit(c, revision, ctx.expected_version)

    def _mode_b_approver(self, c, ctx: CallContext, revision: UUID, what: str) -> bool:
        """A-84, A-85: in Mode B (the revision applies the Mode B rules) the actor holds APPROVER and is recorded as a person
        (A-26), the same role path as the other Mode B approvals (``rbac.require_role`` / ``require_person``). Returns
        whether Mode B applies; Mode A is not checked. The database refuses the same (bom.tr_modeb_approver)."""
        with as_module(c, "peep_wp2"):
            mode_b = wp2_trace.revision_mode_b(c, self.tenant, revision)
        if mode_b:
            rbac.require_role(c, self.tenant, ctx.actor.id, ("APPROVER",), what)
            rbac.require_person(c, ctx.actor.id, what)
        return mode_b

    @staticmethod
    def _unapprove_alternates(c, line: UUID) -> None:
        """A-86: the main part of a line changed, so the approvals of its alternates (given for "X instead of the old
        part") lapse. The alternates stay, UNAPPROVED; the approval records stay as history (insert-only)."""
        c.execute("UPDATE bom.bom_alternate SET status = 'UNAPPROVED', approval_record_id = NULL "
                  "WHERE bom_line_id = %s AND status = 'APPROVED'", (line,))

    @staticmethod
    def _known(c, revision: UUID) -> str:
        with as_module(c, "peep_wp2"):
            state = wp2.revision_state(c, revision)
        if state is None:
            raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
        return state

    # ------------------------------------------------------------------ MM-08.01 generator
    @audits_frozen_writes()
    def generate(self, ctx: CallContext, revision: UUID, kind: str) -> tuple[BomInfo, bool]:
        """``generate_bom(revision, kind)`` (I-14): derive the BOM of ``kind`` from the revision's component
        assignments. Regenerating keeps manual lines, effectivity and alternates of lines that stay; the ASSIGNMENT
        lines follow the assignments. Returns (the BOM, created)."""
        ctx.with_budget(30).check("generate_bom")
        _check_kind(kind, generate=True)
        with self._uow() as c:
            self._gate(c, ctx, revision, "generate a BOM")
            assigns = self._assignments(c, revision)
            if not assigns:
                raise PortError("BOM_NO_ASSIGNMENTS", f"revision {revision} has no component assignment; a BOM is "
                                "generated from assignments (H.1)", details={"revision": str(revision)})
            parts = self._parts(c, {a.component_revision_id for a in assigns})
            if kind == "PROTOTYPE":
                bad = sorted(parts[a.component_revision_id].reference for a in assigns
                             if parts[a.component_revision_id].approval != "APPROVED_FOR_DESIGN")
                if bad:
                    raise PortError("COMPONENT_NOT_APPROVED", f"a PROTOTYPE BOM takes only APPROVED_FOR_DESIGN component "
                                    f"revisions (MM-08.01); not approved: {', '.join(bad[:5])}",
                                    details={"components": bad[:20], "kind": kind})
            for a in assigns:
                if parts[a.component_revision_id].state != "LOCKED":
                    raise PortError("COMPONENT_REVISION_OPEN", f"component revision "
                                    f"{parts[a.component_revision_id].reference} is not LOCKED")
            root = assigns[0].path.split("/")[0]
            row = c.execute("SELECT id FROM bom.bom WHERE design_revision_id = %s AND bom_kind = %s FOR UPDATE",
                            (revision, kind)).fetchone()
            created = row is None
            if created:
                bom_id = uuid.uuid4()
                c.execute("INSERT INTO bom.bom (tenant_id, id, design_revision_id, bom_kind, root_path, inputs_hash, "
                          "generated_by) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, bom_id, revision, kind, root, "0" * 64, ctx.actor.id))
            else:
                bom_id = row[0]
                c.execute("UPDATE bom.bom SET root_path = %s, generated_by = %s, generated_at = now() WHERE id = %s",
                          (root, ctx.actor.id, bom_id))
            self._sync_assignment_lines(c, revision, bom_id, assigns, parts, root)
            self._refresh_formulas(c, revision, bom_id, parts)
            self._prune_items(c, revision, bom_id)
            c.execute("UPDATE bom.bom SET inputs_hash = %s WHERE id = %s",
                      (self._fingerprint(c, revision, bom_id, assigns, parts), bom_id))
            return self._load(c, revision, kind), created

    def _assignments(self, c, revision: UUID) -> list:
        with as_module(c, "peep_wp4a"):
            rows = wp4a_port.assignments(c, revision)
        return [a for a in rows if a.component_role != CORE_CANDIDATE]          # OI-101

    @staticmethod
    def _parts(c, ids: set[UUID]) -> dict[UUID, comp_port.PartView]:
        with as_module(c, "peep_wp6"):
            parts = comp_port.part_views(c, sorted(ids, key=str))
        missing = ids - set(parts)
        if missing:
            first = min(missing, key=str)
            raise PortError("RESOURCE_NOT_FOUND", f"component revision {first} not found",
                            details={"kind": "component revision", "id": str(first)})
        return parts

    def _sync_assignment_lines(self, c, revision: UUID, bom_id: UUID, assigns: list, parts: dict, root: str) -> None:
        wanted = {a.path: a for a in assigns}
        have = {r[1]: r for r in c.execute(
            "SELECT l.id, l.assignment_path, l.component_revision_id, l.quantity_factor, i.item_path "
            "FROM bom.bom_line l JOIN bom.bom_item i ON i.id = l.bom_item_id WHERE l.bom_id = %s AND l.source = 'ASSIGNMENT'",
            (bom_id,)).fetchall()}
        for path in sorted(set(have) - set(wanted)):
            c.execute("DELETE FROM bom.bom_line WHERE id = %s", (have[path][0],))
        items = self._items_by_path(c, bom_id)
        manual_paths = {r[0] for r in c.execute(
            "SELECT i.item_path FROM bom.bom_line l JOIN bom.bom_item i ON i.id = l.bom_item_id "
            "WHERE l.bom_id = %s AND l.source = 'MANUAL'", (bom_id,)).fetchall()}
        for path in sorted({p for a in assigns for p in _ancestors(a.path)} | manual_paths, key=lambda p: (p.count("/"), p)):
            if path not in items:
                leaf = path in wanted
                kind = "ASSEMBLY" if path == root else "PART" if leaf else "SUBASSEMBLY"
                parent = None if path == root else items[path.rsplit("/", 1)[0]]
                iid = uuid.uuid4()
                c.execute("INSERT INTO bom.bom_item (tenant_id, id, bom_id, design_revision_id, parent_item_id, "
                          "item_type, item_path) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, iid, bom_id, revision, parent, kind, path))
                items[path] = iid
        for path in sorted(wanted):
            a = wanted[path]
            if path in have:
                lid, _, old_comp, factor, _ip = have[path]
            else:
                lid, factor = None, 1
            qty = R.per_parallel_count(a.multiplicity, factor)
            if lid is None:
                c.execute("INSERT INTO bom.bom_line (tenant_id, id, bom_id, design_revision_id, bom_item_id, "
                          "component_revision_id, quantity, quantity_unit, quantity_rule, quantity_factor, source, "
                          "assignment_path) VALUES (%s,%s,%s,%s,%s,%s,%s,'EA','PER_PARALLEL_COUNT',1,'ASSIGNMENT',%s)",
                          (self.tenant, uuid.uuid4(), bom_id, revision, items[path], a.component_revision_id, qty, path))
            else:
                self._guard_duplicate(c, items[path], a.component_revision_id, lid)
                c.execute("UPDATE bom.bom_line SET component_revision_id = %s, quantity = %s WHERE id = %s",
                          (a.component_revision_id, qty, lid))
                if old_comp != a.component_revision_id:
                    self._unapprove_alternates(c, lid)                                                    # A-86

    @staticmethod
    def _guard_duplicate(c, item: UUID, component: UUID, line: UUID | None) -> None:
        if c.execute("SELECT 1 FROM bom.bom_line WHERE bom_item_id = %s AND component_revision_id = %s AND id IS DISTINCT "
                     "FROM %s", (item, component, line)).fetchone():
            raise PortError("RESOURCE_EXISTS", "the item already has a line for this component revision "
                            "(one line per component revision and item, MM-08.01)", details={"kind": "bom line"})

    @staticmethod
    def _items_by_path(c, bom_id: UUID) -> dict[str, UUID]:
        return {r[0]: r[1] for r in c.execute("SELECT item_path, id FROM bom.bom_item WHERE bom_id = %s", (bom_id,))}

    @staticmethod
    def _prune_items(c, revision: UUID, bom_id: UUID) -> None:
        """Drop items that carry no line and no child item (deepest first); the root stays."""
        while True:
            gone = c.execute(
                "DELETE FROM bom.bom_item i WHERE i.bom_id = %s AND i.parent_item_id IS NOT NULL AND NOT EXISTS ("
                "SELECT 1 FROM bom.bom_line l WHERE l.bom_item_id = i.id) AND NOT EXISTS ("
                "SELECT 1 FROM bom.bom_item k WHERE k.parent_item_id = i.id) RETURNING 1", (bom_id,)).fetchall()
            if not gone:
                return

    def _refresh_formulas(self, c, revision: UUID, bom_id: UUID, parts: dict) -> None:
        for lid, ref, unit, factor in c.execute(
                "SELECT id, formula_ref, quantity_unit, quantity_factor FROM bom.bom_line WHERE bom_id = %s "
                "AND quantity_rule = 'FORMULA_REF' ORDER BY id", (bom_id,)).fetchall():
            qty = R.formula_quantity(self._output(c, revision, ref), ref, factor, unit)
            c.execute("UPDATE bom.bom_line SET quantity = %s WHERE id = %s", (qty, lid))

    @staticmethod
    def _output(c, revision: UUID, ref: dict[str, Any]) -> dict[str, Any] | None:
        with as_module(c, "peep_wp5"):
            return wp5_port.latest_output(c, revision, ref["binding_key"], ref["output"], ref["context_key"])

    def _fingerprint(self, c, revision: UUID, bom_id: UUID, assigns: list, parts: dict) -> str:
        formulas = []
        for ref in (r[0] for r in c.execute("SELECT formula_ref FROM bom.bom_line WHERE bom_id = %s AND quantity_rule = "
                                            "'FORMULA_REF' ORDER BY id", (bom_id,)).fetchall()):
            out = self._output(c, revision, ref)
            formulas.append([ref, None if out is None else [out["value"], out["status"]]])
        return sha256_hex({"assignments": [[a.path, parts[a.component_revision_id].reference,
                                            parts[a.component_revision_id].content_hash, a.multiplicity]
                                           for a in sorted(assigns, key=lambda x: x.path)],
                           "formulas": sorted(formulas, key=lambda f: repr(f))})

    # ------------------------------------------------------------------ reads
    def list_boms(self, ctx: CallContext, revision: UUID) -> list[BomSummary]:
        ctx.with_budget(10).check("list_boms")
        with self._uow() as c:
            self._known(c, revision)
            out = []
            for kind in ("ENGINEERING", "PROTOTYPE", "RELEASED", "AS_BUILT"):
                if c.execute("SELECT 1 FROM bom.bom WHERE design_revision_id = %s AND bom_kind = %s",
                             (revision, kind)).fetchone():
                    b = self._load(c, revision, kind)
                    out.append(BomSummary(b.id, kind, b.root_path, len(b.lines), b.stale))
            return out

    def get(self, ctx: CallContext, revision: UUID, kind: str) -> BomInfo:
        ctx.with_budget(10).check("get_bom")
        _check_kind(kind)
        with self._uow() as c:
            self._known(c, revision)
            return self._load(c, revision, kind)

    def _load(self, c, revision: UUID, kind: str, *, as_of=None) -> BomInfo:
        b = c.execute("SELECT id, root_path, inputs_hash, generated_at FROM bom.bom WHERE design_revision_id = %s "
                      "AND bom_kind = %s", (revision, kind)).fetchone()
        if b is None:
            raise PortError("RESOURCE_NOT_FOUND", f"revision {revision} has no {kind} BOM; generate it first",
                            details={"kind": f"{kind} BOM", "id": str(revision)})
        bom_id, root, stored, at = b
        items = [ItemInfo(r[0], r[1], r[2], r[3]) for r in c.execute(
            "SELECT i.id, i.item_path, i.item_type, p.item_path FROM bom.bom_item i LEFT JOIN bom.bom_item p "
            "ON p.id = i.parent_item_id WHERE i.bom_id = %s ORDER BY i.item_path", (bom_id,)).fetchall()]
        rows = c.execute(
            "SELECT l.id, i.item_path, i.item_type, l.component_revision_id, l.quantity, l.quantity_unit, l.quantity_rule, "
            "l.quantity_factor, l.formula_ref, l.source, l.assignment_path, l.note, e.predicate FROM bom.bom_line l "
            "JOIN bom.bom_item i ON i.id = l.bom_item_id LEFT JOIN bom.bom_effectivity e ON e.bom_line_id = l.id "
            "WHERE l.bom_id = %s", (bom_id,)).fetchall()
        alts = c.execute("SELECT id, bom_line_id, alternate_component_revision_id, scope, status, approval_record_id, "
                         "impact_review_ref, proposal_id FROM bom.bom_alternate WHERE bom_id = %s", (bom_id,)).fetchall()
        ids = {r[3] for r in rows} | {a[2] for a in alts}
        with as_module(c, "peep_wp6"):
            parts = comp_port.part_views(c, sorted(ids, key=str), as_of)
        with as_module(c, "peep_wp3"):
            cfg_by_id = wp3_config.stage_configurations(c, revision)
        with as_module(c, "peep_wp4a"):
            paths = wp4a_port.object_paths(c, revision, list(cfg_by_id))
        cfg = {paths[i]: v for i, v in cfg_by_id.items() if i in paths}
        by_line: dict[UUID, list[AlternateInfo]] = {}
        for a in alts:
            p = parts[a[2]]
            by_line.setdefault(a[1], []).append(AlternateInfo(a[0], a[1], a[2], p.reference, a[3], a[4], a[5], a[6], a[7],
                                                              p.approval, p.lifecycle))
        lines = []
        for r in rows:
            p = parts[r[3]]
            eff = None if r[12] is None else {"predicate": r[12], "truth": R.evaluate_effectivity(r[12], cfg)}
            lines.append(LineInfo(
                r[0], r[1], r[2], r[3], p.reference, format(r[4].normalize(), "f") if r[4] != r[4].to_integral_value()
                else str(int(r[4])), r[5], r[6], r[7], r[8], r[9], r[10], r[11], eff,
                tuple(sorted(by_line.get(r[0], []), key=lambda x: x.component)), p.approval, p.lifecycle,
                p.lifecycle_since, p.fixture))
        lines.sort(key=lambda x: (x.item_path, x.component))
        reasons = self._stale_reasons(c, revision, bom_id, lines, stored)
        return BomInfo(bom_id, revision, kind, root, stored, bool(reasons), tuple(reasons), at, tuple(items), tuple(lines))

    def _stale_reasons(self, c, revision: UUID, bom_id: UUID, lines: list[LineInfo], stored: str) -> list[str]:
        """What changed since the generator read the revision (P3): assignments added, removed or changed, a changed
        component content, a changed formula output. Empty when the fingerprint is the stored one."""
        assigns = self._assignments(c, revision)
        parts = self._parts(c, {a.component_revision_id for a in assigns})
        if self._fingerprint(c, revision, bom_id, assigns, parts) == stored:
            return []
        reasons = []
        mine = {ln.assignment_path: ln for ln in lines if ln.source == "ASSIGNMENT"}
        for a in sorted(assigns, key=lambda x: x.path):
            ln = mine.get(a.path)
            if ln is None:
                reasons.append(f"assignment {a.path} is not in the BOM")
            elif ln.component_revision_id != a.component_revision_id:
                reasons.append(f"assignment {a.path} now names {parts[a.component_revision_id].reference}, the BOM line "
                               f"has {ln.component}")
            elif ln.quantity_rule == "PER_PARALLEL_COUNT" and Decimal(ln.quantity) != a.multiplicity * ln.quantity_factor:
                reasons.append(f"assignment {a.path} has multiplicity {a.multiplicity}, the BOM line has {ln.quantity}")
        have = {a.path for a in assigns}
        reasons += [f"BOM line at {p} has no assignment any more" for p in sorted(set(mine) - have)]
        return reasons or ["the inputs of the generator changed (component content or a method output)"]

    # ------------------------------------------------------------------ manual lines (MM-08.01, H.8)
    @audits_frozen_writes()
    def add_line(self, ctx: CallContext, revision: UUID, kind: str, item_path: str, component: UUID, rule: str,
                 quantity: Any, unit: str, formula_ref: dict[str, Any] | None = None, factor: int = 1,
                 note: str | None = None) -> LineInfo:
        """A MANUAL line (a heatsink, a fastener) at an existing item or at a new item whose parent exists. Rule FIXED
        (quantity given) or FORMULA_REF (a stored method output; PER_REFDES waits for S6-BOMSCH)."""
        ctx.with_budget(10).check("add_bom_line")
        _check_kind(kind, generate=True)
        if rule == "PER_REFDES":
            raise PortError("STATUS_NOT_PERMITTED", "PER_REFDES comes with the schematic source (S6-BOMSCH)",
                            details={"status": "PER_REFDES"})
        if rule == "PER_PARALLEL_COUNT":
            raise PortError("REQ_SCHEMA_INVALID", "PER_PARALLEL_COUNT lines are generated from assignments; a manual line "
                            "is FIXED or FORMULA_REF", details={"field": "quantity_rule"})
        if rule not in ("FIXED", "FORMULA_REF"):
            raise PortError("REQ_SCHEMA_INVALID", "quantity_rule: FIXED or FORMULA_REF", details={"field": "quantity_rule"})
        factor = R.factor_of(factor)
        if not isinstance(item_path, str) or not 1 <= len(item_path) <= 500 or item_path.strip("/") != item_path:
            raise PortError("REQ_SCHEMA_INVALID", "item_path: a path of 1 to 500 characters", details={"field": "item_path"})
        note = self._note(note)
        with self._uow() as c:
            self._gate(c, ctx, revision, "edit the BOM")
            bom_id, _root = self._bom_row(c, revision, kind)
            self._lockable(c, component)
            if rule == "FIXED":
                qty = R.decimal_of(quantity, "quantity")
                ref = None
            else:
                ref = self._formula_ref(formula_ref)
                qty = R.formula_quantity(self._output(c, revision, ref), ref, factor, unit)
            R.check_unit_count(qty, unit)
            items = self._items_by_path(c, bom_id)
            if item_path not in items:
                parent = item_path.rsplit("/", 1)[0] if "/" in item_path else None
                if parent is None or parent not in items:
                    raise PortError("PATH_NOT_FOUND", f"{item_path}: the item and its parent are not in the BOM; a new "
                                    "item needs an existing parent", details={"element_path": item_path})
                iid = uuid.uuid4()
                c.execute("INSERT INTO bom.bom_item (tenant_id, id, bom_id, design_revision_id, parent_item_id, "
                          "item_type, item_path) VALUES (%s,%s,%s,%s,%s,'PART',%s)",
                          (self.tenant, iid, bom_id, revision, items[parent], item_path))
                items[item_path] = iid
            self._guard_duplicate(c, items[item_path], component, None)
            lid = uuid.uuid4()
            c.execute("INSERT INTO bom.bom_line (tenant_id, id, bom_id, design_revision_id, bom_item_id, "
                      "component_revision_id, quantity, quantity_unit, quantity_rule, quantity_factor, formula_ref, source, "
                      "note) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'MANUAL',%s)",
                      (self.tenant, lid, bom_id, revision, items[item_path], component, qty, unit, rule, factor,
                       None if ref is None else Jsonb(ref), note))
            return self._line(c, revision, kind, lid)

    @staticmethod
    def _note(note: Any) -> str | None:
        if note is None:
            return None
        if not isinstance(note, str) or not 1 <= len(note) <= 500:
            raise PortError("REQ_SCHEMA_INVALID", "note: 1 to 500 characters", details={"field": "note"})
        return note

    @staticmethod
    def _formula_ref(raw: Any) -> dict[str, Any]:
        keys = ("binding_key", "output", "context_key")
        if not isinstance(raw, dict) or set(raw) != set(keys) or not all(isinstance(raw[k], str) and 1 <= len(raw[k]) <= 300
                                                                         for k in keys):
            raise PortError("REQ_SCHEMA_INVALID", "formula_ref: {binding_key, output, context_key} as in a run's output "
                            "(for example \"sys/dclink[1]::DC_LINK_RIPPLE_CURRENT\", an output name, DESIGN_WIDE)",
                            details={"field": "formula_ref"})
        return {k: raw[k] for k in keys}

    @staticmethod
    def _lockable(c, component: UUID) -> comp_port.PartView:
        with as_module(c, "peep_wp6"):
            parts = comp_port.part_views(c, [component])
        if component not in parts:
            raise PortError("RESOURCE_NOT_FOUND", f"component revision {component} not found",
                            details={"kind": "component revision", "id": str(component)})
        if parts[component].state != "LOCKED":
            raise PortError("COMPONENT_REVISION_OPEN", f"component revision {parts[component].reference} is OPEN; lock it "
                            "first so its content hash is fixed (I-10)", details={"revision": str(component)})
        return parts[component]

    @staticmethod
    def _bom_row(c, revision: UUID, kind: str) -> tuple[UUID, str]:
        r = c.execute("SELECT id, root_path FROM bom.bom WHERE design_revision_id = %s AND bom_kind = %s FOR UPDATE",
                      (revision, kind)).fetchone()
        if r is None:
            raise PortError("RESOURCE_NOT_FOUND", f"revision {revision} has no {kind} BOM; generate it first",
                            details={"kind": f"{kind} BOM", "id": str(revision)})
        return r

    def _line_row(self, c, revision: UUID, line: UUID) -> tuple:
        r = c.execute("SELECT l.id, l.bom_id, b.bom_kind, l.source, l.quantity_rule, l.quantity_unit, l.quantity_factor, "
                      "l.formula_ref, l.assignment_path, l.component_revision_id, l.bom_item_id FROM bom.bom_line l "
                      "JOIN bom.bom b ON b.id = l.bom_id WHERE l.id = %s AND l.design_revision_id = %s FOR UPDATE OF l",
                      (line, revision)).fetchone()
        if r is None:
            raise PortError("RESOURCE_NOT_FOUND", f"BOM line {line} not found in revision {revision}",
                            details={"kind": "bom line", "id": str(line)})
        return r

    def _line(self, c, revision: UUID, kind: str, line: UUID) -> LineInfo:
        return next(x for x in self._load(c, revision, kind).lines if x.id == line)

    @audits_frozen_writes()
    def update_line(self, ctx: CallContext, revision: UUID, line: UUID, changes: dict[str, Any]) -> LineInfo:
        """Change ``quantity`` (a FIXED line), ``quantity_factor``, ``component_revision_id`` (a MANUAL line) or
        ``note``. An ASSIGNMENT line follows its assignment: change the assignment, then regenerate."""
        ctx.with_budget(10).check("update_bom_line")
        allowed = {"quantity", "quantity_factor", "component_revision_id", "note"}
        if not isinstance(changes, dict) or not changes or set(changes) - allowed:
            raise PortError("REQ_SCHEMA_INVALID", f"changes: one or more of {', '.join(sorted(allowed))}",
                            details={"field": "changes"})
        with self._uow() as c:
            self._gate(c, ctx, revision, "edit the BOM")
            lid, _bom, kind, source, rule, unit, factor, ref, apath, old_comp, item = self._line_row(c, revision, line)
            if "note" in changes:
                c.execute("UPDATE bom.bom_line SET note = %s WHERE id = %s", (self._note(changes["note"]), lid))
            if "component_revision_id" in changes:
                if source != "MANUAL":
                    raise PortError("STATUS_NOT_PERMITTED", "the component of an ASSIGNMENT line is the assignment's; "
                                    "assign another component revision and regenerate", details={"status": source})
                new = changes["component_revision_id"]
                if not isinstance(new, UUID):
                    raise PortError("REQ_SCHEMA_INVALID", "component_revision_id: a UUID",
                                    details={"field": "component_revision_id"})
                self._lockable(c, new)
                self._guard_duplicate(c, item, new, lid)
                c.execute("UPDATE bom.bom_line SET component_revision_id = %s WHERE id = %s", (new, lid))
                if new != old_comp:
                    self._unapprove_alternates(c, lid)                                                    # A-86
            if "quantity_factor" in changes:
                factor = R.factor_of(changes["quantity_factor"])
                c.execute("UPDATE bom.bom_line SET quantity_factor = %s WHERE id = %s", (factor, lid))
            if "quantity" in changes:
                if rule != "FIXED":
                    raise PortError("STATUS_NOT_PERMITTED", f"the quantity of a {rule} line is derived; a FIXED line is "
                                    "set directly", details={"status": rule})
                q = R.decimal_of(changes["quantity"], "quantity")
                R.check_unit_count(q, unit)
                c.execute("UPDATE bom.bom_line SET quantity = %s WHERE id = %s", (q, lid))
            elif "quantity_factor" in changes and rule == "PER_PARALLEL_COUNT":
                a = next((x for x in self._assignments(c, revision) if x.path == apath), None)
                if a is None:
                    raise PortError("BOM_QUANTITY_UNKNOWN", f"the assignment at {apath} no longer exists; regenerate",
                                    details={"rule": rule})
                c.execute("UPDATE bom.bom_line SET quantity = %s WHERE id = %s", (R.per_parallel_count(a.multiplicity, factor), lid))
            elif "quantity_factor" in changes and rule == "FORMULA_REF":
                q = R.formula_quantity(self._output(c, revision, ref), ref, factor, unit)
                c.execute("UPDATE bom.bom_line SET quantity = %s WHERE id = %s", (q, lid))
            elif "quantity_factor" in changes:
                raise PortError("STATUS_NOT_PERMITTED", "a FIXED line has no factor; set its quantity",
                                details={"status": rule})
            return self._line(c, revision, kind, lid)

    @audits_frozen_writes()
    def delete_line(self, ctx: CallContext, revision: UUID, line: UUID) -> None:
        ctx.with_budget(10).check("delete_bom_line")
        with self._uow() as c:
            self._gate(c, ctx, revision, "edit the BOM")
            lid, bom_id, _kind, source, *_ = self._line_row(c, revision, line)
            if source != "MANUAL":
                raise PortError("STATUS_NOT_PERMITTED", "an ASSIGNMENT line follows its assignment: remove the assignment "
                                "and regenerate", details={"status": source})
            c.execute("DELETE FROM bom.bom_line WHERE id = %s", (lid,))
            self._prune_items(c, revision, bom_id)

    # ------------------------------------------------------------------ MM-08.02 effectivity
    @audits_frozen_writes()
    def set_effectivity(self, ctx: CallContext, revision: UUID, line: UUID, predicate: Any) -> LineInfo:
        ctx.with_budget(10).check("set_effectivity")
        ast = R.check_predicate(predicate)
        with self._uow() as c:
            self._gate(c, ctx, revision, "edit the BOM")
            lid, bom_id, kind, *_ = self._line_row(c, revision, line)
            c.execute("INSERT INTO bom.bom_effectivity (tenant_id, bom_line_id, bom_id, design_revision_id, predicate) "
                      "VALUES (%s,%s,%s,%s,%s) ON CONFLICT (bom_line_id) DO UPDATE SET predicate = EXCLUDED.predicate",
                      (self.tenant, lid, bom_id, revision, Jsonb(ast)))
            return self._line(c, revision, kind, lid)

    @audits_frozen_writes()
    def clear_effectivity(self, ctx: CallContext, revision: UUID, line: UUID) -> LineInfo:
        ctx.with_budget(10).check("clear_effectivity")
        with self._uow() as c:
            self._gate(c, ctx, revision, "edit the BOM")
            lid, _bom, kind, *_ = self._line_row(c, revision, line)
            c.execute("DELETE FROM bom.bom_effectivity WHERE bom_line_id = %s", (lid,))
            return self._line(c, revision, kind, lid)

    # ------------------------------------------------------------------ MM-08.03 alternates
    def propose_alternate(self, ctx: CallContext, revision: UUID, line: UUID, alternate: UUID, scope: str,
                          rationale: str) -> ProposalInfo:
        """Any actor, an AI included, may propose an alternate; the proposal is a RECORD, never part of the BOM and
        never an approval (N-01, T-BOM-10)."""
        ctx.with_budget(10).check("propose_alternate")
        if scope not in R.SCOPES:
            raise PortError("REQ_SCHEMA_INVALID", "scope: ALL or VARIANT", details={"field": "scope"})
        if not isinstance(rationale, str) or not 1 <= len(rationale.strip()) <= 2000:
            raise PortError("STATUS_NOT_PERMITTED", "a proposal needs a rationale (1 to 2000 characters)",
                            details={"status": "PROPOSE"})
        with self._uow() as c:
            self._known(c, revision)
            r = c.execute("SELECT i.item_path, l.component_revision_id FROM bom.bom_line l JOIN bom.bom_item i "
                          "ON i.id = l.bom_item_id WHERE l.id = %s AND l.design_revision_id = %s", (line, revision)).fetchone()
            if r is None:
                raise PortError("RESOURCE_NOT_FOUND", f"BOM line {line} not found in revision {revision}",
                                details={"kind": "bom line", "id": str(line)})
            if alternate == r[1]:
                raise PortError("REQ_SCHEMA_INVALID", "the alternate is the line's own component revision",
                                details={"field": "alternate_component_revision_id"})
            self._lockable(c, alternate)
            parts = self._parts(c, {alternate, r[1]})
            pid = uuid.uuid4()
            c.execute("INSERT INTO bom.alternate_proposal (tenant_id, id, design_revision_id, item_path, "
                      "component_revision_id, alternate_component_revision_id, scope, rationale, proposed_by, "
                      "proposed_by_kind) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, pid, revision, r[0], r[1], alternate, scope, rationale.strip(), ctx.actor.id,
                       ctx.actor.kind.value))
            return ProposalInfo(pid, r[0], parts[r[1]].reference, parts[alternate].reference, scope, rationale.strip(),
                                ctx.actor.id, ctx.actor.kind.value)

    def list_proposals(self, ctx: CallContext, revision: UUID) -> list[ProposalInfo]:
        ctx.with_budget(10).check("list_alternate_proposals")
        with self._uow() as c:
            self._known(c, revision)
            rows = c.execute("SELECT id, item_path, component_revision_id, alternate_component_revision_id, scope, "
                             "rationale, proposed_by, proposed_by_kind FROM bom.alternate_proposal "
                             "WHERE design_revision_id = %s ORDER BY created_at, id", (revision,)).fetchall()
            parts = self._parts(c, {r[2] for r in rows} | {r[3] for r in rows}) if rows else {}
            return [ProposalInfo(r[0], r[1], parts[r[2]].reference, parts[r[3]].reference, r[4], r[5], r[6], r[7])
                    for r in rows]

    @audits_frozen_writes()
    def add_alternate(self, ctx: CallContext, revision: UUID, line: UUID, alternate: UUID, scope: str = "ALL",
                      proposal: UUID | None = None) -> AlternateInfo:
        """A person enters an alternate of a line (status UNAPPROVED until ``approve_alternate``)."""
        ctx.with_budget(10).check("add_alternate")
        _person(ctx, "enter an alternate")
        if scope not in R.SCOPES:
            raise PortError("REQ_SCHEMA_INVALID", "scope: ALL or VARIANT", details={"field": "scope"})
        with self._uow() as c:
            self._gate(c, ctx, revision, "edit the BOM")
            lid, bom_id, _kind, _src, *_r = self._line_row(c, revision, line)
            comp = _r[-2]
            if alternate == comp:
                raise PortError("REQ_SCHEMA_INVALID", "the alternate is the line's own component revision",
                                details={"field": "alternate_component_revision_id"})
            self._lockable(c, alternate)
            if proposal is not None and not c.execute("SELECT 1 FROM bom.alternate_proposal WHERE id = %s AND "
                                                      "design_revision_id = %s", (proposal, revision)).fetchone():
                raise PortError("PROPOSAL_NOT_FOUND", f"proposal {proposal} not found in revision {revision}")
            if c.execute("SELECT 1 FROM bom.bom_alternate WHERE bom_line_id = %s AND alternate_component_revision_id = %s",
                         (lid, alternate)).fetchone():
                raise PortError("RESOURCE_EXISTS", "the line has this alternate already", details={"kind": "bom alternate"})
            aid = uuid.uuid4()
            c.execute("INSERT INTO bom.bom_alternate (tenant_id, id, bom_id, design_revision_id, bom_line_id, "
                      "alternate_component_revision_id, scope, proposal_id, added_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, aid, bom_id, revision, lid, alternate, scope, proposal, ctx.actor.id))
            return self._alternate(c, revision, aid)

    @audits_frozen_writes()
    def approve_alternate(self, ctx: CallContext, revision: UUID, alternate: UUID, impact_review: dict[str, Any],
                          impact_review_ref: str | None = None) -> AlternateInfo:
        """H.7: the approval of an alternate needs the five reviews (electrical, thermal, mechanical, firmware,
        compliance), each stated, and a person. An AI or service actor is refused (T-BOM-10)."""
        ctx.with_budget(10).check("approve_alternate")
        _person(ctx, "approve an alternate")
        if (not isinstance(impact_review, dict) or set(impact_review) != set(R.IMPACT_REVIEWS)
                or not all(isinstance(v, str) and 1 <= len(v.strip()) <= 500 for v in impact_review.values())):
            raise PortError("REQ_SCHEMA_INVALID", "impact_review: one statement (1 to 500 characters) each for "
                            f"{', '.join(R.IMPACT_REVIEWS)} (H.7, v2.3 §6.6)", details={"field": "impact_review"})
        if impact_review_ref is not None and (not isinstance(impact_review_ref, str)
                                              or not 1 <= len(impact_review_ref) <= 500):
            raise PortError("REQ_SCHEMA_INVALID", "impact_review_ref: 1 to 500 characters",
                            details={"field": "impact_review_ref"})
        with self._uow() as c:
            self._gate(c, ctx, revision, "edit the BOM", author=False)
            mode_b = self._mode_b_approver(c, ctx, revision, "approving a BOM alternate")                # A-84
            r = c.execute("SELECT a.id, a.status, a.scope, a.alternate_component_revision_id, a.bom_line_id, "
                          "l.component_revision_id, i.item_path, a.added_by FROM bom.bom_alternate a JOIN bom.bom_line l "
                          "ON l.id = a.bom_line_id JOIN bom.bom_item i ON i.id = l.bom_item_id "
                          "WHERE a.id = %s AND a.design_revision_id = %s FOR UPDATE OF a", (alternate, revision)).fetchone()
            if r is None:
                raise PortError("RESOURCE_NOT_FOUND", f"alternate {alternate} not found in revision {revision}",
                                details={"kind": "bom alternate", "id": str(alternate)})
            if r[1] == "APPROVED":
                raise PortError("RESOURCE_EXISTS", "the alternate is approved already", details={"kind": "approval"})
            if mode_b and r[7] == ctx.actor.id:
                raise PortError("REVIEW_INDEPENDENCE_VIOLATION", "in Mode B the member who added an alternate does not "
                                "approve it; another APPROVER does (A-84)", details={"rule": "adder is not the approver (A-84)"})
            rid = uuid.uuid4()
            c.execute("INSERT INTO bom.alternate_approval (tenant_id, id, design_revision_id, item_path, "
                      "component_revision_id, alternate_component_revision_id, scope, impact_review, approver_id, "
                      "approver_kind) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'USER')",
                      (self.tenant, rid, revision, r[6], r[5], r[3], r[2],
                       Jsonb({k: impact_review[k].strip() for k in R.IMPACT_REVIEWS}), ctx.actor.id))
            c.execute("UPDATE bom.bom_alternate SET status = 'APPROVED', approval_record_id = %s, impact_review_ref = %s "
                      "WHERE id = %s", (rid, impact_review_ref, alternate))
            return self._alternate(c, revision, alternate)

    @audits_frozen_writes()
    def delete_alternate(self, ctx: CallContext, revision: UUID, alternate: UUID) -> None:
        ctx.with_budget(10).check("delete_alternate")
        with self._uow() as c:
            self._gate(c, ctx, revision, "edit the BOM")
            if not c.execute("DELETE FROM bom.bom_alternate WHERE id = %s AND design_revision_id = %s RETURNING 1",
                             (alternate, revision)).fetchone():
                raise PortError("RESOURCE_NOT_FOUND", f"alternate {alternate} not found in revision {revision}",
                                details={"kind": "bom alternate", "id": str(alternate)})

    def _alternate(self, c, revision: UUID, alternate: UUID) -> AlternateInfo:
        kind = c.execute("SELECT b.bom_kind FROM bom.bom_alternate a JOIN bom.bom b ON b.id = a.bom_id WHERE a.id = %s",
                         (alternate,)).fetchone()[0]
        return next(a for ln in self._load(c, revision, kind).lines for a in ln.alternates if a.id == alternate)

    # ------------------------------------------------------------------ lifecycle waiver (T-BOM-04)
    def waive_lifecycle(self, ctx: CallContext, revision: UUID, component: UUID, reason: str) -> WaiverInfo:
        """A person waives LIFECYCLE_BLOCKED for one component revision of this design revision (H.10 "without
        waiver"); a record, insert-only."""
        ctx.with_budget(10).check("waive_lifecycle")
        _person(ctx, "waive a lifecycle block")
        if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 2000:
            raise PortError("REQ_SCHEMA_INVALID", "reason: 1 to 2000 characters", details={"field": "reason"})
        with self._uow() as c:
            self._known(c, revision)
            self._mode_b_approver(c, ctx, revision, "waiving a lifecycle block")                         # A-85
            part = self._parts(c, {component})[component]
            wid = uuid.uuid4()
            c.execute("INSERT INTO bom.lifecycle_waiver (tenant_id, id, design_revision_id, component_revision_id, reason, "
                      "approver_id, approver_kind) VALUES (%s,%s,%s,%s,%s,%s,'USER')",
                      (self.tenant, wid, revision, component, reason.strip(), ctx.actor.id))
            return WaiverInfo(wid, component, part.reference, reason.strip(), ctx.actor.id)

    def list_waivers(self, ctx: CallContext, revision: UUID) -> list[WaiverInfo]:
        ctx.with_budget(10).check("list_lifecycle_waivers")
        with self._uow() as c:
            self._known(c, revision)
            rows = c.execute("SELECT id, component_revision_id, reason, approver_id FROM bom.lifecycle_waiver "
                             "WHERE design_revision_id = %s ORDER BY decided_at, id", (revision,)).fetchall()
            parts = self._parts(c, {r[1] for r in rows}) if rows else {}
            return [WaiverInfo(r[0], r[1], parts[r[1]].reference, r[2], r[3]) for r in rows]

    # ------------------------------------------------------------------ MM-08.04 validator (H.10)
    def validate(self, ctx: CallContext, revision: UUID, kind: str) -> ValidationReport:
        """The validation rules of H.10 that need no schematic: ASSIGNMENT_NOT_IN_BOM, PART_NOT_APPROVED_FOR_DESIGN,
        LIFECYCLE_BLOCKED, ALTERNATE_UNAPPROVED, EFFECTIVITY_CONFLICT (and BOM_STALE, LIFECYCLE_UNKNOWN). Read-only;
        every finding says whether it blocks a release (the release itself is S9-REL)."""
        ctx.with_budget(30).check("validate_bom")
        _check_kind(kind)
        with self._uow() as c:
            self._known(c, revision)
            bom = self._load(c, revision, kind)
            assigns = self._assignments(c, revision)
            waived = {r[0] for r in c.execute("SELECT component_revision_id FROM bom.lifecycle_waiver "
                                              "WHERE design_revision_id = %s", (revision,)).fetchall()}
            parts = self._parts(c, {a.component_revision_id for a in assigns})
            lapsed: set[UUID] = set()
            with as_module(c, "peep_wp2"):
                mode_b = wp2_trace.revision_mode_b(c, self.tenant, revision)
            if mode_b:
                # PR-S6-BOM-028: a status is not enough in Mode B; the one rule decides, so a row changed behind the
                # service (another alternate part, another line, another main part) is not counted APPROVED
                lapsed = {r[0] for r in c.execute(
                    "SELECT id FROM bom.bom_alternate WHERE design_revision_id = %s AND status = 'APPROVED' AND "
                    "bom.alternate_approval_problem(tenant_id, approval_record_id, added_by, bom_line_id, "
                    "alternate_component_revision_id) IS NOT NULL", (revision,)).fetchall()}
        return self._report(revision, bom, assigns, parts, waived, lapsed)

    @staticmethod
    def _report(revision: UUID, bom: BomInfo, assigns: list, parts: dict, waived: set[UUID],
                lapsed: frozenset[UUID] | set[UUID] = frozenset()) -> ValidationReport:
        f: list[R.Finding] = []
        have = {ln.assignment_path for ln in bom.lines if ln.source == "ASSIGNMENT"}
        for a in assigns:
            if a.path not in have:
                f.append(R.Finding("ASSIGNMENT_NOT_IN_BOM", "ERROR", True, a.path,
                                   f"assignment {a.path} ({parts[a.component_revision_id].reference}) has no BOM line "
                                   "(H.10); regenerate the BOM", parts[a.component_revision_id].reference))
        if bom.stale:
            f.append(R.Finding("BOM_STALE", "ERROR", True, None,
                               "the BOM no longer matches the revision's inputs: " + "; ".join(bom.stale_reasons[:5])))
        def part_findings(ln: LineInfo, comp_id: UUID, ref: str, approval: str, life: str, *, alt: bool) -> None:
            what = f"alternate {ref} of {ln.component}" if alt else ref
            if approval != "APPROVED_FOR_DESIGN":
                f.append(R.Finding("PART_NOT_APPROVED_FOR_DESIGN", "ERROR", True, ln.item_path,
                                   f"{what} is not APPROVED_FOR_DESIGN (H.10; a RELEASED BOM needs it)", ref))
            if life == "OBSOLETE" and comp_id not in waived:
                f.append(R.Finding("LIFECYCLE_BLOCKED", "ERROR", True, ln.item_path,
                                   f"{what} is OBSOLETE and no approved waiver exists (H.10)", ref))
            elif life == "UNKNOWN":
                f.append(R.Finding("LIFECYCLE_UNKNOWN", "WARNING", False, ln.item_path,
                                   f"{what} has no lifecycle event; its status is UNKNOWN, not production (H.4)", ref))
        for ln in bom.lines:
            part_findings(ln, ln.component_revision_id, ln.component, ln.part_approval, ln.lifecycle, alt=False)
            for alt in ln.alternates:
                if alt.status != "APPROVED" or alt.id in lapsed:
                    f.append(R.Finding("ALTERNATE_UNAPPROVED", "ERROR", True, ln.item_path,
                                       f"alternate {alt.component} of {ln.component} has no approval record that meets "
                                       "the rules of this revision (H.10; A-84)" if alt.id in lapsed else
                                       f"alternate {alt.component} of {ln.component} has no approval record (H.10)",
                                       alt.component))
                part_findings(ln, alt.component_revision_id, alt.component, alt.part_approval, alt.lifecycle, alt=True)
            if ln.effectivity is not None and ln.effectivity["truth"] in ("U", "E"):
                f.append(R.Finding("EFFECTIVITY_CONFLICT", "ERROR", True, ln.item_path,
                                   f"the effectivity of {ln.component} at {ln.item_path} evaluates "
                                   f"{'UNKNOWN' if ln.effectivity['truth'] == 'U' else 'to an error'}: a configuration "
                                   "option it reads is not recorded (H.8)", ln.component))
        f.sort(key=R.finding_order)
        return ValidationReport(revision, bom.kind, bom.stale, any(x.blocks_release for x in f), f)

    # ------------------------------------------------------------------ MM-08.05 diff and cost
    def diff(self, ctx: CallContext, revision_a: UUID, revision_b: UUID, kind: str, snapshot: UUID | None = None,
             snapshot_b: UUID | None = None, build_quantity: int = 1) -> DiffReport:
        """``diff_bom(a, b)`` (I-14): ADDED, REMOVED, QTY_CHANGED, PART_CHANGED, ALTERNATE_CHANGED, EFFECTIVITY_CHANGED by
        (item path, refdes set). With a sourcing snapshot the cost delta is split into design change and price change
        (H.9, T-BOM-08). A PART_CHANGED line gets the impact query of Part P."""
        ctx.with_budget(30).check("diff_bom")
        _check_kind(kind)
        if isinstance(build_quantity, bool) or not isinstance(build_quantity, int) or not 1 <= build_quantity <= 1_000_000:
            raise PortError("REQ_SCHEMA_INVALID", "build_quantity: a whole number from 1 to 1000000",
                            details={"field": "build_quantity"})
        if snapshot is None and snapshot_b is not None:
            raise PortError("REQ_SCHEMA_INVALID", "snapshot_b needs snapshot", details={"field": "snapshot_b"})
        with self._uow() as c:
            self._known(c, revision_a)
            self._known(c, revision_b)
            bom_a, bom_b = self._load(c, revision_a, kind), self._load(c, revision_b, kind)
            va, vb = self._views(bom_a), self._views(bom_b)
            changes = R.diff_lines(va, vb)
            cost = None
            if snapshot is not None:
                cost = self._cost(c, bom_a, bom_b, snapshot, snapshot_b or snapshot, build_quantity)
            impact_specs = self._impact_specs(c, revision_b, [ch for ch in changes if ch.change == "PART_CHANGED"])
        rows = [{"change": ch.change, "item_path": ch.item_path, "refdes": list(ch.refdes), "detail": ch.detail,
                 "before": self._view_dict(ch.before), "after": self._view_dict(ch.after)} for ch in changes]
        return DiffReport(revision_a, revision_b, kind, rows, cost, self._impact(ctx, revision_b, impact_specs))

    @staticmethod
    def _view_dict(v: R.LineView | None) -> dict[str, Any] | None:
        if v is None:
            return None
        return {"component": v.component, "quantity": format(v.quantity, "f"), "unit": v.unit,
                "alternates": list(v.alternates), "effectivity": v.effectivity or None}

    @staticmethod
    def _views(bom: BomInfo) -> list[R.LineView]:
        import json
        return [R.LineView(ln.item_path, (), ln.component, str(ln.component_revision_id), Decimal(ln.quantity), ln.unit,
                           tuple(sorted(a.component for a in ln.alternates)),
                           "" if ln.effectivity is None else json.dumps(ln.effectivity["predicate"], sort_keys=True))
                for ln in bom.lines]

    def _cost(self, c, a: BomInfo, b: BomInfo, snap_a: UUID, snap_b: UUID, build: int) -> dict[str, Any]:
        snaps = {}
        for sid in {snap_a, snap_b}:
            r = c.execute("SELECT id, label, currency, retrieved_at, fixture FROM bom.sourcing_snapshot WHERE id = %s",
                          (sid,)).fetchone()
            if r is None:
                raise PortError("RESOURCE_NOT_FOUND", f"sourcing snapshot {sid} not found",
                                details={"kind": "sourcing snapshot", "id": str(sid)})
            snaps[sid] = r
        if snaps[snap_a][2] != snaps[snap_b][2]:
            raise PortError("REQ_SCHEMA_INVALID", "the two snapshots have different currencies; no delta is computed",
                            details={"field": "snapshot_b"})
        prices = {sid: {(r[0], r[1]): r[2] for r in c.execute(
            "SELECT manufacturer_key, mpn_normalised, price_breaks FROM bom.sourcing_price WHERE snapshot_id = %s",
            (sid,)).fetchall()} for sid in snaps}
        with as_module(c, "peep_wp6"):
            parts = comp_port.part_views(c, sorted({ln.component_revision_id for bm in (a, b) for ln in bm.lines}, key=str))

        def total(bm: BomInfo, sid: UUID) -> tuple[Decimal, list[str], list[str]]:
            tot, unpriced, undecided = Decimal(0), [], []
            for ln in bm.lines:
                if ln.effectivity is not None and ln.effectivity["truth"] != "T":
                    if ln.effectivity["truth"] != "F":          # F: not in this variant, no cost
                        undecided.append(f"{ln.item_path} {ln.component}")    # U / E: is it in? UNKNOWN is not F (LS-10)
                    continue
                p = parts[ln.component_revision_id]
                cost = R.line_cost(prices[sid].get((p.manufacturer, p.mpn_normalised)), Decimal(ln.quantity), build)
                if cost is None:
                    unpriced.append(f"{ln.item_path} {ln.component}")
                else:
                    tot += cost
            return tot, sorted(unpriced), sorted(undecided)
        ta_a, un_a, ne_a = total(a, snap_a)
        tb_b, un_b, ne_b = total(b, snap_b)
        ta_b, un_ab, _ = total(a, snap_b)
        complete = not (un_a or un_b or un_ab or ne_a or ne_b or a.stale or b.stale)     # a stale BOM is not the design
        cur = snaps[snap_a][2]
        out: dict[str, Any] = {
            "snapshot_a": str(snap_a), "snapshot_b": str(snap_b), "currency": cur, "build_quantity": build,
            "fixture": bool(snaps[snap_a][4] or snaps[snap_b][4]), "complete": complete,
            "unpriced_a": un_a, "unpriced_b": un_b, "not_evaluated_a": ne_a, "not_evaluated_b": ne_b,
            "stale_a": a.stale, "stale_b": b.stale,
            "total_a": format(ta_a, "f"), "total_b": format(tb_b, "f"), "delta": None,
            "design_change": None, "price_change": None}
        if complete:
            out["delta"] = format(tb_b - ta_a, "f")
            out["design_change"] = format(tb_b - ta_b, "f")      # same prices (snapshot b), other design
            out["price_change"] = format(ta_b - ta_a, "f")       # same design (a), other prices
        return out

    def _impact_specs(self, c, revision_b: UUID, part_changes: list) -> list[dict[str, Any]]:
        if not part_changes:
            return []
        with as_module(c, "peep_wp4a"):
            by_path = {a.path: a for a in wp4a_port.assignments(c, revision_b)}
        out = []
        for ch in part_changes:
            a = by_path.get(ch.item_path)
            if a is None:
                out.append({"item_path": ch.item_path, "definitions": []})
                continue
            with as_module(c, "peep_wp3"):
                defs = [d["key"] for d in wp3_port.read_through_definitions(c, a.object_type)]
            out.append({"item_path": ch.item_path, "definitions": defs})
        return out

    def _impact(self, ctx: CallContext, revision_b: UUID, specs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The impact query of Part P for every PART_CHANGED line: results of the new revision that read a datasheet value
        through the position (MM-05.09 read-through) and so would be stale. What this task cannot reach is named."""
        if not specs:
            return []
        from peep.analysis import impact as imp
        out = []
        for s in specs:
            entry: dict[str, Any] = {"item_path": s["item_path"], "read_through_definitions": s["definitions"],
                                     "would_stale_methods": [], "would_stale_rules": [],
                                     "analysis_completeness": "COMPLETE", "completeness": "PARTIAL",
                                     "note": None, "not_covered": dict(R.IMPACT_NOT_COVERED)}
            if s["definitions"]:
                changes = [imp.ChangeSpec(s["item_path"], d, "DESIGN_WIDE") for d in s["definitions"]]
                rep, would, _ = imp.ImpactServiceImpl(self.conn, self.tenant).preview(ctx, revision_b, lambda ch=changes: ch)
                entry["analysis_completeness"], entry["note"] = rep.completeness, rep.note
                entry["would_stale_methods"] = sorted({f"{k[0]}@{k[1]}" for rs in would.values() for k in rs.methods})
                entry["would_stale_rules"] = sorted({f"{k[0]}@{k[1]}" for rs in would.values() for k in rs.rules})
            else:
                entry["note"] = "the position reads no datasheet value through; nothing reaches a result"
            # PR-S6-BOM-008: the whole impact is complete only when nothing is left uncovered
            entry["completeness"] = "PARTIAL" if entry["not_covered"] else entry["analysis_completeness"]
            out.append(entry)
        return out

    # ------------------------------------------------------------------ MM-08.06 sourcing snapshot import
    def import_snapshot(self, ctx: CallContext, label: str, retrieved_at: Any, currency: str, fixture: bool, csv_text: str,
                        upload_ref: str | None = None) -> SnapshotInfo:
        ctx.with_budget(30).check("import_sourcing_snapshot")
        _not_ai(ctx, "import a sourcing snapshot")
        if not isinstance(label, str) or not 1 <= len(label.strip()) <= 120:
            raise PortError("REQ_SCHEMA_INVALID", "label: 1 to 120 characters", details={"field": "label"})
        if not isinstance(currency, str) or len(currency) != 3 or not currency.isalpha() or currency != currency.upper():
            raise PortError("REQ_SCHEMA_INVALID", "currency: a three-letter code such as EUR", details={"field": "currency"})
        if not isinstance(fixture, bool):
            raise PortError("REQ_SCHEMA_INVALID", "fixture: true for illustrative prices, false for real ones",
                            details={"field": "fixture"})
        if retrieved_at is None:
            raise PortError("REQ_SCHEMA_INVALID", "retrieved_at: when the prices were taken (a snapshot is time-stamped, H.9)",
                            details={"field": "retrieved_at"})
        if upload_ref is not None and (not isinstance(upload_ref, str) or not 1 <= len(upload_ref) <= 500):
            raise PortError("REQ_SCHEMA_INVALID", "upload_ref: 1 to 500 characters", details={"field": "upload_ref"})
        if not isinstance(csv_text, str):
            raise PortError("REQ_SCHEMA_INVALID", "csv: text", details={"field": "csv"})
        parts = R.parse_snapshot_csv(csv_text)
        with self._uow() as c:
            sid = uuid.uuid4()
            # ON CONFLICT waits for a concurrent insert of the same label and then gives nothing back: one caller wins,
            # the others get RESOURCE_EXISTS (PR-S6-BOM-005; the UNIQUE (tenant_id, label) is the lock)
            if c.execute("INSERT INTO bom.sourcing_snapshot (tenant_id, id, label, provider, retrieved_at, currency, "
                         "fixture, source_sha256, upload_ref, imported_by) VALUES (%s,%s,%s,'MANUAL_CSV',%s,%s,%s,%s,%s,%s) "
                         "ON CONFLICT (tenant_id, label) DO NOTHING RETURNING 1",
                         (self.tenant, sid, label.strip(), retrieved_at, currency, fixture,
                          sha256_hex({"csv": csv_text}), upload_ref, ctx.actor.id)).fetchone() is None:
                raise PortError("RESOURCE_EXISTS", f"sourcing snapshot {label.strip()} exists (a snapshot is never "
                                "replaced; import a new one)", details={"kind": "sourcing snapshot"})
            for (mfr, mpn), p in sorted(parts.items()):
                c.execute("INSERT INTO bom.sourcing_price (tenant_id, snapshot_id, manufacturer_key, mpn_normalised, "
                          "price_breaks, stock, lead_time_days) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, sid, mfr, mpn, Jsonb(p["breaks"]), p["stock"], p["lead_time_days"]))
            return self._snapshot(c, sid)

    def get_snapshot(self, ctx: CallContext, snapshot: UUID) -> SnapshotInfo:
        ctx.with_budget(10).check("get_sourcing_snapshot")
        with self._uow() as c:
            return self._snapshot(c, snapshot)

    def list_snapshots(self, ctx: CallContext) -> list[SnapshotInfo]:
        ctx.with_budget(10).check("list_sourcing_snapshots")
        with self._uow() as c:
            return [self._snapshot(c, r[0]) for r in c.execute(
                "SELECT id FROM bom.sourcing_snapshot ORDER BY retrieved_at DESC, id").fetchall()]

    @staticmethod
    def _snapshot(c, sid: UUID) -> SnapshotInfo:
        r = c.execute("SELECT id, label, provider, retrieved_at, currency, fixture, source_sha256, upload_ref "
                      "FROM bom.sourcing_snapshot WHERE id = %s", (sid,)).fetchone()
        if r is None:
            raise PortError("RESOURCE_NOT_FOUND", f"sourcing snapshot {sid} not found",
                            details={"kind": "sourcing snapshot", "id": str(sid)})
        keys = [(x[0], x[1]) for x in c.execute("SELECT manufacturer_key, mpn_normalised FROM bom.sourcing_price "
                                                "WHERE snapshot_id = %s ORDER BY 1, 2", (sid,)).fetchall()]
        with as_module(c, "peep_wp6"):
            known = comp_port.known_components(c)
        return SnapshotInfo(r[0], r[1], r[2], r[3], r[4], r[5], r[6].strip(), r[7], len(keys),
                            tuple(f"{m} {p}" for m, p in keys if (m, p) not in known))

    # ------------------------------------------------------------------ MM-08.07 export
    def export_csv(self, ctx: CallContext, revision: UUID, kind: str) -> str:
        """The BOM as CSV (the only export now: IPC-2581 and ERP are not built, card B-3). Lines whose effectivity is
        FALSE are left out; UNKNOWN ones are written with effectivity UNKNOWN. Text cells that a spreadsheet would run as
        a formula are prefixed with an apostrophe."""
        ctx.with_budget(30).check("export_bom")
        _check_kind(kind)
        with self._uow() as c:
            self._known(c, revision)
            bom = self._load(c, revision, kind)
            with as_module(c, "peep_wp6"):
                parts = comp_port.part_views(c, sorted({ln.component_revision_id for ln in bom.lines}, key=str))
        rows = []
        for ln in bom.lines:
            if ln.effectivity is not None and ln.effectivity["truth"] == "F":
                continue
            p = parts[ln.component_revision_id]
            rows.append({"item_path": ln.item_path, "item_type": ln.item_type, "manufacturer": p.manufacturer,
                         "mpn": p.mpn_normalised, "spec_revision": p.spec_revision, "quantity": ln.quantity,
                         "unit": ln.unit, "quantity_rule": ln.quantity_rule, "source": ln.source, "refdes": "",
                         "effectivity": "" if ln.effectivity is None else {"T": "TRUE", "U": "UNKNOWN", "E": "ERROR"}[
                             ln.effectivity["truth"]],
                         "alternates": "; ".join(a.component for a in ln.alternates), "lifecycle": ln.lifecycle,
                         "fixture": "FIXTURE" if ln.fixture else "", "note": ln.note or ""})
        return R.export_csv(sorted(rows, key=lambda r: (r["item_path"], r["manufacturer"], r["mpn"])))
