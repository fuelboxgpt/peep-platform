"""OPS-CI-FAST (DR-087, owner answer Q2 a): parallel test workers must not race on the cluster-wide roles (KB-2).

Migration 0001 creates the cluster-wide roles with check-then-create and re-grants their memberships. Two pytest-xdist
workers that migrate their own fresh databases at the same moment on a fresh cluster could both see "no role" and one
would fail with a duplicate role. The test fixture therefore runs `alembic upgrade head` under one PostgreSQL advisory
lock: the first worker creates the roles, every other worker starts migrating only after that. Each worker is a real
separate process here, as under pytest-xdist.
"""

import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import psycopg
import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory

from .conftest import DSN, MIGRATION_LOCK, _with_db

pytestmark = pytest.mark.db
ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "tests"
ROLES = {"peep_owner", "peep_wp2", "peep_wp3", "peep_wp4a", "peep_wp5", "peep_wp6", "peep_wp10", "peep_ws",
         "peep_identity", "peep_ai", "peep_release", "peep_app", "peep_integrity"}     # migration 0001
WORKER = ("import os, sys; sys.path.insert(0, sys.argv[1]); from db.conftest import migrate_new_database; "
          "migrate_new_database(os.environ['PEEP_TEST_DSN'], sys.argv[2])")


def _head():
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    return ScriptDirectory.from_config(cfg).get_current_head()


def _start_worker(name):
    env = dict(os.environ, PEEP_TEST_DSN=DSN)
    env["PYTHONPATH"] = os.pathsep.join(p for p in (str(ROOT / "src"), env.get("PYTHONPATH", "")) if p)
    return subprocess.Popen([sys.executable, "-c", WORKER, str(TESTS), name], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def _version(name):
    with psycopg.connect(_with_db(DSN, name)) as c:
        if c.execute("SELECT to_regclass('public.alembic_version')").fetchone()[0] is None:
            return None
        return c.execute("SELECT version_num FROM alembic_version").fetchone()[0]


def _exists(admin, name):
    return admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone() is not None


def _waiting_on_lock(admin):
    return admin.execute(
        "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted "
        "AND ((classid::bigint << 32) | objid::bigint) = %s", (MIGRATION_LOCK,)).fetchone()[0]


def _drop(names):
    with psycopg.connect(DSN, autocommit=True) as admin:
        for n in names:
            admin.execute(f'DROP DATABASE IF EXISTS "{n}" WITH (FORCE)')


def test_roles_exist_before_workers_migrate(database):
    """KB-2: while one worker holds the migration lock (it is creating the roles), another worker waits and has run
    no migration step at all; after the lock is released it reaches head and every 0001 role exists."""
    name = f"peep_kb2_{uuid.uuid4().hex[:8]}"
    try:
        with psycopg.connect(DSN, autocommit=True) as holder:
            holder.execute("SELECT pg_advisory_lock(%s)", (MIGRATION_LOCK,))
            worker = _start_worker(name)
            try:
                deadline = time.monotonic() + 60
                while not (_exists(holder, name) and _waiting_on_lock(holder)):
                    assert worker.poll() is None, worker.communicate()[0]
                    assert time.monotonic() < deadline, "the worker never waited for the migration lock"
                    time.sleep(0.05)
                time.sleep(0.5)                                 # give a wrong implementation time to start migrating
                assert worker.poll() is None, worker.communicate()[0]
                assert _version(name) is None                   # not even 0001 ran while the lock was held
            finally:
                holder.execute("SELECT pg_advisory_unlock(%s)", (MIGRATION_LOCK,))
            out = worker.communicate(timeout=300)[0]
            assert worker.returncode == 0, out
        assert _version(name) == _head()
        with psycopg.connect(DSN) as c:
            roles = {r for (r,) in c.execute("SELECT rolname FROM pg_roles WHERE rolname LIKE 'peep%'").fetchall()}
        assert ROLES <= roles, ROLES - roles
    finally:
        _drop([name])


def test_workers_that_start_together_all_reach_head(database):
    """Four workers migrating four fresh databases at the same moment all succeed (on a fresh cluster this is the
    role-creation race of migration 0001; on a used cluster it is the re-grant of the role memberships)."""
    names = [f"peep_kb2_{uuid.uuid4().hex[:8]}" for _ in range(4)]
    try:
        workers = [_start_worker(n) for n in names]
        outs = [w.communicate(timeout=300)[0] for w in workers]
        assert [w.returncode for w in workers] == [0, 0, 0, 0], outs
        assert [_version(n) for n in names] == [_head()] * 4
    finally:
        _drop(names)


LOGIN = ("import sys, time; sys.path.insert(0, sys.argv[1]); from db.api_support import app_login; "
         "time.sleep(max(0, float(sys.argv[3]) - time.time())); [app_login(sys.argv[2]) for _ in range(30)]")


def test_workers_that_give_peep_app_its_login_together_do_not_collide(database):
    """Every API test gives the cluster-wide role peep_app its login (`ALTER ROLE … LOGIN PASSWORD`, as deployed). Four
    workers doing it at the same moment, 30 times each, all succeed (without the lock: "tuple concurrently updated")."""
    env = dict(os.environ, PEEP_TEST_DSN=DSN)
    env["PYTHONPATH"] = os.pathsep.join(p for p in (str(ROOT / "src"), env.get("PYTHONPATH", "")) if p)
    start = str(time.time() + 4)                     # after the imports, every worker starts at the same moment
    workers = [subprocess.Popen([sys.executable, "-c", LOGIN, str(TESTS), database, start], env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for _ in range(4)]
    outs = [w.communicate(timeout=300)[0] for w in workers]
    assert [w.returncode for w in workers] == [0, 0, 0, 0], outs


def test_the_session_database_is_created_through_the_locked_path(database):
    """The `database` fixture of every test session (every xdist worker) uses the locked migration."""
    import inspect

    from . import conftest

    assert "migrate_new_database(" in inspect.getsource(conftest.database)
