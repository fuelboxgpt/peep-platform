"""Regression tests for the pre-review findings PR-CL-11a-001…021 (tasks/CL-11a/PREREVIEW_claude_r1.md).

Each test reproduces the break the reviewer demonstrated and asserts it is now refused with a single, exact outcome.
"""

import threading
import time
import uuid

import psycopg
import pytest

from peep.db.session import MODULE_ROLES, RELEASE_ROLE, unit_of_work
from peep.shared.errors import PortError

from .conftest import _with_db, assert_code
from .test_baseline import (
    H,
    _drive_to,
    _insert_thing,
    content_kind,
    insert_freeze_evaluation,
    publish,
    revision_in,
)

pytestmark = pytest.mark.db
APP_PASSWORD = "peep-app-test-only"          # throwaway test credential for the test database's login role


@pytest.fixture
def app_conn(database):
    """A real login as peep_app (the application role), not a superuser doing SET ROLE."""
    with psycopg.connect(database, autocommit=True) as su:
        su.execute(f"ALTER ROLE peep_app LOGIN PASSWORD '{APP_PASSWORD}'")
    info = psycopg.conninfo.conninfo_to_dict(database)
    info.update(user="peep_app", password=APP_PASSWORD)
    with psycopg.connect(psycopg.conninfo.make_conninfo(**info)) as c:
        yield c
    with psycopg.connect(database, autocommit=True) as su:
        su.execute("ALTER ROLE peep_app NOLOGIN PASSWORD NULL")


def _su(database, tenant=None):
    c = psycopg.connect(database)
    if tenant:
        c.execute("SELECT set_config('peep.tenant_id', %s, false)", (str(tenant),))
    return c


# ------------------------------------------------------------------ 001 peep_app inherits nothing
@pytest.mark.serial   # OPS-CI-FAST (DR-087): logs in as peep_app with its own password and sets NOLOGIN afterwards: cluster-wide, would lock out the API tests of other workers
def test_001_app_role_without_set_role_has_no_access(app_conn, world):
    t = world.t["T1"]
    app_conn.execute("SELECT set_config('peep.tenant_id', %s, false)", (str(t["tenant"]),))
    app_conn.commit()
    for stmt, params in [
        ("INSERT INTO ws.project VALUES (%s,%s,%s,'X','x')", (t["tenant"], uuid.uuid4(), t["org"])),
        ("UPDATE wp2.design_revision SET state='IN_REVIEW' WHERE id=%s", (t["rev"],)),
        ("SELECT count(*) FROM wp2.design_revision", ()),
        (("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
          "VALUES (%s,%s,'FREEZE_EVALUATION',true,'RECORD',%s)"), (t["tenant"], uuid.uuid4(), t["rev"])),
        ("SELECT platform.may_write_kind('FREEZE_EVALUATION')", ()),
    ]:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            app_conn.execute(stmt, params)
        app_conn.rollback()


@pytest.mark.serial   # OPS-CI-FAST (DR-087): logs in as peep_app with its own password and sets NOLOGIN afterwards: cluster-wide, would lock out the API tests of other workers
def test_001_app_role_can_switch_to_a_module_role(app_conn, world):
    t = world.t["T1"]
    with unit_of_work(app_conn, "peep_wp2", t["tenant"]) as c:
        assert c.execute("SELECT current_user, count(*) FROM wp2.design_revision GROUP BY 1").fetchone() == ("peep_wp2", 1)
    with pytest.raises(psycopg.errors.InsufficientPrivilege), app_conn.transaction():   # not a release member
        app_conn.execute(f'SET LOCAL ROLE "{RELEASE_ROLE}"')


def test_001_memberships_do_not_inherit(conn):
    rows = conn.execute("SELECT roleid::regrole::text, inherit_option, set_option FROM pg_auth_members "
                        "WHERE member = 'peep_app'::regrole").fetchall()
    assert rows and all(inherit is False and set_opt is True for _, inherit, set_opt in rows), rows


# ------------------------------------------------------------------ 002 package dependencies
def _system_package(sql, world, package_id):
    pid = uuid.uuid4()
    sql(RELEASE_ROLE, None, "INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, "
        "declared_change_class, content, content_hash, published_by) VALUES (%s,'SYSTEM',NULL,%s,'1.0.0',"
        "'VOCABULARY','MINOR','{}',%s,%s)", (pid, package_id, H, world.user))
    return pid


def test_002_tenant_cannot_write_dependency_of_a_system_package(sql, world):
    sys_a, sys_b = _system_package(sql, world, "vocab.base"), _system_package(sql, world, "vocab.extra")
    own = publish(sql, world, "T1", package_id="topo.cells", version="1.0.0", ptype="RULE")
    t1 = world.t["T1"]["tenant"]
    with pytest.raises(psycopg.errors.InsufficientPrivilege):   # SYSTEM depender: only the release role may extend it
        sql("peep_wp2", t1, "INSERT INTO wp2.package_dependency VALUES (%s,%s)", (sys_a, sys_b))
    with pytest.raises(PortError) as exc:                       # and a SYSTEM package can never depend on a tenant's
        sql("peep_wp2", t1, "INSERT INTO wp2.package_dependency VALUES (%s,%s)", (sys_a, own))
    assert_code(exc, "TENANT_MISMATCH")
    # a tenant package may depend on a SYSTEM package, and the row is private to the tenant
    sql("peep_wp2", t1, "INSERT INTO wp2.package_dependency VALUES (%s,%s)", (own, sys_a))
    assert sql("peep_wp2", world.t["T2"]["tenant"], "SELECT count(*) FROM wp2.package_dependency WHERE "
               "package_version_id=%s", (own,), fetch=True) == [(0,)]


def test_002_tenant_package_cannot_depend_on_another_tenants_package(sql, world):
    mine = publish(sql, world, "T1", package_id="params.mine", version="1.0.0")
    theirs = publish(sql, world, "T2", package_id="params.theirs", version="1.0.0")
    with pytest.raises(PortError) as exc:
        sql("peep_wp2", world.t["T1"]["tenant"], "INSERT INTO wp2.package_dependency VALUES (%s,%s)", (mine, theirs))
    assert_code(exc, "TENANT_MISMATCH")


def test_009_release_role_cannot_write_tenant_packages(sql, world):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        sql(RELEASE_ROLE, None, "INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, "
            "package_type, declared_change_class, content, content_hash, published_by) VALUES "
            "(%s,'TENANT',%s,'x.y','1.0.0','RULE','MINOR','{}',%s,%s)",
            (uuid.uuid4(), world.t["T1"]["tenant"], H, world.user))


# ------------------------------------------------------------------ 003 lockfile pins
def test_003_pin_to_another_tenants_package_rejected_and_system_pin_allowed(sql, world):
    t1 = world.t["T1"]
    theirs = publish(sql, world, "T2", package_id="topo.secret", version="1.0.0", ptype="TOPOLOGY")
    with pytest.raises(PortError) as exc:
        sql("peep_wp2", t1["tenant"], "INSERT INTO wp2.lockfile_package_pin VALUES (%s,%s,%s,%s)",
            (t1["tenant"], t1["rev"], theirs, H))
    assert_code(exc, "TENANT_MISMATCH")
    sys_pkg = uuid.uuid4()
    sql(RELEASE_ROLE, None, "INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, "
        "declared_change_class, content, content_hash, published_by) VALUES (%s,'SYSTEM',NULL,'vocab.si','1.0.0',"
        "'VOCABULARY','MINOR','{}',%s,%s)", (sys_pkg, H, world.user))
    sql("peep_wp2", t1["tenant"], "INSERT INTO wp2.lockfile_package_pin VALUES (%s,%s,%s,%s)",
        (t1["tenant"], t1["rev"], sys_pkg, H))


# ------------------------------------------------------------------ 004 audit chain under concurrency
INSERT_AUDIT = ("INSERT INTO platform.audit_event (tenant_id, actor_id, actor_kind, action, object_kind, object_id, "
                "correlation_id, chain_seq, row_hash) VALUES (%s, gen_random_uuid(), 'USER', %s, 'X', "
                "gen_random_uuid(), gen_random_uuid(), 0, '')")


def _session(database, tenant, isolation):
    c = psycopg.connect(database)
    c.isolation_level = isolation
    c.execute('SET ROLE "peep_wp2"')
    c.execute("SELECT set_config('peep.tenant_id', %s, false)", (str(tenant),))
    c.commit()
    return c


def test_004_read_committed_writers_serialise_and_the_chain_verifies(database, world, sql):
    t = world.t["T1"]["tenant"]
    a = _session(database, t, psycopg.IsolationLevel.READ_COMMITTED)
    b = _session(database, t, psycopg.IsolationLevel.READ_COMMITTED)
    a.execute(INSERT_AUDIT, (t, "A1"))
    done = threading.Event()

    def writer_b():
        b.execute(INSERT_AUDIT, (t, "B1"))          # waits on the chain head held by A
        b.commit()
        done.set()

    th = threading.Thread(target=writer_b)
    th.start()
    time.sleep(0.3)
    assert not done.is_set(), "B must wait for A"
    a.execute(INSERT_AUDIT, (t, "A2"))              # A writes a second event while B waits
    a.commit()
    th.join(5)
    assert done.is_set()
    a.close()
    b.close()
    assert sql("peep_wp2", t, "SELECT * FROM platform.verify_audit_chain(%s)", (t,), fetch=True) == [(3, None)]
    assert [r[0] for r in sql("peep_wp2", t, "SELECT action FROM platform.audit_event ORDER BY chain_seq",
                              fetch=True)] == ["A1", "A2", "B1"]


@pytest.mark.parametrize("iso", [psycopg.IsolationLevel.REPEATABLE_READ, psycopg.IsolationLevel.SERIALIZABLE])
def test_004_snapshot_isolation_writer_gets_serialization_failure_not_a_fork(database, world, sql, iso):
    t = world.t["T1"]["tenant"]
    a = _session(database, t, iso)
    b = _session(database, t, iso)
    a.execute("SELECT 1")                            # take snapshots before either writes
    b.execute("SELECT 1")
    a.execute(INSERT_AUDIT, (t, "A1"))
    result = {}

    def writer_b():
        try:
            b.execute(INSERT_AUDIT, (t, "B1"))
            b.commit()
            result["ok"] = True
        except psycopg.errors.SerializationFailure:
            b.rollback()
            result["ok"] = False

    th = threading.Thread(target=writer_b)
    th.start()
    time.sleep(0.3)
    a.commit()
    th.join(5)
    a.close()
    b.close()
    assert result == {"ok": False}
    assert sql("peep_wp2", t, "SELECT * FROM platform.verify_audit_chain(%s)", (t,), fetch=True) == [(1, None)]


# ------------------------------------------------------------------ 005 caller-chosen id and time
def test_005_callers_cannot_choose_audit_id(sql, world):
    t = world.t["T1"]["tenant"]
    with pytest.raises(psycopg.errors.GeneratedAlways):
        sql("peep_wp2", t, "INSERT INTO platform.audit_event (id, tenant_id, actor_id, actor_kind, action, object_kind, "
            "object_id, correlation_id, chain_seq, row_hash) VALUES (-1, %s, gen_random_uuid(), 'USER', 'X', 'X', "
            "gen_random_uuid(), gen_random_uuid(), 0, '')", (t,))


def test_005_callers_cannot_backdate_or_choose_chain_position(sql, world):
    t = world.t["T1"]["tenant"]
    sql("peep_wp2", t, "INSERT INTO platform.audit_event (tenant_id, occurred_at, actor_id, actor_kind, action, "
        "object_kind, object_id, correlation_id, chain_seq, prev_hash, row_hash) VALUES (%s, '2000-01-01', "
        "gen_random_uuid(), 'USER', 'X', 'X', gen_random_uuid(), gen_random_uuid(), 99, repeat('f',64), repeat('f',64))",
        (t,))
    (occurred, seq, prev), = sql("peep_wp2", t, "SELECT occurred_at, chain_seq, prev_hash FROM platform.audit_event",
                                 fetch=True)
    assert occurred.year >= 2026 and seq == 1 and prev is None


# ------------------------------------------------------------------ 006 TR-1 independent of session tenant
@pytest.mark.parametrize("switch_to", ["", "other"])
def test_006_tr1_cannot_be_bypassed_by_changing_tenant_before_commit(conn, world, switch_to):
    t = world.t["T1"]
    other = world.t["T2"]["tenant"]
    with pytest.raises(PortError) as exc, unit_of_work(conn, "peep_wp2", t["tenant"]) as c:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                  "design_revision_id) VALUES (%s,%s,'FREEZE_EVALUATION',true,'RECORD',%s)",
                  (t["tenant"], uuid.uuid4(), t["rev"]))
        c.execute("SELECT set_config('peep.tenant_id', %s, true)", ("" if switch_to == "" else str(other),))
    assert_code(exc, "ENTITY_SUBTYPE_MISSING")


def test_006_tr6_compares_real_tenants(database, world):
    """TR-6 now sees the revision's real tenant (CL-11a-001 resolved): the message names T2."""
    t1, t2 = world.t["T1"], world.t["T2"]
    with _su(database, t1["tenant"]) as su, pytest.raises(psycopg.errors.RaiseException) as exc:
        su.execute("INSERT INTO wp2.lockfile_package_pin VALUES (%s,%s,%s,%s)", (t1["tenant"], t2["rev"], uuid.uuid4(), H))
    assert "TENANT_MISMATCH" in str(exc.value) and str(t2["tenant"]) in str(exc.value)


# ------------------------------------------------------------------ 007 / 008 session helper
def test_007_unit_of_work_refuses_an_open_transaction(conn, world):
    conn.execute("SELECT 1")                         # opens a transaction (autocommit off)
    with pytest.raises(RuntimeError, match="idle connection"), unit_of_work(conn, "peep_wp2", world.t["T1"]["tenant"]):
        pass
    conn.rollback()


def test_008_release_role_is_not_an_application_module_role():
    assert RELEASE_ROLE not in MODULE_ROLES
    with pytest.raises(ValueError):
        unit_of_work(None, RELEASE_ROLE, None).__enter__()


# ------------------------------------------------------------------ 010 owner roles exist for every owner_wp value
def test_010_every_owner_wp_value_has_a_role(conn):
    check = conn.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = "
                         "'platform.entity_kind'::regclass AND contype = 'c'").fetchall()
    values = set()
    for (d,) in check:
        values |= {v.lower() for v in __import__("re").findall(r"'([A-Z0-9]+)'", d) if v.startswith("WP")}
    roles = {r for (r,) in conn.execute("SELECT rolname FROM pg_roles WHERE rolname LIKE 'peep_wp%'").fetchall()}
    assert {f"peep_{v}" for v in values} <= roles


# ------------------------------------------------------------------ 011 unambiguous hash input
def test_011_hash_does_not_collide_across_field_boundaries(conn):
    base = {"id": 1, "chain_seq": 1, "tenant_id": str(uuid.uuid4()), "occurred_at": "2026-12-05T00:00:00Z",
            "actor_id": str(uuid.uuid4()), "actor_kind": "USER", "object_id": str(uuid.uuid4()),
            "correlation_id": str(uuid.uuid4()), "row_hash": ""}
    q = "SELECT platform.audit_row_hash(jsonb_populate_record(NULL::platform.audit_event, %s::jsonb))"
    import json
    h1 = conn.execute(q, (json.dumps(dict(base, action="A|B", object_kind="C")),)).fetchone()[0]
    h2 = conn.execute(q, (json.dumps(dict(base, action="A", object_kind="B|C")),)).fetchone()[0]
    assert h1 != h2


# ------------------------------------------------------------------ 012 verification of other tenants and truncation
def test_012_verifying_another_tenant_is_refused(sql, world):
    with pytest.raises(PortError) as exc:
        sql("peep_wp2", world.t["T1"]["tenant"], "SELECT * FROM platform.verify_audit_chain(%s)", (world.t["T2"]["tenant"],))
    assert_code(exc, "FORBIDDEN")


def test_012_rows_removed_from_the_end_are_detected(sql, world, database):
    t = world.t["T1"]["tenant"]
    for a in ("X1", "X2"):
        sql("peep_wp2", t, INSERT_AUDIT, (t, a))
    with psycopg.connect(database, autocommit=True) as su:
        su.execute("ALTER TABLE platform.audit_event DISABLE TRIGGER tr_append_only")
        su.execute("DELETE FROM platform.audit_event WHERE tenant_id=%s AND chain_seq = 2", (t,))
        su.execute("ALTER TABLE platform.audit_event ENABLE TRIGGER tr_append_only")
    assert sql("peep_wp2", t, "SELECT * FROM platform.verify_audit_chain(%s)", (t,), fetch=True) == [(1, 2)]


# ------------------------------------------------------------------ 013 CONTENT update/delete per state, entity CONTENT, CHECKs
@pytest.mark.parametrize("state,code", [("IN_REVIEW", "REVISION_NOT_EDITABLE"), ("FROZEN", "REVISION_FROZEN"),
                                        ("SUPERSEDED", "REVISION_FROZEN"), ("REJECTED", "REVISION_NOT_EDITABLE")])
def test_013_existing_content_cannot_be_updated_or_deleted(sql, world, state, code):
    label = "T1"
    t = world.t[label]
    pkg = publish(sql, world, label, version=f"5.0.{uuid.uuid4().int % 1000}")
    rev = t["rev"]                                   # fixture DRAFT holds the pin, then is driven to the state
    sql("peep_wp2", t["tenant"], "INSERT INTO wp2.lockfile_package_pin VALUES (%s,%s,%s,%s)", (t["tenant"], rev, pkg, H))
    if state == "SUPERSEDED":
        world.write_lockfile(label, rev)
        world.move(label, rev, "IN_REVIEW")
        world.store_evaluation(label, rev)
        world.move(label, rev, "FROZEN", freeze_class="WORKING", frozen_at="2026-12-05T00:00:00Z",
                   lockfile_hash="a" * 64, content_hash="b" * 64)
        nxt = world.new_revision(label, parent=rev)
        world.move(label, rev, "SUPERSEDED", superseded_by=nxt)
    else:
        _drive_to(world, label, rev, state)
    for stmt, params in (("UPDATE wp2.lockfile_package_pin SET content_hash=%s WHERE design_revision_id=%s",
                          ("d" * 64, rev)),
                         ("DELETE FROM wp2.lockfile_package_pin WHERE design_revision_id=%s", (rev,))):
        with pytest.raises(PortError) as exc:
            sql("peep_wp2", t["tenant"], stmt, params)
        assert_code(exc, code)


def test_013_content_entity_rows_frozen(conn, world, content_kind):
    t = world.t["T1"]
    tid = _insert_thing(conn, t["tenant"], t["rev"])
    world.freeze("T1", t["rev"])
    with pytest.raises(PortError) as exc, unit_of_work(conn, "peep_wp2", t["tenant"]) as c:
        c.execute("DELETE FROM test_kinds.thing WHERE id=%s", (tid,))
    assert_code(exc, "REVISION_FROZEN")
    with pytest.raises(PortError) as exc, unit_of_work(conn, "peep_wp2", t["tenant"]) as c:
        c.execute("DELETE FROM platform.entity WHERE id=%s", (tid,))
    assert_code(exc, "REVISION_FROZEN")


def test_013_superseded_by_requires_superseded_state(world):
    other = revision_in(world, "T1", "IN_REVIEW")
    with pytest.raises(psycopg.errors.CheckViolation):
        world.sql("peep_wp2", world.t["T1"]["tenant"], "UPDATE wp2.design_revision SET superseded_by=%s WHERE id=%s",
                  (world.t["T1"]["rev"], other))


def test_013_frozen_requires_content_hash(world):
    rev = world.t["T1"]["rev"]
    world.write_lockfile("T1", rev)
    world.move("T1", rev, "IN_REVIEW")
    world.store_evaluation("T1", rev)
    with pytest.raises(psycopg.errors.CheckViolation):
        world.move("T1", rev, "FROZEN", freeze_class="WORKING", frozen_at="2026-12-05T00:00:00Z", lockfile_hash="a" * 64)


# ------------------------------------------------------------------ 015 REJECTED same-state
def test_015_rejected_revision_cannot_change(world):
    rev = revision_in(world, "T1", "REJECTED")
    with pytest.raises(PortError) as exc:
        world.sql("peep_wp2", world.t["T1"]["tenant"], "UPDATE wp2.design_revision SET rejected_at=now() WHERE id=%s",
                  (rev,))
    assert_code(exc, "REVISION_NOT_EDITABLE")


# ------------------------------------------------------------------ 016 freeze needs the lockfile header
@pytest.mark.parametrize("header", [None, "e" * 64])
def test_016_freeze_requires_matching_lockfile_header(world, header):
    rev = world.t["T1"]["rev"]
    if header:
        world.write_lockfile("T1", rev, header)
    world.move("T1", rev, "IN_REVIEW")
    world.store_evaluation("T1", rev)
    with pytest.raises(PortError) as exc:
        world.move("T1", rev, "FROZEN", freeze_class="WORKING", frozen_at="2026-12-05T00:00:00Z",
                   lockfile_hash="a" * 64, content_hash="b" * 64)
    assert_code(exc, "FREEZE_POLICY_UNMET")


# ------------------------------------------------------------------ 017 TRUNCATE guards
@pytest.mark.parametrize("table,code", [("wp2.package_version", "PACKAGE_IMMUTABLE"),
                                        ("wp2.package_dependency", "PACKAGE_IMMUTABLE"),
                                        ("wp2.freeze_evaluation", "RECORD_IMMUTABLE"),
                                        ("wp2.freeze_check", "RECORD_IMMUTABLE")])
def test_017_truncate_forbidden_even_for_superuser(database, table, code):
    with psycopg.connect(database) as su, pytest.raises(psycopg.errors.RaiseException, match=code):
        su.execute(f"TRUNCATE {table} CASCADE")


# ------------------------------------------------------------------ 019 unsafe pre-existing roles stop the migration
@pytest.mark.serial   # OPS-CI-FAST (DR-087): gives the cluster-wide role peep_ai BYPASSRLS for a moment: other workers would see RLS bypassed or fail migration 0001
def test_019_migration_refuses_unsafe_existing_roles(database):
    from pathlib import Path
    sql_text = (Path(__file__).resolve().parents[2] / "migrations/sql/0001_platform_ws_wp2_baseline.sql").read_text()
    name = f"peep_unsafe_{uuid.uuid4().hex[:6]}"
    with psycopg.connect(database, autocommit=True) as su:
        su.execute(f'CREATE DATABASE "{name}"')
        su.execute("ALTER ROLE peep_ai BYPASSRLS")
        try:
            with psycopg.connect(_with_db(database, name)) as c, \
                    pytest.raises(psycopg.errors.RaiseException, match="MIGRATION_ROLE_UNSAFE"):
                c.execute(sql_text)
        finally:
            su.execute("ALTER ROLE peep_ai NOBYPASSRLS")
            su.execute(f'DROP DATABASE "{name}" WITH (FORCE)')


def test_unused_imports_guard():
    assert insert_freeze_evaluation and revision_in and content_kind


# ------------------------------------------------------------------ Codex r1 findings (CX-CL-11a-D-001…004)
@pytest.mark.parametrize("state", ["DRAFT", "IN_REVIEW"])
@pytest.mark.parametrize("column", ["lockfile_hash", "content_hash"])
def test_cx001_a_single_freeze_hash_cannot_be_set_before_freeze(world, state, column):
    rev = revision_in(world, "T1", state)
    with pytest.raises(psycopg.errors.CheckViolation):
        world.sql("peep_wp2", world.t["T1"]["tenant"], f"UPDATE wp2.design_revision SET {column}=%s WHERE id=%s",
                  ("a" * 64, rev))


@pytest.mark.parametrize("cols", [("oidc_issuer",), ("oidc_subject",)])
def test_cx001_sweep_local_user_cannot_carry_half_an_oidc_identity(sql, world, cols):
    values = {"oidc_issuer": "https://idp.example", "oidc_subject": "abc"}
    col = cols[0]
    with pytest.raises(psycopg.errors.CheckViolation):
        sql("peep_identity", world.t["T1"]["tenant"],
            f"INSERT INTO platform.user_account (user_id, display_name, auth_mode, {col}) "
            "VALUES (%s, 'u', 'LOCAL_SINGLE_USER', %s)", (uuid.uuid4(), values[col]))
    with pytest.raises(psycopg.errors.CheckViolation):
        sql("peep_identity", world.t["T1"]["tenant"],
            f"INSERT INTO platform.user_account (user_id, display_name, auth_mode, {col}) VALUES (%s, 'u', 'OIDC', %s)",
            (uuid.uuid4(), values[col]))


def test_cx003_all_rows_deleted_while_head_remains_is_a_break(sql, world, database):
    t = world.t["T1"]["tenant"]
    for a in ("Y1", "Y2"):
        sql("peep_wp2", t, INSERT_AUDIT, (t, a))
    with psycopg.connect(database, autocommit=True) as su:
        su.execute("ALTER TABLE platform.audit_event DISABLE TRIGGER tr_append_only")
        su.execute("DELETE FROM platform.audit_event WHERE tenant_id=%s", (t,))
        su.execute("ALTER TABLE platform.audit_event ENABLE TRIGGER tr_append_only")
    assert sql("peep_wp2", t, "SELECT * FROM platform.verify_audit_chain(%s)", (t,), fetch=True) == [(0, 1)]


def test_cx003_head_deleted_while_rows_remain_is_a_break(sql, world, database):
    t = world.t["T1"]["tenant"]
    sql("peep_wp2", t, INSERT_AUDIT, (t, "Z1"))
    with psycopg.connect(database, autocommit=True) as su:
        su.execute("DELETE FROM platform.audit_chain_head WHERE tenant_id=%s", (t,))
    assert sql("peep_wp2", t, "SELECT * FROM platform.verify_audit_chain(%s)", (t,), fetch=True) == [(1, 2)]


def test_cx003_empty_chain_is_intact(sql, world):
    t = world.t["T2"]["tenant"]
    assert sql("peep_wp2", t, "SELECT * FROM platform.verify_audit_chain(%s)", (t,), fetch=True) == [(0, None)]


def test_cx004_overriding_system_value_cannot_choose_the_audit_id(sql, world):
    t = world.t["T1"]["tenant"]
    sql("peep_wp2", t, "INSERT INTO platform.audit_event (id, tenant_id, actor_id, actor_kind, action, object_kind, "
        "object_id, correlation_id, chain_seq, row_hash) OVERRIDING SYSTEM VALUE VALUES (-1, %s, gen_random_uuid(), "
        "'USER', 'X', 'X', gen_random_uuid(), gen_random_uuid(), 0, '')", (t,))
    (rid,), = sql("peep_wp2", t, "SELECT id FROM platform.audit_event", fetch=True)
    assert rid > 0
