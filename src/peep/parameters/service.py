"""I-3 parameter service (WP3, S1 §7.2) — task CL-11d.

Binds parameter values to bindables (design objects, ports, nets) under typed operating contexts with the five value
attributes (behaviour, configurability, lock stage, epistemic status, provenance) and the rules of Rev 1.1 §8.3.
The single-row rules are database CHECKs (migration 0004); the rules that need other tables are enforced here in the
same transaction (S1 §6.4). Requirement IDs refer to tasks/CL-11d/TASK_PACKET.md.
"""

from __future__ import annotations

import contextlib
import json
import math
import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg

from peep.db.session import as_module, to_port_error, unit_of_work
from peep.design_model import element_port as wp4a
from peep.design_model.ports import ParameterAttributes, ParameterValue, ParameterWrite
from peep.parameters.definitions import (
    CONFIGURABILITY,
    S1_FORMS,
    STATUSES,
    range_violation,
    show_range,
    version_form_error,
)
from peep.parameters.units import UnitError, convert, same_dimension
from peep.revision import lockfile as wp2_lockfile
from peep.revision import milestones as wp2_milestones
from peep.revision import state_port as wp2
from peep.revision.audit import audits_frozen_writes
from peep.shared.actors import ActorKind
from peep.shared.canonical import non_finite_path
from peep.shared.context import CallContext
from peep.shared.errors import PortError
from peep.shared.ids import BindableRef, ContextRef, DesignRevisionId, EntityKind, EntityRef
from peep.shared.paths import ElementClass, PathSyntaxError
from peep.shared.paths import parse as parse_path

_NUMERIC = ("SCALAR", "INTERVAL")
#: E.8 provenance kinds (each with a source_ref).
PROVENANCE_KINDS = frozenset({"REQUIREMENT", "USER_ENTRY", "STANDARD", "DATASHEET", "ENGINEERING_RULE", "PACKAGE_DEFAULT",
                              "CALCULATION", "SIMULATION", "MEASUREMENT", "ADOPTED_PROPOSAL"})
_FORM_FIELDS = {"SCALAR": {"num"}, "INTERVAL": {"lo", "hi"}, "BOOLEAN": {"bool_val"}, "ENUM": {"enum_val"}}
_KEY = re.compile(r"^[A-Z][A-Z0-9_-]*(/[A-Z][A-Z0-9_-]*)?$")
_NAME = re.compile(r"^[A-Z][A-Z0-9_-]*$")              # an envelope key or a point name: one segment of a context key


def _keys_free(c, revision, *, envelope: str | None = None, contexts: Sequence[str] = (), legacy: Sequence[str] = (),
               design_wide: bool = False) -> None:
    """RESOURCE_EXISTS naming what is taken when an envelope key, a context key, a named-point name (the legacy key,
    unique per revision) or the one DESIGN_WIDE context is already used in the revision (PR-S3ST-004; the unique keys
    of wp3.operating_envelope and wp3.operating_context, migration 0004)."""
    taken: list[tuple[str, str]] = []
    if envelope is not None and c.execute("SELECT 1 FROM wp3.operating_envelope WHERE design_revision_id = %s "
                                          "AND key = %s", (revision, envelope)).fetchone():
        taken.append(("operating envelope", envelope))
    taken += [("context", r[0]) for r in c.execute(
        "SELECT key FROM wp3.operating_context WHERE design_revision_id = %s AND key = ANY(%s) ORDER BY 1",
        (revision, list(contexts))).fetchall()]
    taken += [("named point", r[0]) for r in c.execute(
        "SELECT legacy_key FROM wp3.operating_context WHERE design_revision_id = %s AND legacy_key = ANY(%s) ORDER BY 1",
        (revision, list(legacy))).fetchall()]
    if design_wide and ("context", "DESIGN_WIDE") not in taken and c.execute("SELECT 1 FROM wp3.operating_context WHERE design_revision_id = %s "
                                 "AND context_type = 'DESIGN_WIDE'", (revision,)).fetchone():
        taken.append(("context", "DESIGN_WIDE"))
    if taken:
        raise PortError("RESOURCE_EXISTS", "already used in this revision: "
                        + ", ".join(f"{kind} {k}" for kind, k in taken)
                        + " (a named-point name is unique in a revision, across envelopes)",
                        details={"kind": taken[0][0], "keys": [k for _, k in taken],
                                 "names": [k for _, k in taken]})        # "names": UI-02 (PR-UI02-012/017)


@contextlib.contextmanager
def _exists_on_conflict(kind: str, key: str):
    """Backstop for a concurrent insert that passed ``_keys_free``: a unique violation is RESOURCE_EXISTS."""
    try:
        yield
    except psycopg.errors.UniqueViolation as e:
        raise PortError("RESOURCE_EXISTS", f"{kind} {key} is already used in this revision",
                        details={"kind": kind, "keys": [key]}) from e


@dataclass(frozen=True)
class Definition:
    id: UUID
    key: str
    package_version_id: UUID
    bindable_kind: str
    applies_to: list[str]
    quantity_identity: str
    unit: str
    value_forms: list[str]
    enum_values: list[str] | None
    contexts: list[str]
    behaviour: str
    configurability: str
    validity: dict[str, Any] | None = None       # declared validity range in ``unit`` (NEW, S2-ST; OI-063)


@dataclass(frozen=True)
class ParameterRecord:
    """Read model. ``value`` is None when the status is UNKNOWN (never 0, S1 P-10)."""

    ref: EntityRef
    definition: str
    context_key: str
    attributes: ParameterAttributes
    value: ParameterValue | None
    override_reason: str | None
    adopted_from: UUID | None


class ParameterServiceImpl:
    """Implements ``peep.design_model.ports.ParameterService`` for one session (connection and tenant)."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp3", self.tenant)

    # ------------------------------------------------------------------ helpers
    def _register(self, c, kind: EntityKind, rid: UUID, revision: UUID) -> None:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,%s,true,%s,%s)", (self.tenant, rid, kind.value,
                                                   "RECORD" if kind == EntityKind.PARAMETER_PROPOSAL else "CONTENT", revision))

    @staticmethod
    def _editable(c, revision: UUID, ctx: CallContext) -> None:
        with as_module(c, "peep_wp2"):                          # WP2 owns the revision state (PR-S1-104)
            wp2.require_draft(c, revision)
            wp2.require_author(c, revision, ctx.actor.id, "changing parameters")                 # A-30, A-38
            wp2.claim_edit(c, revision, ctx.expected_version)   # N-115 edit check

    @staticmethod
    def _human(ctx: CallContext, what: str) -> None:
        if ctx.actor.kind == ActorKind.AI:                     # N-01
            raise PortError("STATUS_NOT_PERMITTED", f"an AI actor cannot {what}; it may only propose")

    @staticmethod
    def _definition(c, key: str, revision: UUID | None = None) -> Definition:
        if (bad := version_form_error(key)):                     # PR-S3ENV-016: key@ and malformed versions are 422
            raise PortError("REQ_SCHEMA_INVALID", bad, details={"field": "definition"})
        k, _, ver = key.partition("@")
        rows = c.execute(
            "SELECT d.id, d.key, d.package_version_id, d.bindable_kind, d.applies_to, d.quantity_identity, d.unit, d.value_forms, "
            "d.enum_values, d.contexts, d.behaviour, d.configurability, p.version, d.tenant_id IS NULL, d.content->'validity' "
            "FROM wp3.parameter_definition_version d JOIN wp2.package_version p ON p.id = d.package_version_id "
            "WHERE d.key = %s AND (%s = '' OR p.version = %s)", (k, ver, ver)).fetchall()
        if not rows:
            raise PortError("DEFINITION_NOT_FOUND", f"parameter definition {key} is not published or not visible")
        # a version from a package the revision already pins (lockfile section A) first, as WP5 does (DR-059 item 3,
        # PR-S2RUNA-012); then own tenant before SYSTEM (N-30), then the highest version
        pinned: set[UUID] = set()
        if revision is not None and not ver:
            with as_module(c, "peep_wp2"):
                pinned = wp2_lockfile.pinned_package_ids(c, revision)
        rows.sort(key=lambda r: (r[2] not in pinned, r[13], [-int(x) for x in r[12].split(".")]))
        return Definition(*rows[0][:12], validity=rows[0][14])

    @staticmethod
    def _context(c, revision: UUID, context: ContextRef | str) -> tuple[UUID, str, str]:
        if isinstance(context, EntityRef):
            row = c.execute("SELECT id, context_type, key FROM wp3.operating_context WHERE id = %s AND design_revision_id = %s",
                            (context.id, revision)).fetchone()
        else:
            row = c.execute("SELECT id, context_type, key FROM wp3.operating_context WHERE design_revision_id = %s AND key = %s",
                            (revision, context)).fetchone()
            if not row and c.execute("SELECT 1 FROM wp3.operating_context WHERE design_revision_id = %s AND legacy_key = %s",
                                     (revision, context)).fetchone():
                raise PortError("LEGACY_KEY_NOT_IDENTITY", f"{context} is a legacy key; use the context key")
        if not row:
            raise PortError("CONTEXT_UNDEFINED", f"context {context} does not exist in this revision")
        return row[0], row[1], row[2]

    @staticmethod
    def _bindable(c, revision: UUID, bindable: BindableRef | str) -> tuple[UUID, str, str]:
        """(id, bindable kind, element kind key: object type key, port type key or net domain)."""
        if isinstance(bindable, str):
            try:
                p = parse_path(bindable)
            except PathSyntaxError as e:
                raise PortError("PATH_SYNTAX", str(e)) from e
            if p.element_class == ElementClass.TERMINAL:
                raise PortError("BINDABLE_TYPE_MISMATCH", f"{bindable} is a terminal; terminals are not bindable")
            with as_module(c, "peep_wp4a"):                    # WP4A owns the structure (PR-S1-104)
                found = wp4a.find_bindable(c, revision, p.element_class, bindable)
            if found is None:
                raise PortError("PATH_NOT_FOUND", f"{bindable} not found")
            bid = found
        else:
            if bindable.kind.value not in ("DESIGN_OBJECT", "PORT_INSTANCE", "NET_INSTANCE"):
                raise PortError("BINDABLE_TYPE_MISMATCH", f"a {bindable.kind.value} is not bindable")
            bid = bindable.id
        with as_module(c, "peep_wp4a"):
            described = wp4a.describe_bindable(c, revision, bid)
        if described is None:
            raise PortError("PATH_NOT_FOUND", f"bindable {bid} not found in this revision")
        return described        # a merged net resolves to the net it was merged into (PR-S1-001)

    @staticmethod
    def _location(c, bid: UUID, kind: str) -> set[UUID]:
        """Nets at a bindable's electrical location (S1 §4.5 'overlapping location'), from WP4A's port."""
        with as_module(c, "peep_wp4a"):
            return wp4a.location(c, bid, kind)

    @staticmethod
    def _check_target(d: Definition, kind: str, element: str, context_type: str) -> None:
        if kind != d.bindable_kind:
            raise PortError("BINDABLE_TYPE_MISMATCH", f"{d.key} binds to a {d.bindable_kind}, not a {kind}")
        if element not in d.applies_to:
            raise PortError("BINDABLE_TYPE_MISMATCH", f"{d.key} applies to {d.applies_to}, not {element}")
        if context_type not in d.contexts:
            raise PortError("CONTEXT_TYPE_NOT_ALLOWED", f"{d.key} takes contexts {d.contexts}, not {context_type}")

    def _ranged(self, c, d: Definition) -> Definition:
        """The definition whose validity range applies to a write with ``d``: ``d`` itself when it declares one,
        otherwise the newest visible version of the same key. So a value entered against an older version of the
        definition (the web UI names the version) is still refused when it is outside the range declared since
        (PR-S2ST-003)."""
        if d.validity:
            return d
        latest = self._definition(c, d.key)
        return latest if latest.validity else d

    @staticmethod
    def _check_value(d: Definition, value: ParameterValue | None, *, complete: bool = False,
                     ranged: Definition | None = None) -> None:
        """Form, enum membership, unit dimension; and only the form's own fields carry a value (CX-CL-11d-D-002/005).

        ``complete``: the form's payload must be present (proposals, and non-UNKNOWN writes)."""
        if value is None:
            return
        if value.value_form not in d.value_forms:
            raise PortError("VALUE_FORM_MISMATCH", f"{d.key} takes {d.value_forms}, not {value.value_form}")
        if value.value_form not in S1_FORMS:
            raise PortError("VALUE_FORM_MISMATCH", f"value form {value.value_form} is not supported in S1 (N-86)")
        own = _FORM_FIELDS[value.value_form]
        stray = [f for f in ("num", "lo", "hi", "bool_val", "enum_val") if f not in own and getattr(value, f) is not None]
        if stray:
            raise PortError("VALUE_FORM_MISMATCH", f"a {value.value_form} value does not use {stray}")
        if complete and any(getattr(value, f) is None for f in own):
            raise PortError("VALUE_FORM_MISMATCH", f"a {value.value_form} value needs {sorted(own)}")
        if value.value_form == "INTERVAL" and value.lo is not None and value.hi is not None and value.lo > value.hi:
            raise PortError("VALUE_FORM_MISMATCH", "an interval needs lo <= hi")
        if value.value_form == "ENUM" and value.enum_val is not None and value.enum_val not in (d.enum_values or []):
            raise PortError("VALUE_FORM_MISMATCH", f"{value.enum_val!r} is not one of {d.enum_values}")
        for name in ("num", "lo", "hi"):                       # CL-S3PLAN-001: NaN and infinity are not values
            x = getattr(value, name)
            if x is not None and not isinstance(x, bool) and not math.isfinite(float(x)):
                raise PortError("REQ_SCHEMA_INVALID", f"{d.key}: {x} is not a finite number; a value that is not known "
                                "is entered as UNKNOWN with a reason, never as NaN or infinity")
        has_number = any(v is not None for v in (value.num, value.lo, value.hi))
        if value.value_form in _NUMERIC and has_number and not same_dimension(value.unit, d.unit):
            raise PortError("UNIT_DIMENSION_MISMATCH",
                            f"{d.key} is in {d.unit or 'dimensionless'}; {value.unit!r} has another dimension (never auto-cast)")
        r = ranged or d
        if value.value_form in _NUMERIC and r.validity:        # OI-063, PR-S2ST-003: refused at entry
            for name in ("num", "lo", "hi"):
                x = getattr(value, name)
                if x is None:
                    continue
                try:
                    bad = range_violation(convert(float(x), value.unit, r.unit), r.validity)
                except UnitError as e:
                    raise PortError("UNIT_DIMENSION_MISMATCH", str(e)) from e
                if bad:
                    raise PortError("PARAM_RANGE_VIOLATION",
                                    f"{d.key} = {x:g}{' ' + value.unit if value.unit else ''} is outside its declared validity range "
                                    f"({show_range(r.validity, r.unit)})",
                                    details={"definition": d.key, "value": x, "unit": value.unit or "",
                                             "range": f"range ({show_range(r.validity, r.unit)})",
                                             "validity": r.validity, "validity_unit": r.unit})

    def _pin_definitions(self, c, revision: UUID, d: Definition) -> None:
        """Lockfile section A pins the PARAMETER package a value depends on (S1 §4.6, T1-29: params.core in A)."""
        from peep.revision.lockfile import pin_packages
        c.execute('SET LOCAL ROLE "peep_wp2"')
        pin_packages(c, self.tenant, revision, d.package_version_id)
        c.execute('SET LOCAL ROLE "peep_wp3"')

    # ------------------------------------------------------------------ contexts (R-02)
    def _operating_variables(self, c) -> set[str]:
        """The operating variables a context may carry: those of the PARAMETER package versions a new value would be
        written with — per package the tenant's own copy before SYSTEM, then the highest version (as ``_definition``
        without a version). A variable an older version listed and the newest one dropped is no longer an operating
        variable (PR-S2ST-001 c: ``f_out`` left ``params.core`` in 1.2.0; S1 T2-18, AIB §9.1). NEW (S2-ST), PROPOSED."""
        rows = c.execute("SELECT p.package_id, p.id, p.version, p.tenant_id IS NULL FROM wp2.package_version p "
                         "WHERE p.package_type = 'PARAMETER'").fetchall()
        best: dict[str, tuple] = {}
        for pkg, pid, ver, system in rows:
            rank = (system, [-int(x) for x in ver.split(".")])
            if pkg not in best or rank < best[pkg][0]:
                best[pkg] = (rank, pid)
        ids = [pid for _, pid in best.values()]
        return {r[0] for r in c.execute("SELECT name FROM wp3.operating_variable WHERE package_version_id = ANY(%s)",
                                        (ids,))}

    def _check_variables(self, c, variables: dict[str, Any], where: str = "variables") -> dict[str, Any]:
        # N-12 / PR-S3PLAN-002: a non-finite number is refused at entry on every write path of a context's variables
        # (a context, an envelope and each named point), as for parameter values; it never reaches the database
        bad_num = non_finite_path(variables, where)
        if bad_num:
            raise PortError("REQ_SCHEMA_INVALID", f"{bad_num} is not a finite number (NaN and Infinity are refused); a "
                            "variable that is not known is left out or sent as null (UNKNOWN)",
                            details={"field": bad_num})
        allowed = self._operating_variables(c)
        bad = sorted(set(variables) - allowed)
        if bad:
            raise PortError("CONTEXT_VARIABLE_NOT_OPERATING",
                            f"{bad} are not operating variables of this product (configuration options and design "
                            f"parameters are not context variables, AIB §9.1); operating variables: {sorted(allowed)}",
                            details={"variable": ", ".join(bad), "variables": bad})
        return {k: ("UNKNOWN" if v is None else v) for k, v in variables.items()}

    @audits_frozen_writes()
    def create_context(self, ctx: CallContext, revision: DesignRevisionId, context_type: str, key: str,
                       variables: dict[str, Any]) -> ContextRef:
        ctx.with_budget(10).check("create_context")
        self._human(ctx, "create contexts")
        if context_type == "DESIGN_WIDE" and key != "DESIGN_WIDE":
            raise PortError("CONTEXT_UNDEFINED", "the DESIGN_WIDE context has the key DESIGN_WIDE (GB-03)")
        if not _KEY.match(key):
            raise PortError("CONTEXT_UNDEFINED", f"bad context key {key!r}")
        with self._uow() as c:
            self._editable(c, revision, ctx)
            vars_ = self._check_variables(c, variables)
            _keys_free(c, revision, contexts=[key], design_wide=context_type == "DESIGN_WIDE")
            cid = uuid.uuid4()
            self._register(c, EntityKind.OPERATING_CONTEXT, cid, revision)
            with _exists_on_conflict("operating context", key):
                c.execute("INSERT INTO wp3.operating_context (tenant_id, id, design_revision_id, context_type, key, "
                          "variables) VALUES (%s,%s,%s,%s,%s,%s)",
                          (self.tenant, cid, revision, context_type, key, json.dumps(vars_)))
        return ContextRef(cid, EntityKind.OPERATING_CONTEXT, revision)

    @audits_frozen_writes()
    def create_envelope(self, ctx: CallContext, revision: DesignRevisionId, key: str, variables: dict[str, Any],
                        named_points: dict[str, dict[str, Any]]) -> Sequence[ContextRef]:
        """Envelope ``key`` with OPERATING_POINT contexts ``key/name`` (legacy key ``name``). Variables not given for a
        point are UNKNOWN (S1 §4.5)."""
        ctx.with_budget(30).check("create_envelope")
        self._human(ctx, "create envelopes")
        # PR-UI02-012 (PROPOSED): the names are checked here as create_context checks its key, so a bad or repeated
        # name is a plain refusal and not a database error; an envelope without points is refused
        if not _NAME.match(key):
            raise PortError("CONTEXT_UNDEFINED", f"bad envelope key {key!r}", details={"context_key": key, "revision": revision})
        if not named_points:
            raise PortError("REQ_SCHEMA_INVALID", f"envelope {key} needs at least one operating point",
                            details={"field": "named_points"})
        for name in named_points:
            if not _NAME.match(name):
                raise PortError("CONTEXT_UNDEFINED", f"bad operating point name {name!r} in envelope {key}",
                                details={"context_key": f"{key}/{name}", "revision": revision})
        with self._uow() as c:
            self._editable(c, revision, ctx)
            # UI-02 (PR-UI02-012/017) and S3 (PR-S3ST-004) both checked repeated keys here; one check (_keys_free,
            # below) now covers the envelope key, a context made through POST …/contexts and the named-point names
            env_vars = self._check_variables(c, variables)
            # PR-S3ST-004: a key or named-point name already used in the revision is RESOURCE_EXISTS naming it (as the
            # S3-ENV generator answers), never an unhandled unique violation (HTTP 500)
            _keys_free(c, revision, envelope=key, contexts=[f"{key}/{n}" for n in sorted(named_points)],
                       legacy=sorted(named_points))
            eid = uuid.uuid4()
            self._register(c, EntityKind.OPERATING_ENVELOPE, eid, revision)       # R-08 (CX-CL-11d-D-001)
            with _exists_on_conflict("operating envelope", key):
                c.execute("INSERT INTO wp3.operating_envelope (tenant_id, id, design_revision_id, key, variables) "
                          "VALUES (%s,%s,%s,%s,%s)", (self.tenant, eid, revision, key, json.dumps(env_vars)))
            refs = []
            for name, point in sorted(named_points.items()):
                pv = {k: "UNKNOWN" for k in env_vars} | self._check_variables(c, point, f"named_points.{name}")
                cid = uuid.uuid4()
                self._register(c, EntityKind.OPERATING_CONTEXT, cid, revision)
                with _exists_on_conflict("operating point", f"{key}/{name}"):
                    c.execute("INSERT INTO wp3.operating_context (tenant_id, id, design_revision_id, context_type, "
                              "envelope_id, key, legacy_key, variables) VALUES (%s,%s,%s,'OPERATING_POINT',%s,%s,%s,%s)",
                              (self.tenant, cid, revision, eid, f"{key}/{name}", name, json.dumps(pv)))
                refs.append(ContextRef(cid, EntityKind.OPERATING_CONTEXT, revision))
        return refs

    # ------------------------------------------------------------------ values (R-03 … R-06)
    @audits_frozen_writes()
    def set_parameter(self, ctx: CallContext, revision: DesignRevisionId, bindable: BindableRef | str,
                      definition_version: str, context: ContextRef | str, attributes: ParameterAttributes,
                      value: ParameterValue | None, *, override_reason: str | None = None) -> EntityRef:
        ctx = ctx.with_budget(10)
        ctx.check("set_parameter")
        self._human(ctx, "write parameter values")
        with self._uow() as c:
            self._editable(c, revision, ctx)
            return self._write(c, revision, bindable, definition_version, context, attributes, value, override_reason,
                               provenance_extra=None)

    @audits_frozen_writes()
    def set_parameters(self, ctx: CallContext, revision: DesignRevisionId,
                       items: Sequence[ParameterWrite]) -> list[EntityRef]:
        """Batch upsert in one transaction (NEW, CL-07b; N.2 ``PUT /revisions/{id}/parameters``). Each item follows
        exactly the rules of ``set_parameter`` (same ``_write``); the first failing item rolls the whole batch back and its
        error carries ``details["index"]``."""
        ctx = ctx.with_budget(10 + len(items))
        ctx.check("set_parameters")
        self._human(ctx, "write parameter values")
        if not items:
            raise PortError("REQ_SCHEMA_INVALID", "a parameter batch needs at least one value")
        out: list[EntityRef] = []
        with self._uow() as c:
            self._editable(c, revision, ctx)
            for i, w in enumerate(items):
                try:
                    out.append(self._write(c, revision, w.bindable, w.definition_version, w.context, w.attributes, w.value,
                                           w.override_reason, provenance_extra=None))
                except PortError as e:
                    e.details = {**e.details, "index": i}
                    raise
                except psycopg.errors.RaiseException as e:          # trigger errors: same code, with the item index
                    pe = to_port_error(e)
                    pe.details = {**pe.details, "index": i}
                    raise pe from e
                ctx.check("set_parameters")
        return out

    def _write(self, c, revision, bindable, definition_version, context, a: ParameterAttributes, value, override_reason,
               provenance_extra) -> EntityRef:
        d = self._definition(c, definition_version)
        bid, kind, element = self._bindable(c, revision, bindable)
        cid, ctype, _ = self._context(c, revision, context)
        self._check_target(d, kind, element, ctype)
        from peep.parameters.generation import entered_value_conflict, generated_overlap  # S3-ENV (DR-071)
        entered_value_conflict(c, self, revision, cid, d.key, bid)
        generated_overlap(c, self, revision, cid, d.quantity_identity, bid, kind)     # PR-S3ENV-017 (ii)
        self._check_value(d, value, complete=a.epistemic_status != "UNKNOWN", ranged=self._ranged(c, d))
        unknown = a.epistemic_status == "UNKNOWN"
        has_value = value is not None and any(getattr(value, f) is not None
                                              for f in ("num", "lo", "hi", "bool_val", "enum_val"))
        if unknown and has_value:
            raise PortError("STATUS_NOT_PERMITTED", "an UNKNOWN value carries no value (Rev 1.1 §8.3)")
        if unknown and not a.missing_data_reason:
            raise PortError("STATUS_NOT_PERMITTED", "an UNKNOWN value needs a missing-data reason")
        if not unknown and not has_value:
            raise PortError("STATUS_NOT_PERMITTED", f"status {a.epistemic_status} needs a value")
        if a.behaviour != d.behaviour:
            raise PortError("CONFIGURABILITY_VIOLATION", f"{d.key} has behaviour {d.behaviour}, not {a.behaviour}")
        if a.configurability not in CONFIGURABILITY[a.behaviour]:             # E.8 matrix (CX-CL-11d-D-004)
            raise PortError("CONFIGURABILITY_VIOLATION", f"{a.behaviour} parameters are not {a.configurability} (E.8)")
        if a.epistemic_status not in STATUSES[a.behaviour]:
            raise PortError("STATUS_NOT_PERMITTED", f"{a.behaviour} parameters cannot be {a.epistemic_status} (E.8)")
        if a.configurability != d.configurability:            # PR-S1-002: the definition decides (P4 relies on it)
            raise PortError("CONFIGURABILITY_VIOLATION", f"{d.key} is {d.configurability}, not {a.configurability}")
        if a.provenance not in PROVENANCE_KINDS:                 # PR-S1-005: E.8 provenance kinds
            raise PortError("PROVENANCE_NOT_ALLOWED", f"provenance {a.provenance!r} is not one of {sorted(PROVENANCE_KINDS)} (E.8)")
        if a.provenance == "ADOPTED_PROPOSAL" and not provenance_extra:
            raise PortError("PROVENANCE_NOT_ALLOWED", "ADOPTED_PROPOSAL is set only by adopt (N-01)")
        if a.provenance in ("CALCULATION", "SIMULATION", "MEASUREMENT"):
            raise PortError("PROVENANCE_NOT_ALLOWED",
                            f"provenance {a.provenance} needs a run or evidence record (S2; N-66, N-92)")
        if a.configurability == "NOT_SETTABLE" and has_value and not override_reason:
            raise PortError("CONFIGURABILITY_VIOLATION", f"{d.key} is NOT_SETTABLE; a value needs an override reason (N-13)")
        if a.behaviour == "DERIVED" and has_value and a.epistemic_status != "ASSUMED":
            raise PortError("STATUS_NOT_PERMITTED", "a DERIVED value needs a derivation run (S2) or ASSUMED with an override")
        if a.epistemic_status == "SPECIFIED" and a.behaviour == "INPUT" and not a.source_ref:
            raise PortError("STATUS_NOT_PERMITTED", "SPECIFIED input needs a requirement, standard or accountable-user source")
        if a.epistemic_status in ("CALCULATED", "SIMULATED", "MEASURED", "VERIFIED"):
            # permitted by E.8, but the run or evidence record it needs does not exist in S1 (N-66, owner decision)
            raise PortError("STATUS_NOT_PERMITTED", f"status {a.epistemic_status} needs a run or evidence record (S2)")
        # DUPLICATE_QUANTITY_BINDING under a transaction lock on (revision, context, quantity identity) (S1 §6.4)
        c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"{revision}|{cid}|{d.quantity_identity}",))
        here = self._location(c, bid, kind)
        for other_id, other_kind in c.execute(
                "SELECT bindable_id, bindable_kind FROM wp3.parameter_instance WHERE design_revision_id = %s AND context_id = %s "
                "AND quantity_identity = %s AND bindable_kind <> %s", (revision, cid, d.quantity_identity, kind)).fetchall():
            if here & self._location(c, other_id, other_kind):
                raise PortError("DUPLICATE_QUANTITY_BINDING",
                                f"{d.quantity_identity} is already bound at an overlapping {other_kind} in this context")
        # The value of this definition KEY at this element and context, whatever definition version it was written
        # with: a write with another version of the definition replaces it in place (one value per key; otherwise a
        # newer parameter package would add a second value next to the old one and get round a lock stage). The row
        # of exactly this version comes first.
        same_key = c.execute(
            "SELECT p.id, p.lock_stage FROM wp3.parameter_instance p JOIN wp3.parameter_definition_version dv "
            "ON dv.id = p.definition_version_id WHERE p.design_revision_id = %s AND p.bindable_id = %s AND p.context_id = %s "
            "AND dv.key = %s ORDER BY (p.definition_version_id = %s) DESC, p.id", (revision, bid, cid, d.key, d.id)).fetchall()
        existing = same_key[0] if same_key else None
        # N-14 (S1 T2-19, AIB §8.2): once a milestone is recorded, a value whose lock stage is at or before it changes
        # only through a change request (not built before S3), so the write is refused
        with as_module(c, "peep_wp2"):
            passed = wp2_milestones.passed(c, revision)
        # PR-S2ST-015 (PROPOSED, S2ST-N-10): a NEW value of the same definition and element in another context (for
        # example at an operating point, where it overrides the design-wide value) is refused while a locked value of
        # it exists; an existing value in another context keeps its own lock stage
        elsewhere = [] if existing else [r[0] for r in c.execute(
            "SELECT p.lock_stage FROM wp3.parameter_instance p JOIN wp3.parameter_definition_version dv "
            "ON dv.id = p.definition_version_id WHERE p.design_revision_id = %s AND p.bindable_id = %s "
            "AND p.context_id <> %s AND dv.key = %s ORDER BY 1", (revision, bid, cid, d.key)).fetchall()]
        for stage, what in (*((row[1], "is") for row in same_key), (a.lock_stage, "would be"),
                            *((ls, "is (in another context)") for ls in elsewhere)):
            if stage and wp2_milestones.locked(stage, passed):
                raise PortError("LOCK_STAGE_PASSED",
                                f"{d.key} {what} locked at {stage} and the milestone {passed} is recorded on this "
                                "revision; the value changes only through a change request",
                                details={"definition": d.key, "lock_stage": stage, "milestone": passed})
        v = value or ParameterValue(value_form=d.value_forms[0])
        cols = {"behaviour": a.behaviour, "configurability": a.configurability, "fixed_level": a.fixed_level, "lock_stage": a.lock_stage,
                    "epistemic_status": a.epistemic_status, "provenance": a.provenance, "source_ref": a.source_ref,
                    "value_form": v.value_form, "num": v.num, "lo": v.lo, "hi": v.hi, "bool_val": v.bool_val, "enum_val": v.enum_val,
                    "unit": v.unit if v.value_form in _NUMERIC else None, "missing_data_reason": a.missing_data_reason,
                    "override_reason": override_reason, "adopted_from": None, "adopting_actor_id": None}
        if provenance_extra:
            cols.update(provenance_extra)
        if existing:
            pid = existing[0]
            c.execute("UPDATE wp3.parameter_instance SET definition_version_id = %s, quantity_identity = %s, "
                      + ", ".join(f"{k} = %s" for k in cols) + " WHERE id = %s",
                      (d.id, d.quantity_identity, *cols.values(), pid))
        else:
            pid = uuid.uuid4()
            self._register(c, EntityKind.PARAMETER_INSTANCE, pid, revision)
            names = ["tenant_id", "id", "design_revision_id", "bindable_id", "bindable_kind", "definition_version_id",
                     "quantity_identity", "context_id", *cols]
            c.execute(f"INSERT INTO wp3.parameter_instance ({', '.join(names)}) VALUES ({', '.join(['%s'] * len(names))})",
                      (self.tenant, pid, revision, bid, kind, d.id, d.quantity_identity, cid, *cols.values()))
        self._pin_definitions(c, revision, d)
        return EntityRef(pid, EntityKind.PARAMETER_INSTANCE, revision)

    def get_parameter(self, ctx: CallContext, revision: DesignRevisionId, bindable: BindableRef | str,
                      definition_version: str, context: ContextRef | str) -> ParameterRecord | None:
        with self._uow() as c:
            d = self._definition(c, definition_version, revision)
            bid, _, _ = self._bindable(c, revision, bindable)
            cid, _, ckey = self._context(c, revision, context)
            # by definition KEY: there is one value per key, element and context, whatever definition version it was
            # written with (S2ST-N-09), and that version need not be the one ``_definition`` picks (PR-S2ST-013 sweep)
            r = c.execute("SELECT p.id, p.behaviour, p.configurability, p.lock_stage, p.epistemic_status, p.provenance, "
                          "p.fixed_level, p.source_ref, p.missing_data_reason, p.value_form, p.num, p.lo, p.hi, p.bool_val, "
                          "p.enum_val, p.unit, p.override_reason, p.adopted_from FROM wp3.parameter_instance p "
                          "JOIN wp3.parameter_definition_version dv ON dv.id = p.definition_version_id "
                          "WHERE p.design_revision_id = %s AND p.bindable_id = %s AND dv.key = %s AND p.context_id = %s "
                          "ORDER BY (p.definition_version_id = %s) DESC, p.id LIMIT 1",
                          (revision, bid, d.key, cid, d.id)).fetchone()
        if not r:
            return None
        attrs = ParameterAttributes(r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8])
        fl = (lambda x: None if x is None else float(x))
        value = None if r[4] == "UNKNOWN" else ParameterValue(r[9], fl(r[10]), fl(r[11]), fl(r[12]), r[13], r[14], r[15])
        return ParameterRecord(EntityRef(r[0], EntityKind.PARAMETER_INSTANCE, revision), d.key, ckey, attrs, value, r[16], r[17])

    # ------------------------------------------------------------------ proposals (R-07)
    def propose(self, ctx: CallContext, revision: DesignRevisionId, target: BindableRef | str, definition_version: str,
                value: ParameterValue, rationale: str, citations: Sequence[str], *,
                context: ContextRef | str = "DESIGN_WIDE") -> EntityRef:
        """Any actor, AI included, may propose; the proposal is a RECORD row, never a value (N-01)."""
        ctx.with_budget(10).check("propose")
        if not rationale or not rationale.strip():
            raise PortError("STATUS_NOT_PERMITTED", "a proposal needs a rationale")
        with self._uow() as c:
            with as_module(c, "peep_wp2"):
                state = wp2.revision_state(c, revision)
            if state is None:
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            d = self._definition(c, definition_version, revision)
            bid, kind, element = self._bindable(c, revision, target)
            cid, ctype, _ = self._context(c, revision, context)
            self._check_target(d, kind, element, ctype)
            self._check_value(d, value, complete=True, ranged=self._ranged(c, d))
            pid = uuid.uuid4()
            self._register(c, EntityKind.PARAMETER_PROPOSAL, pid, revision)
            c.execute("INSERT INTO wp3.parameter_proposal (tenant_id, id, design_revision_id, bindable_id, bindable_kind, "
                      "definition_version_id, context_id, value_form, num, lo, hi, bool_val, enum_val, unit, rationale, citations, "
                      "proposer_id, proposer_kind) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, pid, revision, bid, kind, d.id, cid, value.value_form, value.num, value.lo, value.hi,
                       value.bool_val, value.enum_val, value.unit, rationale, json.dumps(list(citations)), ctx.actor.id,
                       ctx.actor.kind.value))
        return EntityRef(pid, EntityKind.PARAMETER_PROPOSAL, revision)

    @audits_frozen_writes(lambda svc, proposal, *_: _proposal_revision(svc, proposal))
    def adopt(self, ctx: CallContext, proposal: EntityRef, epistemic_status: str, *,
              source_ref: str | None = None) -> EntityRef:
        """A human adopts a proposal as ASSUMED, or as SPECIFIED with an accountable source (N-01, T1-26)."""
        ctx.with_budget(10).check("adopt")
        if ctx.actor.kind != ActorKind.USER:
            raise PortError("STATUS_NOT_PERMITTED", "only a human user can adopt a proposal")
        if epistemic_status not in ("ASSUMED", "SPECIFIED"):
            raise PortError("STATUS_NOT_PERMITTED", f"a proposal can be adopted as ASSUMED or SPECIFIED, not {epistemic_status}")
        if epistemic_status == "SPECIFIED" and not source_ref:
            raise PortError("STATUS_NOT_PERMITTED", "SPECIFIED adoption needs a requirement, standard or accountable-user source")
        with self._uow() as c:
            r = c.execute("SELECT p.design_revision_id, p.bindable_id, p.bindable_kind, d.key || '@' || pv.version, p.context_id, "
                          "p.value_form, p.num, p.lo, p.hi, p.bool_val, p.enum_val, p.unit, p.rationale, d.behaviour, d.configurability "
                          "FROM wp3.parameter_proposal p JOIN wp3.parameter_definition_version d ON d.id = p.definition_version_id "
                          "JOIN wp2.package_version pv ON pv.id = d.package_version_id WHERE p.id = %s", (proposal.id,)).fetchone()
            if not r:
                raise PortError("PROPOSAL_NOT_FOUND", f"proposal {proposal.id} not found")
            revision = r[0]
            self._editable(c, revision, ctx)
            attrs = ParameterAttributes(behaviour=r[13], configurability=r[14], lock_stage="NONE",
                                        epistemic_status=epistemic_status, provenance="ADOPTED_PROPOSAL", source_ref=source_ref)
            override = f"adopted proposal: {r[12]}" if r[14] == "NOT_SETTABLE" else None
            return self._write(c, revision, BindableRef(r[1], EntityKind(r[2]), revision), r[3],
                               ContextRef(r[4], EntityKind.OPERATING_CONTEXT, revision), attrs,
                               ParameterValue(r[5], *(None if x is None else float(x) for x in r[6:9]), r[9], r[10], r[11]),
                               override, provenance_extra={"adopted_from": proposal.id, "adopting_actor_id": ctx.actor.id})


def move_net_parameters(c, revision: UUID, old_net: UUID | None, new_net: UUID) -> None:
    """WP3 port for WP4A's binding (GC-03 / DR-019, APPROVED): net-bound values move to the unified net in the binding
    transaction; a collision is DUPLICATE_QUANTITY_BINDING. Called as ``peep_wp3`` inside the binding's transaction.

    Collisions: the same definition and context on both nets, or, after the merge, the same quantity identity in the same
    context at an overlapping location under another bindable kind (a port whose terminals now sit on the merged net).
    """
    if old_net is not None:
        from peep.parameters.generation import merge_clash  # S3-ENV PR-S3ENV-011: generated values too
        merge_clash(c, revision, old_net, new_net)
        clash = c.execute(
            # the same definition KEY, whatever version each value was written with (S2ST-N-09; PR-S2ST-013 sweep)
            "SELECT d.key FROM wp3.parameter_instance a JOIN wp3.parameter_definition_version d "
            "ON d.id = a.definition_version_id JOIN wp3.parameter_instance b ON b.context_id = a.context_id "
            "JOIN wp3.parameter_definition_version db ON db.id = b.definition_version_id AND db.key = d.key "
            "WHERE a.bindable_id = %s AND b.bindable_id = %s", (old_net, new_net)).fetchone()
        if clash:
            raise PortError("DUPLICATE_QUANTITY_BINDING", f"both nets carry {clash[0]} in the same context; binding refused")
        c.execute("UPDATE wp3.parameter_instance SET bindable_id = %s WHERE bindable_id = %s AND design_revision_id = %s",
                  (new_net, old_net, revision))
    for qi, ctx_id in c.execute("SELECT quantity_identity, context_id FROM wp3.parameter_instance WHERE bindable_id = %s",
                                (new_net,)).fetchall():
        c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"{revision}|{ctx_id}|{qi}",))
        for other_id, other_kind in c.execute(
                "SELECT bindable_id, bindable_kind FROM wp3.parameter_instance WHERE design_revision_id = %s AND context_id = %s "
                "AND quantity_identity = %s AND bindable_kind <> 'NET_INSTANCE'", (revision, ctx_id, qi)).fetchall():
            if new_net in ParameterServiceImpl._location(c, other_id, other_kind):
                raise PortError("DUPLICATE_QUANTITY_BINDING",
                                f"{qi} would be bound twice at the merged net (net and {other_kind}); binding refused")


def _proposal_revision(svc: ParameterServiceImpl, proposal: EntityRef) -> UUID:
    """The proposal's stored revision for the TR-5 audit of a refused adopt (PR-S1-017); the ref's revision otherwise."""
    with unit_of_work(svc.conn, "peep_wp3", svc.tenant) as c:
        row = c.execute("SELECT design_revision_id FROM wp3.parameter_proposal WHERE id = %s", (proposal.id,)).fetchone()
    return row[0] if row else proposal.revision


def recheck_quantity_overlaps(c, revision: UUID, nets: list[UUID]) -> None:
    """WP3 port for WP4A's binding, after all memberships are written (GC-03 / R-05; PR-S1-009).

    Every pair of values of one quantity identity in one context, bound to different bindables whose electrical
    locations overlap, refuses the binding with DUPLICATE_QUANTITY_BINDING. Only values whose location includes one of
    the merged nets are considered: no other overlap changed. Called as ``peep_wp3``.
    """
    if not nets:
        return
    touched = set(nets)
    groups: dict[tuple[UUID, str], list[tuple[UUID, str, set[UUID]]]] = {}
    for bid, kind, ctx_id, qi in c.execute(
            "SELECT bindable_id, bindable_kind, context_id, quantity_identity FROM wp3.parameter_instance "
            "WHERE design_revision_id = %s ORDER BY context_id, quantity_identity, bindable_id", (revision,)).fetchall():
        loc = ParameterServiceImpl._location(c, bid, kind)
        groups.setdefault((ctx_id, qi), []).append((bid, kind, loc))
    # PR-S3ENV-017 (iii): the generated coordinates of the revision's points take part like entered values (E.9)
    from peep.parameters.generation import generated_bindings
    for ctx_id, _, bid, kind, qi in generated_bindings(c, ParameterServiceImpl, revision):
        groups.setdefault((ctx_id, qi), []).append((bid, kind, ParameterServiceImpl._location(c, bid, kind)))
    for (ctx_id, qi), vals in groups.items():
        if len(vals) < 2 or not any(v[2] & touched for v in vals):
            continue
        c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"{revision}|{ctx_id}|{qi}",))
        for i, (b1, k1, l1) in enumerate(vals):
            for b2, k2, l2 in vals[i + 1:]:
                if b1 != b2 and k1 != k2 and l1 & l2 & touched:
                    raise PortError("DUPLICATE_QUANTITY_BINDING",
                                    f"{qi} would be bound twice at the merged net ({k1} and {k2}); binding refused")


# ---------------------------------------------------------------------- read models for the web UI (task UI-01b)
@dataclass(frozen=True)
class ContextInfo:
    """One operating context of a revision (NEW N-113)."""

    id: UUID
    key: str
    context_type: str
    legacy_key: str | None
    envelope_key: str | None
    variables: dict[str, Any]          # undefined operating variables are the string "UNKNOWN" (S1 §4.5), never filled in
    generation: dict[str, Any] | None = None     # S3-ENV (DR-071): the generation record of a generated point


@dataclass(frozen=True)
class ParameterRow:
    """One parameter value of a revision in one context (NEW N-114). ``value`` is None when UNKNOWN (never 0)."""

    id: UUID
    element_path: str | None           # None only if the element's path cannot be read (reported, not guessed)
    bindable_kind: str
    definition: str                    # definition key
    definition_version: str            # package version that defines it
    context_key: str
    attributes: ParameterAttributes
    value: ParameterValue | None
    override_reason: str | None


@dataclass(frozen=True)
class DefinitionInfo:
    """One published parameter definition the tenant can use (NEW N-121)."""

    key: str
    package_id: str
    package_version: str
    bindable_kind: str
    applies_to: list[str]
    quantity_identity: str
    unit: str
    value_forms: list[str]
    enum_values: list[str] | None
    contexts: list[str]
    behaviour: str
    configurability: str
    source: str | None                 # the definition's own source text, as published


class ParameterReadsImpl:
    """Read-only WP3 queries for the web UI (N-113, N-114, N-121). Runs as ``peep_wp3``; WP2 (revision state) and WP4A
    (element paths) are read through their ports, never their tables (CLAUDE.md, migration 0007)."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp3", self.tenant)

    @staticmethod
    def _revision(c, revision: UUID) -> None:
        with as_module(c, "peep_wp2"):
            if wp2.revision_state(c, revision) is None:
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")

    def list_contexts(self, ctx: CallContext, revision: DesignRevisionId) -> list[ContextInfo]:
        """The revision's operating contexts, DESIGN_WIDE first, then by key. Timeout: 5 s. Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(5).check("list_contexts")
        with self._uow() as c:
            self._revision(c, revision)
            rows = c.execute("SELECT o.id, o.key, o.context_type, o.legacy_key, e.key, o.variables, o.generation "
                             "FROM wp3.operating_context o "
                             "LEFT JOIN wp3.operating_envelope e ON e.id = o.envelope_id WHERE o.design_revision_id = %s "
                             "ORDER BY (o.context_type <> 'DESIGN_WIDE'), o.key", (revision,)).fetchall()
        return [ContextInfo(*r) for r in rows]

    def list_parameters(self, ctx: CallContext, revision: DesignRevisionId, context_key: str | None = None) -> list[ParameterRow]:
        """Parameter values of the revision, optionally of one context (by its key), sorted by element path, definition
        and context. Timeout: 10 s. Errors: REVISION_NOT_FOUND, CONTEXT_UNDEFINED, LEGACY_KEY_NOT_IDENTITY."""
        ctx.with_budget(10).check("list_parameters")
        with self._uow() as c:
            self._revision(c, revision)
            where, args = "p.design_revision_id = %s", [revision]
            if context_key is not None:
                cid, _, _ = ParameterServiceImpl._context(c, revision, context_key)
                where, args = where + " AND p.context_id = %s", [revision, cid]
            rows = c.execute(
                "SELECT p.id, p.bindable_id, p.bindable_kind, d.key, pv.version, o.key, p.behaviour, p.configurability, "
                "p.lock_stage, p.epistemic_status, p.provenance, p.fixed_level, p.source_ref, p.missing_data_reason, "
                "p.value_form, p.num, p.lo, p.hi, p.bool_val, p.enum_val, p.unit, p.override_reason "
                "FROM wp3.parameter_instance p JOIN wp3.parameter_definition_version d ON d.id = p.definition_version_id "
                "JOIN wp2.package_version pv ON pv.id = d.package_version_id "
                "JOIN wp3.operating_context o ON o.id = p.context_id WHERE " + where, args).fetchall()
            with as_module(c, "peep_wp4a"):
                paths = wp4a.element_paths(c, revision)
        fl = (lambda x: None if x is None else float(x))
        out = []
        for r in rows:
            attrs = ParameterAttributes(r[6], r[7], r[8], r[9], r[10], r[11], r[12], r[13])
            value = None if r[9] == "UNKNOWN" else ParameterValue(r[14], fl(r[15]), fl(r[16]), fl(r[17]), r[18], r[19], r[20])
            out.append(ParameterRow(r[0], paths.get(r[1]), r[2], r[3], r[4], r[5], attrs, value, r[21]))
        out.sort(key=lambda x: (x.element_path or "", x.definition, x.context_key, str(x.id)))
        return out

    def list_definitions(self, ctx: CallContext) -> list[DefinitionInfo]:
        """Every parameter definition visible to the tenant (its own and SYSTEM), sorted by key and package version.
        Timeout: 5 s."""
        ctx.with_budget(5).check("list_definitions")
        with self._uow() as c:
            rows = c.execute(
                "SELECT d.key, pv.package_id, pv.version, d.bindable_kind, d.applies_to, d.quantity_identity, d.unit, "
                "d.value_forms, d.enum_values, d.contexts, d.behaviour, d.configurability, d.content->>'source' "
                "FROM wp3.parameter_definition_version d JOIN wp2.package_version pv ON pv.id = d.package_version_id "
                "ORDER BY d.key, pv.package_id, pv.version, (d.tenant_id IS NULL), d.id").fetchall()
        out, seen = [], set()
        for r in rows:                     # tenant copy before a SYSTEM copy of the same package (N-30): listed once
            if (r[0], r[1], r[2]) in seen:
                continue
            seen.add((r[0], r[1], r[2]))
            out.append(DefinitionInfo(*r))
        return out
