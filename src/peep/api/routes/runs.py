"""Calculation run routes (task S2-RUN-b; TASK_PACKET rev 0.2 PR b; DR-057/058).

``POST /revisions/{id}/runs`` (Idempotency-Key required; 201 for a new run, 200 when the key's run exists),
``GET /runs/{id}``, ``GET /runs/{id}/results``, ``GET /runs/{id}/evidence``. A run is a RECORD: it does not change the
revision's content or version, so it takes no If-Match (S2RB-N-10).
NEW (task S2-REL, S2REL-N-11): ``GET /revisions/{id}/switching`` — interlock and transition checks of the revision's
switching cells through the production evaluator (S1 T2-23); ``sequence`` (repeatable, e.g. ``P,Z,N``) adds sequence
checks.
"""

from __future__ import annotations

import json
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Response

from peep.analysis.runs import RunInfo, RunServiceImpl
from peep.analysis.switching import SwitchingServiceImpl
from peep.api.deps import Session, SessionDep
from peep.api.models import (
    ConstraintResultOut,
    EvidenceLinkOut,
    EvidenceOut,
    RunOut,
    RunOutputOut,
    RunResultsOut,
)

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


@router.get("/runs/{run_id}", response_model=RunOut, summary="Get a calculation run (S2-RUN-b)")
def get_run(run_id: UUID, s: SessionDep) -> RunOut:
    return _out(_svc(s).get(s.ctx, run_id))


@router.get("/runs/{run_id}/results", response_model=RunResultsOut,
            summary="Method outputs per context and rule results of a run (S2-RUN-b)")
def get_results(run_id: UUID, s: SessionDep) -> RunResultsOut:
    outs, res = _svc(s).results(s.ctx, run_id)
    return RunResultsOut(run_id=run_id, method_outputs=[RunOutputOut(**o) for o in outs],
                         results=[ConstraintResultOut(**r) for r in res])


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
