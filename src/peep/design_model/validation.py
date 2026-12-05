"""Connectivity validation CV-01…CV-12 (WP4A §7.5; S1 §4.7) — task CL-11c, R-10.

Graph checks over the stored structure of a revision (or of one stage subtree). Every failure is a finding with a
code, severity and element path. A check whose input data is not stated in S1 (for example a terminal direction
that the package leaves NULL, N-40) is reported as an INFO finding that names what was not evaluable, never skipped
silently (S1 §4.7).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any
from uuid import UUID

from peep.design_model.knowledge_view import Knowledge
from peep.design_model.ports import Finding

TermKey = tuple[UUID, UUID, str]


def _tpath(obj_path: str, name: str, idx: str) -> str:
    return f"{obj_path}.{name}" + (f"[{idx}]" if idx else "")


def run_checks(c, revision: UUID, scope: str) -> list[Finding]:
    from peep.design_model.structure import Obj, StructureModel  # local import: structure imports this module

    like = scope + "/%"
    rows = c.execute(
        "SELECT id, path, parent_id, object_type_id, slot_def_id, index_values, index_domains "
        "FROM wp4a.design_object WHERE design_revision_id = %s AND (path = %s OR path LIKE %s OR %s = 'sys') ORDER BY path",
        (revision, scope, like, scope)).fetchall()
    if not rows:
        return []
    from peep.db.session import as_module
    from peep.parameters.configuration import stage_configurations
    with as_module(c, "peep_wp3"):                               # GB-04: WP3 owns the configuration (PR-S1-010b)
        configs = stage_configurations(c, revision)
    k = Knowledge()
    k.load_types(c, {r[3] for r in rows})
    by_id: dict[UUID, Any] = {}
    stage_cfg: dict[UUID, tuple[dict, dict]] = {}
    findings: list[Finding] = []
    for oid, path, parent_id, type_id, slot_id, index_values, domains in rows:
        cfg = configs.get(oid)
        par = by_id.get(parent_id)
        slot = next((s for s in par.type.slots if s.id == slot_id), None) if par and slot_id else None
        last = path.rsplit("/", 1)[-1]
        sidx = last[last.index("[") + 1:-1] if slot and slot.index_domain and "[" in last else None
        o = Obj(oid, path, k.types[type_id], par, slot, sidx, index_values or {})
        if par:
            par.children.append(o)
        by_id[oid] = o
        if domains is not None:
            stage_cfg[oid] = (cfg or {}, domains)

    def stage_of(o) -> tuple[dict, dict]:
        while o is not None:
            if o.id in stage_cfg:
                return stage_cfg[o.id]
            o = o.parent
        return {}, {}

    # virtual terminals per object
    terms: dict[TermKey, Any] = {}
    for o in by_id.values():
        _, domains = stage_of(o)
        for t in o.type.terminals:
            vals = domains.get(t.index_domain, []) if t.index_domain else [""]
            if t.index_domain and not vals:
                findings.append(Finding("IDX_UNRESOLVED", "ERROR", _tpath(o.path, t.name, "?"),
                                        f"no values for index domain {t.index_domain}"))
            for v in vals:
                terms[(o.id, t.id, v)] = (o, t)

    obj_ids = list(by_id)
    mem = c.execute("SELECT m.design_object_id, m.terminal_def_id, m.terminal_index, m.net_instance_id, n.net_path, "
                    "n.domain_kind, n.isolation_group FROM wp4a.net_membership m JOIN wp4a.net_instance n "
                    "ON n.id = m.net_instance_id WHERE m.design_object_id = ANY(%s)", (obj_ids,)).fetchall()
    net_of: dict[TermKey, UUID] = {}
    net_info: dict[UUID, tuple[str, str, str | None]] = {}
    net_members: dict[UUID, list[TermKey]] = defaultdict(list)
    counter: Counter = Counter()
    for oid, tid, tidx, nid, npath, dom, grp in mem:
        key = (oid, tid, tidx)
        counter[key] += 1
        net_of[key] = nid
        net_info[nid] = (npath, dom, grp)
        net_members[nid].append(key)
    nc = {(r[0], r[1], r[2]) for r in c.execute(
        "SELECT design_object_id, terminal_def_id, terminal_index FROM wp4a.terminal_nc_declaration "
        "WHERE design_object_id = ANY(%s)", (obj_ids,))}

    def tp(key: TermKey) -> str:
        if key in terms:
            o, t = terms[key]
            return _tpath(o.path, t.name, key[2])
        return f"{key}"

    # CV-01: every terminal in at most one net (also enforced by the primary key)
    for key, n in counter.items():
        if n > 1:
            findings.append(Finding("CV-01", "ERROR", tp(key), f"terminal is a member of {n} nets"))
    # CV-02: required terminals connected or declared NOT_CONNECTED; never both
    for key, (o, t) in sorted(terms.items(), key=lambda kv: tp(kv[0])):
        if t.required and key not in net_of and key not in nc:
            findings.append(Finding("CV-02", "ERROR", tp(key), "required terminal is in no net and not declared NOT_CONNECTED"))
        if key in nc and key in net_of:
            findings.append(Finding("CV-02", "ERROR", tp(key), "terminal is declared NOT_CONNECTED but is a member of a net"))
    # CV-03: stated terminal domains agree with the net's domain
    unstated = 0
    for nid, keys in net_members.items():
        npath, dom, _ = net_info[nid]
        for key in keys:
            t = terms[key][1] if key in terms else None
            if t is None:
                continue
            if t.domain_kind is None:
                unstated += 1
            elif dom != "UNSTATED" and t.domain_kind != dom:
                findings.append(Finding("CV-03", "ERROR", tp(key), f"terminal domain {t.domain_kind} on net {npath} ({dom})"))
    if unstated:
        findings.append(Finding("CV-03", "INFO", scope, f"{unstated} net members have no stated domain; checked against the net "
                                                        "only where stated"))
    # CV-04: distinct expected potentials never share a net (from the net templates that contributed members)
    pot: dict[TermKey, set[str]] = defaultdict(set)
    tdom: dict[TermKey, set[str]] = defaultdict(set)
    for o in by_id.values():
        cfg, domains = stage_of(o)
        model = StructureModel(k, domains, cfg)
        for _c, nd, _v, members in model.net_template_sets([o]):
            for key in members:
                if nd.expected_potential:
                    pot[key].add(nd.expected_potential)
                if nd.domain_kind and nd.domain_kind != "UNSTATED":
                    tdom[key].add(nd.domain_kind)
    for nid, keys in net_members.items():
        ps = set().union(*(pot.get(key, set()) for key in keys))
        if len(ps) > 1:
            findings.append(Finding("CV-04", "ERROR", net_info[nid][0], f"expected potentials {sorted(ps)} share one net"))
        # CV-03 from the final structure (PR-S1-301): the net templates whose members a net now joins disagree on the
        # domain - e.g. a binding joins a DC_RAIL_POS net to a DC_RAIL_NEG net whose terminals state no domain
        ds = set().union(*(tdom.get(key, set()) for key in keys))
        if len(ds) > 1:
            findings.append(Finding("CV-03", "ERROR", net_info[nid][0], f"net joins net domains {sorted(ds)}"))
    # CV-05: signal nets have exactly one driver (OUT) and at least one receiver
    not_evaluable = 0
    for nid, keys in net_members.items():
        tds = [terms[key][1] for key in keys if key in terms]
        if not tds or any(t.nature != "SIGNAL" for t in tds):
            continue
        if any(t.direction is None for t in tds):
            not_evaluable += 1
            continue
        drivers = sum(1 for t in tds if t.direction == "OUT")
        receivers = sum(1 for t in tds if t.direction in ("IN", "BIDIR"))
        if drivers != 1 or receivers < 1:
            findings.append(Finding("CV-05", "ERROR", net_info[nid][0], f"{drivers} drivers and {receivers} receivers"))
    if not_evaluable:
        findings.append(Finding("CV-05", "INFO", scope, f"{not_evaluable} signal nets have members without a stated direction "
                                                        "(N-40); driver count not evaluable until they are bound"))
    # CV-06: one isolation group per net, unless an isolation barrier object is on the net
    for nid, keys in net_members.items():
        groups = {terms[key][1].isolation_group for key in keys if key in terms} - {None}
        barrier = any(terms[key][0].type.is_isolation_barrier for key in keys if key in terms)
        if len(groups) > 1 and not barrier:
            findings.append(Finding("CV-06", "ERROR", net_info[nid][0], f"net spans isolation groups {sorted(groups)}"))
    # CV-07: bindings conform (types compatible, roles one-to-one)
    for bid, a, b in c.execute("SELECT b.id, b.port_a_id, b.port_b_id FROM wp4a.port_binding b JOIN wp4a.port_instance p "
                               "ON p.id = b.port_a_id WHERE b.design_revision_id = %s AND p.owner_object_id = ANY(%s)",
                               (revision, obj_ids)).fetchall():
        ra = {r[0] for r in c.execute("SELECT member_role FROM wp4a.port_instance_terminal WHERE port_instance_id = %s", (a,))}
        rb = {r[0] for r in c.execute("SELECT member_role FROM wp4a.port_instance_terminal WHERE port_instance_id = %s", (b,))}
        if ra != rb:
            findings.append(Finding("CV-07", "ERROR", None, f"binding {bid}: roles {sorted(ra ^ rb)} unmapped"))
    # CV-08: structural completeness (required slots present for every index value)
    for o in by_id.values():
        cfg, domains = stage_of(o)
        model = StructureModel(k, domains, cfg)
        for slot in o.type.slots:
            if slot.min_count < 1:
                continue
            for v in (domains.get(slot.index_domain, []) if slot.index_domain else [None]):
                n = sum(1 for ch in o.children if ch.slot and ch.slot.id == slot.id and ch.slot_index == v)
                if n < slot.min_count and model.applicable(slot.applicability, o.path, o.path) is not False:
                    findings.append(Finding("CV-08", "ERROR", f"{o.path}/{slot.name}" + (f"[{v}]" if v else ""),
                                            f"required slot has {n} instances (minimum {slot.min_count})"))
    # CV-09: template rule
    findings.append(Finding("CV-09", "INFO", scope, "net-template patterns are checked at package publication: CL-11b R-07, "
                            "tests/db/test_knowledge.py::test_r07_semantic_validation_reports_the_problem_with_a_path "
                            "(cases 'unknown net terminal', 'unknown net slot', 'index variable without indexed net')"))
    # CV-10: a connected signal terminal's reference terminal is connected in the same isolation group
    for key, (o, t) in terms.items():
        if t.reference_terminal_id is None or key not in net_of:
            continue
        ref = (key[0], t.reference_terminal_id, key[2])
        if ref not in net_of:
            findings.append(Finding("CV-10", "ERROR", tp(key), "reference terminal is not connected"))
            continue
        ga, gb = net_info[net_of[key]][2], net_info[net_of[ref]][2]
        if ga and gb and ga != gb:
            findings.append(Finding("CV-10", "ERROR", tp(key), f"reference terminal is in isolation group {gb}, not {ga}"))
    # CV-11: no dangling net
    for nid, keys in net_members.items():
        if len(keys) == 1 and not (keys[0] in terms and terms[keys[0]][1].is_boundary):
            findings.append(Finding("CV-11", "WARNING", net_info[nid][0], "net has a single member"))
    # CV-12: NEUTRAL and PROTECTIVE_EARTH join only through a declared bonding object (WP4A §7.5, §7.5.1 matrix).
    # Mapping (NEW, N-57): "through" means the NEUTRAL net and the PE net stay distinct nets and the only objects
    # with terminals on both are declared bonding objects (slot role BONDING_OBJECT). A net that holds both domains
    # is a direct join; an undeclared object spanning the two nets is a join through a non-bonding object.
    def net_domains(nid):
        return {terms[key][1].domain_kind for key in net_members[nid] if key in terms} | {net_info[nid][1]}
    neutral = {nid for nid in net_members if "NEUTRAL" in net_domains(nid)}
    earth = {nid for nid in net_members if "PROTECTIVE_EARTH" in net_domains(nid)}
    for nid in sorted(neutral & earth, key=lambda n: net_info[n][0]):
        findings.append(Finding("CV-12", "ERROR", net_info[nid][0], "NEUTRAL and PROTECTIVE_EARTH on one net (direct join)"))
    for o in sorted(by_id.values(), key=lambda x: x.path):
        if o.type.kind != "LEAF":                                # a composite's boundary terminals are not a join
            continue
        mine = {net_of[key] for key in terms if key[0] == o.id and key in net_of}
        spans = mine & neutral and mine & earth and not (mine & neutral & earth)
        if spans and not (o.slot and o.slot.role == "BONDING_OBJECT"):
            findings.append(Finding("CV-12", "ERROR", o.path,
                                    "object joins NEUTRAL and PROTECTIVE_EARTH but is not a declared bonding object"))
    # GC-08 (APPROVED): an unbound required port is a freeze finding — reported (WARNING) here, so that P6 reports it for
    # a WORKING freeze and blocks a RELEASE freeze. Every port is required unless its package marks it optional (N-90).
    # Owner decisions (S1 rounds 2 and 3, N-96 APPROVED): a port is not required when every one of its terminals is a
    # terminal of a REQUIRED port of an enclosing object, or on one net with such a terminal - e.g. a switch position's
    # GATE, which reaches the stage's GATE_HI/GATE_LO (GC-04) through the leg's gate nets. If the covering port is
    # optional, the inner port is reported again, so no unconnected gate goes unreported (PR-S1-207).
    for path, in c.execute(
            "SELECT p.path FROM wp4a.port_instance p JOIN wp4a.port_def d ON d.id = p.port_def_id "
            "JOIN wp4a.design_object po ON po.id = p.owner_object_id "
            "WHERE p.design_revision_id = %s AND p.owner_object_id = ANY(%s) AND NOT d.optional AND NOT EXISTS "
            "(SELECT 1 FROM wp4a.port_binding_endpoint e WHERE e.port_instance_id = p.id) "
            "AND NOT (EXISTS (SELECT 1 FROM wp4a.port_instance_terminal x WHERE x.port_instance_id = p.id) "
            "AND NOT EXISTS (SELECT 1 FROM wp4a.port_instance_terminal x WHERE x.port_instance_id = p.id AND NOT EXISTS "
            "(SELECT 1 FROM wp4a.port_instance_terminal y JOIN wp4a.port_instance q ON q.id = y.port_instance_id "
            "JOIN wp4a.port_def qd ON qd.id = q.port_def_id "
            "JOIN wp4a.design_object qo ON qo.id = q.owner_object_id WHERE q.design_revision_id = p.design_revision_id "
            "AND NOT qd.optional "
            "AND q.id <> p.id AND starts_with(po.path, qo.path || '/') AND ((y.design_object_id = x.design_object_id "
            "AND y.terminal_def_id = x.terminal_def_id AND y.terminal_index = x.terminal_index) OR EXISTS "
            "(SELECT 1 FROM wp4a.net_membership mx JOIN wp4a.net_membership my ON my.net_instance_id = mx.net_instance_id "
            "WHERE mx.design_object_id = x.design_object_id AND mx.terminal_def_id = x.terminal_def_id "
            "AND mx.terminal_index = x.terminal_index AND my.design_object_id = y.design_object_id "
            "AND my.terminal_def_id = y.terminal_def_id AND my.terminal_index = y.terminal_index))))) "
            "ORDER BY p.path", (revision, obj_ids)).fetchall():
        findings.append(Finding("PORT_UNBOUND", "WARNING", path, "required port is not bound (GC-08)"))
    return findings
