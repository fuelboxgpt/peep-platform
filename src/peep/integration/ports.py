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

``f.content`` is the untrusted file. **Never parse it in the API process** (no ``json.loads``, no S-expression reader,
no ``zipfile`` there: PR-S6-INTEG-001/015, LS-23). Read what you need through ``parse_sandboxed`` after the
transaction, with your own projection parser (a function of your module, standard library only)::

    out = integ.parse_sandboxed(f, parser="peep.schematic.erc_parsers:violations")
    # out["summary"], out["result"]: bounded by the operation's max_output_bytes (or the limits you pass)

This is the way S6-SCH, S6-KICAD and S8-SIM read the content of an upload.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from peep.db.session import as_module
from peep.integration.pipeline import refusal_code
from peep.integration.sandbox import run_sandboxed
from peep.integration.sdk import Limits, get_operation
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


def parse_sandboxed(f: AcceptedFile, parser: str | None = None, *, limits: Limits | None = None,
                    schema: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run ``parser`` ("module:function", default: the operation's own) on the accepted file in the sandbox worker
    under ``limits`` (default: the operation's), optionally check the result against ``schema`` there, and return
    ``{"summary", "result"}``. The result is always returned, never over ``limits.max_output_bytes``; a file whose
    result is larger, or that the parser refuses, raises PortError with the catalogued code (SANDBOX_LIMIT_EXCEEDED,
    UPLOAD_PARSE_FAILED …). Call it outside a database transaction: it waits up to ``limits.wall_s``."""
    op = get_operation(f.operation)
    if op is None and (parser is None or limits is None):
        raise PortError("REQ_SCHEMA_INVALID", f"import operation {f.operation} is not registered in this process",
                        details={"field": "operation"})
    use = limits or op.limits
    out = run_sandboxed(parser or op.parser, f.content, f.detected_type, use, schema=schema, need_result=True)
    if not out.ok:
        code = refusal_code(out.code) or "UPLOAD_PARSE_FAILED"
        reason = out.message or "the parser refused the file"
        raise PortError(code, reason if code == out.code else f"{out.code}: {reason}",
                        details={"upload_id": str(f.upload_id), "reason": reason[:500]})
    return out.result
