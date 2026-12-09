"""WP2's evidence port: content-addressed artefacts, evidence references and assessment records (task S2-RUN-b).

WP2 owns ``wp2.artifact``, ``wp2.evidence`` and ``wp2.assessment_record`` (M_data, S1 §6.2). WP5's run service calls
these functions inside its own transaction under ``as_module(c, "peep_wp2")``. All three are RECORD rows: insert-only.

An artefact is stored once per tenant and content hash (canonical JSON in S2, DR-057 item 4); reading it re-hashes the
bytes and refuses a mismatch with ARTIFACT_HASH_MISMATCH (packet acceptance 5).
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from peep.shared.canonical import sha256_hex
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
                      reasons: list[str], coverage: dict[str, Any] | None = None) -> UUID:
    """``coverage``: what the verdict covers (PR-S2ST-002): the scope and the HARD topology rules not evaluated."""
    aid = uuid.uuid4()
    _register(c, tenant, "ASSESSMENT_RECORD", aid, revision)
    c.execute("INSERT INTO wp2.assessment_record (tenant_id, id, design_revision_id, run_id, assessment, counts, reasons, "
              "coverage) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
              (tenant, aid, revision, run_id, assessment, Jsonb(counts), Jsonb(reasons),
               None if coverage is None else Jsonb(coverage)))
    return aid


#: columns of one evidence link, in the order ``record_links`` takes and ``links_of`` returns them
LINK_FIELDS = ("target_kind", "result_id", "binding_key", "output", "definition", "element_path", "element_kind",
               "context_key", "governing_context_key")


def record_links(c, tenant: UUID, revision: UUID, evidence_id: UUID, links: list[dict[str, Any]]) -> int:
    """What the evidence supports (S1 T2-11 "links to the result, element path and context"; P-24): one row per
    stored rule result or method output of the producing run, in the order given. RECORD rows."""
    for n, k in enumerate(links):
        c.execute("INSERT INTO wp2.evidence_link (tenant_id, evidence_id, design_revision_id, link_no, target_kind, "
                  "result_id, result_kind, binding_key, output, definition, element_path, element_kind, context_key, "
                  "governing_context_key) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (tenant, evidence_id, revision, n, k["target_kind"], k.get("result_id"),
                   "CONSTRAINT_RESULT" if k.get("result_id") else None, k.get("binding_key"), k.get("output"),
                   k.get("definition"), k["element_path"], k["element_kind"], k.get("context_key"),
                   k.get("governing_context_key")))
    return len(links)


def links_of(c, evidence_id: UUID) -> list[dict[str, Any]]:
    return [dict(zip(LINK_FIELDS, r, strict=True)) for r in c.execute(
        f"SELECT {', '.join(LINK_FIELDS)} FROM wp2.evidence_link WHERE evidence_id = %s ORDER BY link_no",
        (evidence_id,)).fetchall()]


def evidence_of(c, run_id: UUID) -> EvidenceInfo | None:
    r = c.execute("SELECT e.id, e.evidence_type, e.fidelity, e.status, a.id, a.sha256, a.size_bytes, a.media_type "
                  "FROM wp2.evidence e JOIN wp2.artifact a ON a.id = e.artifact_id WHERE e.producer_id = %s",
                  (run_id,)).fetchone()
    return None if r is None else EvidenceInfo(r[0], r[1], r[2], r[3], r[4], r[5].strip(), r[6], r[7])


def has_evidence(c, run_id: UUID) -> bool:
    """Whether any evidence row names the run as its producer (with or without an artefact)."""
    return c.execute("SELECT 1 FROM wp2.evidence WHERE producer_id = %s LIMIT 1", (run_id,)).fetchone() is not None


def assessment_of(c, run_id: UUID) -> tuple[str, dict[str, Any], list[str], dict[str, Any] | None] | None:
    """(assessment, counts, reasons, coverage) of the run; coverage is None for a record stored before 0014."""
    r = c.execute("SELECT assessment, counts, reasons, coverage FROM wp2.assessment_record WHERE run_id = %s",
                  (run_id,)).fetchone()
    return None if r is None else (r[0], r[1], r[2], r[3])


def verified_run_document(c, run_id: UUID, artifact_id: UUID | None, output_hash: str,
                          input_hash: str, plan_hash: str) -> tuple[dict[str, Any] | None, list[str]]:
    """(the run's evidence document, integrity findings) for a replay (PR-S2ST-004): the evidence row names the run's
    artefact, the artefact's bytes give its sha256, and the document's own hashes and its recomputed output hash are
    the run's. Any finding means the stored evidence is not what the run produced."""
    ev = evidence_of(c, run_id)
    if artifact_id is None or ev is None:
        return None, [f"run {run_id}: the evidence reference or the artefact of a completed run is missing"]
    out: list[str] = []
    if ev.artifact_id != artifact_id:
        out.append(f"run {run_id}: its evidence names artefact {ev.artifact_id}, the run names {artifact_id}")
    try:
        content, _, _ = read_artifact(c, artifact_id)
    except PortError as e:
        return None, out + [f"run {run_id}: {e.code}: {e.message}"]
    try:
        doc = json.loads(content)
        claimed = (doc["output_hash"], doc["input_snapshot_hash"], doc["plan_hash"])
        recomputed = sha256_hex(doc["outputs"])
    except (ValueError, KeyError, TypeError) as e:
        return None, out + [f"run {run_id}: the evidence artefact is not a run document ({type(e).__name__})"]
    if claimed != (output_hash, input_hash, plan_hash):
        out.append(f"run {run_id}: the evidence artefact carries other hashes than the run record")
    if recomputed != output_hash:
        out.append(f"run {run_id}: the outputs in the evidence artefact do not give the run's output_hash")
    return doc, out
