"""MOD-14 revision routes. N.2: ``POST /variants/{id}/revisions``; ``POST /revisions/{id}:submit``, ``:return``,
``:reject``, ``:freeze``; ``GET /revisions/{id}/lockfile``; ``POST /revisions/{id}/lockfile:verify``.
Colon action routes exactly as N.2 (owner decision Q-2, tasks/S2-entry/DECISIONS.md)."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Header

from peep.api.deps import Session, SessionDep, jsonable
from peep.api.models import (
    DraftIn,
    FreezeIn,
    FreezeOut,
    PreconditionOut,
    RejectIn,
    ReturnIn,
    RevisionStateOut,
    VerificationOut,
)
from peep.revision.ports import FreezeClass
from peep.revision.service import RevisionServiceImpl
from peep.shared.ids import DesignRevisionId, VariantId
from peep.workspace.service import WorkspaceServiceImpl

IdemKey = Annotated[str, Header(alias="Idempotency-Key", min_length=1)]
router = APIRouter(tags=["revisions"])


def _svc(s: Session) -> RevisionServiceImpl:
    return RevisionServiceImpl(s.conn, s.tenant)


@router.post("/variants/{variant_id}/revisions", status_code=201, response_model=RevisionStateOut,
             summary="Create a draft revision (N.2)")
def create_draft(variant_id: UUID, s: SessionDep, body: DraftIn | None = None) -> RevisionStateOut:
    # The variant is checked through the workspace port first (read-only transaction), so an unknown or other-tenant
    # variant is RESOURCE_NOT_FOUND instead of a database foreign-key error (RESULT CL-07b, N-104).
    WorkspaceServiceImpl(s.conn, s.tenant).get_variant(s.ctx, variant_id)
    parent = body.parent_revision_id if body else None
    rid = _svc(s).create_draft(s.ctx, VariantId(variant_id), DesignRevisionId(parent) if parent else None)
    return RevisionStateOut(revision_id=rid, state="DRAFT")


@router.post("/revisions/{revision_id}:submit", response_model=RevisionStateOut, summary="DRAFT to IN_REVIEW (N.2)")
def submit(revision_id: UUID, s: SessionDep) -> RevisionStateOut:
    return RevisionStateOut(revision_id=revision_id, state=_svc(s).submit(s.ctx, DesignRevisionId(revision_id)).value)


@router.post("/revisions/{revision_id}:return", response_model=RevisionStateOut, summary="IN_REVIEW to DRAFT (N.2)")
def return_to_draft(revision_id: UUID, body: ReturnIn, s: SessionDep) -> RevisionStateOut:
    st = _svc(s).return_to_draft(s.ctx, DesignRevisionId(revision_id), body.comments)
    return RevisionStateOut(revision_id=revision_id, state=st.value)


@router.post("/revisions/{revision_id}:reject", response_model=RevisionStateOut, summary="IN_REVIEW to REJECTED (N.2)")
def reject(revision_id: UUID, body: RejectIn, s: SessionDep) -> RevisionStateOut:
    return RevisionStateOut(revision_id=revision_id,
                            state=_svc(s).reject(s.ctx, DesignRevisionId(revision_id), body.reason).value)


@router.post("/revisions/{revision_id}:freeze", response_model=FreezeOut,
             summary="Request a WORKING or RELEASE freeze (N.2); Idempotency-Key required")
def freeze(revision_id: UUID, body: FreezeIn, s: SessionDep,
           idempotency_key: IdemKey) -> FreezeOut:
    ev = _svc(s).request_freeze(s.ctx, DesignRevisionId(revision_id), FreezeClass(body.freeze_class), idempotency_key)
    return FreezeOut(revision_id=ev.revision, freeze_class=ev.freeze_class.value, passed=ev.passed,
                     preconditions=[PreconditionOut(precondition=p.precondition, passed=p.passed, findings=list(p.findings))
                                    for p in ev.preconditions],
                     content_hash=ev.content_hash, lockfile_hash=ev.lockfile_hash)


@router.get("/revisions/{revision_id}/lockfile", summary="Read the lockfile (N.2; lockfile.schema.json)")
def get_lockfile(revision_id: UUID, s: SessionDep) -> dict[str, Any]:
    return jsonable(_svc(s).get_lockfile(s.ctx, DesignRevisionId(revision_id)))


@router.post("/revisions/{revision_id}/lockfile:verify", response_model=VerificationOut,
             summary="Verify the lockfile by recomputation and re-instantiation (N.2)")
def verify_lockfile(revision_id: UUID, s: SessionDep) -> VerificationOut:
    r = _svc(s).verify_lockfile(s.ctx, DesignRevisionId(revision_id))
    return VerificationOut(revision_id=r.revision, lockfile_hash_ok=r.lockfile_hash_ok, package_hashes_ok=r.package_hashes_ok,
                           structure_hashes_ok=r.structure_hashes_ok, content_hash_ok=r.content_hash_ok,
                           mismatches=list(r.mismatches))
