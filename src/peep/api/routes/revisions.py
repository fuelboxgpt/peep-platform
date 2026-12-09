"""MOD-14 revision routes. N.2: ``POST /variants/{id}/revisions``; ``POST /revisions/{id}:submit``, ``:return``,
``:reject``, ``:freeze``; ``GET /revisions/{id}/lockfile``; ``POST /revisions/{id}/lockfile:verify``.
Colon action routes exactly as N.2 (owner decision Q-2, tasks/S2-entry/DECISIONS.md).
NEW (task UI-01a, APPROVED owner 2026-12-08, tasks/UI-01/DECISIONS.md): ``GET /variants/{id}/revisions`` (N-111),
``GET /revisions/{id}`` (N-112, with the FIXTURE flag N-116). Every revision write takes ``If-Match`` and answers with
``ETag`` (N.2 concurrency, N-115).
NEW (task S2-REL, DR-062): ``GET /revisions/{id}/release-check`` (RELEASE conditions without freezing, S2REL-N-10),
``POST /revisions/{id}:replay``, ``GET /revisions/{id}/replays``, ``GET /replays/{id}`` (S1 I-9 replay)."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Header, Response

from peep.api.deps import PageDep, RevisionWriteDep, Session, SessionDep, edited, etag, jsonable, paginate
from peep.api.models import (
    DraftIn,
    FreezeIn,
    FreezeOut,
    MilestoneIn,
    MilestoneOut,
    PinnedPackageOut,
    PreconditionOut,
    RejectIn,
    ReleaseCheckOut,
    ReplayOut,
    ReturnIn,
    RevisionOut,
    RevisionPage,
    RevisionStateOut,
    VerificationOut,
)
from peep.revision.ports import FreezeClass, ReplayReport, RevisionInfo
from peep.revision.service import RevisionServiceImpl
from peep.shared.ids import DesignRevisionId, VariantId
from peep.workspace.service import WorkspaceServiceImpl

IdemKey = Annotated[str, Header(alias="Idempotency-Key", min_length=1)]
router = APIRouter(tags=["revisions"])


def _svc(s: Session) -> RevisionServiceImpl:
    return RevisionServiceImpl(s.conn, s.tenant)


def _out(r: RevisionInfo) -> RevisionOut:
    return RevisionOut(revision_id=r.revision_id, variant_id=r.variant_id, parent_revision_id=r.parent_revision_id,
                       state=r.state.value, freeze_class=r.freeze_class.value if r.freeze_class else None,
                       version=r.version, etag=etag(r.version), created_at=r.created_at, created_by=r.created_by,
                       frozen_at=r.frozen_at, rejected_at=r.rejected_at, content_hash=r.content_hash,
                       lockfile_hash=r.lockfile_hash, fixture=r.fixture,
                       packages=[PinnedPackageOut(**x.__dict__) for x in r.packages])


@router.get("/variants/{variant_id}/revisions", response_model=RevisionPage,
            summary="List a variant's design revisions, newest first (NEW N-111, APPROVED owner 2026-12-08)")
def list_revisions(variant_id: UUID, p: PageDep, s: SessionDep) -> RevisionPage:
    WorkspaceServiceImpl(s.conn, s.tenant).get_variant(s.ctx, variant_id)      # unknown variant: RESOURCE_NOT_FOUND
    rows = _svc(s).list_revisions(s.ctx, VariantId(variant_id))
    # cursor key: (creation time counted down in microseconds, id): the newest-first order pages stably
    items, nxt = paginate(rows, lambda r: (f"{10**17 - int(r.created_at.timestamp() * 1_000_000):018d}", str(r.revision_id)), p)
    return RevisionPage(items=[_out(r) for r in items], next_cursor=nxt)


@router.get("/revisions/{revision_id}", response_model=RevisionOut,
            summary="Read a design revision: state, edit-check version (also as ETag), pinned packages and the FIXTURE "
            "flag (NEW N-112, N-116, APPROVED owner 2026-12-08)")
def get_revision(revision_id: UUID, s: SessionDep, response: Response) -> RevisionOut:
    r = _svc(s).get_revision(s.ctx, DesignRevisionId(revision_id))
    response.headers["ETag"] = etag(r.version)
    return _out(r)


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
def submit(revision_id: UUID, s: RevisionWriteDep, response: Response) -> RevisionStateOut:
    with edited(response, revision_id):
        st = _svc(s).submit(s.ctx, DesignRevisionId(revision_id))
    return RevisionStateOut(revision_id=revision_id, state=st.value)


@router.post("/revisions/{revision_id}:return", response_model=RevisionStateOut, summary="IN_REVIEW to DRAFT (N.2)")
def return_to_draft(revision_id: UUID, body: ReturnIn, s: RevisionWriteDep, response: Response) -> RevisionStateOut:
    with edited(response, revision_id):
        st = _svc(s).return_to_draft(s.ctx, DesignRevisionId(revision_id), body.comments)
    return RevisionStateOut(revision_id=revision_id, state=st.value)


@router.post("/revisions/{revision_id}:reject", response_model=RevisionStateOut, summary="IN_REVIEW to REJECTED (N.2)")
def reject(revision_id: UUID, body: RejectIn, s: RevisionWriteDep, response: Response) -> RevisionStateOut:
    with edited(response, revision_id):
        st = _svc(s).reject(s.ctx, DesignRevisionId(revision_id), body.reason)
    return RevisionStateOut(revision_id=revision_id, state=st.value)


@router.post("/revisions/{revision_id}:freeze", response_model=FreezeOut,
             summary="Request a WORKING or RELEASE freeze (N.2); Idempotency-Key required")
def freeze(revision_id: UUID, body: FreezeIn, s: RevisionWriteDep, response: Response,
           idempotency_key: IdemKey) -> FreezeOut:
    with edited(response, revision_id):
        ev = _svc(s).request_freeze(s.ctx, DesignRevisionId(revision_id), FreezeClass(body.freeze_class), idempotency_key)
    return FreezeOut(revision_id=ev.revision, freeze_class=ev.freeze_class.value, passed=ev.passed,
                     preconditions=[PreconditionOut(precondition=p.precondition, passed=p.passed, findings=list(p.findings))
                                    for p in ev.preconditions],
                     content_hash=ev.content_hash, lockfile_hash=ev.lockfile_hash, assessment=ev.assessment,
                     assessment_basis=ev.assessment_basis, run_id=ev.run_id, run_current=ev.run_current)


@router.get("/revisions/{revision_id}/lockfile", summary="Read the lockfile (N.2; lockfile.schema.json)")
def get_lockfile(revision_id: UUID, s: SessionDep) -> dict[str, Any]:
    return jsonable(_svc(s).get_lockfile(s.ctx, DesignRevisionId(revision_id)))


@router.post("/revisions/{revision_id}/lockfile:verify", response_model=VerificationOut,
             summary="Verify the lockfile by recomputation and re-instantiation (N.2)")
def verify_lockfile(revision_id: UUID, s: SessionDep) -> VerificationOut:
    r = _svc(s).verify_lockfile(s.ctx, DesignRevisionId(revision_id))
    return VerificationOut(revision_id=r.revision, lockfile_hash_ok=r.lockfile_hash_ok, package_hashes_ok=r.package_hashes_ok,
                           structure_hashes_ok=r.structure_hashes_ok, content_hash_ok=r.content_hash_ok,
                           method_hashes_ok=r.method_hashes_ok, component_hashes_ok=r.component_hashes_ok,
                           mismatches=list(r.mismatches))


# ------------------------------------------------------------------ S2-ST: lock-stage milestones (N-14)
@router.post("/revisions/{revision_id}/milestones", status_code=201, response_model=list[MilestoneOut],
             summary="Record a lock-stage milestone on a draft; values locked at or before it then refuse changes "
             "(NEW, S2-ST; S1 I-1 record_milestone, N-14)")
def record_milestone(revision_id: UUID, body: MilestoneIn, s: RevisionWriteDep, response: Response) -> list[MilestoneOut]:
    with edited(response, revision_id):
        _svc(s).record_milestone(s.ctx, DesignRevisionId(revision_id), body.lock_stage)
    return list_milestones(revision_id, s)


@router.get("/revisions/{revision_id}/milestones", response_model=list[MilestoneOut],
            summary="The lock-stage milestones recorded on a revision (NEW, S2-ST)")
def list_milestones(revision_id: UUID, s: SessionDep) -> list[MilestoneOut]:
    return [MilestoneOut(revision_id=revision_id, lock_stage=m[0], recorded_by=m[1], recorded_at=m[2])
            for m in _svc(s).list_milestones(s.ctx, DesignRevisionId(revision_id))]


# ------------------------------------------------------------------ S2-REL: RELEASE check and replay
def _replay_out(r: ReplayReport) -> ReplayOut:
    return ReplayOut(id=r.id, revision_id=r.revision, outcome=r.outcome, lockfile_hash=r.lockfile_hash,
                     integrity=r.integrity, runtime=r.runtime, runs=list(r.runs), created_at=r.created_at)


@router.get("/revisions/{revision_id}/release-check", response_model=ReleaseCheckOut,
            summary="RELEASE conditions P1–P9 of a revision in review, without freezing (NEW, S2-REL)")
def release_check(revision_id: UUID, s: SessionDep) -> ReleaseCheckOut:
    passed, pre = _svc(s).release_check(s.ctx, DesignRevisionId(revision_id))
    return ReleaseCheckOut(revision_id=revision_id, passed=passed,
                           preconditions=[PreconditionOut(precondition=p.precondition, passed=p.passed,
                                                          findings=list(p.findings)) for p in pre])


@router.post("/revisions/{revision_id}:replay", status_code=201, response_model=ReplayOut,
             summary="Verify a frozen revision and replay its calculation runs (NEW, S2-REL; S1 I-9)")
def replay(revision_id: UUID, s: SessionDep) -> ReplayOut:
    return _replay_out(_svc(s).replay(s.ctx, DesignRevisionId(revision_id)))


@router.get("/revisions/{revision_id}/replays", response_model=list[ReplayOut],
            summary="Replay reports of a revision, newest first (NEW, S2-REL)")
def list_replays(revision_id: UUID, s: SessionDep) -> list[ReplayOut]:
    return [_replay_out(r) for r in _svc(s).list_replays(s.ctx, DesignRevisionId(revision_id))]


@router.get("/replays/{report_id}", response_model=ReplayOut, summary="One replay report (NEW, S2-REL)")
def get_replay(report_id: UUID, s: SessionDep) -> ReplayOut:
    return _replay_out(_svc(s).get_replay(s.ctx, report_id))
