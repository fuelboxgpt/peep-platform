"""WP4A's port for WP2's revision operations: copy, serialisation, freeze checks and replay plan (PR-S1-004).

WP2 calls these functions inside its own transaction after switching to ``peep_wp4a``
(``peep.db.session.as_module``). They are the only code that reads or writes WP4A instance tables on WP2's behalf.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from peep.db.copying import copy_registry, copy_table
from peep.db.session import as_module

#: WP4A tables copied by the S1 §6.3 copy, in insert order (parents before children).
COPY_TABLES: tuple[tuple[str, str], ...] = (
    ("wp4a.design_object", "length(path), path"),
    ("wp4a.port_instance", "path"),
    ("wp4a.port_instance_terminal", "port_instance_id, member_role"),
    ("wp4a.net_instance", "(merged_into IS NOT NULL), net_path, id"),   # kept nets before the markers that point to them
    ("wp4a.net_membership", "design_object_id, terminal_def_id, terminal_index"),
    ("wp4a.net_alias", "alias_path"),
    ("wp4a.port_binding", "id"),
    ("wp4a.port_binding_endpoint", "port_instance_id"),
    ("wp4a.terminal_nc_declaration", "id"),
    ("wp4a.structure_finding", "id"),
    ("wp4a.structure_operation", "idempotency_key"),
    ("wp4a.component_assignment", "element_path"),                       # S3-COMP (MM-05.09)
)


def own_row_ids(c, revision: UUID) -> list[UUID]:
    """Ids of registry-less WP4A CONTENT rows that have their own id (they need new ids in a copy)."""
    return [r[0] for r in c.execute("SELECT id FROM wp4a.structure_finding WHERE design_revision_id = %s", (revision,))]


def copy_rows(c, tenant: UUID, source: UUID, target: UUID, id_map: dict[UUID, UUID]) -> None:
    """Registry rows of WP4A kinds, then every WP4A instance table, remapped through ``id_map``."""
    copy_registry(c, tenant, source, target, id_map, "WP4A")

    def rewrite(col, v):
        return {**v, "revision": str(target)} if col == "result" else v

    for table, order in COPY_TABLES:
        copy_table(c, table, order, source, target, id_map, rewrite if table == "wp4a.structure_operation" else None)


def path_sets(c, revision: UUID) -> dict[str, set[str]]:
    q = (revision,)
    return {
        "objects": {r[0] for r in c.execute("SELECT path FROM wp4a.design_object WHERE design_revision_id = %s", q)},
        "ports": {r[0] for r in c.execute("SELECT path FROM wp4a.port_instance WHERE design_revision_id = %s", q)},
        "nets": {r[0] for r in c.execute("SELECT net_path FROM wp4a.net_instance WHERE design_revision_id = %s "
                                         "AND merged_into IS NULL", q)},
    }


def stage_paths(c, revision: UUID) -> list[str]:
    return [r[0] for r in c.execute("SELECT path FROM wp4a.design_object WHERE design_revision_id = %s "
                                    "AND topology_revision_id IS NOT NULL ORDER BY path", (revision,))]


def instantiated_hashes(c, revision: UUID, paths: list[str] | None = None) -> dict[str, str]:
    from peep.design_model.structure import instantiated_hash
    return {p: instantiated_hash(c, revision, p) for p in (paths if paths is not None else stage_paths(c, revision))}


def referenced_packages(c, revision: UUID) -> set[UUID]:
    """Packages of every object type the structure uses (P1 "every knowledge reference resolves")."""
    return {r[0] for r in c.execute(
        "SELECT DISTINCT t.package_version_id FROM wp4a.design_object o JOIN wp4a.object_type t ON t.id = o.object_type_id "
        "WHERE o.design_revision_id = %s", (revision,))}


def system_report(c, revision: UUID) -> tuple[list[tuple], list[tuple]]:
    """(stored system-scope findings, findings of a fresh run of every check), each sorted (P3, P6; N-76)."""
    from peep.design_model.validation import run_checks
    stored = sorted(tuple(r) for r in c.execute(
        "SELECT code, severity, element_path, message FROM wp4a.structure_finding WHERE design_revision_id = %s "
        "AND run_scope = 'sys'", (revision,)).fetchall())
    fresh = sorted((x.code, x.severity, x.element_path, x.message) for x in run_checks(c, revision, "sys"))
    return stored, fresh


def open_findings(c, revision: UUID) -> list[str]:
    return [f"finding {code} {sev} {path or ''} [{scope}]" for scope, code, sev, path in c.execute(
        "SELECT run_scope, code, severity, element_path FROM wp4a.structure_finding WHERE design_revision_id = %s "
        "AND severity IN ('ERROR','WARNING') AND run_scope NOT LIKE 'bind:%%' ORDER BY 1, 2, 4",   # PR-S1-202, as serialise
        (revision,)).fetchall()]


#: AIB Rev 1.1 §6.2: "INCOMPLETE … a structural finding (CV-02, STRUCTURE_UNDETERMINED)". PORT_UNBOUND (GC-08) is
#: not named there: it stays a P6 freeze finding only (PR-S2ST-002).
ASSESSMENT_CODES = ("CV-02", "STRUCTURE_UNDETERMINED")


def assessment_findings(c, revision: UUID) -> list[str]:
    """The open structural findings that make an engineering assessment INCOMPLETE (AIB §6.2), as text lines in
    code-point order: CV-02 and STRUCTURE_UNDETERMINED from a fresh run of every structural check, and the
    STRUCTURE_UNDETERMINED findings stored when a stage could not be instantiated. Computed from the structure, so a
    frozen revision always gives the same lines. Call as ``peep_wp4a`` (WP5's run and plan)."""
    from peep.design_model.validation import run_checks
    out = {(x.code, x.element_path or "", x.message) for x in run_checks(c, revision, "sys")
           if x.code in ASSESSMENT_CODES}
    out |= {(code, path or "", msg) for code, path, msg in c.execute(
        "SELECT code, element_path, message FROM wp4a.structure_finding WHERE design_revision_id = %s "
        "AND code = 'STRUCTURE_UNDETERMINED' AND run_scope NOT LIKE 'bind:%%'", (revision,)).fetchall()}
    return [f"{code} {path}: {msg}" for code, path, msg in sorted(out)]


def replay_plan(c, revision: UUID) -> dict[str, Any] | None:
    """What a re-instantiation needs, from the pinned knowledge ids (PR-S1-008); None without a system root."""
    from peep.parameters.configuration import stage_configurations
    sys_row = c.execute(
        "SELECT t.key, p.package_id || '@' || p.version, t.id FROM wp4a.design_object o JOIN wp4a.object_type t "
        "ON t.id = o.object_type_id JOIN wp2.package_version p ON p.id = t.package_version_id "
        "WHERE o.design_revision_id = %s AND o.path = 'sys'", (revision,)).fetchone()
    if not sys_row:
        return None
    with as_module(c, "peep_wp3"):
        configs = stage_configurations(c, revision)
    stages = [(path, f"{dkey}/{vkey}@{sem}", tid, configs.get(oid, {})) for oid, path, dkey, vkey, sem, tid in c.execute(
        "SELECT o.id, o.path, d.key, v.variant_key, r.semver, r.id FROM wp4a.design_object o "
        "JOIN wp4a.topology_revision r ON r.id = o.topology_revision_id JOIN wp4a.topology_variant v ON v.id = r.variant_id "
        "JOIN wp4a.topology_definition d ON d.id = v.definition_id WHERE o.design_revision_id = %s ORDER BY o.path",
        (revision,)).fetchall()]
    pairs = sorted(tuple(sorted((a, b))) for a, b in c.execute(
        "SELECT pa.path, pb.path FROM wp4a.port_binding x JOIN wp4a.port_instance pa ON pa.id = x.port_a_id "
        "JOIN wp4a.port_instance pb ON pb.id = x.port_b_id WHERE x.design_revision_id = %s", (revision,)).fetchall())
    return {"sys": sys_row, "stages": stages, "pairs": pairs}


def _tpath(obj_path: str, name: str, idx: str) -> str:
    return f"{obj_path}.{name}" + (f"[{idx}]" if idx else "")


def serialise(c, revision: UUID) -> dict[str, Any]:
    """WP4A CONTENT rows by path or key, no revision-row UUIDs (S1 §4.6 content_hash scope; N-84)."""
    q = {"r": revision}
    obj = {r[0]: r[1] for r in c.execute("SELECT id, path FROM wp4a.design_object WHERE design_revision_id = %(r)s", q)}
    port = {r[0]: r[1] for r in c.execute("SELECT id, path FROM wp4a.port_instance WHERE design_revision_id = %(r)s", q)}
    net = {r[0]: r[1] for r in c.execute("SELECT id, net_path FROM wp4a.net_instance WHERE design_revision_id = %(r)s", q)}
    objects = [[path, f"{tk}@{pkg}@{ver}", slot, ix, topo, dom] for path, tk, pkg, ver, slot, ix, topo, dom in c.execute(
        "SELECT o.path, t.key, p.package_id, p.version, sd.slot_name, o.index_values, "
        "CASE WHEN o.topology_revision_id IS NULL THEN NULL ELSE d.key || '/' || v.variant_key || '@' || r.semver END, "
        "o.index_domains FROM wp4a.design_object o JOIN wp4a.object_type t ON t.id = o.object_type_id "
        "JOIN wp2.package_version p ON p.id = t.package_version_id LEFT JOIN wp4a.slot_def sd ON sd.id = o.slot_def_id "
        "LEFT JOIN wp4a.topology_revision r ON r.id = o.topology_revision_id "
        "LEFT JOIN wp4a.topology_variant v ON v.id = r.variant_id LEFT JOIN wp4a.topology_definition d ON d.id = v.definition_id "
        "WHERE o.design_revision_id = %(r)s", q).fetchall()]
    ports = [list(r) for r in c.execute(
        "SELECT pi.path, d.name, pt.key, pi.port_index FROM wp4a.port_instance pi JOIN wp4a.port_def d ON d.id = pi.port_def_id "
        "JOIN wp4a.port_type pt ON pt.id = pi.port_type_id WHERE pi.design_revision_id = %(r)s", q).fetchall()]
    port_terminals = [[port[pid], role, _tpath(obj[oid], tname, tidx)] for pid, role, oid, tname, tidx in c.execute(
        "SELECT x.port_instance_id, x.member_role, x.design_object_id, t.name, x.terminal_index "
        "FROM wp4a.port_instance_terminal x JOIN wp4a.terminal_def t ON t.id = x.terminal_def_id "
        "WHERE x.design_revision_id = %(r)s", q).fetchall()]
    # PR-S1-101: only active nets are content. Which stage net became a merged marker depends on binding order, and
    # every marker's pre-merge path is already recorded order-independently as a net alias, so markers are left out.
    nets = [[npath, obj[owner], ndef, dom, pot, iso] for npath, owner, ndef, dom, pot, iso in c.execute(
        "SELECT n.net_path, n.owner_object_id, nd.name_pattern, n.domain_kind, n.expected_potential, n.isolation_group "
        "FROM wp4a.net_instance n LEFT JOIN wp4a.net_def nd ON nd.id = n.net_def_id "
        "WHERE n.design_revision_id = %(r)s AND n.merged_into IS NULL", q).fetchall()]
    memberships = [[net[nid], _tpath(obj[oid], tname, tidx), bnd] for nid, oid, tname, tidx, bnd in c.execute(
        "SELECT m.net_instance_id, m.design_object_id, t.name, m.terminal_index, m.is_boundary FROM wp4a.net_membership m "
        "JOIN wp4a.terminal_def t ON t.id = m.terminal_def_id WHERE m.design_revision_id = %(r)s", q).fetchall()]
    aliases = [[a, net[nid]] for a, nid in c.execute(
        "SELECT alias_path, net_instance_id FROM wp4a.net_alias WHERE design_revision_id = %(r)s", q).fetchall()]
    bindings = [sorted([port[a], port[b]]) for a, b in c.execute(
        "SELECT port_a_id, port_b_id FROM wp4a.port_binding WHERE design_revision_id = %(r)s", q).fetchall()]
    endpoints = [[port[p], sorted([port[a], port[b]])] for p, a, b in c.execute(
        "SELECT e.port_instance_id, b.port_a_id, b.port_b_id FROM wp4a.port_binding_endpoint e "
        "JOIN wp4a.port_binding b ON b.id = e.port_binding_id WHERE e.design_revision_id = %(r)s", q).fetchall()]
    nc = [[_tpath(obj[oid], tname, tidx), reason] for oid, tname, tidx, reason in c.execute(
        "SELECT x.design_object_id, t.name, x.terminal_index, x.reason FROM wp4a.terminal_nc_declaration x "
        "JOIN wp4a.terminal_def t ON t.id = x.terminal_def_id WHERE x.design_revision_id = %(r)s", q).fetchall()]
    # PR-S1-202: binding-time findings ('bind:' scopes) are a log of which binding first met a conflict, so they depend
    # on the binding order; the same CV-03/CV-04 conflicts are in the sys scope, computed from the final structure
    findings = [list(r) for r in c.execute(
        "SELECT run_scope, code, severity, element_path, message FROM wp4a.structure_finding WHERE design_revision_id = %(r)s "
        "AND run_scope NOT LIKE 'bind:%%'", q).fetchall()]
    operations = [[key, req.strip(), {k: v for k, v in result.items() if k != "revision"}] for key, req, result in c.execute(
        "SELECT idempotency_key, request_hash, result FROM wp4a.structure_operation WHERE design_revision_id = %(r)s",
        q).fetchall()]

    def srt(rows):
        return sorted(rows, key=lambda r: json.dumps(r, sort_keys=True, default=str))

    out = {"objects": srt(objects), "ports": srt(ports), "port_terminals": srt(port_terminals), "nets": srt(nets),
           "memberships": srt(memberships), "net_aliases": srt(aliases), "port_bindings": srt(bindings),
           "binding_endpoints": srt(endpoints), "nc_declarations": srt(nc), "structure_findings": srt(findings),
           "structure_operations": srt(operations)}
    # component assignments (S3-COMP) only when present, so content hashes of revisions without them keep their value
    rows = assignments(c, revision)
    if rows:
        from peep.components import ports as comp_port
        with as_module(c, "peep_wp6"):
            out["component_assignments"] = [[a.path, comp_port.pinnable(c, a.component_revision_id).reference,
                                             a.multiplicity, a.current_sharing] for a in rows]
    return out


@dataclass(frozen=True)
class Assignment:
    path: str
    object_type: str
    component_role: str | None
    component_revision_id: UUID
    multiplicity: int
    current_sharing: str


def assignments(c, revision: UUID) -> list[Assignment]:
    """The component assignments of the revision by path (MM-05.09; for WP5's read-through and WP2's section D)."""
    return [Assignment(*r) for r in c.execute(
        "SELECT a.element_path, t.key, sd.component_role, a.component_revision_id, a.multiplicity, a.current_sharing "
        "FROM wp4a.component_assignment a JOIN wp4a.design_object o ON o.id = a.design_object_id "
        "JOIN wp4a.object_type t ON t.id = o.object_type_id LEFT JOIN wp4a.slot_def sd ON sd.id = o.slot_def_id "
        "WHERE a.design_revision_id = %s ORDER BY a.element_path", (revision,)).fetchall()]


def component_positions(c, revision: UUID) -> dict[str, str]:
    """path -> component role of every LEAF design object whose slot has a component role (the positions a component
    can be assigned to; S3-SEL selection requests, DR-072 item 3)."""
    return {r[0]: r[1] for r in c.execute(
        "SELECT o.path, sd.component_role FROM wp4a.design_object o JOIN wp4a.object_type t ON t.id = o.object_type_id "
        "JOIN wp4a.slot_def sd ON sd.id = o.slot_def_id WHERE o.design_revision_id = %s AND t.kind = 'LEAF' "
        "AND sd.component_role IS NOT NULL ORDER BY o.path", (revision,)).fetchall()}


def objects_with_role(c, revision: UUID, stage: str, roles: tuple[str, ...],
                      slots: tuple[str, ...] | None = None) -> list[str]:
    """Paths of the design objects of stage ``stage`` whose slot has one of ``roles`` (WP5's topology rule instances)
    and, when ``slots`` is given, whose slot name is one of ``slots`` — the exact slot name, never a prefix or a path
    (S4-FIX, OI-178, owner answer Q1 a: the ``slot`` key of a selector filter)."""
    return [r[0] for r in c.execute(
        "SELECT o.path FROM wp4a.design_object o JOIN wp4a.slot_def sd ON sd.id = o.slot_def_id "
        "WHERE o.design_revision_id = %s AND o.path LIKE %s AND sd.component_role = ANY(%s) "
        "AND (%s::text[] IS NULL OR sd.slot_name = ANY(%s::text[])) ORDER BY o.path",
        (revision, stage.replace("%", r"\%").replace("_", r"\_") + "/%", list(roles),
         None if slots is None else list(slots), None if slots is None else list(slots))).fetchall()]


def switching_cells(c, revision: UUID) -> list[dict[str, Any]]:
    """Switching cell types instantiated in the revision: type key, package@version, authored content (switching
    states, transitions, interlocks) and the object paths, for WP5's interlock and transition checks (S2-REL, T2-23)."""
    return [{"type": key, "package": f"{pkg}@{ver}", "content": content, "objects": list(paths)}
            for key, pkg, ver, content, paths in c.execute(
                "SELECT t.key, p.package_id, p.version, t.content, array_agg(o.path ORDER BY o.path) "
                "FROM wp4a.design_object o JOIN wp4a.object_type t ON t.id = o.object_type_id "
                "JOIN wp2.package_version p ON p.id = t.package_version_id "
                "WHERE o.design_revision_id = %s AND t.is_switching_cell GROUP BY t.key, p.package_id, p.version, t.content "
                "ORDER BY t.key, p.package_id, p.version", (revision,)).fetchall()]


# ---------------------------------------------------------------------------------------------- MOD-09 reads (S6-SCH)
@dataclass(frozen=True)
class TopologyNet:
    """A topology net of the revision as MOD-09 needs it (I.5 realisation, SC-04, XG-1). ``active_path`` is the path of
    the net that holds the members now: the net itself, or the net it was merged into by a port binding (DR-019)."""

    id: UUID
    path: str
    active_id: UUID
    active_path: str
    isolation_group: str | None
    domain_kind: str


def topology_nets(c, revision: UUID) -> dict[UUID, TopologyNet]:
    """Every topology net of the revision (merged markers included) by id. Call as ``peep_wp4a`` (S6-SCH, read only)."""
    rows = {r[0]: r for r in c.execute(
        "SELECT id, net_path, merged_into, isolation_group, domain_kind FROM wp4a.net_instance "
        "WHERE design_revision_id = %s", (revision,)).fetchall()}
    out: dict[UUID, TopologyNet] = {}
    for nid, (_, path, _merged, _iso, _dom) in rows.items():
        active, seen = nid, set()
        while rows[active][2] is not None and active not in seen:      # follow merge markers to the kept net
            seen.add(active)
            active = rows[active][2]
        out[nid] = TopologyNet(nid, path, active, rows[active][1], rows[active][3], rows[active][4])
    return out


def resolve_net_path(c, revision: UUID, path: str) -> UUID | None:
    """The id of the topology net a path names now: an active net path, or an alias kept after a merge (DR-019, GC-03).
    Call as ``peep_wp4a``."""
    row = c.execute("SELECT id FROM wp4a.net_instance WHERE design_revision_id = %s AND net_path = %s "
                    "AND merged_into IS NULL", (revision, path)).fetchone()
    if row is None:
        row = c.execute("SELECT net_instance_id FROM wp4a.net_alias WHERE design_revision_id = %s AND alias_path = %s",
                        (revision, path)).fetchone()
    return row[0] if row else None


def terminal_nets(c, revision: UUID, object_paths: list[str]) -> dict[tuple[str, str], UUID]:
    """(object path, terminal name[index]) -> active topology net id, for the terminals of ``object_paths`` that are
    members of a net. Call as ``peep_wp4a`` (S6-SCH: pin ↔ terminal realisation, SC-04)."""
    out: dict[tuple[str, str], UUID] = {}
    for opath, tname, tidx, nid in c.execute(
            "SELECT o.path, t.name, m.terminal_index, m.net_instance_id FROM wp4a.net_membership m "
            "JOIN wp4a.design_object o ON o.id = m.design_object_id JOIN wp4a.terminal_def t ON t.id = m.terminal_def_id "
            "WHERE m.design_revision_id = %s AND o.path = ANY(%s)", (revision, list(object_paths))).fetchall():
        out[(opath, tname + (f"[{tidx}]" if tidx else ""))] = nid
    return out


def net_natures(c, revision: UUID) -> dict[UUID, frozenset[str]]:
    """Active topology net id -> the natures (POWER, SIGNAL, THERMAL; F.2 TerminalDef) of its member terminals. A net
    with no member terminal maps to the empty set (its nature is UNKNOWN). Call as ``peep_wp4a`` (S6-SCH: XG-1 power
    nets, owner answer A-88)."""
    out: dict[UUID, set[str]] = {r[0]: set() for r in c.execute(
        "SELECT id FROM wp4a.net_instance WHERE design_revision_id = %s AND merged_into IS NULL", (revision,)).fetchall()}
    for nid, nature in c.execute(
            "SELECT m.net_instance_id, t.nature FROM wp4a.net_membership m JOIN wp4a.terminal_def t "
            "ON t.id = m.terminal_def_id WHERE m.design_revision_id = %s", (revision,)).fetchall():
        if nid in out:                                   # members of a merged net moved to the kept net (DR-019)
            out[nid].add(nature)
    return {k: frozenset(v) for k, v in out.items()}


def design_object_ids(c, revision: UUID, paths: list[str]) -> dict[str, UUID]:
    """path -> design object id for the paths that exist. Call as ``peep_wp4a`` (S6-SCH)."""
    return {r[1]: r[0] for r in c.execute("SELECT id, path FROM wp4a.design_object WHERE design_revision_id = %s "
                                          "AND path = ANY(%s)", (revision, list(paths))).fetchall()}


def design_object_paths(c, revision: UUID, ids: list[UUID]) -> dict[UUID, str]:
    """id -> current path of design objects. Call as ``peep_wp4a`` (S6-SCH: stale realisation)."""
    return {r[0]: r[1] for r in c.execute("SELECT id, path FROM wp4a.design_object WHERE design_revision_id = %s "
                                          "AND id = ANY(%s)", (revision, list(ids))).fetchall()}


def subtree_objects(c, revision: UUID, path: str) -> list[tuple[str, str, str | None, str]]:
    """(path, object type key, component role, kind) of ``path`` and every object below it, sorted by path. Call as
    ``peep_wp4a`` (S6-SCH scaffold, I.10)."""
    like = path.replace("%", r"\%").replace("_", r"\_") + "/%"
    return [tuple(r) for r in c.execute(
        "SELECT o.path, t.key, sd.component_role, t.kind FROM wp4a.design_object o "
        "JOIN wp4a.object_type t ON t.id = o.object_type_id LEFT JOIN wp4a.slot_def sd ON sd.id = o.slot_def_id "
        "WHERE o.design_revision_id = %s AND (o.path = %s OR o.path LIKE %s) ORDER BY o.path",
        (revision, path, like)).fetchall()]


def object_paths(c, revision: UUID, ids: list[UUID]) -> dict[UUID, str]:
    """id -> path of the given design objects of the revision (S6-BOM: effectivity binds options to stage paths).
    Call as ``peep_wp4a``."""
    return {r[0]: r[1] for r in c.execute("SELECT id, path FROM wp4a.design_object WHERE design_revision_id = %s "
                                          "AND id = ANY(%s)", (revision, list(ids))).fetchall()}
