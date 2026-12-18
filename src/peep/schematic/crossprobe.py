"""MM-09.09 cross-probe index (Rev 3.0 I.9 ``cross_probe(entity_ref)``, T-SCH-09) — task S6-SCH.

From a refdes, a schematic net, or a topology path (design object or topology net) to the linked entities across
domains: the symbol's parts and pins with their nets, the topology position it realises (I.4/I.5), the topology nets
its nets realise, and — "where linked" (T-SCH-09) — the BOM line (MOD-08), the MCU pin and the firmware signal (MOD-10).

The BOM, MCU-pin and firmware links come from other packages (S6-BOMSCH, S7-ALLOC) that are not on this branch. They
plug in through ``LINK_PROVIDERS``; until a provider is registered the answer says NOT_AVAILABLE and names the package
that brings it (S6SCH-N-10), never an empty list that would read as "not linked".

I.9 names the error NOT_FOUND; the catalogue code is RESOURCE_NOT_FOUND (discrepancy recorded, S6SCH-N-10).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg

from peep.db.session import as_module, unit_of_work
from peep.design_model import revision_port as wp4a_port
from peep.schematic.service import ROLE, load_view, visible_revision
from peep.shared.context import CallContext
from peep.shared.errors import PortError

#: link kind -> provider(c, revision, symbol) -> list of linked entities; registered by the owning packages
LINK_PROVIDERS: dict[str, Callable[[Any, UUID, dict[str, Any]], list[dict[str, Any]]]] = {}
PROVIDED_BY = {"bom_line": "S6-BOMSCH (MOD-08 BOM ⇄ schematic)", "mcu_pin": "S7-ALLOC (MOD-10 pin allocation)",
               "firmware_signal": "S7-ALLOC (MOD-10 pin allocation)"}


@dataclass(frozen=True)
class ProbeHit:
    electrical_design: str
    electrical_design_id: UUID
    refdes: str | None
    net: str | None
    symbol: dict[str, Any] | None
    nets: tuple[dict[str, Any], ...]
    topology: dict[str, Any]
    links: dict[str, dict[str, Any]]


def _links(c, revision: UUID, symbol: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out = {}
    for kind, owner in PROVIDED_BY.items():
        fn = LINK_PROVIDERS.get(kind)
        if fn is None:
            out[kind] = {"status": "NOT_AVAILABLE", "items": [], "reason": f"provided by {owner}, not built yet"}
        else:
            items = fn(c, revision, symbol)
            out[kind] = {"status": "LINKED" if items else "NOT_LINKED", "items": items, "reason": None}
    return out


def _symbol_hit(c, revision: UUID, view, refdes: str, topo) -> ProbeHit:
    units = [s for s in view.symbols if s.refdes == refdes]
    s0 = units[0]
    pins = [{"unit": s.unit, "pin": p.number, "name": p.name, "electrical_type": p.electrical_type,
             "functional_role": p.functional_role, "net": p.net} for s in units for p in s.pins]
    net_names = sorted({p["net"] for p in pins if p["net"]})
    nets = tuple(_net(n) for n in view.nets if n.name in net_names)
    symbol = {"refdes": refdes, "units": [s.unit for s in units], "symbol_ref": s0.symbol_ref,
              "component_revision_id": str(s0.component_revision_id) if s0.component_revision_id else None,
              "dnp": s0.dnp, "pins": pins}
    topology = {"design_object_path": s0.design_object_path, "design_object_current": s0.design_object_current,
                "block_instance": s0.block_instance, "relation": "REALISES" if s0.design_object_path else None,
                "topology_nets": sorted({n["topology_net_path"] for n in nets if n["topology_net_path"]})}
    return ProbeHit(view.name, view.id, refdes, None, symbol, nets, topology, _links(c, revision, symbol))


def _net(n) -> dict[str, Any]:
    return {"name": n.name, "net_class": n.net_class, "power_domain": n.power_domain,
            "topology_net_path": n.topology_net_path, "topology_net_current": n.topology_net_current,
            "relation": "REALISES" if n.topology_net_path else None, "members": list(n.members)}


class CrossProbeServiceImpl:
    """I-15 ``cross_probe``; read only, one transaction as ``peep_sch``."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def probe(self, ctx: CallContext, revision: UUID, *, refdes: str | None = None, net: str | None = None,
              path: str | None = None, electrical_design: str | None = None) -> list[ProbeHit]:
        """Exactly one of ``refdes``, ``net`` (a schematic net name) or ``path`` (a design object or topology net
        path). ``electrical_design`` (a name) narrows the search to one design. Timeout: 10 s.
        Errors: REVISION_NOT_FOUND, REQ_SCHEMA_INVALID, RESOURCE_NOT_FOUND."""
        ctx.with_budget(10).check("cross_probe")
        given = [k for k, v in (("refdes", refdes), ("net", net), ("path", path)) if v is not None]
        if len(given) != 1:
            raise PortError("REQ_SCHEMA_INVALID", "give exactly one of refdes, net, path", details={"field": "refdes"})
        out: list[ProbeHit] = []
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            visible_revision(c, revision)
            eds = [r[0] for r in c.execute("SELECT id FROM sch.electrical_design WHERE design_revision_id = %s "
                                           "AND (%s::text IS NULL OR name = %s) ORDER BY name",
                                           (revision, electrical_design, electrical_design)).fetchall()]
            with as_module(c, "peep_wp4a"):
                topo = wp4a_port.topology_nets(c, revision)
                topo_id = wp4a_port.resolve_net_path(c, revision, path) if path else None
            for ed in eds:
                view = load_view(c, ed)
                if refdes is not None and any(s.refdes == refdes for s in view.symbols):
                    out.append(_symbol_hit(c, revision, view, refdes, topo))
                elif net is not None or topo_id is not None:
                    for n in view.nets:
                        hit = n.name == net if net is not None else (
                            n.topology_net_path is not None and any(
                                t.active_id == topo[topo_id].active_id for t in topo.values()
                                if t.path == n.topology_net_path))
                        if hit:
                            refs = sorted({m.split(".")[0] for m in n.members})
                            out.append(ProbeHit(view.name, view.id, None, n.name, None, (_net(n),),
                                                {"topology_nets": [n.topology_net_path] if n.topology_net_path else [],
                                                 "parts": refs}, {}))
                if path is not None:
                    for r in sorted({s.refdes for s in view.symbols if s.design_object_path == path}):
                        out.append(_symbol_hit(c, revision, view, r, topo))
        if not out:
            what, value = given[0], refdes or net or path
            raise PortError("RESOURCE_NOT_FOUND", f"{what} {value} is not in an electrical design of revision {revision}",
                            details={"kind": what, "id": value})
        return out
