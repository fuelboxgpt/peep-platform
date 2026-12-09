"""MM-05.06 context and envelope service: generated operating points (WP3; task S3-ENV, DR-071 PROPOSED).

``POST /envelopes/{id}:generate`` (N.2) stores an envelope's generation specification (ranges, generators, limit; see
``peep.parameters.envelope_generators``) and (re)generates its OPERATING_POINT contexts in one transaction:

* the specification is checked against the database: every range variable is an operating variable of the product
  (as for any context, AIB §9.1); a binding names a visible INPUT parameter definition that takes OPERATING_POINT
  contexts and an element it applies to; the range unit has the definition's dimension; every generated value lies
  inside the definition's validity range (PARAM_RANGE_VIOLATION, never clamped);
* points that the specification no longer gives are deleted — refused (GENERATED_POINT_IN_USE) while a parameter value
  was entered at one of them; points it still gives keep their key and context row; new points are inserted;
* every added and removed point gets a recorded reason (stored on the envelope as ``last_regeneration``);
* the parameter packages of bound definitions are pinned in lockfile section A, as for an entered value.

A run reads the bound value of each generated point in that point's context layer (``revision_port.generated_bindings``):
an UNKNOWN coordinate is an explicit UNKNOWN there, never the DESIGN_WIDE value. A value entered at a generated point for
a binding its generator sets is refused (GENERATED_VALUE_CONFLICT, in ``ParameterServiceImpl._write``).
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import psycopg

from peep.db.session import as_module, scratch_unit_of_work, unit_of_work
from peep.design_model.element_port import element_paths, resolve_bindable
from peep.design_model.ports import ParameterValue
from peep.parameters import envelope_generators as G
from peep.parameters.service import ParameterReadsImpl, ParameterServiceImpl
from peep.revision import milestones as wp2_milestones
from peep.revision.audit import audits_frozen_writes
from peep.shared.context import CallContext
from peep.shared.errors import PortError
from peep.shared.ids import EntityKind


@dataclass(frozen=True)
class GeneratedPoint:
    key: str
    generator: str
    kind: str
    variables: dict[str, Any]
    generation: dict[str, Any]


@dataclass(frozen=True)
class EnvelopeView:
    id: UUID
    revision: UUID
    key: str
    variables: dict[str, Any]
    generation: dict[str, Any] | None
    points: list[GeneratedPoint] = field(default_factory=list)         # generated points, by key
    named_points: list[str] = field(default_factory=list)              # hand-made points of the envelope, by key


@dataclass(frozen=True)
class GenerationResult:
    envelope: EnvelopeView
    added: list[str]
    removed: list[str]
    kept: list[str]
    reasons: dict[str, str]
    changed: bool
    moved: list[str] = field(default_factory=list)      # kept keys whose coordinates changed (NAMED; PR-S3ST-008)


def _envelope(c, envelope_id: UUID) -> tuple[UUID, UUID, str, dict[str, Any], dict[str, Any] | None]:
    row = c.execute("SELECT id, design_revision_id, key, variables, generation FROM wp3.operating_envelope WHERE id = %s",
                    (envelope_id,)).fetchone()
    if row is None:                                      # another tenant's envelope is invisible (forced RLS)
        raise PortError("RESOURCE_NOT_FOUND", f"operating envelope {envelope_id} not found", details={"kind": "envelope"})
    return row


def _view(c, envelope_id: UUID) -> EnvelopeView:
    eid, rev, key, variables, generation = _envelope(c, envelope_id)
    pts, named = [], []
    for k, v, g in c.execute("SELECT key, variables, generation FROM wp3.operating_context WHERE envelope_id = %s "
                             "ORDER BY key", (eid,)).fetchall():
        if g is None:
            named.append(k)
        else:
            pts.append(GeneratedPoint(k, g["generator"], g["kind"], v, g))
    return EnvelopeView(eid, rev, key, variables, generation, pts, named)


class EnvelopeGenerationImpl:
    """WP3's generation service for one session (connection and tenant). Role ``peep_wp3``."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID, *, scratch: bool = False):
        self.conn = conn
        self.tenant = tenant_id
        self.scratch = scratch          # inside a rolled-back selection scratch scope (S3-SEL, DR-072 item 1)

    def _uow(self):
        if self.scratch:
            return scratch_unit_of_work(self.conn, "peep_wp3")
        return unit_of_work(self.conn, "peep_wp3", self.tenant)

    def revision_of(self, ctx: CallContext, envelope_id: UUID) -> UUID:
        """The design revision of an envelope (RESOURCE_NOT_FOUND when absent or another tenant's)."""
        with self._uow() as c:
            return _envelope(c, envelope_id)[1]

    def list(self, ctx: CallContext, revision: UUID) -> list[EnvelopeView]:
        """The revision's envelopes by key, each with its generated points (REVISION_NOT_FOUND when absent)."""
        ctx.with_budget(5).check("list_envelopes")
        with self._uow() as c:
            ParameterReadsImpl._revision(c, revision)
            return [_view(c, r[0]) for r in c.execute(
                "SELECT id FROM wp3.operating_envelope WHERE design_revision_id = %s ORDER BY key", (revision,)).fetchall()]

    def get(self, ctx: CallContext, envelope_id: UUID) -> EnvelopeView:
        ctx.with_budget(5).check("get_envelope")
        with self._uow() as c:
            return _view(c, envelope_id)

    # ------------------------------------------------------------------ checks against the database
    @staticmethod
    def _bindings(c, svc: ParameterServiceImpl, revision: UUID, spec: dict[str, Any]) -> dict[str, Any]:
        """var -> resolved definition, for every bound range; each binding checked (target, behaviour, unit)."""
        out = {}
        kinds: dict[str, str] = {}
        for var, r in spec["ranges"].items():
            b = r.get("binds")
            if not b:
                continue
            where = f"generation.ranges.{var}.binds"
            try:
                # PR-S3ENV-003: a requested version is honoured (as for an entered value), never dropped
                d = svc._definition(c, b["definition"] + (f"@{b['version']}" if b.get("version") else ""), revision)
                bid, kind, element = svc._bindable(c, revision, b["path"])
                svc._check_target(d, kind, element, "OPERATING_POINT")
            except PortError as e:
                e.details = {**e.details, "field": where}
                raise
            # PR-S3ENV-001: the stored binding names the bindable's current path (an alias or a merged net's old path
            # never reaches the record), so the run keys the value as it keys entered values
            with as_module(c, "peep_wp4a"):
                b["path"] = element_paths(c, revision)[bid]
            if d.behaviour != "INPUT":
                raise PortError("CONFIGURABILITY_VIOLATION",
                                f"{where}: {d.key} is a {d.behaviour} quantity; a generated operating point sets INPUT "
                                "quantities (operating conditions) only", details={"field": where, "definition": d.key})
            if "SCALAR" not in d.value_forms:
                raise PortError("VALUE_FORM_MISMATCH", f"{where}: {d.key} takes {d.value_forms}, not a number",
                                details={"field": where})
            twin = next((v for v, (d2, b2) in out.items() if d2.key == d.key and b2 == bid), None)
            if twin is not None:                         # PR-S3ENV-010: one binding, one value (E.9)
                raise PortError("REQ_SCHEMA_INVALID",
                                f"{where}: ranges {twin} and {var} both bind {d.key} at {b['path']}; a binding takes one "
                                "value per point", details={"field": where, "ranges": [twin, var],
                                                            "definition": d.key, "path": b["path"]})
            # PR-S3ENV-017 (i): E.9 across bindable kinds within one specification — the same quantity identity at an
            # overlapping location under another bindable type is a second value of one quantity per point
            here = svc._location(c, bid, kind)
            for v2, (d2, b2) in out.items():
                k2 = kinds[v2]
                if d2.quantity_identity == d.quantity_identity and k2 != kind and here & svc._location(c, b2, k2):
                    raise PortError("DUPLICATE_QUANTITY_BINDING",
                                    f"{where}: ranges {v2} and {var} bind {d.quantity_identity} at an overlapping "
                                    f"{k2} and {kind}; one quantity takes one value per point (E.9)",
                                    details={"field": where, "ranges": [v2, var], "quantity_identity": d.quantity_identity})
            out[var] = (d, bid)
            kinds[var] = kind
        return out

    @staticmethod
    def _locks(c, revision: UUID, bound: dict[str, Any], changed: dict[str, list[str]]) -> None:
        """N-14 / PR-S2ST-015 for generated values: once a milestone is recorded, a generator may not add or change a
        per-point value of a binding that carries a value locked at or before it (a new value next to the locked one
        changes only through a change request). Unchanged values pass (PR-S3ENV-002). ``changed``: variable -> point
        keys where this regeneration adds or changes that variable's coordinate. LOCK_STAGE_PASSED otherwise."""
        bound = {v: x for v, x in bound.items() if changed.get(v)}
        if not bound:
            return
        with as_module(c, "peep_wp2"):
            passed = wp2_milestones.passed(c, revision)
        if passed is None:
            return
        pairs = {(d.key, bid): var for var, (d, bid) in bound.items()}
        for dkey, bid, stage in c.execute(
                "SELECT d.key, p.bindable_id, p.lock_stage FROM wp3.parameter_instance p "
                "JOIN wp3.parameter_definition_version d ON d.id = p.definition_version_id "
                "WHERE p.design_revision_id = %s AND p.lock_stage <> 'NONE' ORDER BY 1, 3", (revision,)).fetchall():
            if (dkey, bid) in pairs and wp2_milestones.locked(stage, passed):
                raise PortError("LOCK_STAGE_PASSED",
                                f"{dkey} is locked at {stage} and the milestone {passed} is recorded on this revision; "
                                f"new or changed generator values for it (variable {pairs[(dkey, bid)]}, at "
                                f"{', '.join(changed[pairs[(dkey, bid)]][:5])}) need a change request",
                                details={"definition": dkey, "lock_stage": stage, "milestone": passed,
                                         "points": changed[pairs[(dkey, bid)]],
                                         "field": f"generation.ranges.{pairs[(dkey, bid)]}.binds"})

    @staticmethod
    def _check_values(c, svc: ParameterServiceImpl, spec: dict[str, Any], bound: dict[str, Any],
                      pts: list[G.Point]) -> None:
        """Unit dimension and validity range of every distinct generated value of a bound variable (PARAM_RANGE_VIOLATION,
        UNIT_DIMENSION_MISMATCH) — the checks an entered value gets (``ParameterServiceImpl._check_value``)."""
        seen: set[tuple[str, float]] = set()
        for var, r in spec["ranges"].items():
            if var in bound:
                for x in (r["lo"], r["hi"]):
                    if x is not None:
                        seen.add((var, x))
        for p in pts:
            for var, co in p.coordinates.items():
                if var in bound and co.value is not None:
                    seen.add((var, co.value))
        for var, x in sorted(seen):
            d = bound[var][0]
            try:
                svc._check_value(d, ParameterValue("SCALAR", num=x, unit=spec["ranges"][var]["unit"]), complete=True,
                                 ranged=svc._ranged(c, d))
            except PortError as e:
                e.details = {**e.details, "field": f"generation.ranges.{var}"}
                raise

    # ------------------------------------------------------------------ generate (N.2 POST /envelopes/{id}:generate)
    @audits_frozen_writes(revision_of=lambda self, envelope_id, *a, **k: self._audit_revision(envelope_id))
    def generate(self, ctx: CallContext, envelope_id: UUID, raw_spec: dict[str, Any] | None) -> GenerationResult:
        """Store the specification (``raw_spec``; None regenerates from the stored one) and regenerate the points."""
        ctx = ctx.with_budget(60)
        ctx.check("generate_contexts")
        svc = ParameterServiceImpl(self.conn, self.tenant)
        svc._human(ctx, "generate operating points")
        new_spec = G.normalise(raw_spec) if raw_spec is not None else None
        with self._uow() as c:
            eid, revision, env_key, _, stored = _envelope(c, envelope_id)
            svc._editable(c, revision, ctx)                  # DRAFT only (REVISION_FROZEN, REVISION_NOT_EDITABLE); If-Match
            if new_spec is None:
                if stored is None:
                    raise PortError("REQ_SCHEMA_INVALID", f"envelope {env_key} has no generation specification yet; "
                                    "send one", details={"field": "generation"})
                new_spec = stored["spec"]
            old_spec = stored["spec"] if stored else None
            svc._check_variables(c, {v: None for v in new_spec["ranges"]}, "generation.ranges")
            bound = self._bindings(c, svc, revision, new_spec)
            env_version = G.version(new_spec)
            pts = G.points(env_key, new_spec)
            self._check_values(c, svc, new_spec, bound, pts)
            new = {p.key: p for p in pts}
            old = {k: (cid, v, g) for cid, k, v, g in c.execute(
                "SELECT id, key, variables, generation FROM wp3.operating_context WHERE envelope_id = %s "
                "AND generation IS NOT NULL", (eid,)).fetchall()}
            taken = [r[0] for r in c.execute(
                "SELECT key FROM wp3.operating_context WHERE design_revision_id = %s AND key = ANY(%s) "
                "AND (generation IS NULL OR envelope_id <> %s) ORDER BY 1", (revision, list(new), eid)).fetchall()]
            if taken:
                raise PortError("RESOURCE_EXISTS", f"context key {', '.join(taken)} is already used in this revision "
                                "by a context that this envelope did not generate",
                                details={"kind": "operating point", "keys": taken})
            removed = sorted(set(old) - set(new))
            added = sorted(set(new) - set(old))
            kept = sorted(set(old) & set(new))
            if removed:
                used = [r[0] for r in c.execute(
                    "SELECT DISTINCT o.key FROM wp3.parameter_instance p JOIN wp3.operating_context o ON o.id = p.context_id "
                    "WHERE o.id = ANY(%s) ORDER BY 1", ([old[k][0] for k in removed],)).fetchall()]
                if used:
                    raise PortError("GENERATED_POINT_IN_USE",
                                    f"the new specification no longer gives the operating point(s) {', '.join(used)}, "
                                    "which carry entered parameter values; delete or move those values first",
                                    details={"points": used})
            self._no_entered_bound_values(c, revision, [old[k][0] for k in kept], bound)
            # PR-S3ENV-002/013: a value is changed when (value, unit, definition key, resolved element) differs; a path
            # rewritten to the same element (a merged net) is not a change
            ids: dict[str, UUID | None] = {}

            def ident(co: dict[str, Any] | None) -> tuple | None:
                if not co or not co.get("binds"):
                    return None
                path = co["binds"]["path"]
                if path not in ids:
                    with as_module(c, "peep_wp4a"):
                        ids[path] = resolve_bindable(c, revision, path)
                return co["value"], co["unit"], co["binds"]["definition"], ids[path]

            changed_vars: dict[str, list[str]] = {}
            for k in added + kept:
                was = old[k][2]["coordinates"] if k in old else {}
                for var, co in G.record(env_key, env_version, new_spec, new[k])[1]["coordinates"].items():
                    if var in bound and ident(was.get(var)) != ident(co):
                        changed_vars.setdefault(var, []).append(k)
            self._locks(c, revision, bound, changed_vars)
            gen_of = {k: g["generator"] for k, (_, _, g) in old.items()} | {k: p.generator for k, p in new.items()}
            why = G.reasons(old_spec, new_spec, added, removed, gen_of)
            if removed:
                c.execute("DELETE FROM wp3.operating_context WHERE id = ANY(%s)", ([old[k][0] for k in removed],))
            moved: list[str] = []
            for k in kept:
                variables, gen = G.record(env_key, env_version, new_spec, new[k])
                cid, ov, og = old[k]
                # PR-S3ST-008 (DR-071 item 2): a NAMED point keeps its key when its coordinates change; it is listed
                # as moved, with a reason, and its results go stale (the fingerprints read the new values)
                coords = {v: co["value"] for v, co in gen["coordinates"].items()}
                was = {v: co["value"] for v, co in og["coordinates"].items()}
                if coords != was:
                    moved.append(k)
                    why[k] = (f"moved: coordinates {json.dumps(was, sort_keys=True)} -> {json.dumps(coords, sort_keys=True)}; "
                              "the point keeps its key and its results go stale")
                if (ov, og) != (variables, gen):
                    c.execute("UPDATE wp3.operating_context SET variables = %s, generation = %s WHERE id = %s",
                              (json.dumps(variables), json.dumps(gen), cid))
            for k in added:
                variables, gen = G.record(env_key, env_version, new_spec, new[k])
                cid = uuid.uuid4()
                svc._register(c, EntityKind.OPERATING_CONTEXT, cid, revision)
                c.execute("INSERT INTO wp3.operating_context (tenant_id, id, design_revision_id, context_type, envelope_id, "
                          "key, legacy_key, variables, generation) VALUES (%s,%s,%s,'OPERATING_POINT',%s,%s,NULL,%s,%s)",
                          (self.tenant, cid, revision, eid, k, json.dumps(variables), json.dumps(gen)))
            changed = bool(added or removed) or stored is None or stored["version"] != env_version
            last = (stored or {}).get("last_regeneration")
            if added or removed or moved:
                last = {"added": added, "removed": removed, "reasons": why,
                        "from_version": stored["version"] if stored else None, "to_version": env_version}
                if moved:                                # only regenerations that move a point carry the key
                    last["moved"] = moved
            doc = {"spec": new_spec, "version": env_version, "generator_version": G.GENERATOR_VERSION,
                   "last_regeneration": last}
            if doc != stored:
                c.execute("UPDATE wp3.operating_envelope SET generation = %s WHERE id = %s", (json.dumps(doc), eid))
            for d, _ in bound.values():                      # lockfile section A, as an entered value (T1-29)
                svc._pin_definitions(c, revision, d)
            view = _view(c, eid)
        return GenerationResult(view, added, removed, kept, why, changed, moved)

    def _audit_revision(self, envelope_id: UUID) -> UUID:
        with self._uow() as c:
            return _envelope(c, envelope_id)[1]

    @staticmethod
    def _no_entered_bound_values(c, revision: UUID, context_ids: list[UUID], bound: dict[str, Any]) -> None:
        """A kept point must not carry an entered value of a binding the new specification sets (the generated value
        would silently replace it). GENERATED_VALUE_CONFLICT otherwise."""
        if not context_ids or not bound:
            return
        pairs = {(d.key, bid) for d, bid in bound.values()}
        rows = c.execute(
            "SELECT o.key, d.key, p.bindable_id FROM wp3.parameter_instance p JOIN wp3.parameter_definition_version d "
            "ON d.id = p.definition_version_id JOIN wp3.operating_context o ON o.id = p.context_id "
            "WHERE p.context_id = ANY(%s) ORDER BY 1, 2", (context_ids,)).fetchall()
        hit = sorted({f"{dk} at {ok}" for ok, dk, bid in rows if (dk, bid) in pairs})
        if hit:
            raise PortError("GENERATED_VALUE_CONFLICT",
                            f"entered value(s) {', '.join(hit)} would be replaced by generated values; delete them first",
                            details={"values": hit})


def entered_value_conflict(c, svc: ParameterServiceImpl, revision: UUID, context_id: UUID, definition_key: str,
                           bindable_id: UUID) -> None:
    """GENERATED_VALUE_CONFLICT when ``context_id`` is a generated point whose generator sets ``definition_key`` at
    ``bindable_id`` (called by ``ParameterServiceImpl._write``; a value there would compete with the generated one)."""
    row = c.execute("SELECT key, generation FROM wp3.operating_context WHERE id = %s", (context_id,)).fetchone()
    if row is None or row[1] is None:
        return
    for var, co in sorted(row[1]["coordinates"].items()):
        b = co.get("binds")
        if not b or b["definition"] != definition_key:
            continue
        with as_module(c, "peep_wp4a"):                  # PR-S3ENV-012: a stored path that names nothing is not this
            target = resolve_bindable(c, revision, b["path"])    # binding (no 404)
        if target is None:
            # PR-S3ENV-018: the run reads every element's value of this definition at this point as UNKNOWN (the dead
            # binding could have meant any of them), so a value entered here would be accepted and then ignored, and
            # the stored specification could no longer be regenerated over it; refuse it
            raise PortError("GENERATED_VALUE_CONFLICT",
                            f"the generated binding of {definition_key} at {row[0]} ({b['path']}, variable {var}) names "
                            "no element; regenerate the envelope first (send a corrected specification if its binding "
                            "path no longer exists)",
                            details={"context_key": row[0], "definition": definition_key, "variable": var})
        if target == bindable_id:
            raise PortError("GENERATED_VALUE_CONFLICT",
                            f"{definition_key} at {b['path']} is set by generator {row[1]['generator']} at {row[0]} "
                            f"(variable {var}); change the envelope's range instead",
                            details={"context_key": row[0], "definition": definition_key, "variable": var})


def generated_bindings(c, svc: ParameterServiceImpl, revision: UUID, context_ids: list[UUID] | None = None
                       ) -> list[tuple[UUID, str, UUID, str, str]]:
    """(context id, context key, bindable id, bindable kind, quantity identity) of every generated coordinate that binds a
    value, at the generated points ``context_ids`` (None: every generated point of the revision). A stored path that
    names nothing is left out (it binds nothing; the run reads it UNKNOWN, PR-S3ENV-012). For E.9 across bindable kinds
    (PR-S3ENV-017 ii, iii)."""
    rows = c.execute("SELECT id, key, generation FROM wp3.operating_context WHERE design_revision_id = %s "
                     "AND generation IS NOT NULL" + (" AND id = ANY(%s)" if context_ids is not None else "")
                     + " ORDER BY key", (revision, *([list(context_ids)] if context_ids is not None else []))).fetchall()
    out = []
    defs: dict[str, str | None] = {}
    where: dict[str, tuple[UUID, str] | None] = {}
    for cid, ckey, gen in rows:
        for co in gen["coordinates"].values():
            b = co.get("binds")
            if not b:
                continue
            ref = b["definition"] + (f"@{b['version']}" if b.get("version") else "")
            if ref not in defs:
                try:
                    defs[ref] = svc._definition(c, ref, revision).quantity_identity
                except PortError:
                    defs[ref] = None                     # no longer visible: the run reports it; nothing to compare
            if b["path"] not in where:
                try:
                    where[b["path"]] = svc._bindable(c, revision, b["path"])[:2]
                except PortError:
                    where[b["path"]] = None
            if defs[ref] is not None and where[b["path"]] is not None:
                out.append((cid, ckey, *where[b["path"]], defs[ref]))
    return out


def generated_overlap(c, svc: ParameterServiceImpl, revision: UUID, context_id: UUID, quantity_identity: str,
                      bindable_id: UUID, kind: str) -> None:
    """PR-S3ENV-017 (ii): DUPLICATE_QUANTITY_BINDING when an entered value at a generated point would bind the quantity
    identity that the point's generator already sets at an overlapping location under another bindable type (E.9, as
    for two entered values). Called by ``ParameterServiceImpl._write``."""
    here = None
    for _, ckey, bid, k2, qi in generated_bindings(c, svc, revision, [context_id]):
        if qi != quantity_identity or k2 == kind or bid == bindable_id:
            continue
        here = svc._location(c, bindable_id, kind) if here is None else here
        if here & svc._location(c, bid, k2):
            raise PortError("DUPLICATE_QUANTITY_BINDING",
                            f"{quantity_identity} is already set by the envelope generator at an overlapping {k2} at "
                            f"{ckey}", details={"context_key": ckey, "quantity_identity": quantity_identity})


def merge_clash(c, revision: UUID, old_net: UUID, new_net: UUID) -> None:
    """DR-019 / GC-03 (APPROVED) for generated values (PR-S3ENV-011): a binding that merges ``old_net`` into ``new_net``
    is refused with DUPLICATE_QUANTITY_BINDING when, after the merge, one binding would take two values at a point:
    (i) one envelope binds the same definition on both nets (its specification or a generated point's record), or
    (ii) one net carries such a generated binding and the other an entered value of that definition at a generated
    point of that envelope whose record binds it. Called by WP3's merge port (``service.move_net_parameters``) as
    ``peep_wp3`` inside the binding transaction, before the nets are merged. WP4A's tables are read through its port."""
    nets = {old_net, new_net}
    ids: dict[str, UUID | None] = {}

    def net_of(path: str) -> UUID | None:
        if path not in ids:
            with as_module(c, "peep_wp4a"):
                ids[path] = resolve_bindable(c, revision, path)
        return ids[path]

    envs: dict[UUID, dict[str, set[UUID]]] = {}                     # envelope -> definition -> bound nets
    points: dict[UUID, list[tuple[UUID, str, str, UUID]]] = {}       # envelope -> (context, key, definition, net)
    for eid, gen in c.execute("SELECT id, generation FROM wp3.operating_envelope WHERE design_revision_id = %s "
                              "AND generation IS NOT NULL", (revision,)).fetchall():
        for r in gen["spec"]["ranges"].values():
            if r.get("binds") and (n := net_of(r["binds"]["path"])) in nets:
                envs.setdefault(eid, {}).setdefault(r["binds"]["definition"], set()).add(n)
    for cid, ckey, eid, gen in c.execute(
            "SELECT id, key, envelope_id, generation FROM wp3.operating_context WHERE design_revision_id = %s "
            "AND generation IS NOT NULL", (revision,)).fetchall():
        for co in gen["coordinates"].values():
            b = co.get("binds")
            if b and (n := net_of(b["path"])) in nets:
                envs.setdefault(eid, {}).setdefault(b["definition"], set()).add(n)
                points.setdefault(eid, []).append((cid, ckey, b["definition"], n))
    for eid, defs in sorted(envs.items(), key=lambda x: str(x[0])):
        for dkey, bound in sorted(defs.items()):
            if bound == nets:
                raise PortError("DUPLICATE_QUANTITY_BINDING",
                                f"both nets carry generated values of {dkey} (one envelope binds it on each); after the "
                                "merge one binding would take two values per point; binding refused",
                                details={"definition": dkey})
    for eid, rows in points.items():
        for cid, ckey, dkey, n in rows:
            other = (nets - {n}).pop()
            hit = c.execute("SELECT 1 FROM wp3.parameter_instance p JOIN wp3.parameter_definition_version d "
                            "ON d.id = p.definition_version_id WHERE p.context_id = %s AND p.bindable_id = %s "
                            "AND d.key = %s", (cid, other, dkey)).fetchone()
            if hit:
                raise PortError("DUPLICATE_QUANTITY_BINDING",
                                f"{dkey} has an entered value at {ckey} on one net and a generated value on the other; "
                                "after the merge the binding would take two values; binding refused",
                                details={"definition": dkey, "context_key": ckey})
