"""MOD-14 V-model board and the Mode B RELEASE gate (``wp2.work_product_tag``, migration 0027) — PH-05 WT-1.

A work product is an entity of the revision that carries a tag: its V-model stage (ADR-089 §2a), ASPICE process group
and base practice, and ASIL (ADR-089 §4). The board lists the tagged work products in the seven stages, each with its
suspect-link counts (MOD-14) and review state (MOD-15 port).

Mode B RELEASE gate (ADR-089 §4; rule detail NEW, PROPOSED — WT-1 N-03). ``release_blockers`` names, for a revision
whose variant is AUTOMOTIVE_ISO26262_ASPICE:

* every suspect trace link (it blocks the RELEASE freeze until confirmed or re-traced);
* every work product whose latest review round is missing, not accepting, not independent, or of older content;
* every work product without an APPROVED sign-off, by someone other than the author, resting on that round — and,
  for a safety work product (tag ASIL A–D), without one signed as SAFETY_MANAGER.

In Mode A the list is empty: reviews and approvals are recorded but block nothing beyond what S2–S4 enforce.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.revision import state_port as wp2
from peep.revision import trace
from peep.shared.actors import ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError
from peep.workflow import review
from peep.workspace.service import WorkspaceServiceImpl

V_STAGES = ("V-REQ", "V-ARCH", "V-DESIGN", "V-IMPL", "V-UNIT", "V-INT", "V-SYS")
VERIFIED_BY = {"V-REQ": "V-SYS", "V-ARCH": "V-INT", "V-DESIGN": "V-UNIT"}       # ADR-089 §2a
SAFETY_ASIL = ("ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D")
_TAG_COLS = "entity_id, entity_kind, v_stage, process_group, base_practice, asil"


@dataclass(frozen=True)
class Tag:
    entity_id: UUID
    entity_kind: str
    v_stage: str
    process_group: str | None
    base_practice: str | None
    asil: str | None


@dataclass(frozen=True)
class BoardItem:
    entity_id: UUID
    entity_kind: str
    label: str
    process_group: str | None
    asil: str | None
    suspect_links_in: int
    suspect_links_out: int
    review_state: str
    latest_round: int | None


@dataclass(frozen=True)
class Board:
    revision_id: UUID
    compliance_profile: str
    asil_level: str | None
    stages: tuple[tuple[str, str | None, tuple[BoardItem, ...]], ...]      # (v_stage, verified_by, items)
    suspect_link_count: int
    release_blockers: tuple[str, ...]


def _tags(c, revision: UUID) -> list[Tag]:
    return [Tag(*r) for r in c.execute(f"SELECT {_TAG_COLS} FROM wp2.work_product_tag WHERE design_revision_id = %s "
                                       "ORDER BY entity_kind, entity_id", (revision,)).fetchall()]


def _labels(c, revision: UUID, tags: list[Tag]) -> dict[UUID, str]:
    """The human key of each item: a requirement's key; for other kinds the kind and id (their owners expose no label
    port yet — WT-1 N-04)."""
    keys = dict(c.execute("SELECT id, key FROM req.requirement WHERE design_revision_id = %s", (revision,)).fetchall())
    return {t.entity_id: keys.get(t.entity_id) or f"{t.entity_kind} {t.entity_id}" for t in tags}


def _blockers(tags: list[Tag], labels: dict[UUID, str], states: dict[UUID, review.SubjectState], suspect: int) -> list[str]:
    out = [f"{suspect} suspect trace link(s) must be confirmed or re-traced"] if suspect else []
    for t in sorted(tags, key=lambda t: (V_STAGES.index(t.v_stage), labels[t.entity_id])):
        st = states.get(t.entity_id, review.SubjectState("NOT_REVIEWED", None))
        name = f"{t.v_stage} {labels[t.entity_id]}"
        if st.state in ("NOT_REVIEWED", "IN_REWORK", "REJECTED", "STALE", "SELF_APPROVED"):
            out.append(f"{name}: review state {st.state}; the latest round must accept the current content")
        elif not st.independent_approval_roles:
            out.append(f"{name}: no independent approval rests on review round {st.latest_round}")
        elif t.asil in SAFETY_ASIL and "SAFETY_MANAGER" not in st.independent_approval_roles:
            out.append(f"{name}: a safety work product ({t.asil}) needs a SAFETY_MANAGER sign-off")
    return out


# ---------------------------------------------------------------------- MOD-14's gate port (the freeze, the board)
def release_blockers(c, tenant: UUID, revision: UUID) -> list[str]:
    """Mode B reasons a RELEASE freeze of the revision is blocked now; empty in Mode A. Call as ``peep_wp2``."""
    if trace.revision_profile(c, tenant, revision) != trace.MODE_B:
        return []
    tags = _tags(c, revision)
    return _blockers(tags, _labels(c, revision, tags), review.subject_states(c, revision), trace.suspect_count(c, revision))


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
        is not of this revision and kind), STATUS_NOT_PERMITTED (AI actor).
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
            row = c.execute(
                "INSERT INTO wp2.work_product_tag (tenant_id, design_revision_id, entity_id, entity_kind, v_stage, "
                "process_group, base_practice, asil) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (design_revision_id, entity_id) DO UPDATE SET v_stage = EXCLUDED.v_stage, "
                f"process_group = EXCLUDED.process_group, base_practice = EXCLUDED.base_practice, asil = EXCLUDED.asil "
                f"RETURNING {_TAG_COLS}",
                (self.tenant, revision, entity_id, entity_kind, v_stage, process_group, base_practice, asil)).fetchone()
            return Tag(*row)

    def board(self, ctx: CallContext, revision: UUID) -> Board:
        """The seven stages in V order with their tagged work products. Timeout: 10 s. Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(10).check("get_vmodel_board")
        with self._uow() as c:
            profile = trace.revision_profile(c, self.tenant, revision)
            if profile is None or wp2.revision_state(c, revision) is None:
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            variant = c.execute("SELECT variant_id FROM wp2.design_revision WHERE id = %s", (revision,)).fetchone()[0]
            tags = _tags(c, revision)
            labels = _labels(c, revision, tags)
            states = review.subject_states(c, revision)
            into, out = trace.suspect_counts_by_item(c, revision)
            suspect = trace.suspect_count(c, revision)
        # MOD-02 owns the variant: its ASIL level is read through the workspace port, in a transaction of its own
        asil_level = WorkspaceServiceImpl(self.conn, self.tenant).get_variant(ctx, variant).asil_level
        none = review.SubjectState("NOT_REVIEWED", None)
        stages = []
        for stage in V_STAGES:
            items = sorted((BoardItem(t.entity_id, t.entity_kind, labels[t.entity_id], t.process_group, t.asil,
                                      into.get(t.entity_id, 0), out.get(t.entity_id, 0),
                                      states.get(t.entity_id, none).state, states.get(t.entity_id, none).latest_round)
                            for t in tags if t.v_stage == stage), key=lambda i: (i.label, str(i.entity_id)))
            stages.append((stage, VERIFIED_BY.get(stage), tuple(items)))
        blockers = _blockers(tags, labels, states, suspect) if profile == trace.MODE_B else []
        return Board(revision, profile, asil_level, tuple(stages), suspect, tuple(blockers))
