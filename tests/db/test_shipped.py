"""PKG-01: the install step publishes the packages shipped with PEEP; a rerun changes nothing; a package that cannot be
loaded is reported, its dependants are not published, the others are, and the health check and ``GET /api/v1/packages``
say that the shipped set is incomplete (owner decision "Start, but show a warning"). FIXTURE data only."""

import json
import shutil

import psycopg

from peep.db import deploy
from peep.db.session import unit_of_work
from peep.knowledge import shipped
from peep.knowledge.loader import publish_package
from peep.knowledge.shipped import SHIPPED_DIR, is_fixture, publish_shipped, read_directory

from .api_support import APP_PASSWORD, PACKAGES, Stack
from .conftest import DSN, MIGRATION_LOCK, cluster_role_lock

SHIPPED = sorted(PACKAGES)
CONTENT = {f"{p['package']}@{p['version']}": p for _, p in read_directory(SHIPPED_DIR)[0]}


def _own(items: list[dict]) -> list[dict]:
    """The tenant's own packages; the session database may also hold SYSTEM packages published by other tests."""
    return [x for x in items if x["scope"] == "TENANT"]


def _publish(s: Stack, directory=SHIPPED_DIR):
    with psycopg.connect(s.dsn) as c:
        return publish_shipped(c, tenant_id=s.tenant, publisher=s.identity.user_id, directory=directory)


def _published(s: Stack) -> set[str]:
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        return {f"{a}@{b}" for a, b in u.execute("SELECT package_id, version FROM wp2.package_version "
                                                 "WHERE tenant_id = %s", (s.tenant,)).fetchall()}


def _dependants(ref: str) -> set[str]:
    """Every shipped package that requires ``ref``, directly or through another package."""
    out: set[str] = set()
    changed = True
    while changed:
        changed = False
        for r, p in CONTENT.items():
            reqs = {f"{q['package_id']}@{q['version']}" for q in p.get("requires") or []}
            if r not in out and reqs & ({ref} | out):
                out.add(r)
                changed = True
    return out


def _copy_shipped(tmp_path):
    for f in SHIPPED_DIR.glob("*@*.json"):
        shutil.copy(f, tmp_path / f.name)
    return tmp_path


def test_fresh_install_publishes_every_shipped_package_in_dependency_order(database):
    s = Stack(database, "pkg-fresh", publish=False)
    run = _publish(s)
    assert run.complete and run.problems == []
    refs = [f"{r.package}@{r.version}" for r in run.results]
    assert sorted(refs) == SHIPPED and {r.action for r in run.results} == {"PUBLISHED"}
    for ref in refs:                                          # every package comes after the packages it requires
        for req in CONTENT[ref].get("requires") or []:
            assert refs.index(f"{req['package_id']}@{req['version']}") < refs.index(ref)
    assert _published(s) == set(SHIPPED)
    health = s.call("GET", "/health", 200)
    assert health["status"] == "ok" and health["packages_complete"] is True


def test_rerun_publishes_nothing(database):
    s = Stack(database, "pkg-rerun", publish=False)
    _publish(s)
    again = _publish(s)
    assert again.complete and {r.action for r in again.results} == {"ALREADY_PUBLISHED"}
    assert len(again.results) == len(SHIPPED) and _published(s) == set(SHIPPED)


def test_packages_published_by_the_old_test_setup_count_as_already_published(database):
    s = Stack(database, "pkg-pre")                            # api_support publishes the same files itself
    run = _publish(s)
    assert run.complete and {r.action for r in run.results} == {"ALREADY_PUBLISHED"}


def test_changed_content_is_refused_its_dependants_are_not_published_and_the_rest_are(database):
    s = Stack(database, "pkg-changed", publish=False)
    edited = dict(CONTENT["vocab.porttypes@1.1.0"], label=CONTENT["vocab.porttypes@1.1.0"]["label"] + " (edited)")
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:   # same version, other content
        publish_package(u, edited, publisher=s.identity.user_id, tenant_id=s.tenant)
    dependants = _dependants("vocab.porttypes@1.1.0")
    assert dependants                                         # the test proves something only if some depend on it
    run = _publish(s)
    codes = {p.package: p.code for p in run.problems}
    assert codes.pop("vocab.porttypes@1.1.0") == "PACKAGE_IMMUTABLE"
    assert codes == {d: "DEPENDENCY_NOT_LOADED" for d in dependants}
    independent = set(SHIPPED) - dependants - {"vocab.porttypes@1.1.0"}
    assert {f"{r.package}@{r.version}" for r in run.results} == independent
    assert _published(s) == independent | {"vocab.porttypes@1.1.0"}   # nothing published against the edited copy
    health = s.call("GET", "/health", 200)                     # the stack stays up (owner: start, but warn)
    assert health["status"] == "ok" and health["packages_complete"] is False
    page = s.call("GET", "/packages?limit=200", 200)
    assert page["shipped_complete"] is False
    status = {p["package"]: p["code"] for p in page["shipped_problems"]}
    assert status == {"vocab.porttypes@1.1.0": "PACKAGE_IMMUTABLE", **{d: "NOT_LOADED" for d in dependants}}


def test_a_requirement_outside_the_directory_is_reported_by_name(database, tmp_path):
    s = Stack(database, "pkg-missing", publish=False)
    shutil.copy(SHIPPED_DIR / "topo.cells@1.4.0.json", tmp_path)
    run = _publish(s, tmp_path)
    assert run.results == [] and len(run.problems) == 1
    p = run.problems[0]
    assert p.package == "topo.cells@1.4.0" and p.code == "PACKAGE_SCHEMA_INVALID"
    assert "vocab.porttypes" in p.message                    # the semantic problem itself, not only a count
    assert _published(s) == set()


def test_prepare_publishes_the_shipped_packages(database, monkeypatch):
    monkeypatch.setenv("PEEP_DATABASE_URL", "")              # deploy.migrate sets it; restored after the test
    s = Stack(database, "pkg-prepare", publish=False)
    locked = []                                              # DR-087: the login change runs under the cluster-role lock
    real = deploy.enable_app_login

    def spy(admin_dsn, password):
        with psycopg.connect(DSN) as c:
            locked.append(c.execute(
                "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND granted "
                "AND ((classid::bigint << 32) | objid::bigint) = %s", (MIGRATION_LOCK,)).fetchone()[0])
        real(admin_dsn, password)
    monkeypatch.setattr(deploy, "enable_app_login", spy)
    with cluster_role_lock():                                 # prepare sets the peep_app login (DR-087)
        deploy.prepare(database, APP_PASSWORD, s.identity, s.dsn)  # migrations are already at head: a no-op upgrade
    assert _published(s) == set(SHIPPED)
    with cluster_role_lock():                                 # prepare sets the peep_app login (DR-087)
        deploy.prepare(database, APP_PASSWORD, s.identity, s.dsn)  # a restart of the container changes nothing
    assert _published(s) == set(SHIPPED)
    assert locked == [1, 1]


def test_start_up_with_a_damaged_file_and_a_changed_package_reports_both_and_flags_incomplete(database, tmp_path,
                                                                                               capsys):
    s = Stack(database, "pkg-startup", publish=False)
    d = _copy_shipped(tmp_path)
    (d / "broken.pkg@1.0.0.json").write_text("{not json", encoding="utf-8")       # a damaged file
    changed = json.loads((d / "topo.cells@1.4.0.json").read_text(encoding="utf-8"))
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:   # an old copy with other content
        publish_package(u, CONTENT["vocab.porttypes@1.1.0"], publisher=s.identity.user_id, tenant_id=s.tenant)
        publish_package(u, dict(changed, label=changed["label"] + " (old)"), publisher=s.identity.user_id,
                        tenant_id=s.tenant)
    dependants = _dependants("topo.cells@1.4.0")
    assert dependants
    with psycopg.connect(s.dsn) as c:
        assert deploy.load_shipped(c, s.identity, tmp_path) is False
    out = capsys.readouterr()
    assert "broken.pkg@1.0.0 — FILE_UNREADABLE" in out.err             # named from its file name
    assert "topo.cells@1.4.0 — PACKAGE_IMMUTABLE" in out.err and "INCOMPLETE" in out.err
    for ref in dependants:
        assert f"{ref} — DEPENDENCY_NOT_LOADED" in out.err
    loaded = set(SHIPPED) - dependants - {"topo.cells@1.4.0"}
    for ref in loaded:
        assert ref in out.out                                 # every package that did load is logged as it is decided
    assert _published(s) == loaded | {"topo.cells@1.4.0"}     # dependants not published against the old copy


def test_a_non_canonical_changed_file_is_reported_by_the_list_and_health(database, tmp_path, monkeypatch):
    s = Stack(database, "pkg-noncanon", publish=False)
    _publish(s)
    d = _copy_shipped(tmp_path)
    f = d / "params.core@1.0.0.json"
    f.write_text(f.read_text(encoding="utf-8").rstrip()[:-1] + ', "x": 9007199254740993}', encoding="utf-8")
    monkeypatch.setattr(shipped, "SHIPPED_DIR", tmp_path)    # what the API compares against
    page = s.call("GET", "/packages?limit=200", 200)
    assert page["shipped_complete"] is False
    assert [(p["package"], p["code"]) for p in page["shipped_problems"]] == [("params.core@1.0.0", "FILE_UNREADABLE")]
    assert s.call("GET", "/health", 200)["packages_complete"] is False


def test_an_unexpected_error_is_reported_rolled_back_and_dependants_are_not_published(database, monkeypatch, capsys):
    s = Stack(database, "pkg-loaderr", publish=False)
    real = shipped.publish_package

    def boom(u, pkg, **kw):
        if pkg["package"] == "vocab.porttypes":
            real(u, pkg, **kw)                                # write first, then fail: the rollback must undo it
            raise RuntimeError("disk full (FIXTURE)")
        return real(u, pkg, **kw)

    monkeypatch.setattr(shipped, "publish_package", boom)
    with psycopg.connect(s.dsn) as c:
        assert deploy.load_shipped(c, s.identity) is False
    err = capsys.readouterr().err
    assert "vocab.porttypes@1.1.0 — LOAD_ERROR: RuntimeError: disk full (FIXTURE)" in err
    assert _published(s) == set(SHIPPED) - _dependants("vocab.porttypes@1.1.0") - {"vocab.porttypes@1.1.0"}


def test_a_dependency_cycle_at_start_up_is_reported(database, tmp_path, capsys):
    s = Stack(database, "pkg-cycle", publish=False)
    for a, b in (("a.x", "b.y"), ("b.y", "a.x")):
        (tmp_path / f"{a}@1.0.0.json").write_text(json.dumps(
            {"package": a, "version": "1.0.0", "requires": [{"package_id": b, "version": "1.0.0"}]}), encoding="utf-8")
    with psycopg.connect(s.dsn) as c:
        assert deploy.load_shipped(c, s.identity, tmp_path) is False
    assert "DEPENDENCY_ORDER" in capsys.readouterr().err and _published(s) == set()


def test_an_error_outside_the_package_loop_is_reported_and_start_up_continues(database, monkeypatch, capsys):
    s = Stack(database, "pkg-outer", publish=False)

    def gone(*a, **kw):
        raise psycopg.OperationalError("server closed the connection (FIXTURE)")

    monkeypatch.setattr(deploy, "publish_shipped", gone)
    with psycopg.connect(s.dsn) as c:
        assert deploy.load_shipped(c, s.identity) is False
    assert "NOT LOADED — OperationalError" in capsys.readouterr().err


def test_an_already_published_dependant_of_a_refused_package_is_not_reported_as_missing(database, tmp_path):
    s = Stack(database, "pkg-depok", publish=False)
    _publish(s)
    d = _copy_shipped(tmp_path)                               # vocab.porttypes changed only in this copy
    (d / "vocab.porttypes@1.1.0.json").write_text(json.dumps(dict(CONTENT["vocab.porttypes@1.1.0"], label="(edited)")),
                                                  encoding="utf-8")
    run = _publish(s, d)
    assert [(p.package, p.code) for p in run.problems] == [("vocab.porttypes@1.1.0", "PACKAGE_IMMUTABLE")]
    assert {f"{r.package}@{r.version}" for r in run.results} == set(SHIPPED) - {"vocab.porttypes@1.1.0"}
    assert {r.action for r in run.results} == {"ALREADY_PUBLISHED"}


def test_api_lists_the_packages_with_their_fixture_flag(database):
    s = Stack(database, "pkg-api", publish=False)
    empty = s.call("GET", "/packages?limit=200", 200)
    assert _own(empty["items"]) == [] and empty["shipped_complete"] is False
    assert {p["code"] for p in empty["shipped_problems"]} == {"NOT_LOADED"}
    _publish(s)
    body = s.call("GET", "/packages?limit=200", 200)
    assert body["shipped_complete"] is True and body["shipped_problems"] == []
    own = _own(body["items"])
    assert [f"{x['package_id']}@{x['version']}" for x in own] == SHIPPED
    for x in own:
        content = CONTENT[f"{x['package_id']}@{x['version']}"]
        assert x["label"] == content["label"] and x["fixture"] is is_fixture(content["label"])
        assert x["scope"] == "TENANT" and len(x["content_hash"]) == 64
    assert all(x["fixture"] for x in own)                     # every S1 package says FIXTURE in its label
    paged, cursor = [], None                                   # pages of 2 give the same list in the same order
    while True:
        page = s.call("GET", "/packages?limit=2" + (f"&cursor={cursor}" if cursor else ""), 200)
        paged += page["items"]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert [x["package_version_id"] for x in paged] == [x["package_version_id"] for x in body["items"]]


def test_another_tenant_does_not_see_the_packages(database):
    a = Stack(database, "pkg-a", publish=False)
    _publish(a)
    b = Stack(database, "pkg-b", publish=False)
    assert _own(b.call("GET", "/packages?limit=200", 200)["items"]) == []



def _old_vocab_and_bad_copy(s: Stack, d, kind: str) -> None:
    """An older copy of vocab.porttypes@1.1.0 is published; the shipped copy is duplicated or not canonical."""
    old = dict(CONTENT["vocab.porttypes@1.1.0"], label="(older copy)")
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        publish_package(u, old, publisher=s.identity.user_id, tenant_id=s.tenant)
    f = d / "vocab.porttypes@1.1.0.json"
    if kind == "duplicate":
        shutil.copy(f, d / "vocab.porttypes@1.1.0-copy@x.json")
    else:
        f.write_text(f.read_text(encoding="utf-8").rstrip()[:-1] + ', "x": 9007199254740993}', encoding="utf-8")


def test_dependants_of_a_rejected_file_are_not_published_against_an_older_copy(database, tmp_path):
    for kind, code in (("duplicate", "DUPLICATE_VERSION"), ("noncanonical", "FILE_UNREADABLE")):
        s = Stack(database, f"pkg-rej-{kind}", publish=False)
        d = tmp_path / kind
        d.mkdir()
        _copy_shipped(d)
        _old_vocab_and_bad_copy(s, d, kind)
        run = _publish(s, d)
        dependants = _dependants("vocab.porttypes@1.1.0")
        codes = {p.package: p.code for p in run.problems}
        assert codes.pop("vocab.porttypes@1.1.0") == code
        assert codes == {x: "DEPENDENCY_NOT_LOADED" for x in dependants}, kind
        assert _published(s) == set(SHIPPED) - dependants, kind     # the older vocab copy and the independents only


def test_dependants_of_an_unreadable_file_are_not_published_against_an_older_copy(database, tmp_path):
    damage = {"notjson": "{not json", "nopackage": json.dumps({"version": "1.1.0"}), "notobject": "[1]",
              "badversion": json.dumps({"package": "vocab.porttypes", "version": 11})}
    dependants = _dependants("vocab.porttypes@1.1.0")
    for kind, text in damage.items():
        s = Stack(database, f"pkg-unread-{kind}", publish=False)
        with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
            publish_package(u, dict(CONTENT["vocab.porttypes@1.1.0"], label="(older copy)"),
                            publisher=s.identity.user_id, tenant_id=s.tenant)
        d = tmp_path / kind
        d.mkdir()
        _copy_shipped(d)
        (d / "vocab.porttypes@1.1.0.json").write_text(text, encoding="utf-8")
        run = _publish(s, d)
        codes = {p.package: p.code for p in run.problems}
        assert codes.pop("vocab.porttypes@1.1.0") == "FILE_UNREADABLE", kind      # named from the file name
        assert codes == {x: "DEPENDENCY_NOT_LOADED" for x in dependants}, kind
        assert _published(s) == set(SHIPPED) - dependants, kind


def test_a_damaged_file_with_an_unreadable_name_withholds_packages_with_unresolved_requirements(database, tmp_path):
    s = Stack(database, "pkg-unread-name", publish=False)
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        publish_package(u, dict(CONTENT["vocab.porttypes@1.1.0"], label="(older copy)"),
                        publisher=s.identity.user_id, tenant_id=s.tenant)
    _copy_shipped(tmp_path)
    (tmp_path / "vocab.porttypes@1.1.0.json").unlink()
    (tmp_path / "Vocab Copy@latest.json").write_text("{not json", encoding="utf-8")   # name gives no id@version
    run = _publish(s, tmp_path)
    dependants = _dependants("vocab.porttypes@1.1.0")
    assert {p.package: p.code for p in run.problems} == {None: "FILE_UNREADABLE",
                                                         **{x: "DEPENDENCY_NOT_LOADED" for x in dependants}}
    assert _published(s) == set(SHIPPED) - dependants
