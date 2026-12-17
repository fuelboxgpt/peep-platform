"""PH-05 locked routes of WT-1 (MOD-01 RBAC, MOD-14 trace links and V-model board, MOD-15 reviews and approvals) —
task PH-05-CONTRACT (ADR-089 §2, §2a, §4, §8); SEooC assumptions of use added by amendment A1 (ADR-092 §2.5).

Built by WP-05-001-CORE (was WT-1; tasks/PH-05/STAGE_PLAN.md, ADR-092): each route calls one service operation of
``peep.identity.rbac``, ``peep.revision.trace``, ``peep.revision.vmodel``, ``peep.revision.assumptions``,
``peep.revision.profile`` or ``peep.workflow.review``. Paths, methods, parameters and bodies
(``peep.api.models_ph05``) are the locked contract; a change of those is a contract amendment on ``main``. Revision
content writes (trace links, tags) take If-Match like every revision write (N.2) and send the new version as ETag.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from peep.api.deps import PageDep, RevisionWriteDep, Session, SessionDep, edited, paginate
from peep.api.models_ph05 import (
    ApprovalIn,
    ApprovalOut,
    ApprovalPage,
    AssumptionOfUseIn,
    AssumptionOfUseOut,
    AssumptionOfUsePage,
    MembershipOut,
    MembershipPage,
    MembershipRolesIn,
    ReviewFindingOut,
    ReviewRoundIn,
    ReviewRoundOut,
    ReviewRoundPage,
    RevisionComplianceIn,
    RevisionComplianceOut,
    TraceConfirmationIn,
    TraceConfirmationOut,
    TraceGapOut,
    TraceLinkIn,
    TraceLinkOut,
    TraceLinkPage,
    VModelBoardOut,
    VModelItemOut,
    VModelStageOut,
    WorkProductTagIn,
    WorkProductTagOut,
)
from peep.identity.rbac import Member, RbacServiceImpl
from peep.revision.assumptions import AssumptionOfUse, AssumptionServiceImpl
from peep.revision.profile import RevisionProfileServiceImpl
from peep.revision.trace import TraceLink, TraceServiceImpl
from peep.revision.vmodel import Tag, VModelServiceImpl
from peep.workflow.review import Approval, Finding, ReviewRound, ReviewServiceImpl

router = APIRouter(tags=["compliance"])
WT1 = "(PH-05 WT-1; NEW, PH-05-CONTRACT)"            # summary texts are part of the locked OpenAPI document
WT1_A1 = "(PH-05 WT-1; NEW, PH-05-CONTRACT amendment A1, ADR-092)"


def _trace(s: Session) -> TraceServiceImpl:
    return TraceServiceImpl(s.conn, s.tenant)


def _review(s: Session) -> ReviewServiceImpl:
    return ReviewServiceImpl(s.conn, s.tenant)


def _member(m: Member) -> MembershipOut:
    return MembershipOut(user_id=m.user_id, display_name=m.display_name, roles=list(m.roles))


def _link(x: TraceLink) -> TraceLinkOut:
    return TraceLinkOut(**x.__dict__)


def _tag(t: Tag) -> WorkProductTagOut:
    return WorkProductTagOut(**t.__dict__)


def _round(r: ReviewRound) -> ReviewRoundOut:
    return ReviewRoundOut(id=r.id, revision_id=r.revision_id, subject_kind=r.subject_kind, subject_id=r.subject_id,
                          subject_fingerprint=r.subject_fingerprint, round=r.round, review_ref=r.review_ref,
                          author_ids=list(r.author_ids), author_basis=r.author_basis, reviewer_id=r.reviewer_id,
                          independent=r.independent, independent_now=r.independent_now, verdict=r.verdict, summary=r.summary,
                          findings=[ReviewFindingOut(**f.__dict__) for f in r.findings], reviewed_at=r.reviewed_at)


def _aou(a: AssumptionOfUse) -> AssumptionOfUseOut:
    return AssumptionOfUseOut(**a.__dict__)


def _approval(a: Approval) -> ApprovalOut:
    return ApprovalOut(**a.__dict__)


# ------------------------------------------------------------------ MOD-01 RBAC
@router.get("/memberships", response_model=MembershipPage, summary=f"List the tenant's members and roles {WT1}")
def list_memberships(p: PageDep, s: SessionDep) -> MembershipPage:
    items, nxt = paginate(RbacServiceImpl(s.conn, s.tenant).list_members(s.ctx),
                          lambda m: (m.display_name, str(m.user_id)), p)
    return MembershipPage(items=[_member(m) for m in items], next_cursor=nxt)


@router.put("/memberships/{user_id}/roles", response_model=MembershipOut,
            summary=f"Replace a member's RBAC roles {WT1}")
def put_membership_roles(user_id: UUID, body: MembershipRolesIn, s: SessionDep) -> MembershipOut:
    return _member(RbacServiceImpl(s.conn, s.tenant).set_roles(s.ctx, s.principal, user_id, list(body.roles)))


# ------------------------------------------------------------------ MOD-14 trace links and suspect marks
@router.get("/revisions/{revision_id}/trace-links", response_model=TraceLinkPage,
            summary=f"List trace links of a revision {WT1}")
def list_trace_links(revision_id: UUID, p: PageDep, s: SessionDep,
                     suspect_only: Annotated[bool, Query()] = False,
                     item_id: Annotated[UUID | None, Query(description="Links whose source or target is this item")] = None,
                     ) -> TraceLinkPage:
    items, nxt = paginate(_trace(s).list(s.ctx, revision_id, suspect_only, item_id),
                          lambda x: (x.created_at.isoformat(), str(x.id)), p)
    return TraceLinkPage(items=[_link(x) for x in items], next_cursor=nxt)


@router.post("/revisions/{revision_id}/trace-links", status_code=201, response_model=TraceLinkOut,
             summary=f"Create a trace link {WT1}")
def create_trace_link(revision_id: UUID, body: TraceLinkIn, s: RevisionWriteDep, response: Response) -> TraceLinkOut:
    with edited(response, revision_id):
        x = _trace(s).create(s.ctx, revision_id, body.link_type, body.source_kind, body.source_id, body.target_kind,
                             body.target_id)
    return _link(x)


@router.delete("/revisions/{revision_id}/trace-links/{link_id}", status_code=204,
               summary=f"Delete a trace link (re-trace) {WT1}")
def delete_trace_link(revision_id: UUID, link_id: UUID, s: RevisionWriteDep, response: Response) -> None:
    with edited(response, revision_id):
        _trace(s).delete(s.ctx, revision_id, link_id)


@router.post("/revisions/{revision_id}/trace-links/{link_id}/confirmations", status_code=201,
             response_model=TraceConfirmationOut, summary=f"Confirm a suspect trace link {WT1}")
def confirm_trace_link(revision_id: UUID, link_id: UUID, body: TraceConfirmationIn,
                       s: SessionDep) -> TraceConfirmationOut:
    return TraceConfirmationOut(**_trace(s).confirm(s.ctx, revision_id, link_id, body.change_id, body.rationale).__dict__)


# ------------------------------------------------------------------ V-model board
@router.put("/revisions/{revision_id}/work-products/{entity_id}/tag", response_model=WorkProductTagOut,
            summary=f"Set a work product's V-model stage, ASPICE group and ASIL {WT1}")
def put_work_product_tag(revision_id: UUID, entity_id: UUID, body: WorkProductTagIn, s: RevisionWriteDep,
                         response: Response) -> WorkProductTagOut:
    with edited(response, revision_id):
        t = VModelServiceImpl(s.conn, s.tenant).put_tag(s.ctx, revision_id, entity_id, body.entity_kind, body.v_stage,
                                                         body.process_group, body.base_practice, body.asil)
    return _tag(t)


@router.get("/revisions/{revision_id}/vmodel", response_model=VModelBoardOut,
            summary=f"V-model board of a revision: seven stages, suspect links, review states {WT1}")
def get_vmodel_board(revision_id: UUID, s: SessionDep) -> VModelBoardOut:
    b = VModelServiceImpl(s.conn, s.tenant).board(s.ctx, revision_id)
    return VModelBoardOut(
        revision_id=b.revision_id, compliance_profile=b.compliance_profile, asil_level=b.asil_level,
        stages=[VModelStageOut(v_stage=stage, verified_by=verified_by, items=[VModelItemOut(**i.__dict__) for i in items])
                for stage, verified_by, items in b.stages],
        suspect_link_count=b.suspect_link_count, release_blockers=list(b.release_blockers),
        trace_gaps=[TraceGapOut(**g.__dict__) for g in b.trace_gaps])


# ------------------------------------------------------------------ MOD-15 reviews and approvals
@router.get("/revisions/{revision_id}/reviews", response_model=ReviewRoundPage, summary=f"List review rounds {WT1}")
def list_reviews(revision_id: UUID, p: PageDep, s: SessionDep,
                 subject_id: Annotated[UUID | None, Query()] = None) -> ReviewRoundPage:
    items, nxt = paginate(_review(s).list_reviews(s.ctx, revision_id, subject_id),
                          lambda r: (str(r.subject_id), f"{r.round:09d}"), p)
    return ReviewRoundPage(items=[_round(r) for r in items], next_cursor=nxt)


@router.post("/revisions/{revision_id}/reviews", status_code=201, response_model=ReviewRoundOut,
             summary=f"Record a review round with its findings (the caller is the reviewer) {WT1}")
def create_review(revision_id: UUID, body: ReviewRoundIn, s: SessionDep) -> ReviewRoundOut:
    return _round(_review(s).create_review(
        s.ctx, revision_id, body.subject_kind, body.subject_id, body.round, body.verdict,
        [Finding(**f.model_dump()) for f in body.findings], review_ref=body.review_ref, summary=body.summary))


@router.get("/revisions/{revision_id}/approvals", response_model=ApprovalPage, summary=f"List approvals {WT1}")
def list_approvals(revision_id: UUID, p: PageDep, s: SessionDep,
                   subject_id: Annotated[UUID | None, Query()] = None) -> ApprovalPage:
    items, nxt = paginate(_review(s).list_approvals(s.ctx, revision_id, subject_id),
                          lambda a: (a.decided_at.isoformat(), str(a.id)), p)
    return ApprovalPage(items=[_approval(a) for a in items], next_cursor=nxt)


@router.post("/revisions/{revision_id}/approvals", status_code=201, response_model=ApprovalOut,
             summary=f"Sign off a work product (the caller is the approver) {WT1}")
def create_approval(revision_id: UUID, body: ApprovalIn, s: SessionDep) -> ApprovalOut:
    return _approval(_review(s).create_approval(s.ctx, revision_id, body.subject_kind, body.subject_id, body.review_id,
                                                body.approval_role, body.decision, body.rationale))


# ------------------------------------------------------------------ SEooC assumptions of use (A1, ADR-092 §2.5)
@router.get("/revisions/{revision_id}/assumptions-of-use", response_model=AssumptionOfUsePage,
            summary=f"List the SEooC assumptions of use of a revision {WT1_A1}")
def list_assumptions_of_use(revision_id: UUID, p: PageDep, s: SessionDep,
                            requirement_id: Annotated[UUID | None, Query()] = None) -> AssumptionOfUsePage:
    items = AssumptionServiceImpl(s.conn, s.tenant).list(s.ctx, revision_id, requirement_id)
    page, nxt = paginate(items, lambda a: (a.key, str(a.id)), p)
    return AssumptionOfUsePage(items=[_aou(a) for a in page], next_cursor=nxt)


@router.post("/revisions/{revision_id}/assumptions-of-use", status_code=201, response_model=AssumptionOfUseOut,
             summary=f"Record an assumption of use for a safety requirement (SEooC revisions only) {WT1_A1}")
def create_assumption_of_use(revision_id: UUID, body: AssumptionOfUseIn, s: RevisionWriteDep,
                             response: Response) -> AssumptionOfUseOut:
    with edited(response, revision_id):
        a = AssumptionServiceImpl(s.conn, s.tenant).create(s.ctx, revision_id, body.key, body.requirement_id,
                                                           body.statement)
    return _aou(a)


@router.put("/revisions/{revision_id}/assumptions-of-use/{aou_id}", response_model=AssumptionOfUseOut,
            summary=f"Replace an assumption of use (records a change of the item) {WT1_A1}")
def put_assumption_of_use(revision_id: UUID, aou_id: UUID, body: AssumptionOfUseIn, s: RevisionWriteDep,
                          response: Response) -> AssumptionOfUseOut:
    with edited(response, revision_id):
        a = AssumptionServiceImpl(s.conn, s.tenant).replace(s.ctx, revision_id, aou_id, body.key, body.requirement_id,
                                                            body.statement)
    return _aou(a)


@router.delete("/revisions/{revision_id}/assumptions-of-use/{aou_id}", status_code=204,
               summary=f"Delete an assumption of use of a DRAFT revision {WT1_A1}")
def delete_assumption_of_use(revision_id: UUID, aou_id: UUID, s: RevisionWriteDep, response: Response) -> None:
    with edited(response, revision_id):
        AssumptionServiceImpl(s.conn, s.tenant).delete(s.ctx, revision_id, aou_id)


# ------------------------------------------------------------------ revision profile of pre-0029 revisions (A-17)
@router.put("/revisions/{revision_id}/compliance-profile", response_model=RevisionComplianceOut,
            summary=f"Set the UNKNOWN profile and ASIL level of a revision created before migration 0029 "
                    f"(APPROVER, once) {WT1_A1}")
def put_revision_compliance(revision_id: UUID, body: RevisionComplianceIn, s: SessionDep) -> RevisionComplianceOut:
    r = RevisionProfileServiceImpl(s.conn, s.tenant).set_unknown(s.ctx, revision_id, body.compliance_profile,
                                                                  body.asil_level, body.rationale, body.decision_ref)
    return RevisionComplianceOut(**r.__dict__)
