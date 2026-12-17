"""WP5 topology rule instances on design objects: OBJECT-scoped rules such as TC-03 (task S3-COMP; P-16, OI-070).

S1 T2-06 / AIB P-16: "TC-03 instantiated on the six switch positions". B.5: "A ConstraintInstance binds a definition to
concrete design elements, for example TC-03 on each of the six switch positions." Requirement allocations (S2-RUN-a)
instantiate STAGE-scoped rules; a topology rule with ``scope_kind`` OBJECT is instantiated here, without an allocation
(OI-070 "topology rules instantiate against design objects without an allocation"; NEW, PROPOSED, DR-066 item 8):

* the rule comes from the stage's pinned topology revision (lockfile section B);
* its ``scope_selector`` role filter selects the objects of the stage (WP4A's port), one instance per object; a
  ``slot`` key in the filter (comma-separated slot names, exact match) narrows it to those positions (S4-FIX, OI-178,
  owner answer Q1 a: the T-type TC-04 outer S1, S4 and inner S2, S3);
* the instance's ``stage_path`` is the object's path (the rule's ``self``), ``rule_stage_path`` the stage; binds written
  ``stage`` / ``stage:PORT`` / ``stage/CHILD`` in the topology are compiled to element paths of that stage;
* the run evaluates each instance like any other (``runs.check_rules``), so each object gets its own result, margin and
  governing context, and the verdict's coverage counts the rule as instantiated at the stage.

Writes are DRAFT edits with the N-115 check; an AI actor may not write (N-01). A changed topology pin or a removed
object makes an instance stale: a P1 freeze finding (``findings``).
"""

from __future__ import annotations

import copy
import uuid
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from peep.db.session import as_module, unit_of_work
from peep.design_model import revision_port as wp4a_port
from peep.revision import lockfile as wp2_lockfile
from peep.revision import state_port as wp2
from peep.shared.actors import ActorKind
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError


@dataclass(frozen=True)
class RuleInstanceInfo:
    id: UUID
    constraint_key: str
    stage_path: str
    object_path: str
    definition_hash: str


def _compile(node: Any, stage: str) -> Any:
    """The rule with every ``stage…`` bind replaced by the element path it reaches from ``stage``."""
    if isinstance(node, dict):
        out = {k: _compile(v, stage) for k, v in node.items()}
        b = node.get("bind")
        if "param" in node and isinstance(b, str) and (b == "stage" or b.startswith(("stage:", "stage/", "stage#"))):
            out["bind"] = stage + b[5:]
        return out
    if isinstance(node, list):
        return [_compile(v, stage) for v in node]
    return node


def _rule(c, revision: UUID, stage: str, key: str) -> dict[str, Any]:
    with as_module(c, "peep_wp2"):
        pins = dict(wp2_lockfile.topology_pins(c, revision))
    if stage not in pins:
        raise PortError("PATH_NOT_FOUND", f"{stage} is not an instantiated stage of revision {revision}",
                        details={"element_path": stage, "revision": str(revision)})
    (rules,), = c.execute("SELECT constraints FROM wp4a.topology_revision WHERE id = %s", (pins[stage],)).fetchall()
    rule = next((r for r in rules or [] if r.get("key") == key), None)
    if rule is None:
        raise PortError("RESOURCE_NOT_FOUND", f"the topology pinned at {stage} has no rule {key}",
                        details={"kind": "rule", "id": key})
    if rule.get("scope_kind") != "OBJECT" or not isinstance(rule.get("scope_selector"), dict):
        raise PortError("ALLOCATION_TARGET_INVALID", f"{key} is not an OBJECT-scoped rule; STAGE-scoped rules are "
                        "instantiated by a requirement allocation", details={"constraint_key": key})
    return rule


def _slot_names(filt: dict[str, Any], key: str) -> tuple[str, ...] | None:
    """The ``slot`` key of a selector filter (S4-FIX, OI-178, owner answer Q1 a): comma-separated slot names, each
    matched exactly against the slot name (``S1`` never selects ``S10``). None when the filter has no ``slot`` key. An
    empty list, an empty, padded or repeated name is refused (ALLOCATION_TARGET_INVALID), never read loosely."""
    if "slot" not in filt:
        return None
    raw = filt["slot"]
    names = raw.split(",") if isinstance(raw, str) else []
    if not names or any(not n or n != n.strip() for n in names) or len(set(names)) != len(names):
        raise PortError("ALLOCATION_TARGET_INVALID", f"{key}: the slot filter {raw!r} is not a comma-separated list of "
                        "distinct slot names", details={"constraint_key": key, "slot": str(raw)})
    return tuple(names)


def _slot_of(path: str) -> str:
    """The slot name of a design object path: its last segment without the index (``…/leg[A]/S1`` → ``S1``)."""
    return path.rsplit("/", 1)[-1].split("[", 1)[0]


def compiled(c, revision: UUID, stage: str, key: str) -> tuple[list[str], dict[str, Any]]:
    """(selected object paths, compiled definition) of rule ``key`` at ``stage``: the objects of the stage whose slot
    has the filter's role (one role or a role list) and, with a ``slot`` key, one of its slot names; a slot name that
    selects no object of those roles is ALLOCATION_TARGET_INVALID (a rule never silently covers fewer positions than it
    names). Call as ``peep_wp5``."""
    rule = _rule(c, revision, stage, key)
    filt = rule["scope_selector"].get("filter") or {}
    role = filt.get("role")
    roles = tuple(role) if isinstance(role, list) else (role,) if isinstance(role, str) else ()
    slots = _slot_names(filt, key)
    with as_module(c, "peep_wp4a"):
        objects = wp4a_port.objects_with_role(c, revision, stage, roles, slots)
    missing = [n for n in slots or () if n not in {_slot_of(p) for p in objects}]
    if missing:
        raise PortError("ALLOCATION_TARGET_INVALID", f"{key}: slot {', '.join(missing)} of the selector selects no "
                        f"object with role {' or '.join(roles) or '(none)'} at {stage}",
                        details={"constraint_key": key, "slot": ",".join(missing)})
    definition = _compile({k: copy.deepcopy(v) for k, v in rule.items() if k != "scope_selector"}, stage)
    return objects, definition


class RuleInstanceServiceImpl:
    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp5", self.tenant)

    @staticmethod
    def _editable(c, ctx: CallContext, revision: UUID) -> None:
        if ctx.actor.kind == ActorKind.AI:
            raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot instantiate rules; it may only propose (N-01)",
                            details={"status": "INSTANTIATE", "actor_kind": "AI"})
        with as_module(c, "peep_wp2"):
            wp2.require_draft(c, revision)
            wp2.require_author(c, revision, ctx.actor.id, "instantiating or removing rules")     # A-30, A-38
            wp2.claim_edit(c, revision, ctx.expected_version)

    def instantiate(self, ctx: CallContext, revision: UUID, stage: str, key: str) -> list[RuleInstanceInfo]:
        ctx.with_budget(10).check("instantiate_rule")
        with self._uow() as c:
            self._editable(c, ctx, revision)
            if c.execute("SELECT 1 FROM wp5.constraint_instance WHERE design_revision_id = %s AND rule_stage_path = %s "
                         "AND constraint_key = %s", (revision, stage, key)).fetchone():
                raise PortError("RESOURCE_EXISTS", f"{key} is already instantiated at {stage}",
                                details={"kind": "rule instance"})
            objects, definition = compiled(c, revision, stage, key)
            if not objects:
                raise PortError("ALLOCATION_TARGET_INVALID", f"no object of {stage} matches the scope of {key}",
                                details={"constraint_key": key})
            for path in objects:
                iid = uuid.uuid4()
                c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                          "design_revision_id) VALUES (%s,%s,'CONSTRAINT_INSTANCE',true,'CONTENT',%s)",
                          (self.tenant, iid, revision))
                c.execute("INSERT INTO wp5.constraint_instance (tenant_id, id, design_revision_id, allocation_id, "
                          "stage_path, constraint_key, definition, inputs, definition_hash, origin, rule_stage_path) "
                          "VALUES (%s,%s,%s,NULL,%s,%s,%s,%s,%s,'TOPOLOGY_RULE',%s)",
                          (self.tenant, iid, revision, path, key, Jsonb(definition), Jsonb({}), sha256_hex(definition),
                           stage))
            return _infos(c, revision, stage, key)

    def delete(self, ctx: CallContext, revision: UUID, stage: str, key: str) -> None:
        ctx.with_budget(10).check("delete_rule_instances")
        with self._uow() as c:
            self._editable(c, ctx, revision)
            if not c.execute("DELETE FROM wp5.constraint_instance WHERE design_revision_id = %s AND rule_stage_path = %s "
                             "AND constraint_key = %s AND origin = 'TOPOLOGY_RULE' RETURNING id",
                             (revision, stage, key)).fetchall():
                raise PortError("RESOURCE_NOT_FOUND", f"{key} is not instantiated at {stage}",
                                details={"kind": "rule instance", "id": key})

    def list(self, ctx: CallContext, revision: UUID) -> list[RuleInstanceInfo]:
        ctx.with_budget(5).check("list_rule_instances")
        with self._uow() as c:
            with as_module(c, "peep_wp2"):
                if wp2.revision_state(c, revision) is None:
                    raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            return _infos(c, revision)


def _infos(c, revision: UUID, stage: str | None = None, key: str | None = None) -> list[RuleInstanceInfo]:
    rows = c.execute("SELECT id, constraint_key, rule_stage_path, stage_path, definition_hash FROM wp5.constraint_instance "
                     "WHERE design_revision_id = %s AND origin = 'TOPOLOGY_RULE' ORDER BY rule_stage_path, constraint_key, "
                     "stage_path", (revision,)).fetchall()
    return [RuleInstanceInfo(r[0], r[1], r[2], r[3], r[4].strip()) for r in rows
            if (stage is None or r[2] == stage) and (key is None or r[1] == key)]


def serialise(c, revision: UUID) -> list[dict[str, Any]]:
    """Content form (no row UUIDs): rule, stage, object, definition hash."""
    return [{"constraint_key": i.constraint_key, "stage_path": i.stage_path, "object_path": i.object_path,
             "definition_hash": i.definition_hash} for i in _infos(c, revision)]


def findings(c, revision: UUID) -> list[str]:
    """P1: every instance still is the compiled rule of the pinned topology on an existing object of its scope."""
    out = []
    groups = sorted({(i.stage_path, i.constraint_key) for i in _infos(c, revision)})
    for stage, key in groups:
        have = {i.object_path: i.definition_hash for i in _infos(c, revision, stage, key)}
        try:
            objects, definition = compiled(c, revision, stage, key)
        except PortError as e:
            out.append(f"rule instances of {key} at {stage} are stale: {e}")
            continue
        h = sha256_hex(definition)
        if set(objects) != set(have) or any(v != h for v in have.values()):
            out.append(f"rule instances of {key} at {stage} are stale (objects or rule changed); instantiate again")
    return out


def instantiated(c, revision: UUID) -> dict[str, list[str]]:
    """constraint key -> the element paths it is instantiated on (allocation and topology-rule instances alike), for the
    selection service's criteria (S3-SEL, DR-072 item 3). Call as ``peep_wp5``."""
    out: dict[str, list[str]] = {}
    for key, path in c.execute("SELECT constraint_key, stage_path FROM wp5.constraint_instance WHERE design_revision_id = %s "
                               "ORDER BY constraint_key, stage_path", (revision,)).fetchall():
        out.setdefault(key, []).append(path)
    return out


def rule_units(c, revision: UUID) -> dict[str, set[str]]:
    """constraint key -> the margin units (definition ``units``) of its instances on the revision (S3-SEL request check,
    PR-S3SEL-005). Call as ``peep_wp5``."""
    out: dict[str, set[str]] = {}
    for key, unit in c.execute("SELECT constraint_key, definition->>'units' FROM wp5.constraint_instance "
                               "WHERE design_revision_id = %s", (revision,)).fetchall():
        out.setdefault(key, set()).add(unit or "")
    return out
