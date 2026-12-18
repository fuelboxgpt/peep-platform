"""Q.5 file pipeline: one safe path for every uploaded or tool-returned file (task S6-INTEG, ADR-096).

Steps for one file of an import operation (``peep.integration.sdk``):

1. SHA-256 over the received bytes only (never the name: KB-6), size checked against the operation's limit;
2. type by content (``sandbox.detect_type``) against the operation's allow-list (KB-2);
3. malware scan through the ``Scanner`` hook; with no engine configured the upload records ``SCAN_NOT_CONFIGURED``,
   which is never a pass (KB-7; engine TBD, R.3);
4. archive limits and unsafe members, 5. parsing, 6. the parsed result against the operation's JSON Schema — all three
   in the sandbox worker under its limits (``sandbox.run_sandboxed``; the API process never walks the untrusted
   structure: PR-S6-INTEG-001) — then the operation's database validator, if any, on the bounded result;

then one record (``integ.upload``, insert-only): ACCEPTED with the bytes promoted to ``wp2.artifact`` through WP2's
evidence port, or REJECTED with the reason code and the bytes kept in ``integ.quarantine_blob`` (write-only for the
application). A rejection is answered with its catalogued code and the upload id in ``details``.

Idempotency (N.2/N.6): unique on (tenant, Idempotency-Key); the same key with the same operation, file name and bytes
returns the first record (a rejection is answered again with the same code); with anything else
IDEMPOTENCY_KEY_REUSED. Two concurrent requests with one key both run the checks; the database keeps one row and both
answer with it (KB-5).
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from peep.db.session import as_module, unit_of_work
from peep.integration import operations as _builtin  # noqa: F401  (registers the built-in operations)
from peep.integration.sandbox import detect_type, run_sandboxed
from peep.integration.sdk import ImportOperation, Scanner, get_operation
from peep.revision import evidence as wp2_evidence
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

ROLE = "peep_integ"
MEDIA = {"JSON": "application/json", "ZIP": "application/zip", "KICAD_SCH": "text/plain", "KICAD_PCB": "text/plain",
         "KICAD_SYM": "text/plain", "TEXT": "text/plain", "XML": "application/xml"}
#: Code families a parser or validator may give; the code must also be a REQUEST code of the catalogue. Anything else
#: is reported as UPLOAD_PARSE_FAILED, the original code kept in the reason (PR-S6-INTEG-002, LS-12).
REFUSAL = re.compile(r"^(UPLOAD_[A-Z_]+|SANDBOX_[A-Z_]+|MANUAL_IMPORT_[A-Z_]+)$")
CATALOGUE = Path(__file__).resolve().parents[3] / "contracts" / "errors" / "error_codes.json"


@lru_cache(maxsize=1)
def _request_codes() -> frozenset[str]:
    doc = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    return frozenset(c["code"] for c in doc["codes"] if c.get("surface") == "REQUEST")


def refusal_code(code: Any) -> str | None:
    """``code`` if a parser or validator may refuse a file with it (catalogued REQUEST code of the families), else
    None."""
    if isinstance(code, str) and REFUSAL.match(code) and code in _request_codes():
        return code
    return None
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_COLS = ("id, operation, filename, sha256, size_bytes, detected_type, status, reason_code, reason, scan_status, "
         "scan_engine, sandbox, parsed, artifact_id, manual_package_id, request_hash, uploaded_by, created_at")


class _LostRace(Exception):
    """Another request with the same Idempotency-Key recorded its upload first."""


@dataclass(frozen=True)
class UploadInfo:
    id: UUID
    operation: str
    filename: str
    sha256: str
    size_bytes: int
    detected_type: str
    status: str                       # ACCEPTED | REJECTED
    reason_code: str | None
    reason: str | None
    scan_status: str
    scan_engine: str | None
    sandbox: dict[str, Any]
    parsed: dict[str, Any] | None
    artifact_id: UUID | None
    manual_package_id: UUID | None
    uploaded_by: UUID
    created_at: Any
    result: Any = field(default=None, compare=False)       # full parsed result, only on the call that parsed it


@dataclass
class _Decision:
    detected_type: str
    status: str = "ACCEPTED"
    reason_code: str | None = None
    reason: str | None = None
    scan_status: str = "NOT_RUN"
    scan_engine: str | None = None
    sandbox: dict[str, Any] = field(default_factory=lambda: {"run": False})
    summary: Any = None
    result: Any = None
    manual_package_id: UUID | None = None

    def reject(self, code: str, reason: str) -> _Decision:
        if refusal_code(code) is None:                    # an uncatalogued parser code never reaches the edge
            code, reason = "UPLOAD_PARSE_FAILED", f"{str(code)[:100]}: {reason}"
        self.status, self.reason_code, self.reason = "REJECTED", code, str(reason)[:2000]
        return self


def clean_filename(name: Any) -> str:
    """The last path part of the client's file name, used as a label only (never as a path)."""
    if not isinstance(name, str):
        raise PortError("REQ_SCHEMA_INVALID", "the file needs a name", details={"field": "file"})
    base = re.split(r"[\\/]", name)[-1].strip()
    if not base or len(base) > 255 or _CONTROL.search(base) or base in (".", ".."):
        raise PortError("REQ_SCHEMA_INVALID", "file name: 1 to 255 characters, no control characters",
                        details={"field": "file"})
    return base


def _row(r) -> UploadInfo:
    return UploadInfo(r[0], r[1], r[2], r[3].strip(), r[4], r[5], r[6], r[7], r[8], r[9], r[10], r[11], r[12], r[13],
                      r[14], r[16], r[17])


def _refusal(info: UploadInfo) -> PortError:
    details = {"upload_id": str(info.id), "operation": info.operation, "detected_type": info.detected_type,
               "reason": info.reason}
    return PortError(info.reason_code, info.reason or info.reason_code, details=details)


class UploadServiceImpl:
    def __init__(self, conn, tenant: UUID, scanner: Scanner | None = None) -> None:
        self.conn = conn
        self.tenant = tenant
        self.scanner = scanner

    # -------------------------------------------------------------------------------------------------- reads
    def get(self, ctx: CallContext, upload_id: UUID) -> UploadInfo:
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            r = c.execute(f"SELECT {_COLS} FROM integ.upload WHERE id = %s AND tenant_id = %s",
                          (upload_id, self.tenant)).fetchone()
        if r is None:
            raise PortError("RESOURCE_NOT_FOUND", f"upload {upload_id} not found")
        return _row(r)

    def list(self, ctx: CallContext) -> list[UploadInfo]:
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            rows = c.execute(f"SELECT {_COLS} FROM integ.upload WHERE tenant_id = %s ORDER BY created_at, id",
                             (self.tenant,)).fetchall()
        return [_row(r) for r in rows]

    # -------------------------------------------------------------------------------------------------- write
    def upload(self, ctx: CallContext, operation: str, filename: Any, data: bytes,
               idempotency_key: str) -> tuple[UploadInfo, bool]:
        """Run Q.5 on one file and record the outcome. Returns (record, created); a REJECTED outcome is raised as its
        PortError after the record is committed. Timeout: the operation's sandbox wall time plus the database."""
        op = get_operation(operation) if isinstance(operation, str) else None
        if op is None:
            raise PortError("REQ_SCHEMA_INVALID", f"unknown import operation {operation!r}",
                            details={"field": "operation"})
        if not isinstance(idempotency_key, str) or not 1 <= len(idempotency_key) <= 200:
            raise PortError("REQ_SCHEMA_INVALID", "an Idempotency-Key of 1 to 200 characters is required",
                            details={"field": "Idempotency-Key"})
        name = clean_filename(filename)
        if not isinstance(data, bytes | bytearray):
            raise PortError("REQ_SCHEMA_INVALID", "the file content is missing", details={"field": "file"})
        data = bytes(data)
        sha = hashlib.sha256(data).hexdigest()                          # step 1: bytes only
        rhash = sha256_hex({"operation": op.name, "filename": name, "sha256": sha})
        prior = self._by_key(idempotency_key)
        if prior is not None:
            return self._replay(prior, rhash, idempotency_key)
        d = self._decide(op, data)
        info = self._record(ctx, op, name, data, sha, rhash, idempotency_key, d)
        if info is None:                                                # another request with the key won
            return self._replay(self._by_key(idempotency_key), rhash, idempotency_key)
        info = UploadInfo(**{**info.__dict__, "result": d.result})
        if info.status == "REJECTED":
            raise _refusal(info)
        return info, True

    def _by_key(self, key: str) -> tuple[UploadInfo, str] | None:
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            r = c.execute(f"SELECT {_COLS} FROM integ.upload WHERE tenant_id = %s AND idempotency_key = %s",
                          (self.tenant, key)).fetchone()
        if r is None:
            return None
        return _row(r), r[15].strip()

    def _replay(self, prior: tuple[UploadInfo, str] | None, rhash: str, key: str) -> tuple[UploadInfo, bool]:
        if prior is None:                                   # cannot happen: the conflicting row is committed
            raise PortError("RESOURCE_NOT_FOUND", f"upload with Idempotency-Key {key} not found")
        info, prior_hash = prior
        if prior_hash != rhash:
            raise PortError("IDEMPOTENCY_KEY_REUSED", f"Idempotency-Key {key} was used for another upload",
                            details={"key": key, "upload_id": str(info.id)})
        if info.status == "REJECTED":
            raise _refusal(info)
        return info, False

    def _decide(self, op: ImportOperation, data: bytes) -> _Decision:
        if not data:
            return _Decision("EMPTY").reject("UPLOAD_EMPTY", "the file is empty")
        d = _Decision(detect_type(data))                                # step 2
        if len(data) > op.limits.max_bytes:
            return d.reject("UPLOAD_TOO_LARGE", f"{len(data)} bytes; {op.name} accepts at most {op.limits.max_bytes}")
        if d.detected_type not in op.allowed_types:
            return d.reject("UPLOAD_TYPE_REFUSED", f"the content is {d.detected_type}; {op.name} accepts "
                            f"{', '.join(sorted(op.allowed_types))} (decided by content, not by the file name)")
        if self.scanner is None:                                        # step 3
            d.scan_status = "SCAN_NOT_CONFIGURED"
        else:
            try:
                engine, clean = self.scanner.scan(data)
            except Exception as e:  # noqa: BLE001 — a failing scanner refuses the file (fail closed)
                return d.reject("UPLOAD_SCAN_FAILED", f"the malware scan did not complete ({type(e).__name__})")
            d.scan_engine = str(engine)[:100] or "unnamed"
            d.scan_status = "CLEAN" if clean else "INFECTED"
            if not clean:
                return d.reject("UPLOAD_MALWARE_DETECTED", f"the malware scan ({d.scan_engine}) found a threat")
        out = run_sandboxed(op.parser, data, d.detected_type, op.limits,         # steps 4, 5 and 6, all bounded
                            schema=op.schema, need_result=op.validator is not None)
        d.sandbox = {"run": True, **(out.record or {})}
        if not out.ok:
            return d.reject(out.code or "UPLOAD_PARSE_FAILED", out.message or "the parser refused the file")
        d.summary, d.result = out.result["summary"], out.result["result"]
        if op.validator is not None:
            with unit_of_work(self.conn, ROLE, self.tenant) as c:
                verdict = op.validator(c, self.tenant, d.result)
            if verdict is not None:
                return d.reject(*verdict)
        if op.name == "manual_import.package" and d.result is not None:   # its validator checked the manifest
            d.manual_package_id = UUID(d.result["manifest"]["input_package_id"])
        if not isinstance(d.summary, dict):
            d.summary = {"value": d.summary}
        return d

    def _record(self, ctx: CallContext, op: ImportOperation, name: str, data: bytes, sha: str, rhash: str, key: str,
                d: _Decision) -> UploadInfo | None:
        """One transaction: artefact (if ACCEPTED) and upload row, or quarantine row. When another request with the
        key won the race, the whole transaction is rolled back, so the loser leaves no artefact (PR-S6-INTEG-003)."""
        try:
            return self._record_tx(ctx, op, name, data, sha, rhash, key, d)
        except _LostRace:
            return None

    def _record_tx(self, ctx: CallContext, op: ImportOperation, name: str, data: bytes, sha: str, rhash: str,
                   key: str, d: _Decision) -> UploadInfo:
        uid = uuid.uuid4()
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            art = None
            if d.status == "ACCEPTED":
                with as_module(c, "peep_wp2"):
                    art, art_sha = wp2_evidence.store_artifact(c, self.tenant, data,
                                                               MEDIA.get(d.detected_type, "application/octet-stream"))
                if art_sha != sha:                                     # cannot happen: same bytes, same function
                    raise PortError("ARTIFACT_HASH_MISMATCH", "artefact hash differs from the received hash",
                                    details={"artifact": str(art)})
            r = c.execute(
                f"INSERT INTO integ.upload (tenant_id, id, operation, filename, sha256, size_bytes, detected_type, "
                "status, reason_code, reason, scan_status, scan_engine, sandbox, parsed, artifact_id, idempotency_key, "
                "request_hash, uploaded_by, correlation_id, manual_package_id) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                f"ON CONFLICT (tenant_id, idempotency_key) DO NOTHING RETURNING {_COLS}",
                (self.tenant, uid, op.name, name, sha, len(data), d.detected_type, d.status, d.reason_code, d.reason,
                 d.scan_status, d.scan_engine, Jsonb(d.sandbox),
                 Jsonb(d.summary) if d.status == "ACCEPTED" else None, art, key, rhash, ctx.actor.id,
                 ctx.correlation_id, d.manual_package_id)).fetchone()
            if r is None:                                  # the key is taken: undo the artefact insert too
                raise _LostRace
            if d.status == "REJECTED":
                c.execute("INSERT INTO integ.quarantine_blob (tenant_id, upload_id, content) VALUES (%s,%s,%s)",
                          (self.tenant, uid, data))
        return _row(r)
