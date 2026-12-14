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


@pytest.hookimpl(trylast=True)       # after `-m` has deselected items
def pytest_collection_modifyitems(config, items):
    # OPS-CI-FAST (DR-087): tests marked `serial` change cluster-wide roles or depend on the order of the tests before
    # them in one session; they run in a session of their own after the parallel part (tools/ci/run_tests.sh), never
    # inside a pytest-xdist worker.
    if os.environ.get("PYTEST_XDIST_WORKER"):
        serial = [i.nodeid for i in items if i.get_closest_marker("serial")]
        if serial:
            raise pytest.UsageError(
                f"{len(serial)} tests marked 'serial' were selected in a pytest-xdist worker (first: {serial[0]}). "
                "Run the full suite with `bash tools/ci/run_tests.sh [workers]`, or add -m 'not serial' to the "
                "parallel run and run -m serial without -n afterwards.")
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


# OPS-CI-FAST (DR-087, owner answer Q2 a): one PostgreSQL advisory lock serialises every change the tests make to the
# cluster-wide roles, across test sessions on the same cluster (pytest-xdist workers, or several agents' runs).
#  - `alembic upgrade head` of each session's fresh database: migration 0001 creates the roles with check-then-create
#    and re-grants their memberships; two sessions migrating at the same moment on a fresh cluster could both see
#    "no role" and one would fail with a duplicate role. Under the lock the first session creates the roles and every
#    other session migrates only after them. Held for the whole upgrade (about 0.6 s) so that a later migration that
#    creates a role the same way is covered too.
#  - `ALTER ROLE peep_app LOGIN PASSWORD …` (`api_support.app_login`, `deploy.prepare` in the tests): two sessions doing
#    it at the same moment fail with "tuple concurrently updated".
# The lock lives in the admin database of PEEP_TEST_DSN (advisory locks are per database) and is released when its
# connection closes, even if the process dies. Nothing under migrations/ or src/ changes.
MIGRATION_LOCK = 0x5045_4550_4D49_4701          # "PEEPMIG" + 1: the advisory lock key, a signed 64-bit value


@contextmanager
def cluster_role_lock(admin_dsn: str | None = None):
    """Hold the cluster-role lock (MIGRATION_LOCK) for the duration of the block."""
    with psycopg.connect(admin_dsn or DSN, autocommit=True) as lock:
        lock.execute("SELECT pg_advisory_lock(%s)", (MIGRATION_LOCK,))
        try:
            yield
        finally:
            lock.execute("SELECT pg_advisory_unlock(%s)", (MIGRATION_LOCK,))


def migrate_new_database(admin_dsn: str, name: str) -> str:
    """Create database `name` and run `alembic upgrade head` on it under the cluster-role lock; return its DSN."""
    from alembic import command
    from alembic.config import Config

    with psycopg.connect(admin_dsn, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
    dsn = _with_db(admin_dsn, name)
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    os.environ["PEEP_DATABASE_URL"] = sqlalchemy_url(dsn)
    with cluster_role_lock(admin_dsn):
        command.upgrade(cfg, "head")
    return dsn


@pytest.fixture(scope="session")
def database():
    """Create a fresh database, run `alembic upgrade head` on it (under the cluster-role lock), drop it afterwards."""
    name = f"peep_test_{uuid.uuid4().hex[:8]}"
    dsn = migrate_new_database(DSN, name)
    yield dsn
    with psycopg.connect(DSN, autocommit=True) as admin:
        admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')


@pytest.fixture
def private_database():
    """A fresh database of the test's own (S4-FIX, OI-202): for a test whose expectation depends on what no other test
    has published (SYSTEM packages persist in the session database). Created and migrated like ``database``, dropped
    after the test."""
    name = f"peep_test_{uuid.uuid4().hex[:8]}"
    dsn = migrate_new_database(DSN, name)
    yield dsn
    with psycopg.connect(DSN, autocommit=True) as admin:
        admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')


def sql_runner(conn):
    """sql(role, tenant, statement, params) in its own committed transaction on ``conn``; returns fetched rows."""
    def run(role, tenant, statement, params=None, fetch=False):
        ctx = release_unit_of_work(conn) if role == RELEASE_ROLE else unit_of_work(conn, role, tenant)
        with ctx as c:
            cur = c.execute(statement, params or ())
            return cur.fetchall() if fetch else None
    return run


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
