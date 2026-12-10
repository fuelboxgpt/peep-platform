"""MM-07.06 component selection routes (task S3-SEL, DR-072; NEW routes, PROPOSED). API only (no UI screens).

``POST /revisions/{id}/selections`` (Idempotency-Key) evaluates the candidates in a scratch scope that is always rolled
back and stores the selection report; it never changes the design (H.5). ``POST /selections/{id}:apply`` is the separate
command that assigns the chosen candidate at the target positions with the decision record; it needs
``If-Match: "rev-<n>"`` (absent or ``*`` is 428 PRECONDITION_REQUIRED) and answers the new ETag.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Response

from peep.api.deps import RevisionWriteDep, Session, SessionDep, edited
from peep.api.models_components import (
    AssignmentOut,
    SelectionApplyIn,
    SelectionApplyOut,
    SelectionCandidateOut,
    SelectionDecisionOut,
    SelectionIn,
    SelectionList,
    SelectionOut,
    SelectionSummaryOut,
)
from peep.components.selection import SelectionInfo, SelectionServiceImpl

router = APIRouter(tags=["selection"])
IdemKey = Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=200)]


def _svc(s: Session) -> SelectionServiceImpl:
    return SelectionServiceImpl(s.conn, s.tenant)


def _summary(i: SelectionInfo) -> dict:
    return {"id": i.id, "revision_id": i.revision, "status": i.status, "counts": i.counts,
            "design_version": i.design_version, "started_at": i.started_at, "completed_at": i.completed_at,
            "applied": i.decision is not None}


def _out(i: SelectionInfo, **extra) -> SelectionOut:
    return SelectionOut(**_summary(i), request=i.request, design_snapshot=i.design_snapshot,
                        candidate_set_hash=i.candidate_set_hash, software=i.software,
                        candidates=[SelectionCandidateOut(**c) for c in i.candidates],
                        decision=SelectionDecisionOut(**i.decision) if i.decision else None,
                        artifact_id=i.artifact_id, artifact_sha256=i.artifact_sha256, **extra)


@router.post("/revisions/{revision_id}/selections", status_code=201, response_model=SelectionOut,
             summary="Evaluate candidate components for positions in a scratch scope, screen, rank (Pareto) and store "
                     "the selection report; the design is not changed (NEW, S3-SEL; H.5, MM-07.06, I-13)")
def start_selection(revision_id: UUID, body: SelectionIn, s: SessionDep, response: Response,
                    idempotency_key: IdemKey) -> SelectionOut:
    raw = body.model_dump(mode="json", exclude_none=True)
    info, created = _svc(s).start(s.ctx, revision_id, idempotency_key, raw)
    if not created:
        response.status_code = 200
    return _out(info)


@router.get("/revisions/{revision_id}/selections", response_model=SelectionList,
            summary="The selection reports of a revision, newest first (NEW, S3-SEL)")
def list_selections(revision_id: UUID, s: SessionDep) -> SelectionList:
    return SelectionList(items=[SelectionSummaryOut(**_summary(i)) for i in _svc(s).list(s.ctx, revision_id)])


@router.get("/selections/{selection_id}", response_model=SelectionOut,
            summary="A selection report with its candidates, decision, currency and artefact (NEW, S3-SEL)")
def get_selection(selection_id: UUID, s: SessionDep) -> SelectionOut:
    info, doc, current = _svc(s).document(s.ctx, selection_id)
    return _out(info, current=current, document=doc)


@router.post("/selections/{selection_id}:apply", response_model=SelectionApplyOut,
             summary="Assign a feasible candidate of the selection at its target positions with the decision record; "
                     "needs If-Match (NEW, S3-SEL; H.5 'a command that creates a component assignment in DRAFT')")
def apply_selection(selection_id: UUID, body: SelectionApplyIn, s: RevisionWriteDep, response: Response
                    ) -> SelectionApplyOut:
    svc = _svc(s)
    revision = svc.get(s.ctx, selection_id).revision          # 404 for an unknown or another tenant's selection
    with edited(response, revision):
        info, assigned = svc.apply(s.ctx, selection_id, body.component_revision_id, body.rationale)
    return SelectionApplyOut(selection=_out(info), assignments=[AssignmentOut(**a.__dict__) for a in assigned])
