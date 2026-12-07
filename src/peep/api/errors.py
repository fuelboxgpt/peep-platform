"""N.7 error model over HTTP: RFC 9457 Problem Details with ``code``, ``correlation_id`` and ``field_errors`` (N.2).

Every refusal carries a code from ``contracts/errors/error_codes.json`` and that code's HTTP status. A port error whose
code is not a REQUEST code of the catalogue (an uncatalogued code, or an IN_PROCESS / RESULT_STATUS code that should
never reach the edge) is reported as INTERNAL_ERROR 500; no stack trace or SQL text is ever returned (N.7).

``type`` is ``urn:peep:error:<CODE>`` (NEW, PROPOSED): N.2's ``errors.peep`` host is illustrative and not registered.
"""

from __future__ import annotations

import json
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from peep.shared.errors import PortError

log = logging.getLogger("peep.api")
CATALOGUE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "errors" / "error_codes.json"
PROBLEM_JSON = "application/problem+json"
_PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")


@lru_cache(maxsize=1)
def catalogue() -> dict[str, dict[str, Any]]:
    return {c["code"]: c for c in json.loads(CATALOGUE_PATH.read_text(encoding="utf-8"))["codes"]}


def http_status(code: str) -> int | None:
    """The catalogue's HTTP status for a REQUEST code, else None."""
    entry = catalogue().get(code)
    if entry and entry["surface"] == "REQUEST":
        return entry["http_status"]
    return None


def render_user_message(code: str, values: dict[str, Any]) -> str:
    """Catalogue ``template_rule``: placeholders from details, element_path or correlation_id; missing ones render '?'."""
    template = catalogue()[code]["user_message"]
    return _PLACEHOLDER.sub(lambda m: str(values.get(m.group(1), "?")), template)


def _jsonable(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


def problem(code: str, detail: str, correlation_id: UUID | str, *, element_path: str | None = None,
            details: dict[str, Any] | None = None, field_errors: list[dict[str, Any]] | None = None) -> JSONResponse:
    status = http_status(code)
    if status is None:                                    # not a REQUEST code: never leak it as a client error
        log.error("port error %s (%s) has no REQUEST mapping; reported as INTERNAL_ERROR", code, detail)
        code, detail, details, element_path = "INTERNAL_ERROR", "internal error", None, None
        status = 500
    entry = catalogue()[code]
    body: dict[str, Any] = {
        "type": f"urn:peep:error:{code}",
        "title": entry["meaning"],
        "status": status,
        "code": code,
        "detail": detail,
        "correlation_id": str(correlation_id),
        "field_errors": field_errors or [],
        "retryable": entry["retryable"],
        "user_message": render_user_message(code, {**(details or {}), "element_path": element_path,
                                                   "correlation_id": str(correlation_id)}),
    }
    if element_path:
        body["element_path"] = element_path
    if details:
        body["details"] = _jsonable(details)
    return JSONResponse(body, status_code=status, media_type=PROBLEM_JSON,
                        headers={"X-Correlation-ID": str(correlation_id)})


def correlation_of(request: Request) -> UUID:
    cid = getattr(request.state, "correlation_id", None)
    return cid if isinstance(cid, UUID) else UUID(int=0)


async def on_port_error(request: Request, exc: PortError) -> JSONResponse:
    fe = None
    if "index" in exc.details:                           # batch item (set_parameters)
        fe = [{"path": f"values[{exc.details['index']}]", "code": exc.code, "message": exc.message}]
    return problem(exc.code, exc.message, correlation_of(request), element_path=exc.element_path,
                   details=exc.details or None, field_errors=fe)


async def on_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    fields = []
    for e in exc.errors():
        loc = [str(x) for x in e.get("loc", ())]
        path = ".".join(loc[1:]) if loc and loc[0] in ("body", "query", "path", "header") else ".".join(loc)
        fields.append({"path": path, "in": loc[0] if loc else None, "message": e.get("msg", ""), "type": e.get("type")})
    return problem("REQ_SCHEMA_INVALID", "request does not match the schema", correlation_of(request), field_errors=fields)


async def on_http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    cid = correlation_of(request)
    if exc.status_code == 404:
        return problem("RESOURCE_NOT_FOUND", f"no route {request.url.path}", cid,
                       details={"kind": "route", "id": request.url.path})
    if exc.status_code == 405:
        return problem("METHOD_NOT_ALLOWED", f"{request.method} is not allowed on {request.url.path}", cid,
                       details={"method": request.method, "path": request.url.path})
    if 400 <= exc.status_code < 500:
        return problem("REQ_SCHEMA_INVALID", str(exc.detail), cid)
    return problem("INTERNAL_ERROR", "internal error", cid)


async def on_unexpected(request: Request, exc: Exception) -> JSONResponse:
    log.exception("unhandled error (correlation %s)", correlation_of(request))
    return problem("INTERNAL_ERROR", "internal error", correlation_of(request))
