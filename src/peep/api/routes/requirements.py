"""Requirement and allocation routes (task S2-RUN-a; FR-REQ-002/003, I-11; DR-057; API only, screens in UI-02).

NEW routes (S2R-N-08):

* ``GET /revisions/{id}/requirements`` and ``GET /revisions/{id}/requirements/{key}``;
* ``POST /revisions/{id}/requirements`` — create; ``PUT /revisions/{id}/requirements/{key}`` — replace every field but
  the key; ``DELETE /revisions/{id}/requirements/{key}`` — also removes its allocations;
* ``GET /revisions/{id}/allocations`` — allocations with their constraint instances and current findings;
* ``POST /revisions/{id}/allocations`` — allocate (DIRECT or DERIVED) and compile; ``DELETE
  /revisions/{id}/allocations/{allocation_id}``.

Writes are DRAFT edits with the N-115 If-Match check and send the new version as ETag.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Response

from peep.analysis.allocations import AllocationInfo, AllocationServiceImpl, AllocationSpec
from peep.api.deps import PageDep, RevisionWriteDep, Session, SessionDep, edited, paginate
from peep.api.models import (
    AllocationIn,
    AllocationOut,
    AllocationPage,
    ConstraintInstanceOut,
    RequirementIn,
    RequirementOut,
    RequirementPage,
)
from peep.revision.requirements import FIELDS, Requirement, RequirementServiceImpl

router = APIRouter(tags=["requirements"])


def _req(s: Session) -> RequirementServiceImpl:
    return RequirementServiceImpl(s.conn, s.tenant)


def _alloc(s: Session) -> AllocationServiceImpl:
    return AllocationServiceImpl(s.conn, s.tenant)


def _rout(r: Requirement) -> RequirementOut:
    return RequirementOut(id=r.id, **{k: getattr(r, k) for k in FIELDS})      # id: A1 (ADR-092 §2.6)


def _aout(a: AllocationInfo) -> AllocationOut:
    i = a.instance
    return AllocationOut(**a.spec.__dict__, id=a.id, findings=list(a.findings), blocking=list(a.blocking),
                         instance=ConstraintInstanceOut(id=i.id, constraint_key=i.constraint_key, definition=i.definition,
                                                        inputs=i.inputs, definition_hash=i.definition_hash))


@router.get("/revisions/{revision_id}/requirements", response_model=RequirementPage,
            summary="List the requirements of a revision (NEW, S2-RUN-a)")
def list_requirements(revision_id: UUID, p: PageDep, s: SessionDep) -> RequirementPage:
    items, nxt = paginate(_req(s).list(s.ctx, revision_id), lambda r: (r.key,), p)
    return RequirementPage(items=[_rout(r) for r in items], next_cursor=nxt)


@router.get("/revisions/{revision_id}/requirements/{key}", response_model=RequirementOut,
            summary="Get one requirement (NEW, S2-RUN-a)")
def get_requirement(revision_id: UUID, key: str, s: SessionDep) -> RequirementOut:
    return _rout(_req(s).get(s.ctx, revision_id, key))


@router.post("/revisions/{revision_id}/requirements", status_code=201, response_model=RequirementOut,
             summary="Create a requirement (NEW, S2-RUN-a; FR-REQ-002)")
def create_requirement(revision_id: UUID, body: RequirementIn, s: RevisionWriteDep, response: Response) -> RequirementOut:
    with edited(response, revision_id):
        r = _req(s).create(s.ctx, revision_id, body.model_dump())
    return _rout(r)


@router.put("/revisions/{revision_id}/requirements/{key}", response_model=RequirementOut,
            summary="Replace a requirement's fields but its key (NEW, S2-RUN-a)")
def put_requirement(revision_id: UUID, key: str, body: RequirementIn, s: RevisionWriteDep,
                    response: Response) -> RequirementOut:
    with edited(response, revision_id):
        r = _req(s).update(s.ctx, revision_id, key, body.model_dump())
    return _rout(r)


@router.delete("/revisions/{revision_id}/requirements/{key}", status_code=204,
               summary="Delete a requirement and its allocations (NEW, S2-RUN-a)")
def delete_requirement(revision_id: UUID, key: str, s: RevisionWriteDep, response: Response) -> None:
    with edited(response, revision_id):
        _req(s).delete(s.ctx, revision_id, key)


@router.get("/revisions/{revision_id}/allocations", response_model=AllocationPage,
            summary="List allocations with their constraint instances and findings (NEW, S2-RUN-a)")
def list_allocations(revision_id: UUID, p: PageDep, s: SessionDep) -> AllocationPage:
    items, nxt = paginate(_alloc(s).list(s.ctx, revision_id), lambda a: (str(a.id),), p)
    return AllocationPage(items=[_aout(a) for a in items], next_cursor=nxt)


@router.post("/revisions/{revision_id}/allocations", status_code=201, response_model=AllocationOut,
             summary="Allocate a requirement (DIRECT or DERIVED) and compile its constraint instance (NEW, S2-RUN-a; I-11)")
def create_allocation(revision_id: UUID, body: AllocationIn, s: RevisionWriteDep, response: Response) -> AllocationOut:
    with edited(response, revision_id):
        a = _alloc(s).create(s.ctx, revision_id, AllocationSpec(**body.model_dump()))
    return _aout(a)


@router.delete("/revisions/{revision_id}/allocations/{allocation_id}", status_code=204,
               summary="Delete an allocation and its constraint instance (NEW, S2-RUN-a)")
def delete_allocation(revision_id: UUID, allocation_id: UUID, s: RevisionWriteDep, response: Response) -> None:
    with edited(response, revision_id):
        _alloc(s).delete(s.ctx, revision_id, allocation_id)
