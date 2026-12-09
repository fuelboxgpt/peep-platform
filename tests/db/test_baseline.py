"""CL-11a database baseline: one or more tests per requirement R-01…R-20 (tasks/CL-11a/TASK_PACKET.md).

Every negative test asserts the stable error code, or the PostgreSQL error class for rules the
database enforces natively (FK, CHECK, unique, privilege, RLS).
"""

import uuid

import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.shared.errors import PortError

from .conftest import assert_code

pytestmark = pytest.mark.db
H = "c" * 64


def insert_freeze_evaluation(conn, world, label, rev=None):
    """A complete, passing WORKING evaluation (registry row, subtype row and P1–P7 checks; P7 since S2-REL)."""
    return world.store_evaluation(label, rev or world.t[label]["rev"])


def publish(sql, world, label, package_id="params.core", version="1.0.0", ptype="PARAMETER"):
    t = world.t[label]
    pid = uuid.uuid4()
    sql("peep_wp2", t["tenant"],
        "INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, "
        "declared_change_class, content, content_hash, structure_hash, published_by) "
        "VALUES (%s,'TENANT',%s,%s,%s,%s,'MINOR','{}',%s,%s,%s)",
        (pid, t["tenant"], package_id, version, ptype, H, H if ptype == "TOPOLOGY" else None, world.user))
    return pid


# ------------------------------------------------------------------ R-20 migration
def test_r20_migration_creates_all_tables_and_is_forward_only(conn, database):
    with conn.cursor() as cur:
        cur.execute("SELECT schemaname || '.' || tablename FROM pg_tables WHERE schemaname IN ('platform','ws','wp2')")
        tables = {r[0] for r in cur.fetchall()}
    expected = {"platform.tenant", "platform.organisation", "platform.user_account", "platform.membership",
                "platform.entity_kind", "platform.entity", "platform.audit_event", "platform.outbox_event",
                "platform.inbox", "ws.project", "ws.product", "ws.product_variant", "wp2.package_version",
                "wp2.package_dependency", "wp2.design_revision", "wp2.lockfile", "wp2.lockfile_package_pin",
                "wp2.freeze_evaluation", "wp2.freeze_check"}
    assert expected <= tables
    import sys
    from importlib import import_module
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "migrations" / "versions"))
    mod = import_module("0001_baseline")
    with pytest.raises(RuntimeError, match="forward-only"):
        mod.downgrade()


# ------------------------------------------------------------------ R-01 / R-02 tenant columns and keys
def test_r01_r02_every_tenant_owned_table_has_not_null_tenant_and_scoped_key(conn):
    tenant_owned = ["platform.organisation", "platform.membership", "ws.project", "ws.product", "ws.product_variant",
                    "wp2.design_revision", "platform.entity", "wp2.lockfile", "wp2.lockfile_package_pin",
                    "wp2.freeze_evaluation", "wp2.freeze_check", "platform.audit_event", "platform.outbox_event"]
    with conn.cursor() as cur:
        for t in tenant_owned:
            s, n = t.split(".")
            cur.execute("SELECT is_nullable FROM information_schema.columns WHERE table_schema=%s AND table_name=%s "
                        "AND column_name='tenant_id'", (s, n))
            assert cur.fetchone() == ("NO",), t
            # a unique or primary key that starts with tenant_id, or a composite key containing it
            cur.execute("""SELECT bool_or(a.attname = 'tenant_id')
                             FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
                            WHERE i.indrelid = %s::regclass AND i.indisunique""", (t,))
            assert cur.fetchone()[0], f"{t} has no tenant-scoped unique key"
        cur.execute("SELECT is_nullable FROM information_schema.columns WHERE table_schema='wp2' "
                    "AND table_name='package_version' AND column_name='tenant_id'")
        assert cur.fetchone() == ("YES",)                       # SYSTEM exception only


def test_r01_system_scope_requires_null_tenant(sql, world, database):
    t = world.t["T1"]["tenant"]
    stmt = ("INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, "
            "declared_change_class, content, content_hash, published_by) "
            "VALUES (%s,'SYSTEM',%s,'vocab.units','1.0.0','VOCABULARY','MINOR','{}',%s,%s)")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):       # RLS layer
        sql("peep_release", t, stmt, (uuid.uuid4(), t, H, world.user))
    with psycopg.connect(database) as su, pytest.raises(psycopg.errors.CheckViolation):   # CHECK layer (RLS bypassed)
        su.execute(stmt, (uuid.uuid4(), t, H, world.user))


# ------------------------------------------------------------------ R-03 composite tenant FKs
def test_r03_cross_tenant_reference_rejected(sql, world):
    t1, t2 = world.t["T1"], world.t["T2"]
    # a T1 revision pointing at T2's variant: invisible to T1 and rejected by the composite FK
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        sql("peep_wp2", t1["tenant"],
            "INSERT INTO wp2.design_revision (tenant_id, id, variant_id, created_by) VALUES (%s,%s,%s,%s)",
            (t1["tenant"], uuid.uuid4(), t2["variant"], world.user))
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        sql("peep_ws", t1["tenant"], "INSERT INTO ws.product VALUES (%s,%s,%s,%s,%s)",
            (t1["tenant"], uuid.uuid4(), t2["project"], "X", "x"))


def test_r03_all_fks_between_tenant_owned_tables_include_tenant(conn):
    tenant_owned = {"organisation", "membership", "project", "product", "product_variant", "design_revision",
                    "entity", "lockfile", "lockfile_package_pin", "freeze_evaluation", "freeze_check",
                    "audit_event", "outbox_event", "audit_chain_head"}
    with conn.cursor() as cur:
        cur.execute("""SELECT c.conname, cl.relname, rf.relname,
                              (SELECT array_agg(a.attname) FROM pg_attribute a
                                WHERE a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey))
                         FROM pg_constraint c JOIN pg_class cl ON cl.oid = c.conrelid
                         JOIN pg_class rf ON rf.oid = c.confrelid
                         JOIN pg_namespace n ON n.oid = cl.relnamespace
                        WHERE c.contype = 'f' AND n.nspname IN ('platform','ws','wp2')""")
        for name, src, dst, cols in cur.fetchall():
            if src in tenant_owned and dst in tenant_owned:
                assert "tenant_id" in cols, f"{src}.{name} → {dst} lacks tenant_id"
            if dst == "package_version":                        # V.3 rule 6: knowledge refs need the tenant check
                cur2 = conn.execute("SELECT count(*) FROM pg_trigger WHERE tgrelid = %s::regclass AND tgname IN "
                                    "('tr07_knowledge_ref','tr05_dependency_tenant')", (f"wp2.{src}",))
                assert cur2.fetchone()[0] >= 1, f"{src}.{name} → package_version has no tenant check"


# ------------------------------------------------------------------ R-04 registry key, TR-6
def test_r04_tr6_rejects_tenant_different_from_revision(conn, world):
    """TR-6 must catch a mismatch even where RLS lets the row through (owner bypass is off, so test as owner role
    with tenant of the row but revision of the other tenant is impossible via FK: TR-6 fires first)."""
    t1, t2 = world.t["T1"], world.t["T2"]
    with pytest.raises(PortError) as exc, unit_of_work(conn, "peep_wp2", t1["tenant"]) as c:
        c.execute("INSERT INTO wp2.lockfile_package_pin VALUES (%s,%s,%s,%s)",
                  (t1["tenant"], t2["rev"], uuid.uuid4(), H))
    assert_code(exc, "TENANT_MISMATCH")


def test_r04_tr6_function_detects_mismatch_directly(conn, database, world):
    """Bypass RLS (superuser) to show TR-6 itself rejects a mismatched row: the second line of defence."""
    t1, t2 = world.t["T1"], world.t["T2"]
    with psycopg.connect(database) as su, pytest.raises(psycopg.errors.RaiseException, match="TENANT_MISMATCH"):
        su.execute("SELECT set_config('peep.tenant_id', %s, false)", (str(t1["tenant"]),))
        su.execute("INSERT INTO wp2.lockfile_package_pin VALUES (%s,%s,%s,%s)",
                   (t1["tenant"], t2["rev"], uuid.uuid4(), H))


def test_r04_registry_has_tenant_scoped_typed_reference_key(conn):
    with conn.cursor() as cur:
        cur.execute("""SELECT pg_get_indexdef(i.indexrelid) FROM pg_index i
                        WHERE i.indrelid = 'platform.entity'::regclass AND i.indisunique""")
        defs = [r[0] for r in cur.fetchall()]
    assert any("(tenant_id, id, kind, design_revision_id)" in d for d in defs)
    assert any("(id, kind, design_revision_id)" in d for d in defs)


# ------------------------------------------------------------------ R-05 SYSTEM packages
def test_r05_system_packages_readable_by_every_tenant_writable_only_by_release(sql, world):
    pid = uuid.uuid4()
    sql("peep_release", None,
        "INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, "
        "declared_change_class, content, content_hash, published_by) "
        "VALUES (%s,'SYSTEM',NULL,'vocab.units','1.0.0','VOCABULARY','MINOR','{}',%s,%s)", (pid, H, world.user))
    for label in ("T1", "T2"):
        rows = sql("peep_wp3", world.t[label]["tenant"], "SELECT id FROM wp2.package_version WHERE id=%s", (pid,),
                   fetch=True)
        assert rows == [(pid,)]
    with pytest.raises(psycopg.errors.InsufficientPrivilege):   # RLS: tenant role cannot write SYSTEM
        sql("peep_wp2", world.t["T1"]["tenant"],
            "INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, "
            "declared_change_class, content, content_hash, published_by) "
            "VALUES (%s,'SYSTEM',NULL,'vocab.x','1.0.0','VOCABULARY','MINOR','{}',%s,%s)", (uuid.uuid4(), H, world.user))


def test_r05_tenant_packages_are_private(sql, world):
    pid = publish(sql, world, "T1")
    assert sql("peep_wp2", world.t["T2"]["tenant"], "SELECT 1 FROM wp2.package_version WHERE id=%s", (pid,),
               fetch=True) == []


# ------------------------------------------------------------------ R-06 RLS, unset tenant fails closed
def test_r06_rls_enabled_and_forced_on_every_tenant_owned_table(conn):
    with conn.cursor() as cur:
        cur.execute("""SELECT n.nspname||'.'||c.relname, c.relrowsecurity, c.relforcerowsecurity
                         FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                        WHERE n.nspname IN ('platform','ws','wp2','comp') AND c.relkind = 'r'""")
        rows = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
    exempt = {"platform.user_account", "platform.entity_kind", "platform.inbox"}   # not tenant-owned
    for t, flags in rows.items():
        if t not in exempt:
            assert flags == (True, True), t


def test_r06_unset_tenant_sees_nothing_and_cannot_write(sql, world):
    for table in ("wp2.design_revision", "ws.product_variant", "platform.entity", "platform.audit_event"):
        assert sql("peep_wp2", None, f"SELECT count(*) FROM {table}", fetch=True) == [(0,)]
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        sql("peep_wp2", None,
            "INSERT INTO wp2.design_revision (tenant_id, id, variant_id, created_by) VALUES (%s,%s,%s,%s)",
            (world.t["T1"]["tenant"], uuid.uuid4(), world.t["T1"]["variant"], world.user))


def test_r06_tenant_sees_only_its_own_rows(sql, world):
    rows = sql("peep_wp2", world.t["T1"]["tenant"], "SELECT DISTINCT tenant_id FROM wp2.design_revision", fetch=True)
    assert rows == [(world.t["T1"]["tenant"],)]


def test_r06_reset_setting_does_not_error(conn, world):
    """RC-058: after SET then RESET the setting is '' and the policy must return no rows, not raise."""
    with conn.transaction():
        conn.execute('SET LOCAL ROLE "peep_wp2"')
        conn.execute("SELECT set_config('peep.tenant_id', %s, true)", (str(world.t["T1"]["tenant"]),))
        conn.execute("RESET peep.tenant_id")
        assert conn.execute("SELECT count(*) FROM wp2.design_revision").fetchone() == (0,)


# ------------------------------------------------------------------ R-07 entity_kind and registry shape
def test_r07_entity_kind_triple_must_match(conn, world):
    t = world.t["T1"]
    with pytest.raises(psycopg.errors.ForeignKeyViolation), unit_of_work(conn, "peep_wp2", t["tenant"]) as c:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                  "design_revision_id) VALUES (%s,%s,'FREEZE_EVALUATION',true,'CONTENT',%s)",
                  (t["tenant"], uuid.uuid4(), t["rev"]))


def test_r07_revision_scoped_requires_revision(conn, world):
    t = world.t["T1"]
    with pytest.raises(psycopg.errors.CheckViolation), unit_of_work(conn, "peep_wp2", t["tenant"]) as c:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                  "design_revision_id) VALUES (%s,%s,'FREEZE_EVALUATION',true,'RECORD',NULL)", (t["tenant"], uuid.uuid4()))


# ------------------------------------------------------------------ R-08 owner-module registry writes
def test_r08_only_owner_module_role_inserts_a_kind(conn, world):
    t = world.t["T1"]
    with pytest.raises(psycopg.errors.InsufficientPrivilege), unit_of_work(conn, "peep_wp3", t["tenant"]) as c:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                  "design_revision_id) VALUES (%s,%s,'FREEZE_EVALUATION',true,'RECORD',%s)",
                  (t["tenant"], uuid.uuid4(), t["rev"]))
    assert insert_freeze_evaluation(conn, world, "T1")          # WP2 owns FREEZE_EVALUATION


def test_r08_application_role_has_no_direct_privileges(conn, database):
    with conn.cursor() as cur:
        cur.execute("""SELECT count(*) FROM information_schema.role_table_grants
                        WHERE grantee = 'peep_app' AND table_schema IN ('platform','ws','wp2')""")
        assert cur.fetchone() == (0,)


# ------------------------------------------------------------------ R-09 TR-1
def test_r09_tr1_registry_row_without_subtype_fails_at_commit(conn, world):
    t = world.t["T1"]
    with pytest.raises(PortError) as exc, unit_of_work(conn, "peep_wp2", t["tenant"]) as c:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                  "design_revision_id) VALUES (%s,%s,'FREEZE_EVALUATION',true,'RECORD',%s)",
                  (t["tenant"], uuid.uuid4(), t["rev"]))
    assert_code(exc, "ENTITY_SUBTYPE_MISSING")


def test_r09_tr1_registry_row_with_subtype_commits(conn, world):
    fid = insert_freeze_evaluation(conn, world, "T1")
    with unit_of_work(conn, "peep_wp2", world.t["T1"]["tenant"]) as c:
        assert c.execute("SELECT kind FROM platform.entity WHERE id=%s", (fid,)).fetchone() == ("FREEZE_EVALUATION",)


# ------------------------------------------------------------------ R-10 TR-2 (with a test-only CONTENT kind)
@pytest.fixture
def content_kind(database):
    """A test-only CONTENT kind owned by WP2, so TR-2 can be exercised before WP4A tables exist (CL-11b)."""
    with psycopg.connect(database, autocommit=True) as su:
        su.execute("CREATE SCHEMA IF NOT EXISTS test_kinds AUTHORIZATION peep_owner")
        su.execute("SET ROLE peep_owner")
        su.execute("""CREATE TABLE IF NOT EXISTS test_kinds.thing (
              tenant_id uuid NOT NULL, id uuid PRIMARY KEY, kind text NOT NULL DEFAULT 'TEST_THING',
              design_revision_id uuid NOT NULL,
              FOREIGN KEY (tenant_id, id, kind, design_revision_id)
                REFERENCES platform.entity(tenant_id, id, kind, design_revision_id))""")
        su.execute("""DO $$ BEGIN
              IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname='tr2' AND tgrelid='test_kinds.thing'::regclass) THEN
                CREATE TRIGGER tr3 BEFORE INSERT OR UPDATE OR DELETE ON test_kinds.thing
                  FOR EACH ROW EXECUTE FUNCTION platform.tr3_mutability('CONTENT');
                CREATE CONSTRAINT TRIGGER tr2 AFTER DELETE ON test_kinds.thing DEFERRABLE INITIALLY DEFERRED
                  FOR EACH ROW EXECUTE FUNCTION platform.tr2_delete_registry_row();
                ALTER TABLE test_kinds.thing ENABLE ROW LEVEL SECURITY; ALTER TABLE test_kinds.thing FORCE ROW LEVEL SECURITY;
                CREATE POLICY t ON test_kinds.thing USING (tenant_id = platform.current_tenant())
                  WITH CHECK (tenant_id = platform.current_tenant());
              END IF; END $$""")
        su.execute("GRANT USAGE ON SCHEMA test_kinds TO peep_wp2, peep_integrity")
        su.execute("GRANT SELECT ON test_kinds.thing TO peep_integrity")      # TR-1 reads subtype tables
        su.execute("GRANT SELECT, INSERT, DELETE ON test_kinds.thing TO peep_wp2")
        su.execute("RESET ROLE")
        su.execute("INSERT INTO platform.entity_kind VALUES ('TEST_THING','WP2',true,'CONTENT','test_kinds.thing') "
                   "ON CONFLICT DO NOTHING")
    return "TEST_THING"


def _insert_thing(conn, t, rev):
    tid = uuid.uuid4()
    with unit_of_work(conn, "peep_wp2", t) as c:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                  "design_revision_id) VALUES (%s,%s,'TEST_THING',true,'CONTENT',%s)", (t, tid, rev))
        c.execute("INSERT INTO test_kinds.thing (tenant_id, id, design_revision_id) VALUES (%s,%s,%s)", (t, tid, rev))
    return tid


def test_r10_tr2_deleting_subtype_row_deletes_registry_row(conn, world, content_kind):
    t = world.t["T1"]
    tid = _insert_thing(conn, t["tenant"], t["rev"])
    with unit_of_work(conn, "peep_wp2", t["tenant"]) as c:
        c.execute("DELETE FROM test_kinds.thing WHERE id=%s", (tid,))
    with unit_of_work(conn, "peep_wp2", t["tenant"]) as c:
        assert c.execute("SELECT count(*) FROM platform.entity WHERE id=%s", (tid,)).fetchone() == (0,)


def test_r10_tr2_registry_row_cannot_survive_a_foreign_module_delete(conn, database, world, content_kind):
    """A module that may delete the subtype row but not the registry row gets ENTITY_ORPHAN or a policy error."""
    t = world.t["T1"]
    tid = _insert_thing(conn, t["tenant"], t["rev"])
    with psycopg.connect(database, autocommit=True) as su:
        su.execute("GRANT USAGE ON SCHEMA test_kinds TO peep_wp3")
        su.execute("GRANT SELECT, DELETE ON test_kinds.thing TO peep_wp3")
    with pytest.raises(PortError) as exc, unit_of_work(conn, "peep_wp3", t["tenant"]) as c:
        c.execute("DELETE FROM test_kinds.thing WHERE id=%s", (tid,))
    assert_code(exc, "ENTITY_ORPHAN")


# ------------------------------------------------------------------ R-11 TR-3 matrix
@pytest.mark.parametrize("state,expected", [("DRAFT", None), ("IN_REVIEW", "REVISION_NOT_EDITABLE"),
                                            ("FROZEN", "REVISION_FROZEN"), ("SUPERSEDED", "REVISION_FROZEN"),
                                            ("REJECTED", "REVISION_NOT_EDITABLE")])
def test_r11_content_writes_by_state(conn, sql, world, state, expected):
    label = "T1"
    t = world.t[label]
    pkg = publish(sql, world, label, version=f"1.0.{uuid.uuid4().int % 1000}")
    rev = revision_in(world, label, state)
    stmt = "INSERT INTO wp2.lockfile_package_pin VALUES (%s,%s,%s,%s)"
    if expected is None:
        sql("peep_wp2", t["tenant"], stmt, (t["tenant"], rev, pkg, H))
        sql("peep_wp2", t["tenant"], "UPDATE wp2.lockfile_package_pin SET content_hash=%s WHERE design_revision_id=%s",
            ("d" * 64, rev))
        sql("peep_wp2", t["tenant"], "DELETE FROM wp2.lockfile_package_pin WHERE design_revision_id=%s", (rev,))
    else:
        with pytest.raises(PortError) as exc:
            sql("peep_wp2", t["tenant"], stmt, (t["tenant"], rev, pkg, H))
        assert_code(exc, expected)


def revision_in(world, label, state):
    """A revision of ``label`` in ``state``. Non-DRAFT states free the fixture draft first (one DRAFT per variant)."""
    t = world.t[label]
    if state == "DRAFT":
        return t["rev"]
    world.move(label, t["rev"], "IN_REVIEW")
    rev = world.new_revision(label)
    _drive_to(world, label, rev, state)
    return rev


def _drive_to(world, label, rev, state):
    path = {"DRAFT": [], "IN_REVIEW": ["IN_REVIEW"], "REJECTED": ["IN_REVIEW", "REJECTED"],
            "FROZEN": ["IN_REVIEW", "FROZEN"], "SUPERSEDED": ["IN_REVIEW", "FROZEN", "SUPERSEDED"]}[state]
    if "FROZEN" in path:
        world.write_lockfile(label, rev)
    for s in path:
        if s == "FROZEN":
            world.move(label, rev, "FROZEN", freeze_class="WORKING", frozen_at="2026-12-05T00:00:00Z",
                       lockfile_hash="a" * 64, content_hash="b" * 64)
        elif s == "IN_REVIEW" and "FROZEN" in path:
            world.move(label, rev, s)
            world.store_evaluation(label, rev)
            continue
        elif s == "SUPERSEDED":
            other = world.t[label]["rev"]
            world.move(label, rev, "SUPERSEDED", superseded_by=other)
        elif s == "REJECTED":
            world.move(label, rev, "REJECTED", rejected_at="2026-12-05T00:00:00Z")
        else:
            world.move(label, rev, s)


@pytest.mark.parametrize("state,insert_ok", [("DRAFT", True), ("IN_REVIEW", True), ("FROZEN", True),
                                             ("SUPERSEDED", True), ("REJECTED", False)])
def test_r11_record_inserts_by_state_and_never_updated(conn, database, world, state, insert_ok):
    label = "T1"
    rev = revision_in(world, label, state)
    if insert_ok:
        fid = insert_freeze_evaluation(conn, world, label, rev)
        for stmt in ("UPDATE wp2.freeze_evaluation SET passed = true WHERE id=%s",
                     "DELETE FROM wp2.freeze_evaluation WHERE id=%s"):
            # layer 1: module roles have no UPDATE/DELETE privilege on RECORD tables
            with pytest.raises(psycopg.errors.InsufficientPrivilege), \
                    unit_of_work(conn, "peep_wp2", world.t[label]["tenant"]) as c:
                c.execute(stmt, (fid,))
            # layer 2: TR-3 rejects even a superuser
            with psycopg.connect(database) as su, \
                    pytest.raises(psycopg.errors.RaiseException, match="RECORD_IMMUTABLE"):
                su.execute("SELECT set_config('peep.tenant_id', %s, false)", (str(world.t[label]["tenant"]),))
                su.execute(stmt, (fid,))
    else:
        with pytest.raises(PortError) as exc:
            insert_freeze_evaluation(conn, world, label, rev)
        assert_code(exc, "REVISION_NOT_EDITABLE")


def test_r11_rows_cannot_move_between_revisions(sql, world):
    t = world.t["T1"]
    pkg = publish(sql, world, "T1", version="2.0.0")
    sql("peep_wp2", t["tenant"], "INSERT INTO wp2.lockfile_package_pin VALUES (%s,%s,%s,%s)", (t["tenant"], t["rev"], pkg, H))
    world.move("T1", t["rev"], "IN_REVIEW")
    other = world.new_revision("T1")                           # same tenant, DRAFT
    with pytest.raises(PortError) as exc:
        sql("peep_wp2", t["tenant"], "UPDATE wp2.lockfile_package_pin SET design_revision_id=%s WHERE design_revision_id=%s",
            (other, t["rev"]))
    assert_code(exc, "REVISION_NOT_EDITABLE")
    assert "move between revisions" in exc.value.message


# ------------------------------------------------------------------ R-12 TR-4 transitions
ALLOWED = {("DRAFT", "IN_REVIEW"), ("IN_REVIEW", "DRAFT"), ("IN_REVIEW", "FROZEN"), ("IN_REVIEW", "REJECTED"),
           ("FROZEN", "SUPERSEDED")}
STATES = ["DRAFT", "IN_REVIEW", "FROZEN", "SUPERSEDED", "REJECTED"]


@pytest.mark.parametrize("src,dst", [(a, b) for a in STATES for b in STATES if a != b and (a, b) not in ALLOWED])
def test_r12_illegal_transitions_rejected(world, src, dst):
    label = "T1"
    rev = revision_in(world, label, src)
    with pytest.raises(PortError) as exc:
        world.move(label, rev, dst)
    assert_code(exc, "ILLEGAL_TRANSITION")


def test_r12_freeze_fields_are_write_once(world):
    rev = world.t["T1"]["rev"]
    world.freeze("T1", rev)
    for col, val in (("lockfile_hash", "e" * 64), ("content_hash", "e" * 64), ("frozen_at", "2027-01-01T00:00:00Z"),
                     ("freeze_class", "RELEASE")):
        with pytest.raises(PortError) as exc:
            world.sql("peep_wp2", world.t["T1"]["tenant"], f"UPDATE wp2.design_revision SET {col}=%s WHERE id=%s", (val, rev))
        assert_code(exc, "FREEZE_FIELD_IMMUTABLE")


def test_r12_identity_fields_are_write_once(world):
    with pytest.raises(PortError) as exc:
        world.sql("peep_wp2", world.t["T1"]["tenant"], "UPDATE wp2.design_revision SET created_by=%s WHERE id=%s",
                  (uuid.uuid4(), world.t["T1"]["rev"]))
    assert_code(exc, "FREEZE_FIELD_IMMUTABLE")


def test_r12_only_draft_may_be_deleted(world):
    rev = world.t["T1"]["rev"]
    world.move("T1", rev, "IN_REVIEW")
    with pytest.raises(PortError) as exc:
        world.sql("peep_wp2", world.t["T1"]["tenant"], "DELETE FROM wp2.design_revision WHERE id=%s", (rev,))
    assert_code(exc, "ILLEGAL_TRANSITION")


def test_r12_full_legal_path(world):
    rev = world.t["T1"]["rev"]
    world.move("T1", rev, "IN_REVIEW")
    world.move("T1", rev, "DRAFT")
    world.freeze("T1", rev)
    nxt = world.new_revision("T1", parent=rev)
    world.move("T1", rev, "SUPERSEDED", superseded_by=nxt)


# ------------------------------------------------------------------ R-13 CHECK constraints
@pytest.mark.parametrize("extra", [{"freeze_class": None}, {"lockfile_hash": None}, {"frozen_at": None}])
def test_r13_frozen_requires_all_freeze_fields(world, extra):
    rev = world.t["T1"]["rev"]
    world.write_lockfile("T1", rev)
    world.move("T1", rev, "IN_REVIEW")
    world.store_evaluation("T1", rev)
    fields = {"freeze_class": "WORKING", "frozen_at": "2026-12-05T00:00:00Z", "lockfile_hash": "a" * 64,
              "content_hash": "b" * 64}
    fields.update(extra)
    with pytest.raises(psycopg.errors.CheckViolation):
        world.move("T1", rev, "FROZEN", **fields)


def test_r13_rejected_requires_rejected_at(world):
    rev = world.t["T1"]["rev"]
    world.move("T1", rev, "IN_REVIEW")
    with pytest.raises(psycopg.errors.CheckViolation):
        world.move("T1", rev, "REJECTED")


def test_r13_draft_cannot_carry_freeze_class(world):
    with pytest.raises(psycopg.errors.CheckViolation):
        world.sql("peep_wp2", world.t["T1"]["tenant"], "UPDATE wp2.design_revision SET freeze_class='WORKING' WHERE id=%s",
                  (world.t["T1"]["rev"],))


# ------------------------------------------------------------------ R-14 one draft per variant
def test_r14_second_draft_for_variant_rejected(world):
    with pytest.raises(PortError) as exc:
        world.new_revision("T1")
    assert_code(exc, "REVISION_CONFLICT")                       # S1 T1-01 code (PR-CL-11a-021)


# ------------------------------------------------------------------ R-15 package immutability
def test_r15_published_package_cannot_change(sql, world):
    pid = publish(sql, world, "T1", version="3.0.0")
    for stmt in ("UPDATE wp2.package_version SET content='{\"x\":1}' WHERE id=%s",
                 "DELETE FROM wp2.package_version WHERE id=%s"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):   # layer 1: no privilege; layer 2 in the next test
            sql("peep_wp2", world.t["T1"]["tenant"], stmt, (pid,))


def test_r15_immutability_holds_even_for_the_owner(database, world, sql):
    pid = publish(sql, world, "T1", version="3.1.0")
    with psycopg.connect(database) as su, pytest.raises(psycopg.errors.RaiseException, match="PACKAGE_IMMUTABLE"):
        su.execute("UPDATE wp2.package_version SET version='9.9.9' WHERE id=%s", (pid,))


def test_r15_duplicate_version_rejected(sql, world):
    publish(sql, world, "T1", version="4.0.0")
    with pytest.raises(PortError) as exc:
        publish(sql, world, "T1", version="4.0.0")
    assert_code(exc, "PACKAGE_IMMUTABLE")


# ------------------------------------------------------------------ R-16 lockfile A pins
def test_r16_pin_must_reference_published_package(sql, world):
    t = world.t["T1"]
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        sql("peep_wp2", t["tenant"], "INSERT INTO wp2.lockfile_package_pin VALUES (%s,%s,%s,%s)",
            (t["tenant"], t["rev"], uuid.uuid4(), H))


# ------------------------------------------------------------------ R-17 freeze evaluation and checks
def test_r17_complete_working_and_release_evaluations_commit(world):
    world.store_evaluation("T1", world.t["T1"]["rev"], "WORKING")
    world.store_evaluation("T1", world.t["T1"]["rev"], "RELEASE")


@pytest.mark.parametrize("klass,kwargs", [
    ("WORKING", {"omit": ["P3"]}), ("WORKING", {"omit": ["P6"]}), ("WORKING", {"omit": ["P7"]}),
    ("WORKING", {"extra": ["P8"]}), ("WORKING", {"flags": {"P7": True}}),
    ("RELEASE", {"omit": ["P7"]}), ("RELEASE", {"omit": ["P9"]}),
    ("WORKING", {"flags": {"P6": True}}), ("WORKING", {"flags": {"P2": False}}), ("RELEASE", {"flags": {"P6": False}}),
    ("WORKING", {"failed": ["P4"], "passed": True}), ("WORKING", {"passed": False}),
    ("WORKING", {"omit": ["P1", "P2", "P3", "P4", "P5", "P6", "P7"]}),
])
def test_r17_incomplete_or_inconsistent_evaluation_rejected_at_commit(world, klass, kwargs):
    with pytest.raises(PortError) as exc:
        world.store_evaluation("T1", world.t["T1"]["rev"], klass, **kwargs)
    assert_code(exc, "FREEZE_EVALUATION_INCOMPLETE")


def test_r17_non_blocking_p6_failure_still_passes(world):
    world.store_evaluation("T1", world.t["T1"]["rev"], "WORKING", failed=["P6"])   # P6 reported, not blocking


def test_r17_non_blocking_p7_failure_still_passes(world):
    world.store_evaluation("T1", world.t["T1"]["rev"], "WORKING", failed=["P7"])   # P7 reported for WORKING (S2-REL)


def test_r17_check_names_and_duplicates(conn, world):
    t = world.t["T1"]
    fid = uuid.uuid4()
    with pytest.raises(psycopg.errors.CheckViolation), unit_of_work(conn, "peep_wp2", t["tenant"]) as c:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                  "design_revision_id) VALUES (%s,%s,'FREEZE_EVALUATION',true,'RECORD',%s)", (t["tenant"], fid, t["rev"]))
        c.execute("INSERT INTO wp2.freeze_evaluation (tenant_id, id, design_revision_id, freeze_class, passed, actor_id) "
                  "VALUES (%s,%s,%s,'WORKING',true,%s)", (t["tenant"], fid, t["rev"], world.user))
        c.execute("INSERT INTO wp2.freeze_check (tenant_id, design_revision_id, freeze_evaluation_id, precondition, "
                  "passed) VALUES (%s,%s,%s,'P10',true)", (t["tenant"], t["rev"], fid))


@pytest.mark.parametrize("setup", ["none", "failing", "other_class"])
def test_r17_freeze_needs_a_passing_evaluation_of_its_class(world, setup):
    rev = world.t["T1"]["rev"]
    world.write_lockfile("T1", rev)
    world.move("T1", rev, "IN_REVIEW")
    if setup == "failing":
        world.store_evaluation("T1", rev, "WORKING", failed=["P1"])
    elif setup == "other_class":
        world.store_evaluation("T1", rev, "RELEASE")
    with pytest.raises(PortError) as exc:
        world.move("T1", rev, "FROZEN", freeze_class="WORKING", frozen_at="2026-12-05T00:00:00Z",
                   lockfile_hash="a" * 64, content_hash="b" * 64)
    assert_code(exc, "FREEZE_POLICY_UNMET")


# ------------------------------------------------------------------ R-18 audit
def _audit(sql, world, label, action="SUBMIT"):
    t = world.t[label]
    sql("peep_wp2", t["tenant"],
        "INSERT INTO platform.audit_event (tenant_id, actor_id, actor_kind, action, object_kind, object_id, "
        "correlation_id, chain_seq, row_hash) VALUES (%s,%s,'USER',%s,'DESIGN_REVISION',%s,%s,0,'')",
        (t["tenant"], world.user, action, t["rev"], uuid.uuid4()))


def test_r18_audit_chain_links_and_verifies(sql, world, database):
    for a in ("SUBMIT", "RETURN", "SUBMIT"):
        _audit(sql, world, "T1", a)
    _audit(sql, world, "T2")
    t1 = world.t["T1"]["tenant"]
    rows = sql("peep_wp2", t1, "SELECT prev_hash, row_hash FROM platform.audit_event ORDER BY chain_seq", fetch=True)
    assert rows[0][0] is None and all(rows[i][0] == rows[i - 1][1] for i in range(1, len(rows)))
    assert sql("peep_wp2", t1, "SELECT * FROM platform.verify_audit_chain(%s)", (t1,), fetch=True) == [(3, None)]
    # tamper as superuser with triggers disabled, then verification finds the break
    with psycopg.connect(database, autocommit=True) as su:
        su.execute("ALTER TABLE platform.audit_event DISABLE TRIGGER tr_append_only")
        su.execute("UPDATE platform.audit_event SET action='FORGED' WHERE tenant_id=%s AND chain_seq = 1", (t1,))
        su.execute("ALTER TABLE platform.audit_event ENABLE TRIGGER tr_append_only")
    assert sql("peep_wp2", t1, "SELECT * FROM platform.verify_audit_chain(%s)", (t1,), fetch=True) == [(0, 1)]


def test_r18_audit_is_append_only_even_for_owner(sql, world, database):
    _audit(sql, world, "T1")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        sql("peep_wp2", world.t["T1"]["tenant"], "DELETE FROM platform.audit_event")
    with psycopg.connect(database) as su:
        su.execute("SET ROLE peep_owner")
        su.execute("SELECT set_config('peep.tenant_id', %s, false)", (str(world.t["T1"]["tenant"]),))
        with pytest.raises(psycopg.errors.RaiseException, match="RECORD_IMMUTABLE"):
            su.execute("UPDATE platform.audit_event SET action='X'")
    with psycopg.connect(database) as su, pytest.raises(psycopg.errors.RaiseException, match="RECORD_IMMUTABLE"):
        su.execute("TRUNCATE platform.audit_event")


# ------------------------------------------------------------------ R-19 AI role
AI_WRITES = [
    ("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
     "VALUES ('{t}', gen_random_uuid(), 'FREEZE_EVALUATION', true, 'RECORD', '{r}')"),
    "UPDATE wp2.design_revision SET state='IN_REVIEW' WHERE id='{r}'",
    ("INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, declared_change_class, "
     "content, content_hash, published_by) VALUES (gen_random_uuid(),'TENANT','{t}','x.y','1.0.0','RULE','MINOR','{{}}',"
     "repeat('a',64), gen_random_uuid())"),
    ("INSERT INTO platform.audit_event (tenant_id, actor_id, actor_kind, action, object_kind, object_id, correlation_id, "
     "chain_seq, row_hash) VALUES ('{t}', gen_random_uuid(), 'AI', 'X', 'X', gen_random_uuid(), gen_random_uuid(), 0, '')"),
]


@pytest.mark.parametrize("stmt", AI_WRITES)
def test_r19_ai_role_cannot_write(sql, world, stmt):
    t = world.t["T1"]
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        sql("peep_ai", t["tenant"], stmt.format(t=t["tenant"], r=t["rev"]))
