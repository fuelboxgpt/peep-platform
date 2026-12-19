"""MOD-07 pin maps and footprints of a component revision (task S6-SCH; OI-150; N_contracts I-10 "pin maps", I-13
``get_pin_map``, ``get_footprint``; Rev 3.0 I.3 "component revision must provide a pin map matching the symbol").

A pin map belongs to one (component revision, symbol definition ``package@version:SYMBOL``) and maps every symbol pin
number to the component's pin (pad) name. It is tenant knowledge like the component revision and insert-only: a changed
map is a new component revision or a new symbol version (DR-066 "component revisions immutable"). The FIXTURE flag is
the component revision's, set by the database. A map that does not name exactly the symbol's pins is refused with
PIN_MAP_MISMATCH (T-SCH-05). The pad side of a footprint (``pcb.footprint_map``, FOOTPRINT_PAD_MISMATCH) is Part K
(S8-PCB); here a footprint records its reference and pad names only.

Role ``peep_wp6`` (MOD-07). The symbol definition is read through MOD-04's knowledge module as ``peep_wp2``.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg

from peep.components.service import load_revision
from peep.db.session import as_module, unit_of_work
from peep.knowledge import symbol_library as symlib
from peep.shared.actors import ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError

MAX_PIN_NAME = 64


@dataclass(frozen=True)
class PinMap:
    component_revision_id: UUID
    symbol_ref: str
    pins: dict[str, str]
    fixture: bool


@dataclass(frozen=True)
class Footprint:
    id: UUID
    component_revision_id: UUID
    footprint_ref: str
    pads: tuple[str, ...]
    fixture: bool


def pin_map_problems(symbol: symlib.SymbolDefinition, pins: dict[str, Any]) -> list[str]:
    """Why ``pins`` does not match ``symbol`` (empty: compatible): every symbol pin mapped, no other pin, each to a
    non-empty pad name."""
    want = {p.number for p in symbol.pins}
    out = [f"symbol pin {n} is not mapped" for n in sorted(want - set(pins))]
    out += [f"pin {n} is not a pin of {symbol.ref}" for n in sorted(set(pins) - want)]
    out += [f"pin {n}: the component pin name must be a non-empty text of at most {MAX_PIN_NAME} characters"
            for n, v in sorted(pins.items()) if n in want and not (isinstance(v, str) and 0 < len(v.strip()) <= MAX_PIN_NAME)]
    return out


# ---------------------------------------------------------------------------------------------- port (I-13)
def get_pin_map(c, component_revision: UUID, symbol_ref: str) -> PinMap | None:
    """I-13 ``get_pin_map``. Call as ``peep_wp6``."""
    r = c.execute("SELECT component_revision_id, symbol_ref, pins, fixture FROM comp.pin_map "
                  "WHERE component_revision_id = %s AND symbol_ref = %s", (component_revision, symbol_ref)).fetchone()
    return PinMap(r[0], r[1], dict(r[2]), r[3]) if r else None


def get_footprints(c, component_revision: UUID) -> list[Footprint]:
    """I-13 ``get_footprint``: every footprint recorded for the component revision, by reference. Call as ``peep_wp6``."""
    return [Footprint(r[0], r[1], r[2], tuple(r[3]), r[4]) for r in c.execute(
        "SELECT id, component_revision_id, footprint_ref, pads, fixture FROM comp.footprint "
        "WHERE component_revision_id = %s ORDER BY footprint_ref", (component_revision,)).fetchall()]


def reference(c, component_revision: UUID) -> str:
    """The component revision's reference ``MFR:MPN#REV`` (serialisation by key). Call as ``peep_wp6``."""
    return load_revision(c, component_revision).reference


# ---------------------------------------------------------------------------------------------- service
class PinMapServiceImpl:
    """Pin maps and footprints; each operation is one transaction as ``peep_wp6`` for ``tenant_id``."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp6", self.tenant)

    @staticmethod
    def _writer(ctx: CallContext) -> None:
        if ctx.actor.kind == ActorKind.AI:
            raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot write the component library; it may only propose",
                            details={"status": "WRITE", "actor_kind": "AI"})

    def create_pin_map(self, ctx: CallContext, component_revision: UUID, symbol_ref: str,
                       pins: dict[str, Any]) -> PinMap:
        """Record the pin map of a component revision for a symbol. Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND (component revision, library or symbol), REQ_SCHEMA_INVALID, PIN_MAP_MISMATCH,
        RESOURCE_EXISTS, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("create_pin_map")
        self._writer(ctx)
        if not isinstance(pins, dict) or not pins:
            raise PortError("REQ_SCHEMA_INVALID", "pins: an object of symbol pin number -> component pin name",
                            details={"field": "pins"})
        with self._uow() as c:
            load_revision(c, component_revision)                       # RESOURCE_NOT_FOUND for another tenant's
            with as_module(c, "peep_wp2"):
                sym = symlib.symbol_definition(c, symbol_ref)
            found = pin_map_problems(sym, pins)
            if found:
                raise PortError("PIN_MAP_MISMATCH", f"the pin map does not match {symbol_ref}: {'; '.join(found[:5])}",
                                details={"symbol_ref": symbol_ref, "problems": found})
            from psycopg.types.json import Jsonb
            c.execute("INSERT INTO comp.pin_map (tenant_id, component_revision_id, symbol_ref, pins, fixture, created_by) "
                      "VALUES (%s,%s,%s,%s,false,%s)",
                      (self.tenant, component_revision, symbol_ref, Jsonb({k: v.strip() for k, v in pins.items()}),
                       ctx.actor.id))
            return get_pin_map(c, component_revision, symbol_ref)

    def list_pin_maps(self, ctx: CallContext, component_revision: UUID) -> list[PinMap]:
        """Timeout: 5 s. Errors: RESOURCE_NOT_FOUND."""
        ctx.with_budget(5).check("list_pin_maps")
        with self._uow() as c:
            load_revision(c, component_revision)
            return [PinMap(r[0], r[1], dict(r[2]), r[3]) for r in c.execute(
                "SELECT component_revision_id, symbol_ref, pins, fixture FROM comp.pin_map "
                "WHERE component_revision_id = %s ORDER BY symbol_ref", (component_revision,)).fetchall()]

    def create_footprint(self, ctx: CallContext, component_revision: UUID, footprint_ref: str,
                         pads: list[str]) -> Footprint:
        """Record a footprint reference and its pad names. Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND, REQ_SCHEMA_INVALID, RESOURCE_EXISTS, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("create_footprint")
        self._writer(ctx)
        clean = [p.strip() for p in pads if isinstance(p, str)]
        if not clean or len(clean) != len(pads) or any(not p or len(p) > MAX_PIN_NAME for p in clean) \
                or len(set(clean)) != len(clean):
            raise PortError("REQ_SCHEMA_INVALID", "pads: distinct non-empty pad names", details={"field": "pads"})
        with self._uow() as c:
            load_revision(c, component_revision)
            fid = uuid.uuid4()
            c.execute("INSERT INTO comp.footprint (tenant_id, id, component_revision_id, footprint_ref, pads, fixture, "
                      "created_by) VALUES (%s,%s,%s,%s,%s,false,%s)",
                      (self.tenant, fid, component_revision, footprint_ref, clean, ctx.actor.id))
            return next(f for f in get_footprints(c, component_revision) if f.id == fid)

    def list_footprints(self, ctx: CallContext, component_revision: UUID) -> list[Footprint]:
        """Timeout: 5 s. Errors: RESOURCE_NOT_FOUND."""
        ctx.with_budget(5).check("list_footprints")
        with self._uow() as c:
            load_revision(c, component_revision)
            return get_footprints(c, component_revision)
