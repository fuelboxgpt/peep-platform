"""MM-09.05 PEEP semantic checks SC-01…SC-10 (Rev 3.0 I.7) and the XG-1 cross-gate check (P_traceability: "Every
topology net that the policy requires has a schematic net with a REALISES link, and vice versa for power nets") —
task S6-SCH.

Status semantics (I.7): PASS means only that no rule fired; it is evidence of rule compliance at fidelity L0, not of
electrical correctness. A rule that cannot decide because an input is UNKNOWN (no power domain, no isolation group, no
voltage class) fires with an UNKNOWN finding: a missing input is never a PASS (LS-10). SC-07 (MCU pin allocation, Part
J) is a hook filled by S7-ALLOC: with no hook registered it is NOT_EVALUATED and said so in the report.

Rule set (S6SCH-N-05, PROPOSED): I.7 names "the rule package matrix" for SC-01 and "per rule" for SC-08; no rule
package type exists yet, so the rule set is built in and versioned as ``RULESET`` (FIXTURE rule set, no standard
values): SC-01 refuses two drivers on one net (OUTPUT, POWER_OUT in any pair; I.7's example), SC-08 reports an INPUT or
ANALOG_IN pin that is neither on a net nor declared no-connect.

Every check reads the design as stored (``peep_sch``) and the topology through WP4A's port (``peep_wp4a``).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import psycopg

from peep.components import pinmap as comp_pinmap
from peep.db.session import as_module, unit_of_work
from peep.design_model import revision_port as wp4a_port
from peep.knowledge import symbol_library as symlib
from peep.schematic.service import ROLE, design_row, visible_revision
from peep.shared.context import CallContext

RULESET = "peep-sch-rules/0.1 (FIXTURE rule set, S6SCH-N-05)"
FIDELITY = "L0"
RULES = ("SC-01", "SC-02", "SC-03", "SC-04", "SC-05", "SC-06", "SC-07", "SC-08", "SC-09", "SC-10")
DRIVERS = ("OUTPUT", "POWER_OUT")
UNUSED_POLICY = ("INPUT", "ANALOG_IN")
GATE, KELVIN = "CTRL", "CTRL_REF"

#: SC-07 hooks (Part J, filled by S7-ALLOC): fn(c, model) -> findings. None registered: SC-07 is NOT_EVALUATED.
SC07_HOOKS: list[Callable[[Any, Model], list[CheckFinding]]] = []


@dataclass(frozen=True)
class CheckFinding:
    rule: str                    # SC-01 … SC-10, XG-1
    code: str                    # catalogued code (ERC_VIOLATION, PIN_MAP_MISMATCH, …)
    severity: str                # ERROR | WARNING | UNKNOWN
    message: str
    net: str | None = None
    refdes: str | None = None
    pin: str | None = None


@dataclass
class Pin:
    sid: UUID
    refdes: str
    number: str
    electrical_type: str
    role: str | None
    terminal: str | None
    net: UUID | None = None
    no_connect: bool = False

    @property
    def label(self) -> str:
        return f"{self.refdes}.{self.number}"


@dataclass
class Model:
    """One electrical design as the checks read it."""

    ed: UUID
    revision: UUID
    name: str
    nets: dict[UUID, dict[str, Any]]
    symbols: dict[UUID, dict[str, Any]]
    pins: list[Pin]
    domains: dict[UUID, dict[str, Any]]
    boundaries: list[dict[str, Any]]
    topo: dict[UUID, wp4a_port.TopologyNet] = field(default_factory=dict)

    def pins_on(self, net: UUID) -> list[Pin]:
        return [p for p in self.pins if p.net == net]

    def group(self, net: UUID | None) -> str | None:
        if net is None:
            return None
        d = self.nets[net]["domain"]
        return self.domains[d]["isolation_group"] if d else None

    def net_name(self, net: UUID | None) -> str | None:
        return self.nets[net]["name"] if net else None


def load_model(c, ed: UUID) -> Model:
    """Call as ``peep_sch``."""
    revision, name = design_row(c, ed)
    nets = {r[0]: {"name": r[1], "class": r[2], "domain": r[3], "topo_id": r[4], "topo_path": r[5]} for r in c.execute(
        "SELECT id, name, net_class_id, power_domain_id, topology_net_id, topology_net_path FROM sch.net "
        "WHERE electrical_design_id = %s", (ed,)).fetchall()}
    symbols = {r[0]: {"refdes": r[1], "unit": r[2], "symbol_ref": r[3], "component": r[4], "dnp": r[5],
                      "object_id": r[6], "object_path": r[7]} for r in c.execute(
        "SELECT id, refdes, unit, symbol_ref, component_revision_id, dnp, design_object_id, design_object_path "
        "FROM sch.symbol_instance WHERE electrical_design_id = %s", (ed,)).fetchall()}
    member = {(r[0], r[1]): r[2] for r in c.execute(
        "SELECT symbol_instance_id, pin_number, net_id FROM sch.net_member WHERE electrical_design_id = %s", (ed,)).fetchall()}
    nc = {(r[0], r[1]) for r in c.execute("SELECT symbol_instance_id, pin_number FROM sch.no_connect "
                                          "WHERE electrical_design_id = %s", (ed,)).fetchall()}
    pins = [Pin(r[0], symbols[r[0]]["refdes"], r[1], r[2], r[3], r[4], member.get((r[0], r[1])), (r[0], r[1]) in nc)
            for r in c.execute("SELECT symbol_instance_id, pin_number, electrical_type, functional_role, topology_terminal "
                               "FROM sch.pin_instance WHERE electrical_design_id = %s ORDER BY 1, 2", (ed,)).fetchall()]
    domains = {r[0]: {"name": r[1], "voltage_class": r[2], "isolation_group": r[3], "reference": r[4], "supply": r[5]}
               for r in c.execute("SELECT id, name, voltage_class, isolation_group, reference_net_id, supply_net_id "
                                  "FROM sch.power_domain WHERE electrical_design_id = %s", (ed,)).fetchall()}
    barriers: dict[UUID, set[UUID]] = {}
    for bid, sid in c.execute("SELECT boundary_id, symbol_instance_id FROM sch.isolation_barrier "
                              "WHERE electrical_design_id = %s", (ed,)).fetchall():
        barriers.setdefault(bid, set()).add(sid)
    boundaries = [{"groups": (r[1], r[2]), "insulation": r[3], "working_voltage": r[4], "barriers": barriers.get(r[0], set())}
                  for r in c.execute("SELECT id, group_a, group_b, required_insulation, working_voltage "
                                     "FROM sch.isolation_boundary WHERE electrical_design_id = %s", (ed,)).fetchall()]
    with as_module(c, "peep_wp4a"):
        topo = wp4a_port.topology_nets(c, revision)
    return Model(ed, revision, name, nets, symbols, pins, domains, boundaries, topo)


# ---------------------------------------------------------------------------------------------- the rules
def sc01(m: Model) -> list[CheckFinding]:
    out = []
    for nid, n in sorted(m.nets.items(), key=lambda x: x[1]["name"]):
        drivers = [p for p in m.pins_on(nid) if p.electrical_type in DRIVERS]
        if len(drivers) > 1:
            out.append(CheckFinding(rule="SC-01", code="ERC_VIOLATION", severity="ERROR", message=
                                    f"net {n['name']} has {len(drivers)} drivers ({', '.join(sorted(p.label for p in drivers))}: "
                                    f"{', '.join(sorted({p.electrical_type for p in drivers}))})", net=n["name"]))
    return out


def sc02(m: Model) -> list[CheckFinding]:
    out = []
    for p in m.pins:
        if p.electrical_type != "POWER_IN" or p.no_connect:
            continue
        if p.net is None:
            out.append(CheckFinding(rule="SC-02", code="ERC_VIOLATION", severity="ERROR", message=f"POWER_IN pin {p.label} is on no net",
                                    refdes=p.refdes, pin=p.number))
            continue
        n = m.nets[p.net]
        if n["domain"] is None:
            out.append(CheckFinding(rule="SC-02", code="ERC_VIOLATION", severity="UNKNOWN", message=f"POWER_IN pin {p.label}: net {n['name']} has "
                                    "no power domain, so its supply cannot be checked", net=n["name"], refdes=p.refdes,
                                    pin=p.number))
            continue
        d = m.domains[n["domain"]]
        driven = any(q.electrical_type == "POWER_OUT" for q in m.pins_on(p.net)) or p.net in (d["supply"], d["reference"])
        if not driven:
            out.append(CheckFinding(rule="SC-02", code="ERC_VIOLATION", severity="ERROR", message=f"POWER_IN pin {p.label}: net {n['name']} in domain "
                                    f"{d['name']} has no POWER_OUT pin and is not the domain's supply or reference net",
                                    net=n["name"], refdes=p.refdes, pin=p.number))
    return out


def sc03(m: Model) -> list[CheckFinding]:
    """A part whose pins are on nets of different isolation groups is a crossing: allowed only when it is a declared
    barrier of the boundary between those groups (I.6)."""
    out = []
    for sid, s in sorted(m.symbols.items(), key=lambda x: (x[1]["refdes"], x[1]["unit"])):
        nets = {p.net for p in m.pins if p.sid == sid and p.net is not None}
        groups = {m.group(n) for n in nets}
        known = sorted(g for g in groups if g is not None)
        # the power domains the part touches; a net without a domain is a domain of its own (UNKNOWN, never merged)
        domains = {m.nets[n]["domain"] or ("no domain", n) for n in nets}
        if len(domains) > 1 and None in groups:      # PR-S6-SCH-001: a crossing with an UNKNOWN group is never a pass
            unknown = sorted(m.net_name(n) for n in nets if m.group(n) is None)
            no_domain = sorted(m.net_name(n) for n in nets if m.nets[n]["domain"] is None)
            real = len({m.nets[n]["domain"] for n in nets if m.nets[n]["domain"] is not None})
            spans = [f"{real} power domain{'s' if real > 1 else ''}"] if real else []
            if no_domain:                                # owner answer A-96: say so, never "spans N power domains"
                spans.append(f"nets without a power domain ({', '.join(no_domain)})")
            what = f" (known groups: {', '.join(known)})" if known else ""
            out.append(CheckFinding(rule="SC-03", code="ISOLATION_BOUNDARY_VIOLATION", severity="UNKNOWN", message=
                                    f"{s['refdes']} connects {' and '.join(spans)}{what}; the isolation group of "
                                    f"net {', '.join(unknown)} is UNKNOWN: the crossing cannot be checked",
                                    refdes=s["refdes"]))
        for i, a in enumerate(known):
            for b in known[i + 1:]:
                ok = any(bd["groups"] == (a, b) and sid in bd["barriers"] for bd in m.boundaries)
                if not ok:
                    out.append(CheckFinding(rule="SC-03", code="ISOLATION_BOUNDARY_VIOLATION", severity="ERROR", message=
                                            f"{s['refdes']} crosses isolation groups {a} and {b} but is not a declared "
                                            f"barrier of a boundary between them", refdes=s["refdes"]))
    return out


def sc04(c, m: Model) -> list[CheckFinding]:
    """I.5 realisation consistency: realisations current; one SchNet per topology net in a design; a pin that realises
    a topology terminal is on the SchNet that realises that terminal's net (otherwise the SchNet shorts two topology
    nets); a topology net with such a pin has a realisation."""
    out = []
    by_topo: dict[UUID, list[str]] = {}
    for nid, n in sorted(m.nets.items(), key=lambda x: x[1]["name"]):
        if n["topo_path"] is None:
            continue
        t = m.topo.get(n["topo_id"]) if n["topo_id"] else None
        if t is None:
            out.append(CheckFinding(rule="SC-04", code="NET_REALISATION_MISMATCH", severity="ERROR", message=f"net {n['name']} realises "
                                    f"{n['topo_path']}, which is no longer a topology net (realisation stale)", net=n["name"]))
            continue
        if t.active_id != t.id or t.path != n["topo_path"]:
            out.append(CheckFinding(rule="SC-04", code="NET_REALISATION_MISMATCH", severity="ERROR", message=f"net {n['name']} realises "
                                    f"{n['topo_path']}, now merged into {t.active_path} (realisation stale)", net=n["name"]))
        by_topo.setdefault(t.active_id, []).append(n["name"])
    for tid, names in sorted(by_topo.items(), key=lambda x: m.topo[x[0]].active_path):
        if len(names) > 1:
            out.append(CheckFinding(rule="SC-04", code="NET_REALISATION_MISMATCH", severity="ERROR", message=f"topology net {m.topo[tid].active_path} "
                                    f"is realised by {len(names)} nets of this design ({', '.join(sorted(names))})",
                                    net=min(names)))
    for sid, s in sorted(m.symbols.items(), key=lambda x: (x[1]["refdes"], x[1]["unit"])):
        if s["object_path"] and s["object_id"] is None:
            out.append(CheckFinding(rule="SC-04", code="NET_REALISATION_MISMATCH", severity="ERROR", message=f"{s['refdes']} realises "
                                    f"{s['object_path']}, which is no longer a design object", refdes=s["refdes"]))
    realising = [s for s in m.symbols.values() if s["object_id"] is not None]
    if not realising:
        return out
    with as_module(c, "peep_wp4a"):
        tnets = wp4a_port.terminal_nets(c, m.revision, sorted({s["object_path"] for s in realising}))
    missing: dict[UUID, list[str]] = {}
    for p in m.pins:
        s = m.symbols[p.sid]
        if s["object_id"] is None or p.terminal is None or p.net is None:
            continue
        expected = tnets.get((s["object_path"], p.terminal))
        if expected is None:
            continue
        expected = m.topo[expected].active_id
        n = m.nets[p.net]
        actual = m.topo[n["topo_id"]].active_id if n["topo_id"] in m.topo else None
        if actual is None:
            missing.setdefault(expected, []).append(p.label)
        elif actual != expected:
            out.append(CheckFinding(rule="SC-04", code="NET_REALISATION_MISMATCH", severity="ERROR", message=
                                    f"{p.label} realises terminal {s['object_path']}.{p.terminal} on "
                                    f"{m.topo[expected].active_path}, but net {n['name']} realises "
                                    f"{m.topo[actual].active_path}: the net shorts the two topology nets",
                                    net=n["name"], refdes=p.refdes, pin=p.number))
    for tid, labels in sorted(missing.items(), key=lambda x: m.topo[x[0]].active_path):
        if tid not in by_topo:
            out.append(CheckFinding(rule="SC-04", code="NET_REALISATION_MISMATCH", severity="ERROR", message=
                                    f"topology net {m.topo[tid].active_path} has schematic members "
                                    f"({', '.join(sorted(labels))}) but no net realises it"))
    return out


def sc05(c, m: Model) -> list[CheckFinding]:
    """Symbol ↔ component pin-map consistency, and a symbol realising an assigned position uses the assigned
    component (I.5)."""
    out = []
    parts: dict[str, dict[str, Any]] = {}
    for s in m.symbols.values():
        parts.setdefault(s["refdes"], s)
    for refdes, s in sorted(parts.items()):
        if s["component"] is None:
            continue
        with as_module(c, "peep_wp2"):
            sym = symlib.symbol_definition(c, s["symbol_ref"])
        with as_module(c, "peep_wp6"):
            pm = comp_pinmap.get_pin_map(c, s["component"], s["symbol_ref"])
        found = ["no pin map"] if pm is None else comp_pinmap.pin_map_problems(sym, pm.pins)
        if found:
            out.append(CheckFinding(rule="SC-05", code="PIN_MAP_MISMATCH", severity="ERROR", message=
                                    f"{refdes}: {s['symbol_ref']} and component revision {s['component']}: "
                                    f"{'; '.join(found[:5])}", refdes=refdes))
    with as_module(c, "peep_wp4a"):
        assigned = {a.path: a.component_revision_id for a in wp4a_port.assignments(c, m.revision)}
    for refdes, s in sorted(parts.items()):
        path = s["object_path"]
        if s["object_id"] is None or path not in assigned or assigned[path] == s["component"]:
            continue
        what = "no component" if s["component"] is None else f"component revision {s['component']}"
        out.append(CheckFinding(rule="SC-05", code="ASSIGNMENT_MISMATCH", severity="ERROR", message=f"{refdes} realises {path}, assigned component "
                                f"revision {assigned[path]}, but uses {what}", refdes=refdes))
    return out


def sc06(m: Model) -> list[CheckFinding]:
    """Gate-drive reference (mirrors CV-10): on each part with a gate pin (role CTRL) and a Kelvin reference pin (role
    CTRL_REF), the reference net is in the same isolation group as the gate net, the driver output's side."""
    out = []
    for sid, s in sorted(m.symbols.items(), key=lambda x: (x[1]["refdes"], x[1]["unit"])):
        own = [p for p in m.pins if p.sid == sid]
        gates = [p for p in own if p.role == GATE and p.net is not None]
        refs = [p for p in own if p.role == KELVIN]
        for g in gates:
            gate_net = m.net_name(g.net)
            if not refs or refs[0].net is None:
                out.append(CheckFinding(rule="SC-06", code="ISOLATION_BOUNDARY_VIOLATION", severity="ERROR", message=f"gate net {gate_net} "
                                        f"({g.label}) has no reference: {s['refdes']} has no connected CTRL_REF pin",
                                        net=gate_net, refdes=s["refdes"], pin=g.number))
                continue
            r = refs[0]
            gg, rg = m.group(g.net), m.group(r.net)
            if gg is None or rg is None:
                out.append(CheckFinding(rule="SC-06", code="ISOLATION_BOUNDARY_VIOLATION", severity="UNKNOWN", message=f"gate net {gate_net}: the "
                                        f"isolation group of the gate net ({gg or 'UNKNOWN'}) or of its reference net "
                                        f"{m.net_name(r.net)} ({rg or 'UNKNOWN'}) is not known", net=gate_net,
                                        refdes=s["refdes"], pin=g.number))
            elif gg != rg:
                out.append(CheckFinding(rule="SC-06", code="ISOLATION_BOUNDARY_VIOLATION", severity="ERROR", message=f"gate net {gate_net} is in "
                                        f"isolation group {gg}, its reference net {m.net_name(r.net)} ({r.label}) is in "
                                        f"{rg}", net=gate_net, refdes=s["refdes"], pin=g.number))
    return out


def sc08(m: Model) -> list[CheckFinding]:
    return [CheckFinding(rule="SC-08", code="ERC_VIOLATION", severity="WARNING", message=f"unused {p.electrical_type} pin {p.label} is neither on a "
                         "net nor declared no-connect", refdes=p.refdes, pin=p.number)
            for p in m.pins if p.electrical_type in UNUSED_POLICY and p.net is None and not p.no_connect
            and not m.symbols[p.sid]["dnp"]]


def sc09(m: Model) -> list[CheckFinding]:
    return [CheckFinding(rule="SC-09", code="ERC_VIOLATION", severity="ERROR", message=f"NO_CONNECT pin {p.label} is on net {m.net_name(p.net)}",
                         net=m.net_name(p.net), refdes=p.refdes, pin=p.number)
            for p in m.pins if (p.electrical_type == "NO_CONNECT" or p.no_connect) and p.net is not None]


def sc10(m: Model) -> list[CheckFinding]:
    """Net class on every HV net; creepage inputs (required insulation, working voltage) on every isolation boundary.
    A net with no power domain, or in a domain whose voltage class is UNKNOWN, cannot be shown not HV: UNKNOWN finding."""
    out = []
    for nid, n in sorted(m.nets.items(), key=lambda x: x[1]["name"]):
        d = m.domains.get(n["domain"]) if n["domain"] else None
        if d is None:
            out.append(CheckFinding(rule="SC-10", code="ERC_VIOLATION", severity="UNKNOWN", message=f"net {n['name']} has no power domain: whether "
                                    "it is an HV net is UNKNOWN", net=n["name"]))
        elif d["voltage_class"] is None:
            out.append(CheckFinding(rule="SC-10", code="ERC_VIOLATION", severity="UNKNOWN", message=f"net {n['name']}: the voltage class of domain "
                                    f"{d['name']} is UNKNOWN", net=n["name"]))
        elif d["voltage_class"] == "HV" and n["class"] is None:
            out.append(CheckFinding(rule="SC-10", code="ERC_VIOLATION", severity="ERROR", message=f"HV net {n['name']} (domain {d['name']}) has no "
                                    "net class", net=n["name"]))
    for b in sorted(m.boundaries, key=lambda x: x["groups"]):
        miss = [k for k, v in (("required insulation", b["insulation"]), ("working voltage", b["working_voltage"]))
                if v is None]
        if miss:
            out.append(CheckFinding(rule="SC-10", code="ERC_VIOLATION", severity="ERROR", message=f"isolation boundary {b['groups'][0]} | "
                                    f"{b['groups'][1]}: creepage inputs missing ({', '.join(miss)})"))
    return out


# ---------------------------------------------------------------------------------------------- report
@dataclass(frozen=True)
class RuleStatus:
    rule: str
    status: str                  # FIRED | NOT_FIRED | NOT_EVALUATED
    findings: int
    note: str | None = None


@dataclass(frozen=True)
class CheckReport:
    electrical_design_id: UUID
    electrical_design: str
    ruleset: str
    fidelity: str
    status: str                  # PASS (no rule fired, L0) | FINDINGS
    rules: tuple[RuleStatus, ...]
    findings: tuple[CheckFinding, ...]
    note: str


def run_checks_in(c, ed: UUID) -> CheckReport:
    """Every rule on one design. Call as ``peep_sch``."""
    m = load_model(c, ed)
    by_rule: dict[str, list[CheckFinding]] = {
        "SC-01": sc01(m), "SC-02": sc02(m), "SC-03": sc03(m), "SC-04": sc04(c, m), "SC-05": sc05(c, m),
        "SC-06": sc06(m), "SC-08": sc08(m), "SC-09": sc09(m), "SC-10": sc10(m)}
    sc07_note = None
    if SC07_HOOKS:
        by_rule["SC-07"] = [f for hook in SC07_HOOKS for f in hook(c, m)]
    else:
        sc07_note = "MCU pin allocation (Part J) is checked from S7-ALLOC on; no hook is registered"
    rules, findings = [], []
    for r in RULES:
        if r not in by_rule:
            rules.append(RuleStatus(r, "NOT_EVALUATED", 0, sc07_note))
            continue
        fs = by_rule[r]
        rules.append(RuleStatus(r, "FIRED" if fs else "NOT_FIRED", len(fs)))
        findings += fs
    status = "FINDINGS" if findings else "PASS"
    return CheckReport(ed, m.name, RULESET, FIDELITY, status, tuple(rules), tuple(findings),
                       "PASS means only that no rule fired: rule compliance at fidelity L0, not electrical correctness "
                       "(I.7); gate-drive loops, isolation, precharge and safe-state behaviour stay human review items")


class SemanticCheckServiceImpl:
    """I-15 ``run_semantic_checks`` and the XG-1 check; read only, one transaction as ``peep_sch``."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def run(self, ctx: CallContext, ed: UUID) -> CheckReport:
        """SC-01…SC-10 on one electrical design. Timeout: 30 s. Errors: RESOURCE_NOT_FOUND."""
        ctx.with_budget(30).check("run_semantic_checks")
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            return run_checks_in(c, ed)

    def xg1(self, ctx: CallContext, revision: UUID) -> tuple[bool, list[str]]:
        """XG-1 on a design revision: (passed, findings). Timeout: 30 s. Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(30).check("xg1")
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            visible_revision(c, revision)
            return xg1_findings(c, revision)


POWER = "POWER"


def xg1_findings(c, revision: UUID) -> tuple[bool, list[str]]:
    """XG-1 (P_traceability: "Every topology net that the policy requires has a schematic net with a REALISES link, and
    vice versa for power nets"). Owner answers A-87 (reported at a WORKING freeze, blocking at RELEASE; no PROTOTYPE
    freeze class yet, OI-261) and A-88 (scope), S6SCH-N-07 / N-21:

    * once the revision has an electrical design, every **power** topology net (an active net with a member terminal of
      nature POWER, F.2 TerminalDef) must be realised by a current schematic net of one of the revision's electrical
      designs; a topology net whose nature is UNKNOWN (no member terminal) is not passed either;
    * an electrical design that realises no topology net at all fails;
    * every SC-04 finding of every electrical design (stale realisation, short, two nets for one topology net);
    * vice versa: every net of an HV power domain that realises no topology net.

    A revision without an electrical design passes with the line saying so (no schematic yet). Call as ``peep_sch``."""
    eds = [r[0] for r in c.execute("SELECT id FROM sch.electrical_design WHERE design_revision_id = %s ORDER BY name",
                                   (revision,)).fetchall()]
    if not eds:
        return True, ["XG-1: the revision has no electrical design; nothing to check"]
    out: list[str] = []
    realised: set[UUID] = set()
    topo: dict[UUID, wp4a_port.TopologyNet] = {}
    for ed in eds:
        m = load_model(c, ed)
        topo = m.topo
        out += [f"XG-1 {m.name}: {f.rule} {f.message}" for f in sc04(c, m)]
        own = 0
        for nid, n in sorted(m.nets.items(), key=lambda x: x[1]["name"]):
            t = m.topo.get(n["topo_id"]) if n["topo_id"] else None
            if t is not None and t.active_id == t.id and t.path == n["topo_path"]:     # current realisation only
                realised.add(t.id)
                own += 1
            d = m.domains.get(n["domain"]) if n["domain"] else None
            if d is not None and d["voltage_class"] == "HV" and n["topo_path"] is None:
                out.append(f"XG-1 {m.name}: power net {n['name']} (HV domain {d['name']}) realises no topology net")
        if own == 0:
            out.append(f"XG-1 {m.name}: the electrical design realises no topology net")
    with as_module(c, "peep_wp4a"):
        natures = wp4a_port.net_natures(c, revision)
    paths = {t.id: t.path for t in topo.values()}
    for nid in sorted(natures, key=lambda x: paths.get(x, str(x))):
        kinds = natures[nid]
        if nid in realised:
            continue
        if not kinds:
            out.append(f"XG-1: whether topology net {paths.get(nid, nid)} is a power net is UNKNOWN (it has no member "
                       "terminal); not passed")
        elif POWER in kinds:
            out.append(f"XG-1: power net {paths.get(nid, nid)} is realised by no schematic net")
    return not out, out


