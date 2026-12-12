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
from collections.abc import Iterator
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
PARAMETER_SCHEMA_ID = "https://peep.local/contracts/schemas/domain/parameter_package.schema.json"   # CL-11d
METHOD_SCHEMA_ID = "https://peep.local/contracts/schemas/domain/method_package.schema.json"         # S2-METH
_SCHEMA_BY_TYPE = {"PARAMETER": PARAMETER_SCHEMA_ID, "METHOD": METHOD_SCHEMA_ID}
_PROJECTING_ROLE = {"PARAMETER": "peep_wp3", "METHOD": "peep_wp5"}     # owners of the projected tables
NON_STRUCTURAL = ("parameters", "description", "label")
_IDX = r"(?:\[(\*|[a-z]|[A-Za-z0-9_-]+)\])?"
_TERMREF = re.compile(rf"^(?:(self)|([A-Za-z][A-Za-z0-9_]{{0,63}}){_IDX})\.([A-Za-z][A-Za-z0-9_]{{0,63}}){_IDX}$")
_PORTMEMBER = re.compile(rf"^(?:([A-Za-z][A-Za-z0-9_]{{0,63}}){_IDX}\.)?([A-Za-z][A-Za-z0-9_]{{0,63}}){_IDX}$")
_BIND = re.compile(r"^self/([A-Za-z][A-Za-z0-9_]{0,63})$")
_RANGE = re.compile(r"^(\^(0|[1-9]\d*)\.(0|[1-9]\d*)(\.(0|[1-9]\d*))?|(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*))$")


# ---------------------------------------------------------------------------------------------- validation
@cache
def _validator(schema_id: str = PACKAGE_SCHEMA_ID):
    from jsonschema import Draft202012Validator
    from referencing import Registry, Resource

    resources = []
    for f in SCHEMAS.rglob("*.schema.json"):
        doc = json.loads(f.read_text(encoding="utf-8"))
        resources.append((doc["$id"], Resource.from_contents(doc)))
    return Draft202012Validator({"$ref": schema_id}, registry=Registry().with_resources(resources))


def _path(parts) -> str:
    return "$" + "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in parts)


def schema_errors(pkg: dict[str, Any]) -> list[tuple[str, str]]:
    ptype = pkg.get("package_type") if isinstance(pkg, dict) else None
    schema_id = _SCHEMA_BY_TYPE.get(ptype, PACKAGE_SCHEMA_ID)
    return [(_path(e.absolute_path), e.message) for e in _validator(schema_id).iter_errors(pkg)]


@dataclass
class Index:
    """What a package can reference: its own definitions plus those of its direct requirements."""

    types: dict[str, dict] = field(default_factory=dict)          # key -> type content
    type_origin: dict[str, str] = field(default_factory=dict)     # key -> "package@version"
    port_types: dict[str, dict] = field(default_factory=dict)
    port_type_origin: dict[str, str] = field(default_factory=dict)
    domains: dict[str, dict] = field(default_factory=dict)
    domain_origin: dict[str, str] = field(default_factory=dict)

    collisions: list[tuple[str, str, str, str]] = field(default_factory=list)   # (kind, key, first, second)

    def add(self, pkg: dict[str, Any]) -> None:
        origin = f"{pkg['package']}@{pkg['version']}"
        for kind, items, store, origins in (("object type", pkg.get("object_types", []), self.types, self.type_origin),
                                            ("port type", pkg.get("port_types", []), self.port_types, self.port_type_origin),
                                            ("index domain", pkg.get("index_domains", []), self.domains, self.domain_origin)):
            for it in items:
                if it["key"] in origins and origins[it["key"]] != origin:
                    self.collisions.append((kind, it["key"], origins[it["key"]], origin))
                    continue                      # first definition kept; the collision is an error (PR-CL-11b-006)
                store[it["key"]], origins[it["key"]] = it, origin


def semantic_errors(pkg: dict[str, Any], required: dict[str, dict]) -> list[tuple[str, str]]:
    """R-07. ``required`` maps 'package_id@version' -> content of every package named in ``requires``."""
    if pkg.get("package_type") == "PARAMETER":
        from peep.parameters.definitions import semantic_errors as parameter_errors
        return parameter_errors(pkg)
    if pkg.get("package_type") == "METHOD":                          # WP5 checks its own knowledge (S2-METH)
        from peep.analysis.methods.catalogue import semantic_errors as method_errors
        return method_errors(pkg, required)
    errs: list[tuple[str, str]] = []

    def err(path, msg):
        errs.append((path, msg))

    # method-binding candidate ranges: absent, exact x.y.z, or ^x.y[.z] (S2-METH S2M-N-04; review PR-S2METH-003)
    for ti, top in enumerate(pkg.get("topologies", [])):
        for bi, b in enumerate(top.get("method_bindings", [])):
            for ci, cand in enumerate(b.get("candidates", [])):
                spec = cand.get("version")
                if spec is not None and not _RANGE.match(spec):
                    err(f"$.topologies[{ti}].method_bindings[{bi}].candidates[{ci}].version",
                        f"{spec!r} is not a version range (x.y.z or ^x.y or ^x.y.z)")

    for i, r in enumerate(pkg.get("requires", [])):
        if f"{r['package_id']}@{r['version']}" not in required:
            err(f"$.requires[{i}]", f"required package {r['package_id']}@{r['version']} is not published or not visible")
    idx = Index()
    for content in required.values():
        idx.add(content)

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
    idx.add(pkg)
    # a key may be defined once in the visible closure (own package and its requirements) — PR-CL-11b-006
    for kind, key, first, second in idx.collisions:
        err("$", f"{kind} {key} is already defined by {first}; also defined by {second}")
    dupes(pkg.get("topologies", []), lambda t: (t["key"], t["variant"]), "$.topologies")   # one revision per variant (PR-005)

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

            def term_of(slot_name, term_name, idx_expr, path, own_index=None, allow_star=True, expect_domain=None):
                """Check 'slot[idx].TERM[idx]' or 'self.TERM[idx]' parts; ``expect_domain`` is compared when both
                sides state a domain (PR-CL-11b-009 e/f)."""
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
                stated = target[term_name].get("domain")
                if expect_domain and stated and stated != expect_domain:
                    err(path, f"terminal {term_name} has domain {stated}, expected {expect_domain}")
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
                    role_domain = next((x["domain"] for x in ptype["members"] if x["role"] == role), None) if ptype else None
                    term_of(slot_name, term_name, t_idx, f"{pp}.members.{role}", port.get("index"), expect_domain=role_domain)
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
                    term_of(None if selfp else slot_name, term_name, t_idx, mp, net.get("index"), expect_domain=net["domain"])
            switches = {n for n, s in slots.items() if s.get("role") == "CONTROLLED_SWITCH"}
            state_by_key = {s["key"]: s for s in t.get("switching_states", [])}
            seen_vectors: dict[tuple, str] = {}
            for si, st in enumerate(t.get("switching_states", [])):
                sp = f"{tp}.switching_states[{si}]"
                for g in st["gates"]:
                    if g not in switches:
                        err(sp + ".gates", f"{g} is not a CONTROLLED_SWITCH slot of {t['key']}")
                missing = switches - set(st["gates"])
                if missing:                                       # WP4A §12.1: a gate value for every controllable slot
                    err(sp + ".gates", f"no gate value for {sorted(missing)}")
                vec = tuple(sorted(st["gates"].items()))
                if vec in seen_vectors:
                    err(sp + ".gates", f"same gate vector as state {seen_vectors[vec]}")
                seen_vectors[vec] = st["key"]
            for xi, tr in enumerate(t.get("transitions", [])):
                xp = f"{tp}.transitions[{xi}]"
                ends = []
                for end in ("from", "to"):
                    if tr[end] not in state_by_key:
                        err(f"{xp}.{end}", f"unknown switching state {tr[end]}")
                    else:
                        ends.append(state_by_key[tr[end]])
                if len(ends) == 2:
                    a, b = ends
                    if b["class"] == "PROHIBITED" or a["class"] == "PROHIBITED":
                        err(xp, f"transition {tr['from']} -> {tr['to']} involves a PROHIBITED state")
                    changed = [g for g in switches if a["gates"].get(g) != b["gates"].get(g)]
                    if len(changed) > 1:                          # D-08 (APPROVED): P -> Z -> N, never P -> N directly
                        err(xp, f"transition {tr['from']} -> {tr['to']} changes {len(changed)} gates at once; "
                                "go through a TRANSITIONAL state (WP4A §12.2, D-08)")
                commands: list[str] = []
                for step in tr["sequence"]:
                    verb, arg = step.split(":", 1)
                    if verb in ("on", "off"):
                        if arg not in switches:
                            err(xp + ".sequence", f"{arg} is not a CONTROLLED_SWITCH slot")
                        commands.append(step)
                if len(ends) == 2:
                    # CX-CL-11b-D-001: the gate commands must perform exactly the declared gate-vector change
                    a, b = ends
                    required = {f"{'on' if b['gates'].get(g) == 'ON' else 'off'}:{g}"
                                for g in switches if a["gates"].get(g) != b["gates"].get(g)}
                    given = set(commands)
                    if len(commands) != len(given):
                        err(xp + ".sequence", "a gate command appears more than once")
                    for cmd in sorted(required - given):
                        err(xp + ".sequence", f"missing gate command {cmd} for {tr['from']} -> {tr['to']}")
                    for cmd in sorted(given - required):
                        err(xp + ".sequence", f"gate command {cmd} does not match the change {tr['from']} -> {tr['to']}")
            # a terminal belongs to at most one net of this type, once (WP4A §7: one net per terminal) — PR-CL-11b-009
            member_seen: dict[str, str] = {}
            for ni, net in enumerate(t.get("nets", [])):
                for mi, ref in enumerate(net["members"]):
                    if ref in member_seen:
                        err(f"{tp}.nets[{ni}].members[{mi}]", f"{ref} is already a member of net {member_seen[ref]}")
                    member_seen[ref] = net["name"]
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
        # PR-S3THERM-012: a derived input that the rule does not read would silently switch the N-09 guard off (an
        # entered value would be evaluated again): every entry must be a parameter the rule's expression reads
        for ci, con in enumerate(top.get("constraints", [])):
            reads = {p for p in _params({k: v for k, v in con.items() if k not in ("derived_inputs", "justification")})}
            for di, d in enumerate(con.get("derived_inputs") or []):
                if d not in reads:
                    err(f"{tp}.constraints[{ci}].derived_inputs[{di}]",
                        f"{d} is not a parameter that rule {con.get('key')} reads ({', '.join(sorted(reads)) or 'none'})")
    return errs


def _params(node) -> Iterator[str]:
    """Every parameter key a rule expression reads (``{"param": …}`` leaves, lambda bodies included)."""
    if isinstance(node, dict):
        if isinstance(node.get("param"), str):
            yield node["param"]
        for v in node.values():
            yield from _params(v)
    elif isinstance(node, list):
        for v in node:
            yield from _params(v)


def _check_index(expr, domain, own_index, path, idx, err, allow_star):
    if expr == "*":
        if not allow_star:
            err(path, "'*' is allowed only as a slot index in net members")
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
def _key(x) -> str:
    return json.dumps(x, sort_keys=True)


def _structural(t: dict) -> dict:
    """Structural view of an object type: no parameters, description or label; set-like lists sorted, so reordering
    the file does not look like a structural change (PR-CL-11b-010). Ordered content (transition sequences, slot
    ordinals, which are fields) keeps its order."""
    v = {k: val for k, val in t.items() if k not in NON_STRUCTURAL}
    for k, by in (("terminals", "name"), ("ports", "name"), ("slots", "name"), ("switching_states", "key")):
        if k in v:
            v[k] = sorted(v[k], key=lambda x, by=by: x[by])
    if "nets" in v:
        v["nets"] = sorted(({**n, "members": sorted(n["members"])} for n in v["nets"]), key=lambda n: n["name"])
    if "transitions" in v:
        v["transitions"] = sorted(v["transitions"], key=lambda x: (x["from"], x["to"]))
    if "interlocks" in v:
        v["interlocks"] = sorted(v["interlocks"], key=_key)
    return v


def _structural_port_type(p: dict) -> dict:
    v = {k: val for k, val in p.items() if k != "label"}
    v["members"] = sorted(v["members"], key=lambda m: m["role"])
    if "conforms_to" in v:
        v["conforms_to"] = sorted(v["conforms_to"])
    return v


def _structural_behaviour(top: dict) -> dict:
    """Modes, constraints (without justification prose) and bindings, sorted by key."""
    constraints = [{k: v for k, v in c.items() if k != "justification"} for c in top.get("constraints", [])]
    bindings = [{**b, "candidates": sorted(b["candidates"], key=_key)} for b in top.get("method_bindings", [])]
    return {"operating_modes": sorted(top.get("operating_modes", []), key=lambda m: m["key"]),
            "constraints": sorted(constraints, key=lambda c: c["key"]),
            "method_bindings": sorted(bindings, key=lambda b: b["analysis"])}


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
    port_types |= {t for pt in list(port_types) for t in conformance_closure(pt, idx)}
    return seen, port_types, domains


def conformance_closure(key: str, idx: Index) -> set[str]:
    """Port types that ``key`` conforms to, transitively (PR-CL-11b-021)."""
    out: set[str] = set()
    stack = list(idx.port_types.get(key, {}).get("conforms_to", []))
    while stack:
        k = stack.pop()
        if k not in out:
            out.add(k)
            stack.extend(idx.port_types.get(k, {}).get("conforms_to", []))
    return out


def topology_hashes(top: dict, idx: Index) -> tuple[str, str]:
    """(structure_hash, content_hash) of one topology revision (N-34, revised after PR-CL-11b-010).

    structure: identity, sorted behaviour, and the structural views of every type reachable from the root with the
    port types (and conformance targets) and index domains they use. Package names and versions are not part of the
    structure: a PATCH release of a cell package with identical structure leaves the topology structure unchanged.
    content: the same plus full types with their origin, the revision fields and all prose.
    """
    types, port_types, domains = topology_closure(top, idx)
    identity = {k: top[k] for k in ("key", "conversion_function", "family", "level_count", "isolation",
                                    "power_flow_capability", "variant", "root") if k in top}
    structure = {
        "topology": {**identity, **_structural_behaviour(top)},
        "object_types": sorted((_structural(idx.types[k]) for k in types), key=lambda x: x["key"]),
        "port_types": sorted((_structural_port_type(idx.port_types[k]) for k in port_types), key=lambda x: x["key"]),
        "index_domains": sorted((idx.domains[k] for k in domains), key=lambda x: x["key"]),
    }
    content = {
        "topology": top,
        "object_types": sorted(({"origin": idx.type_origin[k], **idx.types[k]} for k in types), key=lambda x: x["key"]),
        "port_types": sorted(({"origin": idx.port_type_origin[k], **idx.port_types[k]} for k in port_types),
                             key=lambda x: x["key"]),
        "index_domains": sorted(({"origin": idx.domain_origin[k], **idx.domains[k]} for k in domains),
                                key=lambda x: x["key"]),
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
            "port_types": sorted((_structural_port_type(p) for p in pkg.get("port_types", [])), key=lambda x: x["key"]),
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


def required_contents(conn: psycopg.Connection, pkg: dict) -> tuple[dict[str, dict], dict[str, uuid.UUID]]:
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

    The caller must be ``peep_wp2`` (TENANT package for ``tenant_id``) or, with ``system=True``, ``peep_release``.
    The loader switches to ``peep_wp4a`` for the projection and restores the caller's role before returning
    (PR-CL-11b-016). Raises PortError PACKAGE_SCHEMA_INVALID with every problem in ``details['problems']``, or
    PACKAGE_IMMUTABLE when the package or one of its topology revisions is already published.
    """
    caller = conn.execute("SELECT current_user").fetchone()[0]
    expected = "peep_release" if system else "peep_wp2"
    if caller != expected:
        raise PortError("FORBIDDEN", f"publishing a {'SYSTEM' if system else 'TENANT'} package needs role {expected}, "
                                     f"not {caller}")
    problems = schema_errors(pkg)
    if problems:
        raise PortError("PACKAGE_SCHEMA_INVALID", f"{len(problems)} schema problem(s)", details={"problems": problems})
    required, required_ids = required_contents(conn, pkg)
    problems = semantic_errors(pkg, required)
    if problems:
        raise PortError("PACKAGE_SCHEMA_INVALID", f"{len(problems)} semantic problem(s)", details={"problems": problems})
    scope_tenant = None if system else tenant_id
    if conn.execute("SELECT 1 FROM wp2.package_version WHERE package_id=%s AND version=%s AND tenant_id IS NOT DISTINCT "
                    "FROM %s", (pkg["package"], pkg["version"], scope_tenant)).fetchone():
        raise PortError("PACKAGE_IMMUTABLE", f"{pkg['package']}@{pkg['version']} is already published")
    content_hash, structure_hash, tops = package_hashes(pkg, required)
    idx = Index()
    for content in required.values():
        idx.add(content)
    idx.add(pkg)

    def role(r):
        if not system:
            conn.execute(f'SET LOCAL ROLE "{r}"')

    pv = uuid.uuid4()
    conn.execute(
        "INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, declared_change_class, "
        "content, content_hash, structure_hash, published_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (pv, "SYSTEM" if system else "TENANT", scope_tenant, pkg["package"], pkg["version"],
         pkg["package_type"], pkg["change_class"], json.dumps(pkg), content_hash, structure_hash, publisher))
    for rid in required_ids.values():
        conn.execute("INSERT INTO wp2.package_dependency (package_version_id, resolved_package_version_id) VALUES (%s,%s)",
                     (pv, rid))
    origin_ids = {**required_ids, f"{pkg['package']}@{pkg['version']}": pv}
    role(_PROJECTING_ROLE.get(pkg["package_type"], "peep_wp4a"))
    try:
        if pkg["package_type"] == "PARAMETER":                      # WP3 owns its definition tables (CL-11d)
            from peep.parameters.definitions import project as project_definitions
            project_definitions(conn, pkg, pv)
            revisions = {}
        elif pkg["package_type"] == "METHOD":                       # WP5 owns wp5.method_version (S2-METH)
            from peep.analysis.methods.catalogue import project as project_methods
            project_methods(conn, pkg, pv)
            revisions = {}
        else:
            revisions = _project(conn, pkg, pv, idx, origin_ids, tops, scope_tenant)
    except BaseException:
        # Restore the caller's role only while the transaction can still run statements. In a failed transaction a
        # SET would raise InFailedSqlTransaction and hide the real error (found by the N-39 savepoint test); the
        # rollback that must follow resets SET LOCAL anyway.
        if conn.connection.info.transaction_status != psycopg.pq.TransactionStatus.INERROR:
            role(caller)
        raise
    role(caller)
    return Published(pv, content_hash, structure_hash, revisions)


def _id_of(conn, table, package_version_id, key) -> uuid.UUID:
    """Exactly one row of ``table`` with ``key`` in the given package (PR-CL-11b-006)."""
    rows = conn.execute(f"SELECT id FROM wp4a.{table} WHERE package_version_id = %s AND key = %s",
                        (package_version_id, key)).fetchall()
    if len(rows) != 1:
        raise PortError("PACKAGE_SCHEMA_INVALID", f"{table} {key} resolved to {len(rows)} rows",
                        details={"problems": [("$", f"{table} {key} is ambiguous or missing")]})
    return rows[0][0]


def _project(conn, pkg, pv, idx: Index, origin_ids, tops, scope_tenant) -> dict[tuple[str, str], uuid.UUID]:
    ins = conn.execute

    def domain_id(key):
        return None if key is None else _id_of(conn, "index_domain", origin_ids[idx.domain_origin[key]], key)

    def port_type_id(key):
        return _id_of(conn, "port_type", origin_ids[idx.port_type_origin[key]], key)

    for d in pkg.get("index_domains", []):
        ins("INSERT INTO wp4a.index_domain (id, package_version_id, key, kind, bound_to, default_values) "
            "VALUES (%s,%s,%s,%s,%s,%s)", (uuid.uuid4(), pv, d["key"], d["kind"], d.get("bound_to"),
                                           json.dumps(d["default"]) if "default" in d else None))
    for pt in pkg.get("port_types", []):
        ins("INSERT INTO wp4a.port_type (id, package_version_id, key, members) VALUES (%s,%s,%s,%s)",
            (uuid.uuid4(), pv, pt["key"], json.dumps(pt["members"])))
    for pt in pkg.get("port_types", []):
        a = port_type_id(pt["key"])
        pairs = {(a, a)}
        for target in conformance_closure(pt["key"], idx):          # transitive (PR-CL-11b-021)
            b = port_type_id(target)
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
        return type_ids.get(key) or _id_of(conn, "object_type", origin_ids[idx.type_origin[key]], key)

    # defensive only: after pass 1 a missing row belongs to a required package (PR-S4LDR-006)
    type_keys = {v: k for k, v in type_ids.items()}

    def terminal_id(tid, name, path):
        """The stored terminal row of a port or net member. The checks have resolved ``name`` on the type's content, so
        a missing row means stored rows and stored content disagree (a tampered required package): a typed refusal
        with the member's path, never a raw error (OI-155 Q2 (a), DR-084)."""
        rows = conn.execute("SELECT id FROM wp4a.terminal_def WHERE object_type_id=%s AND name=%s", (tid, name)).fetchall()
        if len(rows) != 1:
            owner = type_keys.get(tid)
            if owner is None:                  # a type of a required package
                row = conn.execute("SELECT key FROM wp4a.object_type WHERE id=%s", (tid,)).fetchone()
                owner = row[0] if row else str(tid)
            raise PortError("PACKAGE_SCHEMA_INVALID", f"terminal {name} of {owner} resolved to {len(rows)} stored rows",
                            details={"problems": [(path, f"terminal {name} of {owner} has no stored row")]})
        return rows[0][0]

    types = pkg.get("object_types", [])
    # Pass 1 (OI-155, DR-084): the terminals of every type of the package, so that pass 2 can resolve a port or net
    # member on a type listed later in the file. Terminals inside one type: referenced terminals first.
    for t in types:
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
                    (tids[x["name"]], pv, tid, x["name"], x["nature"], x.get("domain"), x.get("direction"),
                     x.get("required", True), x.get("boundary", False), domain_id(x.get("index")),
                     tids.get(x.get("reference")), tids.get(x.get("internal_tie")), x.get("isolation_group")))
                inserted.add(x["name"])
                pending.remove(x)
    # Pass 2: per type its slots, ports with their members, nets with their members, switching states and transitions.
    for ti, t in enumerate(types):
        tp = f"$.object_types[{ti}]"
        tid = type_ids[t["key"]]
        slot_ids = {}
        for sl in t.get("slots", []):
            slot_ids[sl["name"]] = uuid.uuid4()
            ins("INSERT INTO wp4a.slot_def (id, package_version_id, parent_type_id, slot_name, child_type_id, component_role, "
                "index_domain_id, min_count, max_count, applicability, ordinal) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (slot_ids[sl["name"]], pv, tid, sl["name"], type_id(sl["type"]), sl.get("role"), domain_id(sl.get("index")),
                 sl.get("min", 1), sl.get("max", 1), json.dumps(sl["applicability"]) if "applicability" in sl else None,
                 sl["ordinal"]))
        slot_child = {sl["name"]: type_id(sl["type"]) for sl in t.get("slots", [])}

        def owner_of(slot_name, _tid=tid, _child=slot_child):
            return _tid if slot_name is None else _child[slot_name]

        for pi, port in enumerate(t.get("ports", [])):
            pid = uuid.uuid4()
            ins("INSERT INTO wp4a.port_def (id, package_version_id, object_type_id, name, port_type_id, index_domain_id, "
                "power_flow, optional) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                (pid, pv, tid, port["name"], port_type_id(port["type"]), domain_id(port.get("index")),
                 port.get("power_flow"), bool(port.get("optional", False))))
            for r, ref in port["members"].items():
                slot_name, s_idx, term_name, t_idx = _PORTMEMBER.match(ref).groups()
                owner = owner_of(slot_name)
                term = terminal_id(owner, term_name, f"{tp}.ports[{pi}].members.{r}")
                ins("INSERT INTO wp4a.port_def_terminal (package_version_id, port_def_id, owner_type_id, member_role, "
                    "member_slot_def_id, member_slot_index_expr, member_object_type_id, terminal_def_id, terminal_index_expr) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (pv, pid, tid, r, slot_ids.get(slot_name), s_idx, owner, term, t_idx))
        for ni, net in enumerate(t.get("nets", [])):
            nid = uuid.uuid4()
            pattern = f"{net['name']}[p]" if net.get("index") else net["name"]     # WP4A §16.3 name_pattern 'MID[p]'
            ins("INSERT INTO wp4a.net_def (id, package_version_id, composite_type_id, name_pattern, index_variable, "
                "index_domain_id, domain_kind, expected_potential, applicability) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (nid, pv, tid, pattern, "p" if net.get("index") else None, domain_id(net.get("index")),
                 net["domain"], net.get("potential"),
                 json.dumps(net["applicability"]) if "applicability" in net else None))
            for o, ref in enumerate(net["members"], start=1):
                selfp, slot_name, s_idx, term_name, t_idx = _TERMREF.match(ref).groups()
                sname = None if selfp else slot_name
                owner = owner_of(sname)
                term = terminal_id(owner, term_name, f"{tp}.nets[{ni}].members[{o - 1}]")
                ins("INSERT INTO wp4a.net_def_member (id, package_version_id, net_def_id, composite_type_id, slot_def_id, "
                    "slot_index_expr, member_object_type_id, terminal_def_id, terminal_index_expr, ordinal) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (uuid.uuid4(), pv, nid, tid, slot_ids.get(sname), s_idx, owner, term, t_idx, o))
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
        # definitions and variants are scope-local: a tenant never adds to a SYSTEM topology (N-41, PR-CL-11b-004)
        row = conn.execute("SELECT id, conversion_function, family, level_count, isolation, power_flow_capability "
                           "FROM wp4a.topology_definition WHERE key = %s AND tenant_id IS NOT DISTINCT FROM %s",
                           (top["key"], scope_tenant)).fetchone()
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
        elif conn.execute("SELECT 1 FROM wp4a.topology_revision WHERE variant_id=%s AND semver=%s",
                          (var_id, top["revision"])).fetchone():
            raise PortError("PACKAGE_IMMUTABLE", f"{top['key']}/{top['variant']}@{top['revision']} is already published")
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
