"""PKG-01 without a database: the shipped package set, its dependency order and the FIXTURE flag rule."""

import json

import pytest

from peep.knowledge.shipped import SHIPPED_DIR, _ordered, is_fixture
from peep.shared.errors import PortError


def _pkg(ref: str, *requires: str, label: str = "") -> dict:
    name, version = ref.split("@")
    return {"package": name, "version": version, "label": label,
            "requires": [{"package_id": r.split("@")[0], "version": r.split("@")[1]} for r in requires]}


def test_every_shipped_package_has_a_label_and_its_requirements_are_shipped():
    files = sorted(SHIPPED_DIR.glob("*@*.json"))
    assert len(files) == 6
    pkgs = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    refs = {f"{p['package']}@{p['version']}" for p in pkgs}
    for p in pkgs:
        assert p.get("label"), p["package"]
        assert {f"{r['package_id']}@{r['version']}" for r in p.get("requires") or []} <= refs


def test_order_puts_requirements_first():
    order = [f"{p['package']}@{p['version']}" for p in _ordered([
        _pkg("a.top@1.0.0", "b.mid@1.0.0"), _pkg("b.mid@1.0.0", "c.base@1.0.0"), _pkg("c.base@1.0.0")])]
    assert order == ["c.base@1.0.0", "b.mid@1.0.0", "a.top@1.0.0"]


def test_a_dependency_cycle_is_refused():
    with pytest.raises(PortError) as e:
        _ordered([_pkg("a.x@1.0.0", "b.y@1.0.0"), _pkg("b.y@1.0.0", "a.x@1.0.0")])
    assert e.value.code == "PACKAGE_SCHEMA_INVALID"


def test_fixture_flag_follows_the_label():
    assert is_fixture(_pkg("a.x@1.0.0", label="units FIXTURE where not stated"))
    assert not is_fixture(_pkg("a.x@1.0.0", label="SRC WP4A §17.1"))
    assert not is_fixture({"package": "a.x", "version": "1.0.0"})
