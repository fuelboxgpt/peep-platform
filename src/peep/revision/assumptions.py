"""SEooC assumptions of use (``wp2.assumption_of_use``, migration 0029) — PH-05 WP-05-001-CORE (ADR-089 §4; ADR-090
Q-2; ADR-092 §2.5; OWNER-ANSWERS-R1 A-05).

An item developed as a safety element out of context (the revision's pinned ASIL level is ``SEooC``) carries its
assumptions of use, each traced to the safety requirement it supports (``requirement_id``, a REQUIREMENT_REVISION entity
of the same revision). The requirement's work-product tag ``asil`` is its assumed ASIL (``asil_basis`` ASSUMED, computed
in ``peep.revision.vmodel``).

An assumption of use is CONTENT of the revision (entity kind ASSUMPTION_OF_USE, owner WP2): written only while DRAFT
with the N-115 edit check, copied into a child draft, deleted with its requirement. A child draft of a SEooC parent
whose variant is no longer SEooC still gets the parent's assumptions of use, as records flagged for review
(``flagged_for_review``; A-32): they are not changed there, only deleted. Its creation names its author
(CREATED) and a change is recorded through MOD-14's change port (CHANGED, suspect marks, review staleness). Mode B: a
write or delete by a user without AUTHOR is refused (A-24, A-30). Refusals: SEOOC_ASSUMPTION_REFUSED (not a SEooC revision, or the
target is not a requirement of the revision; also a database rule), RESOURCE_EXISTS (the key is taken).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.revision import state_port as wp2
from peep.revision import trace
from peep.shared.context import CallContext
from peep.shared.errors import PortError

KIND = "ASSUMPTION_OF_USE"
_COLS = "id, design_revision_id, key, requirement_id, statement, created_by, created_at, flagged_for_review"


@dataclass(frozen=True)
class AssumptionOfUse:
    id: UUID
    revision_id: UUID
    key: str
    requirement_id: UUID
    statement: str
    created_by: UUID
    created_at: datetime
    flagged_for_review: bool = False        # A-32: copied into a child draft that is no longer a SEooC


def _row(r) -> AssumptionOfUse:
    return AssumptionOfUse(*r)


def list_for_revision(c, revision: UUID) -> list[AssumptionOfUse]:
    """WP2's port: the revision's assumptions of use by key. Call as ``peep_wp2``."""
    return [_row(r) for r in c.execute(f"SELECT {_COLS} FROM wp2.assumption_of_use WHERE design_revision_id = %s "
                                       "ORDER BY key", (revision,)).fetchall()]


class AssumptionServiceImpl:
    """Role ``peep_wp2``; one transaction per operation."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp2", self.tenant)

    def list(self, ctx: CallContext, revision: UUID, requirement_id: UUID | None = None) -> list[AssumptionOfUse]:
        """Timeout: 5 s. Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(5).check("list_assumptions_of_use")
        with self._uow() as c:
            trace._visible(c, revision)
            items = list_for_revision(c, revision)
        return [a for a in items if requirement_id is None or a.requirement_id == requirement_id]

    def create(self, ctx: CallContext, revision: UUID, key: str, requirement_id: UUID, statement: str) -> AssumptionOfUse:
        """Timeout: 10 s. Errors: REVISION_NOT_FOUND, REVISION_FROZEN, REVISION_NOT_EDITABLE, REVISION_CONFLICT,
        SEOOC_ASSUMPTION_REFUSED, RESOURCE_EXISTS, APPROVAL_POLICY_VIOLATION (A-24), STATUS_NOT_PERMITTED (AI actor)."""
        ctx.with_budget(10).check("create_assumption_of_use")
        trace._human(ctx, "write assumptions of use")
        with self._uow() as c:
            self._writable(c, ctx, revision, requirement_id)
            if c.execute("SELECT 1 FROM wp2.assumption_of_use WHERE design_revision_id = %s AND key = %s",
                         (revision, key)).fetchone():
                raise PortError("RESOURCE_EXISTS", f"assumption of use {key} already exists in this revision")
            aid = uuid.uuid4()
            c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                      "design_revision_id) VALUES (%s,%s,%s,true,'CONTENT',%s)", (self.tenant, aid, KIND, revision))
            row = c.execute(f"INSERT INTO wp2.assumption_of_use (tenant_id, id, design_revision_id, key, requirement_id, "
                            f"statement, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING {_COLS}",
                            (self.tenant, aid, revision, key, requirement_id, statement, ctx.actor.id)).fetchone()
            trace.record_created(c, self.tenant, revision, KIND, aid, ctx.actor.id)
            return _row(row)

    def replace(self, ctx: CallContext, revision: UUID, aou_id: UUID, key: str, requirement_id: UUID,
                statement: str) -> AssumptionOfUse:
        """Replace key, requirement and statement; a change is recorded (suspect marks, staleness, CHANGED author).
        Errors: as ``create``; RESOURCE_NOT_FOUND (no such assumption of use in the revision)."""
        ctx.with_budget(10).check("put_assumption_of_use")
        trace._human(ctx, "write assumptions of use")
        with self._uow() as c:
            self._writable(c, ctx, revision, requirement_id)
            self._one(c, revision, aou_id)
            if c.execute("SELECT 1 FROM wp2.assumption_of_use WHERE design_revision_id = %s AND key = %s AND id <> %s",
                         (revision, key, aou_id)).fetchone():
                raise PortError("RESOURCE_EXISTS", f"assumption of use {key} already exists in this revision")
            before = trace.fingerprint(c, revision, KIND, aou_id)
            row = c.execute(f"UPDATE wp2.assumption_of_use SET key = %s, requirement_id = %s, statement = %s "
                            f"WHERE id = %s RETURNING {_COLS}", (key, requirement_id, statement, aou_id)).fetchone()
            trace.record_item_change(c, self.tenant, revision, KIND, aou_id, ctx.actor.id, before)
            return _row(row)

    def delete(self, ctx: CallContext, revision: UUID, aou_id: UUID) -> None:
        """Errors: REVISION_NOT_FOUND, REVISION_FROZEN, REVISION_NOT_EDITABLE, REVISION_CONFLICT, RESOURCE_NOT_FOUND,
        APPROVAL_POLICY_VIOLATION (Mode B re-trace rule for an end of a suspect link), STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("delete_assumption_of_use")
        trace._human(ctx, "delete assumptions of use")
        with self._uow() as c:
            trace._editable(c, revision, ctx)
            self._one(c, revision, aou_id)
            trace.require_author(c, self.tenant, revision, ctx.actor.id, "deleting an assumption of use")   # A-30
            retraced = trace.check_retrace(c, self.tenant, revision, ctx.actor.id, item_ids=[aou_id],
                                           what="delete an end of")
            trace.record_retrace(c, self.tenant, revision, ctx, retraced)
            c.execute("DELETE FROM wp2.assumption_of_use WHERE id = %s", (aou_id,))

    # ------------------------------------------------------------------ helpers
    def _writable(self, c, ctx: CallContext, revision: UUID, requirement_id: UUID) -> None:
        if wp2.revision_state(c, revision) is None:
            raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
        trace._editable(c, revision, ctx)
        level = c.execute("SELECT platform.revision_asil_level(%s,%s)", (self.tenant, revision)).fetchone()[0]
        if level != "SEooC":
            raise PortError("SEOOC_ASSUMPTION_REFUSED", f"revision {revision} is not developed as a SEooC "
                            f"(ASIL level {level or 'UNKNOWN'}); assumptions of use are recorded only for a SEooC",
                            details={"rule": "SEooC revisions only", "asil_level": level})
        if not trace.entity_exists(c, revision, "REQUIREMENT_REVISION", requirement_id):
            raise PortError("SEOOC_ASSUMPTION_REFUSED", f"{requirement_id} is not a requirement of this revision",
                            details={"rule": "supports a requirement of the revision", "requirement_id": str(requirement_id)})
        trace.require_author(c, self.tenant, revision, ctx.actor.id, "writing an assumption of use")    # A-24

    @staticmethod
    def _one(c, revision: UUID, aou_id: UUID) -> None:
        if c.execute("SELECT 1 FROM wp2.assumption_of_use WHERE id = %s AND design_revision_id = %s",
                     (aou_id, revision)).fetchone() is None:
            raise PortError("RESOURCE_NOT_FOUND", f"assumption of use {aou_id} not found in this revision",
                            details={"kind": "assumption_of_use", "id": str(aou_id)})
