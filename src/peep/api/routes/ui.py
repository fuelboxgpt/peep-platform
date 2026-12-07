"""The web UI's files (NEW N-117, task UI-01a; APPROVED owner 2026-12-08, tasks/UI-01/DECISIONS.md, answer Q-2
"Same address": the API serves the built page at 127.0.0.1:8080, one container).

``GET /`` serves ``index.html`` and ``GET /assets/{name}`` the script and style files built from ``ui/`` (``npm run
build`` → ``ui/dist``; the image copies them to ``/app/ui``). Nothing else is served: the page navigates with ``#/…``
links, so no other path has to fall back to the page, and unknown paths stay 404 as before. The files hold no data: every value on the page comes from
``/api/v1`` with the session cookie, so these routes need the Host check only, not a session. Every answer carries a
strict Content-Security-Policy (scripts and styles from this origin only, no inline script, no framing).
"""

from __future__ import annotations

import mimetypes
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, HTMLResponse, Response

from peep.api.deps import HostDep
from peep.shared.errors import PortError

router = APIRouter(tags=["ui"])

CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
HEADERS = {"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
           "X-Frame-Options": "DENY"}
NOT_BUILT = ("<!doctype html><meta charset=utf-8><title>PEEP</title><p>The PEEP web UI is not built in this install. "
             "The API runs at <code>/api/v1</code>. Build it with <code>npm --prefix ui ci &amp;&amp; npm --prefix ui run "
             "build</code>, or use the Docker image.</p>")


def _file(root: Path, rel: str) -> Path | None:
    """The file ``rel`` inside ``root``, or None: no path may leave the directory (``..``, absolute paths, links)."""
    try:
        base = root.resolve(strict=True)
        target = (base / rel).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if base != target and base not in target.parents:
        return None
    return target if target.is_file() else None


def _headers(cache: str) -> dict[str, str]:
    return {**HEADERS, "Cache-Control": cache}


@router.get("/", summary="The web UI page (NEW N-117)", response_class=HTMLResponse)
def index(request: Request, _: HostDep) -> Response:
    page = _file(request.app.state.settings.ui_dir, "index.html")
    if page is None:
        return HTMLResponse(NOT_BUILT, headers=_headers("no-store"))
    return FileResponse(page, media_type="text/html", headers=_headers("no-cache"))


@router.get("/assets/{name}", summary="The web UI's script, style and image files (NEW N-117)")
def asset(name: str, request: Request, _: HostDep) -> Response:
    hit = _file(request.app.state.settings.ui_dir / "assets", name) if "/" not in name and "\\" not in name else None
    if hit is None:
        raise PortError("RESOURCE_NOT_FOUND", f"no UI file {name}")
    media = mimetypes.guess_type(hit.name)[0] or "application/octet-stream"
    # Vite names the files after their content hash, so an old name never changes content
    return FileResponse(hit, media_type=media, headers=_headers("public, max-age=31536000, immutable"))
