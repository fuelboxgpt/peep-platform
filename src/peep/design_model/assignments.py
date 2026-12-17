"""MM-05.09 assignment service: component revisions on design positions (task S3-COMP; B.8, OD-08 a, DR-066).

B.8: "A ComponentAssignment is design data. It assigns a component revision to a design object that has a component
role ... Component data are read through, never copied into parameter instances." OD-08 option (a) (S3-Q3 a, the
register's recommendation, PROPOSED): a multiplicity on the assignment ("3 × this module in parallel"), currents shared
equally; per-device objects (b) are not built.

Rules: the target is a LEAF design object whose slot has a component role; the component type must be one the role
accepts (``ROLE_TYPES``, NEW, PROPOSED — the topology rule TC-07 "assigned type allowed" is its knowledge form, not
built); the component revision must be LOCKED (its content hash is pinned in lockfile section D); a revision that is
not APPROVED_FOR_DESIGN is allowed in a DRAFT and flagged at freeze (H.3). Writes are DRAFT edits with the N-115 check
(If-Match), refused on a FROZEN revision (database trigger tr3 as well); an AI actor may not write (N-01). Each write
pins section D and, in section A, the PARAMETER packages whose read-through definitions apply to the position.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from uuid import UUID

import psycopg

from peep.components import ports as comp_port
from peep.db.session import as_module, unit_of_work
from peep.design_model import revision_port as own_port
from peep.parameters import revision_port as wp3_port
from peep.revision import lockfile as wp2_lockfile
from peep.revision import state_port as wp2
from peep.shared.actors import ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError

#: component role (slot) -> component types it accepts (NEW, S3-COMP, PROPOSED; DR-066 item 6)
ROLE_TYPES: dict[str, frozenset[str]] = {
    "CONTROLLED_SWITCH": frozenset({"IGBT_MODULE", "IGBT", "SI_MOSFET", "SIC_MOSFET"}),
    "REVERSE_PATH_DIODE": frozenset({"DIODE"}),
    # S4-TOPO (DR-077, PROPOSED; owner answer 1b of 2026-12-13): the clamp positions Dc1, Dc2 of the diode-clamped NPC
    "CLAMP_PATH": frozenset({"DIODE"}),
    "CAPACITOR_BANK": frozenset({"FILM_CAPACITOR", "ELECTROLYTIC_CAPACITOR", "CERAMIC_CAPACITOR"}),
    # S3-MAG (DR-070, PROPOSED): the output inductor and the candidate cores of the G-10 core search (D.14.3)
    "OUTPUT_INDUCTOR": frozenset({"MAGNETIC_CORE", "INDUCTOR"}),
    "CORE_CANDIDATE": frozenset({"MAGNETIC_CORE"}),
}
MAX_MULTIPLICITY = 1000


@dataclass(frozen=True)
class AssignmentInfo:
    id: UUID
    path: str
    object_type: str
    component_role: str | None
    component_revision_id: UUID
    component_revision: str
    multiplicity: int
    current_sharing: str
    approval: str
    fixture: bool
    content_hash: str


def editable(c, ctx: CallContext, revision: UUID) -> None:
    """The write checks of an assignment: no AI actor (N-01), a DRAFT revision, the N-115 If-Match check."""
    if ctx.actor.kind == ActorKind.AI:
        raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot assign components; it may only propose (N-01)",
                        details={"status": "ASSIGN", "actor_kind": "AI"})
    with as_module(c, "peep_wp2"):
        wp2.require_draft(c, revision)
        wp2.claim_edit(c, revision, ctx.expected_version)


def assign_position(c, tenant: UUID, ctx: CallContext, revision: UUID, path: str, component_revision: UUID,
                    multiplicity: int = 1) -> None:
    """WP4A's assignment port (S3-SEL, DR-072 item 7): every rule of ``AssignmentServiceImpl.assign`` inside the caller's
    open transaction. Call as ``peep_wp4a``. The selection service uses it for a candidate in its scratch scope and for
    an applied selection (several positions, one If-Match, one transaction with the decision record)."""
    if isinstance(multiplicity, bool) or not isinstance(multiplicity, int) or not 1 <= multiplicity <= MAX_MULTIPLICITY:
        raise PortError("REQ_SCHEMA_INVALID", f"multiplicity: an integer from 1 to {MAX_MULTIPLICITY} (OD-08 a)",
                        details={"field": "multiplicity"})
    editable(c, ctx, revision)
    obj = c.execute("SELECT o.id, t.key, t.kind, sd.component_role FROM wp4a.design_object o "
                    "JOIN wp4a.object_type t ON t.id = o.object_type_id LEFT JOIN wp4a.slot_def sd "
                    "ON sd.id = o.slot_def_id WHERE o.design_revision_id = %s AND o.path = %s",
                    (revision, path)).fetchone()
    if obj is None:
        raise PortError("PATH_NOT_FOUND", f"{path} is not a design object of revision {revision}",
                        details={"element_path": path, "revision": str(revision)})
    oid, otype, okind, role = obj
    if okind != "LEAF" or role is None:
        raise PortError("COMPONENT_ROLE_MISMATCH", f"{path} ({otype}) has no component role; components are "
                        "assigned to leaf positions (B.8)", details={"element_path": path, "role": role})
    with as_module(c, "peep_wp6"):
        pin = comp_port.pinnable(c, component_revision)
    if pin.state != "LOCKED":
        raise PortError("COMPONENT_REVISION_OPEN", f"component revision {pin.reference} is OPEN; lock it first so "
                        "its content hash can be pinned (I-10)", details={"revision": str(component_revision)})
    if pin.component_type not in ROLE_TYPES.get(role, frozenset()):
        raise PortError("COMPONENT_ROLE_MISMATCH", f"{pin.reference} is a {pin.component_type}; role {role} of "
                        f"{path} accepts {', '.join(sorted(ROLE_TYPES.get(role, ()))) or 'no component type yet'}",
                        details={"element_path": path, "role": role, "component_type": pin.component_type})
    with as_module(c, "peep_wp2"):
        pinned = wp2_lockfile.pinned_package_ids(c, revision)
    with as_module(c, "peep_wp3"):
        defs = {d["key"]: d for d in wp3_port.read_through_definitions(c, otype)}
        defs |= {d["key"]: d for d in wp3_port.read_through_definitions(c, otype, pinned)}
    c.execute("DELETE FROM wp4a.component_assignment WHERE design_revision_id = %s AND design_object_id = %s",
              (revision, oid))
    aid = uuid.uuid4()
    c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
              "design_revision_id) VALUES (%s,%s,'COMPONENT_ASSIGNMENT',true,'CONTENT',%s)",
              (tenant, aid, revision))
    c.execute("INSERT INTO wp4a.component_assignment (tenant_id, id, design_revision_id, design_object_id, "
              "element_path, component_revision_id, multiplicity) VALUES (%s,%s,%s,%s,%s,%s,%s)",
              (tenant, aid, revision, oid, path, component_revision, multiplicity))
    with as_module(c, "peep_wp2"):
        wp2_lockfile.pin_component(c, tenant, revision, path, component_revision, multiplicity,
                                   pin.content_hash, sorted({d["package_version_id"] for d in defs.values()}))


def assignment_infos(c, revision: UUID, paths: list[str]) -> list[AssignmentInfo]:
    """The assignment records of ``paths`` (WP4A's port; call as ``peep_wp4a``)."""
    return [AssignmentServiceImpl._one(c, revision, p) for p in paths]


class AssignmentServiceImpl:
    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp4a", self.tenant)

    @staticmethod
    def _editable(c, ctx: CallContext, revision: UUID) -> None:
        editable(c, ctx, revision)
        with as_module(c, "peep_wp2"):
            wp2.require_author(c, revision, ctx.actor.id, "assigning components")              # A-30, A-38

    def assign(self, ctx: CallContext, revision: UUID, path: str, component_revision: UUID,
               multiplicity: int = 1) -> AssignmentInfo:
        """Assign (or re-assign) ``component_revision`` to the position ``path`` with ``multiplicity`` parallel devices."""
        ctx.with_budget(10).check("assign_component")
        with self._uow() as c:
            with as_module(c, "peep_wp2"):
                wp2.require_author(c, revision, ctx.actor.id, "assigning components")          # A-30, A-38
            assign_position(c, self.tenant, ctx, revision, path, component_revision, multiplicity)
            return self._one(c, revision, path)

    def unassign(self, ctx: CallContext, revision: UUID, path: str) -> None:
        ctx.with_budget(10).check("unassign_component")
        with self._uow() as c:
            self._editable(c, ctx, revision)
            if not c.execute("DELETE FROM wp4a.component_assignment WHERE design_revision_id = %s AND element_path = %s "
                             "RETURNING id", (revision, path)).fetchone():
                raise PortError("RESOURCE_NOT_FOUND", f"no component is assigned to {path}",
                                details={"kind": "component assignment", "id": path})
            with as_module(c, "peep_wp2"):
                wp2_lockfile.unpin_component(c, revision, path)

    def list(self, ctx: CallContext, revision: UUID) -> list[AssignmentInfo]:
        ctx.with_budget(5).check("list_assignments")
        with self._uow() as c:
            with as_module(c, "peep_wp2"):
                if wp2.revision_state(c, revision) is None:
                    raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            return [self._one(c, revision, a.path) for a in own_port.assignments(c, revision)]

    @staticmethod
    def _one(c, revision: UUID, path: str) -> AssignmentInfo:
        a = next(x for x in own_port.assignments(c, revision) if x.path == path)
        aid = c.execute("SELECT id FROM wp4a.component_assignment WHERE design_revision_id = %s AND element_path = %s",
                        (revision, path)).fetchone()[0]
        with as_module(c, "peep_wp6"):
            pin = comp_port.pinnable(c, a.component_revision_id)
        return AssignmentInfo(aid, a.path, a.object_type, a.component_role, a.component_revision_id, pin.reference,
                              a.multiplicity, a.current_sharing, pin.approval, pin.fixture, pin.content_hash or "")
