"""Read model of the published topology knowledge a stage needs (WP4A tables, migration 0002).

Loaded once per call through the session's role and tenant, so RLS limits it to own and SYSTEM rows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID


@dataclass
class TerminalDef:
    id: UUID
    name: str
    nature: str
    domain_kind: str | None
    direction: str | None
    required: bool
    is_boundary: bool
    index_domain: str | None
    reference_terminal_id: UUID | None
    isolation_group: str | None


@dataclass
class SlotDef:
    id: UUID
    name: str
    child_type_id: UUID
    role: str | None
    index_domain: str | None
    min_count: int
    max_count: int
    applicability: Any
    ordinal: int


@dataclass
class PortMember:
    role: str
    slot_def_id: UUID | None
    slot_index_expr: str | None
    member_type_id: UUID
    terminal_def_id: UUID
    terminal_index_expr: str | None


@dataclass
class PortDef:
    id: UUID
    name: str
    port_type_id: UUID
    port_type_key: str
    index_domain: str | None
    power_flow: str | None
    members: list[PortMember] = field(default_factory=list)


@dataclass
class NetMember:
    slot_def_id: UUID | None
    slot_index_expr: str | None
    member_type_id: UUID
    terminal_def_id: UUID
    terminal_index_expr: str | None
    ordinal: int


@dataclass
class NetDef:
    id: UUID
    name_pattern: str
    index_variable: str | None
    index_domain: str | None
    domain_kind: str
    expected_potential: str | None
    applicability: Any
    members: list[NetMember] = field(default_factory=list)


@dataclass
class ObjectType:
    id: UUID
    key: str
    kind: str
    package: str
    version: str
    is_isolation_barrier: bool
    terminals: list[TerminalDef] = field(default_factory=list)
    slots: list[SlotDef] = field(default_factory=list)
    ports: list[PortDef] = field(default_factory=list)
    nets: list[NetDef] = field(default_factory=list)

    def terminal(self, tid: UUID) -> TerminalDef:
        return next(t for t in self.terminals if t.id == tid)

    def terminal_named(self, name: str) -> TerminalDef | None:
        return next((t for t in self.terminals if t.name == name), None)


@dataclass
class Knowledge:
    types: dict[UUID, ObjectType] = field(default_factory=dict)
    port_type_keys: dict[UUID, str] = field(default_factory=dict)
    port_type_roles: dict[UUID, list[str]] = field(default_factory=dict)

    def load_types(self, conn, type_ids: set[UUID]) -> None:
        """Load the given object types and, transitively, the types of their slots."""
        todo = set(type_ids) - set(self.types)
        while todo:
            rows = conn.execute(
                "SELECT o.id, o.key, o.kind, p.package_id, p.version, o.is_isolation_barrier "
                "FROM wp4a.object_type o JOIN wp2.package_version p ON p.id = o.package_version_id WHERE o.id = ANY(%s)",
                (list(todo),)).fetchall()
            found = {r[0] for r in rows}
            missing = todo - found
            if missing:
                from peep.shared.errors import PortError
                raise PortError("PATH_NOT_FOUND", f"object types not visible: {sorted(map(str, missing))}")
            for r in rows:
                self.types[r[0]] = ObjectType(r[0], r[1], r[2], r[3], r[4], r[5])
            self._load_parts(conn, list(found))
            todo = {s.child_type_id for t in found for s in self.types[t].slots} - set(self.types)

    def _load_parts(self, conn, ids: list[UUID]) -> None:
        dom = "(SELECT key FROM wp4a.index_domain xd WHERE xd.id = {})"
        for r in conn.execute(
                f"SELECT object_type_id, id, name, nature, domain_kind, direction, required, is_boundary, "
                f"{dom.format('t.index_domain_id')}, reference_terminal_id, isolation_group "
                "FROM wp4a.terminal_def t WHERE object_type_id = ANY(%s) ORDER BY name", (ids,)):
            self.types[r[0]].terminals.append(TerminalDef(*r[1:]))
        for r in conn.execute(
                f"SELECT parent_type_id, id, slot_name, child_type_id, component_role, {dom.format('s.index_domain_id')}, "
                "min_count, max_count, applicability, ordinal FROM wp4a.slot_def s WHERE parent_type_id = ANY(%s) "
                "ORDER BY ordinal", (ids,)):
            self.types[r[0]].slots.append(SlotDef(*r[1:]))
        ports: dict[UUID, PortDef] = {}
        for r in conn.execute(
                f"SELECT d.object_type_id, d.id, d.name, d.port_type_id, pt.key, {dom.format('d.index_domain_id')}, "
                "d.power_flow, pt.members FROM wp4a.port_def d JOIN wp4a.port_type pt ON pt.id = d.port_type_id "
                "WHERE d.object_type_id = ANY(%s) ORDER BY d.name", (ids,)):
            pd = PortDef(r[1], r[2], r[3], r[4], r[5], r[6])
            ports[pd.id] = pd
            self.types[r[0]].ports.append(pd)
            self.port_type_keys[r[3]] = r[4]
            self.port_type_roles[r[3]] = sorted(m["role"] for m in r[7])
        if ports:
            for r in conn.execute(
                    "SELECT port_def_id, member_role, member_slot_def_id, member_slot_index_expr, member_object_type_id, "
                    "terminal_def_id, terminal_index_expr FROM wp4a.port_def_terminal WHERE port_def_id = ANY(%s) "
                    "ORDER BY member_role", (list(ports),)):
                ports[r[0]].members.append(PortMember(*r[1:]))
        nets: dict[UUID, NetDef] = {}
        for r in conn.execute(
                f"SELECT composite_type_id, id, name_pattern, index_variable, {dom.format('n.index_domain_id')}, domain_kind, "
                "expected_potential, applicability FROM wp4a.net_def n WHERE composite_type_id = ANY(%s) "
                "ORDER BY name_pattern", (ids,)):
            nd = NetDef(*r[1:])
            nets[nd.id] = nd
            self.types[r[0]].nets.append(nd)
        if nets:
            for r in conn.execute(
                    "SELECT net_def_id, slot_def_id, slot_index_expr, member_object_type_id, terminal_def_id, "
                    "terminal_index_expr, ordinal FROM wp4a.net_def_member WHERE net_def_id = ANY(%s) ORDER BY ordinal",
                    (list(nets),)):
                nets[r[0]].members.append(NetMember(*r[1:]))
