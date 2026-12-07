"""PKG-01: the install step publishes the packages shipped with PEEP, a rerun changes nothing, a changed package with an
unchanged version is refused, and ``GET /api/v1/packages`` shows each package with its FIXTURE flag. FIXTURE data only."""

import json
import shutil

import psycopg
import pytest

from peep.db import deploy
from peep.knowledge import shipped
from peep.knowledge.shipped import SHIPPED_DIR, is_fixture, publish_shipped
from peep.shared.errors import PortError
from tests.db.api_support import APP_PASSWORD, PACKAGES, Stack

SHIPPED = sorted(PACKAGES)


def _own(items: list[dict]) -> list[dict]:
    """The tenant's own packages; the session database may also hold SYSTEM packages published by other tests."""
    return [x for x in items if x["scope"] == "TENANT"]


def _publish(s: Stack, directory=SHIPPED_DIR):
    with psycopg.connect(s.dsn) as c:
        return publish_shipped(c, tenant_id=s.tenant, publisher=s.identity.user_id, directory=directory)


def _count(s: Stack) -> int:
    with psycopg.connect(s.dsn) as c:
        from peep.db.session import unit_of_work
        with unit_of_work(c, "peep_wp2", s.tenant) as u:
            return u.execute("SELECT count(*) FROM wp2.package_version WHERE tenant_id = %s", (s.tenant,)).fetchone()[0]


def test_fresh_install_publishes_every_shipped_package_in_dependency_order(database):
    s = Stack(database, "pkg-fresh", publish=False)
    results = _publish(s)
    refs = [f"{r.package}@{r.version}" for r in results]
    assert sorted(refs) == SHIPPED and {r.action for r in results} == {"PUBLISHED"}
    for pkg in results:                                       # every package comes after the packages it requires
        content = json.loads((SHIPPED_DIR / f"{pkg.package}@{pkg.version}.json").read_text(encoding="utf-8"))
        for req in content.get("requires") or []:
            assert refs.index(f"{req['package_id']}@{req['version']}") < refs.index(f"{pkg.package}@{pkg.version}")
    assert _count(s) == len(SHIPPED)


def test_rerun_publishes_nothing(database):
    s = Stack(database, "pkg-rerun", publish=False)
    _publish(s)
    again = _publish(s)
    assert {r.action for r in again} == {"ALREADY_PUBLISHED"} and len(again) == len(SHIPPED)
    assert _count(s) == len(SHIPPED)


def test_packages_published_by_the_old_test_setup_count_as_already_published(database):
    s = Stack(database, "pkg-pre")                            # api_support publishes the same files itself
    assert {r.action for r in _publish(s)} == {"ALREADY_PUBLISHED"}


def test_changed_content_with_the_same_version_is_refused(database, tmp_path):
    s = Stack(database, "pkg-changed", publish=False)
    _publish(s)
    for f in SHIPPED_DIR.glob("*@*.json"):
        shutil.copy(f, tmp_path / f.name)
    changed = tmp_path / "params.core@1.0.0.json"
    content = json.loads(changed.read_text(encoding="utf-8"))
    content["label"] += " (edited)"
    changed.write_text(json.dumps(content), encoding="utf-8")
    with pytest.raises(PortError) as e:
        _publish(s, tmp_path)
    assert e.value.code == "PACKAGE_IMMUTABLE" and "params.core@1.0.0" in str(e.value)
    assert _count(s) == len(SHIPPED)


def test_prepare_publishes_the_shipped_packages(database, monkeypatch):
    monkeypatch.setenv("PEEP_DATABASE_URL", "")              # deploy.migrate sets it; restored after the test
    s = Stack(database, "pkg-prepare", publish=False)
    deploy.prepare(database, APP_PASSWORD, s.identity, s.dsn)  # migrations are already at head: a no-op upgrade
    assert _count(s) == len(SHIPPED)
    deploy.prepare(database, APP_PASSWORD, s.identity, s.dsn)  # a restart of the container changes nothing
    assert _count(s) == len(SHIPPED)


def test_api_lists_the_packages_with_their_fixture_flag(database):
    s = Stack(database, "pkg-api", publish=False)
    assert _own(s.call("GET", "/packages?limit=200", 200)["items"]) == []
    _publish(s)
    body = s.call("GET", "/packages?limit=200", 200)
    own = _own(body["items"])
    assert [f"{x['package_id']}@{x['version']}" for x in own] == SHIPPED
    for x in own:
        content = json.loads((SHIPPED_DIR / f"{x['package_id']}@{x['version']}.json").read_text(encoding="utf-8"))
        assert x["label"] == content["label"] and x["fixture"] is is_fixture(content)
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


def test_a_refused_package_at_start_up_is_reported_and_does_not_stop_the_api(database, tmp_path, monkeypatch, capsys):
    s = Stack(database, "pkg-refused", publish=False)
    _publish(s)
    for f in SHIPPED_DIR.glob("*@*.json"):
        shutil.copy(f, tmp_path / f.name)
    changed = tmp_path / "topo.dclinks@1.0.0.json"
    content = json.loads(changed.read_text(encoding="utf-8"))
    content["label"] += " (edited)"
    changed.write_text(json.dumps(content), encoding="utf-8")
    monkeypatch.setattr(shipped, "SHIPPED_DIR", tmp_path)
    monkeypatch.setattr(shipped.publish_shipped, "__kwdefaults__", {"directory": tmp_path})
    with psycopg.connect(s.dsn) as c:
        assert deploy.load_shipped(c, s.identity) is False
    err = capsys.readouterr().err
    assert "NOT LOADED" in err and "PACKAGE_IMMUTABLE" in err and "topo.dclinks@1.0.0" in err
    assert _count(s) == len(SHIPPED)
