"""PKG-01 without a database: the shipped package set, its dependency order, file reading and the FIXTURE flag rule."""

import json

import pytest

from peep.knowledge.shipped import SHIPPED_DIR, _ordered, is_fixture, read_directory
from peep.shared.errors import PortError


def _pkg(ref: str, *requires: str, label: str = "") -> tuple[str, dict]:
    name, version = ref.split("@")
    return f"{ref}.json", {"package": name, "version": version, "label": label,
                           "requires": [{"package_id": r.split("@")[0], "version": r.split("@")[1]} for r in requires]}


def test_every_shipped_package_has_a_label_and_its_requirements_are_shipped():
    good, problems = read_directory(SHIPPED_DIR)
    assert len(good) == 9 and problems == []          # S2-METH added params.core 1.1.0, topo.inverters 2.4.0, methods.modulation
    refs = {f"{p['package']}@{p['version']}" for _, p in good}
    for _, p in good:
        assert p.get("label"), p["package"]
        assert {f"{r['package_id']}@{r['version']}" for r in p.get("requires") or []} <= refs


def test_order_puts_requirements_first():
    order = [n for n, _ in _ordered([_pkg("a.top@1.0.0", "b.mid@1.0.0"), _pkg("b.mid@1.0.0", "c.base@1.0.0"),
                                     _pkg("c.base@1.0.0")])]
    assert order == ["c.base@1.0.0.json", "b.mid@1.0.0.json", "a.top@1.0.0.json"]


def test_a_dependency_cycle_is_refused():
    with pytest.raises(PortError) as e:
        _ordered([_pkg("a.x@1.0.0", "b.y@1.0.0"), _pkg("b.y@1.0.0", "a.x@1.0.0")])
    assert e.value.code == "PACKAGE_SCHEMA_INVALID"


def test_unreadable_files_are_reported_not_raised(tmp_path):
    (tmp_path / "bad.json@1.0.0.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "nover@1.0.0.json").write_text(json.dumps({"package": "nover"}), encoding="utf-8")
    good, problems = read_directory(tmp_path)
    assert good == [] and sorted(p.file for p in problems) == ["bad.json@1.0.0.json", "nover@1.0.0.json"]
    assert {p.code for p in problems} == {"FILE_UNREADABLE"}


def test_fixture_flag_follows_the_label_in_any_letter_case():
    assert is_fixture("units FIXTURE where not stated")
    assert is_fixture("units fixture where not stated")              # the safe direction for a lower-case label
    assert not is_fixture("SRC WP4A §17.1")
    assert not is_fixture(None) and not is_fixture("")


def test_non_canonical_content_is_reported_as_unreadable(tmp_path):
    (tmp_path / "big.num@1.0.0.json").write_text('{"package": "big.num", "version": "1.0.0", "x": 9007199254740993}',
                                                 encoding="utf-8")
    good, problems = read_directory(tmp_path)
    assert good == [] and [(p.package, p.code) for p in problems] == [("big.num@1.0.0", "FILE_UNREADABLE")]


def test_duplicate_versions_are_reported_and_none_is_used(tmp_path):
    for name, label in (("a.x@1.0.0.json", "one"), ("a.x@1.0.0-copy@x.json", "two")):
        (tmp_path / name).write_text(json.dumps({"package": "a.x", "version": "1.0.0", "label": label}), encoding="utf-8")
    good, problems = read_directory(tmp_path)
    assert good == [] and {p.code for p in problems} == {"DUPLICATE_VERSION"} and len(problems) == 2


def test_a_missing_or_empty_directory_is_a_problem(tmp_path):
    for d in (tmp_path, tmp_path / "absent"):
        good, problems = read_directory(d)
        assert good == [] and [p.code for p in problems] == ["NO_SHIPPED_PACKAGES"]
