"""Topology package loader (CL-11b): validate, hash and publish a package file in one transaction.

Flow (WP4A §17; S1 I-1 publish_package; R-06):
1. JSON Schema validation against ``contracts/schemas/domain/topology_package.schema.json``.
2. Semantic validation (R-07). Every problem is collected with a JSON path and reported together as
   PACKAGE_SCHEMA_INVALID.
3. Hashes (R-08): ``content_hash`` of the canonical file, plus ``structure_hash`` per topology revision over the
   structural closure reachable from its root, across required packages.
4. Publication: ``wp2.package_version`` and dependencies (module role peep_wp2, or peep_release for SYSTEM), then
   the projection into the wp4a knowledge tables (peep_wp4a, or peep_release), all in the caller's transaction.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

import psycopg

from peep.shared.canonical import sha256_hex
from peep.shared.errors import PortError

ROOT = Path(__file__).resolve().parents[3]
SCHEMAS = ROOT / "contracts" / "schemas"
PACKAGE_SCHEMA_ID = "https://peep.local/contracts/schemas/domain/topology_package.schema.json"
NON_STRUCTURAL = ("parameters", "description", "label")
_IDX = r"(?:\[(\*|[a-z]|[A-Za-z0-9_-]+)\])?"
_TERMREF = re.compile(rf"^(?:(self)|([A-Za-z][A-Za-z0-9_]{{0,63}}){_IDX})\.([A-Za-z][A-Za-z0-9_]{{0,63}}){_IDX}$")
_PORTMEMBER = re.compile(rf"^(?:([A-Za-z][A-Za-z0-9_]{{0,63}}){_IDX}\.)?([A-Za-z][A-Za-z0-9_]{{0,63}}){_IDX}$")
_BIND = re.compile(r"^self/([A-Za-z][A-Za-z0-9_]{0,63})$")


# ---------------------------------------------------------------------------------------------- validation
@cache
def _validator():
    from jsonschema import Draft202012Validator
    from referencing import Registry, Resource

    resources = []
    for f in SCHEMAS.rglob("*.schema.json"):
        doc = json.loads(f.read_text(encoding="utf-8"))
        resources.append((doc["$id"], Resource.from_contents(doc)))
    return Draft202012Validator({"$ref": PACKAGE_SCHEMA_ID}, registry=Registry().with_resources(resources))


def _path(parts) -> str:
    return "$" + "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in parts)


def schema_errors(pkg: dict[str, Any]) -> list[tuple[str, str]]:
    return [(_path(e.absolute_path), e.message) for e in _validator().iter_errors(pkg)]


@dataclass
class Index:
    """What a package can reference: its own definitions plus those of its direct requirements."""

    types: dict[str, dict] = field(default_factory=dict)          # key -> type content
    type_origin: dict[str, str] = field(default_factory=dict)     # key -> "package@version"
    port_types: dict[str, dict] = field(default_factory=dict)
    port_type_origin: dict[str, str] = field(default_factory=dict)
    domains: dict[str, dict] = field(default_factory=dict)
    domain_origin: dict[str, str] = field(default_factory=dict)

    def add(self, pkg: dict[str, Any]) -> None:
        origin = f"{pkg['package']}@{pkg['version']}"
        for t in pkg.get("object_types", []):
            self.types[t["key"]], self.type_origin[t["key"]] = t, origin
        for p in pkg.get("port_types", []):
            self.port_types[p["key"]], self.port_type_origin[p["key"]] = p, origin
        for d in pkg.get("index_domains", []):
            self.domains[d["key"]], self.domain_origin[d["key"]] = d, origin


def semantic_errors(pkg: dict[str, Any], required: dict[str, dict]) -> list[tuple[str, str]]:
    """R-07. ``required`` maps 'package_id@version' -> content of every package named in ``requires``."""
    errs: list[tuple[str, str]] = []

    def err(path, msg):
        errs.append((path, msg))

    for i, r in enumerate(pkg.get("requires", [])):
        if f"{r['package_id']}@{r['version']}" not in required:
            err(f"$.requires[{i}]", f"required package {r['package_id']}@{r['version']} is not published or not visible")
    idx = Index()
    for content in required.values():
        idx.add(content)
    own = Index()
    own.add(pkg)

    def dupes(items, key, path):
        seen = set()
        for i, it in enumerate(items):
            k = it[key] if isinstance(key, str) else key(it)
            if k in seen:
                err(f"{path}[{i}]", f"duplicate {k}")
            seen.add(k)

    dupes(pkg.get("object_types", []), "key", "$.object_types")
    dupes(pkg.get("port_types", []), "key", "$.port_types")
    dupes(pkg.get("index_domains", []), "key", "$.index_domains")
    dupes(pkg.get("topologies", []), lambda t: (t["key"], t["variant"], t["revision"]), "$.topologies")
    for k in own.types:
        if k in idx.types:
            err("$.object_types", f"type {k} is already defined by required package {idx.type_origin[k]}")
    idx.add(pkg)

    # port types and conformance (R-09)
    for i, pt in enumerate(pkg.get("port_types", [])):
        p = f"$.port_types[{i}]"
        dupes(pt["members"], "role", p + ".members")
        roles = {m["role"] for m in pt["members"]}
        for target in pt.get("conforms_to", []):
            if target not in idx.port_types:
                err(p + ".conforms_to", f"unknown port type {target}")
            elif not {m["role"] for m in idx.port_types[target]["members"]} <= roles:
                err(p + ".conforms_to", f"{pt['key']} lacks member roles of {target}")

    def domain_ok(name, path):
        if name is not None and name not in idx.domains:
            err(path, f"unknown index domain {name}")

    def check_type(ti, t):
            tp = f"$.object_types[{ti}]"
            terms = {x["name"]: x for x in t["terminals"]}
            slots = {s["name"]: s for s in t.get("slots", [])}
            dupes(t["terminals"], "name", tp + ".terminals")
            dupes(t.get("slots", []), "name", tp + ".slots")
            dupes(t.get("slots", []), "ordinal", tp + ".slots")
            dupes(t.get("ports", []), "name", tp + ".ports")
            dupes(t.get("nets", []), "name", tp + ".nets")
            dupes(t.get("switching_states", []), "key", tp + ".switching_states")
            dupes(t.get("transitions", []), lambda x: (x["from"], x["to"]), tp + ".transitions")
            for xi, x in enumerate(t["terminals"]):
                xp = f"{tp}.terminals[{xi}]"
                domain_ok(x.get("index"), xp + ".index")
                for ref in ("reference", "internal_tie"):
                    if ref in x and x[ref] not in terms:
                        err(f"{xp}.{ref}", f"terminal {x[ref]} is not defined on {t['key']}")
                if x.get("boundary") and t["kind"] != "COMPOSITE":
                    err(xp + ".boundary", "boundary terminals exist only on composite types")
            for si, s in enumerate(t.get("slots", [])):
                sp = f"{tp}.slots[{si}]"
                if s["type"] not in idx.types:
                    err(sp + ".type", f"unknown object type {s['type']}")
                domain_ok(s.get("index"), sp + ".index")
                lo, hi = s.get("min", 1), s.get("max", 1)
                if hi < lo:
                    err(sp, "max is smaller than min")
                if lo < hi and "applicability" not in s:
                    err(sp, "an optional slot (min < max) needs an applicability rule; structure is never guessed")
                if "applicability" in s:
                    _check_binds(s["applicability"], slots, sp + ".applicability", err)

            def term_of(slot_name, term_name, idx_expr, path, own_index=None, allow_star=True):
                """Check 'slot[idx].TERM[idx]' or 'self.TERM[idx]' parts."""
                if slot_name is None:
                    target = terms
                else:
                    if slot_name not in slots:
                        err(path, f"slot {slot_name} is not defined on {t['key']}")
                        return
                    child = idx.types.get(slots[slot_name]["type"])
                    if child is None:
                        return
                    target = {x["name"]: x for x in child["terminals"]}
                if term_name not in target:
                    err(path, f"terminal {term_name} is not defined on {slot_name or t['key']}")
                    return
                indexed = target[term_name].get("index")
                if indexed and idx_expr is None:
                    err(path, f"terminal {term_name} is indexed by {indexed}; give an index")
                if not indexed and idx_expr is not None:
                    err(path, f"terminal {term_name} is not indexed")
                if indexed and idx_expr is not None:
                    _check_index(idx_expr, indexed, own_index, path, idx, err, allow_star=False)

            def slot_index(slot_name, idx_expr, path, own_index, allow_star):
                if slot_name not in slots:
                    return
                sdom = slots[slot_name].get("index")
                if sdom and idx_expr is None:
                    err(path, f"slot {slot_name} is indexed by {sdom}; give an index")
                if not sdom and idx_expr is not None:
                    err(path, f"slot {slot_name} is not indexed")
                if sdom and idx_expr is not None:
                    _check_index(idx_expr, sdom, own_index, path, idx, err, allow_star)

            for pi, port in enumerate(t.get("ports", [])):
                pp = f"{tp}.ports[{pi}]"
                domain_ok(port.get("index"), pp + ".index")
                ptype = idx.port_types.get(port["type"])
                if ptype is None:
                    err(pp + ".type", f"unknown port type {port['type']}")
                else:
                    need = {m["role"] for m in ptype["members"] if m.get("required", True)}
                    have, allowed = set(port["members"]), {m["role"] for m in ptype["members"]}
                    if need - have:
                        err(pp + ".members", f"missing roles {sorted(need - have)} of {port['type']}")
                    if have - allowed:
                        err(pp + ".members", f"roles {sorted(have - allowed)} are not in {port['type']}")
                for role, ref in port["members"].items():
                    m = _PORTMEMBER.match(ref)
                    if not m:
                        err(f"{pp}.members.{role}", f"bad member reference {ref}")
                        continue
                    slot_name, s_idx, term_name, t_idx = m.groups()
                    if slot_name:
                        slot_index(slot_name, s_idx, f"{pp}.members.{role}", port.get("index"), allow_star=False)
                    term_of(slot_name, term_name, t_idx, f"{pp}.members.{role}", port.get("index"))
            for ni, net in enumerate(t.get("nets", [])):
                np_ = f"{tp}.nets[{ni}]"
                domain_ok(net.get("index"), np_ + ".index")
                if "applicability" in net:
                    _check_binds(net["applicability"], slots, np_ + ".applicability", err)
                for mi, ref in enumerate(net["members"]):
                    mp = f"{np_}.members[{mi}]"
                    m = _TERMREF.match(ref)
                    if not m:
                        err(mp, f"bad member reference {ref}")
                        continue
                    selfp, slot_name, s_idx, term_name, t_idx = m.groups()
                    if selfp and s_idx:
                        err(mp, "self takes no index")
                    if slot_name:
                        slot_index(slot_name, s_idx, mp, net.get("index"), allow_star=True)
                    term_of(None if selfp else slot_name, term_name, t_idx, mp, net.get("index"))
            switches = {n for n, s in slots.items() if s.get("role") == "CONTROLLED_SWITCH"}
            states = {s["key"] for s in t.get("switching_states", [])}
            for si, st in enumerate(t.get("switching_states", [])):
                for g in st["gates"]:
                    if g not in switches:
                        err(f"{tp}.switching_states[{si}].gates", f"{g} is not a CONTROLLED_SWITCH slot of {t['key']}")
            for xi, tr in enumerate(t.get("transitions", [])):
                xp = f"{tp}.transitions[{xi}]"
                for end in ("from", "to"):
                    if tr[end] not in states:
                        err(f"{xp}.{end}", f"unknown switching state {tr[end]}")
                for step in tr["sequence"]:
                    verb, arg = step.split(":", 1)
                    if verb in ("on", "off") and arg not in switches:
                        err(xp + ".sequence", f"{arg} is not a CONTROLLED_SWITCH slot")
            for ii, il in enumerate(t.get("interlocks", [])):
                _check_binds(il, slots, f"{tp}.interlocks[{ii}]", err)

    for ti, t in enumerate(pkg.get("object_types", [])):
        check_type(ti, t)

    # slot graph must be acyclic over the closure
    def visit(key, stack):
        if key in stack:
            err("$.object_types", f"slot cycle: {' -> '.join([*stack, key])}")
            return
        for s in idx.types.get(key, {}).get("slots", []):
            visit(s["type"], [*stack, key])

    for t in pkg.get("object_types", []):
        visit(t["key"], [])

    for ti, top in enumerate(pkg.get("topologies", [])):
        tp = f"$.topologies[{ti}]"
        root = idx.types.get(top["root"])
        if root is None:
            err(tp + ".root", f"unknown root type {top['root']}")
            continue
        if root["kind"] != "COMPOSITE":
            err(tp + ".root", "the root of a topology must be a composite type")
        ports = {p["name"] for p in root.get("ports", [])}
        for mi, mode in enumerate(top.get("operating_modes", [])):
            for p in mode.get("flow", {}):
                if p not in ports:
                    err(f"{tp}.operating_modes[{mi}].flow", f"{p} is not a port of {top['root']}")
    return errs


def _check_index(expr, domain, own_index, path, idx, err, allow_star):
    if expr == "*":
        if not allow_star:
            err(path, "'*' is allowed only in net members")
    elif re.fullmatch(r"[a-z]", expr):
        if own_index != domain:
            err(path, f"index variable '{expr}' needs the enclosing port or net to be indexed by {domain}")
    else:
        values = idx.domains.get(domain, {}).get("default")
        if values is not None and expr not in values:
            err(path, f"{expr} is not a value of {domain} {values}")


def _check_binds(ast, slots, path, err):
    """Applicability and interlock ASTs may bind only to 'self' or 'self/<slot>' of the same type."""
    if isinstance(ast, dict):
        if "param" in ast and isinstance(ast.get("bind"), str) and ast["bind"] != "self":
            m = _BIND.match(ast["bind"])
            if not m or m.group(1) not in slots:
                err(path, f"bind {ast['bind']} is not 'self' or 'self/<slot of this type>'")
        for v in ast.values():
            _check_binds(v, slots, path, err)
    elif isinstance(ast, list):
        for v in ast:
            _check_binds(v, slots, path, err)


# ---------------------------------------------------------------------------------------------- hashing (R-08)
def _structural(t: dict) -> dict:
    return {k: v for k, v in t.items() if k not in NON_STRUCTURAL}


def topology_closure(top: dict, idx: Index) -> tuple[list[str], set[str], set[str]]:
    """Type keys reachable from the root, and the port types and index domains they use."""
    seen: list[str] = []
    port_types: set[str] = set()
    domains: set[str] = set()

    def walk(key):
        if key in seen:
            return
        seen.append(key)
        t = idx.types[key]
        for x in t["terminals"]:
            if x.get("index"):
                domains.add(x["index"])
        for p in t.get("ports", []):
            port_types.add(p["type"])
            if p.get("index"):
                domains.add(p["index"])
            # conformance targets are part of the type's meaning
        for n in t.get("nets", []):
            if n.get("index"):
                domains.add(n["index"])
        for s in t.get("slots", []):
            if s.get("index"):
                domains.add(s["index"])
            walk(s["type"])

    walk(top["root"])
    for pt in list(port_types):
        port_types |= set(idx.port_types[pt].get("conforms_to", []))
    return seen, port_types, domains


def topology_hashes(top: dict, idx: Index) -> tuple[str, str]:
    types, port_types, domains = topology_closure(top, idx)
    identity = {k: top[k] for k in ("key", "conversion_function", "family", "level_count", "isolation",
                                    "power_flow_capability", "variant", "root") if k in top}
    behaviour = {k: top.get(k, []) for k in ("operating_modes", "constraints", "method_bindings")}
    structure = {
        "topology": {**identity, **behaviour},
        "object_types": sorted(({"origin": idx.type_origin[k], **_structural(idx.types[k])} for k in types),
                               key=lambda x: x["key"]),
        "port_types": sorted((idx.port_types[k] for k in port_types), key=lambda x: x["key"]),
        "index_domains": sorted((idx.domains[k] for k in domains), key=lambda x: x["key"]),
    }
    content = {
        **structure,
        "topology": {**structure["topology"], "revision": top["revision"], "change_class": top["change_class"],
                     "label": top.get("label")},
        "object_types": sorted(({"origin": idx.type_origin[k], **idx.types[k]} for k in types), key=lambda x: x["key"]),
    }
    return sha256_hex(structure), sha256_hex(content)


def package_hashes(pkg: dict, required: dict[str, dict]) -> tuple[str, str | None, dict[tuple[str, str], tuple[str, str]]]:
    """(content_hash, structure_hash or None for vocabularies, {(topology key, variant): (structure, content)})."""
    idx = Index()
    for content in required.values():
        idx.add(content)
    idx.add(pkg)
    tops = {(t["key"], t["variant"]): topology_hashes(t, idx) for t in pkg.get("topologies", [])}
    structure = None
    if pkg["package_type"] == "TOPOLOGY":
        structure = sha256_hex({
            "object_types": sorted((_structural(t) for t in pkg.get("object_types", [])), key=lambda x: x["key"]),
            "index_domains": sorted(pkg.get("index_domains", []), key=lambda x: x["key"]),
            "port_types": sorted(pkg.get("port_types", []), key=lambda x: x["key"]),
            "topologies": {f"{k}/{v}": h[0] for (k, v), h in sorted(tops.items())},
        })
    return sha256_hex(pkg), structure, tops


# ---------------------------------------------------------------------------------------------- publication (R-06)
@dataclass(frozen=True)
class Published:
    package_version_id: uuid.UUID
    content_hash: str
    structure_hash: str | None
    topology_revisions: dict[tuple[str, str], uuid.UUID]


def _required_contents(conn: psycopg.Connection, pkg: dict) -> tuple[dict[str, dict], dict[str, uuid.UUID]]:
    contents, ids = {}, {}
    for r in pkg.get("requires", []):
        # the tenant's own package wins over a SYSTEM package of the same id and version (N-30)
        row = conn.execute("SELECT id, content FROM wp2.package_version WHERE package_id = %s AND version = %s "
                           "ORDER BY (tenant_id IS NULL) LIMIT 1", (r["package_id"], r["version"])).fetchone()
        if row:
            key = f"{r['package_id']}@{r['version']}"
            ids[key], contents[key] = row[0], row[1]
    return contents, ids


def publish_package(conn: psycopg.Connection, pkg: dict[str, Any], *, publisher: uuid.UUID, tenant_id: uuid.UUID | None,
                    system: bool = False) -> Published:
    """Validate, hash and publish ``pkg`` inside the caller's open transaction (``unit_of_work``).

    ``system=True`` publishes a SYSTEM package and requires the session to be the release role. Otherwise the
    package is TENANT-scoped for ``tenant_id``; the session must allow switching to peep_wp2 and peep_wp4a.
    Raises PortError PACKAGE_SCHEMA_INVALID with every problem in ``details['problems']``.
    """
    problems = schema_errors(pkg)
    if problems:
        raise PortError("PACKAGE_SCHEMA_INVALID", f"{len(problems)} schema problem(s)", details={"problems": problems})
    required, required_ids = _required_contents(conn, pkg)
    problems = semantic_errors(pkg, required)
    if problems:
        raise PortError("PACKAGE_SCHEMA_INVALID", f"{len(problems)} semantic problem(s)", details={"problems": problems})
    content_hash, structure_hash, tops = package_hashes(pkg, required)

    def role(r):
        if not system:
            conn.execute(f'SET LOCAL ROLE "{r}"')

    pv = uuid.uuid4()
    role("peep_wp2")
    conn.execute(
        "INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, declared_change_class, "
        "content, content_hash, structure_hash, published_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (pv, "SYSTEM" if system else "TENANT", None if system else tenant_id, pkg["package"], pkg["version"],
         pkg["package_type"], pkg["change_class"], json.dumps(pkg), content_hash, structure_hash, publisher))
    for rid in required_ids.values():
        conn.execute("INSERT INTO wp2.package_dependency (package_version_id, resolved_package_version_id) VALUES (%s,%s)",
                     (pv, rid))
    role("peep_wp4a")
    revisions = _project(conn, pkg, pv, required_ids, tops)
    role("peep_wp2")
    return Published(pv, content_hash, structure_hash, revisions)


def _lookup(conn, table, package_ids, key_col, key):
    row = conn.execute(f"SELECT id FROM wp4a.{table} WHERE package_version_id = ANY(%s) AND {key_col} = %s",
                       (list(package_ids), key)).fetchone()
    return row[0] if row else None


def _project(conn, pkg, pv, required_ids, tops) -> dict[tuple[str, str], uuid.UUID]:
    visible = [pv, *required_ids.values()]
    ins = conn.execute

    def domain_id(key):
        return None if key is None else _lookup(conn, "index_domain", visible, "key", key)

    for d in pkg.get("index_domains", []):
        ins("INSERT INTO wp4a.index_domain (id, package_version_id, key, kind, bound_to, default_values) "
            "VALUES (%s,%s,%s,%s,%s,%s)", (uuid.uuid4(), pv, d["key"], d["kind"], d.get("bound_to"),
                                           json.dumps(d["default"]) if "default" in d else None))
    for pt in pkg.get("port_types", []):
        ins("INSERT INTO wp4a.port_type (id, package_version_id, key, members) VALUES (%s,%s,%s,%s)",
            (uuid.uuid4(), pv, pt["key"], json.dumps(pt["members"])))
    for pt in pkg.get("port_types", []):
        a = _lookup(conn, "port_type", [pv], "key", pt["key"])
        pairs = {(a, a)}
        for target in pt.get("conforms_to", []):
            b = _lookup(conn, "port_type", visible, "key", target)
            pairs |= {(a, b), (b, a)}
        for x, y in sorted(pairs, key=str):
            ins("INSERT INTO wp4a.port_type_compatibility (package_version_id, a_type_id, b_type_id) VALUES (%s,%s,%s) "
                "ON CONFLICT DO NOTHING", (pv, x, y))
    type_ids = {}
    for t in pkg.get("object_types", []):
        type_ids[t["key"]] = uuid.uuid4()
        ins("INSERT INTO wp4a.object_type (id, package_version_id, key, kind, is_switching_cell, is_isolation_barrier, "
            "content) VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (type_ids[t["key"]], pv, t["key"], t["kind"], t.get("is_switching_cell", False),
             t.get("is_isolation_barrier", False), json.dumps(t)))

    def type_id(key):
        return type_ids.get(key) or _lookup(conn, "object_type", visible, "key", key)

    def terminal_id(tid, name):
        row = conn.execute("SELECT id FROM wp4a.terminal_def WHERE object_type_id=%s AND name=%s", (tid, name)).fetchone()
        return row[0]

    for t in pkg.get("object_types", []):
        tid = type_ids[t["key"]]
        tids = {x["name"]: uuid.uuid4() for x in t["terminals"]}
        pending = list(t["terminals"])
        inserted: set[str] = set()
        while pending:                         # referenced terminals first (FKs are immediate, rows immutable)
            ready = [x for x in pending if all(x.get(r) in (None, *inserted) for r in ("reference", "internal_tie"))]
            if not ready:
                raise PortError("PACKAGE_SCHEMA_INVALID", f"terminal references of {t['key']} form a cycle",
                                details={"problems": [("$.object_types", "terminal reference cycle")]})
            for x in ready:
                ins("INSERT INTO wp4a.terminal_def (id, package_version_id, object_type_id, name, nature, domain_kind, "
                    "direction, required, is_boundary, index_domain_id, reference_terminal_id, internal_tie_to_id, "
                    "isolation_group) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (tids[x["name"]], pv, tid, x["name"], x["nature"], x.get("domain"), x.get("direction", "PASSIVE"),
                     x.get("required", True), x.get("boundary", False), domain_id(x.get("index")),
                     tids.get(x.get("reference")), tids.get(x.get("internal_tie")), x.get("isolation_group")))
                inserted.add(x["name"])
                pending.remove(x)
        slot_ids = {}
        for s in t.get("slots", []):
            slot_ids[s["name"]] = uuid.uuid4()
            ins("INSERT INTO wp4a.slot_def (id, package_version_id, parent_type_id, slot_name, child_type_id, component_role, "
                "index_domain_id, min_count, max_count, applicability, ordinal) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (slot_ids[s["name"]], pv, tid, s["name"], type_id(s["type"]), s.get("role"), domain_id(s.get("index")),
                 s.get("min", 1), s.get("max", 1), json.dumps(s["applicability"]) if "applicability" in s else None,
                 s["ordinal"]))
        slot_child = {s["name"]: type_id(s["type"]) for s in t.get("slots", [])}

        def resolve(slot_name, term_name, _tid=tid, _child=slot_child):
            owner = _tid if slot_name is None else _child[slot_name]
            return terminal_id(owner, term_name)

        for port in t.get("ports", []):
            pid = uuid.uuid4()
            ins("INSERT INTO wp4a.port_def (id, package_version_id, object_type_id, name, port_type_id, index_domain_id, "
                "power_flow) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (pid, pv, tid, port["name"], _lookup(conn, "port_type", visible, "key", port["type"]),
                 domain_id(port.get("index")), port.get("power_flow")))
            for r, ref in port["members"].items():
                slot_name, s_idx, term_name, t_idx = _PORTMEMBER.match(ref).groups()
                ins("INSERT INTO wp4a.port_def_terminal (package_version_id, port_def_id, member_role, member_slot_def_id, "
                    "member_slot_index_expr, terminal_def_id, terminal_index_expr) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    (pv, pid, r, slot_ids.get(slot_name), s_idx, resolve(slot_name, term_name), t_idx))
        for net in t.get("nets", []):
            nid = uuid.uuid4()
            ins("INSERT INTO wp4a.net_def (id, package_version_id, composite_type_id, name_pattern, index_variable, "
                "index_domain_id, domain_kind, expected_potential, applicability) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (nid, pv, tid, net["name"], "p" if net.get("index") else None, domain_id(net.get("index")),
                 net["domain"], net.get("potential"),
                 json.dumps(net["applicability"]) if "applicability" in net else None))
            for o, ref in enumerate(net["members"], start=1):
                selfp, slot_name, s_idx, term_name, t_idx = _TERMREF.match(ref).groups()
                ins("INSERT INTO wp4a.net_def_member (id, package_version_id, net_def_id, slot_def_id, slot_index_expr, "
                    "terminal_def_id, terminal_index_expr, ordinal) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                    (uuid.uuid4(), pv, nid, None if selfp else slot_ids[slot_name], s_idx,
                     resolve(None if selfp else slot_name, term_name), t_idx, o))
        for st in t.get("switching_states", []):
            ins("INSERT INTO wp4a.switching_state_def (id, package_version_id, cell_type_id, state_key, class, hazard, "
                "gate_vector, output_connection, conduction_paths) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (uuid.uuid4(), pv, tid, st["key"], st["class"], st.get("hazard"), json.dumps(st["gates"]),
                 st.get("output"), json.dumps(st.get("paths", {}))))
        for tr in t.get("transitions", []):
            ins("INSERT INTO wp4a.state_transition (id, package_version_id, cell_type_id, from_state, to_state, sequence) "
                "VALUES (%s,%s,%s,%s,%s,%s)", (uuid.uuid4(), pv, tid, tr["from"], tr["to"], json.dumps(tr["sequence"])))

    revisions = {}
    for top in pkg.get("topologies", []):
        row = conn.execute("SELECT id, conversion_function, family, level_count, isolation, power_flow_capability "
                           "FROM wp4a.topology_definition WHERE key = %s", (top["key"],)).fetchone()
        ident = (top["conversion_function"], top["family"], top.get("level_count"), top["isolation"],
                 top["power_flow_capability"])
        if row is None:
            def_id = uuid.uuid4()
            ins("INSERT INTO wp4a.topology_definition (id, package_version_id, key, conversion_function, family, level_count, "
                "isolation, power_flow_capability) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", (def_id, pv, top["key"], *ident))
        elif tuple(row[1:]) != ident:
            raise PortError("PACKAGE_SCHEMA_INVALID", f"topology {top['key']} identity differs from its published definition",
                            details={"problems": [("$.topologies", "identity attributes are immutable")]})
        else:
            def_id = row[0]
        var = conn.execute("SELECT id FROM wp4a.topology_variant WHERE definition_id=%s AND variant_key=%s",
                           (def_id, top["variant"])).fetchone()
        var_id = var[0] if var else uuid.uuid4()
        if not var:
            ins("INSERT INTO wp4a.topology_variant (id, package_version_id, definition_id, variant_key) VALUES (%s,%s,%s,%s)",
                (var_id, pv, def_id, top["variant"]))
        rev_id = uuid.uuid4()
        s_hash, c_hash = tops[(top["key"], top["variant"])]
        ins("INSERT INTO wp4a.topology_revision (id, package_version_id, variant_id, semver, root_object_type_id, state, "
            "change_class, structure_hash, content_hash, operating_modes, constraints, method_bindings) "
            "VALUES (%s,%s,%s,%s,%s,'PUBLISHED',%s,%s,%s,%s,%s,%s)",
            (rev_id, pv, var_id, top["revision"], type_id(top["root"]), top["change_class"], s_hash, c_hash,
             json.dumps(top.get("operating_modes", [])), json.dumps(top.get("constraints", [])),
             json.dumps(top.get("method_bindings", []))))
        revisions[(top["key"], top["variant"])] = rev_id
    return revisions


def load_file(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
