"""MOD-06 method and analysis-plan routes (task S2-METH, DR-055; API only, screens in UI-02).

NEW routes (S2M-N-08):

* ``GET /methods`` — the method catalogue of the loaded METHOD packages (fidelity DR-015, FIXTURE flag);
* ``GET /revisions/{id}/analyses`` — every analysis the revision's instantiated stages bind, with the plan flag and the
  method resolution;
* ``PUT /revisions/{id}/analyses`` — replace the analysis plan (the engineer's explicit list, DR-055 item 3);
* ``POST /revisions/{id}/analyses:resolve`` — resolve one analysis of the plan (D.11.1) and pin it in lockfile C.

Writes are DRAFT edits with the N-115 If-Match check and send the new version as ETag.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Response

from peep.analysis.plan import AnalysisInfo, AnalysisServiceImpl
from peep.api.deps import PageDep, RevisionWriteDep, Session, SessionDep, edited, paginate
from peep.api.models import (
    AnalysesIn,
    AnalysesOut,
    AnalysisOut,
    AnalysisPage,
    MethodOut,
    MethodPage,
    ResolutionOut,
    ResolveIn,
)

router = APIRouter(tags=["methods"])


def _svc(s: Session) -> AnalysisServiceImpl:
    return AnalysisServiceImpl(s.conn, s.tenant)


def _out(a: AnalysisInfo) -> AnalysisOut:
    r = a.resolution
    return AnalysisOut(stage_path=a.stage_path, topology=a.topology, analysis=a.analysis, binding_key=a.binding_key,
                       required=a.required, candidates=[dict(c) for c in a.candidates], requested=a.requested,
                       resolution=None if r is None else ResolutionOut(**r.__dict__))


@router.get("/methods", response_model=MethodPage,
            summary="List the methods of the loaded METHOD packages (NEW, S2-METH; DR-055)")
def list_methods(p: PageDep, s: SessionDep) -> MethodPage:
    rows = _svc(s).list_methods(s.ctx)
    items, nxt = paginate(rows, lambda m: (m.method, m.version), p)
    return MethodPage(items=[MethodOut(method=m.method, version=m.version, status=m.status, kind=m.kind,
                                       fidelity=m.fidelity, object_type=m.object_type, package_id=m.package_id,
                                       package_version=m.package_version, method_hash=m.method_hash, fixture=m.fixture,
                                       inputs=m.manifest.get("inputs", []), outputs=m.manifest.get("outputs", []),
                                       assumptions=m.manifest.get("assumptions", []),
                                       sources=m.manifest.get("sources", [])) for m in items], next_cursor=nxt)


@router.get("/revisions/{revision_id}/analyses", response_model=AnalysisPage,
            summary="List the analyses the stages bind, with the plan and resolutions (NEW, S2-METH)")
def list_analyses(revision_id: UUID, p: PageDep, s: SessionDep) -> AnalysisPage:
    rows = _svc(s).list_analyses(s.ctx, revision_id)
    items, nxt = paginate(rows, lambda a: (a.stage_path, a.analysis), p)
    return AnalysisPage(items=[_out(a) for a in items], next_cursor=nxt)


@router.put("/revisions/{revision_id}/analyses", response_model=AnalysesOut,
            summary="Replace the analysis plan (NEW, S2-METH; DR-055 item 3)")
def put_analyses(revision_id: UUID, body: AnalysesIn, s: RevisionWriteDep, response: Response) -> AnalysesOut:
    with edited(response, revision_id):
        rows = _svc(s).set_plan(s.ctx, revision_id, [(x.stage_path, x.analysis) for x in body.analyses])
    return AnalysesOut(items=[_out(a) for a in rows])


@router.post("/revisions/{revision_id}/analyses:resolve", response_model=AnalysisOut,
             summary="Resolve one analysis of the plan to a method and pin it in lockfile C (NEW, S2-METH; D.11.1)")
def resolve_analysis(revision_id: UUID, body: ResolveIn, s: RevisionWriteDep, response: Response) -> AnalysisOut:
    with edited(response, revision_id):
        a = _svc(s).resolve(s.ctx, revision_id, body.stage_path, body.analysis, body.method)
    return _out(a)
