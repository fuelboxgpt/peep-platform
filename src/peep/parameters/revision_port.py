"""WP3's port for WP2's revision operations: copy, serialisation and freeze checks (PR-S1-004).

WP2 calls these functions inside its own transaction after switching to ``peep_wp3``
(``peep.db.session.as_module``). They are the only code that reads or writes WP3 instance tables on WP2's behalf.
WP3 reads the structure (paths of bindables) through its existing SELECT grant on WP4A instance tables.
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any
from uuid import UUID

from peep.db.copying import copy_registry, copy_table
from peep.db.session import as_module
from peep.design_model.element_port import element_paths
from peep.shared.errors import PortError

#: WP3 tables copied by the S1 §6.3 copy, in insert order.
COPY_TABLES: tuple[tuple[str, str], ...] = (
    ("wp3.operating_envelope", "key"),
    ("wp3.operating_context", "key"),
    ("wp3.stage_configuration", "id"),
    ("wp3.parameter_instance", "id"),
)


def blocked_copy_counts(c, revision: UUID) -> tuple[int, int]:
    """(DERIVED values that point to a run of the parent, adopted values that reference a proposal) — N-81."""
    row = c.execute("SELECT count(*) FILTER (WHERE derivation_run_id IS NOT NULL), "
                    "count(*) FILTER (WHERE adopted_from IS NOT NULL) FROM wp3.parameter_instance "
                    "WHERE design_revision_id = %s", (revision,)).fetchone()
    return row[0], row[1]


def copy_rows(c, tenant: UUID, source: UUID, target: UUID, id_map: dict[UUID, UUID]) -> None:
    copy_registry(c, tenant, source, target, id_map, "WP3")
    for table, order in COPY_TABLES:
        copy_table(c, table, order, source, target, id_map)


def referenced_packages(c, revision: UUID) -> set[UUID]:
    return {r[0] for r in c.execute(
        "SELECT DISTINCT d.package_version_id FROM wp3.parameter_instance p JOIN wp3.parameter_definition_version d "
        "ON d.id = p.definition_version_id WHERE p.design_revision_id = %s", (revision,))}


def p4_findings(c, revision: UUID) -> list[str]:
    """S1 §4.9 P4: every SELECTABLE option present in the revision resolves to a permitted value. Configurability comes
    from the definition (PR-S1-002); every lock stage of S1 is at or before the freeze, so no option is skipped (N-91)."""
    out = []
    with as_module(c, "peep_wp4a"):                              # paths from WP4A's port (PR-S1-104)
        paths = element_paths(c, revision)
    rows = sorted(((paths.get(bid), dkey, *rest) for bid, dkey, *rest in c.execute(
        "SELECT p.bindable_id, d.key, p.epistemic_status, p.value_form, p.enum_val, d.value_forms, d.enum_values "
        "FROM wp3.parameter_instance p JOIN wp3.parameter_definition_version d ON d.id = p.definition_version_id "
        "WHERE p.design_revision_id = %s AND d.configurability = 'SELECTABLE'", (revision,)).fetchall()),
        key=lambda r: (r[1], r[0] or ""))
    for path, dkey, status, form, enum_val, forms, enums in rows:
        if status == "UNKNOWN":
            out.append(f"{dkey} on {path}: SELECTABLE option is UNKNOWN")
        elif form not in (forms or []):
            out.append(f"{dkey} on {path}: value form {form} not permitted")
        elif form == "ENUM" and enum_val not in (enums or []):
            out.append(f"{dkey} on {path}: {enum_val!r} is not a permitted value")
    return out


def p5_items(c, revision: UUID) -> list[str]:
    """S1 §4.9 P5: the ASSUMED and UNKNOWN instances."""
    return [f"{st} {dkey} @ {ctx_key}" for st, dkey, ctx_key in c.execute(
        "SELECT p.epistemic_status, d.key, oc.key FROM wp3.parameter_instance p JOIN wp3.parameter_definition_version d "
        "ON d.id = p.definition_version_id JOIN wp3.operating_context oc ON oc.id = p.context_id "
        "WHERE p.design_revision_id = %s AND p.epistemic_status IN ('ASSUMED','UNKNOWN') ORDER BY 1, 2, 3",
        (revision,)).fetchall()]


def _num(v: Any) -> Any:
    if isinstance(v, Decimal):
        return format(v.normalize(), "f") if v == v.to_integral_value() else str(v.normalize())
    return v


def serialise(c, revision: UUID) -> dict[str, Any]:
    """WP3 CONTENT rows by path or key, no revision-row UUIDs (S1 §4.6 content_hash scope; N-84)."""
    q = {"r": revision}
    with as_module(c, "peep_wp4a"):                              # paths from WP4A's port (PR-S1-104)
        paths = element_paths(c, revision)
    ctx = {r[0]: r[1] for r in c.execute("SELECT id, key FROM wp3.operating_context WHERE design_revision_id = %(r)s", q)}
    env = {r[0]: r[1] for r in c.execute("SELECT id, key FROM wp3.operating_envelope WHERE design_revision_id = %(r)s", q)}
    # S3-ENV (DR-071): the generation specification and the generation record are appended only when present, so a
    # revision without generated points serialises (and hashes) exactly as before
    envelopes = [[k, v] + ([g] if g is not None else []) for k, v, g in c.execute(
        "SELECT key, variables, generation FROM wp3.operating_envelope WHERE design_revision_id = %(r)s", q).fetchall()]
    contexts = [[k, t, env.get(e), lk, v] + ([g] if g is not None else []) for k, t, e, lk, v, g in c.execute(
        "SELECT key, context_type, envelope_id, legacy_key, variables, generation FROM wp3.operating_context "
        "WHERE design_revision_id = %(r)s", q).fetchall()]
    configurations = [[paths[o], cfg] for o, cfg in c.execute(
        "SELECT stage_object_id, configuration FROM wp3.stage_configuration WHERE design_revision_id = %(r)s", q).fetchall()]
    params = []
    for row in c.execute(
            "SELECT p.bindable_id, p.bindable_kind, d.key, pv.package_id, pv.version, p.context_id, p.quantity_identity, "
            "p.behaviour, p.configurability, p.fixed_level, p.lock_stage, p.epistemic_status, p.provenance, p.source_ref, "
            "p.value_form, p.num, p.lo, p.hi, p.bool_val, p.enum_val, p.structured, p.artifact_ref::text, p.unit, "
            "p.missing_data_reason, p.override_reason, p.derivation_run_id IS NOT NULL, p.adopted_from IS NOT NULL "
            "FROM wp3.parameter_instance p JOIN wp3.parameter_definition_version d ON d.id = p.definition_version_id "
            "JOIN wp2.package_version pv ON pv.id = d.package_version_id WHERE p.design_revision_id = %(r)s", q).fetchall():
        bid, bkind, dkey, pkg, ver, cid, *rest = row
        params.append([paths[bid], bkind, f"{dkey}@{pkg}@{ver}", ctx[cid], *[_num(v) for v in rest]])

    def srt(rows):
        return sorted(rows, key=lambda r: json.dumps(r, sort_keys=True, default=str))

    return {"operating_envelopes": srt(envelopes), "operating_contexts": srt(contexts),
            "stage_configurations": srt(configurations), "parameters": srt(params)}


# ---------------------------------------------------------------------- run inputs (S2-RUN-b)
def contexts(c, revision: UUID) -> list[tuple[UUID, str, str]]:
    """(id, key, context type) of every operating context of the revision, by key."""
    return [tuple(r) for r in c.execute("SELECT id, key, context_type FROM wp3.operating_context "
                                        "WHERE design_revision_id = %s ORDER BY key", (revision,)).fetchall()]


def binding_values(c, revision: UUID) -> list[tuple[str, str, str, Any]]:
    """(element path, definition key, context key, binding value) of every parameter with a value, for a calculation
    run. Binding values follow the evaluator's form: SCALAR ``{"qty": {value, unit}}``, INTERVAL ``{"interval": …}``,
    BOOLEAN and ENUM as plain values. A parameter without a value (UNKNOWN, or a form a run does not read) is left out,
    so the run sees it as UNKNOWN: never defaulted. Call as ``peep_wp3``."""
    with as_module(c, "peep_wp4a"):
        paths = element_paths(c, revision)
    out = []
    for bid, key, ckey, form, num, lo, hi, b, e, unit, status in c.execute(
            "SELECT p.bindable_id, d.key, o.key, p.value_form, p.num, p.lo, p.hi, p.bool_val, p.enum_val, p.unit, "
            "p.epistemic_status FROM wp3.parameter_instance p "
            "JOIN wp3.parameter_definition_version d ON d.id = p.definition_version_id "
            "JOIN wp3.operating_context o ON o.id = p.context_id WHERE p.design_revision_id = %s", (revision,)).fetchall():
        if status == "UNKNOWN":
            continue
        v: Any = None
        if form == "SCALAR" and num is not None:
            v = {"qty": {"value": float(num), "unit": unit or ""}}
        elif form == "INTERVAL" and lo is not None and hi is not None:
            v = {"interval": {"lo": {"qty": {"value": float(lo), "unit": unit or ""}},
                              "hi": {"qty": {"value": float(hi), "unit": unit or ""}}}}
        elif form == "BOOLEAN" and b is not None:
            v = bool(b)
        elif form == "ENUM" and e is not None:
            v = e
        if v is not None:
            out.append((paths[bid], key, ckey, v))
    return sorted(out, key=lambda r: (r[0], r[1], r[2]))


def generated_bindings(c, revision: UUID) -> tuple[list[tuple[str, str, str, Any]], list[str], list[tuple[str, str]]]:
    """(bindings, findings, unresolved) of the generated operating points, for a calculation run (S3-ENV, DR-071).

    *bindings*: (element path, definition key, context key, binding value) of every bound coordinate: SCALAR
    ``{"qty": {value, unit}}`` in the range's unit, or None for an UNKNOWN coordinate — the run puts None into the
    point's layer, so the point reads UNKNOWN and never the DESIGN_WIDE value (B.5; CLAUDE.md). The stored path is
    resolved to its bindable and the value keyed by the bindable's current path, as ``binding_values`` keys entered values
    (an alias, or a net merged after generation, still reaches the methods and rules: PR-S3ENV-001). Two coordinates
    of one point that land on the same binding are a finding and the point reads UNKNOWN there — the last value never
    silently wins (PR-S3ENV-010).
    *unresolved*: (definition key, context key) of a coordinate whose stored path names no element any more: the run
    reads that definition as UNKNOWN at that point wherever it is read (PR-S3ENV-012), and *findings* says so.
    Empty for a revision without generated points. Call as ``peep_wp3``."""
    from peep.design_model.element_port import canonical_path
    out: dict[tuple[str, str, str], Any] = {}
    seen: dict[tuple[str, str, str], list[str]] = {}
    findings: list[str] = []
    unresolved: list[tuple[str, str]] = []
    now: dict[str, str | None] = {}
    for ckey, gen in c.execute("SELECT key, generation FROM wp3.operating_context WHERE design_revision_id = %s "
                               "AND generation IS NOT NULL ORDER BY key", (revision,)).fetchall():
        for var, co in sorted(gen["coordinates"].items()):
            b = co.get("binds")
            if not b:
                continue
            if b["path"] not in now:
                with as_module(c, "peep_wp4a"):
                    now[b["path"]] = canonical_path(c, revision, b["path"])
            path = now[b["path"]]
            if path is None:
                findings.append(f"GENERATED_BINDING_UNRESOLVED: {b['definition']}@{b['path']} of {ckey} (variable {var}) "
                                f"names no element of the revision; every element's value of {b['definition']} at "
                                f"{ckey} is read as UNKNOWN (regenerate the envelope; send a corrected specification "
                                "if its binding path no longer exists)")      # PR-S3ENV-018, -019
                unresolved.append((b["definition"], ckey))
                continue
            k = (path, b["definition"], ckey)
            seen.setdefault(k, []).append(var)
            out[k] = None if co["value"] is None else {"qty": {"value": float(co["value"]), "unit": co["unit"] or ""}}
    for k, variables in sorted(seen.items()):
        if len(variables) > 1:
            findings.append(f"GENERATED_BINDING_DUPLICATE: {k[1]}@{k[0]} at {k[2]} is set by {', '.join(variables)}; "
                            "read as UNKNOWN there")
            out[k] = None
    return sorted(((p, d, ck, v) for (p, d, ck), v in out.items()), key=lambda r: (r[0], r[1], r[2])), findings, \
        sorted(set(unresolved))


def generation_findings(c, revision: UUID) -> list[str]:
    """Regenerate every envelope's points from its stored specification and compare them with the stored generated
    contexts (S3-ENV, DR-071 item 6: "replay reproduces them"): keys, variables and generation records must be equal;
    a generated context without a specification, or a stored version that is not the hash of the stored specification,
    is a finding too. Empty when everything reproduces (and for a revision without generated points). Call as
    ``peep_wp3``."""
    from peep.parameters import envelope_generators as G
    out: list[str] = []
    stored: dict[str, dict[str, tuple]] = {}
    for env, k, v, g in c.execute(
            "SELECT e.key, o.key, o.variables, o.generation FROM wp3.operating_context o JOIN wp3.operating_envelope e "
            "ON e.id = o.envelope_id WHERE o.design_revision_id = %s AND o.generation IS NOT NULL", (revision,)).fetchall():
        stored.setdefault(env, {})[k] = (v, g)
    for env, gen in c.execute("SELECT key, generation FROM wp3.operating_envelope WHERE design_revision_id = %s "
                              "ORDER BY key", (revision,)).fetchall():
        have = stored.pop(env, {})
        if gen is None:
            out += [f"generated operating point {k} has no generation specification on envelope {env}" for k in sorted(have)]
            continue
        try:
            # PR-S3ENV-008: the stored version must be the hash of the specification AS STORED; the points are
            # regenerated from it without requiring that today's normal form equals the stored one (E-10)
            if G.version(gen["spec"]) != gen["version"]:
                out.append(f"envelope {env}: the stored generation version is not the hash of its specification")
            spec = G.normalise(gen["spec"])
            pts = {p.key: G.record(env, gen["version"], spec, p) for p in G.points(env, spec)}
        except (PortError, KeyError, TypeError, ValueError) as e:   # a stored specification that no longer generates
            out.append(f"envelope {env}: the stored generation specification does not regenerate ({e})")
            continue
        # another generator software version is not a finding by itself: the points must reproduce (DR-062 item 2)
        for k in sorted(set(pts) - set(have)):
            out.append(f"envelope {env}: the specification gives {k}, which is not stored")
        for k in sorted(set(have) - set(pts)):
            out.append(f"envelope {env}: stored point {k} is not given by the specification")
        for k in sorted(set(pts) & set(have)):
            if (have[k][0], {x: y for x, y in have[k][1].items() if x != "generator_version"}) != \
                    (pts[k][0], {x: y for x, y in pts[k][1].items() if x != "generator_version"}):
                out.append(f"envelope {env}: stored point {k} differs from its regeneration")
    return out


def lock_stages(c, revision: UUID) -> list[tuple[str, str, str, str]]:
    """(element path, definition key, context key, lock stage) of every parameter value that carries a lock stage
    other than NONE, for WP5's lock check on allocations (PR-S2ST-015). Call as ``peep_wp3``."""
    with as_module(c, "peep_wp4a"):
        paths = element_paths(c, revision)
    return sorted((paths[bid], key, ckey, ls) for bid, key, ckey, ls in c.execute(
        "SELECT p.bindable_id, d.key, o.key, p.lock_stage FROM wp3.parameter_instance p "
        "JOIN wp3.parameter_definition_version d ON d.id = p.definition_version_id "
        "JOIN wp3.operating_context o ON o.id = p.context_id "
        "WHERE p.design_revision_id = %s AND p.lock_stage <> 'NONE'", (revision,)).fetchall())


# ---------------------------------------------------------------------- S3-COMP: read-through definitions (DR-066)
def read_through_definitions(c, object_type: str, pinned: set[UUID] | None = None) -> list[dict[str, Any]]:
    """Parameter definitions that declare ``read_through`` (NEW, S3-COMP) and apply to design objects of type
    ``object_type``: one per key, {"key", "package_version_id", "unit", "read_through"}. ``pinned``: only definitions of
    these package versions (a run reads what lockfile section A pins); None: the tenant's own version before a SYSTEM
    one, then the highest version (the assignment service uses it for keys no pinned package defines, and pins it).
    Call as ``peep_wp3``."""
    rows = c.execute(
        "SELECT d.key, d.package_version_id, d.unit, d.content->'read_through', p.version, d.tenant_id IS NULL "
        "FROM wp3.parameter_definition_version d JOIN wp2.package_version p ON p.id = d.package_version_id "
        "WHERE d.bindable_kind = 'DESIGN_OBJECT' AND d.content ? 'read_through' AND d.applies_to ? %s",
        (object_type,)).fetchall()
    best: dict[str, tuple] = {}
    for key, pv, unit, rt, ver, system in rows:
        if pinned is not None and pv not in pinned:
            continue
        rank = (system, [-int(x) for x in ver.split(".")])         # own tenant first, then highest
        if key not in best or rank < best[key][0]:
            best[key] = (rank, {"key": key, "package_version_id": pv, "unit": unit or "", "read_through": rt})
    return [best[k][1] for k in sorted(best)]
