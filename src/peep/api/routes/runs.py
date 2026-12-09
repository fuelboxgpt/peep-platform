"""Calculation run routes (task S2-RUN-b; TASK_PACKET rev 0.2 PR b; DR-057/058).

``POST /revisions/{id}/runs`` (Idempotency-Key required; 201 for a new run, 200 when the key's run exists),
``GET /runs/{id}``, ``GET /runs/{id}/results``, ``GET /runs/{id}/evidence``. A run is a RECORD: it does not change the
revision's content or version, so it takes no If-Match (S2RB-N-10).
NEW (task S2-REL, S2REL-N-11): ``GET /revisions/{id}/switching`` — interlock and transition checks of the revision's
switching cells through the production evaluator (S1 T2-23); ``sequence`` (repeatable, e.g. ``P,Z,N``) adds sequence
checks.
NEW (task S3-IMP, DR-067, PROPOSED): ``GET /revisions/{id}/impact`` — which results of the revision's runs are
CALC_STALE now and why (P.2, P.4 ``computational``); ``GET /revisions/{id}/impact-preview?changes=…`` — which current
results a change would make stale (N.2, P.4 ``preview_impact``; read-only); ``calc_stale`` and ``stale_reasons`` on
``GET /runs/{id}/results`` and ``staleness`` on ``GET /runs/{id}``.
NEW (task S3-ST, OI-068, PROPOSED): ``POST /revisions/{id}/dependency-edges`` — the authoring ban of S1 T2-20 / N-15:
a VALUE_DEPENDENCY edge is EDGE_TYPE_NOT_AUTHORABLE; no other kind can be authored before the trace graph (OD-14).
"""

from __future__ import annotations

import json
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Response

from peep.analysis import impact as imp
from peep.analysis.edges import DependencyEdgeServiceImpl
from peep.analysis.runs import RunInfo, RunServiceImpl
from peep.analysis.switching import SwitchingServiceImpl
from peep.api.deps import Session, SessionDep
from peep.api.models import (
    ChangeOut,
    ConstraintResultOut,
    DependencyEdgeIn,
    EvidenceLinkOut,
    EvidenceOut,
    ImpactPreviewOut,
    ImpactReportOut,
    ImpactRunOut,
    RunOut,
    RunOutputOut,
    RunResultsOut,
    RunStalenessOut,
    StaleOutputOut,
    StaleResultOut,
)
from peep.shared.errors import PortError

router = APIRouter(tags=["runs"])
IdemKey = Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=200)]


def _svc(s: Session) -> RunServiceImpl:
    return RunServiceImpl(s.conn, s.tenant)


def _out(r: RunInfo) -> RunOut:
    return RunOut(id=r.id, revision_id=r.revision, status=r.status, idempotency_key=r.idempotency_key,
                  plan_hash=r.plan_hash, input_snapshot_hash=r.input_snapshot_hash, lockfile_hash=r.lockfile_hash,
                  output_hash=r.output_hash, runtime_manifest=r.runtime_manifest, findings=list(r.findings),
                  revision_state=r.revision_state, started_at=r.started_at, completed_at=r.completed_at,
                  assessment=r.assessment, assessment_reasons=list(r.assessment_reasons), counts=r.counts,
                  assessment_coverage=r.coverage)


@router.post("/revisions/{revision_id}/runs", status_code=201, response_model=RunOut,
             summary="Run the revision's methods and rules once and store results, assessment and evidence (S2-RUN-b)")
def start_run(revision_id: UUID, s: SessionDep, response: Response, idempotency_key: IdemKey) -> RunOut:
    run, created = _svc(s).start(s.ctx, revision_id, idempotency_key)
    if not created:
        response.status_code = 200
    return _out(run)


def _impact(s: Session) -> imp.ImpactServiceImpl:
    return imp.ImpactServiceImpl(s.conn, s.tenant)


@router.get("/runs/{run_id}", response_model=RunOut,
            summary="Get a calculation run with its staleness (S2-RUN-b; staleness NEW, S3-IMP)")
def get_run(run_id: UUID, s: SessionDep) -> RunOut:
    r = _svc(s).get(s.ctx, run_id)
    rep = _impact(s).report(s.ctx, r.revision)
    st = rep.run(run_id)
    out = _out(r)
    if st is not None:
        out.staleness = RunStalenessOut(current=st.current, fingerprinted=st.fingerprinted,
                                        stale_outputs=len(st.outputs), stale_constraint_results=len(st.results),
                                        revision_state=rep.revision_state)
    return out


@router.get("/runs/{run_id}/results", response_model=RunResultsOut,
            summary="Method outputs per context and rule results of a run, each with CALC_STALE (S2-RUN-b; S3-IMP)")
def get_results(run_id: UUID, s: SessionDep) -> RunResultsOut:
    svc = _svc(s)
    outs, res = svc.results(s.ctx, run_id)
    st = _impact(s).report(s.ctx, svc.get(s.ctx, run_id).revision).run(run_id)

    def flag(why: list[str] | None) -> dict:
        return {"calc_stale": bool(why), "stale_reasons": list(why or [])}
    return RunResultsOut(
        run_id=run_id,
        method_outputs=[RunOutputOut(**o, **flag(st and st.stale_output(o["binding_key"], o["context_key"])))
                        for o in outs],
        results=[ConstraintResultOut(**r, **flag(st and st.stale_result(str(r["constraint_instance_id"]),
                                                                        r["context_key"])))
                 for r in res])


def _run_out(r: imp.RunStaleness) -> ImpactRunOut:
    return ImpactRunOut(run_id=r.run_id, status=r.status, current=r.current, fingerprinted=r.fingerprinted,
                        stale_outputs=[StaleOutputOut(**o) for o in r.outputs],
                        stale_constraint_results=[StaleResultOut(**x) for x in r.results])


@router.get("/revisions/{revision_id}/impact", response_model=ImpactReportOut, tags=["analysis"],
            summary="Which results of the revision's runs are CALC_STALE now, and why (NEW, S3-IMP; P.2, P.4)")
def impact_report(revision_id: UUID, s: SessionDep) -> ImpactReportOut:
    rep = _impact(s).report(s.ctx, revision_id)
    by_def: dict[str, int] = {}
    for o in (o for r in rep.runs for o in r.outputs):
        by_def[o["definition"]] = by_def.get(o["definition"], 0) + 1
    return ImpactReportOut(revision_id=revision_id, revision_state=rep.revision_state,
                           state_fingerprint=rep.state_fingerprint, completeness=rep.completeness, note=rep.note,
                           **rep.totals(), by_definition=[{"definition": d, "count": n} for d, n in sorted(by_def.items())],
                           runs=[_run_out(r) for r in rep.runs])


@router.get("/revisions/{revision_id}/impact-preview", response_model=ImpactPreviewOut, tags=["analysis"],
            summary="Which current results a change would make stale; writes nothing (NEW, S3-IMP; N.2, P.4)")
def impact_preview(revision_id: UUID, s: SessionDep,
                   changes: Annotated[str | None, Query(max_length=100_000, description=(
                       'Required. JSON array of {"path", "definition", "context"} (1 to 200), URL-encoded'))] = None
                   ) -> ImpactPreviewOut:
    def specs_of() -> list[imp.ChangeSpec]:              # parsed after the revision is found (404 before 422)
        if changes is None:
            raise PortError("REQ_SCHEMA_INVALID", "the query parameter changes is required", details={"field": "changes"})
        try:
            raw = json.loads(changes)
        except ValueError as e:
            raise PortError("REQ_SCHEMA_INVALID", "changes is not JSON", details={"field": "changes"}) from e
        return imp.parse_changes(raw)
    rep, would, specs = _impact(s).preview(s.ctx, revision_id, specs_of)
    runs = [_run_out(r) for r in would.values()]
    return ImpactPreviewOut(revision_id=revision_id, revision_state=rep.revision_state,
                            changes=[ChangeOut(path=c.path, definition=c.definition, context=c.context) for c in specs],
                            completeness=rep.completeness, note=rep.note, would_stale_runs=len(runs),
                            would_stale_outputs=sum(len(r.stale_outputs) for r in runs),
                            would_stale_constraint_results=sum(len(r.stale_constraint_results) for r in runs),
                            runs=runs)


@router.get("/runs/{run_id}/evidence", response_model=EvidenceOut,
            summary="The run's evidence and its artefact, hash verified on read (S2-RUN-b)")
def get_evidence(run_id: UUID, s: SessionDep) -> EvidenceOut:
    ev, content, links = _svc(s).evidence(s.ctx, run_id)
    return EvidenceOut(id=ev.id, run_id=run_id, evidence_type=ev.evidence_type, fidelity=ev.fidelity, status=ev.status,
                       artifact_id=ev.artifact_id, sha256=ev.sha256, size_bytes=ev.size_bytes, media_type=ev.media_type,
                       document=json.loads(content), links=[EvidenceLinkOut(**k) for k in links])


@router.get("/revisions/{revision_id}/switching", tags=["analysis"],
            summary="Interlock and transition checks of the revision's switching cells (NEW, S2-REL; S1 T2-23)")
def switching_checks(revision_id: UUID, s: SessionDep,
                     sequence: Annotated[list[str] | None, Query(description="states, comma-separated, e.g. P,Z,N",
                                                                  max_length=10)] = None) -> list[dict]:
    seqs = [[x.strip() for x in q.split(",") if x.strip()] for q in (sequence or [])]
    return SwitchingServiceImpl(s.conn, s.tenant).check_revision(s.ctx, revision_id, seqs)


@router.post("/revisions/{revision_id}/dependency-edges", status_code=201, response_model=None,
             summary="Author a dependency edge: a VALUE_DEPENDENCY edge is derived by the planner and refused with "
                     "EDGE_TYPE_NOT_AUTHORABLE; no kind can be authored before the trace graph, OD-14 (NEW, S3-ST; "
                     "S1 T2-20 / N-15, OI-068; PROPOSED)")
def author_dependency_edge(revision_id: UUID, body: DependencyEdgeIn, s: SessionDep) -> None:
    DependencyEdgeServiceImpl(s.conn, s.tenant).author(s.ctx, revision_id, body.edge_kind)
