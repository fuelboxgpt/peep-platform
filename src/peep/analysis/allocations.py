"""WP5 requirement allocations and their constraint instances (task S2-RUN-a; FR-REQ-003, WF-02 step 7, I-11; DR-057).

An allocation ties a requirement of the design revision to the design (DR-057 item 2):

* **DIRECT** — the requirement's value is used as-is as one input of a rule of the stage's topology: the allocation names
  the rule (``constraint_key``) and the input, as the ``{param, bind}`` leaf the rule's expression uses (e.g.
  ``port.ac_3ph.v_ll_rms_required`` at ``self:AC_OUT`` of TC-05). The compiled instance is the rule's own definition,
  with that input sourced from the requirement.
* **DERIVED** — the requirement feeds an input of the method that answers an analysis of the plan; the method's output
  becomes a requirement on another quantity, which is checked: ``checked  GE|LE  output`` per operating point (e.g.
  ``port.dc_bus.v_dc_lo`` at ``self:DC_IN`` GE the minimum DC voltage the stage's DC-link method gives). The compiled
  instance is a generated rule (source kind REQUIREMENT) that is validated against the constraint-definition schema
  and type-checked before it is stored (I-11 "compiles").

Each allocation compiles to exactly one constraint instance (WF-02 step 7). The instance's inputs name their source —
``{"requirement": key}`` or ``{"method": key@version, "binding_key": …}`` — and never copy the requirement's value: the
run reads the value then, so editing a requirement's value needs no re-compilation. Whatever can go stale (the rule
or method changed, the requirement's unit or relation no longer fits, the analysis left the plan) is reported by
``allocation_findings``, which the P1 freeze check uses.

Errors: unknown stage → PATH_NOT_FOUND; unknown requirement, rule or analysis → RESOURCE_NOT_FOUND; an input that is not
part of the rule or method, a requirement whose relation gives no single value, or a method without exactly one scalar
output → ALLOCATION_TARGET_INVALID; incompatible unit dimensions → UNIT_DIMENSION_MISMATCH; a second requirement feeding
the same input of the same stage → REQUIREMENT_CONFLICT (E.12: last write never wins); an unresolved analysis →
METHOD_BINDING_UNRESOLVED; the same allocation twice → RESOURCE_EXISTS. Writes are DRAFT edits with the N-115 check;
an AI actor may not write (N-01).
"""

from __future__ import annotations

import copy
import re
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg

from peep.analysis.planner import method_bind, resolve_bind
from peep.db.session import as_module, unit_of_work
from peep.parameters import revision_port as wp3_port
from peep.parameters.definitions import range_violation, show_range
from peep.parameters.units import UnitError, convert, same_dimension
from peep.revision import lockfile as wp2_lockfile
from peep.revision import milestones as wp2_milestones
from peep.revision import requirements as wp2_req
from peep.revision import state_port as wp2
from peep.shared.actors import ActorKind
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

KINDS = ("DIRECT", "DERIVED")
_BIND = re.compile(r"^self(:[A-Z][A-Z0-9_]*)?$")
_STAGE_SCOPE = {"call": "objects", "args": [], "filter": {"role": "STAGE", "within": "stage"}}
_COLS = ("id, requirement_id, allocation_kind, stage_path, constraint_key, analysis_key, input_definition, input_bind, "
         "checked_definition, checked_bind, comparator, severity")


@dataclass(frozen=True)
class AllocationSpec:
    requirement: str
    kind: str
    stage_path: str
    input_definition: str
    input_bind: str
    constraint_key: str | None = None
    analysis_key: str | None = None
    checked_definition: str | None = None
    checked_bind: str | None = None
    comparator: str | None = None
    severity: str | None = None


@dataclass(frozen=True)
class ConstraintInstanceInfo:
    id: UUID
    constraint_key: str
    definition: dict[str, Any]
    inputs: dict[str, Any]
    definition_hash: str


@dataclass(frozen=True)
class AllocationInfo:
    id: UUID
    requirement: str
    spec: AllocationSpec
    instance: ConstraintInstanceInfo
    findings: tuple[str, ...]            # blocking findings (P1 fails), then notes
    blocking: tuple[bool, ...]           # one flag per finding (PR-S2RUNA-001: no substring matching)


def locked_input(c, revision: UUID, stage_path: str, definition: str, bind: str) -> tuple[str, str] | None:
    """(lock stage, passed milestone) when an ENTERED value of ``definition`` at this input (in any context) is locked
    by a milestone recorded on the revision, else None (AIB §8.2; S1 T2-19). Call as ``peep_wp5``."""
    with as_module(c, "peep_wp2"):
        passed = wp2_milestones.passed(c, revision)
    if passed is None:
        return None
    path = resolve_bind(stage_path, bind)
    with as_module(c, "peep_wp3"):
        stages = [ls for p, k, _, ls in wp3_port.lock_stages(c, revision) if p == path and k == definition]
    hit = sorted((ls for ls in stages if wp2_milestones.locked(ls, passed)), key=wp2_milestones.ORDER.index)
    return (hit[0], passed) if hit else None


def _refuse_locked_input(c, revision: UUID, stage_path: str, definition: str, bind: str, what: str) -> None:
    """PR-S2ST-015 (PROPOSED, S2ST-N-10): a requirement allocated to an input replaces the value entered there
    (DR-057 item 2). Once a milestone locks that entered value, nothing may change what the calculation reads in its
    place: LOCK_STAGE_PASSED, as for the value itself (AIB §8.2 "can change only through a change request")."""
    hit = locked_input(c, revision, stage_path, definition, bind)
    if hit:
        raise PortError("LOCK_STAGE_PASSED",
                        f"{definition} at {resolve_bind(stage_path, bind)} is locked at {hit[0]} and the milestone "
                        f"{hit[1]} is recorded on this revision; {what} would change the value the calculation uses, "
                        "which needs a change request",
                        details={"definition": definition, "lock_stage": hit[0], "milestone": hit[1]})


def _leaves(node: Any) -> Iterator[tuple[str, str]]:
    """Every ``{param, bind}`` leaf with a fixed bind in an expression tree (lambda bodies included)."""
    if isinstance(node, dict):
        if "param" in node and isinstance(node.get("bind"), str):
            yield node["param"], node["bind"]
        for v in node.values():
            yield from _leaves(v)
    elif isinstance(node, list):
        for v in node:
            yield from _leaves(v)


def _generated_key(req_key: str, analysis: str) -> str:
    return "req." + re.sub(r"[^a-z0-9_.]", "_", req_key[4:].lower()) + "." + analysis.lower()


class AllocationServiceImpl:
    """WP5's allocation service. Role ``peep_wp5``; requirements and lockfile through WP2's ports, topology rules,
    parameter definitions and methods through the knowledge grants."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp5", self.tenant)

    # ------------------------------------------------------------------ reads
    def list(self, ctx: CallContext, revision: UUID) -> list[AllocationInfo]:
        ctx.with_budget(10).check("list_allocations")
        with self._uow() as c:
            with as_module(c, "peep_wp2"):
                if wp2.revision_state(c, revision) is None:
                    raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            return _infos(c, revision)

    # ------------------------------------------------------------------ writes
    def create(self, ctx: CallContext, revision: UUID, spec: AllocationSpec) -> AllocationInfo:
        ctx.with_budget(20).check("create_allocation")
        self._human(ctx)
        _shape(spec)
        with self._uow() as c:
            self._editable(c, revision, ctx)
            with as_module(c, "peep_wp2"):
                req = wp2_req.requirement_by_key(c, revision, spec.requirement)
            if req is None:
                raise PortError("RESOURCE_NOT_FOUND", f"requirement {spec.requirement} not found in this revision")
            _refuse_locked_input(c, revision, spec.stage_path, spec.input_definition, spec.input_bind,
                                 f"allocating requirement {spec.requirement} to it")
            # the definitions this allocation reads, in the version a draft is to use (PR-S2ST-013 option a)
            adopt_definitions(c, self.tenant, revision, (spec.input_definition, spec.checked_definition))
            key, definition, inputs = compile_allocation(c, revision, spec, req)
            self._conflict(c, revision, spec, req.id)          # DIRECT or DERIVED: one source per input
            dup = c.execute(
                "SELECT 1 FROM req.requirement_allocation WHERE design_revision_id = %s AND stage_path = %s AND "
                "input_definition = %s AND input_bind = %s AND constraint_key IS NOT DISTINCT FROM %s AND "
                "analysis_key IS NOT DISTINCT FROM %s", (revision, spec.stage_path, spec.input_definition,
                                                         spec.input_bind, spec.constraint_key, spec.analysis_key)).fetchone()
            if dup:
                raise PortError("RESOURCE_EXISTS", "this input of this rule or analysis is already allocated at "
                                f"{spec.stage_path}")
            if c.execute("SELECT 1 FROM wp5.constraint_instance WHERE design_revision_id = %s AND stage_path = %s AND "
                         "constraint_key = %s", (revision, spec.stage_path, key)).fetchone():
                # one instance per rule and stage, so results are keyed unambiguously (PR-S2RUNA-006, S2R-N-12)
                raise PortError("RESOURCE_EXISTS", f"rule {key} at {spec.stage_path} already has a constraint instance "
                                "from another allocation; S2 allows one requirement-fed input per rule and stage")
            aid, iid = uuid.uuid4(), uuid.uuid4()
            self._register(c, "REQUIREMENT_ALLOCATION", aid, revision)
            c.execute("INSERT INTO req.requirement_allocation (tenant_id, id, design_revision_id, requirement_id, "
                      "allocation_kind, stage_path, constraint_key, analysis_key, input_definition, input_bind, "
                      "checked_definition, checked_bind, comparator, severity) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,"
                      "%s,%s,%s,%s)", (self.tenant, aid, revision, req.id, spec.kind, spec.stage_path,
                                       spec.constraint_key, spec.analysis_key, spec.input_definition, spec.input_bind,
                                       spec.checked_definition, spec.checked_bind, spec.comparator, spec.severity))
            self._register(c, "CONSTRAINT_INSTANCE", iid, revision)
            _insert_instance(c, self.tenant, revision, iid, aid, spec.stage_path, key, definition, inputs)
            adopt_definitions(c, self.tenant, revision)        # every parameter the new instance reads
            return next(a for a in _infos(c, revision) if a.id == aid)

    def delete(self, ctx: CallContext, revision: UUID, allocation: UUID) -> None:
        ctx.with_budget(10).check("delete_allocation")
        self._human(ctx)
        with self._uow() as c:
            self._editable(c, revision, ctx)
            row = c.execute("SELECT stage_path, input_definition, input_bind FROM req.requirement_allocation "
                            "WHERE id = %s AND design_revision_id = %s", (allocation, revision)).fetchone()
            if row:                                            # PR-S2ST-015: the locked value would count again
                _refuse_locked_input(c, revision, *row, "removing the requirement allocated to it")
            if not c.execute("DELETE FROM req.requirement_allocation WHERE id = %s AND design_revision_id = %s "
                             "RETURNING id", (allocation, revision)).fetchone():
                raise PortError("RESOURCE_NOT_FOUND", f"allocation {allocation} not found in this revision")

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _human(ctx: CallContext) -> None:
        if ctx.actor.kind == ActorKind.AI:                       # N-01
            raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot change allocations; it may only propose")

    @staticmethod
    def _editable(c, revision: UUID, ctx: CallContext) -> None:
        with as_module(c, "peep_wp2"):                          # WP2 owns the revision state (PR-S1-104)
            wp2.require_draft(c, revision)
            wp2.require_author(c, revision, ctx.actor.id, "changing an allocation")              # A-30, A-38
            wp2.claim_edit(c, revision, ctx.expected_version)   # N-115 edit check

    def _register(self, c, kind: str, rid: UUID, revision: UUID) -> None:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,%s,true,'CONTENT',%s)", (self.tenant, rid, kind, revision))

    @staticmethod
    def _conflict(c, revision: UUID, spec: AllocationSpec, requirement_id: UUID) -> None:
        """Two requirements feeding one input of one stage is REQUIREMENT_CONFLICT (E.12; last write never wins)."""
        other = c.execute(
            "SELECT requirement_id FROM req.requirement_allocation WHERE design_revision_id = %s AND stage_path = %s AND input_definition = %s AND input_bind = %s AND "
            "requirement_id <> %s LIMIT 1", (revision, spec.stage_path, spec.input_definition, spec.input_bind,
                                             requirement_id)).fetchone()
        if other:
            with as_module(c, "peep_wp2"):
                o = wp2_req.requirement_by_id(c, revision, other[0])
            raise PortError("REQUIREMENT_CONFLICT", f"{spec.input_definition} at {spec.stage_path} ({spec.input_bind}) "
                            f"is already given by {o.key if o else other[0]}; resolve which requirement applies",
                            details={"input": f"{spec.input_definition}@{spec.input_bind}",
                                     "requirements": sorted([spec.requirement, o.key if o else str(other[0])])})


def _shape(s: AllocationSpec) -> None:
    if s.kind not in KINDS:
        raise PortError("REQ_SCHEMA_INVALID", "allocation kind must be DIRECT or DERIVED (VERIFICATION comes with S4)")
    for name in ("input_bind", "checked_bind"):
        v = getattr(s, name)
        if v is not None and not _BIND.match(v):
            raise PortError("REQ_SCHEMA_INVALID", f"{name} must be 'self' or 'self:PORT' (got {v!r})")
    derived = ("analysis_key", "checked_definition", "checked_bind", "comparator", "severity")
    if s.kind == "DIRECT" and (s.constraint_key is None or any(getattr(s, f) is not None for f in derived)):
        raise PortError("REQ_SCHEMA_INVALID", "a DIRECT allocation names constraint_key and nothing of DERIVED")
    if s.kind == "DERIVED" and (s.constraint_key is not None or any(getattr(s, f) is None for f in derived)):
        raise PortError("REQ_SCHEMA_INVALID", "a DERIVED allocation names analysis_key, checked_definition, "
                        "checked_bind, comparator and severity, and no constraint_key")
    if s.comparator is not None and s.comparator not in ("GE", "LE"):
        raise PortError("REQ_SCHEMA_INVALID", "comparator must be GE or LE")
    if s.severity is not None and s.severity not in ("HARD", "SOFT"):
        raise PortError("REQ_SCHEMA_INVALID", "severity must be HARD or SOFT")


@dataclass(frozen=True)
class _Def:
    key: str
    unit: str
    bindable_kind: str
    applies_to: list[str]
    package_version_id: UUID
    value_forms: tuple[str, ...] = ()
    validity: dict[str, Any] | None = None       # declared validity range in ``unit`` (S2-ST; OI-063)
    package: str = ""                            # "package_id version" of the defining package, for messages


def _definitions(c, revision: UUID, key: str) -> tuple[_Def, _Def, set[UUID]]:
    """(the definition the revision uses, the newest visible definition, the package ids pinned in section A).

    *Uses*: a version from a package pinned in lockfile section A first (PR-S2RUNA-005); if none is pinned yet, as WP3
    picks it. *Newest*: as WP3 picks for a new value — own tenant before SYSTEM, then the highest version."""
    with as_module(c, "peep_wp2"):
        pinned = wp2_lockfile.pinned_package_ids(c, revision)
    rows = c.execute("SELECT d.unit, d.bindable_kind, d.applies_to, p.version, d.tenant_id IS NULL, p.id, d.value_forms, "
                     "d.content->'validity', p.package_id "
                     "FROM wp3.parameter_definition_version d JOIN wp2.package_version p ON p.id = d.package_version_id "
                     "WHERE d.key = %s", (key,)).fetchall()
    if not rows:
        raise PortError("DEFINITION_NOT_FOUND", f"parameter definition {key} is not visible")

    def make(r) -> _Def:
        unit, kind, applies, ver, _, pv, forms, validity, pkg = r
        return _Def(key, unit or "", kind, list(applies or []), pv, tuple(forms or ()), validity or None, f"{pkg} {ver}")

    def rank(r):
        return (r[4], [-int(x) for x in r[3].split(".")])
    return (make(min(rows, key=lambda r: (r[5] not in pinned, *rank(r)))), make(min(rows, key=rank)), pinned)


def _definition(c, revision: UUID, key: str) -> _Def:
    """The parameter definition the revision uses: a version from a package pinned in lockfile section A first
    (PR-S2RUNA-005); if none is pinned yet, as WP3 picks it (own tenant before SYSTEM, then the highest version).
    This is what a freeze and a replay read (a DRAFT or IN_REVIEW run reads ``_target``), so a frozen revision keeps
    the definitions it pinned (S1 T2-01)."""
    return _definitions(c, revision, key)[0]


def _ranged(c, revision: UUID, key: str) -> _Def:
    """The definition whose validity range a WRITE is checked against (PR-S2ST-013): the one the revision uses when it
    declares a range, otherwise the newest visible version when that one does. So a requirement allocated or edited in
    a design that still pins an older parameter package obeys the range declared since, as a value entry does (WP3
    ``_ranged``). Not used by a run: a DRAFT or IN_REVIEW run reads ``_target``, a replay ``_definition``."""
    used, newest, _ = _definitions(c, revision, key)
    return used if used.validity or not newest.validity else newest


def _target(c, revision: UUID, key: str) -> tuple[_Def, bool, bool]:
    """(the definition a DRAFT is to use for ``key``, whether its package is pinned in section A, whether it differs
    from the one in use because it brings a validity range). PR-S2ST-013 option (a): when the version in use declares
    no range and the newest visible version does, the newest is the target."""
    used, newest, pinned = _definitions(c, revision, key)
    adopt = not used.validity and bool(newest.validity) and newest.package_version_id != used.package_version_id
    target = newest if adopt else used
    return target, target.package_version_id in pinned, adopt


def _params(node: Any) -> Iterator[str]:
    """Every parameter key an expression tree names."""
    if isinstance(node, dict):
        if isinstance(node.get("param"), str):
            yield node["param"]
        for v in node.values():
            yield from _params(v)
    elif isinstance(node, list):
        for v in node:
            yield from _params(v)


def rule_definition_keys(c, revision: UUID, extra: tuple[str | None, ...] = ()) -> list[str]:
    """The parameter definitions the revision's rules and allocations read: every parameter of every constraint
    instance, and the input and checked definitions of every allocation (plus ``extra``), in code-point order."""
    keys = {k for k in extra if k}
    for (definition,) in c.execute("SELECT definition FROM wp5.constraint_instance WHERE design_revision_id = %s",
                                   (revision,)).fetchall():
        keys |= set(_params(definition))
    for idef, cdef in c.execute("SELECT input_definition, checked_definition FROM req.requirement_allocation "
                                "WHERE design_revision_id = %s", (revision,)).fetchall():
        keys |= {k for k in (idef, cdef) if k}
    return sorted(keys)


def _targets(c, revision: UUID, extra: tuple[str | None, ...] = ()) -> list[tuple[str, _Def, bool, bool]]:
    out = []
    for k in rule_definition_keys(c, revision, extra):
        try:
            out.append((k, *_target(c, revision, k)))
        except PortError:
            continue                                   # an unknown parameter is the type check's finding
    return out


def referenced_packages(c, revision: UUID) -> set[UUID]:
    """WP5's part of "the packages the revision's content references" (WP2 pins them at submit and P1 checks them at
    freeze): the package of every parameter definition the rules and allocations read, in the version a DRAFT is to
    use (``_target``). Call as ``peep_wp5``."""
    return {d.package_version_id for _, d, _, _ in _targets(c, revision)}


def adopt_definitions(c, tenant: UUID, revision: UUID, extra: tuple[str | None, ...] = ()) -> None:
    """DRAFT allocations only (PR-S2ST-013 option a, PROPOSED S2ST-N-11; a run no longer calls it, DR-064 item 13):
    pin in lockfile section A the package of every parameter definition the rules and allocations read. Where the
    version in use declares no validity range and the newest visible version does, that newest version is pinned, so
    later runs, the freeze and every replay read the same range (``_definition`` prefers the highest pinned version).
    The allocation write raises the revision's version. Call as ``peep_wp5`` inside a transaction that holds the
    revision."""
    for _, d, is_pinned, _ in _targets(c, revision, extra):
        if not is_pinned:
            with as_module(c, "peep_wp2"):
                wp2_lockfile.pin_packages(c, tenant, revision, d.package_version_id)


def _unrecorded(c, revision: UUID) -> list[tuple[str, _Def]]:
    """(key, definition) of every definition the rules and allocations read whose newer visible version declares a
    validity range the revision has not recorded in lockfile section A (``_target``: adopt and not pinned)."""
    return [(k, d) for k, d, is_pinned, adopt in _targets(c, revision) if adopt and not is_pinned]


def unrecorded_range_notes(c, revision: UUID) -> list[str]:
    """NOTE lines of a DRAFT run (S4-QC owner answer Q1 a, DR-064 item 13): one per newer permitted range the run
    checks that the design has not recorded yet. The run records nothing; submit or an allocation records the package.
    Read only. Call as ``peep_wp5``."""
    return [f"NOTE: {k}: the permitted range ({show_range(d.validity, d.unit)}) declared by {d.package} is checked here; "
            "it is recorded in the design when you submit or save an allocation" for k, d in _unrecorded(c, revision)]


def unadopted_ranges(c, revision: UUID) -> list[str]:
    """Blocking findings for a revision that can no longer record packages (IN_REVIEW): a newer visible version of a
    definition its rules read declares a validity range the revision has not recorded. It must go back to draft, where
    submit or an allocation records the package (PR-S2ST-013, -023; a run does not, DR-064 item 13)."""
    return [f"{k}: {d.package} declares a permitted range ({show_range(d.validity, d.unit)}) that this design has not "
            "recorded in its lockfile, so it cannot be frozen as it is; return the design to draft and submit it "
            "again (submitting or saving an allocation records the package)" for k, d in _unrecorded(c, revision)]


def range_finding(d: _Def, value: float, unit: str | None) -> str | None:
    """Text of a validity-range violation of ``value`` for definition ``d``, or None (PR-S2ST-003; OI-063). A unit of
    another dimension is not this check's finding (UNIT_DIMENSION_MISMATCH and the type check report it)."""
    if not d.validity:
        return None
    try:
        bad = range_violation(convert(float(value), unit, d.unit), d.validity)
    except (UnitError, TypeError, ValueError):
        return None
    if bad is None:
        return None
    return f"{d.key} = {float(value):g} {unit or ''}".rstrip() + f" is outside its declared validity range ({show_range(d.validity, d.unit)})"


def _requirement_range(d: _Def, req: wp2_req.Requirement) -> None:
    """A requirement value allocated to an input obeys the input's validity range (PR-S2ST-003)."""
    if req.unknown or req.value is None:
        return
    bad = range_finding(d, req.value, req.unit)
    if bad:
        raise PortError("PARAM_RANGE_VIOLATION", f"requirement {req.key}: {bad}",
                        details={"definition": d.key, "requirement": req.key, "value": req.value,
                                 "unit": req.unit or "", "range": f"range ({show_range(d.validity, d.unit)})",
                                 "validity": d.validity, "validity_unit": d.unit})


def stage_ports(c, tr: UUID) -> tuple[str, dict[str, str]]:
    """(root object type key, port name -> port type key) of a topology revision's stage object."""
    root, root_key = c.execute("SELECT o.id, o.key FROM wp4a.topology_revision r JOIN wp4a.object_type o "
                               "ON o.id = r.root_object_type_id WHERE r.id = %s", (tr,)).fetchone()
    return root_key, dict(c.execute("SELECT d.name, t.key FROM wp4a.port_def d JOIN wp4a.port_type t "
                                    "ON t.id = d.port_type_id WHERE d.object_type_id = %s", (root,)).fetchall())


def _check_bind(c, tr: UUID, d: _Def, bind: str) -> None:
    """The bind must reach a port of the stage's root object (or the root itself) to which the definition applies:
    bindable kind and ``applies_to`` (object type for ``self``, port type for ``self:PORT``) (PR-S2RUNA-004)."""
    root_key, ports = stage_ports(c, tr)
    if bind == "self":
        if d.bindable_kind != "DESIGN_OBJECT" or root_key not in d.applies_to:
            raise PortError("ALLOCATION_TARGET_INVALID", f"{d.key} does not apply to the stage object {root_key}",
                            details={"definition": d.key, "bind": bind})
        return
    name = bind.split(":", 1)[1]
    if name not in ports:
        raise PortError("ALLOCATION_TARGET_INVALID", f"the stage object {root_key} has no port {name}",
                        details={"ports": sorted(ports)})
    if d.bindable_kind != "PORT_INSTANCE" or ports[name] not in d.applies_to:
        raise PortError("ALLOCATION_TARGET_INVALID", f"{d.key} does not apply to port {name} ({ports[name]})",
                        details={"definition": d.key, "bind": bind})


def _dims(given: str | None, canonical: str, what: str) -> None:
    try:
        ok = same_dimension(given, canonical)
    except UnitError:
        ok = False
    if not ok:
        raise PortError("UNIT_DIMENSION_MISMATCH", f"unit {given!r} does not have the dimension of {canonical!r} "
                        f"required by {what}", details={"unit": given, "expected_dimension": canonical,
                                                        "definition": what})


def _stage_topology(c, revision: UUID, stage_path: str) -> UUID:
    with as_module(c, "peep_wp2"):
        stages = dict(wp2_lockfile.topology_pins(c, revision))
    if stage_path not in stages:
        raise PortError("PATH_NOT_FOUND", f"no instantiated stage at {stage_path}")
    return stages[stage_path]


def compile_allocation(c, revision: UUID, spec: AllocationSpec,
                       req: wp2_req.Requirement) -> tuple[str, dict[str, Any], dict[str, Any]]:
    """(constraint key, definition, inputs) of the constraint instance the allocation compiles to (I-11)."""
    if req.relation in ("RANGE", "NONE"):
        raise PortError("ALLOCATION_TARGET_INVALID", f"{req.key} is a {req.relation} requirement; an allocation feeds "
                        "one value into one input (MIN, MAX or NOMINAL)", details={"requirement": req.key})
    tr = _stage_topology(c, revision, spec.stage_path)
    d_in = _definition(c, revision, spec.input_definition)
    if req.unit is not None:                                  # known or UNKNOWN: a given unit is checked (PR-S2RUNA-002)
        _dims(req.unit, d_in.unit, spec.input_definition)
    _requirement_range(_ranged(c, revision, spec.input_definition), req)     # the newest declared range (PR-S2ST-013)
    source = {"requirement": req.key}
    if spec.kind == "DIRECT":
        (rules,), = c.execute("SELECT constraints FROM wp4a.topology_revision WHERE id = %s", (tr,)).fetchall()
        rule = next((r for r in rules if r.get("key") == spec.constraint_key), None)
        if rule is None:
            raise PortError("RESOURCE_NOT_FOUND", f"the topology of {spec.stage_path} has no rule {spec.constraint_key}")
        if rule.get("scope_kind") != "STAGE":                  # `self` means another object there (PR-S2RUNA-011)
            raise PortError("ALLOCATION_TARGET_INVALID", f"{spec.constraint_key} is scoped {rule.get('scope_kind')}; "
                            "S2 allocates DIRECT only to STAGE-scoped rules", details={"scope_kind": rule.get("scope_kind")})
        leaves = {lf for part in ("lhs", "rhs", "predicate", "applicability") for lf in _leaves(rule.get(part))}
        if (spec.input_definition, spec.input_bind) not in leaves:
            raise PortError("ALLOCATION_TARGET_INVALID", f"{spec.constraint_key} has no input {spec.input_definition} "
                            f"at {spec.input_bind}", details={"inputs": sorted(f"{p}@{b}" for p, b in leaves)})
        _check_bind(c, tr, d_in, spec.input_bind)
        definition = copy.deepcopy(rule)
        return spec.constraint_key, definition, {f"{spec.input_definition}@{spec.input_bind}": source}
    # DERIVED
    binding_key = f"{spec.stage_path}::{spec.analysis_key}"
    row = c.execute(
        "SELECT v.method_key, v.semver, v.manifest FROM wp5.analysis_request r LEFT JOIN wp5.method_resolution m "
        "ON m.analysis_request_id = r.id LEFT JOIN wp5.method_version v ON v.id = m.method_version_id "
        "WHERE r.design_revision_id = %s AND r.stage_path = %s AND r.analysis_key = %s",
        (revision, spec.stage_path, spec.analysis_key)).fetchone()
    if row is None:
        raise PortError("RESOURCE_NOT_FOUND", f"{binding_key} is not in the analysis plan; add it first")
    mk, mv, manifest = row
    if mk is None:
        raise PortError("METHOD_BINDING_UNRESOLVED", f"{binding_key} has no method resolution; resolve it first",
                        details={"binding_key": binding_key, "candidates": []})
    inputs = [i for i in manifest["inputs"]
              if i.get("definition") == spec.input_definition and method_bind(i["bind"]) == spec.input_bind]
    if not inputs:
        raise PortError("ALLOCATION_TARGET_INVALID", f"method {mk}@{mv} has no input {spec.input_definition} at "
                        f"{spec.input_bind}", details={"inputs": sorted(f"{i['definition']}@{method_bind(i['bind'])}"
                                                                       for i in manifest["inputs"]
                                                                       if i.get("definition"))})
    _check_bind(c, tr, d_in, spec.input_bind)
    outs = [o for o in manifest["outputs"] if o.get("form") == "SCALAR"]
    if len(outs) != 1 or len(manifest["outputs"]) != 1:
        raise PortError("ALLOCATION_TARGET_INVALID", f"method {mk}@{mv} has {len(manifest['outputs'])} outputs; a "
                        "DERIVED allocation needs exactly one scalar output in S2 (S2R-N-06)")
    out = outs[0]
    d_chk = _definition(c, revision, spec.checked_definition)
    checked_unit = d_chk.unit
    _dims(out.get("unit", ""), checked_unit, spec.checked_definition)
    _check_bind(c, tr, d_chk, spec.checked_bind)
    out_bind = method_bind(out["bind"])
    sign = "≥" if spec.comparator == "GE" else "≤"
    key = _generated_key(req.key, spec.analysis_key)
    definition = {
        "key": key, "version": "1.0.0", "kind": "PARAMETRIC", "scope_kind": "STAGE",
        "scope_selector": copy.deepcopy(_STAGE_SCOPE),
        "lhs": {"param": spec.checked_definition, "bind": spec.checked_bind},
        "comparator": spec.comparator,
        "rhs": {"param": out["definition"], "bind": out_bind},
        "units": checked_unit,
        "context_mode": "EACH_CONTEXT",
        "severity": spec.severity,
        "margin_definition": {"form": "ABSOLUTE", "safe_sign": "POSITIVE"},
        "justification": {"text": f"{req.key} allocated DERIVED through {mk}@{mv} ({spec.analysis_key}): "
                                  f"{spec.checked_definition} {sign} {out['definition']} in each operating context",
                          "sources": [f"requirement {req.key}", f"method {mk}@{mv}", "DR-057 item 2"]},
        "source_kind": "REQUIREMENT",
    }
    _validate_generated(definition, {spec.checked_definition: checked_unit or "1",
                                     out["definition"]: out.get("unit") or "1"})
    return key, definition, {f"{spec.input_definition}@{spec.input_bind}": source,
                             f"{out['definition']}@{out_bind}": {"method": f"{mk}@{mv}", "binding_key": binding_key}}


def _validate_generated(definition: dict[str, Any], signature: dict[str, str]) -> None:
    """Schema and type check of a generated rule before it is stored (I-11 'compiles')."""
    from peep.analysis.evaluator.typecheck import typecheck
    from peep.knowledge.loader import _validator

    errs = sorted(e.message for e in _validator(
        "https://peep.local/contracts/schemas/domain/constraint_definition.schema.json").iter_errors(definition))
    if errs:
        raise PortError("ALLOCATION_TARGET_INVALID", f"the generated rule fails the constraint schema: {errs[0]}")
    for side in ("lhs", "rhs"):
        typecheck(definition[side], signature)


def _insert_instance(c, tenant: UUID, revision: UUID, iid: UUID, aid: UUID, stage_path: str, key: str,
                     definition: dict[str, Any], inputs: dict[str, Any]) -> None:
    from psycopg.types.json import Jsonb

    c.execute("INSERT INTO wp5.constraint_instance (tenant_id, id, design_revision_id, allocation_id, stage_path, "
              "constraint_key, definition, inputs, definition_hash) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
              (tenant, iid, revision, aid, stage_path, key, Jsonb(definition), Jsonb(inputs), sha256_hex(definition)))


def _rows(c, revision: UUID) -> list[tuple]:
    return c.execute(
        f"SELECT a.{_COLS.replace(', ', ', a.')}, i.id, i.constraint_key, i.definition, i.inputs, i.definition_hash "
        "FROM req.requirement_allocation a JOIN wp5.constraint_instance i ON i.allocation_id = a.id "
        "WHERE a.design_revision_id = %s ORDER BY a.stage_path, a.id", (revision,)).fetchall()


def _infos(c, revision: UUID) -> list[AllocationInfo]:
    with as_module(c, "peep_wp2"):
        reqs = {r.id: r for r in wp2_req.list_requirements(c, revision)}
    out = []
    for r in _rows(c, revision):
        req = reqs[r[1]]
        spec = AllocationSpec(req.key, r[2], r[3], r[6], r[7], r[4], r[5], r[8], r[9], r[10], r[11])
        inst = ConstraintInstanceInfo(r[12], r[13], r[14], r[15], r[16].strip())
        fs = _findings_one(c, revision, spec, req, inst)
        out.append(AllocationInfo(r[0], req.key, spec, inst, tuple(t for _, t in fs), tuple(b for b, _ in fs)))
    # content order only, never row ids (PR-S2RUNA-007)
    return sorted(out, key=lambda a: (a.requirement, a.spec.stage_path, a.spec.kind, a.instance.constraint_key,
                                      a.spec.analysis_key or "", a.spec.input_definition, a.spec.input_bind))


def _findings_one(c, revision: UUID, spec: AllocationSpec, req: wp2_req.Requirement,
                  inst: ConstraintInstanceInfo) -> list[tuple[bool, str]]:
    """Re-compile against the revision as it is now: anything that no longer compiles or differs from the stored
    instance is blocking, whatever the requirement's status; an UNKNOWN requirement value is a non-blocking note."""
    where = f"{req.key} → {spec.stage_path} {spec.constraint_key or spec.analysis_key}"
    out: list[tuple[bool, str]] = []
    try:
        key, definition, inputs = compile_allocation(c, revision, spec, req)
        if (key, sha256_hex(definition), inputs) != (inst.constraint_key, inst.definition_hash, inst.inputs):
            stale = f"{where}: the compiled constraint instance is stale (rule, method or output changed); re-allocate"
            out.append((True, stale))
    except PortError as e:
        out.append((True, f"{where}: {e.code}: {e.message}"))
    if req.unknown:
        out.append((False, f"NOTE: {where}: requirement value is UNKNOWN ({req.unknown_reason}); the rule will be UNKNOWN"))
    return out


# ---------------------------------------------------------------------- WP5's allocation port (other modules)
def remove_for_requirement(c, revision: UUID, requirement_id: UUID) -> int:
    """Delete the allocations of one requirement (their constraint instances cascade). Call as ``peep_wp5``."""
    return len(c.execute("DELETE FROM req.requirement_allocation WHERE design_revision_id = %s AND requirement_id = %s "
                         "RETURNING id", (revision, requirement_id)).fetchall())


def check_requirement_lock(c, revision: UUID, req: wp2_req.Requirement, what: str) -> None:
    """LOCK_STAGE_PASSED when the requirement is allocated to an input whose entered value a recorded milestone locks:
    WP2 calls this before it changes the value of, or deletes, such a requirement (PR-S2ST-015). Call as ``peep_wp5``."""
    for sp, idef, ibind in c.execute("SELECT stage_path, input_definition, input_bind FROM req.requirement_allocation "
                                     "WHERE design_revision_id = %s AND requirement_id = %s ORDER BY 1, 2, 3",
                                     (revision, req.id)).fetchall():
        _refuse_locked_input(c, revision, sp, idef, ibind, f"{what} requirement {req.key}")


def check_requirement_ranges(c, revision: UUID, req: wp2_req.Requirement) -> None:
    """PARAM_RANGE_VIOLATION when the requirement's (new) value is outside the validity range of an input it is
    allocated to: WP2 calls this before it stores a changed requirement (PR-S2ST-003). Call as ``peep_wp5``."""
    for (idef,) in c.execute("SELECT DISTINCT input_definition FROM req.requirement_allocation "
                             "WHERE design_revision_id = %s AND requirement_id = %s ORDER BY 1",
                             (revision, req.id)).fetchall():
        try:
            d = _ranged(c, revision, idef)             # the newest declared range (PR-S2ST-013)
        except PortError:
            continue                                   # the allocation finding reports a missing definition
        _requirement_range(d, req)


def serialise(c, revision: UUID) -> list[dict[str, Any]]:
    """Allocations by requirement key and target, with the compiled instance's key and hash (no row UUIDs)."""
    return [{"requirement": a.requirement, "kind": a.spec.kind, "stage_path": a.spec.stage_path,
             "constraint_key": a.spec.constraint_key, "analysis_key": a.spec.analysis_key,
             "input": f"{a.spec.input_definition}@{a.spec.input_bind}",
             "checked": None if a.spec.checked_definition is None else f"{a.spec.checked_definition}@{a.spec.checked_bind}",
             "comparator": a.spec.comparator, "severity": a.spec.severity,
             "instance": {"constraint_key": a.instance.constraint_key, "definition_hash": a.instance.definition_hash,
                          "inputs": a.instance.inputs}}
            for a in _infos(c, revision)]


def allocation_findings(c, revision: UUID) -> tuple[list[str], list[str]]:
    """(blocking, notes) for the P1 freeze check: stale or no longer compiling instances block; UNKNOWN requirement
    values are reported as notes in the freeze result and do not block (the run reports UNKNOWN, AIB §6.2)."""
    blocking: list[str] = []
    notes: list[str] = []
    for a in _infos(c, revision):
        for b, t in zip(a.blocking, a.findings, strict=True):
            (blocking if b else notes).append(t)
    with as_module(c, "peep_wp2"):
        state = wp2.revision_state(c, revision)
    if state == "IN_REVIEW":                           # a DRAFT records the package at submit or an allocation
        blocking += unadopted_ranges(c, revision)
    return blocking, notes
