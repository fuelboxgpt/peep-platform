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
    # S2-METH added params.core 1.1.0, topo.inverters 2.4.0, methods.modulation; S2-ST added params.core 1.2.0;
    # S3-METH-A added params.core 1.3.0, five method packages, topo.inverters 2.5.0 and topo.dclinks 1.1.0;
    # S3-COMP added params.core 1.4.0 and topo.inverters 2.6.0; S3-LOSS params.core 1.5.0, methods.losses 1.0.0 and
    # topo.inverters 2.7.0; S3-THERM params.core 1.6.0, methods.losses 1.1.0, methods.thermal 1.0.0, topo.inverters 2.11.0;
    # S3-MAG params.magnetics 1.0.0, methods.magnetics 1.0.0 and topo.inverters 2.10.0; S3-INT the merged topo.inverters 2.12.0;
    # S3-ST methods.magnetics 1.1.0 (PR-S3ST-002) and topo.inverters 2.13.0 (Q-2); S4-LOUT topo.inverters 2.14.0 (DR-076);
    # S4-TOPO topo.cells 1.5.0, topo.inverters 2.15.0, topo.dclinks 1.2.0 and params.core 1.7.0 (DR-077)
    # S4-NP params.core 1.8.0, methods.npc 1.0.0 and topo.inverters 2.16.0 (DR-078); S4-NPCW params.core 1.9.0,
    # methods.npc 1.1.0 and topo.inverters 2.17.0 (DR-079)
    # S4-VAR topo.cells 1.6.0, params.core 1.11.0, methods.npc 1.2.0 and topo.inverters 2.18.0 (DR-081)
    # S4-BAT params.core 1.12.0, methods.battery 1.0.0 and topo.storage 1.0.0 (DR-082)
    # S4-DCDC params.core 1.13.0, methods.dcdc 1.0.0 and topo.dcdc 1.0.0 (DR-083)
    # S4-FIX params.core 1.14.0 and topo.inverters 2.19.0 (DR-086); S4-NPCW-FIX methods.npc 1.3.0, topo.inverters 2.20.0
    assert len(good) == 61 and problems == []   # S4-REC adds three (DR-080)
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


def _newest(packages, package_id):
    return max((p for _, p in packages if p["package"] == package_id),
               key=lambda p: [int(x) for x in p["version"].split(".")])


def test_method_validity_limits_are_declared_on_the_newest_parameter_definitions():
    """Sweep of the PR-S2ST-003 class: every limit a shipped method declares for a SCALAR input (validity_domain) is
    also the validity range of that input's parameter definition in the newest shipped parameter package, so a value
    the method would refuse is refused at entry and never evaluated by a rule that reads it directly."""
    good, _ = read_directory(SHIPPED_DIR)
    definitions = {d["key"]: d for _, p in good if p.get("package_type") == "PARAMETER"
                   for d in _newest(good, p["package"])["definitions"]}
    checked = 0
    for _, p in good:
        for m in p.get("methods", []):
            by_name = {i["name"]: i for i in m["inputs"]}
            for name, limit in m.get("validity_domain", {}).items():
                d = definitions[by_name[name]["definition"]]
                assert by_name[name].get("unit", "") == d.get("unit", ""), name     # same unit, so same numbers
                assert d.get("validity") == limit, (m["method"], name, d.get("validity"), limit)
                checked += 1
    assert checked >= 2                                    # dc.min_voltage_2l: v_ll_req > 0, headroom >= 0


def test_output_frequency_is_not_an_operating_variable_of_the_newest_parameter_package():
    """S1 T2-18 (a), AIB §9.1 (PR-S2ST-001 c): f_out left the operating variables in params.core 1.2.0; the published
    versions 1.0.0 and 1.1.0 are immutable and keep it."""
    good, _ = read_directory(SHIPPED_DIR)
    assert "f_out" not in _newest(good, "params.core")["operating_variables"]
    # 1.3.0 and every later version keep the 1.2.0 list; the newest is read, not hardcoded (S4-NP decision 5a)
    assert [int(x) for x in _newest(good, "params.core")["version"].split(".")] > [1, 2, 0]
    old = next(p for _, p in good if (p["package"], p["version"]) == ("params.core", "1.2.0"))
    assert _newest(good, "params.core")["operating_variables"] == old["operating_variables"]
    kept = {d["key"]: d for d in _newest(good, "params.core")["definitions"]}
    assert all(kept[d["key"]] == d for d in old["definitions"])           # no existing definition was changed
