"""MOD-08 BOM engineering, component lifecycle and sourcing routes (task S6-BOM, ADR-106, ADR-107; NEW routes, PROPOSED;
owner A-71: kinds ENGINEERING / PROTOTYPE now, RELEASED at release, CSV export only).

A BOM is content of its design revision: writes are DRAFT edits with the N-115 If-Match check (``"rev-<n>"``), refused
on a frozen revision (REVISION_FROZEN). Proposals, approvals and lifecycle waivers are records. A BOM page of the UI reads
these routes only.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from peep.api.deps import RevisionWriteDep, Session, SessionDep, edited
from peep.api.models_bom import (
    AlternateApproveIn,
    AlternateIn,
    AlternateOut,
    BomGenerateIn,
    BomItemOut,
    BomLineIn,
    BomLineOut,
    BomLinePatch,
    BomList,
    BomOut,
    BomSummaryOut,
    DiffOut,
    EffectivityIn,
    EffectivityOut,
    FindingOut,
    LifecycleEventIn,
    LifecycleEventOut,
    LifecycleList,
    ProposalIn,
    ProposalList,
    ProposalOut,
    SnapshotIn,
    SnapshotList,
    SnapshotOut,
    ValidationOut,
    WaiverIn,
    WaiverList,
    WaiverOut,
)
from peep.bom.service import (
    AlternateInfo,
    BomInfo,
    BomServiceImpl,
    LineInfo,
    ProposalInfo,
    SnapshotInfo,
    WaiverInfo,
)
from peep.components.lifecycle import LifecycleEventInfo, LifecycleServiceImpl
from peep.shared.errors import PortError

router = APIRouter(tags=["bom"])
KINDS = "ENGINEERING, PROTOTYPE, RELEASED or AS_BUILT"


def _svc(s: Session) -> BomServiceImpl:
    return BomServiceImpl(s.conn, s.tenant)


def _alt(a: AlternateInfo) -> AlternateOut:
    return AlternateOut(**a.__dict__)


def _line(ln: LineInfo) -> BomLineOut:
    d = dict(ln.__dict__)
    d["alternates"] = [_alt(a) for a in ln.alternates]
    d["effectivity"] = None if ln.effectivity is None else EffectivityOut(**ln.effectivity)
    return BomLineOut(**d)


def _bom(b: BomInfo) -> BomOut:
    return BomOut(id=b.id, revision_id=b.revision_id, kind=b.kind, root_path=b.root_path, inputs_hash=b.inputs_hash,
                  stale=b.stale, stale_reasons=list(b.stale_reasons), generated_at=b.generated_at,
                  items=[BomItemOut(**i.__dict__) for i in b.items], lines=[_line(ln) for ln in b.lines])


def _snap(i: SnapshotInfo) -> SnapshotOut:
    return SnapshotOut(**{**i.__dict__, "unmatched": list(i.unmatched)})


def _proposal(p: ProposalInfo) -> ProposalOut:
    return ProposalOut(**p.__dict__)


def _waiver(w: WaiverInfo) -> WaiverOut:
    return WaiverOut(**w.__dict__)


def _event(e: LifecycleEventInfo) -> LifecycleEventOut:
    return LifecycleEventOut(**e.__dict__)


# ------------------------------------------------------------------ BOMs of a revision (MM-08.01)
@router.post("/revisions/{revision_id}/boms", response_model=BomOut, status_code=201,
             summary="Generate (or regenerate) the BOM of a kind from the revision's component assignments "
                     "(NEW, S6-BOM; MM-08.01, I-14 generate_bom). 201 when created, 200 when regenerated")
def generate_bom(revision_id: UUID, body: BomGenerateIn, s: RevisionWriteDep, response: Response) -> BomOut:
    with edited(response, revision_id):
        bom, created = _svc(s).generate(s.ctx, revision_id, body.kind)
    response.status_code = 201 if created else 200
    return _bom(bom)


@router.get("/revisions/{revision_id}/boms", response_model=BomList, summary="List the BOMs of a revision (NEW, S6-BOM)")
def list_boms(revision_id: UUID, s: SessionDep) -> BomList:
    return BomList(items=[BomSummaryOut(**b.__dict__) for b in _svc(s).list_boms(s.ctx, revision_id)])


@router.get("/revisions/{revision_id}/boms/{kind}", response_model=BomOut,
            summary="Read a BOM with its items, lines, effectivity, alternates and whether it is stale (NEW, S6-BOM)")
def get_bom(revision_id: UUID, kind: str, s: SessionDep) -> BomOut:
    return _bom(_svc(s).get(s.ctx, revision_id, kind))


@router.get("/revisions/{revision_id}/boms/{kind}/validation", response_model=ValidationOut,
            summary="Validate a BOM: H.10 rules without the schematic; every finding says whether it blocks a release "
                    "(NEW, S6-BOM; MM-08.04, I-14 validate_bom)")
def validate_bom(revision_id: UUID, kind: str, s: SessionDep) -> ValidationOut:
    r = _svc(s).validate(s.ctx, revision_id, kind)
    return ValidationOut(revision_id=r.revision_id, kind=r.kind, stale=r.stale, blocks_release=r.blocks_release,
                         findings=[FindingOut(**f.as_dict()) for f in r.findings])


@router.get("/revisions/{revision_id}/boms/{kind}/export", response_class=Response,
            responses={200: {"content": {"text/csv": {}}, "description": "the BOM as CSV"}},
            summary="Export a BOM as CSV; IPC-2581 and ERP exports are not built (NEW, S6-BOM; MM-08.07, card B-3)")
def export_bom(revision_id: UUID, kind: str, s: SessionDep, format: Annotated[str, Query()] = "csv") -> Response:
    if format != "csv":
        raise PortError("REQ_SCHEMA_INVALID", "format: csv is the only export now (IPC-2581 and ERP are not built, "
                        "card B-3)", details={"field": "format"})
    text = _svc(s).export_csv(s.ctx, revision_id, kind)
    # a UTF-8 byte-order mark: Excel on Windows reads the file as UTF-8 and shows µ, °, ± and Ω right (owner A-89)
    return Response(b"\xef\xbb\xbf" + text.encode("utf-8"), media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="bom-{kind.lower()}.csv"', "X-Content-Type-Options": "nosniff"})


# ------------------------------------------------------------------ lines, effectivity (MM-08.01, MM-08.02)
@router.post("/revisions/{revision_id}/boms/{kind}/lines", response_model=BomLineOut, status_code=201,
             summary="Add a MANUAL line (FIXED or FORMULA_REF quantity) (NEW, S6-BOM; H.7, H.8)")
def add_line(revision_id: UUID, kind: str, body: BomLineIn, s: RevisionWriteDep, response: Response) -> BomLineOut:
    with edited(response, revision_id):
        ln = _svc(s).add_line(s.ctx, revision_id, kind, body.item_path, body.component_revision_id, body.quantity_rule,
                              body.quantity, body.unit, None if body.formula_ref is None else body.formula_ref.model_dump(),
                              body.quantity_factor, body.note)
    return _line(ln)


@router.patch("/revisions/{revision_id}/bom-lines/{line_id}", response_model=BomLineOut,
              summary="Change a BOM line: quantity of a FIXED line, factor, component of a MANUAL line, note (NEW, S6-BOM)")
def patch_line(revision_id: UUID, line_id: UUID, body: BomLinePatch, s: RevisionWriteDep, response: Response) -> BomLineOut:
    changes = body.model_dump(exclude_unset=True)
    with edited(response, revision_id):
        ln = _svc(s).update_line(s.ctx, revision_id, line_id, changes)
    return _line(ln)


@router.delete("/revisions/{revision_id}/bom-lines/{line_id}", status_code=204,
               summary="Delete a MANUAL BOM line (NEW, S6-BOM); an ASSIGNMENT line follows its assignment")
def delete_line(revision_id: UUID, line_id: UUID, s: RevisionWriteDep, response: Response) -> Response:
    with edited(response, revision_id):
        _svc(s).delete_line(s.ctx, revision_id, line_id)
    response.status_code = 204
    return response


@router.put("/revisions/{revision_id}/bom-lines/{line_id}/effectivity", response_model=BomLineOut,
            summary="Set the effectivity predicate of a line; evaluated three-valued, UNKNOWN blocks a release "
                    "(NEW, S6-BOM; MM-08.02, H.8)")
def set_effectivity(revision_id: UUID, line_id: UUID, body: EffectivityIn, s: RevisionWriteDep,
                    response: Response) -> BomLineOut:
    with edited(response, revision_id):
        return _line(_svc(s).set_effectivity(s.ctx, revision_id, line_id, body.predicate))


@router.delete("/revisions/{revision_id}/bom-lines/{line_id}/effectivity", response_model=BomLineOut,
               summary="Remove the effectivity predicate of a line (NEW, S6-BOM)")
def clear_effectivity(revision_id: UUID, line_id: UUID, s: RevisionWriteDep, response: Response) -> BomLineOut:
    with edited(response, revision_id):
        return _line(_svc(s).clear_effectivity(s.ctx, revision_id, line_id))


# ------------------------------------------------------------------ alternates (MM-08.03)
@router.post("/revisions/{revision_id}/bom-lines/{line_id}/alternates", response_model=AlternateOut, status_code=201,
             summary="A person enters an alternate of a line, UNAPPROVED until approved (NEW, S6-BOM; MM-08.03)")
def add_alternate(revision_id: UUID, line_id: UUID, body: AlternateIn, s: RevisionWriteDep,
                  response: Response) -> AlternateOut:
    with edited(response, revision_id):
        return _alt(_svc(s).add_alternate(s.ctx, revision_id, line_id, body.alternate_component_revision_id, body.scope,
                                          body.proposal_id))


@router.post("/revisions/{revision_id}/bom-lines/{line_id}/alternate-proposals", response_model=ProposalOut, status_code=201,
             summary="Propose an alternate; any actor, an AI included; a record, never an approval (NEW, S6-BOM; T-BOM-10)")
def propose_alternate(revision_id: UUID, line_id: UUID, body: ProposalIn, s: SessionDep) -> ProposalOut:
    return _proposal(_svc(s).propose_alternate(s.ctx, revision_id, line_id, body.alternate_component_revision_id,
                                               body.scope, body.rationale))


@router.get("/revisions/{revision_id}/alternate-proposals", response_model=ProposalList,
            summary="List the alternate proposals of a revision (NEW, S6-BOM)")
def list_proposals(revision_id: UUID, s: SessionDep) -> ProposalList:
    return ProposalList(items=[_proposal(p) for p in _svc(s).list_proposals(s.ctx, revision_id)])


@router.post("/revisions/{revision_id}/bom-alternates/{alternate_id}:approve", response_model=AlternateOut,
             summary="Approve an alternate with the five impact reviews; a person only; in Mode B an APPROVER who did not add it "
                    "(NEW, S6-BOM; H.7, T-BOM-05, T-BOM-10, A-84)")
def approve_alternate(revision_id: UUID, alternate_id: UUID, body: AlternateApproveIn, s: RevisionWriteDep,
                      response: Response) -> AlternateOut:
    with edited(response, revision_id):
        return _alt(_svc(s).approve_alternate(s.ctx, revision_id, alternate_id, body.impact_review,
                                              body.impact_review_ref))


@router.delete("/revisions/{revision_id}/bom-alternates/{alternate_id}", status_code=204,
               summary="Remove an alternate from a line (NEW, S6-BOM)")
def delete_alternate(revision_id: UUID, alternate_id: UUID, s: RevisionWriteDep, response: Response) -> Response:
    with edited(response, revision_id):
        _svc(s).delete_alternate(s.ctx, revision_id, alternate_id)
    response.status_code = 204
    return response


# ------------------------------------------------------------------ lifecycle waivers (T-BOM-04)
@router.post("/revisions/{revision_id}/lifecycle-waivers", response_model=WaiverOut, status_code=201,
             summary="A person waives LIFECYCLE_BLOCKED for a component revision of this design revision; in Mode B only an APPROVER "
                    "(NEW, S6-BOM; H.10, A-85)")
def waive(revision_id: UUID, body: WaiverIn, s: SessionDep) -> WaiverOut:
    return _waiver(_svc(s).waive_lifecycle(s.ctx, revision_id, body.component_revision_id, body.reason))


@router.get("/revisions/{revision_id}/lifecycle-waivers", response_model=WaiverList,
            summary="List the lifecycle waivers of a revision (NEW, S6-BOM)")
def list_waivers(revision_id: UUID, s: SessionDep) -> WaiverList:
    return WaiverList(items=[_waiver(w) for w in _svc(s).list_waivers(s.ctx, revision_id)])


# ------------------------------------------------------------------ diff and cost (MM-08.05)
@router.get("/bom-diff", response_model=DiffOut,
            summary="Compare the BOMs of two revisions; with a sourcing snapshot the cost delta is split into design and "
                    "price change; PART_CHANGED lines carry the impact query (NEW, S6-BOM; MM-08.05, I-14 diff_bom)")
def bom_diff(s: SessionDep, revision_a: UUID, revision_b: UUID, kind: Annotated[str, Query()] = "ENGINEERING",
             snapshot: UUID | None = None, snapshot_b: UUID | None = None,
             build_quantity: Annotated[int, Query(ge=1, le=1_000_000)] = 1) -> DiffOut:
    r = _svc(s).diff(s.ctx, revision_a, revision_b, kind, snapshot, snapshot_b, build_quantity)
    return DiffOut(revision_a=r.revision_a, revision_b=r.revision_b, kind=r.kind, changes=r.changes, cost=r.cost,
                   impact=r.impact)


# ------------------------------------------------------------------ sourcing snapshots (MM-08.06)
@router.post("/sourcing-snapshots", response_model=SnapshotOut, status_code=201,
             summary="Import a procurement snapshot from CSV text, time-stamped; FIXTURE prices are labelled "
                     "(NEW, S6-BOM; MM-08.06, H.9)")
def import_snapshot(body: SnapshotIn, s: SessionDep) -> SnapshotOut:
    return _snap(_svc(s).import_snapshot(s.ctx, body.label, body.retrieved_at, body.currency, body.fixture, body.csv,
                                         body.upload_ref))


@router.get("/sourcing-snapshots", response_model=SnapshotList, summary="List the sourcing snapshots (NEW, S6-BOM)")
def list_snapshots(s: SessionDep) -> SnapshotList:
    return SnapshotList(items=[_snap(i) for i in _svc(s).list_snapshots(s.ctx)])


@router.get("/sourcing-snapshots/{snapshot_id}", response_model=SnapshotOut, summary="Read a sourcing snapshot (NEW, S6-BOM)")
def get_snapshot(snapshot_id: UUID, s: SessionDep) -> SnapshotOut:
    return _snap(_svc(s).get_snapshot(s.ctx, snapshot_id))


# ------------------------------------------------------------------ component lifecycle events (MOD-07)
@router.post("/components/{component_id}/lifecycle-events", response_model=LifecycleEventOut, status_code=201,
             tags=["components"],
             summary="Record a lifecycle event of a component (NEW, S6-BOM; H.4); a person or service, never an AI")
def record_lifecycle(component_id: UUID, body: LifecycleEventIn, s: SessionDep) -> LifecycleEventOut:
    return _event(LifecycleServiceImpl(s.conn, s.tenant).record(s.ctx, component_id, body.lifecycle_status,
                                                                body.effective_on, body.source_note))


@router.get("/components/{component_id}/lifecycle-events", response_model=LifecycleList, tags=["components"],
            summary="The lifecycle events of a component and the status in force today; none gives UNKNOWN (NEW, S6-BOM)")
def list_lifecycle(component_id: UUID, s: SessionDep) -> LifecycleList:
    events, cur = LifecycleServiceImpl(s.conn, s.tenant).list(s.ctx, component_id)
    return LifecycleList(current_status=cur[0] if cur else "UNKNOWN", current_since=cur[1] if cur else None,
                         items=[_event(e) for e in events])
