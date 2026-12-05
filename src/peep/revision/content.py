"""Revision content_hash (S1 §4.6, NEW scope for WP4A and WP2 approval) — task CL-11e R-04.

"All CONTENT-kind rows (§6.3) serialised by path or key, plus lockfile_hash; excludes UUIDs and all RECORD-kind rows."
Every revision-scoped reference is replaced by the path or key of the row it points to; knowledge references are
replaced by ``key@package@version``. Actor UUIDs are left out. An artefact reference (``artifact_ref``) is kept as it
is: it names content outside the revision, a copy does not remap it, and it is therefore stable (CX-CL-11e-D-001).

Copy invariance applies to the serialisation: a copy (S1 §6.3) of a revision serialises identically. The final
content_hash also covers lockfile_hash, whose header carries the revision id and generation time, so a copy's
content_hash differs from its parent's (N-84, clarified after Codex r1).

The serialisation reads WP4A and WP3 tables through the SELECT grants those modules give WP2 (read-only); it writes
nothing.
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any
from uuid import UUID

from peep.revision import lockfile
from peep.shared.canonical import sha256_hex


def _num(v: Any) -> Any:
    if isinstance(v, Decimal):
        return format(v.normalize(), "f") if v == v.to_integral_value() else str(v.normalize())
    return v


def _tpath(obj_path: str, name: str, idx: str) -> str:
    return f"{obj_path}.{name}" + (f"[{idx}]" if idx else "")


def serialise(c, revision: UUID) -> dict[str, Any]:
    """The revision's CONTENT rows by path or key (no UUIDs)."""
    q = {"r": revision}
    obj = {r[0]: r[1] for r in c.execute(
        "SELECT id, path FROM wp4a.design_object WHERE design_revision_id = %(r)s", q).fetchall()}
    port = {r[0]: r[1] for r in c.execute(
        "SELECT id, path FROM wp4a.port_instance WHERE design_revision_id = %(r)s", q).fetchall()}
    net = {r[0]: r[1] for r in c.execute(
        "SELECT id, net_path FROM wp4a.net_instance WHERE design_revision_id = %(r)s", q).fetchall()}
    ctx = {r[0]: r[1] for r in c.execute(
        "SELECT id, key FROM wp3.operating_context WHERE design_revision_id = %(r)s", q).fetchall()}
    env = {r[0]: r[1] for r in c.execute(
        "SELECT id, key FROM wp3.operating_envelope WHERE design_revision_id = %(r)s", q).fetchall()}
    bindable = {**obj, **port, **net}

    objects = [[path, f"{tk}@{pkg}@{ver}", slot, ix, topo, cfg, dom] for path, tk, pkg, ver, slot, ix, topo, cfg, dom in c.execute(
        "SELECT o.path, t.key, p.package_id, p.version, sd.slot_name, o.index_values, "
        "CASE WHEN o.topology_revision_id IS NULL THEN NULL ELSE d.key || '/' || v.variant_key || '@' || r.semver END, "
        "o.configuration, o.index_domains FROM wp4a.design_object o JOIN wp4a.object_type t ON t.id = o.object_type_id "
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
    nets = [[npath, obj[owner], ndef, dom, pot, iso] for npath, owner, ndef, dom, pot, iso in c.execute(
        "SELECT n.net_path, n.owner_object_id, nd.name_pattern, n.domain_kind, n.expected_potential, n.isolation_group "
        "FROM wp4a.net_instance n LEFT JOIN wp4a.net_def nd ON nd.id = n.net_def_id WHERE n.design_revision_id = %(r)s",
        q).fetchall()]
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
    findings = [list(r) for r in c.execute(
        "SELECT run_scope, code, severity, element_path, message FROM wp4a.structure_finding WHERE design_revision_id = %(r)s",
        q).fetchall()]
    envelopes = [[k, v] for k, v in c.execute(
        "SELECT key, variables FROM wp3.operating_envelope WHERE design_revision_id = %(r)s", q).fetchall()]
    contexts = [[k, t, env.get(e), lk, v] for k, t, e, lk, v in c.execute(
        "SELECT key, context_type, envelope_id, legacy_key, variables FROM wp3.operating_context "
        "WHERE design_revision_id = %(r)s", q).fetchall()]
    params = []
    for row in c.execute(
            "SELECT p.bindable_id, p.bindable_kind, d.key, pv.package_id, pv.version, p.context_id, p.quantity_identity, "
            "p.behaviour, p.configurability, p.fixed_level, p.lock_stage, p.epistemic_status, p.provenance, p.source_ref, "
            "p.value_form, p.num, p.lo, p.hi, p.bool_val, p.enum_val, p.structured, p.artifact_ref::text, p.unit, "
            "p.missing_data_reason, "
            "p.override_reason, p.derivation_run_id IS NOT NULL, p.adopted_from IS NOT NULL "
            "FROM wp3.parameter_instance p JOIN wp3.parameter_definition_version d ON d.id = p.definition_version_id "
            "JOIN wp2.package_version pv ON pv.id = d.package_version_id WHERE p.design_revision_id = %(r)s", q).fetchall():
        bid, bkind, dkey, pkg, ver, cid, *rest = row
        params.append([bindable[bid], bkind, f"{dkey}@{pkg}@{ver}", ctx[cid], *[_num(v) for v in rest]])
    operations = []
    for key, req, result in c.execute(
            "SELECT idempotency_key, request_hash, result FROM wp4a.structure_operation WHERE design_revision_id = %(r)s",
            q).fetchall():
        operations.append([key, req.strip(), {k: v for k, v in result.items() if k != "revision"}])
    body = lockfile.sections(c, revision)

    def srt(rows):
        return sorted(rows, key=lambda r: json.dumps(r, sort_keys=True, default=str))

    return {
        "objects": srt(objects), "ports": srt(ports), "port_terminals": srt(port_terminals), "nets": srt(nets),
        "memberships": srt(memberships), "net_aliases": srt(aliases), "port_bindings": srt(bindings),
        "binding_endpoints": srt(endpoints), "nc_declarations": srt(nc), "structure_findings": srt(findings),
        "structure_operations": srt(operations), "operating_envelopes": srt(envelopes),
        "operating_contexts": srt(contexts), "parameters": srt(params),
        "lockfile_package_pins": body["A"], "lockfile_topology_pins": body["B"],
    }


def content_hash(c, revision: UUID, lockfile_hash: str) -> str:
    return sha256_hex({"content": serialise(c, revision), "lockfile_hash": lockfile_hash})
