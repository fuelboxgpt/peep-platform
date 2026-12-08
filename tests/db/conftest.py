"""PostgreSQL fixtures. PEEP_TEST_DSN is a superuser DSN used only to create a fresh database and
run the migration; every test then acts through module roles (RLS does not bind superusers)."""

import os
import uuid
from contextlib import contextmanager
from pathlib import Path

import psycopg
import pytest

from peep.db.session import RELEASE_ROLE, release_unit_of_work, unit_of_work

ROOT = Path(__file__).resolve().parents[2]
DSN = os.environ.get("PEEP_TEST_DSN")


def pytest_collection_modifyitems(config, items):
    if DSN:
        return
    if os.environ.get("PEEP_REQUIRE_DB") == "1":
        raise pytest.UsageError("PEEP_REQUIRE_DB=1 but PEEP_TEST_DSN is not set")
    skip = pytest.mark.skip(reason="PEEP_TEST_DSN not set")
    for item in items:
        if "tests/db/" in str(item.fspath).replace("\\", "/"):
            item.add_marker(skip)


def _with_db(dsn: str, dbname: str) -> str:
    info = psycopg.conninfo.conninfo_to_dict(dsn)
    info["dbname"] = dbname
    return psycopg.conninfo.make_conninfo(**info)


def sqlalchemy_url(dsn: str) -> str:
    from sqlalchemy.engine import URL

    i = psycopg.conninfo.conninfo_to_dict(dsn)
    host = i.get("host")
    query = {"host": host} if host and host.startswith("/") else {}
    url = URL.create("postgresql+psycopg", username=i.get("user"), password=i.get("password"),
                     host=None if query else host, port=int(i["port"]) if i.get("port") else None,
                     database=i.get("dbname"), query=query)
    return url.render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def database():
    """Create a fresh database, run `alembic upgrade head` on it, drop it afterwards."""
    from alembic import command
    from alembic.config import Config

    name = f"peep_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(DSN, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
    dsn = _with_db(DSN, name)
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    os.environ["PEEP_DATABASE_URL"] = sqlalchemy_url(dsn)
    command.upgrade(cfg, "head")
    yield dsn
    with psycopg.connect(DSN, autocommit=True) as admin:
        admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')


@pytest.fixture
def conn(database):
    with psycopg.connect(database) as c:
        yield c


@pytest.fixture
def sql(conn):
    """sql(role, tenant, statement, params) in its own committed transaction; returns fetched rows."""
    def run(role, tenant, statement, params=None, fetch=False):
        ctx = release_unit_of_work(conn) if role == RELEASE_ROLE else unit_of_work(conn, role, tenant)
        with ctx as c:
            cur = c.execute(statement, params or ())
            return cur.fetchall() if fetch else None
    return run


@contextmanager
def as_role(conn, role, tenant):
    with unit_of_work(conn, role, tenant) as c:
        yield c


class World:
    """Two tenants, each with organisation → project → product → variant and a DRAFT revision."""

    def __init__(self, sql, conn):
        self.sql = sql
        self.conn = conn
        self.user = uuid.uuid4()
        self.t = {}
        for label in ("T1", "T2"):
            t = uuid.uuid4()
            org, prj, prd, var = (uuid.uuid4() for _ in range(4))
            sql("peep_identity", t, "INSERT INTO platform.tenant (tenant_id, name) VALUES (%s, %s)", (t, label))
            sql("peep_identity", t, "INSERT INTO platform.organisation VALUES (%s, %s, %s)", (t, org, f"org-{label}"))
            sql("peep_ws", t, "INSERT INTO ws.project VALUES (%s,%s,%s,%s,%s)", (t, prj, org, "P1", "Project"))
            sql("peep_ws", t, "INSERT INTO ws.product VALUES (%s,%s,%s,%s,%s)", (t, prd, prj, "INV", "Inverter"))
            sql("peep_ws", t, "INSERT INTO ws.product_variant VALUES (%s,%s,%s,%s)", (t, var, prd, "V1"))
            self.t[label] = {"tenant": t, "org": org, "project": prj, "product": prd, "variant": var}
            self.t[label]["rev"] = self.new_revision(label)

    def new_revision(self, label, parent=None):
        t = self.t[label]
        rev = uuid.uuid4()
        self.sql("peep_wp2", t["tenant"],
                 "INSERT INTO wp2.design_revision (tenant_id, id, variant_id, parent_revision_id, created_by) "
                 "VALUES (%s,%s,%s,%s,%s)", (t["tenant"], rev, t["variant"], parent, self.user))
        return rev

    def move(self, label, rev, state, **extra):
        sets = ["state = %s"] + [f"{k} = %s" for k in extra]
        self.sql("peep_wp2", self.t[label]["tenant"],
                 f"UPDATE wp2.design_revision SET {', '.join(sets)} WHERE id = %s", (state, *extra.values(), rev))

    def write_lockfile(self, label, rev, lockfile_hash="a" * 64):
        """Lockfile header, written while the revision is DRAFT (CONTENT); required before a freeze (N-23)."""
        t = self.t[label]
        self.sql("peep_wp2", t["tenant"],
                 "INSERT INTO wp2.lockfile (tenant_id, design_revision_id, generator_version, lockfile_hash) "
                 "VALUES (%s,%s,'test',%s)", (t["tenant"], rev, lockfile_hash))

    def store_evaluation(self, label, rev, freeze_class="WORKING", failed=(), omit=(), extra=(), passed=None,
                         flags=None):
        """Store a freeze evaluation with its check rows in one WP2 transaction (S1 §4.9; CX-CL-11a-D-002).

        Defaults give a complete, passing evaluation for the class. ``failed``/``omit``/``extra``/``flags``
        build incomplete or inconsistent ones for negative tests.
        """
        t = self.t[label]
        n = 7 if freeze_class == "WORKING" else 9          # WORKING reports P6 and P7 (S2-REL, migration 0013)
        expected = {f"P{i}": not (freeze_class == "WORKING" and i in (6, 7)) for i in range(1, n + 1)}
        rows = {p: b for p, b in expected.items() if p not in omit}
        rows.update({p: True for p in extra})
        rows.update(flags or {})
        if passed is None:
            passed = all(p not in failed for p, blocking in rows.items() if blocking)
        fid = uuid.uuid4()
        with unit_of_work(self.conn, "peep_wp2", t["tenant"]) as c:
            c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                      "design_revision_id) VALUES (%s,%s,'FREEZE_EVALUATION',true,'RECORD',%s)", (t["tenant"], fid, rev))
            c.execute("INSERT INTO wp2.freeze_evaluation (tenant_id, id, design_revision_id, freeze_class, passed, "
                      "actor_id) VALUES (%s,%s,%s,%s,%s,%s)", (t["tenant"], fid, rev, freeze_class, passed, self.user))
            for p, blocking in rows.items():
                c.execute("INSERT INTO wp2.freeze_check (tenant_id, design_revision_id, freeze_evaluation_id, "
                          "precondition, passed, blocking) VALUES (%s,%s,%s,%s,%s,%s)",
                          (t["tenant"], rev, fid, p, p not in failed, blocking))
        return fid

    def freeze(self, label, rev):
        self.write_lockfile(label, rev)
        self.move(label, rev, "IN_REVIEW")
        self.store_evaluation(label, rev)
        self.move(label, rev, "FROZEN", freeze_class="WORKING", frozen_at="2026-12-05T00:00:00Z",
                  lockfile_hash="a" * 64, content_hash="b" * 64)


@pytest.fixture
def world(sql, conn):
    return World(sql, conn)


def assert_code(excinfo, code):
    assert excinfo.value.code == code, f"expected {code}, got {excinfo.value.code}: {excinfo.value.message}"
