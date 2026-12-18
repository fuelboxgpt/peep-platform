"""WP-05-001-CORE-FIX1: the install command ``python -m peep.identity.install roles`` gives the only account of a
LOCAL_SINGLE_USER install the roles it needs (owner 2026-12-17), recorded as ``INSTALL_ROLES`` (migration 0030).

The command is run as on the PC: ``install.main`` with the install's settings in the environment. The database rule of
0030 is asked directly as the identity module role, so a service that skipped its own check is still refused. Users
and names are FIXTURE values.
"""

import uuid

import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.identity import install, rbac
from peep.shared.errors import PortError

from .conftest import assert_code
from .test_wp05_001_wt1_core import MODE_B, User, as_superuser, revision

pytestmark = pytest.mark.db
ALL = ["AUTHOR", "REVIEWER", "SAFETY_MANAGER", "APPROVER", "ADMINISTRATOR"]
ONE_ACCOUNT = ("the install command changes roles only when the tenant has exactly one user account "
               "(accounts of the tenant plus members)")


@pytest.fixture
def bare(database):
    """A fresh install: one local user (a PERSON), no role holder yet."""
    from .api_support import Stack

    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    s.id = str(s.identity.user_id)
    s.database = database
    with psycopg.connect(s.dsn) as c:
        rbac.record_account_kind(c, s.tenant, s.identity.user_id, "PERSON")
    return s


def env_of(monkeypatch, s, auth_mode="LOCAL_SINGLE_USER"):
    """The install's ``.env`` as the ``app`` container sees it (FIXTURE values of the stack)."""
    i = s.identity
    for k, v in {"PEEP_AUTH_MODE": auth_mode, "PEEP_LOCAL_USER": i.windows_user, "PEEP_LOCAL_USER_ID": str(i.user_id),
                 "PEEP_TENANT_ID": str(i.tenant_id), "PEEP_ORGANISATION_ID": str(i.organisation_id),
                 "PEEP_DATABASE_DSN": s.dsn}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("PEEP_INSTALL_KEY_HASH_FILE", raising=False)


def changes(s, user):
    with psycopg.connect(s.dsn) as conn, unit_of_work(conn, "peep_identity", s.tenant) as c:
        return c.execute("SELECT basis, changed_by, old_roles, new_roles FROM platform.role_change WHERE user_id = %s "
                         "ORDER BY changed_at, txid", (user,)).fetchall()


def audits(s, user):
    with psycopg.connect(s.dsn) as conn, unit_of_work(conn, "peep_identity", s.tenant) as c:
        return c.execute("SELECT actor_id, actor_kind, action, object_kind FROM platform.audit_event "
                         "WHERE object_id = %s ORDER BY chain_seq", (user,)).fetchall()


# ------------------------------------------------------------------ the command (K1, K3, K4, K5)
def test_the_roles_command_replaces_the_role_set_of_the_only_account_and_records_it(bare, monkeypatch, capsys):
    """Allowed case: after ``administrator`` the one account gets every role; the change is an INSTALL_ROLES record
    without a changer and an audit event; the API rule A-03 is unchanged (own roles are still refused there)."""
    env_of(monkeypatch, bare)
    assert install.main(["administrator"]) == 0
    assert install.main(["roles", "--roles", "AUTHOR,REVIEWER,APPROVER,SAFETY_MANAGER,ADMINISTRATOR"]) == 0
    assert capsys.readouterr().out.splitlines()[-1].endswith(": " + ", ".join(ALL))
    u = bare.identity.user_id
    assert changes(bare, u) == [("INSTALL", None, [], ["ADMINISTRATOR"]), ("INSTALL_ROLES", None, ["ADMINISTRATOR"], ALL)]
    # one audit event per command: `administrator` writes its own since PH-05-STAGE-R1-FIX1 (stage review R1 FND-012)
    assert audits(bare, u) == [(u, "USER", "SET_MEMBERSHIP_ROLES", "MEMBERSHIP")] * 2
    members = bare.call("GET", "/memberships", 200)["items"]
    assert [(m["user_id"], m["roles"]) for m in members] == [(bare.id, ALL)]
    own = bare.call("PUT", f"/memberships/{bare.id}/roles", 403, json={"roles": ["ADMINISTRATOR"]})
    assert own["details"] == {"rule": "a member never changes their own roles (A-03)"}
    # a second run replaces the set again (fewer roles); --user-id names the same account explicitly
    assert install.main(["roles", "--user-id", bare.id, "--roles", "AUTHOR,APPROVER"]) == 0
    assert changes(bare, u)[-1] == ("INSTALL_ROLES", None, ALL, ["AUTHOR", "APPROVER"])


def test_after_the_roles_command_the_only_account_sets_an_unknown_revision_profile_but_mode_b_stays_closed(
        bare, monkeypatch):
    """The case found in hands-on testing (P8 seam): an UNKNOWN revision profile needs APPROVER, which the one account
    could not get. After ``administrator`` it is still refused; after ``roles`` it is set through the API. A-22 is
    unchanged: Mode B still needs two people, so the one account cannot switch a variant to Mode B."""
    env_of(monkeypatch, bare)
    assert install.main(["administrator"]) == 0
    rev = revision(bare)
    as_superuser(bare.database, "UPDATE wp2.design_revision SET compliance_profile = NULL, asil_level = NULL "
                 "WHERE id = %s", (rev,))                                        # FIXTURE: a revision from before 0029
    body = {"compliance_profile": "GENERAL_PE", "rationale": "FIXTURE: set by the only user"}
    path = f"/revisions/{rev}/compliance-profile"
    assert bare.call("PUT", path, 403, json=body)["code"] == "APPROVAL_POLICY_VIOLATION"
    assert install.main(["roles", "--roles", ",".join(ALL)]) == 0
    out = bare.call("PUT", path, 200, json=body)
    assert (out["compliance_profile"], out["basis"], out["set_by"]) == ("GENERAL_PE", "SET_EXPLICITLY", bare.id)
    refused = bare.call("PUT", f"/variants/{bare.variant}/compliance-profile", 409,
                        json={"compliance_profile": MODE_B, "asil_level": "QM"})
    assert refused["code"] == "MODE_B_NEEDS_TWO_MEMBERS"


def test_the_roles_command_creates_the_membership_when_there_is_none(bare, monkeypatch):
    env_of(monkeypatch, bare)
    assert install.main(["roles", "--roles", "ADMINISTRATOR,AUTHOR"]) == 0
    assert changes(bare, bare.identity.user_id) == [("INSTALL_ROLES", None, [], ["AUTHOR", "ADMINISTRATOR"])]


def test_the_roles_command_is_refused_when_the_tenant_has_two_accounts(bare, monkeypatch, capsys):
    """K1: a second account of the tenant (here a second local account, as on a shared install) stops the command;
    the service says why (its own rule, not only the database's), the exit code is nonzero, nothing is written."""
    env_of(monkeypatch, bare)
    assert install.main(["administrator"]) == 0
    User(bare, "second")
    before = changes(bare, bare.identity.user_id)
    capsys.readouterr()
    assert install.main(["roles", "--roles", ",".join(ALL)]) == 1
    err = capsys.readouterr().err
    assert "ROLE_CHANGE_REFUSED" in err and "exactly one user account" in err and "has 2" in err
    assert changes(bare, bare.identity.user_id) == before
    with psycopg.connect(bare.dsn) as c, pytest.raises(PortError) as e:
        rbac.install_roles(c, bare.tenant, bare.identity.user_id, ALL)
    assert e.value.details == {"rule": ONE_ACCOUNT, "accounts": 2}


def test_the_roles_command_is_refused_for_an_unknown_user_and_for_the_other_of_two_accounts(bare, monkeypatch, capsys):
    """An unknown user id is RESOURCE_NOT_FOUND; naming the second account with --user-id is refused like the first."""
    other = User(bare, "other")
    env_of(monkeypatch, bare)
    with psycopg.connect(bare.dsn) as c, pytest.raises(PortError) as e:
        rbac.install_roles(c, bare.tenant, uuid.uuid4(), ALL)
    assert_code(e, "RESOURCE_NOT_FOUND")
    assert install.main(["roles", "--user-id", other.id, "--roles", "ADMINISTRATOR"]) == 1
    assert "exactly one user account" in capsys.readouterr().err


def test_the_roles_command_is_refused_under_another_auth_mode(bare, monkeypatch, capsys):
    """K3: PEEP_AUTH_MODE is checked by the command before anything else."""
    env_of(monkeypatch, bare, auth_mode="OIDC")
    assert install.main(["roles", "--roles", ",".join(ALL)]) == 1
    assert "LOCAL_SINGLE_USER" in capsys.readouterr().err
    assert changes(bare, bare.identity.user_id) == []


def test_the_roles_command_is_refused_for_an_account_not_signing_in_locally(sql, world, conn):
    """K3: the account's own auth_mode must be LOCAL_SINGLE_USER (an OIDC account is the only account of T1 here)."""
    tenant = world.t["T1"]["tenant"]
    uid = uuid.uuid4()
    sql("peep_identity", tenant, "INSERT INTO platform.user_account (user_id, display_name, auth_mode, oidc_issuer, "
        "oidc_subject, account_kind, home_tenant_id) VALUES (%s,'fixture-oidc','OIDC','https://idp.invalid','s1',"
        "'PERSON',%s)", (uid, tenant))
    with pytest.raises(PortError) as e:
        rbac.install_roles(conn, tenant, uid, ALL)
    assert_code(e, "ROLE_CHANGE_REFUSED")
    assert e.value.details == {"rule": "the install command changes roles only of an account signing in "
                                       "LOCAL_SINGLE_USER (the account signs in OIDC)"}


@pytest.mark.parametrize("roles, code", [
    ("AUTHOR,OWNER", "REQ_SCHEMA_INVALID"),                 # unknown role
    ("AUTHOR,AUTHOR,ADMINISTRATOR", "REQ_SCHEMA_INVALID"),  # repeated role
    ("author,ADMINISTRATOR", "REQ_SCHEMA_INVALID"),         # role names are exact
    ("AUTHOR,REVIEWER", "ROLE_CHANGE_REFUSED"),             # no APPROVER or ADMINISTRATOR left
    ("", "ROLE_CHANGE_REFUSED"),                            # no roles at all
])
def test_the_roles_command_refuses_bad_role_sets(bare, monkeypatch, capsys, roles, code):
    """K4."""
    env_of(monkeypatch, bare)
    assert install.main(["administrator"]) == 0
    capsys.readouterr()
    assert install.main(["roles", "--roles", roles]) == 1
    assert code in capsys.readouterr().err
    assert changes(bare, bare.identity.user_id) == [("INSTALL", None, [], ["ADMINISTRATOR"])]


def test_the_service_refuses_a_role_set_without_an_administering_role(bare):
    with psycopg.connect(bare.dsn) as c, pytest.raises(PortError) as e:
        rbac.install_roles(c, bare.tenant, bare.identity.user_id, ["AUTHOR"])
    assert e.value.details == {"rule": "the change would leave the tenant with no member holding APPROVER or "
                                       "ADMINISTRATOR"}




# ------------------------------------------------------------------ the database rule of 0030 (K2)
def install_roles_row(sql, tenant, uid, roles, by=None):
    """The INSTALL_ROLES record and the membership in one statement (one transaction, deferred check)."""
    sql("peep_identity", tenant,
        "WITH rc AS (INSERT INTO platform.role_change (tenant_id, id, user_id, changed_by, basis, old_roles, new_roles, "
        "txid) VALUES (%s,%s,%s,%s,'INSTALL_ROLES','{}',%s,0) RETURNING 1) "
        "INSERT INTO platform.membership (tenant_id, user_id, roles) SELECT %s,%s,%s FROM rc "
        "ON CONFLICT (tenant_id, user_id) DO UPDATE SET roles = EXCLUDED.roles",
        (tenant, uuid.uuid4(), uid, by, roles, tenant, uid, roles))


def account(sql, tenant, home, name, mode="LOCAL_SINGLE_USER"):
    """A FIXTURE user account (PERSON) whose home tenant is ``home`` (None: not recorded, as before 0029)."""
    uid = uuid.uuid4()
    oidc = ("https://idp.invalid", name) if mode == "OIDC" else (None, None)
    sql("peep_identity", tenant, "INSERT INTO platform.user_account (user_id, display_name, auth_mode, oidc_issuer, "
        "oidc_subject, account_kind, home_tenant_id) VALUES (%s,%s,%s,%s,%s,'PERSON',%s)", (uid, name, mode, *oidc, home))
    return uid


def refused(sql, tenant, uid, roles):
    with pytest.raises(PortError) as e:
        install_roles_row(sql, tenant, uid, roles)
    assert_code(e, "ROLE_CHANGE_REFUSED")
    return e.value.message


def test_the_database_refuses_install_roles_unless_the_tenant_has_exactly_one_local_account(sql, world):
    """K2: the trigger applies the single-account and local-account rules itself; the record names no changer; the
    last APPROVER or ADMINISTRATOR stays."""
    t1, t2 = world.t["T1"]["tenant"], world.t["T2"]["tenant"]
    only = account(sql, t1, t1, "fixture-only")
    with pytest.raises(psycopg.errors.CheckViolation):                                     # INSTALL_ROLES: no changer
        install_roles_row(sql, t1, only, ALL, by=only)
    install_roles_row(sql, t1, only, ["AUTHOR", "ADMINISTRATOR"])                          # the one local account
    install_roles_row(sql, t1, only, ALL)                                                  # again: replaces the set
    assert "APPROVER or ADMINISTRATOR" in refused(sql, t1, only, ["AUTHOR"])               # the last holder stays
    oidc = account(sql, t2, t2, "fixture-oidc", mode="OIDC")                               # T2's one account, OIDC
    assert "LOCAL_SINGLE_USER" in refused(sql, t2, oidc, ALL)
    stray = account(sql, t1, None, "fixture-stray")                                        # no home tenant, no member
    assert "exactly one user account" in refused(sql, t1, stray, ALL)
    second = account(sql, t1, t1, "fixture-second")                                        # T1 now has two accounts
    assert "exactly one user account" in refused(sql, t1, only, ALL)
    assert "exactly one user account" in refused(sql, t1, second, ALL)
    rows = sql("peep_identity", t1, "SELECT basis, changed_by, old_roles, new_roles FROM platform.role_change "
               "WHERE user_id = %s ORDER BY changed_at, txid", (only,), fetch=True)
    assert rows == [("INSTALL_ROLES", None, [], ["AUTHOR", "ADMINISTRATOR"]),
                    ("INSTALL_ROLES", None, ["AUTHOR", "ADMINISTRATOR"], ALL)]


def test_the_database_counts_members_without_a_home_tenant_as_accounts(conn, sql, world):
    """'Exactly one account' = accounts whose home tenant is this tenant plus any other members (owner 2026-12-17). A
    member whose home tenant is not recorded exists only from before 0029 (FIXTURE: written around the triggers)."""
    t1 = world.t["T1"]["tenant"]
    only = account(sql, t1, t1, "fixture-only")
    install_roles_row(sql, t1, only, ["ADMINISTRATOR"])
    legacy = account(sql, t1, None, "fixture-legacy")
    with conn.transaction():
        conn.execute("SET LOCAL session_replication_role = replica")
        conn.execute("INSERT INTO platform.membership (tenant_id, user_id, roles) VALUES (%s,%s,'{}')", (t1, legacy))
    assert "exactly one user account" in refused(sql, t1, only, ALL)
    with pytest.raises(PortError) as e:                                                    # the service counts it too
        rbac.install_roles(conn, t1, only, ALL)
    assert e.value.details == {"rule": ONE_ACCOUNT, "accounts": 2}


def test_an_install_upgraded_from_0029_keeps_its_role_records_and_rules(monkeypatch):
    """P5: a database at 0029 with an INSTALL and a MEMBER record is upgraded to 0030; the records read unchanged, the
    0029 rules still refuse (a second INSTALL grant, own roles), and the one-account rule now refuses INSTALL_ROLES in
    this two-account tenant."""
    from alembic import command
    from alembic.config import Config

    from .conftest import DSN, ROOT, _with_db, cluster_role_lock, sqlalchemy_url

    name = f"peep_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(DSN, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
    dsn = _with_db(DSN, name)
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    monkeypatch.setenv("PEEP_DATABASE_URL", sqlalchemy_url(dsn))
    try:
        with cluster_role_lock(DSN):
            command.upgrade(cfg, "0029")
        tenant, a, b = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        with psycopg.connect(dsn) as conn:
            with unit_of_work(conn, "peep_identity", tenant) as c:
                c.execute("INSERT INTO platform.tenant (tenant_id, name) VALUES (%s, 'fixture-old')", (tenant,))
                for uid in (a, b):
                    c.execute("INSERT INTO platform.user_account (user_id, display_name, auth_mode, account_kind, "
                              "home_tenant_id) VALUES (%s,%s,'LOCAL_SINGLE_USER','PERSON',%s)", (uid, f"fixture-{uid}", tenant))
            rbac.install_administrator(conn, tenant, a)
            with unit_of_work(conn, "peep_identity", tenant) as c:
                rbac._record(c, tenant, b, a, "MEMBER", ("AUTHOR",))
        with cluster_role_lock(DSN):
            command.upgrade(cfg, "head")
        with psycopg.connect(dsn) as conn:
            with unit_of_work(conn, "peep_identity", tenant) as c:
                rows = c.execute("SELECT user_id, basis, changed_by, old_roles, new_roles FROM platform.role_change "
                                 "ORDER BY changed_at, txid").fetchall()
            assert rows == [(a, "INSTALL", None, [], ["ADMINISTRATOR"]), (b, "MEMBER", a, [], ["AUTHOR"])]
            for uid, by, basis in ((b, None, "INSTALL"), (a, a, "MEMBER"), (a, None, "INSTALL_ROLES")):
                with pytest.raises(PortError) as e, unit_of_work(conn, "peep_identity", tenant) as c:
                    rbac._record(c, tenant, uid, by, basis, ("ADMINISTRATOR", "APPROVER"))
                assert_code(e, "ROLE_CHANGE_REFUSED")
    finally:
        with psycopg.connect(DSN, autocommit=True) as admin:
            admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
