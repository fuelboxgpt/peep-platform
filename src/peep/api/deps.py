"""Per-request plumbing: host check, local session, one connection, CallContext, cursor pagination — CL-07b.

Each route calls one module service operation, so each request is one service transaction (O.1); the connection is
opened after the identity check and closed when the response is sent. Routes never run SQL (``tests/api`` sweep).
"""

from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import Annotated, Any, TypeVar
from uuid import UUID, uuid4

import psycopg
from fastapi import Depends, Query, Request

from peep.identity.local import Principal
from peep.shared.context import CallContext
from peep.shared.errors import PortError

T = TypeVar("T")
DEFAULT_LIMIT = 50
MAX_LIMIT = 200


@dataclass(frozen=True)
class Session:
    conn: psycopg.Connection
    principal: Principal
    ctx: CallContext

    @property
    def tenant(self) -> UUID:
        return self.principal.tenant_id


def correlation_id(header: str | None) -> UUID:
    try:
        return UUID(header) if header else uuid4()
    except ValueError:
        return uuid4()


def check_host(request: Request) -> None:
    request.app.state.identity.check_host(request.headers.get("host"))


def principal(request: Request, _: Annotated[None, Depends(check_host)]) -> Principal:
    return request.app.state.identity.authenticate(request.cookies)


def session(request: Request, who: Annotated[Principal, Depends(principal)]) -> Iterator[Session]:
    conn = request.app.state.connect()
    try:
        yield Session(conn, who, CallContext(actor=who.actor, correlation_id=request.state.correlation_id))
    finally:
        conn.close()


@dataclass(frozen=True)
class PageParams:
    limit: int
    cursor: str | None


def page_params(limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
                cursor: str | None = Query(None, min_length=1)) -> PageParams:
    return PageParams(limit, cursor)


def _encode(key: Sequence[str]) -> str:
    return base64.urlsafe_b64encode(json.dumps(list(key)).encode()).decode().rstrip("=")


def _decode(cursor: str) -> list[str]:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        key = json.loads(raw)
    except (binascii.Error, ValueError, UnicodeDecodeError):
        key = None
    if not isinstance(key, list) or not all(isinstance(x, str) for x in key):
        raise PortError("REQ_SCHEMA_INVALID", "cursor is not one this API issued", details={"field": "cursor"})
    return key


def paginate(items: Sequence[T], key: Callable[[T], Sequence[str]], p: PageParams) -> tuple[list[T], str | None]:
    """N.2 cursor pagination over a stably sorted port result: items after the cursor's key, at most ``limit``.

    ``key`` must be the sort key of the port's ordering (unique), so a cursor stays valid when rows are added.
    """
    rows = sorted(items, key=lambda x: list(key(x)))
    if p.cursor is not None:
        after = _decode(p.cursor)
        rows = [r for r in rows if list(key(r)) > after]
    out = rows[: p.limit]
    nxt = _encode(key(out[-1])) if len(rows) > p.limit else None
    return out, nxt


def jsonable(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


HostDep = Annotated[None, Depends(check_host)]
PrincipalDep = Annotated[Principal, Depends(principal)]
SessionDep = Annotated[Session, Depends(session)]
PageDep = Annotated[PageParams, Depends(page_params)]
