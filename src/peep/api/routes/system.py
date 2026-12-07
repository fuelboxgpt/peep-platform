"""Health and local session routes (NEW: N-101 health, with the shipped-package flag of PKG-01; N-102 session; DEP-01 and the owner decision "Install key +
launcher", tasks/S2-entry/DECISIONS.md)."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse

from peep.api.deps import HostDep, PrincipalDep
from peep.api.identity import SESSION_COOKIE, TICKET_TTL_S
from peep.api.models import HealthOut, SessionOut, TicketIn, TicketOut
from peep.identity.local import check_installed
from peep.knowledge.catalogue import PackageCatalogueImpl

router = APIRouter(tags=["system"])
log = logging.getLogger("peep.api")
#: Where a successful login lands. UI-01 serves "/" and changes this to it.
AFTER_LOGIN = "/"                    # the web UI (N-117); it reads /api/v1/session itself


@router.get("/health", response_model=HealthOut, summary="Liveness and readiness (NEW N-101); no session needed",
            responses={503: {"model": HealthOut}})
def health(request: Request, _: HostDep) -> JSONResponse:
    db, installed, complete = False, False, None
    try:
        conn = request.app.state.connect()
        try:
            identity = request.app.state.settings.identity
            state = check_installed(conn, identity)
            db, installed = True, all(state.values())
            if installed:
                complete = not PackageCatalogueImpl(conn, identity.tenant_id).shipped_problems()
        finally:
            conn.close()
    except Exception:
        log.warning("health probe: database, identity or package check failed", exc_info=True)
    # incomplete shipped packages do not make the stack unhealthy: owner decision "Start, but show a warning" (PKG-01)
    body = HealthOut(status="ok" if db and installed else "degraded", database=db, identity_installed=installed,
                     packages_complete=complete)
    return JSONResponse(body.model_dump(), status_code=200 if body.status == "ok" else 503)


@router.get("/openapi.json", summary="This API's OpenAPI 3.1 schema (FastAPI built-in, now behind Host + session; "
            "PR-CL07B-001)")
def openapi_schema(request: Request, _: PrincipalDep) -> JSONResponse:
    return JSONResponse(request.app.openapi())


@router.post("/session:ticket", status_code=201, response_model=TicketOut,
             summary="Launcher: exchange the install key for a one-time login ticket (NEW N-102)")
def ticket(request: Request, body: TicketIn, _: HostDep) -> TicketOut:
    t = request.app.state.identity.issue_ticket(body.install_key)
    return TicketOut(ticket=t, expires_in=TICKET_TTL_S, login_url=f"/api/v1/session:login?ticket={t}")


@router.get("/session:login", status_code=303, summary="Exchange a one-time ticket for a session (NEW N-102)",
            response_class=RedirectResponse)
def login(request: Request, _: HostDep, ticket: Annotated[str, Query(min_length=1)]) -> RedirectResponse:
    identity = request.app.state.identity
    sid = identity.login(ticket)
    resp = RedirectResponse(AFTER_LOGIN, status_code=303)
    # host-only cookie (no Domain): sent back only to 127.0.0.1; HttpOnly; SameSite=Strict; not Secure (plain HTTP on loopback)
    resp.set_cookie(SESSION_COOKIE, sid, max_age=identity.session_ttl_s, path="/", httponly=True, samesite="strict")
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


@router.get("/session", response_model=SessionOut, summary="The signed-in local user (NEW N-102)")
def whoami(who: PrincipalDep) -> SessionOut:
    return SessionOut(user_id=who.user_id, tenant_id=who.tenant_id, organisation_id=who.organisation_id,
                      display_name=who.display_name, auth_mode=who.auth_mode)


@router.post("/session:logout", status_code=204, summary="End the local session (NEW N-102)")
def logout(request: Request, _: PrincipalDep) -> Response:
    request.app.state.identity.logout(request.cookies)
    resp = Response(status_code=204)
    resp.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="strict")
    return resp
