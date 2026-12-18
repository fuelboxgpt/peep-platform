"""MOD-07 component lifecycle events (task S6-BOM, ADR-107; Rev 3.0 H.4 lifecycle, H.10 LIFECYCLE_BLOCKED).

``comp.lifecycle_event`` is insert-only tenant knowledge: one event states the lifecycle status of a component
(PRODUCTION, NRND, LAST_TIME_BUY, OBSOLETE) from a date on, with the source of the statement. The status in force on a
date is the newest event whose date has come; a component without an event has the status UNKNOWN, never PRODUCTION
(LS-10). Entered by a person or a service; an AI actor cannot write it (N-01). FIXTURE components get FIXTURE events
(the flag is inherited by a composite key).

Owns the table through role ``peep_wp6``; the BOM module reads through ``peep.components.ports.part_views``.
"""

from __future__ import annotations

import datetime as _dt
import uuid
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.shared.actors import ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError

STATES = ("PRODUCTION", "NRND", "LAST_TIME_BUY", "OBSOLETE")
MAX_YEARS = 50


@dataclass(frozen=True)
class LifecycleEventInfo:
    id: UUID
    component_id: UUID
    lifecycle_status: str
    effective_on: _dt.date
    source_note: str
    fixture: bool
    recorded_by: UUID
    created_at: _dt.datetime


def current_status(c, component_ids: list[UUID], as_of: _dt.date | None = None) -> dict[UUID, tuple[str, _dt.date]]:
    """component id -> (status, effective date) in force on ``as_of`` (default: the database's today). A component with
    no event that has come is absent. Call as ``peep_wp6``."""
    if not component_ids:
        return {}
    rows = c.execute(
        "SELECT DISTINCT ON (component_id) component_id, lifecycle_status, effective_on FROM comp.lifecycle_event "
        "WHERE component_id = ANY(%s) AND effective_on <= coalesce(%s::date, current_date) "
        "ORDER BY component_id, effective_on DESC, seq DESC", (list(component_ids), as_of)).fetchall()
    return {r[0]: (r[1], r[2]) for r in rows}


class LifecycleServiceImpl:
    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp6", self.tenant)

    def record(self, ctx: CallContext, component: UUID, status: str, effective_on: _dt.date,
               source_note: str) -> LifecycleEventInfo:
        ctx.with_budget(5).check("record_lifecycle_event")
        if ctx.actor.kind == ActorKind.AI:
            raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot record a lifecycle event (N-01)",
                            details={"status": "WRITE", "actor_kind": "AI"})
        if status not in STATES:
            raise PortError("REQ_SCHEMA_INVALID", f"lifecycle_status: one of {', '.join(STATES)}",
                            details={"field": "lifecycle_status"})
        if not isinstance(source_note, str) or not 1 <= len(source_note.strip()) <= 500:
            raise PortError("REQ_SCHEMA_INVALID", "source_note: 1 to 500 characters (where the statement comes from)",
                            details={"field": "source_note"})
        if not isinstance(effective_on, _dt.date) or abs(effective_on.year - _dt.date.today().year) > MAX_YEARS:
            raise PortError("REQ_SCHEMA_INVALID", f"effective_on: a date within {MAX_YEARS} years of today",
                            details={"field": "effective_on"})
        with self._uow() as c:
            k = c.execute("SELECT fixture FROM comp.component WHERE id = %s", (component,)).fetchone()
            if k is None:
                raise PortError("RESOURCE_NOT_FOUND", f"component {component} not found",
                                details={"kind": "component", "id": str(component)})
            eid = uuid.uuid4()
            c.execute("INSERT INTO comp.lifecycle_event (tenant_id, id, component_id, lifecycle_status, effective_on, "
                      "source_note, fixture, recorded_by, recorded_by_kind) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, eid, component, status, effective_on, source_note.strip(), k[0], ctx.actor.id,
                       ctx.actor.kind.value))
            return self._row(c, eid)

    def list(self, ctx: CallContext, component: UUID) -> tuple[list[LifecycleEventInfo], tuple[str, Any] | None]:
        """Every event of a component, newest first, and the status in force today."""
        ctx.with_budget(5).check("list_lifecycle_events")
        with self._uow() as c:
            if not c.execute("SELECT 1 FROM comp.component WHERE id = %s", (component,)).fetchone():
                raise PortError("RESOURCE_NOT_FOUND", f"component {component} not found",
                                details={"kind": "component", "id": str(component)})
            rows = c.execute("SELECT id FROM comp.lifecycle_event WHERE component_id = %s "
                             "ORDER BY effective_on DESC, seq DESC", (component,)).fetchall()
            return [self._row(c, r[0]) for r in rows], current_status(c, [component]).get(component)

    @staticmethod
    def _row(c, eid: UUID) -> LifecycleEventInfo:
        r = c.execute("SELECT id, component_id, lifecycle_status, effective_on, source_note, fixture, recorded_by, "
                      "created_at FROM comp.lifecycle_event WHERE id = %s", (eid,)).fetchone()
        return LifecycleEventInfo(*r)
