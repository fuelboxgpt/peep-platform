"""MOD-14 authored trace links and suspect marks (``wp2.trace_link``, migration 0027) and the change and author records
of revision items (``wp2.trace_item_change``, ``wp2.work_product_author``, migration 0029) — PH-05 WP-05-001-CORE
(ADR-089 §4; ADR-092 §2.1, §2.2).

A link joins two registry entities of one design revision. It is read from either end (``item_id`` filter: links whose
source *or* target is the item), created and deleted while the revision is DRAFT, never edited. The database owns the
suspect mark: a change record (``wp2.trace_item_change``) marks the direct downstream links of the changed item, a
confirmation record (``wp2.trace_link_confirmation``) clears the mark; this module only inserts those records.

Content fingerprint (WP-05-001-CORE N-02, PROPOSED). The fingerprint of a REQUIREMENT_REVISION or ASSUMPTION_OF_USE is
the SHA-256 of its fields by name (no row UUIDs). These are the kinds with a change producer (``TRACKED_KINDS``). A kind
without one has the fingerprint of its kind and id: it never changes, so the Mode B gate reports every link from such an
item and every review of it as ``CHANGE_TRACKING_MISSING`` (review FND-007) instead of treating it as confirmed.

Authors (A-02). Each producer records ``CREATED`` when it creates a CONTENT item that can be a review subject; every
change record names its changer (``CHANGED``, written by the database); every change of a work product's ASIL names its
writer (``ASIL_CHANGED``, written by the database from the tag-change record, migration 0031, A-53); a child draft
inherits its parent's authors (``INHERITED``). The derived authors of a subject are the distinct users of its rows in the revision.

Mode rules come from ``platform.revision_mode_b``: the revision's pinned profile, and for a revision whose profile is
UNKNOWN the Mode B rules when its variant is or has been Mode B (ADR-092 §2.1). Mode A (GENERAL_PE): links are marked
suspect and anyone may confirm. Mode B: the confirmer holds REVIEWER or SAFETY_MANAGER, changed the source not since the
link was last confirmed (A-37) and is an account recorded as a person (A-26); a suspect link is deleted (re-traced), also by deleting an
end, only under the same rule, with a ``wp2.trace_link_retrace`` RECORD the database requires for every such delete,
cascades included (A-27), and an audit event; every content write (create, edit, tag, link, delete) needs AUTHOR
(A-24, A-30); the other modules' content writes check it through ``state_port.require_author`` (A-38).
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
CONFIRMERS = ("REVIEWER", "SAFETY_MANAGER")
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


def _assumption_fingerprint(c, revision: UUID, item: UUID) -> str | None:
    r = c.execute("SELECT key, requirement_id, statement FROM wp2.assumption_of_use WHERE design_revision_id = %s "
                  "AND id = %s", (revision, item)).fetchone()
    if r is None:
        return None
    # the supported requirement by its key, not its row id, so the fingerprint survives the child-draft copy
    key = c.execute("SELECT key FROM req.requirement WHERE id = %s", (r[1],)).fetchone()
    return sha256_hex({"kind": "ASSUMPTION_OF_USE", "key": r[0], "requirement": key[0] if key else None,
                       "statement": r[2]})


_FINGERPRINT: dict[str, Callable[..., str | None]] = {"REQUIREMENT_REVISION": _requirement_fingerprint,
                                                      "ASSUMPTION_OF_USE": _assumption_fingerprint}
TRACKED_KINDS: frozenset[str] = frozenset(_FINGERPRINT)       # kinds with a change producer (FND-007)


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


# ---------------------------------------------------------------------- the profile in force (ADR-092 §2.1)
def revision_profile(c, tenant: UUID, revision: UUID) -> str | None:
    """The compliance profile in force for the revision (lockfile pin when FROZEN with a 0.3 lockfile, else the value at
    draft creation or set by an APPROVER); None when it is UNKNOWN or the revision does not exist."""
    return c.execute("SELECT platform.revision_profile(%s,%s)", (tenant, revision)).fetchone()[0]


def revision_profile_of(c, tenant: UUID, revision: UUID) -> tuple[str | None, str | None, str] | None:
    """(profile, ASIL level, basis) of the revision; None when the revision does not exist in the tenant."""
    row = c.execute("SELECT compliance_profile, asil_level, basis FROM platform.revision_profile_of(%s,%s)",
                    (tenant, revision)).fetchone()
    return None if row is None else (row[0], row[1], row[2])


def revision_mode_b(c, tenant: UUID, revision: UUID) -> bool:
    """True when the Mode B rules apply: the profile in force is Mode B, or it is UNKNOWN and the variant is or has been
    Mode B (UNKNOWN never relaxes a Mode B rule)."""
    return bool(c.execute("SELECT platform.revision_mode_b(%s,%s)", (tenant, revision)).fetchone()[0])


# ---------------------------------------------------------------------- MOD-14's change and author port (producers)
def record_item_change(c, tenant: UUID, revision: UUID, kind: str, item: UUID, changed_by: UUID,
                       previous: str | None = None) -> UUID | None:
    """Record that an item's content changed: the database marks its direct downstream links suspect and names the
    changer as an author (CHANGED). ``previous`` is the fingerprint before the change; nothing is written when the
    content is unchanged, or when the item does not exist. Call as ``peep_wp2`` inside the transaction that changed the
    item, after the change. Errors: APPROVAL_POLICY_VIOLATION (Mode B, the changer lacks AUTHOR; database rule)."""
    new = fingerprint(c, revision, kind, item)
    if new is None or new == previous:
        return None
    cid = uuid.uuid4()
    c.execute("INSERT INTO wp2.trace_item_change (tenant_id, id, design_revision_id, item_kind, item_id, new_fingerprint, "
              "changed_by) VALUES (%s,%s,%s,%s,%s,%s,%s)", (tenant, cid, revision, kind, item, new, changed_by))
    return cid


def record_created(c, tenant: UUID, revision: UUID, kind: str, item: UUID, user: UUID) -> None:
    """Name the creator of a new CONTENT item as its author (CREATED). Call as ``peep_wp2`` after the item's insert."""
    c.execute("INSERT INTO wp2.work_product_author (tenant_id, id, design_revision_id, entity_kind, entity_id, user_id, "
              "basis) VALUES (%s,%s,%s,%s,%s,%s,'CREATED')", (tenant, uuid.uuid4(), revision, kind, item, user))


def require_author(c, tenant: UUID, revision: UUID, user: UUID, what: str) -> None:
    """A-24, A-30: in Mode B every content write — create, edit, tag, link, delete — needs the AUTHOR role (the database
    refuses the writes that carry their writer too: author rows, tag-change and re-trace records)."""
    if revision_mode_b(c, tenant, revision) and not rbac.has_role(c, tenant, user, "AUTHOR"):
        raise PortError("APPROVAL_POLICY_VIOLATION", f"{what} in Mode B needs the AUTHOR role (OWNER-ANSWERS-R1 A-24, A-30)",
                        details={"required_roles": ["AUTHOR"]})


def authors(c, revision: UUID, item: UUID) -> list[UUID]:
    """The derived authors of an item of the revision, by id."""
    return [r[0] for r in c.execute("SELECT DISTINCT user_id FROM wp2.work_product_author WHERE design_revision_id = %s "
                                    "AND entity_id = %s ORDER BY user_id", (revision, item)).fetchall()]


def authors_by_item(c, revision: UUID) -> dict[UUID, frozenset[UUID]]:
    """The derived authors of every item of the revision that has any (one read for a list of review rounds)."""
    out: dict[UUID, set[UUID]] = {}
    for item, user in c.execute("SELECT DISTINCT entity_id, user_id FROM wp2.work_product_author "
                                "WHERE design_revision_id = %s", (revision,)).fetchall():
        out.setdefault(item, set()).add(user)
    return {k: frozenset(v) for k, v in out.items()}


def content_author_known(c, revision: UUID, item: UUID) -> bool:
    """A creator, changer or inheritor of the item's content is recorded — not only writers of its ASIL (A-53 makes them
    authors too, but they say nothing of who wrote the content; N-04). Mode B reviews only such an item."""
    return c.execute("SELECT 1 FROM wp2.work_product_author WHERE design_revision_id = %s AND entity_id = %s "
                     "AND basis <> 'ASIL_CHANGED' LIMIT 1", (revision, item)).fetchone() is not None


def check_retrace(c, tenant: UUID, revision: UUID, actor: UUID, *, link_id: UUID | None = None,
                  item_ids: list[UUID] | None = None, what: str) -> list[tuple[UUID, UUID]]:
    """Mode B rule for removing a suspect link (by deleting it, or an item at one of its ends, or an item whose delete
    takes such an end with it): the caller holds REVIEWER or SAFETY_MANAGER, is an account recorded as a person (A-26)
    and did not change the source since the link was last confirmed (ADR-089 §4; A-27, A-37). Returns (link, change) of
    the suspect links that go; ``record_retrace`` writes their records before the delete, which the database requires
    (A-27). Call as ``peep_wp2``."""
    sql = ("SELECT l.id, l.suspect_change_id, wp2.suspect_link_changers(l.id) FROM wp2.trace_link l "
           "WHERE l.design_revision_id = %s AND l.is_suspect")
    args: list = [revision]
    if link_id is not None:
        sql += " AND l.id = %s"
        args.append(link_id)
    if item_ids is not None:
        sql += " AND (l.source_id = ANY(%s) OR l.target_id = ANY(%s))"
        args += [list(item_ids), list(item_ids)]
    rows = c.execute(sql + " ORDER BY l.id", args).fetchall()
    if not rows or not revision_mode_b(c, tenant, revision):
        return []
    if any(actor in changers for _, _, changers in rows):                                         # A-37
        raise PortError("APPROVAL_POLICY_VIOLATION", f"I3 independence: a user who changed the source since the link was "
                        f"last confirmed cannot {what} a suspect trace link; an independent REVIEWER or SAFETY_MANAGER "
                        "re-traces it (ADR-089 §4; A-37)", details={"rule": "changer since the last confirmation (A-37)"})
    rbac.require_role(c, tenant, actor, CONFIRMERS, f"re-tracing a suspect link ({what}, Mode B)")
    rbac.require_person(c, actor, "re-tracing a suspect link")                                    # A-26
    return [(r[0], r[1]) for r in rows]


def record_retrace(c, tenant: UUID, revision: UUID, ctx: CallContext, retraced: list[tuple[UUID, UUID]]) -> None:
    """Before the delete: one ``wp2.trace_link_retrace`` RECORD per suspect link removed (the database refuses the delete
    without it, A-27) and one append-only audit event ``RETRACE_SUSPECT_LINK``."""
    for lid, cid in retraced:
        c.execute("INSERT INTO wp2.trace_link_retrace (tenant_id, id, design_revision_id, trace_link_id, change_id, "
                  "retraced_by, txid) VALUES (%s,%s,%s,%s,%s,%s,0)", (tenant, uuid.uuid4(), revision, lid, cid,
                                                                     ctx.actor.id))
        c.execute("INSERT INTO platform.audit_event (tenant_id, actor_id, actor_kind, action, object_kind, object_id, "
                  "correlation_id, chain_seq, row_hash) VALUES (%s,%s,%s,'RETRACE_SUSPECT_LINK','TRACE_LINK',%s,%s,0,'')",
                  (tenant, ctx.actor.id, ctx.actor.kind.value, lid, ctx.correlation_id))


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


def links(c, revision: UUID) -> list[TraceLink]:
    return [_link(r) for r in c.execute(f"SELECT {_COLS} FROM wp2.trace_link WHERE design_revision_id = %s "
                                        "ORDER BY created_at, id", (revision,)).fetchall()]


# ---------------------------------------------------------------------- child draft (S1 §6.3; review FND-001 b)
def copy_rows(c, tenant: UUID, source: UUID, target: UUID, id_map: dict[UUID, UUID]) -> None:
    """Copy MOD-14's rows of a parent into its child draft, after every module copied its registry rows: authors
    (as INHERITED), trace links, and the change records that keep a link suspect in the copy (WP-05-001-CORE N-03).
    Call as ``peep_wp2``."""
    # a user who only wrote the item's ASIL in the parent stays an ASIL writer in the child (ASIL_CHANGED, A-53): it
    # names no author of the content, so an item of a kind without producer stays REVIEW_AUTHOR_UNKNOWN (N-04)
    for kind, item, user, asil_only in c.execute(
            "SELECT entity_kind, entity_id, user_id, bool_and(basis = 'ASIL_CHANGED') FROM wp2.work_product_author "
            "WHERE design_revision_id = %s GROUP BY 1, 2, 3 ORDER BY 1, 2, 3", (source,)).fetchall():
        if item in id_map:
            c.execute("INSERT INTO wp2.work_product_author (tenant_id, id, design_revision_id, entity_kind, entity_id, "
                      "user_id, basis) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                      (tenant, uuid.uuid4(), target, kind, id_map[item], user,
                       "ASIL_CHANGED" if asil_only else "INHERITED"))
    parent_links = links(c, source)
    for x in parent_links:              # a new link starts confirmed at the parent's confirmed fingerprint
        c.execute("INSERT INTO wp2.trace_link (tenant_id, id, design_revision_id, link_type, source_kind, source_id, "
                  "target_kind, target_id, source_fingerprint, created_by, created_at, copied_from_link) "
                  "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (tenant, uuid.uuid4(), target, x.link_type, x.source_kind, id_map[x.source_id], x.target_kind,
                   id_map[x.target_id], x.source_fingerprint, x.created_by, x.created_at, x.id))
    for cid in sorted({x.suspect_change_id for x in parent_links if x.is_suspect}):
        kind, item, fp, by, at = c.execute("SELECT item_kind, item_id, new_fingerprint, changed_by, changed_at "
                                           "FROM wp2.trace_item_change WHERE id = %s", (cid,)).fetchone()
        # the database marks the copied links from the item suspect again, with the same changer
        c.execute("INSERT INTO wp2.trace_item_change (tenant_id, id, design_revision_id, item_kind, item_id, "
                  "new_fingerprint, changed_by, changed_at, copied_from) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (tenant, uuid.uuid4(), target, kind, id_map[item], fp.strip(), by, at, cid))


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
            require_author(c, self.tenant, revision, ctx.actor.id, "writing a trace link")         # A-30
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
        """Delete a link (re-trace). Mode B: a suspect link is deleted only by a REVIEWER or SAFETY_MANAGER who did not
        change its source since it was last confirmed (A-37), and the re-trace is recorded and audited (A-27). Errors: as ``create``; RESOURCE_NOT_FOUND when the
        revision has no such link; APPROVAL_POLICY_VIOLATION (Mode B re-trace rule)."""
        ctx.with_budget(10).check("delete_trace_link")
        _human(ctx, "delete trace links")
        with self._uow() as c:
            _editable(c, revision, ctx)
            require_author(c, self.tenant, revision, ctx.actor.id, "deleting a trace link")        # A-30
            retraced = check_retrace(c, self.tenant, revision, ctx.actor.id, link_id=link_id, what="delete")
            record_retrace(c, self.tenant, revision, ctx, retraced)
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
            if revision_mode_b(c, self.tenant, revision):
                changers = c.execute("SELECT wp2.suspect_link_changers(%s)", (link_id,)).fetchone()[0]
                if ctx.actor.id in changers:                                                         # A-37
                    raise PortError("APPROVAL_POLICY_VIOLATION", "I3 independence: a user who changed the source since "
                                    "the link was last confirmed cannot confirm its suspect link (ADR-089 §4; A-37)",
                                    details={"rule": "changer since the last confirmation (A-37)"})
                rbac.require_role(c, self.tenant, ctx.actor.id, CONFIRMERS, "confirming a suspect link (Mode B)")
                rbac.require_person(c, ctx.actor.id, "confirming a suspect link")                      # A-26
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
