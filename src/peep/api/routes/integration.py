"""MOD-16 integration gateway routes: Q.5 uploads, tool registry, tool executions (task S6-INTEG, ADR-096; NEW
routes, PROPOSED).

``POST /uploads`` takes ``multipart/form-data`` with ``operation`` (an import operation, see ``GET /tools``) and
``file``, and an ``Idempotency-Key`` header. The body is read up to the upload cap (64 MiB) and refused beyond it
before anything is stored (413 UPLOAD_TOO_LARGE). Every other refusal is recorded (status REJECTED, the bytes kept in
quarantine) and answered with its catalogued code and ``details.upload_id``. Same key, same file: the first answer
again (201 → 200 for an accepted upload). Tools run on this PC only (owner answer A-70).
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Header, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from peep.api.deps import PageDep, Session, SessionDep, paginate
from peep.api.models_integration import (
    AdapterOut,
    ExecutionEventOut,
    OperationOut,
    ToolExecutionOut,
    ToolList,
    ToolOut,
    UploadOut,
    UploadPage,
)
from peep.integration.jobs import ExecutionInfo, ToolExecutionServiceImpl
from peep.integration.pipeline import UploadInfo, UploadServiceImpl
from peep.integration.registry import ToolInfo, ToolRegistryImpl
from peep.integration.sdk import MAX_UPLOAD_BYTES, operations
from peep.shared.errors import PortError

router = APIRouter(tags=["integration"])
IdemKey = Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=200)]
FORM_OVERHEAD = 64 << 10                       # multipart boundaries and the operation field
_UPLOAD_BODY = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["operation", "file"],
    "properties": {"operation": {"type": "string", "description": "Import operation, e.g. kicad.erc_report"},
                   "file": {"type": "string", "format": "binary"}}}}}}}


def _uploads(s: Session, request: Request | None = None) -> UploadServiceImpl:
    scanner = getattr(request.app.state, "integration_scanner", None) if request is not None else None
    return UploadServiceImpl(s.conn, s.tenant, scanner)


def _uout(i: UploadInfo) -> UploadOut:
    return UploadOut(id=i.id, operation=i.operation, filename=i.filename, sha256=i.sha256, size_bytes=i.size_bytes,
                     detected_type=i.detected_type, status=i.status, reason_code=i.reason_code, reason=i.reason,
                     scan_status=i.scan_status, scan_engine=i.scan_engine, sandbox=i.sandbox, parsed=i.parsed,
                     artifact_id=i.artifact_id, manual_package_id=i.manual_package_id, uploaded_by=i.uploaded_by,
                     created_at=i.created_at)


async def _read_body(request: Request) -> bytes:
    cap = MAX_UPLOAD_BYTES + FORM_OVERHEAD
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > cap:
        raise PortError("UPLOAD_TOO_LARGE", f"the request body is over the upload cap of {MAX_UPLOAD_BYTES} bytes",
                        details={"reason": f"over {MAX_UPLOAD_BYTES} bytes"})
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > cap:
            raise PortError("UPLOAD_TOO_LARGE", f"the request body is over the upload cap of {MAX_UPLOAD_BYTES} bytes",
                            details={"reason": f"over {MAX_UPLOAD_BYTES} bytes"})
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/uploads", status_code=201, response_model=UploadOut, openapi_extra=_UPLOAD_BODY,
             summary="Upload one file through the Q.5 pipeline (NEW, S6-INTEG; Q.5 steps 1-6)")
async def create_upload(request: Request, response: Response, s: SessionDep, idempotency_key: IdemKey) -> UploadOut:
    ctype = request.headers.get("content-type", "")
    if not ctype.startswith("multipart/form-data"):
        raise PortError("REQ_SCHEMA_INVALID", "the body is multipart/form-data with fields operation and file",
                        details={"field": "body"})
    request._body = await _read_body(request)                     # the form parser reads the cached, bounded body
    try:
        form = await request.form(max_files=1, max_fields=2)
    except Exception:  # noqa: BLE001 — a malformed multipart body is a request error, not a 500
        raise PortError("REQ_SCHEMA_INVALID", "the multipart body cannot be read (one file and one operation field)",
                        details={"field": "body"}) from None
    try:
        operation, file = form.get("operation"), form.get("file")
        if not isinstance(operation, str):
            raise PortError("REQ_SCHEMA_INVALID", "the form field 'operation' is required", details={"field": "operation"})
        if not isinstance(file, UploadFile):
            raise PortError("REQ_SCHEMA_INVALID", "the form field 'file' with a file is required",
                            details={"field": "file"})
        data = await file.read()
        info, created = await run_in_threadpool(_uploads(s, request).upload, s.ctx, operation, file.filename, data,
                                                idempotency_key)
    finally:
        await form.close()
    if not created:
        response.status_code = 200
    return _uout(info)


@router.get("/uploads", response_model=UploadPage, summary="List uploads, oldest first (NEW, S6-INTEG)")
def list_uploads(p: PageDep, s: SessionDep) -> UploadPage:
    items, nxt = paginate(_uploads(s).list(s.ctx), lambda u: (u.created_at.isoformat(), str(u.id)), p)
    return UploadPage(items=[_uout(u) for u in items], next_cursor=nxt)


@router.get("/uploads/{upload_id}", response_model=UploadOut, summary="One upload with its Q.5 outcome (NEW, S6-INTEG)")
def get_upload(upload_id: UUID, s: SessionDep) -> UploadOut:
    return _uout(_uploads(s).get(s.ctx, upload_id))


def _tout(t: ToolInfo) -> ToolOut:
    return ToolOut(id=t.id, key=t.key, name=t.name, licence_model=t.licence_model, licence_status=t.licence_status,
                   licence_observed_at=t.licence_observed_at, install_status=t.install_status,
                   installed_version=t.installed_version, discovered_at=t.discovered_at, fixture=t.fixture,
                   adapters=[AdapterOut(id=a.id, adapter_key=a.adapter_key, version=a.version,
                                        tool_version_range=a.tool_version_range, operations=a.operations)
                             for a in t.adapters])


def _tools(items: list[ToolInfo]) -> ToolList:
    ops = [OperationOut(name=o.name, allowed_types=sorted(o.allowed_types), max_bytes=o.limits.max_bytes,
                        description=o.description) for o in operations()]
    return ToolList(items=[_tout(t) for t in items], operations=ops)


@router.get("/tools", response_model=ToolList,
            summary="Tool registry: tools, adapters, capabilities, licence status; import operations (NEW, S6-INTEG)")
def list_tools(s: SessionDep) -> ToolList:
    return _tools(ToolRegistryImpl(s.conn, s.tenant).list(s.ctx))


@router.post("/tools:discover", response_model=ToolList,
             summary="Find the tools of the adapters installed on this PC and record them (NEW, S6-INTEG; A-70)")
def discover_tools(s: SessionDep) -> ToolList:
    return _tools(ToolRegistryImpl(s.conn, s.tenant).discover(s.ctx))


def _xout(x: ExecutionInfo) -> ToolExecutionOut:
    ev: list[Any] = [ExecutionEventOut(seq=e.seq, state=e.state, reason_code=e.reason_code, reason=e.reason,
                                       licence_status=e.licence_status, outputs=e.outputs, at=e.at) for e in x.events]
    return ToolExecutionOut(id=x.id, operation=x.operation, state=x.state, reason_code=x.reason_code,
                            requirement=x.requirement, tool_id=x.tool_id, adapter_version_id=x.adapter_version_id,
                            tool_version=x.tool_version, inputs=x.inputs, parameters_hash=x.parameters_hash,
                            requested_by=x.requested_by, created_at=x.created_at, events=ev)


@router.get("/tool-executions/{execution_id}", response_model=ToolExecutionOut,
            summary="One tool execution with its N.6 state history (NEW, S6-INTEG)")
def get_tool_execution(execution_id: UUID, s: SessionDep) -> ToolExecutionOut:
    return _xout(ToolExecutionServiceImpl(s.conn, s.tenant).get(s.ctx, execution_id))
