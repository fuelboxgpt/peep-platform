"""FastAPI application of the PEEP REST API v1 (N.2; MOD-18 BFF edge) — task CL-07b.

Routes call only module services and ports, never SQL (CLAUDE.md module rule; sweep in ``tests/api``). The tenant of
every request is the local identity's tenant (V.4 LOCAL_SINGLE_USER). Errors follow N.7 (``peep.api.errors``).
"""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from peep.api import errors
from peep.api.deps import correlation_id
from peep.api.identity import LocalIdentity, is_loopback_host
from peep.api.models import ProblemOut
from peep.api.routes import (
    bom,
    catalogue,
    compliance,
    components,
    integration,
    methods,
    packages,
    parameters,
    requirements,
    revisions,
    runs,
    schematic,
    selection,
    standards,
    structure,
    system,
    ui,
    workspace,
)
from peep.api.settings import Settings
from peep.shared.errors import PortError

BASE = "/api/v1"
API_VERSION = "1.0.0-draft"
_PROBLEM = {"model": ProblemOut, "content": {"application/problem+json": {}},
            "description": "N.7 error (RFC 9457 Problem Details; code from contracts/errors/error_codes.json)"}
PROBLEM_RESPONSES: dict[int | str, dict] = {"4XX": _PROBLEM, "5XX": _PROBLEM}


SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def same_origin(headers) -> bool:
    """True unless a browser says the request comes from another origin (Origin header, else Sec-Fetch-Site)."""
    origin = headers.get("origin")
    if origin is not None:
        return origin.lower() in {f"http://{headers.get('host', '').lower()}"} and is_loopback_host(headers.get("host"))
    site = headers.get("sec-fetch-site")
    return site is None or site in ("same-origin", "none")


def create_app(settings: Settings, connect: Callable[[], psycopg.Connection] | None = None,
               identity: LocalIdentity | None = None) -> FastAPI:
    # FastAPI's built-in schema and docs routes are off (PR-CL07B-001): they would be served without Host or session
    # checks, and the docs page loads unpinned scripts from a CDN into this origin. The schema is served by a guarded
    # route (routes/system.py) and is in the repository (contracts/openapi/peep-api.v1.json).
    app = FastAPI(title="PEEP REST API", version=API_VERSION, openapi_url=None, docs_url=None, redoc_url=None,
                  swagger_ui_oauth2_redirect_url=None,
                  description="Power Electronics Engineering Platform, REST API v1 (Rev 3.0 Part N.2). DRAFT; "
                              "routes marked NEW were approved by the owner on 2026-12-07 (tasks/CL-07b/DECISIONS.md).")
    app.state.settings = settings
    app.state.connect = connect or (lambda: psycopg.connect(settings.database_dsn))
    app.state.identity = identity or LocalIdentity(settings.identity, settings.install_key_hash, settings.session_ttl_s)

    @app.middleware("http")
    async def same_origin_writes(request: Request, call_next):
        # PR-CL07B-005: SameSite ignores the port, so a page on another 127.0.0.1 port is "same-site". Unsafe methods
        # from a browser must come from this origin; clients without Origin/Sec-Fetch-Site (launcher, scripts) pass.
        if request.method not in SAFE_METHODS and not same_origin(request.headers):
            return errors.problem("FORBIDDEN", "cross-origin write refused (Origin or Sec-Fetch-Site is not this API)",
                                  request.state.correlation_id)
        return await call_next(request)

    @app.middleware("http")
    async def correlation(request: Request, call_next):          # registered last, so it runs first
        cid: UUID = correlation_id(request.headers.get("x-correlation-id"))
        request.state.correlation_id = cid
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = str(cid)
        return response

    app.add_exception_handler(PortError, errors.on_port_error)
    app.add_exception_handler(RequestValidationError, errors.on_validation_error)
    app.add_exception_handler(StarletteHTTPException, errors.on_http_error)
    app.add_exception_handler(Exception, errors.on_unexpected)
    for r in (system.router, workspace.router, packages.router, catalogue.router, revisions.router, structure.router,
              parameters.router, methods.router, requirements.router, runs.router, components.router,
              selection.router, compliance.router, standards.router,      # compliance, standards: PH-05 contract lock
              schematic.router,                                          # S6-SCH (MOD-09)
              integration.router,                                           # S6-INTEG (MOD-16, Q.5)
              bom.router):                                                  # S6-BOM
        app.include_router(r, prefix=BASE, responses=PROBLEM_RESPONSES)
    app.include_router(ui.router, responses=PROBLEM_RESPONSES)     # only / and /assets/{name}; cannot shadow /api/v1
    return app


def openapi_document(app: FastAPI) -> dict:
    doc = app.openapi()
    doc["openapi"] = doc.get("openapi", "3.1.0")
    return doc
