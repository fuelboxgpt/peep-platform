"""WP5 run planner: the method graph of a revision and its execution order (Part D D.11.2; task S3-PLAN, DR-065).

The nodes are the resolved analyses of the plan (lockfile section C): one method applied at one stage. An input whose
binding (``definition@element path``) is an output of another resolved method is an edge producer → consumer; an input
nobody produces is a leaf (an entered value, a requirement, or UNKNOWN). The strongly connected components are found
with Tarjan's algorithm (O(V + E)) and the condensed graph is sorted topologically; where several steps are ready the
one with the smallest binding key (code-point order) goes first, so the order is a function of the plan alone.

A component with more than one member, or a method that reads its own output, is a cycle. D.11.2 turns a cycle into a
solver group when every member declares the coupling (``declared_group``, S3-THERM); any other cycle is reported as
``Plan.cycles`` (the run refuses it with DEPENDENCY_CYCLE and writes nothing). Two resolved methods that produce the same binding are reported as ``Plan.conflicts``.

This module is pure: it reads manifests, not the database, and runs no kernel. Extension points:

* S3-THERM (built, DR-069): ``declared_group`` (a cycle whose members all declare one coupling and one of which
  defines the solver policy) and ``Step.kind`` "SOLVER_GROUP", run by ``peep.analysis.solver_groups``;
* S3-IMP: ``Node.inputs`` / ``Node.outputs`` and ``Plan.edges`` are the dependency graph the impact engine needs;
* S3-COMP / S3-ENV: nodes are built by ``nodes_of`` from (binding key, stage, method, manifest) rows only, so further
  input sources (component read-through) and generated contexts do not change the graph.
"""

from __future__ import annotations

import heapq
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

#: Format of the plan document a run stores and hashes. 1: S2 (methods in binding-key order, no order record);
#: 2: S3-PLAN (methods in execution order with their dependencies). A stored run is replayed in its own format.
PLAN_VERSION = 2


def resolve_bind(stage: str, bind: str) -> str:
    """Element path a bind (``self``, ``self:PORT``, ``self/CHILD``) reaches from the object at ``stage``; any other
    bind is already an element path."""
    if bind == "self":
        return stage
    if bind.startswith("self/"):                                   # a child position (D.3.2; S3-COMP)
        return f"{stage}/{bind[5:]}"
    if bind.startswith("self:"):
        return f"{stage}:{bind[5:]}"
    return bind              # an element path as compiled into a topology rule instance (S3-COMP, P-16)


def method_bind(bind: str) -> str:
    """Method manifests write ``port:X`` and ``child:X``; rule expressions and allocations write ``self:X`` and
    ``self/X`` (OI-065, S2R-N-05; D.3.2 ``child:slot``, S3-COMP)."""
    if bind.startswith("port:"):
        return "self:" + bind[5:]
    if bind.startswith("child:"):
        return "self/" + bind[6:]
    return bind


def binding(stage: str, io: dict[str, Any]) -> str:
    """Binding key ``definition@element path`` of one manifest input or output at ``stage``; for a component-curve
    input (S3-LOSS, DR-068) ``curve:<curve key>:<designator>@<element path>`` — never an edge: no method produces a
    curve."""
    where = resolve_bind(stage, method_bind(io.get("bind", "self")))
    if io.get("source") == "component_curve":
        return f"curve:{io['curve']}:{io.get('designator', 'TYP')}@{where}"
    return f"{io['definition']}@{where}"


@dataclass(frozen=True)
class Node:
    binding_key: str                     # "<stage path>::<analysis key>"
    stage: str
    method: str                          # key@version
    manifest: dict[str, Any] = field(compare=False, hash=False)
    inputs: tuple[str, ...] = ()         # binding keys read, in manifest order
    outputs: tuple[str, ...] = ()        # binding keys written, in manifest order


@dataclass(frozen=True)
class Step:
    kind: str                            # "METHOD"; "CYCLE" (undeclared, never run); "SOLVER_GROUP" comes with S3-THERM
    members: tuple[Node, ...]
    depends_on: tuple[str, ...]          # binding keys of the producers this step reads, sorted
    group_id: str | None = None


@dataclass(frozen=True)
class Plan:
    steps: tuple[Step, ...]
    cycles: tuple[tuple[str, ...], ...]                      # undeclared cycles: member binding keys, sorted
    conflicts: tuple[tuple[str, tuple[str, ...]], ...]       # (binding, the binding keys that all produce it)
    edges: tuple[tuple[str, str, str], ...]                  # (producer binding key, consumer binding key, binding)
    producers: dict[str, str] = field(default_factory=dict)  # binding -> producer binding key

    @property
    def order(self) -> list[Node]:
        return [n for s in self.steps for n in s.members]


def nodes_of(resolutions: Iterable[Sequence[Any]]) -> list[Node]:
    """Nodes from (binding key, stage path, key@version, manifest) rows."""
    return [Node(b, sp, m, man, tuple(binding(sp, i) for i in man.get("inputs", []) if i.get("definition")),
                 tuple(binding(sp, o) for o in man.get("outputs", []) if o.get("definition")))
            for b, sp, m, man in resolutions]


def couplings(manifest: dict[str, Any]) -> set[str]:
    """The solver groups a method declares (D.3.1 ``coupling: SG-ET`` on an input or output; S3-THERM, DR-069)."""
    return {io["coupling"] for side in ("inputs", "outputs") for io in manifest.get(side, []) if io.get("coupling")}


def group_owner(members: Sequence[Node], group: str) -> Node | None:
    """The one member that defines the solver policy of ``group`` (``solver_group.group``), or None."""
    owners = [n for n in members if (n.manifest.get("solver_group") or {}).get("group") == group]
    return owners[0] if len(owners) == 1 else None


def declared_group(members: Sequence[Node]) -> str | None:
    """The solver group every member of a cycle declares, or None for an undeclared cycle (D.11.2: "if not
    all(n.coupling_declared(c.group_id) …): raise DEPENDENCY_CYCLE(c)"; S3-THERM, DR-069).

    Declared means: every member declares exactly the same one coupling, and exactly one member defines that group's
    solver policy (D.3.2 "Solver requirements"). Anything else — a member without a coupling, two different groups, no
    or two policies — is an undeclared cycle."""
    declared = [couplings(n.manifest) for n in members]
    if not declared or any(len(d) != 1 for d in declared) or len(set.union(*declared)) != 1:
        return None
    (group,) = declared[0]
    owner = group_owner(members, group)
    if owner is None:
        return None
    # the policy must cover the whole cycle (PR-S3THERM-005): (b) every member's coupling sits on an edge of the cycle
    # (an input another member produces, or an output another member reads) — a coupling on an input from outside does
    # not make a member part of the group; (a) without the owner the members form no cycle, so the owner's unknowns
    # cut every cycle and the runner's convergence test on them covers the whole loop
    made = {b: n.binding_key for n in members for b in n.outputs}
    read = {b: {n.binding_key for n in members if b in n.inputs} for n in members for b in n.inputs}
    for n in members:
        on_edge = False
        for side in ("inputs", "outputs"):
            for io in n.manifest.get(side, []):
                if io.get("coupling") != group or not io.get("definition"):
                    continue
                b = binding(n.stage, io)
                if side == "inputs" and made.get(b, n.binding_key) != n.binding_key:
                    on_edge = True
                if side == "outputs" and read.get(b, set()) - {n.binding_key}:
                    on_edge = True
        if not on_edge:
            return None
    # (a) the owner's unknowns cut every cycle (PR-S3THERM-010): the member graph WITHOUT the edges that carry the
    # owner's unknown bindings is acyclic. (Removing the owner node instead accepted a loop through an owner output
    # that is not an unknown, which the runner can never feed: it ended UNKNOWN_INPUT instead of DEPENDENCY_CYCLE.)
    pol = owner.manifest.get("solver_group") or {}
    outs = {o["name"]: o for o in owner.manifest.get("outputs", []) if o.get("definition")}
    cut = {binding(owner.stage, outs[u]) for u in pol.get("unknowns", []) if u in outs}
    keys = sorted(n.binding_key for n in members)
    succ: dict[str, list[str]] = {k: [] for k in keys}
    for n in members:
        for b in n.inputs:
            p = made.get(b)
            if p is not None and b not in cut and n.binding_key not in succ[p]:
                succ[p].append(n.binding_key)
    if any(len(c) > 1 or c[0] in succ[c[0]] for c in _tarjan(keys, {k: sorted(v) for k, v in succ.items()})):
        return None
    return group


def _tarjan(keys: list[str], succ: dict[str, list[str]]) -> list[list[str]]:
    """Strongly connected components (iterative Tarjan), each sorted; deterministic for sorted ``keys`` and ``succ``."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on: set[str] = set()
    stack: list[str] = []
    out: list[list[str]] = []
    n = 0
    for root in keys:
        if root in index:
            continue
        work = [(root, iter(succ[root]))]
        index[root] = low[root] = n
        n += 1
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in index:
                    index[w] = low[w] = n
                    n += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(succ[w])))
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == index[v]:
                    comp = []
                    while True:
                        w = stack.pop()
                        on.discard(w)
                        comp.append(w)
                        if w == v:
                            break
                    out.append(sorted(comp))
    return out


def plan(nodes: Sequence[Node]) -> Plan:
    """Execution order of ``nodes`` (D.11.2 from the graph on): Tarjan, cycle check, topological sort."""
    by_key = {n.binding_key: n for n in nodes}
    made: dict[str, list[str]] = {}
    for n in sorted(nodes, key=lambda x: x.binding_key):
        for o in n.outputs:
            made.setdefault(o, []).append(n.binding_key)
    conflicts = tuple((b, tuple(ks)) for b, ks in sorted(made.items()) if len(ks) > 1)
    producers = {b: ks[0] for b, ks in made.items()}
    edges = sorted({(producers[i], n.binding_key, i) for n in nodes for i in n.inputs if i in producers})
    keys = sorted(by_key)
    succ: dict[str, list[str]] = {k: [] for k in keys}
    for a, b, _ in edges:
        if b not in succ[a]:
            succ[a].append(b)
    comps = _tarjan(keys, succ)
    comp_of = {k: i for i, c in enumerate(comps) for k in c}
    cycles: list[tuple[str, ...]] = []
    groups: dict[int, str] = {}
    for i, c in enumerate(comps):
        if len(c) > 1 or c[0] in succ[c[0]]:
            gid = declared_group([by_key[k] for k in c])
            if gid is None:
                cycles.append(tuple(c))
            else:
                groups[i] = gid
    # condensed graph, Kahn's algorithm; ties go to the component with the smallest member binding key
    indeg = {i: 0 for i in range(len(comps))}
    csucc: dict[int, set[int]] = {i: set() for i in range(len(comps))}
    deps: dict[int, set[str]] = {i: set() for i in range(len(comps))}
    for a, b, _ in edges:
        ca, cb = comp_of[a], comp_of[b]
        if ca != cb:
            deps[cb].add(a)
            if cb not in csucc[ca]:
                csucc[ca].add(cb)
                indeg[cb] += 1
    ready = [(comps[i][0], i) for i in indeg if indeg[i] == 0]
    heapq.heapify(ready)
    steps: list[Step] = []
    while ready:
        _, i = heapq.heappop(ready)
        members = tuple(by_key[k] for k in comps[i])
        kind = "SOLVER_GROUP" if i in groups else "CYCLE" if tuple(comps[i]) in cycles else "METHOD"
        steps.append(Step(kind, members, tuple(sorted(deps[i])), groups.get(i)))
        for j in sorted(csucc[i]):
            indeg[j] -= 1
            if indeg[j] == 0:
                heapq.heappush(ready, (comps[j][0], j))
    return Plan(tuple(steps), tuple(sorted(cycles)), conflicts, tuple(edges), producers)


def order_document(p: Plan) -> list[dict[str, Any]]:
    """The execution order as it is stored in the plan document (and so in the plan hash)."""
    out = []
    for s in p.steps:
        for n in s.members:
            row: dict[str, Any] = {"binding_key": n.binding_key, "method": n.method,
                                   "kernel_sha256": n.manifest["implementation"]["source_sha256"],
                                   "depends_on": sorted({a for a, b, _ in p.edges if b == n.binding_key})}
            if s.kind != "METHOD":
                row["step_kind"], row["group_id"] = s.kind, s.group_id
            out.append(row)
    return out
