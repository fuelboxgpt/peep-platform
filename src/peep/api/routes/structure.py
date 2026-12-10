"""MOD-05 design-structure routes. N.2: ``POST /revisions/{id}/stages`` (instantiate),
``POST /revisions/{id}/port-bindings``, ``GET /revisions/{id}/elements?path=…``. NEW: ``POST /revisions/{id}/system-root``
(N-98) and ``POST /revisions/{id}/structure:validate`` (N-99), both needed before instantiate / submit (S1 §5).
NEW, task UI-02 (S2ST-N-04 option a, PROPOSED): ``POST`` / ``GET /revisions/{id}/not-connected`` — declare a terminal
NOT_CONNECTED (S1 §7.2 I-8 ``declare_not_connected``) and list the declarations."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Response

from peep.api.deps import PageDep, RevisionWriteDep, Session, SessionDep, edited, paginate
from peep.api.models import (
    BindingIn,
    ElementOut,
    ElementPage,
    EntityOut,
    FindingOut,
    NotConnectedIn,
    NotConnectedOut,
    StageIn,
    StageOut,
    StagePage,
    StageRecordOut,
    SystemRootIn,
    ValidationOut,
)
from peep.design_model.structure import StructureServiceImpl, stage_to_json
from peep.shared.ids import DesignRevisionId, EntityKind, EntityRef

IdemKey = Annotated[str, Header(alias="Idempotency-Key", min_length=1)]
router = APIRouter(tags=["structure"])
BINDABLE_KINDS = ("DESIGN_OBJECT", "PORT_INSTANCE", "NET_INSTANCE")


def _svc(s: Session) -> StructureServiceImpl:
    return StructureServiceImpl(s.conn, s.tenant)


def _entity(r: EntityRef) -> EntityOut:
    return EntityOut(id=r.id, kind=r.kind.value, revision_id=r.revision)


@router.post("/revisions/{revision_id}/system-root", status_code=201, response_model=EntityOut,
             summary="Create the system root object 'sys' (NEW N-98)")
def create_system_root(revision_id: UUID, body: SystemRootIn, s: RevisionWriteDep, response: Response) -> EntityOut:
    with edited(response, revision_id):
        r = _svc(s).create_system_root(s.ctx, DesignRevisionId(revision_id), body.root_type_key, body.package_ref)
    return _entity(r)


@router.post("/revisions/{revision_id}/stages", status_code=201, response_model=StageOut,
             summary="Instantiate a stage (N.2); Idempotency-Key required")
def instantiate(revision_id: UUID, body: StageIn, s: RevisionWriteDep, response: Response,
                idempotency_key: IdemKey) -> StageOut:
    with edited(response, revision_id):
        r = _svc(s).instantiate(s.ctx, DesignRevisionId(revision_id), body.stage_path, body.topology, body.configuration,
                                idempotency_key)
    return StageOut.model_validate(stage_to_json(r))


@router.get("/revisions/{revision_id}/stages", response_model=StagePage,
            summary="List every recorded stage instantiation with its outcome and, when built, the F.11 counts "
            "(NEW N-122, APPROVED owner 2026-12-08)")
def list_stages(revision_id: UUID, p: PageDep, s: SessionDep) -> StagePage:
    rows = _svc(s).list_stages(s.ctx, DesignRevisionId(revision_id))
    # unique key: one record per instantiate call (stage path, outcome order, idempotency key)
    items, nxt = paginate(rows, lambda x: (x[1].stage_path, "0" if x[1].outcome.value == "INSTANTIATED" else "1", x[0]), p)
    out = []
    for _, st in items:
        body = stage_to_json(st)
        built = st.outcome.value == "INSTANTIATED"
        out.append(StageRecordOut(stage_path=st.stage_path, topology_revision=st.topology_revision.text, outcome=st.outcome.value,
                                  structure_hash=body["structure_hash"], instantiated_structure_hash=body["instantiated_structure_hash"],
                                  counts=st.counts if built else None, findings=body["findings"]))
    return StagePage(items=out, next_cursor=nxt)


@router.post("/revisions/{revision_id}/port-bindings", status_code=201, response_model=EntityOut,
             summary="Bind two ports (N.2)")
def bind_ports(revision_id: UUID, body: BindingIn, s: RevisionWriteDep, response: Response) -> EntityOut:
    rev = DesignRevisionId(revision_id)
    with edited(response, revision_id):
        r = _svc(s).bind_ports(s.ctx, rev, EntityRef(body.port_a, EntityKind.PORT_INSTANCE, rev),
                               EntityRef(body.port_b, EntityKind.PORT_INSTANCE, rev))
    return _entity(r)


@router.post("/revisions/{revision_id}/structure:validate", response_model=ValidationOut,
             summary="Run CV-01…CV-12 and PORT_UNBOUND; store the system report (NEW N-99)")
def validate(revision_id: UUID, s: RevisionWriteDep, response: Response) -> ValidationOut:
    with edited(response, revision_id):
        r = _svc(s).validate_structure(s.ctx, DesignRevisionId(revision_id))
    return ValidationOut(revision_id=r.revision, findings=[FindingOut(code=f.code, severity=f.severity,
                                                                      element_path=f.element_path, message=f.message)
                                                           for f in r.findings])


@router.post("/revisions/{revision_id}/not-connected", status_code=201, response_model=NotConnectedOut,
             summary="Declare a terminal NOT_CONNECTED with a reason; clears its CV-02 finding (NEW, UI-02; S2ST-N-04 "
             "PROPOSED; S1 I-8 declare_not_connected)")
def declare_not_connected(revision_id: UUID, body: NotConnectedIn, s: RevisionWriteDep, response: Response) -> NotConnectedOut:
    rev = DesignRevisionId(revision_id)
    with edited(response, revision_id):
        r = _svc(s).declare_not_connected(s.ctx, rev, body.terminal_path, body.reason.strip())
    return NotConnectedOut(id=r.id, revision_id=revision_id, terminal_path=body.terminal_path, reason=body.reason.strip(),
                           declared_by=s.ctx.actor.id)


@router.get("/revisions/{revision_id}/not-connected", response_model=list[NotConnectedOut],
            summary="The NOT_CONNECTED declarations of a revision, sorted by terminal path (NEW, UI-02; S2ST-N-04 PROPOSED)")
def list_not_connected(revision_id: UUID, s: SessionDep) -> list[NotConnectedOut]:
    return [NotConnectedOut(id=d.id, revision_id=revision_id, terminal_path=d.terminal_path, reason=d.reason,
                            declared_by=d.declared_by)
            for d in _svc(s).list_not_connected(s.ctx, DesignRevisionId(revision_id))]


@router.get("/revisions/{revision_id}/elements", response_model=ElementPage,
            summary="Resolve a path, or list the bindables with their path and type (N.2; fields NEW N-119)")
def elements(revision_id: UUID, p: PageDep, s: SessionDep,
             path: Annotated[str | None, Query(min_length=1)] = None,
             kind: Annotated[str | None, Query(pattern="^(DESIGN_OBJECT|PORT_INSTANCE|NET_INSTANCE)$")] = None) -> ElementPage:
    rev = DesignRevisionId(revision_id)
    if path is not None:
        r = _svc(s).resolve_path(s.ctx, rev, path)
        item = ElementOut(path=r, kind="TERMINAL") if isinstance(r, str) else ElementOut(path=path, kind=r.kind.value, id=r.id)
        return ElementPage(items=[item], next_cursor=None)
    items, nxt = paginate(_svc(s).list_elements(s.ctx, rev, kind), lambda b: (b.kind.value, str(b.id)), p)
    return ElementPage(items=[ElementOut(kind=b.kind.value, id=b.id, path=b.path, type_key=b.type_key, topology=b.topology,
                                         merged_into=b.merged_into) for b in items], next_cursor=nxt)
