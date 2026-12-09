"""MOD-07 component library service: registry, manual reviewed entry, curves, status lifecycle (task S3-COMP, DR-066).

Owns schema ``comp`` (role ``peep_wp6``); other modules use ``peep.components.ports``. Tenant knowledge: a library is
per tenant (forced RLS), not revision-scoped.

* **Identity (H.3).** Component = (manufacturer, normalised MPN: upper case, letters and digits only); ordering codes
  map to one component; component revision = (component, spec revision) naming one datasheet record (sha256, retrieval
  date, source URL, revision label — the PDF itself is not stored).
* **Entry (MM-07.02, S3-Q5 a).** Manual entry through the API only. A fact is a value of a vocabulary key in its
  canonical unit (``peep.components.vocabulary``), a designator MIN/TYP/MAX/NOM, typed test conditions and a datasheet
  source with page. Facts and curves are added or deleted while the revision is OPEN; ``lock`` fixes the content and
  its hash (I-10 "component revisions immutable"; database triggers enforce it).
* **Status lifecycle (H.3).** An entered fact or curve is REVIEW_REQUIRED (no review record). On a LOCKED revision a
  human sets VERIFIED_FROM_DATASHEET (an AI actor never; nothing sets it automatically), CHARACTERIZED needs an evidence
  reference, and REVIEW_REQUIRED re-opens a review. ``approve`` sets APPROVED_FOR_DESIGN on a LOCKED, non-FIXTURE
  revision whose facts and curves are all verified or characterised; an approved revision's reviews are not re-opened.
  UNPARSED and EXTRACTED belong to parser/AI extraction, which S3 does not build (S3-Q5 a).
* **Edit check.** Every change raises the revision's ``version``; ``expected_version`` (If-Match ``"comp-<n>"``) is
  compared first (COMPONENT_REVISION_CONFLICT).
"""

from __future__ import annotations

import datetime as _dt
import math
import re
import uuid
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from peep.components import curves as C
from peep.components.vocabulary import DESIGNATORS, TYPES, fact_unit, non_negative
from peep.db.session import unit_of_work
from peep.parameters.units import UnitError, convert
from peep.shared.actors import ActorKind
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

STATUSES = ("REVIEW_REQUIRED", "VERIFIED_FROM_DATASHEET", "CHARACTERIZED")
_TRANSITIONS = {"REVIEW_REQUIRED": {"VERIFIED_FROM_DATASHEET"},
                "VERIFIED_FROM_DATASHEET": {"CHARACTERIZED", "REVIEW_REQUIRED"},
                "CHARACTERIZED": {"REVIEW_REQUIRED"}}
_SHA = re.compile(r"^[0-9a-f]{64}$")


def normalise_code(text: str) -> str:
    """H.3 "normalised MPN": upper case, letters and digits only."""
    out = re.sub(r"[^A-Z0-9]", "", (text or "").upper())
    if not out:
        raise PortError("REQ_SCHEMA_INVALID", f"{text!r} has no letters or digits", details={"field": "mpn"})
    return out


def conditions_of(raw: Any, what: str = "conditions") -> dict[str, Any]:
    """Typed test conditions (H.2): name -> {"value", "unit"} converted to the canonical unit; never free text."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise PortError("REQ_SCHEMA_INVALID", f"{what}: typed conditions are an object name -> {{value, unit}} "
                        "(free text is not accepted, H.2)", details={"field": what})
    out = {}
    for name, q in sorted(raw.items()):
        if not isinstance(q, dict) or set(q) - {"value", "unit"}:
            raise PortError("REQ_SCHEMA_INVALID", f"{what}.{name}: a typed condition is {{\"value\": number, "
                            "\"unit\": text}}", details={"field": f"{what}.{name}"})
        v = C.typed_quantity(name, q.get("value"), q.get("unit"), f"{what}.{name}")
        out[name] = {"value": v, "unit": C.QUANTITIES[name]}
    return out


def source_of(raw: Any, datasheet: UUID, need_page: bool = True) -> dict[str, Any]:
    """H.3 "each spec fact links to the datasheet revision, page, table or figure, and region (bounding box)"."""
    if not isinstance(raw, dict) or set(raw) - {"page", "table", "figure", "region", "note"}:
        raise PortError("REQ_SCHEMA_INVALID", "source: {page, table | figure, region [x0, y0, x1, y1], note}",
                        details={"field": "source"})
    page = raw.get("page")
    if need_page and (not isinstance(page, int) or isinstance(page, bool) or page < 1):
        raise PortError("REQ_SCHEMA_INVALID", "source.page: the datasheet page (a positive integer) is required",
                        details={"field": "source.page"})
    region = raw.get("region")
    if region is not None and (not isinstance(region, list) or len(region) != 4 or not all(C._finite(x) for x in region)):
        raise PortError("REQ_SCHEMA_INVALID", "source.region is [x0, y0, x1, y1]", details={"field": "source.region"})
    for k in ("table", "figure", "note"):
        if raw.get(k) is not None and (not isinstance(raw[k], str) or not 1 <= len(raw[k]) <= 500):
            raise PortError("REQ_SCHEMA_INVALID", f"source.{k} is text", details={"field": f"source.{k}"})
    return {"datasheet": str(datasheet), **{k: v for k, v in sorted(raw.items()) if v is not None}}


@dataclass(frozen=True)
class FactInfo:
    id: UUID
    key: str
    designator: str
    value: float
    unit: str
    conditions: dict[str, Any]
    source: dict[str, Any]
    status: str


@dataclass(frozen=True)
class CurveInfo:
    id: UUID
    key: str
    document: dict[str, Any]
    status: str


@dataclass(frozen=True)
class RevisionInfo:
    id: UUID
    component_id: UUID
    reference: str                     # B.8 "mfr:MPN#spec_revision"
    spec_revision: str
    datasheet: dict[str, Any]
    state: str
    approval: str
    content_hash: str | None
    version: int
    fixture: bool
    component_type: str
    component_class: str
    facts: tuple[FactInfo, ...] = ()
    curves: tuple[CurveInfo, ...] = ()


@dataclass(frozen=True)
class ComponentInfo:
    id: UUID
    manufacturer: str
    mpn: str
    mpn_normalised: str
    component_class: str
    component_type: str
    description: str | None
    fixture: bool
    ordering_codes: tuple[str, ...] = ()
    revisions: tuple[dict[str, Any], ...] = field(default_factory=tuple)


# ---------------------------------------------------------------------- reads shared with the port
def _status_map(c, revision: UUID) -> dict[UUID, str]:
    out: dict[UUID, str] = {}
    for fid, cid, st in c.execute("SELECT spec_fact_id, curve_id, status FROM comp.review WHERE component_revision_id = %s "
                                  "ORDER BY seq", (revision,)).fetchall():
        out[fid or cid] = st
    return out


def load_revision(c, revision: UUID) -> RevisionInfo:
    r = c.execute(
        "SELECT r.id, r.component_id, m.key, k.mpn_normalised, r.spec_revision, d.revision_label, d.sha256, d.retrieved_on, "
        "d.source_url, r.state, r.approval, r.content_hash, r.version, r.fixture, k.component_type, k.component_class, d.id "
        "FROM comp.component_revision r JOIN comp.component k ON k.id = r.component_id JOIN comp.manufacturer m "
        "ON m.id = k.manufacturer_id JOIN comp.datasheet d ON d.id = r.datasheet_id WHERE r.id = %s", (revision,)).fetchone()
    if r is None:
        raise PortError("RESOURCE_NOT_FOUND", f"component revision {revision} not found",
                        details={"kind": "component revision", "id": str(revision)})
    st = _status_map(c, revision)
    facts = tuple(FactInfo(f[0], f[1], f[2], f[3], f[4], f[5], f[6], st.get(f[0], "REVIEW_REQUIRED")) for f in c.execute(
        "SELECT id, key, designator, value, unit, conditions, source FROM comp.spec_fact WHERE component_revision_id = %s "
        "ORDER BY key, designator, conditions_hash", (revision,)).fetchall())
    crv = tuple(CurveInfo(x[0], x[1], x[2], st.get(x[0], "REVIEW_REQUIRED")) for x in c.execute(
        "SELECT id, key, document FROM comp.curve WHERE component_revision_id = %s ORDER BY key, conditions_hash",
        (revision,)).fetchall())
    ds = {"id": str(r[16]), "revision_label": r[5], "sha256": r[6].strip(), "retrieved_on": r[7].isoformat(),
          "source_url": r[8]}
    return RevisionInfo(r[0], r[1], f"{r[2]}:{r[3]}#{r[4]}", r[4], ds, r[9], r[10], r[11] and r[11].strip(), r[12],
                        r[13], r[14], r[15], facts, crv)


def content_document(info: RevisionInfo) -> dict[str, Any]:
    """What the content hash of a component revision covers: identity, datasheet record, facts and curves (values,
    units, designators, conditions, sources). Not the review status or the approval (they change after the lock), and
    no row ids (the datasheet is covered by its record), so the same entry gives the same hash in any tenant."""
    return {"reference": info.reference, "component_class": info.component_class, "component_type": info.component_type,
            "fixture": info.fixture,
            "datasheet": {k: v for k, v in info.datasheet.items() if k != "id"},
            "facts": sorted(({"key": f.key, "designator": f.designator, "value": f.value, "unit": f.unit,
                              "conditions": f.conditions, "source": {k: v for k, v in f.source.items() if k != "datasheet"}}
                             for f in info.facts), key=lambda x: sha256_hex(x)),
            "curves": sorted(({"key": x.key, **x.document,
                               "source": {k: v for k, v in x.document.get("source", {}).items() if k != "datasheet"}}
                              for x in info.curves), key=lambda x: sha256_hex(x))}


def content_hash(info: RevisionInfo) -> str:
    return sha256_hex(content_document(info))


class ComponentLibraryImpl:
    """MM-07.01…07.04 as one service; each operation is one transaction as ``peep_wp6`` for ``tenant_id``."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp6", self.tenant)

    @staticmethod
    def _writer(ctx: CallContext) -> None:
        if ctx.actor.kind == ActorKind.AI:
            raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot write the component library; it may only propose "
                            "(H.3, S3-Q5 a)", details={"status": "WRITE", "actor_kind": "AI"})

    # ------------------------------------------------------------------ registry
    def create_manufacturer(self, ctx: CallContext, key: str, name: str, fixture: bool) -> UUID:
        ctx.with_budget(5).check("create_manufacturer")
        self._writer(ctx)
        with self._uow() as c:
            if c.execute("SELECT 1 FROM comp.manufacturer WHERE key = %s", (key,)).fetchone():
                raise PortError("RESOURCE_EXISTS", f"manufacturer {key} exists", details={"kind": "manufacturer"})
            mid = uuid.uuid4()
            c.execute("INSERT INTO comp.manufacturer (tenant_id, id, key, name, fixture) VALUES (%s,%s,%s,%s,%s)",
                      (self.tenant, mid, key, name, fixture))
            return mid

    def list_manufacturers(self, ctx: CallContext) -> list[dict[str, Any]]:
        ctx.with_budget(5).check("list_manufacturers")
        with self._uow() as c:
            return [{"id": r[0], "key": r[1], "name": r[2], "fixture": r[3]} for r in c.execute(
                "SELECT id, key, name, fixture FROM comp.manufacturer ORDER BY key").fetchall()]

    def create_component(self, ctx: CallContext, manufacturer: str, mpn: str, component_class: str,
                         component_type: str, description: str | None = None) -> UUID:
        ctx.with_budget(5).check("create_component")
        self._writer(ctx)
        if component_type not in TYPES.get(component_class, ()):
            raise PortError("REQ_SCHEMA_INVALID", f"component type {component_type} is not a type of class "
                            f"{component_class} ({', '.join(sorted(TYPES.get(component_class, ())))})",
                            details={"field": "component_type"})
        norm = normalise_code(mpn)
        with self._uow() as c:
            m = c.execute("SELECT id, fixture FROM comp.manufacturer WHERE key = %s", (manufacturer,)).fetchone()
            if m is None:
                raise PortError("RESOURCE_NOT_FOUND", f"manufacturer {manufacturer} not found",
                                details={"kind": "manufacturer", "id": manufacturer})
            if c.execute("SELECT 1 FROM comp.component WHERE manufacturer_id = %s AND mpn_normalised = %s",
                         (m[0], norm)).fetchone() or c.execute(
                    "SELECT 1 FROM comp.ordering_code WHERE manufacturer_id = %s AND code_normalised = %s",
                    (m[0], norm)).fetchone():
                raise PortError("RESOURCE_EXISTS", f"{manufacturer} {mpn} (normalised {norm}) exists",
                                details={"kind": "component"})
            cid = uuid.uuid4()
            c.execute("INSERT INTO comp.component (tenant_id, id, manufacturer_id, mpn, mpn_normalised, component_class, "
                      "component_type, description, fixture) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, cid, m[0], mpn, norm, component_class, component_type, description, m[1]))
            return cid

    def add_ordering_code(self, ctx: CallContext, component: UUID, code: str) -> str:
        ctx.with_budget(5).check("add_ordering_code")
        self._writer(ctx)
        norm = normalise_code(code)
        with self._uow() as c:
            k = c.execute("SELECT manufacturer_id, mpn_normalised FROM comp.component WHERE id = %s", (component,)).fetchone()
            if k is None:
                raise PortError("RESOURCE_NOT_FOUND", f"component {component} not found",
                                details={"kind": "component", "id": str(component)})
            if norm == k[1] or c.execute("SELECT 1 FROM comp.ordering_code WHERE manufacturer_id = %s AND code_normalised = %s",
                                         (k[0], norm)).fetchone() or c.execute(
                    "SELECT 1 FROM comp.component WHERE manufacturer_id = %s AND mpn_normalised = %s", (k[0], norm)).fetchone():
                raise PortError("RESOURCE_EXISTS", f"ordering code {code} (normalised {norm}) already names a component",
                                details={"kind": "ordering code"})
            c.execute("INSERT INTO comp.ordering_code (tenant_id, manufacturer_id, component_id, code, code_normalised) "
                      "VALUES (%s,%s,%s,%s,%s)", (self.tenant, k[0], component, code, norm))
            return norm

    def find(self, ctx: CallContext, manufacturer: str, code: str) -> UUID:
        """The component an MPN or ordering code of ``manufacturer`` names (H.3 aliases)."""
        ctx.with_budget(5).check("find_component")
        norm = normalise_code(code)
        with self._uow() as c:
            r = c.execute("SELECT k.id FROM comp.component k JOIN comp.manufacturer m ON m.id = k.manufacturer_id "
                          "WHERE m.key = %s AND k.mpn_normalised = %s UNION SELECT o.component_id FROM comp.ordering_code o "
                          "JOIN comp.manufacturer m ON m.id = o.manufacturer_id WHERE m.key = %s AND o.code_normalised = %s",
                          (manufacturer, norm, manufacturer, norm)).fetchone()
        if r is None:
            raise PortError("RESOURCE_NOT_FOUND", f"{manufacturer} {code} not found", details={"kind": "component", "id": code})
        return r[0]

    def list_components(self, ctx: CallContext) -> list[ComponentInfo]:
        ctx.with_budget(5).check("list_components")
        with self._uow() as c:
            return [self._component(c, r[0]) for r in c.execute("SELECT id FROM comp.component").fetchall()]

    def get_component(self, ctx: CallContext, component: UUID) -> ComponentInfo:
        ctx.with_budget(5).check("get_component")
        with self._uow() as c:
            return self._component(c, component)

    @staticmethod
    def _component(c, component: UUID) -> ComponentInfo:
        r = c.execute("SELECT k.id, m.key, k.mpn, k.mpn_normalised, k.component_class, k.component_type, k.description, "
                      "k.fixture FROM comp.component k JOIN comp.manufacturer m ON m.id = k.manufacturer_id WHERE k.id = %s",
                      (component,)).fetchone()
        if r is None:
            raise PortError("RESOURCE_NOT_FOUND", f"component {component} not found",
                            details={"kind": "component", "id": str(component)})
        codes = tuple(x[0] for x in c.execute("SELECT code_normalised FROM comp.ordering_code WHERE component_id = %s "
                                              "ORDER BY 1", (component,)).fetchall())
        revs = tuple({"id": x[0], "spec_revision": x[1], "state": x[2], "approval": x[3], "version": x[4]} for x in c.execute(
            "SELECT id, spec_revision, state, approval, version FROM comp.component_revision WHERE component_id = %s "
            "ORDER BY spec_revision", (component,)).fetchall())
        return ComponentInfo(*r, ordering_codes=codes, revisions=revs)

    def create_datasheet(self, ctx: CallContext, component: UUID, revision_label: str, sha256: str,
                         retrieved_on: _dt.date, source_url: str | None) -> UUID:
        ctx.with_budget(5).check("create_datasheet")
        self._writer(ctx)
        if not _SHA.match(sha256 or ""):
            raise PortError("REQ_SCHEMA_INVALID", "sha256: 64 lower-case hex digits of the PDF", details={"field": "sha256"})
        with self._uow() as c:
            k = c.execute("SELECT fixture FROM comp.component WHERE id = %s", (component,)).fetchone()
            if k is None:
                raise PortError("RESOURCE_NOT_FOUND", f"component {component} not found",
                                details={"kind": "component", "id": str(component)})
            if c.execute("SELECT 1 FROM comp.datasheet WHERE component_id = %s AND revision_label = %s",
                         (component, revision_label)).fetchone():
                raise PortError("RESOURCE_EXISTS", f"datasheet {revision_label} exists", details={"kind": "datasheet"})
            did = uuid.uuid4()
            c.execute("INSERT INTO comp.datasheet (tenant_id, id, component_id, revision_label, sha256, retrieved_on, "
                      "source_url, fixture) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, did, component, revision_label, sha256, retrieved_on, source_url, k[0]))
            return did

    def create_revision(self, ctx: CallContext, component: UUID, spec_revision: str, datasheet: UUID) -> UUID:
        ctx.with_budget(5).check("create_component_revision")
        self._writer(ctx)
        with self._uow() as c:
            k = c.execute("SELECT fixture FROM comp.component WHERE id = %s", (component,)).fetchone()
            if k is None:
                raise PortError("RESOURCE_NOT_FOUND", f"component {component} not found",
                                details={"kind": "component", "id": str(component)})
            if not c.execute("SELECT 1 FROM comp.datasheet WHERE id = %s AND component_id = %s",
                             (datasheet, component)).fetchone():
                raise PortError("RESOURCE_NOT_FOUND", f"datasheet {datasheet} of component {component} not found",
                                details={"kind": "datasheet", "id": str(datasheet)})
            if c.execute("SELECT 1 FROM comp.component_revision WHERE component_id = %s AND spec_revision = %s",
                         (component, spec_revision)).fetchone():
                raise PortError("RESOURCE_EXISTS", f"spec revision {spec_revision} exists",
                                details={"kind": "component revision"})
            rid = uuid.uuid4()
            c.execute("INSERT INTO comp.component_revision (tenant_id, id, component_id, spec_revision, datasheet_id, "
                      "fixture, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, rid, component, spec_revision, datasheet, k[0], ctx.actor.id))
            return rid

    def get_revision(self, ctx: CallContext, revision: UUID) -> RevisionInfo:
        ctx.with_budget(5).check("get_component_revision")
        with self._uow() as c:
            return load_revision(c, revision)

    # ------------------------------------------------------------------ entry (OPEN revisions)
    def _claim(self, c, ctx: CallContext, revision: UUID, *, open_only: bool) -> tuple[str, str, UUID, bool, int]:
        # FOR NO KEY UPDATE (PR-S3SEL-002): the claim changes only non-key columns (version, state, approval, …), and
        # this lock does not wait for the FOR KEY SHARE locks that rows referencing the revision hold — such as a
        # running selection's scratch assignments and section D pins, which last for the whole selection
        r = c.execute("SELECT state, approval, datasheet_id, fixture, version FROM comp.component_revision WHERE id = %s "
                      "FOR NO KEY UPDATE", (revision,)).fetchone()
        if r is None:
            raise PortError("RESOURCE_NOT_FOUND", f"component revision {revision} not found",
                            details={"kind": "component revision", "id": str(revision)})
        if ctx.expected_version is not None and ctx.expected_version != r[4]:
            raise PortError("COMPONENT_REVISION_CONFLICT", f"component revision {revision} is at version {r[4]}, the "
                            f"request expected {ctx.expected_version}",
                            details={"current_version": r[4], "expected_version": ctx.expected_version})
        if open_only and r[0] != "OPEN":
            raise PortError("COMPONENT_REVISION_LOCKED", f"component revision {revision} is LOCKED; a correction is a new "
                            "spec revision (H.3)", details={"revision": str(revision)})
        return r

    def _bump(self, c, revision: UUID, extra: str = "", args: tuple = ()) -> int:
        return c.execute(f"UPDATE comp.component_revision SET version = version + 1{extra} WHERE id = %s RETURNING version",
                         (*args, revision)).fetchone()[0]

    def add_fact(self, ctx: CallContext, revision: UUID, key: str, designator: str, value: Any, unit: str | None,
                 conditions: Any, source: Any) -> tuple[UUID, int]:
        """(fact id, new version). The value is converted to the canonical unit of ``key``."""
        ctx.with_budget(5).check("add_spec_fact")
        self._writer(ctx)
        canonical = fact_unit(key)
        if canonical is None:
            raise PortError("FACT_KEY_UNKNOWN", f"spec-fact key {key!r} is not in the vocabulary "
                            "(peep.components.vocabulary)", details={"key": key})
        if designator not in DESIGNATORS:
            raise PortError("REQ_SCHEMA_INVALID", f"designator {designator!r} is not one of {', '.join(DESIGNATORS)}",
                            details={"field": "designator"})
        if not C._finite(value):                   # bool and text are refused too (PR-S3COMP-013)
            raise PortError("REQ_SCHEMA_INVALID", "value: a finite number", details={"field": "value"})
        try:
            v = convert(float(value), unit, canonical)
        except UnitError as e:
            raise PortError("UNIT_DIMENSION_MISMATCH", f"{key} in {unit!r}: {e}",
                            details={"unit": unit, "expected_dimension": canonical or "dimensionless", "definition": key}) from e
        if not math.isfinite(v):                   # finite after conversion too (PR-S3COMP-005)
            raise PortError("REQ_SCHEMA_INVALID", f"value: {key} is not finite in {canonical or 'dimensionless'}",
                            details={"field": "value"})
        if v < 0 and non_negative(key):            # PR-S3COMP-013: e.g. a negative R_th,jc is refused at entry
            raise PortError("PARAM_RANGE_VIOLATION", f"{key} = {v:g} {canonical} is outside its range (>= 0)",
                            details={"definition": key, "value": v, "range": ">= 0"})
        cond = conditions_of(conditions)
        with self._uow() as c:
            st = self._claim(c, ctx, revision, open_only=True)
            src = source_of(source, st[2])
            ch = sha256_hex(cond)
            if c.execute("SELECT 1 FROM comp.spec_fact WHERE component_revision_id = %s AND key = %s AND designator = %s "
                         "AND conditions_hash = %s", (revision, key, designator, ch)).fetchone():
                raise PortError("RESOURCE_EXISTS", f"{key} {designator} at these conditions is already entered",
                                details={"kind": "spec fact"})
            fid = uuid.uuid4()
            c.execute("INSERT INTO comp.spec_fact (tenant_id, id, component_revision_id, key, designator, value, unit, "
                      "conditions, conditions_hash, source, entered_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, fid, revision, key, designator, v, canonical, Jsonb(cond), ch, Jsonb(src), ctx.actor.id))
            return fid, self._bump(c, revision)

    def add_curve(self, ctx: CallContext, revision: UUID, key: str, document: Any) -> tuple[UUID, int]:
        ctx.with_budget(5).check("add_curve")
        self._writer(ctx)
        if not re.match(r"^[a-z][a-z0-9_]{0,63}$", key or ""):
            raise PortError("REQ_SCHEMA_INVALID", "curve key: lower case, digits and _", details={"field": "key"})
        doc = C.normalise(document)
        cond = conditions_of(document.get("conditions"), "conditions")
        with self._uow() as c:
            st = self._claim(c, ctx, revision, open_only=True)
            doc |= {"conditions": cond, "source": source_of(document.get("source"), st[2])}
            ch = sha256_hex({"conditions": cond, "designator": doc["designator"]})
            if c.execute("SELECT 1 FROM comp.curve WHERE component_revision_id = %s AND key = %s AND conditions_hash = %s",
                         (revision, key, ch)).fetchone():
                raise PortError("RESOURCE_EXISTS", f"curve {key} at these conditions is already entered",
                                details={"kind": "curve"})
            cid = uuid.uuid4()
            c.execute("INSERT INTO comp.curve (tenant_id, id, component_revision_id, key, document, conditions_hash, "
                      "entered_by) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, cid, revision, key, Jsonb(doc), ch, ctx.actor.id))
            return cid, self._bump(c, revision)

    def delete_entry(self, ctx: CallContext, revision: UUID, kind: str, entry: UUID) -> int:
        """Delete a fact or curve of an OPEN revision (a correction before the lock)."""
        ctx.with_budget(5).check("delete_component_entry")
        self._writer(ctx)
        table = {"fact": "comp.spec_fact", "curve": "comp.curve"}[kind]
        with self._uow() as c:
            self._claim(c, ctx, revision, open_only=True)
            if not c.execute(f"DELETE FROM {table} WHERE id = %s AND component_revision_id = %s RETURNING id",
                             (entry, revision)).fetchone():
                raise PortError("RESOURCE_NOT_FOUND", f"{kind} {entry} not found in component revision {revision}",
                                details={"kind": kind, "id": str(entry)})
            return self._bump(c, revision)

    def lock(self, ctx: CallContext, revision: UUID) -> RevisionInfo:
        """Fix the content: no fact or curve can be added, deleted or changed afterwards; the content hash is stored."""
        ctx.with_budget(10).check("lock_component_revision")
        self._writer(ctx)
        with self._uow() as c:
            self._claim(c, ctx, revision, open_only=True)
            info = load_revision(c, revision)
            if not info.facts and not info.curves:
                raise PortError("REQ_SCHEMA_INVALID", f"component revision {revision} has no facts or curves to lock",
                                details={"field": "facts"})
            self._bump(c, revision, ", state = 'LOCKED', content_hash = %s, locked_at = now()", (content_hash(info),))
            return load_revision(c, revision)

    # ------------------------------------------------------------------ status lifecycle (LOCKED revisions)
    def review(self, ctx: CallContext, revision: UUID, kind: str, entry: UUID, status: str, note: str | None = None,
               evidence_ref: str | None = None) -> RevisionInfo:
        ctx.with_budget(5).check("review_component_entry")
        if ctx.actor.kind != ActorKind.USER:
            # VERIFIED_FROM_DATASHEET needs an engineer (H.3); no automatic or AI status change
            raise PortError("STATUS_NOT_PERMITTED", f"status {status} is set by a human engineer only (H.3)",
                            details={"status": status, "actor_kind": ctx.actor.kind.value})
        if status not in STATUSES:
            raise PortError("REQ_SCHEMA_INVALID", f"status {status!r} is not one of {', '.join(STATUSES)}",
                            details={"field": "status"})
        with self._uow() as c:
            st = self._claim(c, ctx, revision, open_only=False)
            if st[0] != "LOCKED":
                raise PortError("COMPONENT_REVISION_OPEN", f"component revision {revision} is OPEN: lock it before the "
                                "review, so the reviewed content cannot change", details={"revision": str(revision)})
            if st[1] == "APPROVED_FOR_DESIGN":
                raise PortError("STATUS_NOT_PERMITTED", f"component revision {revision} is APPROVED_FOR_DESIGN; a "
                                "changed review needs a new spec revision", details={"status": status,
                                                                                     "actor_kind": ctx.actor.kind.value})
            info = load_revision(c, revision)
            items = {f.id: f for f in info.facts} if kind == "fact" else {x.id: x for x in info.curves}
            item = items.get(entry)
            if item is None:
                raise PortError("RESOURCE_NOT_FOUND", f"{kind} {entry} not found in component revision {revision}",
                                details={"kind": kind, "id": str(entry)})
            if status not in _TRANSITIONS[item.status]:
                raise PortError("STATUS_NOT_PERMITTED", f"{item.status} -> {status} is not a transition of the H.3 "
                                "lifecycle", details={"status": status, "actor_kind": ctx.actor.kind.value})
            if status == "CHARACTERIZED" and not evidence_ref:
                raise PortError("REQ_SCHEMA_INVALID", "CHARACTERIZED needs evidence_ref (lab measurement, H.3)",
                                details={"field": "evidence_ref"})
            c.execute("INSERT INTO comp.review (tenant_id, id, component_revision_id, spec_fact_id, curve_id, status, actor_id, "
                      "actor_kind, note, evidence_ref) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, uuid.uuid4(), revision, entry if kind == "fact" else None,
                       entry if kind == "curve" else None, status, ctx.actor.id, ctx.actor.kind.value, note, evidence_ref))
            self._bump(c, revision)
            return load_revision(c, revision)

    def approve(self, ctx: CallContext, revision: UUID) -> RevisionInfo:
        """APPROVED_FOR_DESIGN (H.3): LOCKED, not FIXTURE, every fact and curve verified or characterised."""
        ctx.with_budget(5).check("approve_component_revision")
        if ctx.actor.kind != ActorKind.USER:
            raise PortError("STATUS_NOT_PERMITTED", "APPROVED_FOR_DESIGN is set by a human engineer only (H.3)",
                            details={"status": "APPROVED_FOR_DESIGN", "actor_kind": ctx.actor.kind.value})
        with self._uow() as c:
            st = self._claim(c, ctx, revision, open_only=False)
            if st[0] != "LOCKED":
                raise PortError("COMPONENT_REVISION_OPEN", f"component revision {revision} is OPEN",
                                details={"revision": str(revision)})
            if st[3]:
                raise PortError("STATUS_NOT_PERMITTED", "FIXTURE data is never APPROVED_FOR_DESIGN (DR-066)",
                                details={"status": "APPROVED_FOR_DESIGN", "actor_kind": ctx.actor.kind.value})
            if st[1] == "APPROVED_FOR_DESIGN":
                return load_revision(c, revision)
            info = load_revision(c, revision)
            pending = [f"{f.key} {f.designator}" for f in info.facts if f.status == "REVIEW_REQUIRED"] + \
                      [f"curve {x.key}" for x in info.curves if x.status == "REVIEW_REQUIRED"]
            if pending:
                raise PortError("STATUS_NOT_PERMITTED", "every fact and curve must be VERIFIED_FROM_DATASHEET or "
                                f"CHARACTERIZED first; still REVIEW_REQUIRED: {', '.join(pending)}",
                                details={"status": "APPROVED_FOR_DESIGN", "actor_kind": ctx.actor.kind.value})
            self._bump(c, revision, ", approval = 'APPROVED_FOR_DESIGN', approved_by = %s, approved_at = now()",
                       (ctx.actor.id,))
            return load_revision(c, revision)
