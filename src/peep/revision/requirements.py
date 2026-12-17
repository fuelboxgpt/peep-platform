"""Requirements of a design revision (task S2-RUN-a; FR-REQ-002 subset, DR-057).

A requirement is CONTENT of the design revision (snapshot model A, REV §8.2): kind REQUIREMENT_REVISION, owned by WP2 as
S1 §6.2 assigns it (Rev 3.0 names MOD-03 as owner: discrepancy S2R-N-01). Fields: key (``REQ-…``), statement, rationale,
priority, acceptance criterion, verification method, source, and the quantity — a relation (MIN, MAX, NOMINAL, RANGE,
NONE) with a value or an interval and its unit. A quantitative requirement whose value is not yet known is entered with
an ``unknown_reason`` instead of a value (WF-02 step 5): UNKNOWN is never defaulted.

Errors: no source → REQ_SOURCE_REQUIRED; a unit the unit library cannot read → UNIT_AMBIGUOUS (Rev 3.0 MOD-03); a
quantity that does not fit its relation → REQ_SCHEMA_INVALID; a key already used in the revision → RESOURCE_EXISTS.
Every write is a DRAFT edit with the N-115 version check; an AI actor may not write (N-01). Deleting a requirement also
removes its allocations and their constraint instances through WP5's allocation port (module ownership).
"""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg

from peep.db.session import as_module, unit_of_work
from peep.parameters.units import UnitError, parse_unit
from peep.revision import state_port as wp2
from peep.shared.actors import ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError

KEY = re.compile(r"^REQ-[A-Z0-9][A-Z0-9_.-]{0,62}$")
RELATIONS = ("MIN", "MAX", "NOMINAL", "RANGE", "NONE")
VERIFICATION = ("ANALYSIS", "SIMULATION", "TEST", "INSPECTION", "DEMONSTRATION")
FIELDS = ("key", "statement", "rationale", "priority", "acceptance_criterion", "verification_method", "source",
          "relation", "value", "lo", "hi", "unit", "unknown_reason")
_COLS = ", ".join(FIELDS)


@dataclass(frozen=True)
class Requirement:
    id: UUID
    key: str
    statement: str
    rationale: str | None
    priority: str | None
    acceptance_criterion: str | None
    verification_method: str
    source: str
    relation: str
    value: float | None
    lo: float | None
    hi: float | None
    unit: str | None
    unknown_reason: str | None

    @property
    def unknown(self) -> bool:
        return self.unknown_reason is not None


def _same(v: Any) -> Any:
    """A field value for comparison: numbers as floats (the database returns Decimal)."""
    return float(v) if isinstance(v, int | float | Decimal) and not isinstance(v, bool) else v


def _num(v: Any) -> float | None:
    return None if v is None else float(v)


def _row(r) -> Requirement:
    return Requirement(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], _num(r[9]), _num(r[10]), _num(r[11]),
                       r[12], r[13])


def validate(d: dict[str, Any]) -> dict[str, Any]:
    """Check one requirement's fields (all of FIELDS present, absent ones None); return them normalised."""
    out = {k: d.get(k) for k in FIELDS}
    for k in ("statement", "rationale", "priority", "acceptance_criterion", "source", "unknown_reason"):
        if isinstance(out[k], str):
            out[k] = out[k].strip() or None
    if isinstance(out["unit"], str):
        out["unit"] = out["unit"].strip()                        # "" is dimensionless, as in the definitions
    if not isinstance(out["key"], str) or not KEY.match(out["key"]):
        raise PortError("REQ_SCHEMA_INVALID", f"requirement key {out['key']!r} must match REQ-… (upper case, digits, _.-)")
    if not out["statement"]:
        raise PortError("REQ_SCHEMA_INVALID", "a requirement needs a statement")
    if not out["source"]:
        raise PortError("REQ_SOURCE_REQUIRED", f"requirement {out['key']} needs a source (document, clause, customer)",
                        details={"key": out["key"]})
    if out["verification_method"] not in VERIFICATION:
        raise PortError("REQ_SCHEMA_INVALID", f"verification method must be one of {', '.join(VERIFICATION)}")
    rel = out["relation"]
    if rel not in RELATIONS:
        raise PortError("REQ_SCHEMA_INVALID", f"relation must be one of {', '.join(RELATIONS)}")
    for k in ("value", "lo", "hi"):
        v = out[k]
        if v is None:
            continue
        try:                                                       # huge ints overflow float (PR-S2RUNA-003)
            finite = not isinstance(v, bool) and isinstance(v, int | float | Decimal) and math.isfinite(float(v))
        except (OverflowError, ValueError):
            finite = False
        if not finite:
            raise PortError("REQ_SCHEMA_INVALID", f"{k} must be a finite number")
    if out["unit"] is not None:
        try:
            parse_unit(out["unit"])
        except UnitError as e:
            raise PortError("UNIT_AMBIGUOUS", f"unit {out['unit']!r} of {out['key']} is not one the unit library "
                            "reads unambiguously; it is never guessed", details={"unit": out["unit"]}) from e
    has_val, has_iv = out["value"] is not None, out["lo"] is not None or out["hi"] is not None
    reason = out["unknown_reason"]
    if rel == "NONE":
        if has_val or has_iv or out["unit"] is not None or reason:
            raise PortError("REQ_SCHEMA_INVALID", "a requirement with relation NONE has no value, unit or unknown reason")
    elif rel == "RANGE":
        if has_val:
            raise PortError("REQ_SCHEMA_INVALID", "a RANGE requirement gives lo and hi, not value")
        if reason is None and (out["lo"] is None or out["hi"] is None or out["unit"] is None or out["lo"] > out["hi"]):
            raise PortError("REQ_SCHEMA_INVALID", "a RANGE requirement needs lo ≤ hi and a unit, or an unknown reason")
        if reason is not None and has_iv:
            raise PortError("REQ_SCHEMA_INVALID", "an UNKNOWN requirement carries a reason instead of a value")
    else:
        if has_iv:
            raise PortError("REQ_SCHEMA_INVALID", f"a {rel} requirement gives value, not lo or hi")
        if reason is None and (not has_val or out["unit"] is None):
            raise PortError("REQ_SCHEMA_INVALID", f"a {rel} requirement needs a value and a unit, or an unknown reason")
        if reason is not None and has_val:
            raise PortError("REQ_SCHEMA_INVALID", "an UNKNOWN requirement carries a reason instead of a value")
    return out


class RequirementServiceImpl:
    """WP2's requirement service. Role ``peep_wp2``; WP5's allocations only through its allocation port."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp2", self.tenant)

    # ------------------------------------------------------------------ reads
    def list(self, ctx: CallContext, revision: UUID) -> list[Requirement]:
        ctx.with_budget(5).check("list_requirements")
        with self._uow() as c:
            self._visible(c, revision)
            return list_requirements(c, revision)

    def get(self, ctx: CallContext, revision: UUID, key: str) -> Requirement:
        ctx.with_budget(5).check("get_requirement")
        with self._uow() as c:
            self._visible(c, revision)
            return self._one(c, revision, key)

    # ------------------------------------------------------------------ writes
    def create(self, ctx: CallContext, revision: UUID, fields: dict[str, Any]) -> Requirement:
        ctx.with_budget(10).check("create_requirement")
        self._human(ctx)
        d = validate(fields)
        from peep.revision import trace
        with self._uow() as c:
            self._editable(c, revision, ctx)
            trace.require_author(c, self.tenant, revision, ctx.actor.id, "writing a requirement")     # A-24
            if c.execute("SELECT 1 FROM req.requirement WHERE design_revision_id = %s AND key = %s",
                         (revision, d["key"])).fetchone():
                raise PortError("RESOURCE_EXISTS", f"requirement {d['key']} already exists in this revision")
            rid = uuid.uuid4()
            c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                      "design_revision_id) VALUES (%s,%s,'REQUIREMENT_REVISION',true,'CONTENT',%s)",
                      (self.tenant, rid, revision))
            c.execute(f"INSERT INTO req.requirement (tenant_id, id, design_revision_id, {_COLS}) VALUES "
                      f"(%s,%s,%s,{', '.join(['%s'] * len(FIELDS))})", (self.tenant, rid, revision, *[d[k] for k in FIELDS]))
            trace.record_created(c, self.tenant, revision, "REQUIREMENT_REVISION", rid, ctx.actor.id)   # A-02
            return self._one(c, revision, d["key"])

    def update(self, ctx: CallContext, revision: UUID, key: str, fields: dict[str, Any]) -> Requirement:
        """Replace every field but the key (a key change is delete and create, so allocations are re-made)."""
        ctx.with_budget(10).check("update_requirement")
        self._human(ctx)
        if fields.get("key") not in (None, key):                   # PR-S2RUNA-009: no silent key change
            raise PortError("REQ_SCHEMA_INVALID", f"the body key {fields['key']!r} differs from {key}; a key change "
                            "is delete and create")
        d = validate({**fields, "key": key})
        from peep.revision import trace
        with self._uow() as c:
            self._editable(c, revision, ctx)
            trace.require_author(c, self.tenant, revision, ctx.actor.id, "writing a requirement")     # A-24
            cur = self._one(c, revision, key)
            before = trace.fingerprint(c, revision, "REQUIREMENT_REVISION", cur.id)
            from peep.analysis import allocations as wp5_alloc
            reads = ("relation", "value", "lo", "hi", "unit", "unknown_reason")       # what a run reads of it
            if any(_same(getattr(cur, k)) != _same(d[k]) for k in reads):
                # PR-S2ST-015: the requirement stands in for a locked entered value; its value is locked with it
                with as_module(c, "peep_wp5"):
                    wp5_alloc.check_requirement_lock(c, revision, cur, "changing the value of")
            sets = ", ".join(f"{k} = %s" for k in FIELDS if k != "key")
            c.execute(f"UPDATE req.requirement SET {sets} WHERE id = %s",
                      (*[d[k] for k in FIELDS if k != "key"], cur.id))
            new = self._one(c, revision, key)
            # PH-05 (ADR-089 §4; ADR-092 §2.2): a changed requirement marks its downstream trace links suspect and names
            # its changer as an author (MOD-14's port); an unchanged PUT records nothing
            trace.record_item_change(c, self.tenant, revision, "REQUIREMENT_REVISION", cur.id, ctx.actor.id, before)
            # a value allocated to an input obeys that input's validity range (PR-S2ST-003): WP5's port decides
            with as_module(c, "peep_wp5"):
                wp5_alloc.check_requirement_ranges(c, revision, new)
            return new

    def delete(self, ctx: CallContext, revision: UUID, key: str) -> int:
        """Delete the requirement and, through WP5's port, its allocations and constraint instances; returns how many
        allocations went with it."""
        from peep.analysis import allocations as wp5_alloc

        ctx.with_budget(10).check("delete_requirement")
        self._human(ctx)
        from peep.revision import trace
        with self._uow() as c:
            self._editable(c, revision, ctx)
            trace.require_author(c, self.tenant, revision, ctx.actor.id, "deleting a requirement")      # A-30
            cur = self._one(c, revision, key)
            # Mode B: deleting an end of a suspect link re-traces it — the requirement's own links and the links of the
            # assumptions of use that go with it (review R2 FND-014 a; A-27); the records come before the delete
            from peep.revision import assumptions
            ends = [cur.id] + [a.id for a in assumptions.list_for_revision(c, revision) if a.requirement_id == cur.id]
            retraced = trace.check_retrace(c, self.tenant, revision, ctx.actor.id, item_ids=ends, what="delete an end of")
            trace.record_retrace(c, self.tenant, revision, ctx, retraced)
            with as_module(c, "peep_wp5"):
                wp5_alloc.check_requirement_lock(c, revision, cur, "deleting")      # PR-S2ST-015
                n = wp5_alloc.remove_for_requirement(c, revision, cur.id)
            c.execute("DELETE FROM req.requirement WHERE id = %s", (cur.id,))
            return n

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _human(ctx: CallContext) -> None:
        if ctx.actor.kind == ActorKind.AI:                       # N-01
            raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot change requirements; it may only propose")

    @staticmethod
    def _visible(c, revision: UUID) -> None:
        if wp2.revision_state(c, revision) is None:
            raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")

    @staticmethod
    def _editable(c, revision: UUID, ctx: CallContext) -> None:
        wp2.require_draft(c, revision)
        wp2.claim_edit(c, revision, ctx.expected_version)       # N-115 edit check

    @staticmethod
    def _one(c, revision: UUID, key: str) -> Requirement:
        r = c.execute(f"SELECT id, {_COLS} FROM req.requirement WHERE design_revision_id = %s AND key = %s",
                      (revision, key)).fetchone()
        if r is None:
            raise PortError("RESOURCE_NOT_FOUND", f"requirement {key} not found in this revision")
        return _row(r)


# ---------------------------------------------------------------------- WP2's requirement port (other modules)
def list_requirements(c, revision: UUID) -> list[Requirement]:
    """Requirements of the revision by key. Call as ``peep_wp2`` (other modules through ``as_module``)."""
    return [_row(r) for r in c.execute(f"SELECT id, {_COLS} FROM req.requirement WHERE design_revision_id = %s "
                                       "ORDER BY key", (revision,)).fetchall()]


def requirement_by_id(c, revision: UUID, rid: UUID) -> Requirement | None:
    r = c.execute(f"SELECT id, {_COLS} FROM req.requirement WHERE design_revision_id = %s AND id = %s",
                  (revision, rid)).fetchone()
    return None if r is None else _row(r)


def requirement_by_key(c, revision: UUID, key: str) -> Requirement | None:
    r = c.execute(f"SELECT id, {_COLS} FROM req.requirement WHERE design_revision_id = %s AND key = %s",
                  (revision, key)).fetchone()
    return None if r is None else _row(r)


def serialise(c, revision: UUID) -> list[dict[str, Any]]:
    """Requirements by key for the content hash (no revision-row UUIDs)."""
    return [{k: getattr(r, k) for k in FIELDS} for r in list_requirements(c, revision)]
