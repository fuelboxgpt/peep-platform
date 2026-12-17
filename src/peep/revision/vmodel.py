"""MOD-14 V-model board and the Mode B RELEASE gate (``wp2.work_product_tag``, migration 0027) — PH-05 WP-05-001-CORE
(ADR-089 §2a, §4; ADR-092 §2.1, §2.4, §2.5; OWNER-ANSWERS-R1 A-04, A-17, A-18).

A work product is an entity of the revision that carries a tag: its V-model stage (ADR-089 §2a), ASPICE process group
and base practice, and ASIL (ADR-089 §4). The board lists the tagged work products in the seven stages, each with its
suspect-link counts (MOD-14) and review state (MOD-15 port). Profile and ASIL level are the revision's own (lockfile pin,
draft-creation value or the APPROVER's explicit value; None = UNKNOWN), never the variant's current values.

Mode B RELEASE gate (A-04). ``release_blockers`` covers **every requirement of the revision, tagged or not**, and every
other tagged work product. Each entry is one line ``<CODE>: <text>`` with a code of ``models_ph05.ReleaseBlockerCode``:
PROFILE_UNKNOWN, SUSPECT_LINK, UNTAGGED, ASIL_MISSING (UNKNOWN is never defaulted: QM must be stated), NOT_REVIEWED,
REVIEW_NOT_ACCEPTED, REVIEW_STALE, NO_INDEPENDENT_APPROVAL (a DECLARED round never counts, A-18), NO_SAFETY_APPROVAL,
APPROVAL_REJECTED (the newest record of a role is REJECTED, FND-008), CHANGE_TRACKING_MISSING (a kind without change
producer, FND-007: one line per such kind the revision holds at all — stage review R1 FND-003, owner answer A-54 — and
one per link from, or tagged work product of, such a kind). The gate applies when ``platform.revision_mode_b`` is true (Mode B, or UNKNOWN on a variant that is
or has been Mode B); in Mode A the list is empty.

Trace gaps (reported, not blocking; WP-05-001-CORE N-06, PROPOSED link-type reading): for each tagged requirement,
SOURCE when it is the source of no DERIVES_FROM link; DESIGN when it is neither the source of an ALLOCATED_TO,
SATISFIED_BY, REALISES or IMPLEMENTS link nor the target of an ALLOCATES link; TEST_CASE when it is the source of no
VERIFIED_BY link; and for each tagged item that is the target of a VERIFIED_BY link (a test case), EVIDENCE when it is
the source of no EVIDENCED_BY link. Untagged requirements have no gate yet (they are UNTAGGED blockers).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.identity import rbac
from peep.revision import state_port as wp2
from peep.revision import trace
from peep.shared.actors import ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError
from peep.workflow import review

V_STAGES = ("V-REQ", "V-ARCH", "V-DESIGN", "V-IMPL", "V-UNIT", "V-INT", "V-SYS")
VERIFIED_BY = {"V-REQ": "V-SYS", "V-ARCH": "V-INT", "V-DESIGN": "V-UNIT"}       # ADR-089 §2a
SAFETY_ASIL = ("ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D")
SAFETY_RANK = ("QM", *SAFETY_ASIL)
REQ = "REQUIREMENT_REVISION"
DESIGN_OUT = ("ALLOCATED_TO", "SATISFIED_BY", "REALISES", "IMPLEMENTS")
DESIGN_IN = ("ALLOCATES",)
_TAG_COLS = "entity_id, entity_kind, v_stage, process_group, base_practice, asil"


@dataclass(frozen=True)
class Tag:
    entity_id: UUID
    entity_kind: str
    v_stage: str
    process_group: str | None
    base_practice: str | None
    asil: str | None
    asil_basis: str | None = None


@dataclass(frozen=True)
class BoardItem:
    entity_id: UUID
    entity_kind: str
    label: str
    process_group: str | None
    asil: str | None
    asil_basis: str | None
    suspect_links_in: int
    suspect_links_out: int
    review_state: str
    latest_round: int | None


@dataclass(frozen=True)
class TraceGap:
    v_stage: str
    entity_id: UUID
    entity_kind: str
    label: str
    missing: str


@dataclass(frozen=True)
class Board:
    revision_id: UUID
    compliance_profile: str | None
    asil_level: str | None
    stages: tuple[tuple[str, str | None, tuple[BoardItem, ...]], ...]      # (v_stage, verified_by, items)
    suspect_link_count: int
    release_blockers: tuple[str, ...]
    trace_gaps: tuple[TraceGap, ...]


def lowers(old: str | None, new: str | None) -> bool:
    """A-25: the change lowers a known ASIL — to a lower level (QM < ASIL_A < … < ASIL_D) or to none."""
    return old is not None and (new is None or SAFETY_RANK.index(new) < SAFETY_RANK.index(old))


def asil_basis(asil: str | None, level: str | None, profile: str | None) -> str | None:
    """ASSUMED when the revision's ASIL level is SEooC (the tag's asil is the assumed ASIL), ASSIGNED otherwise (another
    Mode B level, or Mode A, which has no level); None when the tag has no asil (ADR-092 §2.5) or the revision's profile
    and ASIL level are UNKNOWN (stage review R1 FND-011: whether the ASIL is assigned or assumed is not known then;
    UNKNOWN is never defaulted)."""
    if asil is None or profile is None:
        return None
    return "ASSUMED" if level == "SEooC" else "ASSIGNED"


def _tags(c, revision: UUID, level: str | None, profile: str | None) -> list[Tag]:
    return [Tag(*r, asil_basis=asil_basis(r[5], level, profile))
            for r in c.execute(f"SELECT {_TAG_COLS} FROM wp2.work_product_tag WHERE design_revision_id = %s "
                               "ORDER BY entity_kind, entity_id", (revision,)).fetchall()]


def _labels(c, revision: UUID) -> dict[UUID, str]:
    """Human keys: a requirement's key, an assumption of use's key (WP2's own tables). Other kinds show kind and id (their
    owners expose no label port yet — WT-1 N-04)."""
    rows = c.execute("SELECT id, key FROM req.requirement WHERE design_revision_id = %s UNION ALL "
                     "SELECT id, key FROM wp2.assumption_of_use WHERE design_revision_id = %s", (revision, revision))
    return dict(rows.fetchall())


def _untracked_content(c, revision: UUID) -> tuple[tuple[str, int], ...]:
    """(kind, count) of the revision's registry entities of every CONTENT kind without a change producer (A-34, A-45,
    A-54), by kind."""
    return tuple((r[0], int(r[1])) for r in c.execute(
        "SELECT e.kind, count(*) FROM platform.entity e JOIN platform.entity_kind k ON k.kind = e.kind "
        "WHERE e.design_revision_id = %s AND k.mutability_class = 'CONTENT' AND NOT (e.kind = ANY (%s)) "
        "GROUP BY e.kind ORDER BY e.kind", (revision, sorted(trace.TRACKED_KINDS))).fetchall())


def _requirements(c, revision: UUID) -> list[UUID]:
    return [r[0] for r in c.execute("SELECT id FROM req.requirement WHERE design_revision_id = %s ORDER BY key",
                                    (revision,)).fetchall()]


def sign_off_roles(asil: str | None) -> tuple[str, ...]:
    """The sign-off roles the Mode B release gate needs on one work product (A-04; ADR-089 §4): an APPROVER always, and a
    SAFETY_MANAGER too when its ASIL is A–D (QM, or no ASIL, needs none: ASIL_MISSING blocks that case on its own)."""
    return ("APPROVER", "SAFETY_MANAGER") if asil in SAFETY_ASIL else ("APPROVER",)


def _needed(mode_b: bool, tags: list[Tag], requirements: list[UUID]) -> dict[UUID, tuple[str, ...]]:
    """The sign-off roles the gate needs, per subject it covers (every requirement, tagged or not, and every other tagged
    work product); empty where the gate does not apply (``platform.revision_mode_b`` false: Mode A, or UNKNOWN on a
    variant that never was Mode B). The gate (``_blockers``) and the sign-off list (``needed_for_release``, task review
    PH-05-STAGE-R1-FIX1 r2 PR-007, owner answer (a) of 2026-12-18) both ask this."""
    if not mode_b:
        return {}
    asil = {t.entity_id: t.asil for t in tags}
    return {item: sign_off_roles(asil.get(item)) for item in [*requirements, *asil]}


@dataclass(frozen=True)
class _Gate:
    """Everything the gate and the gaps read, in one transaction."""

    profile: str | None
    level: str | None
    mode_b: bool
    tags: list[Tag]
    labels: dict[UUID, str]
    requirements: list[UUID]
    states: dict[UUID, review.SubjectState]
    links: list[trace.TraceLink]
    untracked: tuple[tuple[str, int], ...] = ()            # (kind, count): content without change producer (A-54)

    def label(self, kind: str, item: UUID) -> str:
        return self.labels.get(item) or f"{kind} {item}"


def _read(c, tenant: UUID, revision: UUID) -> _Gate:
    prof = trace.revision_profile_of(c, tenant, revision)
    profile, level = (prof[0], prof[1]) if prof else (None, None)
    return _Gate(profile, level, trace.revision_mode_b(c, tenant, revision), _tags(c, revision, level, profile),
                 _labels(c, revision), _requirements(c, revision), review.subject_states(c, revision),
                 trace.links(c, revision), _untracked_content(c, revision))


def _blockers(g: _Gate) -> list[str]:
    if not g.mode_b:
        return []
    out: list[str] = []
    if g.profile is None:
        out.append("PROFILE_UNKNOWN: the revision was created before migration 0029 and its profile and ASIL level are "
                   "UNKNOWN; a member holding APPROVER sets them (PUT /revisions/{revision_id}/compliance-profile)")
    for kind, n in g.untracked:
        # A-54 (A-34, A-45): every Mode B release is blocked while the design holds content of a kind without a change
        # producer, tagged or not, linked or not: PEEP could not tell whether it changed after a review
        out.append(f"CHANGE_TRACKING_MISSING: {kind} ({n} in this design) has no change producer, so PEEP cannot tell "
                   "whether it changed after a review; a Mode B release waits for that producer (A-34, A-54)")
    for x in g.links:
        ends = f"{x.link_type} {g.label(x.source_kind, x.source_id)} -> {g.label(x.target_kind, x.target_id)}"
        if x.is_suspect:
            out.append(f"SUSPECT_LINK: {ends} is suspect (change {x.suspect_change_id}); an independent REVIEWER or "
                       "SAFETY_MANAGER confirms or re-traces it")
        if x.source_kind not in trace.TRACKED_KINDS:
            out.append(f"CHANGE_TRACKING_MISSING: {ends}: {x.source_kind} has no change producer, so the link cannot be "
                       "marked suspect")
    tags = {t.entity_id: t for t in g.tags}
    needed = _needed(g.mode_b, g.tags, g.requirements)
    items = [(tags[i].v_stage if i in tags else "", REQ, i) for i in g.requirements]
    items += [(t.v_stage, t.entity_kind, t.entity_id) for t in g.tags if t.entity_id not in set(g.requirements)]
    for stage, kind, item in sorted(items, key=lambda x: (V_STAGES.index(x[0]) if x[0] else -1, g.label(x[1], x[2]))):
        name = f"{stage} {g.label(kind, item)}".strip()
        tag = tags.get(item)
        if tag is None:
            out.append(f"UNTAGGED: {name} has no work-product tag (V-model stage, ASIL)")
        elif tag.asil is None:
            out.append(f"ASIL_MISSING: {name} has no ASIL; state QM to waive the safety sign-off")
        if kind not in trace.TRACKED_KINDS:
            out.append(f"CHANGE_TRACKING_MISSING: {name}: {kind} has no change producer, so review staleness cannot be "
                       "computed")
        st = g.states.get(item)
        rv = st.latest if st else None
        if rv is None:
            out.append(f"NOT_REVIEWED: {name} has no review round")
            continue
        if st.stale:
            out.append(f"REVIEW_STALE: {name} changed (content or ASIL) after review round {rv.round}")
            continue
        if rv.verdict not in review.ACCEPTING:
            out.append(f"REVIEW_NOT_ACCEPTED: {name}: review round {rv.round} has verdict {rv.verdict}")
            continue
        if "APPROVER" in needed[item] and not st.approved_by("APPROVER"):
            why = (f"review round {rv.round} names a declared author (stored before migration 0029); a new round on "
                   "derived authors is needed" if rv.author_basis == "DECLARED"
                   else f"review round {rv.round} is not independent" if not rv.independent
                   else f"the reviewer of round {rv.round} is now among the authors (A-53)" if not st.independent_now
                   else f"no current APPROVED sign-off by an APPROVER who is not an author on review round {rv.round}")
            out.append(f"NO_INDEPENDENT_APPROVAL: {name}: {why}")
        if "SAFETY_MANAGER" in needed[item] and not st.approved_by("SAFETY_MANAGER"):
            out.append(f"NO_SAFETY_APPROVAL: {name} ({tags[item].asil}) needs a current APPROVED sign-off by a SAFETY_MANAGER "
                       "who is not an author")
        for role in st.rejected_roles():
            out.append(f"APPROVAL_REJECTED: {name}: the newest {role} sign-off on review round {rv.round} is REJECTED")
    return out


def _gaps(g: _Gate) -> list[TraceGap]:
    if not g.mode_b:
        return []
    out_types: dict[UUID, set[str]] = {}
    in_types: dict[UUID, set[str]] = {}
    for x in g.links:
        out_types.setdefault(x.source_id, set()).add(x.link_type)
        in_types.setdefault(x.target_id, set()).add(x.link_type)
    gaps: list[TraceGap] = []
    for t in sorted(g.tags, key=lambda t: (V_STAGES.index(t.v_stage), g.label(t.entity_kind, t.entity_id))):
        o, i = out_types.get(t.entity_id, set()), in_types.get(t.entity_id, set())
        missing = []
        if t.entity_kind == REQ:
            if "DERIVES_FROM" not in o:
                missing.append("SOURCE")
            if not (o & set(DESIGN_OUT) or i & set(DESIGN_IN)):
                missing.append("DESIGN")
            if "VERIFIED_BY" not in o:
                missing.append("TEST_CASE")
        elif "VERIFIED_BY" in i and "EVIDENCED_BY" not in o:
            missing.append("EVIDENCE")
        gaps += [TraceGap(t.v_stage, t.entity_id, t.entity_kind, g.label(t.entity_kind, t.entity_id), m) for m in missing]
    return gaps


# ---------------------------------------------------------------------- MOD-14's gate port (the freeze, the board)
def release_blockers(c, tenant: UUID, revision: UUID) -> list[str]:
    """Mode B reasons a RELEASE freeze of the revision is blocked now (``<CODE>: <text>``); empty in Mode A. Call as
    ``peep_wp2``."""
    return _blockers(_read(c, tenant, revision))


def sign_offs_needed(c, tenant: UUID, revision: UUID) -> dict[UUID, tuple[str, ...]]:
    """The sign-off roles the Mode B RELEASE gate needs, per subject it covers (``_needed``); empty where it does not
    apply. Call as ``peep_wp2``."""
    return _needed(trace.revision_mode_b(c, tenant, revision), _tags(c, revision, None, None), _requirements(c, revision))


def copy_rows(c, source: UUID, target: UUID, id_map: dict[UUID, UUID]) -> None:
    """Copy the work-product tags of a parent into its child draft (entity ids remapped; review FND-001 b). Call as
    ``peep_wp2`` after every module copied its registry rows."""
    from peep.db.copying import copy_table
    copy_table(c, "wp2.work_product_tag", "entity_id", source, target, id_map)


class VModelServiceImpl:
    """Role ``peep_wp2``; one transaction per operation."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp2", self.tenant)

    def put_tag(self, ctx: CallContext, revision: UUID, entity_id: UUID, entity_kind: str, v_stage: str,
                process_group: str | None = None, base_practice: str | None = None, asil: str | None = None) -> Tag:
        """Set (create or replace) the tag of a work product; a DRAFT edit with the N-115 check.

        Timeout: 10 s. Errors: REVISION_NOT_FOUND, REVISION_FROZEN, REVISION_NOT_EDITABLE, REVISION_CONFLICT,
        REQ_SCHEMA_INVALID (unknown stage; a base practice without its process group), RESOURCE_NOT_FOUND (the entity
        is not of this revision and kind), STATUS_NOT_PERMITTED (AI actor); Mode B: APPROVAL_POLICY_VIOLATION (the
        caller lacks AUTHOR, A-30; lowers an ASIL without APPROVER, A-25). A changed ASIL is recorded in
        ``wp2.work_product_tag_change`` and makes a review round that judged another ASIL STALE (A-25); its writer
        becomes an author of the work product (database, migration 0031, A-53), so in Mode B never its reviewer or
        approver.
        """
        ctx.with_budget(10).check("put_work_product_tag")
        if ctx.actor.kind == ActorKind.AI:
            raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot tag work products; it may only propose")
        if v_stage not in V_STAGES:
            raise PortError("REQ_SCHEMA_INVALID", f"v_stage must be one of {', '.join(V_STAGES)}", details={"field": "v_stage"})
        if base_practice is not None and process_group is None:
            raise PortError("REQ_SCHEMA_INVALID", "a base practice belongs to a process group", details={"field": "process_group"})
        with self._uow() as c:
            wp2.require_draft(c, revision)
            wp2.claim_edit(c, revision, ctx.expected_version)
            if not trace.entity_exists(c, revision, entity_kind, entity_id):
                raise PortError("RESOURCE_NOT_FOUND", f"{entity_kind} {entity_id} is not an entity of this revision",
                                details={"kind": entity_kind, "id": str(entity_id)})
            trace.require_author(c, self.tenant, revision, ctx.actor.id, "tagging a work product")      # A-30
            old = c.execute("SELECT asil FROM wp2.work_product_tag WHERE design_revision_id = %s AND entity_id = %s",
                            (revision, entity_id)).fetchone()
            old_asil = old[0] if old else None
            if old_asil != asil:
                # A-25: only an APPROVER lowers a known ASIL (to a lower level, or removes it); every ASIL change is a
                # RECORD naming its writer, and a review round judged another ASIL is STALE afterwards
                if (trace.revision_mode_b(c, self.tenant, revision) and lowers(old_asil, asil)
                        and not rbac.has_role(c, self.tenant, ctx.actor.id, "APPROVER")):
                    raise PortError("APPROVAL_POLICY_VIOLATION", f"only an APPROVER lowers the ASIL of a work product "
                                    f"({old_asil} to {asil or 'none'}; A-25)", details={"required_roles": ["APPROVER"]})
                c.execute("INSERT INTO wp2.work_product_tag_change (tenant_id, id, design_revision_id, entity_id, "
                          "entity_kind, new_asil, changed_by, txid) VALUES (%s,%s,%s,%s,%s,%s,%s,0)",
                          (self.tenant, uuid.uuid4(), revision, entity_id, entity_kind, asil, ctx.actor.id))
            row = c.execute(
                "INSERT INTO wp2.work_product_tag (tenant_id, design_revision_id, entity_id, entity_kind, v_stage, "
                "process_group, base_practice, asil) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (design_revision_id, entity_id) DO UPDATE SET v_stage = EXCLUDED.v_stage, "
                f"process_group = EXCLUDED.process_group, base_practice = EXCLUDED.base_practice, asil = EXCLUDED.asil "
                f"RETURNING {_TAG_COLS}",
                (self.tenant, revision, entity_id, entity_kind, v_stage, process_group, base_practice, asil)).fetchone()
            prof = trace.revision_profile_of(c, self.tenant, revision)
            profile, level = (prof[0], prof[1]) if prof else (None, None)
            return Tag(*row, asil_basis=asil_basis(row[5], level, profile))

    def board(self, ctx: CallContext, revision: UUID) -> Board:
        """The seven stages in V order with their tagged work products. Timeout: 10 s. Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(10).check("get_vmodel_board")
        with self._uow() as c:
            if wp2.revision_state(c, revision) is None:
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            g = _read(c, self.tenant, revision)
            into, out = trace.suspect_counts_by_item(c, revision)
            suspect = trace.suspect_count(c, revision)
        none = review.SubjectState("NOT_REVIEWED", None)
        stages = []
        for stage in V_STAGES:
            items = sorted((BoardItem(t.entity_id, t.entity_kind, g.label(t.entity_kind, t.entity_id), t.process_group,
                                      t.asil, t.asil_basis, into.get(t.entity_id, 0), out.get(t.entity_id, 0),
                                      g.states.get(t.entity_id, none).state, g.states.get(t.entity_id, none).latest_round)
                            for t in g.tags if t.v_stage == stage), key=lambda i: (i.label, str(i.entity_id)))
            stages.append((stage, VERIFIED_BY.get(stage), tuple(items)))
        return Board(revision, g.profile, g.level, tuple(stages), suspect, tuple(_blockers(g)), tuple(_gaps(g)))
