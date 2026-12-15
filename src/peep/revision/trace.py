"""MOD-14 authored trace links and suspect marks (``wp2.trace_link``, migration 0027) — PH-05 WT-1 (ADR-089 §4).

A link joins two registry entities of one design revision. It is read from either end (``item_id`` filter: links whose
source *or* target is the item), created and deleted while the revision is DRAFT, never edited. The database owns the
suspect mark: a change record (``wp2.trace_item_change``) marks the direct downstream links of the changed item, a
confirmation record (``wp2.trace_link_confirmation``) clears the mark; this module only inserts those records.

Content fingerprint (NEW, PROPOSED — WT-1 N-02). The fingerprint of a REQUIREMENT_REVISION is the SHA-256 of its fields
by name (no row UUIDs). A kind without a fingerprint function here has the fingerprint of its kind and id: it never
changes, so links from such an item are not marked suspect until that kind's owner records changes through
``record_item_change`` with a content fingerprint of its own.

Mode A (GENERAL_PE): links are marked suspect and anyone may confirm. Mode B (AUTOMOTIVE_ISO26262_ASPICE): the
confirmer holds REVIEWER or SAFETY_MANAGER and is not the user who changed the source (database rule, checked here
first for the refusal message).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.identity import rbac
from peep.revision import state_port as wp2
from peep.shared.actors import ActorKind
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

MODE_B = "AUTOMOTIVE_ISO26262_ASPICE"
LINK_TYPES = ("DERIVES_FROM", "ALLOCATED_TO", "SATISFIED_BY", "REALISES", "IMPLEMENTS", "ALLOCATES", "VERIFIED_BY",
              "EVIDENCED_BY", "SUPERSEDES")
_COLS = ("id, design_revision_id, link_type, source_kind, source_id, target_kind, target_id, source_fingerprint, "
         "is_suspect, suspect_change_id, created_by, created_at")


@dataclass(frozen=True)
class TraceLink:
    id: UUID
    revision_id: UUID
    link_type: str
    source_kind: str
    source_id: UUID
    target_kind: str
    target_id: UUID
    source_fingerprint: str
    is_suspect: bool
    suspect_change_id: UUID | None
    created_by: UUID
    created_at: datetime


@dataclass(frozen=True)
class Confirmation:
    id: UUID
    trace_link_id: UUID
    change_id: UUID
    confirmed_by: UUID
    rationale: str
    confirmed_at: datetime


def _link(r) -> TraceLink:
    return TraceLink(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7].strip(), r[8], r[9], r[10], r[11])


# ---------------------------------------------------------------------- content fingerprints
def _requirement_fingerprint(c, revision: UUID, item: UUID) -> str | None:
    from peep.revision import requirements as req

    r = req.requirement_by_id(c, revision, item)
    return None if r is None else sha256_hex({"kind": "REQUIREMENT_REVISION", **{k: getattr(r, k) for k in req.FIELDS}})


_FINGERPRINT: dict[str, Callable[..., str | None]] = {"REQUIREMENT_REVISION": _requirement_fingerprint}


def entity_exists(c, revision: UUID, kind: str, item: UUID) -> bool:
    return c.execute("SELECT 1 FROM platform.entity WHERE id = %s AND kind = %s AND design_revision_id = %s",
                     (item, kind, revision)).fetchone() is not None


def fingerprint(c, revision: UUID, kind: str, item: UUID) -> str | None:
    """The current content fingerprint of an entity of the revision; None when the entity does not exist.
    Call as ``peep_wp2``."""
    if not entity_exists(c, revision, kind, item):
        return None
    fn = _FINGERPRINT.get(kind)
    fp = fn(c, revision, item) if fn else None
    return fp or sha256_hex({"kind": kind, "id": str(item)})


def revision_profile(c, tenant: UUID, revision: UUID) -> str | None:
    """The compliance profile in force for the revision (its variant's); None when the revision does not exist."""
    return c.execute("SELECT platform.revision_profile(%s,%s)", (tenant, revision)).fetchone()[0]


# ---------------------------------------------------------------------- MOD-14's change port (producers: MOD-03, …)
def record_item_change(c, tenant: UUID, revision: UUID, kind: str, item: UUID, changed_by: UUID) -> UUID | None:
    """Record that an item's content changed, so the database marks its direct downstream links suspect.

    Writes one ``wp2.trace_item_change`` row when a link from the item was confirmed at another fingerprint; returns its
    id, or None when no link is affected (nothing is written). Call as ``peep_wp2`` inside the transaction that changed
    the item, after the change.
    """
    new = fingerprint(c, revision, kind, item)
    if new is None or c.execute("SELECT 1 FROM wp2.trace_link WHERE design_revision_id = %s AND source_id = %s "
                                "AND source_fingerprint <> %s LIMIT 1", (revision, item, new)).fetchone() is None:
        return None
    cid = uuid.uuid4()
    c.execute("INSERT INTO wp2.trace_item_change (tenant_id, id, design_revision_id, item_kind, item_id, new_fingerprint, "
              "changed_by) VALUES (%s,%s,%s,%s,%s,%s,%s)", (tenant, cid, revision, kind, item, new, changed_by))
    return cid


def suspect_count(c, revision: UUID) -> int:
    return c.execute("SELECT count(*) FROM wp2.trace_link WHERE design_revision_id = %s AND is_suspect",
                     (revision,)).fetchone()[0]


def suspect_counts_by_item(c, revision: UUID) -> tuple[dict[UUID, int], dict[UUID, int]]:
    """(suspect links by target item, suspect links by source item) of the revision."""
    rows = c.execute("SELECT source_id, target_id FROM wp2.trace_link WHERE design_revision_id = %s AND is_suspect",
                     (revision,)).fetchall()
    into: dict[UUID, int] = {}
    out: dict[UUID, int] = {}
    for src, dst in rows:
        out[src] = out.get(src, 0) + 1
        into[dst] = into.get(dst, 0) + 1
    return into, out


class TraceServiceImpl:
    """WP2's trace-link service. Role ``peep_wp2``."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp2", self.tenant)

    # ------------------------------------------------------------------ reads
    def list(self, ctx: CallContext, revision: UUID, suspect_only: bool = False,
             item_id: UUID | None = None) -> list[TraceLink]:
        """Links of the revision, oldest first; ``item_id`` keeps the links that start or end at the item (both
        directions). Timeout: 5 s. Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(5).check("list_trace_links")
        sql = f"SELECT {_COLS} FROM wp2.trace_link WHERE design_revision_id = %s"
        args: list = [revision]
        if suspect_only:
            sql += " AND is_suspect"
        if item_id is not None:
            sql += " AND (source_id = %s OR target_id = %s)"
            args += [item_id, item_id]
        with self._uow() as c:
            _visible(c, revision)
            return [_link(r) for r in c.execute(sql + " ORDER BY created_at, id", args).fetchall()]

    # ------------------------------------------------------------------ writes (DRAFT edits, N-115)
    def create(self, ctx: CallContext, revision: UUID, link_type: str, source_kind: str, source_id: UUID,
               target_kind: str, target_id: UUID) -> TraceLink:
        """Create a link, confirmed at the source's current fingerprint.

        Timeout: 10 s. Errors: REVISION_NOT_FOUND, REVISION_FROZEN, REVISION_NOT_EDITABLE, REVISION_CONFLICT,
        REQ_SCHEMA_INVALID (unknown link type, or both ends the same item), RESOURCE_NOT_FOUND (an end is not an entity
        of the revision), RESOURCE_EXISTS (the same link exists), STATUS_NOT_PERMITTED (AI actor).
        """
        ctx.with_budget(10).check("create_trace_link")
        _human(ctx, "create trace links")
        if link_type not in LINK_TYPES:
            raise PortError("REQ_SCHEMA_INVALID", f"link_type must be one of {', '.join(LINK_TYPES)}",
                            details={"field": "link_type"})
        if source_id == target_id:
            raise PortError("REQ_SCHEMA_INVALID", "a trace link joins two different items", details={"field": "target_id"})
        with self._uow() as c:
            _editable(c, revision, ctx)
            fp = fingerprint(c, revision, source_kind, source_id)
            if fp is None:
                raise _missing("source", source_kind, source_id)
            if not entity_exists(c, revision, target_kind, target_id):
                raise _missing("target", target_kind, target_id)
            if c.execute("SELECT 1 FROM wp2.trace_link WHERE design_revision_id = %s AND link_type = %s AND source_id = %s "
                         "AND target_id = %s", (revision, link_type, source_id, target_id)).fetchone():
                raise PortError("RESOURCE_EXISTS", f"the {link_type} link from {source_id} to {target_id} already exists")
            lid = uuid.uuid4()
            row = c.execute(
                "INSERT INTO wp2.trace_link (tenant_id, id, design_revision_id, link_type, source_kind, source_id, "
                f"target_kind, target_id, source_fingerprint, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING {_COLS}",
                (self.tenant, lid, revision, link_type, source_kind, source_id, target_kind, target_id, fp,
                 ctx.actor.id)).fetchone()
            return _link(row)

    def delete(self, ctx: CallContext, revision: UUID, link_id: UUID) -> None:
        """Delete a link (re-trace). Errors: as ``create``; RESOURCE_NOT_FOUND when the revision has no such link."""
        ctx.with_budget(10).check("delete_trace_link")
        _human(ctx, "delete trace links")
        with self._uow() as c:
            _editable(c, revision, ctx)
            if c.execute("DELETE FROM wp2.trace_link WHERE id = %s AND design_revision_id = %s RETURNING id",
                         (link_id, revision)).fetchone() is None:
                raise _no_link(link_id)

    def confirm(self, ctx: CallContext, revision: UUID, link_id: UUID, change_id: UUID, rationale: str) -> Confirmation:
        """Clear a suspect mark with an append-only confirmation record (the caller confirms).

        Allowed while the revision is DRAFT or IN_REVIEW. Timeout: 10 s. Errors: REVISION_NOT_FOUND, REVISION_FROZEN,
        REVISION_NOT_EDITABLE, RESOURCE_NOT_FOUND (no such link in the revision), TRACE_LINK_NOT_SUSPECT (not suspect,
        or suspect for another change), APPROVAL_POLICY_VIOLATION (Mode B: the caller changed the source, or holds
        neither REVIEWER nor SAFETY_MANAGER), STATUS_NOT_PERMITTED (AI actor).
        """
        ctx.with_budget(10).check("confirm_trace_link")
        _human(ctx, "confirm suspect links")
        if not rationale or not rationale.strip():
            raise PortError("REQ_SCHEMA_INVALID", "a confirmation needs a rationale", details={"field": "rationale"})
        with self._uow() as c:
            _visible(c, revision)
            link = c.execute("SELECT is_suspect, suspect_change_id FROM wp2.trace_link WHERE id = %s "
                             "AND design_revision_id = %s", (link_id, revision)).fetchone()
            if link is None:
                raise _no_link(link_id)
            if not link[0] or link[1] != change_id:
                raise PortError("TRACE_LINK_NOT_SUSPECT", f"trace link {link_id} is not suspect for change {change_id}",
                                details={"suspect_change_id": str(link[1]) if link[1] else None})
            if revision_profile(c, self.tenant, revision) == MODE_B:
                changer = c.execute("SELECT changed_by FROM wp2.trace_item_change WHERE id = %s", (change_id,)).fetchone()[0]
                if changer == ctx.actor.id:
                    raise PortError("APPROVAL_POLICY_VIOLATION", "I3 independence: the user who changed the source cannot "
                                    "confirm its suspect link (ADR-089 §4)")
                rbac.require_role(c, self.tenant, ctx.actor.id, ("REVIEWER", "SAFETY_MANAGER"),
                                  "confirming a suspect link (Mode B)")
            row = c.execute(
                "INSERT INTO wp2.trace_link_confirmation (tenant_id, id, design_revision_id, trace_link_id, change_id, "
                "confirmed_by, rationale) VALUES (%s,%s,%s,%s,%s,%s,%s) "
                "RETURNING id, trace_link_id, change_id, confirmed_by, rationale, confirmed_at",
                (self.tenant, uuid.uuid4(), revision, link_id, change_id, ctx.actor.id, rationale.strip())).fetchone()
            return Confirmation(*row)


# ---------------------------------------------------------------------- helpers
def _human(ctx: CallContext, what: str) -> None:
    if ctx.actor.kind == ActorKind.AI:
        raise PortError("STATUS_NOT_PERMITTED", f"an AI actor cannot {what}; it may only propose")


def _visible(c, revision: UUID) -> None:
    if wp2.revision_state(c, revision) is None:
        raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")


def _editable(c, revision: UUID, ctx: CallContext) -> None:
    wp2.require_draft(c, revision)
    wp2.claim_edit(c, revision, ctx.expected_version)


def _missing(end: str, kind: str, item: UUID) -> PortError:
    return PortError("RESOURCE_NOT_FOUND", f"{end} {kind} {item} is not an entity of this revision",
                     details={"kind": kind, "id": str(item)})


def _no_link(link_id: UUID) -> PortError:
    return PortError("RESOURCE_NOT_FOUND", f"trace link {link_id} not found in this revision",
                     details={"kind": "trace_link", "id": str(link_id)})
