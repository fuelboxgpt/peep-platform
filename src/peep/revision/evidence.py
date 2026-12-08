"""WP2's evidence port: content-addressed artefacts, evidence references and assessment records (task S2-RUN-b).

WP2 owns ``wp2.artifact``, ``wp2.evidence`` and ``wp2.assessment_record`` (M_data, S1 §6.2). WP5's run service calls
these functions inside its own transaction under ``as_module(c, "peep_wp2")``. All three are RECORD rows: insert-only.

An artefact is stored once per tenant and content hash (canonical JSON in S2, DR-057 item 4); reading it re-hashes the
bytes and refuses a mismatch with ARTIFACT_HASH_MISMATCH (packet acceptance 5).
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from peep.shared.errors import PortError

MEDIA_JSON = "application/json"
RETENTION = "RUN_EVIDENCE"            # S2 retention class of run artefacts (S2RB-N-08); policies come with S9


@dataclass(frozen=True)
class EvidenceInfo:
    id: UUID
    evidence_type: str
    fidelity: str
    status: str
    artifact_id: UUID
    sha256: str
    size_bytes: int
    media_type: str


def store_artifact(c, tenant: UUID, content: bytes, media_type: str = MEDIA_JSON) -> tuple[UUID, str]:
    """(artefact id, sha256); an artefact with the same bytes is reused (content-addressed)."""
    sha = hashlib.sha256(content).hexdigest()
    # concurrent runs may store the same bytes: insert once, then read the row back (PR-S2RUNB-002)
    c.execute("INSERT INTO wp2.artifact (tenant_id, id, sha256, size_bytes, media_type, storage_uri, classification, "
              "retention_class, content) VALUES (%s,%s,%s,%s,%s,%s,'INTERNAL',%s,%s) "
              "ON CONFLICT (tenant_id, sha256) DO NOTHING",
              (tenant, uuid.uuid4(), sha, len(content), media_type, f"db:sha256:{sha}", RETENTION, content))
    return c.execute("SELECT id FROM wp2.artifact WHERE tenant_id = %s AND sha256 = %s",
                     (tenant, sha)).fetchone()[0], sha                 # not only RLS (PR-S2RUNB-011)


def read_artifact(c, artifact_id: UUID) -> tuple[bytes, str, str]:
    """(bytes, sha256, media type), re-hashed on read."""
    row = c.execute("SELECT content, sha256, media_type FROM wp2.artifact WHERE id = %s", (artifact_id,)).fetchone()
    if row is None:
        raise PortError("RESOURCE_NOT_FOUND", f"artefact {artifact_id} not found")
    content, sha, media = bytes(row[0]), row[1].strip(), row[2]
    if hashlib.sha256(content).hexdigest() != sha:
        raise PortError("ARTIFACT_HASH_MISMATCH", f"artefact {artifact_id} does not match its sha256; quarantine it",
                        details={"artifact_id": str(artifact_id)})
    return content, sha, media


def _register(c, tenant: UUID, kind: str, rid: UUID, revision: UUID) -> None:
    c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
              "VALUES (%s,%s,%s,true,'RECORD',%s)", (tenant, rid, kind, revision))


def record_evidence(c, tenant: UUID, revision: UUID, run_id: UUID, fidelity: str, artifact_id: UUID) -> UUID:
    """A CALCULATION evidence reference produced by the run, status REVIEW_REQUIRED (packet PR b)."""
    eid = uuid.uuid4()
    _register(c, tenant, "EVIDENCE_REFERENCE", eid, revision)
    c.execute("INSERT INTO wp2.evidence (tenant_id, id, design_revision_id, evidence_type, fidelity, status, producer_id, "
              "producer_kind, artifact_id) VALUES (%s,%s,%s,'CALCULATION',%s,'REVIEW_REQUIRED',%s,'CALCULATION_RUN',%s)",
              (tenant, eid, revision, fidelity, run_id, artifact_id))
    return eid


def record_assessment(c, tenant: UUID, revision: UUID, run_id: UUID, assessment: str, counts: dict[str, Any],
                      reasons: list[str]) -> UUID:
    aid = uuid.uuid4()
    _register(c, tenant, "ASSESSMENT_RECORD", aid, revision)
    c.execute("INSERT INTO wp2.assessment_record (tenant_id, id, design_revision_id, run_id, assessment, counts, reasons) "
              "VALUES (%s,%s,%s,%s,%s,%s,%s)", (tenant, aid, revision, run_id, assessment, Jsonb(counts), Jsonb(reasons)))
    return aid


def evidence_of(c, run_id: UUID) -> EvidenceInfo | None:
    r = c.execute("SELECT e.id, e.evidence_type, e.fidelity, e.status, a.id, a.sha256, a.size_bytes, a.media_type "
                  "FROM wp2.evidence e JOIN wp2.artifact a ON a.id = e.artifact_id WHERE e.producer_id = %s",
                  (run_id,)).fetchone()
    return None if r is None else EvidenceInfo(r[0], r[1], r[2], r[3], r[4], r[5].strip(), r[6], r[7])


def assessment_of(c, run_id: UUID) -> tuple[str, dict[str, Any], list[str]] | None:
    r = c.execute("SELECT assessment, counts, reasons FROM wp2.assessment_record WHERE run_id = %s", (run_id,)).fetchone()
    return None if r is None else (r[0], r[1], r[2])
