"""MOD-09 electrical design repository (MM-09.01), symbol instances from the symbol library (MM-09.02), refdes allocator
(MM-09.03) and connectivity (MM-09.04) — task S6-SCH (Rev 3.0 Part I.1–I.6, I.9 I-15, I.11).

The electrical design is CONTENT of its design revision (I.11): every write is a DRAFT edit with the N-115 If-Match
check and the Mode B AUTHOR rule (A-30, A-38), refused on a FROZEN revision with REVISION_FROZEN (T-SCH-11; database
trigger tr3 as well). An AI actor never writes (N-01). Each operation is one transaction as ``peep_sch``; other modules
are read through their ports under their own roles (WP2 state, WP4A topology, MOD-07 pin maps, MOD-04 symbols).

Rules held in the database too (LS-14): a pin is on at most one net (PK, KB-1 / T-1 mirror); a no-connect pin is never
on a net; refdes unique per design except units of one part; a component revision bound to a symbol has a pin map for
it (FK to ``comp.pin_map``, PIN_MAP_MISMATCH).
"""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from peep.components import pinmap as comp_pinmap
from peep.db.session import as_module, unit_of_work
from peep.design_model import revision_port as wp4a_port
from peep.knowledge import symbol_library as symlib
from peep.revision import lockfile as wp2_lockfile
from peep.revision import state_port as wp2
from peep.shared.actors import ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError

ROLE = "peep_sch"
REFDES = re.compile(r"^([A-Z]{1,4})([1-9][0-9]{0,4})$")
NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,63}$")
#: a net name may hold "/" (KiCad hierarchical names, topology paths), but no empty segment and no final segment
#: "members", no segment "." or ".." (HTTP clients normalise dot segments: PR-S6-SCH-016), so every net stays
#: addressable through .../nets/{name} (S6SCH-N-20, PR-S6-SCH-004); the DB CHECK agrees
NET_NAME = re.compile(r"^(?!.*//)(?!.*/$)(?!.*/members$)(?!(?:.*/)?\.{1,2}(?:/|$))[A-Za-z0-9_+/~.#\[\]-]{1,128}$")
GROUP = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
INSULATION = ("FUNCTIONAL", "BASIC", "SUPPLEMENTARY", "REINFORCED", "DOUBLE")
MAX_REFDES_NUMBER = 99999


# ---------------------------------------------------------------------------------------------- shared helpers
def schema_error(field_name: str, message: str) -> PortError:
    return PortError("REQ_SCHEMA_INVALID", message, details={"field": field_name})


def not_found(kind: str, ident: Any) -> PortError:
    return PortError("RESOURCE_NOT_FOUND", f"{kind} {ident} not found", details={"kind": kind, "id": str(ident)})


def human(ctx: CallContext, what: str) -> None:
    if ctx.actor.kind == ActorKind.AI:
        raise PortError("STATUS_NOT_PERMITTED", f"an AI actor cannot {what}; it may only propose (N-01)",
                        details={"status": "WRITE", "actor_kind": "AI"})


def design_row(c, ed: UUID) -> tuple[UUID, str]:
    """(design revision, name) of an electrical design the tenant sees (row-level security), else RESOURCE_NOT_FOUND."""
    row = c.execute("SELECT design_revision_id, name FROM sch.electrical_design WHERE id = %s", (ed,)).fetchone()
    if row is None:
        raise not_found("electrical design", ed)
    return row[0], row[1]


def editable(c, ctx: CallContext, revision: UUID, what: str) -> None:
    """DRAFT edit checks: no AI actor, DRAFT state (REVISION_FROZEN on a frozen one), Mode B AUTHOR, N-115 If-Match."""
    human(ctx, what)
    with as_module(c, "peep_wp2"):
        wp2.require_draft(c, revision)
        wp2.require_author(c, revision, ctx.actor.id, what)
        wp2.claim_edit(c, revision, ctx.expected_version)


def visible_revision(c, revision: UUID) -> None:
    with as_module(c, "peep_wp2"):
        if wp2.revision_state(c, revision) is None:
            raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")


def symbol_ids(c, ed: UUID, refdes: str) -> list[tuple[UUID, int]]:
    rows = c.execute("SELECT id, unit FROM sch.symbol_instance WHERE electrical_design_id = %s AND refdes = %s "
                     "ORDER BY unit", (ed, refdes)).fetchall()
    if not rows:
        raise not_found("symbol", refdes)
    return [(r[0], r[1]) for r in rows]


def pin_of(c, ed: UUID, refdes: str, pin: str) -> tuple[UUID, str]:
    """(symbol instance id, pin number) of pin ``pin`` of the part ``refdes`` (any unit)."""
    symbol_ids(c, ed, refdes)
    row = c.execute("SELECT p.symbol_instance_id, p.pin_number FROM sch.pin_instance p JOIN sch.symbol_instance s "
                    "ON s.id = p.symbol_instance_id WHERE s.electrical_design_id = %s AND s.refdes = %s "
                    "AND p.pin_number = %s", (ed, refdes, pin)).fetchone()
    if row is None:
        raise not_found("pin", f"{refdes}.{pin}")
    return row[0], row[1]


def net_id(c, ed: UUID, name: str) -> UUID:
    row = c.execute("SELECT id FROM sch.net WHERE electrical_design_id = %s AND name = %s", (ed, name)).fetchone()
    if row is None:
        raise not_found("net", name)
    return row[0]


def _optional_id(c, table: str, ed: UUID, name: str | None, kind: str) -> UUID | None:
    if name is None:
        return None
    row = c.execute(f"SELECT id FROM {table} WHERE electrical_design_id = %s AND name = %s", (ed, name)).fetchone()
    if row is None:
        raise not_found(kind, name)
    return row[0]


def pin_map_check(c, symbol: symlib.SymbolDefinition, component_revision: UUID) -> None:
    """PIN_MAP_MISMATCH unless the component revision has a pin map for the symbol that names exactly its pins
    (I.3, I.5, T-SCH-05). Reads MOD-07 through its port."""
    with as_module(c, "peep_wp6"):
        from peep.components.service import load_revision
        load_revision(c, component_revision)                        # RESOURCE_NOT_FOUND (also another tenant's)
        pm = comp_pinmap.get_pin_map(c, component_revision, symbol.ref)
    if pm is None:
        raise PortError("PIN_MAP_MISMATCH", f"component revision {component_revision} has no pin map for {symbol.ref}",
                        details={"symbol_ref": symbol.ref, "component_revision_id": str(component_revision)})
    found = comp_pinmap.pin_map_problems(symbol, pm.pins)
    if found:
        raise PortError("PIN_MAP_MISMATCH", f"the pin map of {component_revision} does not match {symbol.ref}: "
                        f"{'; '.join(found[:5])}", details={"symbol_ref": symbol.ref, "problems": found})


def assignment_check(c, revision: UUID, design_object_path: str | None, component_revision: UUID | None) -> None:
    """ASSIGNMENT_MISMATCH when a symbol realising a topology position uses another component revision than the one
    assigned to that position (I.5, T-SCH-08). An unassigned position, or an unbound symbol, is not refused here; the
    semantic check reports an assigned position whose symbol is unbound."""
    if design_object_path is None or component_revision is None:
        return
    with as_module(c, "peep_wp4a"):
        assigned = {a.path: a.component_revision_id for a in wp4a_port.assignments(c, revision)}
    if design_object_path in assigned and assigned[design_object_path] != component_revision:
        raise PortError("ASSIGNMENT_MISMATCH", f"{design_object_path} is assigned component revision "
                        f"{assigned[design_object_path]}; the symbol uses {component_revision}",
                        details={"element_path": design_object_path, "assigned": str(assigned[design_object_path]),
                                 "symbol": str(component_revision)})


# ---------------------------------------------------------------------------------------------- read model
@dataclass(frozen=True)
class PinView:
    number: str
    name: str
    electrical_type: str
    functional_role: str | None
    topology_terminal: str | None
    net: str | None
    no_connect: str | None


@dataclass(frozen=True)
class SymbolView:
    id: UUID
    refdes: str
    unit: int
    symbol_ref: str
    component_revision_id: UUID | None
    dnp: bool
    design_object_path: str | None
    design_object_current: bool
    block_instance: str | None
    pins: tuple[PinView, ...]


@dataclass(frozen=True)
class NetView:
    id: UUID
    name: str
    net_class: str | None
    power_domain: str | None
    topology_net_path: str | None
    topology_net_current: bool | None
    members: tuple[str, ...]                   # "REFDES.PIN", sorted


@dataclass(frozen=True)
class DesignView:
    id: UUID
    revision_id: UUID
    name: str
    assembly_ref: str | None
    net_classes: tuple[dict[str, Any], ...]
    power_domains: tuple[dict[str, Any], ...]
    nets: tuple[NetView, ...]
    symbols: tuple[SymbolView, ...]
    isolation_boundaries: tuple[dict[str, Any], ...]
    blocks: tuple[dict[str, Any], ...]
    block_instances: tuple[dict[str, Any], ...]
    counts: dict[str, int] = field(default_factory=dict)


def load_view(c, ed: UUID) -> DesignView:
    """The whole design by name (call as ``peep_sch``)."""
    revision, name = design_row(c, ed)
    assembly = c.execute("SELECT assembly_ref FROM sch.electrical_design WHERE id = %s", (ed,)).fetchone()[0]
    nets_by_id = {r[0]: r for r in c.execute(
        "SELECT n.id, n.name, nc.name, pd.name, n.topology_net_path, n.topology_net_id FROM sch.net n "
        "LEFT JOIN sch.net_class nc ON nc.id = n.net_class_id LEFT JOIN sch.power_domain pd ON pd.id = n.power_domain_id "
        "WHERE n.electrical_design_id = %s", (ed,)).fetchall()}
    refdes_of = {r[0]: r[1] for r in c.execute("SELECT id, refdes FROM sch.symbol_instance WHERE electrical_design_id = %s",
                                               (ed,)).fetchall()}
    members: dict[UUID, list[str]] = {}
    on_net: dict[tuple[UUID, str], str] = {}
    for nid, sid, pin in c.execute("SELECT net_id, symbol_instance_id, pin_number FROM sch.net_member "
                                   "WHERE electrical_design_id = %s", (ed,)).fetchall():
        members.setdefault(nid, []).append(f"{refdes_of[sid]}.{pin}")
        on_net[(sid, pin)] = nets_by_id[nid][1]
    nc = {(r[0], r[1]): r[2] for r in c.execute("SELECT symbol_instance_id, pin_number, reason FROM sch.no_connect "
                                                "WHERE electrical_design_id = %s", (ed,)).fetchall()}
    obj_ids = [r[0] for r in c.execute("SELECT design_object_id FROM sch.symbol_instance WHERE electrical_design_id = %s "
                                       "AND design_object_id IS NOT NULL", (ed,)).fetchall()]
    with as_module(c, "peep_wp4a"):
        topo = wp4a_port.topology_nets(c, revision)
        obj_paths = wp4a_port.design_object_paths(c, revision, obj_ids)
    nets = tuple(sorted((NetView(
        nid, r[1], r[2], r[3], r[4],
        None if r[4] is None else (r[5] is not None and r[5] in topo and topo[r[5]].active_id == r[5]
                                   and topo[r[5]].path == r[4]),
        tuple(sorted(members.get(nid, ())))) for nid, r in nets_by_id.items()), key=lambda n: n.name))
    pins: dict[UUID, list[PinView]] = {}
    for sid, num, pname, et, role, term in c.execute(
            "SELECT p.symbol_instance_id, p.pin_number, p.pin_name, p.electrical_type, p.functional_role, "
            "p.topology_terminal FROM sch.pin_instance p WHERE p.electrical_design_id = %s", (ed,)).fetchall():
        pins.setdefault(sid, []).append(PinView(num, pname, et, role, term, on_net.get((sid, num)), nc.get((sid, num))))
    symbols = tuple(SymbolView(
        r[0], r[1], r[2], r[3], r[4], r[5], r[7], r[6] is not None and obj_paths.get(r[6]) == r[7], r[8],
        tuple(sorted(pins.get(r[0], []), key=lambda p: _pin_key(p.number))))
        for r in c.execute(
            "SELECT s.id, s.refdes, s.unit, s.symbol_ref, s.component_revision_id, s.dnp, s.design_object_id, "
            "s.design_object_path, b.instance_path FROM sch.symbol_instance s LEFT JOIN sch.hier_block_inst b "
            "ON b.id = s.block_inst_id WHERE s.electrical_design_id = %s", (ed,)).fetchall())
    symbols = tuple(sorted(symbols, key=lambda s: (_refdes_key(s.refdes), s.unit)))
    classes = tuple({"name": r[0], "rules": r[1]} for r in c.execute(
        "SELECT name, rules FROM sch.net_class WHERE electrical_design_id = %s ORDER BY name", (ed,)).fetchall())
    domains = tuple({"name": r[0], "v_nom": r[1], "voltage_class": r[2], "isolation_group": r[3],
                     "reference_net": r[4], "supply_net": r[5]} for r in c.execute(
        "SELECT d.name, d.v_nom, d.voltage_class, d.isolation_group, rn.name, sn.name FROM sch.power_domain d "
        "LEFT JOIN sch.net rn ON rn.id = d.reference_net_id LEFT JOIN sch.net sn ON sn.id = d.supply_net_id "
        "WHERE d.electrical_design_id = %s ORDER BY d.name", (ed,)).fetchall())
    barriers: dict[UUID, list[str]] = {}
    for bid, sid in c.execute("SELECT boundary_id, symbol_instance_id FROM sch.isolation_barrier "
                              "WHERE electrical_design_id = %s", (ed,)).fetchall():
        barriers.setdefault(bid, []).append(refdes_of[sid])
    boundaries = tuple({"group_a": r[1], "group_b": r[2], "required_insulation": r[3], "working_voltage": r[4],
                        "barriers": sorted(set(barriers.get(r[0], [])), key=_refdes_key)} for r in c.execute(
        "SELECT id, group_a, group_b, required_insulation, working_voltage FROM sch.isolation_boundary "
        "WHERE electrical_design_id = %s ORDER BY group_a, group_b", (ed,)).fetchall())
    blocks = tuple({"name": r[0], "sheet_ports": r[1]} for r in c.execute(
        "SELECT name, sheet_ports FROM sch.hier_block_def WHERE electrical_design_id = %s ORDER BY name", (ed,)).fetchall())
    insts = tuple({"instance_path": r[0], "block": r[1], "parent": r[2], "design_object_path": r[3]} for r in c.execute(
        "SELECT i.instance_path, d.name, p.instance_path, i.design_object_path FROM sch.hier_block_inst i "
        "JOIN sch.hier_block_def d ON d.id = i.block_def_id LEFT JOIN sch.hier_block_inst p ON p.id = i.parent_block_inst_id "
        "WHERE i.electrical_design_id = %s ORDER BY i.instance_path", (ed,)).fetchall())
    counts = {"symbols": len({s.refdes for s in symbols}), "pins": sum(len(s.pins) for s in symbols), "nets": len(nets)}
    return DesignView(ed, revision, name, assembly, classes, domains, nets, symbols, boundaries, blocks, insts, counts)


def _refdes_key(refdes: str) -> tuple[str, int]:
    m = REFDES.match(refdes)
    return (m.group(1), int(m.group(2))) if m else (refdes, 0)


def _pin_key(number: str) -> tuple[int, str]:
    return (int(number), "") if number.isdigit() else (1 << 30, number)


@dataclass(frozen=True)
class DesignSummary:
    id: UUID
    revision_id: UUID
    name: str
    assembly_ref: str | None


# ---------------------------------------------------------------------------------------------- service (I-15)
class ElectricalDesignServiceImpl:
    """I-15 repository operations; each is one transaction as ``peep_sch`` for ``tenant_id``."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, ROLE, self.tenant)

    def _design(self, c, ctx: CallContext, ed: UUID, what: str) -> UUID:
        revision, _ = design_row(c, ed)
        editable(c, ctx, revision, what)
        return revision

    # ------------------------------------------------------------------ designs
    def create_design(self, ctx: CallContext, revision: UUID, name: str, assembly_ref: str | None = None) -> DesignSummary:
        """I-15 ``create_electrical_design``. Timeout: 10 s.
        Errors: REVISION_NOT_FOUND, REVISION_FROZEN, REVISION_NOT_EDITABLE, REVISION_CONFLICT, REQ_SCHEMA_INVALID,
        RESOURCE_EXISTS, STATUS_NOT_PERMITTED, APPROVAL_POLICY_VIOLATION."""
        ctx.with_budget(10).check("create_electrical_design")
        if not isinstance(name, str) or not NAME.match(name):
            raise schema_error("name", "name: a letter, then letters, digits, _ . - (at most 64)")
        if assembly_ref is not None and not (isinstance(assembly_ref, str) and 0 < len(assembly_ref.strip()) <= 300):
            raise schema_error("assembly_ref", "assembly_ref: 1 to 300 characters, or absent")
        with self._uow() as c:
            editable(c, ctx, revision, "creating an electrical design")
            eid = uuid.uuid4()
            c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                      "design_revision_id) VALUES (%s,%s,'ELECTRICAL_DESIGN',true,'CONTENT',%s)", (self.tenant, eid, revision))
            c.execute("INSERT INTO sch.electrical_design (tenant_id, id, design_revision_id, name, assembly_ref) "
                      "VALUES (%s,%s,%s,%s,%s)", (self.tenant, eid, revision, name,
                                                  assembly_ref.strip() if assembly_ref else None))
            return DesignSummary(eid, revision, name, assembly_ref.strip() if assembly_ref else None)

    def list_designs(self, ctx: CallContext, revision: UUID) -> list[DesignSummary]:
        """Timeout: 5 s. Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(5).check("list_electrical_designs")
        with self._uow() as c:
            visible_revision(c, revision)
            return [DesignSummary(*r) for r in c.execute(
                "SELECT id, design_revision_id, name, assembly_ref FROM sch.electrical_design WHERE design_revision_id = %s "
                "ORDER BY name", (revision,)).fetchall()]

    def get_design(self, ctx: CallContext, ed: UUID) -> DesignView:
        """Timeout: 10 s. Errors: RESOURCE_NOT_FOUND (also another tenant's design)."""
        ctx.with_budget(10).check("get_electrical_design")
        with self._uow() as c:
            return load_view(c, ed)

    def delete_design(self, ctx: CallContext, ed: UUID) -> None:
        """Timeout: 10 s. Errors: RESOURCE_NOT_FOUND, REVISION_FROZEN, REVISION_NOT_EDITABLE, REVISION_CONFLICT."""
        ctx.with_budget(10).check("delete_electrical_design")
        with self._uow() as c:
            self._design(c, ctx, ed, "deleting an electrical design")
            if c.execute("SELECT 1 FROM sch.erc_result WHERE electrical_design_id = %s UNION ALL "
                         "SELECT 1 FROM sch.scaffold WHERE electrical_design_id = %s LIMIT 1", (ed, ed)).fetchone():
                raise PortError("RECORD_IMMUTABLE", "the electrical design has ERC results or scaffolds (records); "
                                "it is kept", details={"kind": "electrical design", "id": str(ed)})
            for t in ("sch.eda_mapping", "sch.net_member", "sch.no_connect", "sch.isolation_barrier", "sch.pin_instance"):
                c.execute(f"DELETE FROM {t} WHERE electrical_design_id = %s", (ed,))
            c.execute("UPDATE sch.power_domain SET reference_net_id = NULL, supply_net_id = NULL "
                      "WHERE electrical_design_id = %s", (ed,))
            c.execute("UPDATE sch.electrical_design SET sync_snapshot_id = NULL WHERE id = %s", (ed,))
            for t in ("sch.symbol_instance", "sch.net", "sch.isolation_boundary", "sch.power_domain", "sch.net_class",
                      "sch.sheet", "sch.sync_snapshot"):
                c.execute(f"DELETE FROM {t} WHERE electrical_design_id = %s", (ed,))
            c.execute("DELETE FROM sch.hier_block_inst WHERE electrical_design_id = %s AND parent_block_inst_id IS NOT NULL",
                      (ed,))
            c.execute("DELETE FROM sch.hier_block_inst WHERE electrical_design_id = %s", (ed,))
            c.execute("DELETE FROM sch.hier_block_def WHERE electrical_design_id = %s", (ed,))
            c.execute("DELETE FROM sch.electrical_design WHERE id = %s", (ed,))

    # ------------------------------------------------------------------ net classes, power domains, boundaries
    def add_net_class(self, ctx: CallContext, ed: UUID, name: str, rules: dict[str, Any] | None = None) -> None:
        """Timeout: 10 s. Errors: RESOURCE_NOT_FOUND, REQ_SCHEMA_INVALID, RESOURCE_EXISTS, REVISION_FROZEN,
        REVISION_NOT_EDITABLE, REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("add_net_class")
        if not isinstance(name, str) or not NAME.match(name):
            raise schema_error("name", "name: a letter, then letters, digits, _ . - (at most 64)")
        if rules is not None and not isinstance(rules, dict):
            raise schema_error("rules", "rules: an object")
        with self._uow() as c:
            revision = self._design(c, ctx, ed, "editing an electrical design")
            c.execute("INSERT INTO sch.net_class (tenant_id, id, design_revision_id, electrical_design_id, name, rules) "
                      "VALUES (%s,%s,%s,%s,%s,%s)", (self.tenant, uuid.uuid4(), revision, ed, name, Jsonb(rules or {})))

    def add_power_domain(self, ctx: CallContext, ed: UUID, name: str, *, v_nom: float | None = None,
                         voltage_class: str | None = None, isolation_group: str | None = None,
                         reference_net: str | None = None, supply_net: str | None = None) -> None:
        """A power domain (I.2, I.6). v_nom, voltage_class and isolation_group may be absent: UNKNOWN, never defaulted;
        the semantic checks report them. Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND, REQ_SCHEMA_INVALID, RESOURCE_EXISTS, REVISION_FROZEN, REVISION_NOT_EDITABLE,
        REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("add_power_domain")
        if not isinstance(name, str) or not re.match(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$", name):
            raise schema_error("name", "name: letters, digits, _ . - (at most 64)")
        if v_nom is not None and (isinstance(v_nom, bool) or not isinstance(v_nom, (int, float))
                                  or math.isnan(v_nom) or math.isinf(v_nom)):
            raise schema_error("v_nom", "v_nom: a finite number in volts, or absent (UNKNOWN)")
        if voltage_class not in (None, "HV", "LV"):
            raise schema_error("voltage_class", "voltage_class: HV, LV, or absent (UNKNOWN)")
        if isolation_group is not None and not (isinstance(isolation_group, str) and GROUP.match(isolation_group)):
            raise schema_error("isolation_group", "isolation_group: letters, digits, _ . - (at most 64), or absent")
        with self._uow() as c:
            revision = self._design(c, ctx, ed, "editing an electrical design")
            ref = _optional_id(c, "sch.net", ed, reference_net, "net")
            sup = _optional_id(c, "sch.net", ed, supply_net, "net")
            c.execute("INSERT INTO sch.power_domain (tenant_id, id, design_revision_id, electrical_design_id, name, v_nom, "
                      "voltage_class, isolation_group, reference_net_id, supply_net_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, uuid.uuid4(), revision, ed, name, v_nom, voltage_class, isolation_group, ref, sup))

    def set_domain_nets(self, ctx: CallContext, ed: UUID, domain: str, *, reference_net: str | None,
                        supply_net: str | None) -> None:
        """Set (or clear) the reference and supply nets of a power domain. Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND, REVISION_FROZEN, REVISION_NOT_EDITABLE, REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("set_domain_nets")
        with self._uow() as c:
            self._design(c, ctx, ed, "editing an electrical design")
            did = _optional_id(c, "sch.power_domain", ed, domain, "power domain")
            c.execute("UPDATE sch.power_domain SET reference_net_id = %s, supply_net_id = %s WHERE id = %s",
                      (_optional_id(c, "sch.net", ed, reference_net, "net"),
                       _optional_id(c, "sch.net", ed, supply_net, "net"), did))

    def add_isolation_boundary(self, ctx: CallContext, ed: UUID, group_a: str, group_b: str, barriers: list[str],
                               required_insulation: str | None = None, working_voltage: float | None = None) -> None:
        """A declared boundary between two isolation groups with its barrier parts (I.6). The required insulation and
        working voltage come from the safety analysis and the standard (OI-013); absent means missing (SC-10 reports
        it), never defaulted. Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND, REQ_SCHEMA_INVALID, RESOURCE_EXISTS, REVISION_FROZEN, REVISION_NOT_EDITABLE,
        REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("add_isolation_boundary")
        for f, g in (("group_a", group_a), ("group_b", group_b)):
            if not (isinstance(g, str) and GROUP.match(g)):
                raise schema_error(f, f"{f}: letters, digits, _ . - (at most 64)")
        if group_a == group_b:
            raise schema_error("group_b", "a boundary lies between two different isolation groups")
        if required_insulation is not None and required_insulation not in INSULATION:
            raise schema_error("required_insulation", f"required_insulation: one of {', '.join(INSULATION)}, or absent")
        if working_voltage is not None and (isinstance(working_voltage, bool) or not isinstance(working_voltage, (int, float))
                                            or not 0 < working_voltage < float("inf")):
            raise schema_error("working_voltage", "working_voltage: a positive finite number in volts, or absent")
        if not isinstance(barriers, list) or len(set(barriers)) != len(barriers):
            raise schema_error("barriers", "barriers: a list of distinct refdes")
        a, b = sorted((group_a, group_b))
        with self._uow() as c:
            revision = self._design(c, ctx, ed, "editing an electrical design")
            bid = uuid.uuid4()
            c.execute("INSERT INTO sch.isolation_boundary (tenant_id, id, design_revision_id, electrical_design_id, "
                      "group_a, group_b, required_insulation, working_voltage) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, bid, revision, ed, a, b, required_insulation, working_voltage))
            for refdes in barriers:
                for sid, _ in symbol_ids(c, ed, refdes):
                    c.execute("INSERT INTO sch.isolation_barrier (tenant_id, design_revision_id, electrical_design_id, "
                              "boundary_id, symbol_instance_id) VALUES (%s,%s,%s,%s,%s)",
                              (self.tenant, revision, ed, bid, sid))

    # ------------------------------------------------------------------ hierarchy (I.4)
    def add_block(self, ctx: CallContext, ed: UUID, name: str, sheet_ports: list[str] | None = None) -> None:
        """A hierarchical block definition with its sheet ports. Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND, REQ_SCHEMA_INVALID, RESOURCE_EXISTS, REVISION_FROZEN, REVISION_NOT_EDITABLE,
        REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("add_block")
        if not isinstance(name, str) or not re.match(r"^[A-Za-z][A-Za-z0-9_]{0,63}$", name):
            raise schema_error("name", "name: a letter, then letters, digits, _ (at most 64)")
        ports = sheet_ports or []
        if not all(isinstance(p, str) and len(p) <= 128 and NET_NAME.match(p) for p in ports) or len(set(ports)) != len(ports):
            raise schema_error("sheet_ports", "sheet_ports: distinct net-name texts")
        with self._uow() as c:
            revision = self._design(c, ctx, ed, "editing an electrical design")
            c.execute("INSERT INTO sch.hier_block_def (tenant_id, id, design_revision_id, electrical_design_id, name, "
                      "sheet_ports) VALUES (%s,%s,%s,%s,%s,%s)",
                      (self.tenant, uuid.uuid4(), revision, ed, name, Jsonb(sorted(ports))))

    def add_block_instance(self, ctx: CallContext, ed: UUID, block: str, instance_path: str,
                           design_object_path: str | None = None) -> None:
        """An instance of a block at ``instance_path`` (e.g. ``/GD[A]/HI``); its parent is the instance at the path
        without the last segment, which must exist. It may realise a topology object (I.4). Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND, PATH_NOT_FOUND, REQ_SCHEMA_INVALID, RESOURCE_EXISTS, REVISION_FROZEN,
        REVISION_NOT_EDITABLE, REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("add_block_instance")
        if not isinstance(instance_path, str) or not re.match(
                r"^(/[A-Za-z][A-Za-z0-9_]{0,63}(\[[A-Za-z0-9_]{1,32}\])?){1,16}$", instance_path):
            raise schema_error("instance_path", "instance_path: /NAME[idx]/… (at most 16 levels)")
        with self._uow() as c:
            revision = self._design(c, ctx, ed, "editing an electrical design")
            bdef = c.execute("SELECT id FROM sch.hier_block_def WHERE electrical_design_id = %s AND name = %s",
                             (ed, block)).fetchone()
            if bdef is None:
                raise not_found("block", block)
            parent = None
            if instance_path.count("/") > 1:
                p = c.execute("SELECT id FROM sch.hier_block_inst WHERE electrical_design_id = %s AND instance_path = %s",
                              (ed, instance_path.rsplit("/", 1)[0])).fetchone()
                if p is None:
                    raise not_found("block instance", instance_path.rsplit("/", 1)[0])
                parent = p[0]
            oid = self._object(c, revision, design_object_path)
            c.execute("INSERT INTO sch.hier_block_inst (tenant_id, id, design_revision_id, electrical_design_id, "
                      "block_def_id, parent_block_inst_id, instance_path, design_object_id, design_object_kind, "
                      "design_object_path) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, uuid.uuid4(), revision, ed, bdef[0], parent, instance_path, oid,
                       "DESIGN_OBJECT" if oid else None, design_object_path if oid else None))

    @staticmethod
    def _object(c, revision: UUID, path: str | None) -> UUID | None:
        if path is None:
            return None
        with as_module(c, "peep_wp4a"):
            ids = wp4a_port.design_object_ids(c, revision, [path])
        if path not in ids:
            raise PortError("PATH_NOT_FOUND", f"{path} is not a design object of revision {revision}",
                            details={"element_path": path, "revision": str(revision)})
        return ids[path]

    # ------------------------------------------------------------------ symbols (MM-09.02, MM-09.03)
    def add_symbol(self, ctx: CallContext, ed: UUID, symbol_ref: str, *, refdes: str | None = None, unit: int = 1,
                   component_revision_id: UUID | None = None, dnp: bool = False,
                   design_object_path: str | None = None, block_instance: str | None = None) -> SymbolView:
        """Place a symbol: its pins come from the symbol definition (knowledge); its refdes is the one given or the next
        free number of the symbol's prefix (MM-09.03, unique per design under the revision row lock: two concurrent
        allocations get distinct refdes, KB-6). A component revision needs a matching pin map (PIN_MAP_MISMATCH,
        T-SCH-05) and, on a topology position, must be the assigned one (ASSIGNMENT_MISMATCH, T-SCH-08). The symbol
        library is pinned in lockfile section A. Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND, PATH_NOT_FOUND, REQ_SCHEMA_INVALID, REFDES_CONFLICT, PIN_MAP_MISMATCH,
        ASSIGNMENT_MISMATCH, REVISION_FROZEN, REVISION_NOT_EDITABLE, REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("add_symbol")
        if isinstance(unit, bool) or not isinstance(unit, int) or not 1 <= unit <= 64:
            raise schema_error("unit", "unit: an integer from 1 to 64")
        if refdes is not None and not (isinstance(refdes, str) and REFDES.match(refdes)):
            raise schema_error("refdes", "refdes: 1–4 capital letters and a number from 1 to 99999, e.g. U3")
        with self._uow() as c:
            revision = self._design(c, ctx, ed, "placing a symbol")          # locks the revision row (claim_edit)
            with as_module(c, "peep_wp2"):
                sym = symlib.symbol_definition(c, symbol_ref)
            if unit > sym.units:
                raise schema_error("unit", f"{symbol_ref} has {sym.units} unit(s)")
            if refdes is not None and REFDES.match(refdes).group(1) != sym.refdes_prefix:
                raise schema_error("refdes", f"{symbol_ref} takes refdes prefix {sym.refdes_prefix}")
            if refdes is None:
                refdes = self._next_refdes(c, ed, sym.refdes_prefix)
            oid = self._object(c, revision, design_object_path)
            if component_revision_id is not None:
                pin_map_check(c, sym, component_revision_id)
            assignment_check(c, revision, design_object_path, component_revision_id)
            sid = uuid.uuid4()
            c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                      "design_revision_id) VALUES (%s,%s,'SYMBOL_INSTANCE',true,'CONTENT',%s)", (self.tenant, sid, revision))
            block_id = None
            if block_instance is not None:
                b = c.execute("SELECT id FROM sch.hier_block_inst WHERE electrical_design_id = %s AND instance_path = %s",
                              (ed, block_instance)).fetchone()
                if b is None:
                    raise not_found("block instance", block_instance)
                block_id = b[0]
            c.execute("INSERT INTO sch.symbol_instance (tenant_id, id, design_revision_id, electrical_design_id, "
                      "block_inst_id, refdes, symbol_ref, component_revision_id, unit, dnp, design_object_id, "
                      "design_object_kind, design_object_path) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, sid, revision, ed, block_id, refdes, symbol_ref, component_revision_id, unit, bool(dnp),
                       oid, "DESIGN_OBJECT" if oid else None, design_object_path if oid else None))
            for p in sym.pins_of_unit(unit):
                c.execute("INSERT INTO sch.pin_instance (tenant_id, design_revision_id, electrical_design_id, "
                          "symbol_instance_id, pin_number, pin_name, electrical_type, functional_role, topology_terminal) "
                          "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, revision, ed, sid, p.number, p.name, p.electrical_type, p.functional_role,
                           p.terminal if oid else None))
            with as_module(c, "peep_wp2"):
                wp2_lockfile.pin_packages(c, self.tenant, revision, sym.package_version_id)
            return next(s for s in load_view(c, ed).symbols if s.id == sid)

    @staticmethod
    def _next_refdes(c, ed: UUID, prefix: str) -> str:
        numbers = [int(r[0][len(prefix):]) for r in c.execute(
            "SELECT refdes FROM sch.symbol_instance WHERE electrical_design_id = %s AND refdes ~ %s",
            (ed, f"^{prefix}[0-9]+$")).fetchall()]
        n = max(numbers, default=0) + 1
        if n > MAX_REFDES_NUMBER:
            raise PortError("REFDES_CONFLICT", f"no free refdes number for prefix {prefix}", details={"prefix": prefix})
        return f"{prefix}{n}"

    def bind_component(self, ctx: CallContext, ed: UUID, refdes: str, component_revision_id: UUID | None) -> SymbolView:
        """Bind (or unbind with None) a component revision to every unit of a part (PIN_MAP_MISMATCH, T-SCH-05;
        ASSIGNMENT_MISMATCH, T-SCH-08). Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND, PIN_MAP_MISMATCH, ASSIGNMENT_MISMATCH, REVISION_FROZEN, REVISION_NOT_EDITABLE,
        REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("bind_component")
        with self._uow() as c:
            revision = self._design(c, ctx, ed, "binding a component")
            sids = symbol_ids(c, ed, refdes)
            ref, path = c.execute("SELECT symbol_ref, design_object_path FROM sch.symbol_instance WHERE id = %s",
                                  (sids[0][0],)).fetchone()
            if component_revision_id is not None:
                with as_module(c, "peep_wp2"):
                    sym = symlib.symbol_definition(c, ref)
                pin_map_check(c, sym, component_revision_id)
            assignment_check(c, revision, path, component_revision_id)
            c.execute("UPDATE sch.symbol_instance SET component_revision_id = %s WHERE electrical_design_id = %s "
                      "AND refdes = %s", (component_revision_id, ed, refdes))
            return next(s for s in load_view(c, ed).symbols if s.id == sids[0][0])

    def delete_symbol(self, ctx: CallContext, ed: UUID, refdes: str) -> None:
        """Remove every unit of a part with its pins, memberships and no-connect declarations. Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND, REVISION_FROZEN, REVISION_NOT_EDITABLE, REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("delete_symbol")
        with self._uow() as c:
            self._design(c, ctx, ed, "removing a symbol")
            for sid, _ in symbol_ids(c, ed, refdes):
                c.execute("DELETE FROM sch.eda_mapping WHERE peep_entity_id = %s", (sid,))
                c.execute("DELETE FROM sch.symbol_instance WHERE id = %s", (sid,))

    # ------------------------------------------------------------------ nets and connectivity (MM-09.04, I.5)
    def add_net(self, ctx: CallContext, ed: UUID, name: str, *, net_class: str | None = None,
                power_domain: str | None = None, topology_net_path: str | None = None) -> NetView:
        """A net, optionally in a net class and a power domain, optionally realising a topology net (I.5; the path is
        resolved as the topology net that holds it now, aliases of merged nets included). Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND, PATH_NOT_FOUND, REQ_SCHEMA_INVALID, RESOURCE_EXISTS, REVISION_FROZEN,
        REVISION_NOT_EDITABLE, REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("add_net")
        if not isinstance(name, str) or len(name) > 128 or not NET_NAME.match(name):   # length first: linear
            raise schema_error("name", "name: 1–128 of letters, digits and _ + / ~ . # [ ] -; no '//', no final '/' "
                               "or '/members', no '.' or '..' segment")
        with self._uow() as c:
            revision = self._design(c, ctx, ed, "editing an electrical design")
            nc = _optional_id(c, "sch.net_class", ed, net_class, "net class")
            pd = _optional_id(c, "sch.power_domain", ed, power_domain, "power domain")
            topo_id, topo_path = self._realised(c, revision, topology_net_path)
            nid = uuid.uuid4()
            c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                      "design_revision_id) VALUES (%s,%s,'SCH_NET',true,'CONTENT',%s)", (self.tenant, nid, revision))
            c.execute("INSERT INTO sch.net (tenant_id, id, design_revision_id, electrical_design_id, name, net_class_id, "
                      "power_domain_id, topology_net_id, topology_net_kind, topology_net_path) "
                      "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, nid, revision, ed, name, nc, pd, topo_id, "NET_INSTANCE" if topo_id else None, topo_path))
            return next(n for n in load_view(c, ed).nets if n.id == nid)

    @staticmethod
    def _realised(c, revision: UUID, path: str | None) -> tuple[UUID | None, str | None]:
        if path is None:
            return None, None
        with as_module(c, "peep_wp4a"):
            nid = wp4a_port.resolve_net_path(c, revision, path)
            topo = wp4a_port.topology_nets(c, revision) if nid else {}
        if nid is None:
            raise PortError("PATH_NOT_FOUND", f"{path} is not a topology net of revision {revision}",
                            details={"element_path": path, "revision": str(revision)})
        return nid, topo[nid].path

    def update_net(self, ctx: CallContext, ed: UUID, name: str, changes: dict[str, Any]) -> NetView:
        """Change the net class, power domain or realised topology net of a net; a key given as None clears it, a key
        not given is kept. Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND, PATH_NOT_FOUND, REQ_SCHEMA_INVALID, REVISION_FROZEN, REVISION_NOT_EDITABLE,
        REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("update_net")
        unknown = set(changes) - {"net_class", "power_domain", "topology_net_path"}
        if unknown:
            raise schema_error(min(unknown), f"unknown field {min(unknown)}")
        with self._uow() as c:
            revision = self._design(c, ctx, ed, "editing an electrical design")
            nid = net_id(c, ed, name)
            if "net_class" in changes:
                c.execute("UPDATE sch.net SET net_class_id = %s WHERE id = %s",
                          (_optional_id(c, "sch.net_class", ed, changes["net_class"], "net class"), nid))
            if "power_domain" in changes:
                c.execute("UPDATE sch.net SET power_domain_id = %s WHERE id = %s",
                          (_optional_id(c, "sch.power_domain", ed, changes["power_domain"], "power domain"), nid))
            if "topology_net_path" in changes:
                tid, tpath = self._realised(c, revision, changes["topology_net_path"])
                c.execute("UPDATE sch.net SET topology_net_id = %s, topology_net_kind = %s, topology_net_path = %s "
                          "WHERE id = %s", (tid, "NET_INSTANCE" if tid else None, tpath, nid))
            return next(n for n in load_view(c, ed).nets if n.id == nid)

    def delete_net(self, ctx: CallContext, ed: UUID, name: str) -> None:
        """Remove a net and its memberships. Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND, REVISION_FROZEN, REVISION_NOT_EDITABLE, REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("delete_net")
        with self._uow() as c:
            self._design(c, ctx, ed, "editing an electrical design")
            nid = net_id(c, ed, name)
            c.execute("UPDATE sch.power_domain SET reference_net_id = NULL WHERE reference_net_id = %s", (nid,))
            c.execute("UPDATE sch.power_domain SET supply_net_id = NULL WHERE supply_net_id = %s", (nid,))
            c.execute("DELETE FROM sch.eda_mapping WHERE peep_entity_id = %s", (nid,))
            c.execute("DELETE FROM sch.net WHERE id = %s", (nid,))

    def connect(self, ctx: CallContext, ed: UUID, net: str, refdes: str, pin: str) -> NetView:
        """Put a pin on a net. A pin is on at most one net (I.3, M_data PK; KB-1): a pin already on a net — this one
        or another — is refused with PIN_ALREADY_CONNECTED by the service and by the primary key; a declared
        no-connect pin with PIN_DECLARED_NO_CONNECT. Timeout: 10 s.
        Errors: RESOURCE_NOT_FOUND, PIN_ALREADY_CONNECTED, PIN_DECLARED_NO_CONNECT, REVISION_FROZEN,
        REVISION_NOT_EDITABLE, REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("connect_pin")
        with self._uow() as c:
            revision = self._design(c, ctx, ed, "editing an electrical design")
            nid = net_id(c, ed, net)
            sid, num = pin_of(c, ed, refdes, pin)
            on = c.execute("SELECT n.name FROM sch.net_member m JOIN sch.net n ON n.id = m.net_id "
                           "WHERE m.symbol_instance_id = %s AND m.pin_number = %s", (sid, num)).fetchone()
            if on is not None:
                raise PortError("PIN_ALREADY_CONNECTED", f"pin {refdes}.{pin} is already on net {on[0]}; a pin is on at "
                                "most one net", details={"pin": f"{refdes}.{pin}", "net": on[0]})
            c.execute("INSERT INTO sch.net_member (tenant_id, design_revision_id, electrical_design_id, net_id, "
                      "symbol_instance_id, pin_number) VALUES (%s,%s,%s,%s,%s,%s)",
                      (self.tenant, revision, ed, nid, sid, num))
            return next(n for n in load_view(c, ed).nets if n.id == nid)

    def disconnect(self, ctx: CallContext, ed: UUID, net: str, refdes: str, pin: str) -> None:
        """Timeout: 10 s. Errors: RESOURCE_NOT_FOUND, REVISION_FROZEN, REVISION_NOT_EDITABLE, REVISION_CONFLICT,
        STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("disconnect_pin")
        with self._uow() as c:
            self._design(c, ctx, ed, "editing an electrical design")
            nid = net_id(c, ed, net)
            sid, num = pin_of(c, ed, refdes, pin)
            if c.execute("DELETE FROM sch.net_member WHERE net_id = %s AND symbol_instance_id = %s AND pin_number = %s "
                         "RETURNING 1", (nid, sid, num)).fetchone() is None:
                raise not_found("net member", f"{refdes}.{pin} on {net}")

    def declare_no_connect(self, ctx: CallContext, ed: UUID, refdes: str, pin: str, reason: str) -> None:
        """Declare a pin not connected, with a reason (I.3 ``sch.no_connect``); refused for a pin on a net.
        Timeout: 10 s. Errors: RESOURCE_NOT_FOUND, REQ_SCHEMA_INVALID, RESOURCE_EXISTS, PIN_ALREADY_CONNECTED,
        REVISION_FROZEN, REVISION_NOT_EDITABLE, REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx.with_budget(10).check("declare_no_connect")
        if not isinstance(reason, str) or not 0 < len(reason.strip()) <= 500:
            raise schema_error("reason", "reason: 1 to 500 characters")
        with self._uow() as c:
            revision = self._design(c, ctx, ed, "editing an electrical design")
            sid, num = pin_of(c, ed, refdes, pin)
            c.execute("INSERT INTO sch.no_connect (tenant_id, design_revision_id, electrical_design_id, symbol_instance_id, "
                      "pin_number, reason, actor_id) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, revision, ed, sid, num, reason.strip(), ctx.actor.id))
