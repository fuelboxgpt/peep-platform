"""MOD-07 component library, MM-05.09 assignment and topology rule-instance routes (task S3-COMP, DR-066; NEW routes,
PROPOSED). API only (no UI screens in this task).

Library (tenant knowledge, not revision content): manufacturers, components, ordering codes, datasheet records,
component revisions with facts and curves, lock, reviews (H.3 status lifecycle), approval, curve evaluation (D.8).
Edits of a component revision carry ``If-Match: "comp-<version>"`` (absent or * = no check) and answer with the new
version as ``ETag``. Assignments and rule instances are DRAFT edits of a design revision with the N-115 If-Match check
(``"rev-<n>"``), refused on a frozen revision.
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response

from peep.analysis.rule_instances import RuleInstanceInfo, RuleInstanceServiceImpl
from peep.api.deps import PageDep, RevisionWriteDep, Session, SessionDep, edited, paginate
from peep.api.models_components import (
    AssignmentIn,
    AssignmentList,
    AssignmentOut,
    ComponentIn,
    ComponentOut,
    ComponentPage,
    ComponentRevisionOut,
    ComponentRevisionSummary,
    CurveIn,
    CurveOut,
    CurvePointIn,
    CurvePointOut,
    DatasheetIn,
    EntryOut,
    FactIn,
    FactOut,
    IdOut,
    ManufacturerIn,
    ManufacturerList,
    ManufacturerOut,
    OrderingCodeIn,
    OrderingCodeOut,
    ReviewIn,
    RevisionIn,
    RuleInstanceIn,
    RuleInstanceList,
    RuleInstanceOut,
)
from peep.components import curves as C
from peep.components.service import ComponentInfo, ComponentLibraryImpl, RevisionInfo
from peep.design_model.assignments import AssignmentInfo, AssignmentServiceImpl
from peep.shared.errors import PortError

router = APIRouter(tags=["components"])
_CETAG = re.compile(r'^"comp-([1-9][0-9]{0,17})"$')


def comp_etag(version: int) -> str:
    return f'"comp-{version}"'


def comp_if_match(value: Annotated[str | None, Header(
        alias="If-Match", description='The component revision ETag last read, e.g. "comp-3". A stale value is 409 '
        'COMPONENT_REVISION_CONFLICT; absent or * means no check (NEW, S3-COMP).')] = None) -> int | None:
    if value is None or value.strip() == "*":
        return None
    m = _CETAG.match(value.strip())
    if not m:
        raise PortError("REQ_SCHEMA_INVALID", 'If-Match must be one component revision ETag such as "comp-3"',
                        details={"field": "If-Match"})
    return int(m.group(1))


def comp_write(s: SessionDep, expected: Annotated[int | None, Depends(comp_if_match)]) -> Session:
    return replace(s, ctx=replace(s.ctx, expected_version=expected))


CompWriteDep = Annotated[Session, Depends(comp_write)]


def _lib(s: Session) -> ComponentLibraryImpl:
    return ComponentLibraryImpl(s.conn, s.tenant)


def _cout(c: ComponentInfo) -> ComponentOut:
    return ComponentOut(id=c.id, manufacturer=c.manufacturer, mpn=c.mpn, mpn_normalised=c.mpn_normalised,
                        component_class=c.component_class, component_type=c.component_type, description=c.description,
                        fixture=c.fixture, ordering_codes=list(c.ordering_codes),
                        revisions=[ComponentRevisionSummary(**r) for r in c.revisions])


def _rout(r: RevisionInfo, response: Response | None = None) -> ComponentRevisionOut:
    if response is not None:
        response.headers["ETag"] = comp_etag(r.version)
    return ComponentRevisionOut(
        id=r.id, component_id=r.component_id, reference=r.reference, spec_revision=r.spec_revision, datasheet=r.datasheet,
        state=r.state, approval=r.approval, content_hash=r.content_hash, version=r.version, fixture=r.fixture,
        component_type=r.component_type, component_class=r.component_class,
        facts=[FactOut(**f.__dict__) for f in r.facts], curves=[CurveOut(**x.__dict__) for x in r.curves])


# ------------------------------------------------------------------ registry
@router.post("/component-manufacturers", status_code=201, response_model=IdOut,
             summary="Create a manufacturer (NEW, S3-COMP; FIXTURE manufacturers are labelled)")
def create_manufacturer(body: ManufacturerIn, s: SessionDep) -> IdOut:
    return IdOut(id=_lib(s).create_manufacturer(s.ctx, body.key, body.name, body.fixture))


@router.get("/component-manufacturers", response_model=ManufacturerList, summary="List manufacturers (NEW, S3-COMP)")
def list_manufacturers(s: SessionDep) -> ManufacturerList:
    return ManufacturerList(items=[ManufacturerOut(**m) for m in _lib(s).list_manufacturers(s.ctx)])


@router.post("/components", status_code=201, response_model=ComponentOut,
             summary="Create a component = manufacturer + normalised MPN (NEW, S3-COMP; H.3)")
def create_component(body: ComponentIn, s: SessionDep) -> ComponentOut:
    lib = _lib(s)
    cid = lib.create_component(s.ctx, body.manufacturer, body.mpn, body.component_class, body.component_type,
                               body.description)
    return _cout(lib.get_component(s.ctx, cid))


@router.get("/components", response_model=ComponentPage, summary="List components (NEW, S3-COMP)")
def list_components(p: PageDep, s: SessionDep) -> ComponentPage:
    items, nxt = paginate(_lib(s).list_components(s.ctx), lambda c: (c.manufacturer, c.mpn_normalised), p)
    return ComponentPage(items=[_cout(c) for c in items], next_cursor=nxt)


@router.get("/components:find", response_model=ComponentOut,
            summary="Find a component by MPN or ordering code (NEW, S3-COMP; H.3 aliases)")
def find_component(s: SessionDep, manufacturer: Annotated[str, Query(min_length=2)],
                   code: Annotated[str, Query(min_length=1)]) -> ComponentOut:
    lib = _lib(s)
    return _cout(lib.get_component(s.ctx, lib.find(s.ctx, manufacturer, code)))


@router.get("/components/{component_id}", response_model=ComponentOut, summary="Read a component (NEW, S3-COMP)")
def get_component(component_id: UUID, s: SessionDep) -> ComponentOut:
    return _cout(_lib(s).get_component(s.ctx, component_id))


@router.post("/components/{component_id}/ordering-codes", status_code=201, response_model=OrderingCodeOut,
             summary="Add an ordering-code alias (NEW, S3-COMP; H.3)")
def add_ordering_code(component_id: UUID, body: OrderingCodeIn, s: SessionDep) -> OrderingCodeOut:
    return OrderingCodeOut(component_id=component_id, code_normalised=_lib(s).add_ordering_code(s.ctx, component_id,
                                                                                                  body.code))


@router.post("/components/{component_id}/datasheets", status_code=201, response_model=IdOut,
             summary="Record a datasheet revision: sha256, retrieval date, source URL (NEW, S3-COMP; H.3)")
def create_datasheet(component_id: UUID, body: DatasheetIn, s: SessionDep) -> IdOut:
    return IdOut(id=_lib(s).create_datasheet(s.ctx, component_id, body.revision_label, body.sha256, body.retrieved_on,
                                             body.source_url))


@router.post("/components/{component_id}/revisions", status_code=201, response_model=ComponentRevisionOut,
             summary="Create a component revision = component + spec revision, OPEN for entry (NEW, S3-COMP; H.3)")
def create_revision(component_id: UUID, body: RevisionIn, s: SessionDep, response: Response) -> ComponentRevisionOut:
    lib = _lib(s)
    rid = lib.create_revision(s.ctx, component_id, body.spec_revision, body.datasheet_id)
    return _rout(lib.get_revision(s.ctx, rid), response)


@router.get("/component-revisions/{revision_id}", response_model=ComponentRevisionOut,
            summary="Read a component revision with its facts, curves and their status (NEW, S3-COMP)")
def get_revision(revision_id: UUID, s: SessionDep, response: Response) -> ComponentRevisionOut:
    return _rout(_lib(s).get_revision(s.ctx, revision_id), response)


# ------------------------------------------------------------------ entry and lifecycle
def _entry(response: Response, eid: UUID, version: int) -> EntryOut:
    response.headers["ETag"] = comp_etag(version)
    return EntryOut(id=eid, version=version)


@router.post("/component-revisions/{revision_id}/facts", status_code=201, response_model=EntryOut,
             summary="Enter a spec fact with typed conditions and its datasheet source; status REVIEW_REQUIRED "
                     "(NEW, S3-COMP; H.2, H.3, S3-Q5 a)")
def add_fact(revision_id: UUID, body: FactIn, s: CompWriteDep, response: Response) -> EntryOut:
    fid, v = _lib(s).add_fact(s.ctx, revision_id, body.key, body.designator, body.value, body.unit,
                              {k: q.model_dump() for k, q in body.conditions.items()}, body.source)
    return _entry(response, fid, v)


@router.delete("/component-revisions/{revision_id}/facts/{fact_id}", status_code=204,
               summary="Delete a fact of an OPEN component revision (NEW, S3-COMP)")
def delete_fact(revision_id: UUID, fact_id: UUID, s: CompWriteDep, response: Response) -> Response:
    v = _lib(s).delete_entry(s.ctx, revision_id, "fact", fact_id)
    return Response(status_code=204, headers={"ETag": comp_etag(v)})


@router.post("/component-revisions/{revision_id}/curves", status_code=201, response_model=EntryOut,
             summary="Enter a curve with typed axes, interpolation and extrapolation policy (NEW, S3-COMP; D.8)")
def add_curve(revision_id: UUID, body: CurveIn, s: CompWriteDep, response: Response) -> EntryOut:
    cid, v = _lib(s).add_curve(s.ctx, revision_id, body.key, body.curve)
    return _entry(response, cid, v)


@router.delete("/component-revisions/{revision_id}/curves/{curve_id}", status_code=204,
               summary="Delete a curve of an OPEN component revision (NEW, S3-COMP)")
def delete_curve(revision_id: UUID, curve_id: UUID, s: CompWriteDep) -> Response:
    v = _lib(s).delete_entry(s.ctx, revision_id, "curve", curve_id)
    return Response(status_code=204, headers={"ETag": comp_etag(v)})


@router.post("/component-revisions/{revision_id}:lock", response_model=ComponentRevisionOut,
             summary="Lock a component revision: content fixed and hashed (NEW, S3-COMP; I-10)")
def lock_revision(revision_id: UUID, s: CompWriteDep, response: Response) -> ComponentRevisionOut:
    return _rout(_lib(s).lock(s.ctx, revision_id), response)


@router.post("/component-revisions/{revision_id}/reviews", response_model=ComponentRevisionOut,
             summary="Change the H.3 status of a fact or curve of a LOCKED revision; human only (NEW, S3-COMP)")
def review(revision_id: UUID, body: ReviewIn, s: CompWriteDep, response: Response) -> ComponentRevisionOut:
    return _rout(_lib(s).review(s.ctx, revision_id, body.target_kind, body.target_id, body.status, body.note,
                                body.evidence_ref), response)


@router.post("/component-revisions/{revision_id}:approve", response_model=ComponentRevisionOut,
             summary="APPROVED_FOR_DESIGN: locked, verified, not FIXTURE; human only (NEW, S3-COMP; H.3)")
def approve(revision_id: UUID, s: CompWriteDep, response: Response) -> ComponentRevisionOut:
    return _rout(_lib(s).approve(s.ctx, revision_id), response)


@router.post("/component-revisions/{revision_id}/curves/{curve_id}:evaluate", response_model=CurvePointOut,
             summary="Evaluate a curve at a typed point; outside the grid OUT_OF_MODEL_RANGE (NEW, S3-COMP; D.8)")
def evaluate_curve(revision_id: UUID, curve_id: UUID, body: CurvePointIn, s: SessionDep) -> CurvePointOut:
    info = _lib(s).get_revision(s.ctx, revision_id)
    doc = next((x.document for x in info.curves if x.id == curve_id), None)
    if doc is None:
        raise PortError("RESOURCE_NOT_FOUND", f"curve {curve_id} not found in component revision {revision_id}",
                        details={"kind": "curve", "id": str(curve_id)})
    point = {n: C.typed_quantity(n, q.value, q.unit, f"point.{n}") for n, q in body.point.items()}
    r = C.evaluate(doc, point)
    return CurvePointOut(value=r.value, unit=doc["value"]["unit"], status=r.status, note=r.note)


# ------------------------------------------------------------------ MM-05.09 assignments (design revision content)
def _aout(a: AssignmentInfo) -> AssignmentOut:
    return AssignmentOut(**a.__dict__)


@router.get("/revisions/{revision_id}/component-assignments", response_model=AssignmentList, tags=["assignments"],
            summary="List the component assignments of a revision (NEW, S3-COMP; MM-05.09)")
def list_assignments(revision_id: UUID, s: SessionDep) -> AssignmentList:
    return AssignmentList(items=[_aout(a) for a in AssignmentServiceImpl(s.conn, s.tenant).list(s.ctx, revision_id)])


@router.put("/revisions/{revision_id}/component-assignments", response_model=AssignmentOut, tags=["assignments"],
            summary="Assign a locked component revision to a position with a multiplicity; pins lockfile section D "
                    "(NEW, S3-COMP; MM-05.09, OD-08 a)")
def assign(revision_id: UUID, body: AssignmentIn, s: RevisionWriteDep, response: Response) -> AssignmentOut:
    with edited(response, revision_id):
        a = AssignmentServiceImpl(s.conn, s.tenant).assign(s.ctx, revision_id, body.path, body.component_revision_id,
                                                           body.multiplicity)
    return _aout(a)


@router.delete("/revisions/{revision_id}/component-assignments", status_code=204, tags=["assignments"],
               summary="Remove the component assignment of a position (NEW, S3-COMP)")
def unassign(revision_id: UUID, s: RevisionWriteDep, response: Response,
             path: Annotated[str, Query(min_length=1)]) -> Response:
    with edited(response, revision_id):
        AssignmentServiceImpl(s.conn, s.tenant).unassign(s.ctx, revision_id, path)
    response.status_code = 204
    return response


# ------------------------------------------------------------------ OBJECT-scoped topology rule instances (P-16)
def _iout(i: RuleInstanceInfo) -> RuleInstanceOut:
    return RuleInstanceOut(**i.__dict__)


@router.get("/revisions/{revision_id}/rule-instances", response_model=RuleInstanceList, tags=["assignments"],
            summary="List the topology rule instances on design objects (NEW, S3-COMP; P-16)")
def list_rule_instances(revision_id: UUID, s: SessionDep) -> RuleInstanceList:
    return RuleInstanceList(items=[_iout(i) for i in RuleInstanceServiceImpl(s.conn, s.tenant).list(s.ctx, revision_id)])


@router.post("/revisions/{revision_id}/rule-instances", status_code=201, response_model=RuleInstanceList,
             tags=["assignments"],
             summary="Instantiate an OBJECT-scoped topology rule (e.g. TC-03) on every selected object of a stage "
                     "(NEW, S3-COMP; P-16, OI-070)")
def instantiate_rule(revision_id: UUID, body: RuleInstanceIn, s: RevisionWriteDep, response: Response) -> RuleInstanceList:
    with edited(response, revision_id):
        items = RuleInstanceServiceImpl(s.conn, s.tenant).instantiate(s.ctx, revision_id, body.stage_path,
                                                                      body.constraint_key)
    return RuleInstanceList(items=[_iout(i) for i in items])


@router.delete("/revisions/{revision_id}/rule-instances", status_code=204, tags=["assignments"],
               summary="Remove the instances of a topology rule at a stage (NEW, S3-COMP)")
def delete_rule_instances(revision_id: UUID, s: RevisionWriteDep, response: Response,
                          stage_path: Annotated[str, Query(min_length=1)],
                          constraint_key: Annotated[str, Query(min_length=1)]) -> Response:
    with edited(response, revision_id):
        RuleInstanceServiceImpl(s.conn, s.tenant).delete(s.ctx, revision_id, stage_path, constraint_key)
    response.status_code = 204
    return response
