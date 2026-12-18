"""MOD-16's port for the other modules (I-20; task S6-INTEG, ADR-096).

A module that imports a file (S6-SCH: a KiCad ERC report; S6-KICAD, S7-BUILD, S8-SIM, S8-VV, S8-PCB) lets the engineer
upload it through ``POST /api/v1/uploads`` with its operation, then reads the ACCEPTED upload here, inside its own
transaction, under MOD-16's role::

    from peep.db.session import as_module
    from peep.integration import ports as integ
    with as_module(c, "peep_integ"):
        f = integ.accepted_upload(c, tenant, upload_id, "kicad.erc_report")
    # f.content: the bytes (re-hashed by WP2 on read), f.sha256, f.artifact_id, f.parsed (summary), f.filename,
    # f.scan_status (CLEAN, or SCAN_NOT_CONFIGURED when no scanner is configured — never a pass; carry it forward)
    # and f.scan_engine (None unless a scanner ran)

A rejected, unknown, other-tenant or other-operation upload is refused (UPLOAD_NOT_ACCEPTED / RESOURCE_NOT_FOUND).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from peep.db.session import as_module
from peep.revision import evidence as wp2_evidence
from peep.shared.errors import PortError


@dataclass(frozen=True)
class AcceptedFile:
    upload_id: UUID
    operation: str
    filename: str
    detected_type: str
    sha256: str
    artifact_id: UUID
    parsed: dict[str, Any]
    content: bytes
    scan_status: str                     # CLEAN | SCAN_NOT_CONFIGURED (Q.5 step 3; KB-7: not scanned is not a pass)
    scan_engine: str | None


def accepted_upload(c, tenant: UUID, upload_id: UUID, operation: str) -> AcceptedFile:
    """The ACCEPTED upload ``upload_id`` of ``operation`` with its bytes. Call under ``as_module(c, "peep_integ")``."""
    r = c.execute("SELECT operation, filename, detected_type, sha256, artifact_id, parsed, status, reason_code, "
                  "scan_status, scan_engine FROM integ.upload WHERE id = %s AND tenant_id = %s", (upload_id, tenant)).fetchone()
    if r is None:
        raise PortError("RESOURCE_NOT_FOUND", f"upload {upload_id} not found")
    if r[6] != "ACCEPTED":
        raise PortError("UPLOAD_NOT_ACCEPTED", f"upload {upload_id} was rejected ({r[7]})",
                        details={"upload_id": str(upload_id), "reason": r[7]})
    if r[0] != operation:
        raise PortError("UPLOAD_NOT_ACCEPTED", f"upload {upload_id} is a {r[0]} upload, not {operation}",
                        details={"upload_id": str(upload_id), "reason": f"operation {r[0]}"})
    with as_module(c, "peep_wp2"):
        content, sha, _ = wp2_evidence.read_artifact(c, r[4])
    if sha != r[3].strip():
        raise PortError("ARTIFACT_HASH_MISMATCH", f"upload {upload_id}: the artefact is not the received file",
                        details={"artifact": str(r[4])})
    return AcceptedFile(upload_id, r[0], r[1], r[2], r[3].strip(), r[4], r[5], content, r[8], r[9])
