"""I-8 structure service (MM-05.01 instantiator, MM-05.02 port binder) and I-2 path resolver — task CL-11c.

WP4A §16.5 instantiation without topology-specific code: expand the pinned topology's root type slot by slot,
evaluate applicability with evaluator v0 (DR-018), create ports and the flattened nets (union-find over the
net-template member sets), register every element, pin lockfile sections A and B, then run CV-01…CV-12 and store
the findings. Requirement IDs refer to tasks/CL-11c/TASK_PACKET.md.

The provider is bound to one session (connection and tenant). Each public call is one transaction (S1 §7.1).
"""

from __future__ import annotations

import json
import re
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import psycopg

from peep.analysis.evaluator_v0 import UNKNOWN, EvaluatorV0, binding_key, params_of
from peep.analysis.ports import Truth
from peep.db.session import as_module, scratch_unit_of_work, unit_of_work
from peep.design_model.knowledge_view import Knowledge, NetDef, ObjectType, PortDef, SlotDef
from peep.design_model.ports import Finding, InstantiationOutcome, StageInstance, StagePort, ValidationReport
from peep.design_model.validation import run_checks
from peep.revision import state_port as wp2_state
from peep.revision.audit import audits_frozen_writes
from peep.revision.state_port import claim_edit, require_draft, revision_state
from peep.shared.canonical import non_finite_path, sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError
from peep.shared.ids import BindableRef, DesignRevisionId, EntityKind, EntityRef, TopologyRevisionRef
from peep.shared.paths import ElementClass, PathSyntaxError
from peep.shared.paths import parse as parse_path

#: Version of the instantiation engine (MM-05.01/05.02), pinned in lockfile section E (DR-062; S2REL-N-02). Raise it
#: whenever instantiation or binding can produce a different structure from the same knowledge.
INSTANTIATION_ENGINE_VERSION = "1.0.0"
_TOPOREF = re.compile(r"^([a-z][a-z0-9_.]*)/([a-z0-9_]+)@(\d+\.\d+\.\d+)$")
_STAGE = re.compile(r"^(sys)/([A-Za-z][A-Za-z0-9_]{0,63})\[([A-Za-z0-9_-]+)\]$")
_VAR = re.compile(r"^[a-z][a-z0-9_]*$")

TermKey = tuple[UUID, UUID, str]          # (design object id, terminal definition id, terminal index)



@dataclass(frozen=True)
class ElementInfo:
    """Read model of one bindable element with its path and type (NEW N-119)."""

    kind: EntityKind
    id: UUID
    path: str
    type_key: str                      # object type key, port type key, or net domain kind
    topology: str | None               # stage roots only: the topology reference they were instantiated from
    merged_into: UUID | None           # nets merged by a binding: the net they now belong to

@dataclass(frozen=True)
class NotConnectedInfo:
    """Read model of one NOT_CONNECTED declaration (NEW, task UI-02; S2ST-N-04 PROPOSED)."""

    id: UUID
    terminal_path: str
    reason: str
    declared_by: UUID


@dataclass
class Obj:
    id: UUID
    path: str
    type: ObjectType
    parent: Obj | None
    slot: SlotDef | None
    slot_index: str | None
    index_values: dict[str, str]
    topology_revision_id: UUID | None = None
    children: list[Obj] = field(default_factory=list)

    @property
    def depth(self) -> int:
        return self.path.count("/")


@dataclass
class Net:
    id: UUID
    owner: Obj
    path: str
    net_def: NetDef | None
    domain_kind: str
    expected_potential: str | None
    members: list[TermKey]
    potentials: set[str]
    isolation_group: str | None = None


@dataclass
class Port:
    id: UUID
    owner: Obj
    port_def: PortDef
    index: str
    path: str
    members: dict[str, TermKey]


def _expr_value(expr: str | None, var_value: str | None) -> str | None:
    """Index expression of a member: None, a variable (lower case) or a literal."""
    if expr is None:
        return None
    if _VAR.match(expr):
        return var_value
    return expr


def terminal_path(obj_path: str, name: str, index: str) -> str:
    return f"{obj_path}.{name}" + (f"[{index}]" if index else "")


class StructureModel:
    """In-memory expansion of one stage (pure; no database access)."""

    def __init__(self, knowledge: Knowledge, domains: dict[str, list[str]], configuration: dict[str, Any]):
        self.k = knowledge
        self.domains = domains
        self.config = configuration
        self.evaluator = EvaluatorV0()
        self.objects: list[Obj] = []
        self.undetermined: list[Finding] = []
        self.findings: list[Finding] = []

    # ------------------------------------------------------------------ applicability (R-04)
    def _bindings(self, ast: Any, scope_path: str) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for param, bind in params_of(ast):
            target = scope_path + bind[len("self"):] if bind.startswith("self") else None
            out[binding_key(param, bind)] = self._config_value(param, target)
        return out

    def _config_value(self, param: str, target_path: str | None) -> Any:
        if not param.startswith("config."):
            return UNKNOWN                                     # only configuration is known at instantiation
        v = self.config.get(param[len("config."):], UNKNOWN)
        if isinstance(v, dict):                                # per-object values keyed by absolute path
            return v.get(target_path, UNKNOWN) if target_path else UNKNOWN
        return v

    def applicable(self, ast: Any, scope_path: str, element_path: str) -> bool | None:
        if ast is None:
            return True
        ev = self.evaluator.evaluate(None, ast, self._bindings(ast, scope_path))
        if ev.truth == Truth.T:
            return True
        if ev.truth == Truth.F:
            return False
        if ev.truth == Truth.E:                                 # a broken rule never yields a guessed structure
            self.undetermined.append(Finding(ev.error_code or "EXPR_TYPE_ERROR", "ERROR", element_path,
                                             "applicability evaluated to ERROR: " + "; ".join(ev.trace)))
            return None
        self.undetermined.append(Finding("STRUCTURE_UNDETERMINED", "ERROR", element_path,
                                         "applicability is UNKNOWN: " + "; ".join(ev.trace)))
        return None

    # ------------------------------------------------------------------ expansion (R-05)
    def expand(self, stage_path: str, root_type_id: UUID, topology_revision_id: UUID, parent: Obj | None) -> Obj:
        m = _STAGE.match(stage_path)
        assert m
        root = Obj(uuid.uuid4(), stage_path, self.k.types[root_type_id], parent, None, m.group(3),
                   {}, topology_revision_id)
        self.objects.append(root)
        self._expand_children(root)
        return root

    def _expand_children(self, obj: Obj) -> None:
        for slot in sorted(obj.type.slots, key=lambda s: s.ordinal):
            indices: list[str | None] = list(self.domains[slot.index_domain]) if slot.index_domain else [None]
            for idx in indices:
                path = f"{obj.path}/{slot.name}" + (f"[{idx}]" if idx is not None else "")
                ok = self.applicable(slot.applicability, obj.path, path)
                if ok is not True:
                    continue
                values = dict(obj.index_values)
                if idx is not None:
                    values[slot.index_domain] = idx
                child = Obj(uuid.uuid4(), path, self.k.types[slot.child_type_id], obj, slot, idx, values)
                obj.children.append(child)
                self.objects.append(child)
                self._expand_children(child)

    # ------------------------------------------------------------------ terminals, ports, nets (R-06, R-07)
    def terminal_keys(self, obj: Obj) -> list[TermKey]:
        keys: list[TermKey] = []
        for t in obj.type.terminals:
            for v in (self.domains[t.index_domain] if t.index_domain else [""]):
                keys.append((obj.id, t.id, v))
        return keys

    def _children_in(self, obj: Obj, slot_def_id: UUID, expr: str | None, var_value: str | None) -> list[Obj]:
        kids = [c for c in obj.children if c.slot and c.slot.id == slot_def_id]
        if expr is None or expr == "*":
            return kids
        want = _expr_value(expr, var_value)
        return [c for c in kids if c.slot_index == want]

    def net_template_sets(self, objects: list[Obj]) -> list[tuple[Obj, NetDef, str | None, list[TermKey]]]:
        sets = []
        for c in objects:
            for nd in c.type.nets:
                for v in (self.domains[nd.index_domain] if nd.index_domain else [None]):
                    name = self.net_name(nd, v)
                    ok = self.applicable(nd.applicability, c.path, f"{c.path}#{name}")
                    if ok is not True:
                        continue
                    members: list[TermKey] = []
                    for m in nd.members:
                        targets = [c] if m.slot_def_id is None else self._children_in(c, m.slot_def_id, m.slot_index_expr, v)
                        tidx = _expr_value(m.terminal_index_expr, v) or ""
                        members.extend((t.id, m.terminal_def_id, tidx) for t in targets)
                    sets.append((c, nd, v, members))
        return sets

    @staticmethod
    def net_name(nd: NetDef, v: str | None) -> str:
        if nd.index_variable and v is not None:
            return re.sub(rf"\[{re.escape(nd.index_variable)}\]", f"[{v}]", nd.name_pattern)
        return nd.name_pattern

    def build_nets(self, objects: list[Obj]) -> list[Net]:
        sets = self.net_template_sets(objects)
        parent: dict[TermKey, TermKey] = {}

        def find(x: TermKey) -> TermKey:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for _, _, _, members in sets:
            for t in members:
                parent.setdefault(t, t)
            for t in members[1:]:
                ra, rb = find(members[0]), find(t)
                if ra != rb:
                    parent[rb] = ra
        groups: dict[TermKey, list[tuple[Obj, NetDef, str | None, list[TermKey]]]] = defaultdict(list)
        for s in sets:
            if s[3]:
                groups[find(s[3][0])].append(s)
        nets = []
        for root, templates in groups.items():
            members = sorted({t for t in parent if find(t) == root}, key=str)
            anchor = min(templates, key=lambda s: (s[0].depth, s[0].path, s[1].name_pattern))
            c, nd, v, _ = anchor
            net = Net(uuid.uuid4(), c, f"{c.path}#{self.net_name(nd, v)}", nd, nd.domain_kind,
                      nd.expected_potential, members, {s[1].expected_potential for s in templates if s[1].expected_potential})
            nets.append(net)
        return nets

    def build_ports(self, objects: list[Obj]) -> list[Port]:
        ports = []
        for o in objects:
            for pd in o.type.ports:
                for v in (self.domains[pd.index_domain] if pd.index_domain else [None]):
                    path = f"{o.path}:{pd.name}" + (f"[{v}]" if v is not None else "")
                    members: dict[str, TermKey] = {}
                    for m in pd.members:
                        if m.slot_def_id is None:
                            targets = [o]
                        else:
                            targets = self._children_in(o, m.slot_def_id, m.slot_index_expr, v)
                        if len(targets) != 1:
                            self.findings.append(Finding("CV-08", "ERROR", path,
                                                         f"port member {m.role} resolves to {len(targets)} objects"))
                            continue
                        members[m.role] = (targets[0].id, m.terminal_def_id, _expr_value(m.terminal_index_expr, v) or "")
                    ports.append(Port(uuid.uuid4(), o, pd, v or "", path, members))
        return ports


def instantiated_hash(c, revision: UUID, stage_path: str) -> str:
    """S1 §4.6 instantiated_structure_hash of one stage, read back from the stored structure.

    Sorted path records, no UUIDs, so the hash survives a revision copy (ID-3, ID-7). Covers the stage subtree's
    objects and ports, every net with a member in the subtree (with all its members, so an inter-stage net after
    binding is included), and every port binding that touches a port of the stage (CX-CL-11c-D-002).
    """
    like = stage_path + "/%"
    in_stage = "(o.path = %(s)s OR o.path LIKE %(l)s)"
    q = {"r": revision, "s": stage_path, "l": like}
    objects = c.execute(
        "SELECT o.path, t.key || '@' || p.package_id || '@' || p.version, sd.slot_name, o.index_values::text "
        "FROM wp4a.design_object o JOIN wp4a.object_type t ON t.id = o.object_type_id "
        "JOIN wp2.package_version p ON p.id = t.package_version_id LEFT JOIN wp4a.slot_def sd ON sd.id = o.slot_def_id "
        f"WHERE o.design_revision_id = %(r)s AND {in_stage}", q).fetchall()
    ports = c.execute(
        "SELECT pi.path, d.name, pt.key FROM wp4a.port_instance pi JOIN wp4a.port_def d ON d.id = pi.port_def_id "
        "JOIN wp4a.port_type pt ON pt.id = pi.port_type_id JOIN wp4a.design_object o ON o.id = pi.owner_object_id "
        f"WHERE pi.design_revision_id = %(r)s AND {in_stage}", q).fetchall()
    nets_sql = ("SELECT DISTINCT m.net_instance_id FROM wp4a.net_membership m JOIN wp4a.design_object o "
                f"ON o.id = m.design_object_id WHERE m.design_revision_id = %(r)s AND {in_stage}")
    nets = c.execute(f"SELECT net_path, domain_kind, expected_potential FROM wp4a.net_instance WHERE id IN ({nets_sql})",
                     q).fetchall()
    members = c.execute(
        "SELECT n.net_path, o.path || '.' || t.name || CASE WHEN m.terminal_index = '' THEN '' "
        "ELSE '[' || m.terminal_index || ']' END FROM wp4a.net_membership m JOIN wp4a.net_instance n ON n.id = m.net_instance_id "
        "JOIN wp4a.design_object o ON o.id = m.design_object_id JOIN wp4a.terminal_def t ON t.id = m.terminal_def_id "
        f"WHERE m.net_instance_id IN ({nets_sql})", q).fetchall()
    bindings = c.execute(
        "SELECT pa.path, pb.path FROM wp4a.port_binding b JOIN wp4a.port_instance pa ON pa.id = b.port_a_id "
        "JOIN wp4a.port_instance pb ON pb.id = b.port_b_id JOIN wp4a.design_object oa ON oa.id = pa.owner_object_id "
        "JOIN wp4a.design_object ob ON ob.id = pb.owner_object_id WHERE b.design_revision_id = %(r)s AND "
        "(oa.path = %(s)s OR oa.path LIKE %(l)s OR ob.path = %(s)s OR ob.path LIKE %(l)s)", q).fetchall()
    rec = {
        "objects": sorted([list(r[:3]) + [json.loads(r[3])] for r in objects], key=json.dumps),
        "ports": sorted(list(r) for r in ports),
        "nets": sorted([list(r) for r in nets], key=json.dumps),
        "memberships": sorted(list(r) for r in members),
        "port_bindings": sorted(sorted(r) for r in bindings),
    }
    return sha256_hex(rec)


class StructureServiceImpl:
    """Implements ``peep.design_model.ports.StructureService`` and ``PathResolver`` for one session."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID, *, scratch: bool = False):
        self.conn = conn
        self.tenant = tenant_id
        self.scratch = scratch          # inside a rolled-back verification transaction (CL-11e R-08)

    def _uow(self, role: str = "peep_wp4a"):
        if self.scratch:
            return scratch_unit_of_work(self.conn, role)
        return unit_of_work(self.conn, role, self.tenant)

    # ------------------------------------------------------------------ helpers
    def _register(self, c, kind: EntityKind, rid: UUID, revision: UUID) -> None:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,%s,true,'CONTENT',%s)", (self.tenant, rid, kind.value, revision))

    @staticmethod
    def _revision_state(c, revision: UUID, ctx: CallContext | None) -> str:
        """DRAFT check, then the N-115 edit check (version raised; If-Match compared). ``ctx`` None: state check only
        (an idempotent replay must find its stored result before the version is compared, see ``instantiate``)."""
        with as_module(c, "peep_wp2"):                          # WP2 owns the revision state (PR-S1-104)
            state = require_draft(c, revision)
            if ctx is not None:
                claim_edit(c, revision, ctx.expected_version)
            return state

    @staticmethod
    def _claim(c, revision: UUID, ctx: CallContext) -> None:
        with as_module(c, "peep_wp2"):
            claim_edit(c, revision, ctx.expected_version)

    def _author(self, c, revision: UUID, ctx: CallContext, what: str) -> None:
        """A-30, A-38: a structure write of a Mode B revision needs AUTHOR (WP2's port). Not in the rolled-back
        verification replay, which writes nothing that stays."""
        if not self.scratch:
            with as_module(c, "peep_wp2"):
                wp2_state.require_author(c, revision, ctx.actor.id, what)

    def _replay_only(self, op: str) -> None:
        """The ``_pinned_*`` arguments exist for the verification replay inside a rolled-back scratch revision only."""
        if not self.scratch:
            raise PortError("FORBIDDEN", f"{op}: pinned knowledge ids are accepted only by the verification replay")

    @staticmethod
    def _resolve_topology(c, ref: str) -> tuple[UUID, UUID, UUID, str]:
        m = _TOPOREF.match(ref)
        if not m:
            raise PortError("PATH_SYNTAX", f"bad topology reference {ref!r}")
        rows = c.execute(
            "SELECT r.id, r.root_object_type_id, r.package_version_id, r.structure_hash, r.tenant_id IS NULL "
            "FROM wp4a.topology_revision r JOIN wp4a.topology_variant v ON v.id = r.variant_id "
            "JOIN wp4a.topology_definition d ON d.id = v.definition_id "
            "WHERE d.key = %s AND v.variant_key = %s AND r.semver = %s AND r.state = 'PUBLISHED' "
            "ORDER BY (r.tenant_id IS NULL)", m.groups()).fetchall()     # own tenant before SYSTEM (N-30)
        if not rows:
            raise PortError("PATH_NOT_FOUND", f"topology {ref} is not published or not visible")
        return rows[0][0], rows[0][1], rows[0][2], rows[0][3]

    @staticmethod
    def _domains(c, knowledge: Knowledge, configuration: dict[str, Any]) -> dict[str, list[str]]:
        needed = set()
        for t in knowledge.types.values():
            needed |= {s.index_domain for s in t.slots} | {x.index_domain for x in t.terminals}
            needed |= {p.index_domain for p in t.ports} | {n.index_domain for n in t.nets}
        needed.discard(None)
        out: dict[str, list[str]] = {}
        for key in sorted(needed):
            if key in configuration:
                vals = configuration[key]
            else:
                row = c.execute("SELECT default_values FROM wp4a.index_domain WHERE key = %s AND default_values IS NOT NULL "
                                "ORDER BY (tenant_id IS NULL) LIMIT 1", (key,)).fetchone()
                vals = row[0] if row else None
            if not isinstance(vals, list) or not vals or not all(isinstance(v, str) and re.match(r"^[A-Za-z0-9_-]+$", v) for v in vals):
                raise PortError("IDX_UNRESOLVED", f"index domain {key} has no values in the configuration")
            out[key] = vals
        return out

    def _replace_findings(self, c, revision: UUID, scope: str, findings: list[Finding]) -> None:
        c.execute("DELETE FROM wp4a.structure_finding WHERE design_revision_id = %s AND run_scope = %s", (revision, scope))
        for f in findings:
            c.execute("INSERT INTO wp4a.structure_finding (tenant_id, design_revision_id, run_scope, code, severity, "
                      "element_path, message) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, revision, scope, f.code, f.severity, f.element_path, f.message))

    # ------------------------------------------------------------------ system root (NEW, N-45)
    @audits_frozen_writes()
    def create_system_root(self, ctx: CallContext, revision: DesignRevisionId, root_type_key: str,
                           package_ref: str, *, _pinned_object_type_id: UUID | None = None) -> EntityRef:
        """Create the ``sys`` design object of a revision from a published root type (GC-02).

        Timeout: 10 s.
        Errors: REVISION_FROZEN, REVISION_NOT_EDITABLE, PATH_NOT_FOUND, BINDING_EXISTS
        """
        ctx.with_budget(10).check("create_system_root")
        pkg, _, ver = package_ref.partition("@")
        with self._uow() as c:
            self._revision_state(c, revision, ctx)
            self._author(c, revision, ctx, "creating the system root")
            if _pinned_object_type_id is not None:          # verification replay: exactly the pinned knowledge (PR-S1-008)
                self._replay_only("create_system_root")
                row = c.execute("SELECT o.id FROM wp4a.object_type o JOIN wp2.package_version p ON p.id = o.package_version_id "
                                "WHERE o.id = %s AND o.key = %s AND p.package_id = %s AND p.version = %s",
                                (_pinned_object_type_id, root_type_key, pkg, ver)).fetchone()   # PR-S1-103: must match
            else:
                row = c.execute("SELECT o.id FROM wp4a.object_type o JOIN wp2.package_version p ON p.id = o.package_version_id "
                                "WHERE o.key = %s AND p.package_id = %s AND p.version = %s ORDER BY (p.tenant_id IS NULL) LIMIT 1",
                                (root_type_key, pkg, ver)).fetchone()
            if not row:
                raise PortError("PATH_NOT_FOUND", f"root type {root_type_key} in {package_ref} is not visible")
            if c.execute("SELECT 1 FROM wp4a.design_object WHERE design_revision_id = %s AND path = 'sys'", (revision,)).fetchone():
                raise PortError("BINDING_EXISTS", "the revision already has a system root")
            oid = uuid.uuid4()
            k = Knowledge()
            k.load_types(c, {row[0]})
            domains = self._domains(c, k, {})                  # package-declared defaults only (no guessing)
            self._register(c, EntityKind.DESIGN_OBJECT, oid, revision)
            c.execute("INSERT INTO wp4a.design_object (tenant_id, id, design_revision_id, path, object_type_id, index_domains) "
                      "VALUES (%s,%s,%s,'sys',%s,%s)", (self.tenant, oid, revision, row[0], json.dumps(domains)))
            self._record_configuration(c, revision, oid, {})
            model = StructureModel(k, domains, {})
            root = Obj(oid, "sys", k.types[row[0]], None, None, None, {})
            for port in model.build_ports([root]):
                self._insert_port(c, revision, port)
        return EntityRef(oid, EntityKind.DESIGN_OBJECT, revision)

    def _record_configuration(self, c, revision: UUID, object_id: UUID, configuration: dict[str, Any]) -> None:
        """GB-04: the configuration is WP3's record; WP4A stores it through WP3's port (PR-S1-010b)."""
        from peep.parameters.configuration import record_stage_configuration
        with as_module(c, "peep_wp3"):
            record_stage_configuration(c, self.tenant, revision, object_id, configuration)

    def _insert_port(self, c, revision: UUID, p: Port) -> None:
        self._register(c, EntityKind.PORT_INSTANCE, p.id, revision)
        c.execute("INSERT INTO wp4a.port_instance (tenant_id, id, design_revision_id, owner_object_id, owner_object_type_id, "
                  "port_def_id, port_type_id, port_index, path) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (self.tenant, p.id, revision, p.owner.id, p.owner.type.id, p.port_def.id, p.port_def.port_type_id,
                   p.index, p.path))
        for role, (oid, tid, tidx) in p.members.items():
            otype = c.execute("SELECT object_type_id FROM wp4a.design_object WHERE id = %s", (oid,)).fetchone()
            c.execute("INSERT INTO wp4a.port_instance_terminal (tenant_id, design_revision_id, port_instance_id, member_role, "
                      "design_object_id, object_type_id, terminal_def_id, terminal_index) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, revision, p.id, role, oid, otype[0], tid, tidx))

    # ------------------------------------------------------------------ instantiate (R-05 … R-08, R-12)
    @audits_frozen_writes()
    def instantiate(self, ctx: CallContext, revision: DesignRevisionId, stage_slot_path: str,
                    topology: TopologyRevisionRef | str, configuration: dict[str, Any], idempotency_key: str, *,
                    _pinned_topology_revision_id: UUID | None = None) -> StageInstance:
        """Instantiate a stage (I-8). ``_pinned_topology_revision_id`` is for the verification replay only (PR-S1-008).

        The result of a call is recorded for idempotent replay; a later binding changes the stage's stored hash (section
        B) but not this record, so a replay returns the hash at instantiation time (PR-S1-016).
        """
        topology = topology if isinstance(topology, TopologyRevisionRef) else TopologyRevisionRef(topology)
        ctx = ctx.with_budget(60)
        ctx.check("instantiate")
        try:
            parsed = parse_path(stage_slot_path)
        except PathSyntaxError as e:
            raise PortError("PATH_SYNTAX", str(e)) from e
        if not _STAGE.match(stage_slot_path) or parsed.element is not None:
            raise PortError("PATH_SYNTAX", f"{stage_slot_path} is not a stage slot path sys/<slot>[<index>]")
        bad_num = non_finite_path(configuration, "configuration")       # N-12 swept (PR-S3PLAN-002): was a 500
        if bad_num:
            raise PortError("REQ_SCHEMA_INVALID", f"{bad_num} is not a finite number (NaN and Infinity are refused)",
                            details={"field": bad_num})
        request_hash = sha256_hex({"stage": stage_slot_path, "topology": topology.text, "configuration": configuration})
        with self._uow() as c:
            self._revision_state(c, revision, None)
            prior = c.execute("SELECT request_hash, result FROM wp4a.structure_operation WHERE design_revision_id = %s "
                              "AND idempotency_key = %s", (revision, idempotency_key)).fetchone()
            if prior:
                if prior[0] != request_hash:
                    raise PortError("IDEMPOTENCY_KEY_REUSED", f"key {idempotency_key} was used for another request")
                return _stage_from_json(prior[1])       # replay: no edit, version unchanged, If-Match not compared
            self._author(c, revision, ctx, "instantiating a stage")
            self._claim(c, revision, ctx)
            if _pinned_topology_revision_id is not None:
                self._replay_only("instantiate")
                m = _TOPOREF.match(topology.text)
                row = m and c.execute(                     # PR-S1-103: the pinned revision must be the one the reference names
                    "SELECT r.id, r.root_object_type_id, r.package_version_id, r.structure_hash FROM wp4a.topology_revision r "
                    "JOIN wp4a.topology_variant v ON v.id = r.variant_id JOIN wp4a.topology_definition d ON d.id = v.definition_id "
                    "WHERE r.id = %s AND d.key = %s AND v.variant_key = %s AND r.semver = %s",
                    (_pinned_topology_revision_id, *m.groups())).fetchone()
                if not row:
                    raise PortError("PATH_NOT_FOUND", f"pinned topology revision is not {topology.text}")
                topo_id, root_type, pkg_id, structure_hash = row
            else:
                topo_id, root_type, pkg_id, structure_hash = self._resolve_topology(c, topology.text)
            sys_row = c.execute("SELECT id, object_type_id FROM wp4a.design_object WHERE design_revision_id = %s AND path = 'sys'",
                                (revision,)).fetchone()
            if not sys_row:
                raise PortError("PATH_NOT_FOUND", "the revision has no system root (create_system_root first)")
            if c.execute("SELECT 1 FROM wp4a.design_object WHERE design_revision_id = %s AND path = %s",
                         (revision, stage_slot_path)).fetchone():
                raise PortError("BINDING_EXISTS", f"{stage_slot_path} is already instantiated")
            k = Knowledge()
            k.load_types(c, {root_type, sys_row[1]})
            domains = self._domains(c, k, configuration)
            model = StructureModel(k, domains, configuration)
            sys_obj = Obj(sys_row[0], "sys", k.types[sys_row[1]], None, None, None, {})
            stage = model.expand(stage_slot_path, root_type, topo_id, sys_obj)
            ctx.check("instantiate")

            if model.undetermined:
                # S1 §4.2 / N-13: no structural, registry or lockfile rows; the findings alone are persisted
                result = StageInstance(revision, stage_slot_path, topology, InstantiationOutcome.UNDETERMINED,
                                       structure_hash, None, dict.fromkeys(_COUNT_KEYS, 0), tuple(model.undetermined))
                self._replace_findings(c, revision, stage_slot_path, model.undetermined)
                self._store_operation(c, revision, idempotency_key, request_hash, result, None)
                return result

            nets = model.build_nets(model.objects)
            ports = model.build_ports(model.objects)
            obj_by_id = {o.id: o for o in model.objects}

            def tpath(t: TermKey) -> str:
                o = obj_by_id[t[0]]
                return terminal_path(o.path, o.type.terminal(t[1]).name, t[2])

            for o in model.objects:                              # parents precede children
                self._register(c, EntityKind.DESIGN_OBJECT, o.id, revision)
                par = o.parent
                c.execute("INSERT INTO wp4a.design_object (tenant_id, id, design_revision_id, path, parent_id, parent_type_id, "
                          "object_type_id, slot_def_id, index_values, topology_revision_id, index_domains) "
                          "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, o.id, revision, o.path, par.id if par else None, par.type.id if par else None,
                           o.type.id, o.slot.id if o.slot else None, json.dumps(o.index_values), o.topology_revision_id,
                           json.dumps(domains) if o is stage else None))
                if o is stage:
                    self._record_configuration(c, revision, o.id, configuration)
            for p in ports:
                self._insert_port(c, revision, p)
            for n in nets:
                self._register(c, EntityKind.NET_INSTANCE, n.id, revision)
                groups = {obj_by_id[t[0]].type.terminal(t[1]).isolation_group for t in n.members} - {None}
                n.isolation_group = next(iter(groups)) if len(groups) == 1 else None
                c.execute("INSERT INTO wp4a.net_instance (tenant_id, id, design_revision_id, owner_object_id, net_path, net_def_id, "
                          "domain_kind, expected_potential, isolation_group) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, n.id, revision, n.owner.id, n.path, n.net_def.id if n.net_def else None, n.domain_kind,
                           n.expected_potential, n.isolation_group))
                for t in n.members:
                    o = obj_by_id[t[0]]
                    c.execute("INSERT INTO wp4a.net_membership (tenant_id, design_revision_id, net_instance_id, design_object_id, "
                              "object_type_id, terminal_def_id, terminal_index, is_boundary) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                              (self.tenant, revision, n.id, o.id, o.type.id, t[1], t[2], o.type.terminal(t[1]).is_boundary))
            ctx.check("instantiate")
            ihash = instantiated_hash(c, revision, stage_slot_path)
            self._pin(c, revision, stage, topo_id, pkg_id, structure_hash, ihash)

            stage_objs = [o for o in model.objects]
            n_terms = sum(len(model.terminal_keys(o)) for o in stage_objs)
            in_net = {t for n in nets for t in n.members}
            counts = {
                "design_objects": len(stage_objs),
                "virtual_terminals": n_terms,
                "power_nets": sum(1 for n in nets if n.domain_kind != "GATE_DRIVE"),
                "gate_nets": sum(1 for n in nets if n.domain_kind == "GATE_DRIVE"),
                "net_memberships": len(in_net),
                "terminals_in_no_net": n_terms - len(in_net),
                "ports": sum(1 for p in ports if p.owner is stage),          # stage-owned ports (N-42)
            }
            findings = list(model.findings) + run_checks(c, revision, stage_slot_path)
            self._replace_findings(c, revision, stage_slot_path, findings)
            stage_ports = tuple(StagePort(p.path, p.port_def.port_type_key, tuple(tpath(t) for _, t in sorted(p.members.items())))
                                for p in ports if p.owner is stage)
            result = StageInstance(revision, stage_slot_path, topology, InstantiationOutcome.INSTANTIATED, structure_hash,
                                   ihash, counts, tuple(findings), stage_ports)
            self._store_operation(c, revision, idempotency_key, request_hash, result, None)
            return result

    def _store_operation(self, c, revision, key, request_hash, result: StageInstance, ports) -> None:
        c.execute("INSERT INTO wp4a.structure_operation (tenant_id, design_revision_id, idempotency_key, request_hash, result) "
                  "VALUES (%s,%s,%s,%s,%s)", (self.tenant, revision, key, request_hash, json.dumps(stage_to_json(result, ports))))

    def _pin(self, c, revision, stage: Obj, topo_id, pkg_id, structure_hash, ihash) -> None:
        """Lockfile sections A and B through WP2's port (WP2 owns the lockfile tables)."""
        from peep.revision.lockfile import pin_packages, pin_topology
        with as_module(c, "peep_wp2"):
            pin_packages(c, self.tenant, revision, pkg_id)
            pin_topology(c, self.tenant, revision, stage.id, stage.path, topo_id, pkg_id, structure_hash, ihash)

    # ------------------------------------------------------------------ bind_ports (R-09; DR-019)
    @audits_frozen_writes()
    def bind_ports(self, ctx: CallContext, revision: DesignRevisionId, a: EntityRef, b: EntityRef) -> EntityRef:
        ctx = ctx.with_budget(30)
        ctx.check("bind_ports")
        if a.kind != EntityKind.PORT_INSTANCE or b.kind != EntityKind.PORT_INSTANCE:
            raise PortError("PORT_TYPE_INCOMPATIBLE", "both ends of a binding must be port instances")
        if a.revision != revision or b.revision != revision or a.id == b.id:
            raise PortError("PORT_TYPE_INCOMPATIBLE", "a binding links two different ports of the same revision")
        with self._uow() as c:
            self._revision_state(c, revision, ctx)
            self._author(c, revision, ctx, "binding ports")
            rows = {r[0]: r for r in c.execute(
                "SELECT p.id, p.port_type_id, p.path, pt.key, pt.members, d.power_flow, o.path FROM wp4a.port_instance p "
                "JOIN wp4a.port_type pt ON pt.id = p.port_type_id JOIN wp4a.port_def d ON d.id = p.port_def_id "
                "JOIN wp4a.design_object o ON o.id = p.owner_object_id "
                "WHERE p.id = ANY(%s) AND p.design_revision_id = %s", ([a.id, b.id], revision))}
            if len(rows) != 2:
                raise PortError("PATH_NOT_FOUND", "port not found in this revision")
            pa, pb = sorted(rows.values(), key=lambda r: str(r[0]))            # storage order (CHECK a < b)
            anchor = min(pa, pb, key=lambda r: r[2])                          # naming order: by path (CX-CL-11c-D-003)
            # Serialize bindings that touch either port: lock both port rows in a stable order, then check. Under
            # READ COMMITTED the checks below see a binding committed while this call waited (CX-CL-11c-D-004).
            c.execute("SELECT id FROM wp4a.port_instance WHERE id = ANY(%s) ORDER BY id FOR UPDATE", ([pa[0], pb[0]],))
            if not c.execute("SELECT 1 FROM wp4a.port_type_compatibility WHERE a_type_id = %s AND b_type_id = %s",
                             (pa[1], pb[1])).fetchone():
                raise PortError("PORT_TYPE_INCOMPATIBLE", f"{pa[3]} ({pa[2]}) cannot bind to {pb[3]} ({pb[2]})")
            if c.execute("SELECT 1 FROM wp4a.port_binding_endpoint WHERE port_instance_id IN (%s,%s)",
                         (pa[0], pb[0])).fetchone():
                raise PortError("BINDING_EXISTS", "a port is bound at most once")
            ta = self._port_terminals(c, pa[0])
            tb = self._port_terminals(c, pb[0])
            if set(ta) != set(tb):                                         # roles map one-to-one (CV-07)
                missing = sorted(set(ta) ^ set(tb))
                raise PortError("PORT_TYPE_INCOMPATIBLE", f"member roles do not map one-to-one: {missing} unmapped")
            if pa[5] and pb[5] and pa[5] == pb[5] and pa[5] in ("IN", "OUT"):
                raise PortError("PORT_TYPE_INCOMPATIBLE", f"both ports have power flow {pa[5]}")
            lca = _common_prefix(pa[6], pb[6])
            lca_row = c.execute("SELECT id FROM wp4a.design_object WHERE design_revision_id = %s AND path = %s",
                                (revision, lca)).fetchone()
            extra: list[Finding] = []
            for role in sorted(ta):
                extra += self._unify(c, revision, ta[role], tb[role], lca, lca_row[0], role, anchor[2])
            bid = uuid.uuid4()
            self._register(c, EntityKind.PORT_BINDING, bid, revision)
            c.execute("INSERT INTO wp4a.port_binding (tenant_id, id, design_revision_id, port_a_id, port_a_type_id, port_b_id, "
                      "port_b_type_id) VALUES (%s,%s,%s,%s,%s,%s,%s)", (self.tenant, bid, revision, pa[0], pa[1], pb[0], pb[1]))
            for port_id in (pa[0], pb[0]):                     # one endpoint row per port: bound at most once (D-004)
                c.execute("INSERT INTO wp4a.port_binding_endpoint (tenant_id, design_revision_id, port_instance_id, "
                          "port_binding_id) VALUES (%s,%s,%s,%s)", (self.tenant, revision, port_id, bid))
            touched = {r[0] for r in c.execute(
                "SELECT DISTINCT m.net_instance_id FROM wp4a.port_instance_terminal x JOIN wp4a.net_membership m "
                "ON m.design_object_id = x.design_object_id AND m.terminal_def_id = x.terminal_def_id "
                "AND m.terminal_index = x.terminal_index WHERE x.port_instance_id IN (%s,%s)", (pa[0], pb[0])).fetchall()}
            for nid in sorted(touched):
                self._normalise_unified_net(c, revision, nid)
            self._recheck_quantities(c, revision, sorted(touched))
            # every stage with a member on a touched net changes, not only the two bound stages (found with N-88 test)
            members = [r[0] for r in c.execute(
                "SELECT DISTINCT o.path FROM wp4a.net_membership m JOIN wp4a.design_object o ON o.id = m.design_object_id "
                "WHERE m.net_instance_id = ANY(%s)", (sorted(touched),)).fetchall()]
            self._refresh_stage_hashes(c, revision, [pa[6], pb[6], *members])
            self._replace_findings(c, revision, f"bind:{pa[2]}|{pb[2]}", extra)
            self._replace_findings(c, revision, "sys", run_checks(c, revision, "sys"))
            self._refresh_connection_findings(c, revision, [pa[6], pb[6], *members])
        return EntityRef(bid, EntityKind.PORT_BINDING, revision)

    # Findings a binding can clear: unconnected required terminals and unbound required ports. Instantiation never
    # produces these codes itself, so in a stage scope they always come from run_checks and can be recomputed (PR-S1-102).
    _CONNECTION_CODES = ("CV-02", "PORT_UNBOUND")

    def _refresh_connection_findings(self, c, revision: UUID, owner_paths: list[str]) -> None:
        stages = {m.group(0) for p in owner_paths if (m := re.match(r"^sys/[A-Za-z][A-Za-z0-9_]{0,63}\[[A-Za-z0-9_-]+\]", p))}
        for st in sorted(stages):
            c.execute("DELETE FROM wp4a.structure_finding WHERE design_revision_id = %s AND run_scope = %s AND code = ANY(%s)",
                      (revision, st, list(self._CONNECTION_CODES)))
            for f in run_checks(c, revision, st):
                if f.code in self._CONNECTION_CODES:
                    c.execute("INSERT INTO wp4a.structure_finding (tenant_id, design_revision_id, run_scope, code, severity, "
                              "element_path, message) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                              (self.tenant, revision, st, f.code, f.severity, f.element_path, f.message))

    def _refresh_stage_hashes(self, c, revision, owner_paths: list[str]) -> None:
        """Section B describes the current structure: re-pin the hash of every stage a binding touches (D-002)."""
        from peep.revision.lockfile import update_instantiated_hash
        stages = {m.group(0) for p in owner_paths if (m := re.match(r"^sys/[A-Za-z][A-Za-z0-9_]{0,63}\[[A-Za-z0-9_-]+\]", p))}
        hashes = {st: instantiated_hash(c, revision, st) for st in sorted(stages)}
        with as_module(c, "peep_wp2"):
            for st, h in hashes.items():
                update_instantiated_hash(c, revision, st, h)

    def _normalise_unified_net(self, c, revision: UUID, net_id: UUID) -> None:
        """N-88: name, owner and aliases of a unified net are a function of the set of bindings that reach it.

        Candidates: for every binding and member role whose terminal lies in the net, ``lca#role[tag]`` (N-44). Name:
        ``unified_net_name(candidates)``; owner: the object at the name's prefix. Aliases: every name the net held
        before plus every other candidate, minus the name. Each part is order-free: the candidate set depends only on
        the final bindings, and the alias set on the merged stage nets plus the candidates.
        """
        rows = c.execute(
            "SELECT pa.path, pb.path, oa.path, ob.path, x.member_role FROM wp4a.port_binding b "
            "JOIN wp4a.port_instance pa ON pa.id = b.port_a_id JOIN wp4a.port_instance pb ON pb.id = b.port_b_id "
            "JOIN wp4a.design_object oa ON oa.id = pa.owner_object_id JOIN wp4a.design_object ob ON ob.id = pb.owner_object_id "
            "JOIN wp4a.port_instance_terminal x ON x.port_instance_id = b.port_a_id "
            "JOIN wp4a.net_membership m ON m.design_object_id = x.design_object_id AND m.terminal_def_id = x.terminal_def_id "
            "AND m.terminal_index = x.terminal_index WHERE b.design_revision_id = %s AND m.net_instance_id = %s",
            (revision, net_id)).fetchall()
        if not rows:
            return
        cands = sorted({binding_candidate(_common_prefix(oa, ob), role, min(a, b)) for a, b, oa, ob, role in rows})
        name = unified_net_name(cands)
        owner = c.execute("SELECT id FROM wp4a.design_object WHERE design_revision_id = %s AND path = %s",
                          (revision, name.split("#", 1)[0])).fetchone()[0]
        current = c.execute("SELECT net_path FROM wp4a.net_instance WHERE id = %s", (net_id,)).fetchone()[0]
        for alias in sorted(set(cands) | {current}):
            if alias != name:
                c.execute("INSERT INTO wp4a.net_alias (tenant_id, design_revision_id, alias_path, net_instance_id) "
                          "VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING", (self.tenant, revision, alias, net_id))
        c.execute("DELETE FROM wp4a.net_alias WHERE design_revision_id = %s AND alias_path = %s", (revision, name))
        c.execute("UPDATE wp4a.net_instance SET net_path = %s, owner_object_id = %s, net_def_id = NULL WHERE id = %s",
                  (name, owner, net_id))
        # PR-S1-202 (owner: same fingerprint whatever the order). Field by field (PR-S1-302): a unified net takes, for
        # domain, expected potential and isolation group, the smallest stated value among its merged stage nets; a value
        # stated by only one of them is kept, so nothing is dropped without a conflict. The kept net always holds the
        # smallest values so far and every absorbed net keeps its own as a marker, so the result does not depend on the
        # binding order. Conflicts are reported by the sys run from the net templates (CV-03, CV-04: PR-S1-301).
        rows = c.execute("SELECT domain_kind, expected_potential, isolation_group FROM wp4a.net_instance "
                         "WHERE id = %s OR merged_into = %s", (net_id, net_id)).fetchall()
        merged = []
        for i in range(3):
            stated = sorted({r[i] for r in rows if r[i] is not None and not (i == 0 and r[i] == "UNSTATED")})
            merged.append(stated[0] if stated else ("UNSTATED" if i == 0 else None))
        c.execute("UPDATE wp4a.net_instance SET domain_kind = %s, expected_potential = %s, isolation_group = %s "
                  "WHERE id = %s", (*merged, net_id))

    @staticmethod
    def _recheck_quantities(c, revision, nets) -> None:
        """GC-03 after all memberships are written: any two values of one quantity in one context whose locations now
        overlap through a merged net refuse the binding (PR-S1-009; WP3's port)."""
        from peep.parameters.service import recheck_quantity_overlaps
        with as_module(c, "peep_wp3"):
            recheck_quantity_overlaps(c, revision, nets)

    @staticmethod
    def _move_net_parameters(c, revision, old_net, new_net) -> None:
        """WP3's port: net-bound parameter values move with the unified net (GC-03); WP3 owns the rows."""
        from peep.parameters.service import move_net_parameters
        with as_module(c, "peep_wp3"):
            move_net_parameters(c, revision, old_net, new_net)

    @staticmethod
    def _port_terminals(c, port_id) -> dict[str, tuple[UUID, UUID, str, UUID]]:
        return {r[0]: (r[1], r[2], r[3], r[4]) for r in c.execute(
            "SELECT member_role, design_object_id, terminal_def_id, terminal_index, object_type_id "
            "FROM wp4a.port_instance_terminal WHERE port_instance_id = %s", (port_id,))}

    def _unify(self, c, revision, ta, tb, lca: str, lca_id: UUID, role: str, port_a_path: str) -> list[Finding]:
        """DR-019: the unified net sits at the lowest common ancestor; old net paths stay as aliases."""
        def net_of(t):
            return c.execute("SELECT n.id, n.net_path, n.domain_kind, n.expected_potential, n.isolation_group, "
                             "n.net_def_id IS NULL FROM wp4a.net_membership m JOIN wp4a.net_instance n ON n.id = m.net_instance_id "
                             "WHERE m.design_object_id = %s AND m.terminal_def_id = %s AND m.terminal_index = %s",
                             (t[0], t[1], t[2])).fetchone()
        na, nb = net_of(ta), net_of(tb)
        findings: list[Finding] = []
        if na and nb and na[0] == nb[0]:
            return findings
        # Provisional name (N-44 rule); bind_ports then normalises every touched net from the full set of bindings
        # (N-88, CX-CL-11e-D-006 r2), so the final name never depends on binding order.
        new_path = binding_candidate(lca, role, port_a_path)
        # The net that survives is the one with the smaller current path, so which net becomes a merged marker never
        # depends on UUID order (the content serialisation stays UUID-free; PR-S1-001)
        keep = min((n for n in (na, nb) if n), key=lambda n: n[1], default=None)
        if keep is None:                                               # neither terminal in a net yet
            nid = uuid.uuid4()
            self._register(c, EntityKind.NET_INSTANCE, nid, revision)
            dom = c.execute("SELECT domain_kind FROM wp4a.terminal_def WHERE id = %s", (ta[1],)).fetchone()[0] or "UNSTATED"
            c.execute("INSERT INTO wp4a.net_instance (tenant_id, id, design_revision_id, owner_object_id, net_path, domain_kind) "
                      "VALUES (%s,%s,%s,%s,%s,%s)", (self.tenant, nid, revision, lca_id, new_path, dom))
            keep_id = nid
        else:
            keep_id = keep[0]
            other = nb if keep is na else na
            if other:
                if keep[3] and other[3] and keep[3] != other[3]:
                    findings.append(Finding("CV-04", "ERROR", new_path,
                                            f"binding joins expected potentials {keep[3]} and {other[3]} (rail short)"))
                if keep[2] != other[2]:
                    findings.append(Finding("CV-03", "ERROR", new_path,
                                            f"binding joins domains {keep[2]} and {other[2]}"))
                c.execute("UPDATE wp4a.net_membership SET net_instance_id = %s WHERE net_instance_id = %s", (keep_id, other[0]))
                self._move_net_parameters(c, revision, other[0], keep_id)        # GC-03: values follow the net
                c.execute("UPDATE wp4a.net_alias SET net_instance_id = %s WHERE net_instance_id = %s", (keep_id, other[0]))
                # PR-S1-001: the absorbed net stays as a marker (registry references such as proposals stay valid);
                # markers that pointed to it now point to the kept net, so merged_into is always the final net
                c.execute("UPDATE wp4a.net_instance SET merged_into = %s WHERE merged_into = %s", (keep_id, other[0]))
                c.execute("UPDATE wp4a.net_instance SET merged_into = %s, owner_object_id = %s WHERE id = %s",
                          (keep_id, lca_id, other[0]))
                if other[1] != new_path:
                    c.execute("INSERT INTO wp4a.net_alias (tenant_id, design_revision_id, alias_path, net_instance_id) "
                              "VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING", (self.tenant, revision, other[1], keep_id))
            if keep[1] != new_path:
                c.execute("INSERT INTO wp4a.net_alias (tenant_id, design_revision_id, alias_path, net_instance_id) "
                          "VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING", (self.tenant, revision, keep[1], keep_id))
            c.execute("UPDATE wp4a.net_instance SET net_path = %s, owner_object_id = %s, net_def_id = NULL WHERE id = %s",
                      (new_path, lca_id, keep_id))
            if not other:
                self._move_net_parameters(c, revision, None, keep_id)
        for t in (ta, tb):                                             # a terminal outside any net joins the unified net
            if not net_of(t):
                bnd = c.execute("SELECT is_boundary FROM wp4a.terminal_def WHERE id = %s", (t[1],)).fetchone()[0]
                c.execute("INSERT INTO wp4a.net_membership (tenant_id, design_revision_id, net_instance_id, design_object_id, "
                          "object_type_id, terminal_def_id, terminal_index, is_boundary) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, revision, keep_id, t[0], t[3], t[1], t[2], bnd))
        return findings

    # ------------------------------------------------------------------ validate, NC declarations (R-10, R-11)
    @audits_frozen_writes()
    def validate_structure(self, ctx: CallContext, revision: DesignRevisionId) -> ValidationReport:
        ctx.with_budget(60).check("validate_structure")
        with self._uow() as c:
            self._revision_state(c, revision, ctx)
            findings = run_checks(c, revision, "sys")
            self._replace_findings(c, revision, "sys", findings)
        return ValidationReport(revision, tuple(findings))

    @audits_frozen_writes()
    def declare_not_connected(self, ctx: CallContext, revision: DesignRevisionId, terminal_path_: str,
                              reason: str) -> EntityRef:
        ctx.with_budget(10).check("declare_not_connected")
        with self._uow() as c:
            self._revision_state(c, revision, ctx)
            self._author(c, revision, ctx, "declaring a terminal not connected")
            obj, tdef, tidx, otype = self._terminal(c, revision, terminal_path_)
            if not reason.strip():                                # the table refuses it too; a plain refusal, not a 500
                raise PortError("REQ_SCHEMA_INVALID", "a NOT_CONNECTED declaration needs a reason",
                                details={"field": "reason"})
            if c.execute("SELECT 1 FROM wp4a.net_membership WHERE design_object_id = %s AND terminal_def_id = %s "
                         "AND terminal_index = %s", (obj, tdef, tidx)).fetchone():
                # PR-UI02-016 (PROPOSED): F_topology T-3 "exactly one net or a NOT_CONNECTED declaration"; a connected
                # terminal is refused before the insert (an existing catalogued code; a dedicated one is an owner choice)
                raise PortError("BINDING_EXISTS", f"terminal {terminal_path_} is a member of a net; it cannot be declared "
                                "NOT_CONNECTED", element_path=terminal_path_, details={"element_path": terminal_path_})
            if c.execute("SELECT 1 FROM wp4a.terminal_nc_declaration WHERE design_object_id = %s AND terminal_def_id = %s "
                         "AND terminal_index = %s", (obj, tdef, tidx)).fetchone():
                # one declaration per terminal (UNIQUE in 0003); UI-02 (S2ST-N-04, PROPOSED): a repeat is a refusal
                raise PortError("RESOURCE_EXISTS", f"terminal {terminal_path_} is already declared NOT_CONNECTED",
                                element_path=terminal_path_, details={"kind": "NOT_CONNECTED declaration"})
            did = uuid.uuid4()
            self._register(c, EntityKind.TERMINAL_NC_DECLARATION, did, revision)
            c.execute("INSERT INTO wp4a.terminal_nc_declaration (tenant_id, id, design_revision_id, design_object_id, "
                      "object_type_id, terminal_def_id, terminal_index, reason, actor_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, did, revision, obj, otype, tdef, tidx, reason, ctx.actor.id))
            # PR-S1-201: a declaration clears CV-02 like a binding does, so the stored connection findings are refreshed
            # here too; the stored findings then depend only on the final structure, not on the order of the calls
            opath = c.execute("SELECT path FROM wp4a.design_object WHERE id = %s", (obj,)).fetchone()[0]
            self._replace_findings(c, revision, "sys", run_checks(c, revision, "sys"))
            self._refresh_connection_findings(c, revision, [opath])
        return EntityRef(did, EntityKind.TERMINAL_NC_DECLARATION, revision)

    def list_not_connected(self, ctx: CallContext, revision: DesignRevisionId) -> list[NotConnectedInfo]:
        """Every NOT_CONNECTED declaration of the revision with its terminal path and reason, sorted by path (NEW,
        task UI-02, S2ST-N-04 PROPOSED). Read only. Timeout: 5 s. Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(5).check("list_not_connected")
        with self._uow() as c:
            with as_module(c, "peep_wp2"):
                if revision_state(c, revision) is None:
                    raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            rows = c.execute(
                "SELECT x.id, o.path, t.name, x.terminal_index, x.reason, x.actor_id FROM wp4a.terminal_nc_declaration x "
                "JOIN wp4a.design_object o ON o.id = x.design_object_id JOIN wp4a.terminal_def t ON t.id = x.terminal_def_id "
                "WHERE x.design_revision_id = %s", (revision,)).fetchall()
        out = [NotConnectedInfo(r[0], f"{r[1]}.{r[2]}" + (f"[{r[3]}]" if r[3] else ""), r[4], r[5]) for r in rows]
        return sorted(out, key=lambda x: x.terminal_path)

    @staticmethod
    def _terminal(c, revision, path: str):
        try:
            p = parse_path(path)
        except PathSyntaxError as e:
            raise PortError("PATH_SYNTAX", str(e)) from e
        if p.element_class != ElementClass.TERMINAL:
            raise PortError("TERMINAL_NOT_FOUND", f"{path} is not a terminal path",
                            element_path=path)
        row = c.execute("SELECT o.id, t.id, t.index_domain_id, o.object_type_id, d.key FROM wp4a.design_object o "
                        "JOIN wp4a.terminal_def t ON t.object_type_id = o.object_type_id "
                        "LEFT JOIN wp4a.index_domain d ON d.id = t.index_domain_id "
                        "WHERE o.design_revision_id = %s AND o.path = %s AND t.name = %s",
                        (revision, p.object_path, p.element.name)).fetchone()
        if not row:
            raise PortError("TERMINAL_NOT_FOUND", f"terminal {path} not found",
                            element_path=path)
        idx = ",".join(p.element.indices)
        if bool(row[2]) != bool(idx):
            raise PortError("TERMINAL_NOT_FOUND", f"terminal {path}: index {'missing' if row[2] else 'not expected'}",
                            element_path=path)
        if row[2]:
            # S4-FIX, OI-156 (owner answer Q4 a): the index value must be one of the values of the terminal's index
            # domain as resolved for its own stage (the nearest system or stage root above it), exactly as spelled;
            # a value of another domain or another stage, or several values, is PATH_NOT_FOUND
            (domains,) = c.execute(
                "SELECT index_domains FROM wp4a.design_object WHERE design_revision_id = %s AND index_domains IS NOT NULL "
                "AND (path = %s OR starts_with(%s, path || '/')) ORDER BY length(path) DESC LIMIT 1",
                (revision, p.object_path, p.object_path)).fetchone() or (None,)
            allowed = (domains or {}).get(row[4]) or []
            if len(p.element.indices) != 1 or idx not in allowed:
                raise PortError("PATH_NOT_FOUND", f"{path} not found: {idx!r} is not a value of index domain {row[4]} "
                                f"({', '.join(allowed)}) at {p.object_path}", element_path=path,
                                details={"element_path": path})
        return row[0], row[1], idx, row[3]

    # ------------------------------------------------------------------ I-2 path resolver
    def resolve_path(self, ctx: CallContext, revision: DesignRevisionId, path: str) -> BindableRef | str:
        try:
            p = parse_path(path)
        except PathSyntaxError as e:
            raise PortError("PATH_SYNTAX", str(e)) from e
        with self._uow() as c:
            if p.element_class == ElementClass.TERMINAL:
                self._terminal(c, revision, path)
                return path
            if p.element_class == ElementClass.PORT:
                row = c.execute("SELECT id FROM wp4a.port_instance WHERE design_revision_id = %s AND path = %s",
                                (revision, path)).fetchone()
                kind = EntityKind.PORT_INSTANCE
            elif p.element_class == ElementClass.NET:
                row = c.execute("SELECT id FROM wp4a.net_instance WHERE design_revision_id = %s AND net_path = %s "
                                "AND merged_into IS NULL UNION ALL SELECT net_instance_id FROM wp4a.net_alias "
                                "WHERE design_revision_id = %s AND alias_path = %s", (revision, path, revision, path)).fetchone()
                kind = EntityKind.NET_INSTANCE
            else:
                row = c.execute("SELECT id FROM wp4a.design_object WHERE design_revision_id = %s AND path = %s",
                                (revision, path)).fetchone()
                kind = EntityKind.DESIGN_OBJECT
        if not row:
            raise PortError("PATH_NOT_FOUND", f"{path} not found")
        return BindableRef(row[0], kind, revision)

    def list_bindables(self, ctx: CallContext, revision: DesignRevisionId, kind: str | None = None) -> list[BindableRef]:
        with self._uow() as c:
            rows = c.execute("SELECT id, kind FROM platform.entity WHERE design_revision_id = %s AND kind = ANY(%s) "
                             "ORDER BY kind, id", (revision, [kind] if kind else ["DESIGN_OBJECT", "PORT_INSTANCE",
                                                                                  "NET_INSTANCE"])).fetchall()
        return [BindableRef(r[0], EntityKind(r[1]), revision) for r in rows]

    def list_elements(self, ctx: CallContext, revision: DesignRevisionId, kind: str | None = None) -> list[ElementInfo]:
        """Every design object, port and net of the revision with its path and type (NEW N-119, task UI-01b): object
        type key (and the topology reference of a stage root), port type key, net domain. A net that a binding merged
        keeps its own path and names the net it was merged into. Same order as ``list_bindables`` (kind, id).
        Timeout: 10 s. Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(10).check("list_elements")
        kinds = [kind] if kind else ["DESIGN_OBJECT", "PORT_INSTANCE", "NET_INSTANCE"]
        with self._uow() as c:
            with as_module(c, "peep_wp2"):
                if revision_state(c, revision) is None:
                    raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            rows = c.execute(
                "SELECT 'DESIGN_OBJECT', o.id, o.path, t.key, d.key || '/' || v.variant_key || '@' || tr.semver, NULL::uuid "
                "FROM wp4a.design_object o JOIN wp4a.object_type t ON t.id = o.object_type_id "
                "LEFT JOIN wp4a.topology_revision tr ON tr.id = o.topology_revision_id "
                "LEFT JOIN wp4a.topology_variant v ON v.id = tr.variant_id LEFT JOIN wp4a.topology_definition d ON d.id = v.definition_id "
                "WHERE o.design_revision_id = %(r)s AND 'DESIGN_OBJECT' = ANY(%(k)s) "
                "UNION ALL SELECT 'PORT_INSTANCE', p.id, p.path, pt.key, NULL, NULL FROM wp4a.port_instance p "
                "JOIN wp4a.port_type pt ON pt.id = p.port_type_id WHERE p.design_revision_id = %(r)s AND 'PORT_INSTANCE' = ANY(%(k)s) "
                "UNION ALL SELECT 'NET_INSTANCE', n.id, n.net_path, n.domain_kind, NULL, n.merged_into FROM wp4a.net_instance n "
                "WHERE n.design_revision_id = %(r)s AND 'NET_INSTANCE' = ANY(%(k)s) ORDER BY 1, 2",
                {"r": revision, "k": kinds}).fetchall()
        return [ElementInfo(EntityKind(r[0]), r[1], r[2], r[3], r[4], r[5]) for r in rows]

    def list_stages(self, ctx: CallContext, revision: DesignRevisionId) -> list[tuple[str, StageInstance]]:
        """Every recorded stage instantiation of the revision (NEW N-122, task UI-01b), as ``(idempotency key, record)``,
        sorted by stage path, then INSTANTIATED before UNDETERMINED, then key. One record per instantiate call: an
        UNDETERMINED attempt (no structure built, S1 §4.2) is listed as such, and a later successful call at the same
        path is a second record (PR-UI01B-013). The records are copied with the revision (create_draft with a parent).
        Timeout: 5 s. Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(5).check("list_stages")
        with self._uow() as c:
            with as_module(c, "peep_wp2"):
                if revision_state(c, revision) is None:
                    raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            rows = c.execute("SELECT idempotency_key, result FROM wp4a.structure_operation WHERE design_revision_id = %s",
                             (revision,)).fetchall()
        out = [(r[0], _stage_from_json(r[1])) for r in rows]
        return sorted(out, key=lambda x: (x[1].stage_path, x[1].outcome != InstantiationOutcome.INSTANTIATED, x[0]))

    def electrical_location(self, ctx: CallContext, bindable: BindableRef) -> list[EntityRef]:
        """Nets at a bindable's location: a net itself; the nets of a port's or an object's terminals."""
        with self._uow() as c:
            if bindable.kind == EntityKind.NET_INSTANCE:
                ids = [bindable.id]
            elif bindable.kind == EntityKind.PORT_INSTANCE:
                ids = [r[0] for r in c.execute(
                    "SELECT DISTINCT m.net_instance_id FROM wp4a.port_instance_terminal pt JOIN wp4a.net_membership m "
                    "ON (m.design_object_id, m.terminal_def_id, m.terminal_index) = (pt.design_object_id, pt.terminal_def_id, "
                    "pt.terminal_index) WHERE pt.port_instance_id = %s", (bindable.id,))]
            else:
                ids = [r[0] for r in c.execute("SELECT DISTINCT net_instance_id FROM wp4a.net_membership WHERE design_object_id = %s",
                                               (bindable.id,))]
        return [EntityRef(i, EntityKind.NET_INSTANCE, bindable.revision) for i in sorted(ids, key=str)]


_COUNT_KEYS = ("design_objects", "virtual_terminals", "power_nets", "gate_nets", "net_memberships",
               "terminals_in_no_net", "ports")


def binding_candidate(lca: str, role: str, anchor_port_path: str) -> str:
    """The name one binding proposes for the net of one member role: ``lca#role[tag]`` (N-44, CX-CL-11c-D-003)."""
    seg = anchor_port_path[len(lca) + 1:] if anchor_port_path.startswith(lca + "/") else anchor_port_path
    tag = re.sub(r"-+", "-", re.sub(r"[^A-Za-z0-9_-]", "-", seg)).strip("-")
    return f"{lca}#{role}[{tag}]"


def unified_net_name(candidates: list[str]) -> str:
    """The name of a net unified by one or more bindings (N-88): the candidate whose owner (the part before '#') is
    highest in the tree, then the smallest string. A minimum under a total order, so the result does not depend on the
    order in which the bindings were made (CX-CL-11e-D-006)."""
    return min(candidates, key=lambda n: (n.split("#", 1)[0].count("/"), n))


def _common_prefix(a: str, b: str) -> str:
    sa, sb = a.split("/"), b.split("/")
    out = []
    for x, y in zip(sa, sb, strict=False):
        if x != y:
            break
        out.append(x)
    return "/".join(out) or "sys"


def stage_to_json(s: StageInstance, ports=None) -> dict[str, Any]:
    if ports is None:
        ports = [{"path": p.path, "port_type": p.port_type, "members": list(p.members)} for p in s.ports]
    return {"revision": str(s.revision), "stage_path": s.stage_path, "topology_revision": s.topology_revision.text,
            "outcome": s.outcome.value, "structure_hash": s.structure_hash,
            "instantiated_structure_hash": s.instantiated_structure_hash, "counts": dict(s.counts), "ports": ports,
            "findings": [{k: v for k, v in (("code", f.code), ("severity", f.severity), ("element_path", f.element_path),
                                            ("message", f.message)) if v is not None} for f in s.findings]}


def _stage_from_json(d: dict[str, Any]) -> StageInstance:
    return StageInstance(UUID(d["revision"]), d["stage_path"], TopologyRevisionRef(d["topology_revision"]), InstantiationOutcome(d["outcome"]),
                         d["structure_hash"], d["instantiated_structure_hash"], d["counts"],
                         tuple(Finding(f["code"], f["severity"], f.get("element_path"), f.get("message", ""))
                               for f in d["findings"]),
                         tuple(StagePort(p["path"], p["port_type"], tuple(p["members"])) for p in d.get("ports", [])))
