"""Deployment steps of the local stack (DEP-01; V.6 "Upgrades ... run forward-only migrations (M.9)") — task CL-07b.

``prepare`` runs, with the database superuser DSN of the ``db`` container:

1. ``alembic upgrade head`` (forward-only migrations);
2. ``ALTER ROLE peep_app LOGIN PASSWORD …`` (0001: "LOGIN is set by deployment");
3. the local identity bootstrap (``peep.identity.local.bootstrap``) through the ``peep_app`` login;
4. the packages shipped with PEEP (``peep.knowledge.shipped``; task PKG-01, owner decision "Install step loads them"):
   new versions are published, versions already published are left alone; a package that cannot be loaded is
   reported on the log and the API still starts (owner decision "Start, but show a warning").
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import psycopg
from psycopg import sql

from peep.identity.local import LocalIdentityConfig, bootstrap
from peep.knowledge.shipped import SHIPPED_DIR, ShippedProblem, line, publish_shipped

ROOT = Path(__file__).resolve().parents[3]


def sqlalchemy_url(dsn: str) -> str:
    from sqlalchemy.engine import URL

    i = psycopg.conninfo.conninfo_to_dict(dsn)
    host = i.get("host")
    query = {"host": host} if host and host.startswith("/") else {}
    return URL.create("postgresql+psycopg", username=i.get("user"), password=i.get("password"),
                      host=None if query else host, port=int(i["port"]) if i.get("port") else None,
                      database=i.get("dbname"), query=query).render_as_string(hide_password=False)


def wait_for(dsn: str, seconds: float = 60) -> None:
    end = time.monotonic() + seconds
    while True:
        try:
            psycopg.connect(dsn, connect_timeout=3).close()
            return
        except psycopg.OperationalError:
            if time.monotonic() > end:
                raise
            time.sleep(1)


def migrate(admin_dsn: str) -> None:
    import os

    from alembic import command
    from alembic.config import Config

    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    os.environ["PEEP_DATABASE_URL"] = sqlalchemy_url(admin_dsn)
    command.upgrade(cfg, "head")


def enable_app_login(admin_dsn: str, password: str) -> None:
    if len(password) < 16:
        raise ValueError("PEEP_APP_DB_PASSWORD must have at least 16 characters")
    with psycopg.connect(admin_dsn, autocommit=True) as c:
        c.execute(sql.SQL("ALTER ROLE peep_app LOGIN PASSWORD {}").format(sql.Literal(password)))


def prepare(admin_dsn: str, app_password: str, identity: LocalIdentityConfig, app_dsn: str) -> None:
    wait_for(admin_dsn)
    migrate(admin_dsn)
    enable_app_login(admin_dsn, app_password)
    with psycopg.connect(app_dsn) as conn:
        bootstrap(conn, identity)
        load_shipped(conn, identity)


def load_shipped(conn: psycopg.Connection, identity: LocalIdentityConfig, directory: Path | None = None) -> bool:
    """Publish the shipped packages and print one line per package as it is decided. Owner decision "Start, but show a
    warning" (tasks/PKG-01/DECISIONS.md): any package that cannot be loaded, for any reason, is printed as
    ``packages: NOT LOADED …`` and the API still starts; ``/health`` and ``GET /packages`` then report the shipped set
    as incomplete. Returns False when something was not loaded."""
    def report(item) -> None:
        bad = isinstance(item, ShippedProblem)
        print(f"packages: {line(item)}", file=sys.stderr if bad else sys.stdout, flush=True)

    try:
        run = publish_shipped(conn, tenant_id=identity.tenant_id, publisher=identity.user_id,
                              directory=directory or SHIPPED_DIR, report=report)
    except Exception as e:  # noqa: BLE001 — owner rule "Start, but show a warning": report any failure and start
        print(f"packages: NOT LOADED — {type(e).__name__}: {e}", file=sys.stderr, flush=True)
        return False
    if not run.complete:
        print(f"packages: INCOMPLETE — {len(run.problems)} shipped package(s) not loaded; the API starts with the "
              "others. Fix the package files, then run: python -m peep.knowledge.shipped", file=sys.stderr, flush=True)
    return run.complete
