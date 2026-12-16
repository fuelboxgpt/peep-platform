"""PH-05 locked routes of WT-1 (MOD-01 RBAC, MOD-14 trace links and V-model board, MOD-15 reviews and approvals) —
task PH-05-CONTRACT (ADR-089 §2, §2a, §4, §8); SEooC assumptions of use added by amendment A1 (ADR-092 §2.5).

Contract only: every route answers 501 NOT_IMPLEMENTED until WT-1 builds it (tasks/PH-05/STAGE_PLAN.md). WT-1 replaces
the bodies, never the paths, methods, parameters or bodies (``peep.api.models_ph05``); a change of those is a contract
amendment on ``main``. Revision content writes (trace links, tags) take If-Match like every revision write (N.2).
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from peep.api.deps import PageDep, RevisionWriteDep, SessionDep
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
    ReviewRoundIn,
    ReviewRoundOut,
    ReviewRoundPage,
    RevisionComplianceIn,
    RevisionComplianceOut,
    TraceConfirmationIn,
    TraceConfirmationOut,
    TraceLinkIn,
    TraceLinkOut,
    TraceLinkPage,
    VModelBoardOut,
    WorkProductTagIn,
    WorkProductTagOut,
)
from peep.shared.errors import PortError

router = APIRouter(tags=["compliance"])
WT1 = "(PH-05 WT-1; NEW, PH-05-CONTRACT)"
WT1_A1 = "(PH-05 WT-1; NEW, PH-05-CONTRACT amendment A1, ADR-092)"


def _todo(operation: str):
    raise PortError("NOT_IMPLEMENTED", f"{operation} is part of the locked PH-05 contract; WT-1 builds it",
                    details={"operation": operation})


# ------------------------------------------------------------------ MOD-01 RBAC
@router.get("/memberships", response_model=MembershipPage, summary=f"List the tenant's members and roles {WT1}")
def list_memberships(p: PageDep, s: SessionDep) -> MembershipPage:
    _todo("list_memberships")


@router.put("/memberships/{user_id}/roles", response_model=MembershipOut,
            summary=f"Replace a member's RBAC roles {WT1}")
def put_membership_roles(user_id: UUID, body: MembershipRolesIn, s: SessionDep) -> MembershipOut:
    _todo("put_membership_roles")


# ------------------------------------------------------------------ MOD-14 trace links and suspect marks
@router.get("/revisions/{revision_id}/trace-links", response_model=TraceLinkPage,
            summary=f"List trace links of a revision {WT1}")
def list_trace_links(revision_id: UUID, p: PageDep, s: SessionDep,
                     suspect_only: Annotated[bool, Query()] = False,
                     item_id: Annotated[UUID | None, Query(description="Links whose source or target is this item")] = None,
                     ) -> TraceLinkPage:
    _todo("list_trace_links")


@router.post("/revisions/{revision_id}/trace-links", status_code=201, response_model=TraceLinkOut,
             summary=f"Create a trace link {WT1}")
def create_trace_link(revision_id: UUID, body: TraceLinkIn, s: RevisionWriteDep, response: Response) -> TraceLinkOut:
    _todo("create_trace_link")


@router.delete("/revisions/{revision_id}/trace-links/{link_id}", status_code=204,
               summary=f"Delete a trace link (re-trace) {WT1}")
def delete_trace_link(revision_id: UUID, link_id: UUID, s: RevisionWriteDep, response: Response) -> None:
    _todo("delete_trace_link")


@router.post("/revisions/{revision_id}/trace-links/{link_id}/confirmations", status_code=201,
             response_model=TraceConfirmationOut, summary=f"Confirm a suspect trace link {WT1}")
def confirm_trace_link(revision_id: UUID, link_id: UUID, body: TraceConfirmationIn,
                       s: SessionDep) -> TraceConfirmationOut:
    _todo("confirm_trace_link")


# ------------------------------------------------------------------ V-model board
@router.put("/revisions/{revision_id}/work-products/{entity_id}/tag", response_model=WorkProductTagOut,
            summary=f"Set a work product's V-model stage, ASPICE group and ASIL {WT1}")
def put_work_product_tag(revision_id: UUID, entity_id: UUID, body: WorkProductTagIn, s: RevisionWriteDep,
                         response: Response) -> WorkProductTagOut:
    _todo("put_work_product_tag")


@router.get("/revisions/{revision_id}/vmodel", response_model=VModelBoardOut,
            summary=f"V-model board of a revision: seven stages, suspect links, review states {WT1}")
def get_vmodel_board(revision_id: UUID, s: SessionDep) -> VModelBoardOut:
    _todo("get_vmodel_board")


# ------------------------------------------------------------------ MOD-15 reviews and approvals
@router.get("/revisions/{revision_id}/reviews", response_model=ReviewRoundPage, summary=f"List review rounds {WT1}")
def list_reviews(revision_id: UUID, p: PageDep, s: SessionDep,
                 subject_id: Annotated[UUID | None, Query()] = None) -> ReviewRoundPage:
    _todo("list_reviews")


@router.post("/revisions/{revision_id}/reviews", status_code=201, response_model=ReviewRoundOut,
             summary=f"Record a review round with its findings (the caller is the reviewer) {WT1}")
def create_review(revision_id: UUID, body: ReviewRoundIn, s: SessionDep) -> ReviewRoundOut:
    _todo("create_review")


@router.get("/revisions/{revision_id}/approvals", response_model=ApprovalPage, summary=f"List approvals {WT1}")
def list_approvals(revision_id: UUID, p: PageDep, s: SessionDep,
                   subject_id: Annotated[UUID | None, Query()] = None) -> ApprovalPage:
    _todo("list_approvals")


@router.post("/revisions/{revision_id}/approvals", status_code=201, response_model=ApprovalOut,
             summary=f"Sign off a work product (the caller is the approver) {WT1}")
def create_approval(revision_id: UUID, body: ApprovalIn, s: SessionDep) -> ApprovalOut:
    _todo("create_approval")


# ------------------------------------------------------------------ SEooC assumptions of use (A1, ADR-092 §2.5)
@router.get("/revisions/{revision_id}/assumptions-of-use", response_model=AssumptionOfUsePage,
            summary=f"List the SEooC assumptions of use of a revision {WT1_A1}")
def list_assumptions_of_use(revision_id: UUID, p: PageDep, s: SessionDep,
                            requirement_id: Annotated[UUID | None, Query()] = None) -> AssumptionOfUsePage:
    _todo("list_assumptions_of_use")


@router.post("/revisions/{revision_id}/assumptions-of-use", status_code=201, response_model=AssumptionOfUseOut,
             summary=f"Record an assumption of use for a safety requirement (SEooC revisions only) {WT1_A1}")
def create_assumption_of_use(revision_id: UUID, body: AssumptionOfUseIn, s: RevisionWriteDep,
                             response: Response) -> AssumptionOfUseOut:
    _todo("create_assumption_of_use")


@router.put("/revisions/{revision_id}/assumptions-of-use/{aou_id}", response_model=AssumptionOfUseOut,
            summary=f"Replace an assumption of use (records a change of the item) {WT1_A1}")
def put_assumption_of_use(revision_id: UUID, aou_id: UUID, body: AssumptionOfUseIn, s: RevisionWriteDep,
                          response: Response) -> AssumptionOfUseOut:
    _todo("put_assumption_of_use")


@router.delete("/revisions/{revision_id}/assumptions-of-use/{aou_id}", status_code=204,
               summary=f"Delete an assumption of use of a DRAFT revision {WT1_A1}")
def delete_assumption_of_use(revision_id: UUID, aou_id: UUID, s: RevisionWriteDep, response: Response) -> None:
    _todo("delete_assumption_of_use")


# ------------------------------------------------------------------ revision profile of pre-0029 revisions (A-17)
@router.put("/revisions/{revision_id}/compliance-profile", response_model=RevisionComplianceOut,
            summary=f"Set the UNKNOWN profile and ASIL level of a revision created before migration 0029 "
                    f"(APPROVER, once) {WT1_A1}")
def put_revision_compliance(revision_id: UUID, body: RevisionComplianceIn, s: SessionDep) -> RevisionComplianceOut:
    _todo("put_revision_compliance")
