"""S4-REC (DR-080, PROPOSED): the six-pulse diode bridge rec.b6/diode 1.0.0, methods.rectifier 1.1.0 and params.core
1.10.0 as packages (owner answers Q1–Q7 (a) of 2026-12-14 03:28 IST). No database.

The builder reproducing the files, the loader checks, params.core only adding definitions, the method versions
(1.0.0 unchanged, 1.1.0 on the rectifier stage reusing the frozen kernels, rec.afe_boost unbound), the bridge
structure (3 legs, 6 diode positions, AC terminals not required), the HARD rule rec.tc01_dc_out on the stage, the
package vectors through the kernels and a change set with no code (Q1–Q6 (a)).
"""

from __future__ import annotations

import importlib.util
import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from peep.analysis.methods import resolve_entry, verify_kernel
from peep.analysis.methods.catalogue import run_vector
from peep.analysis.methods.catalogue import semantic_errors as method_errors
from peep.knowledge.loader import load_file, package_hashes, schema_errors, semantic_errors

from ._history import skip_without_history

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
NEW = ("params.core@1.10.0", "methods.rectifier@1.1.0", "topo.rectifiers@1.0.0")
METHODS = ("rec.six_pulse_diode", "rec.six_pulse_with_overlap", "rec.afe_boost")


def _builder():
    spec = importlib.util.spec_from_file_location("b", ROOT / "tools" / "packages" / "build_s4rec_packages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pkg(ref: str) -> dict:
    path = FIX / f"{ref}.json"
    if not path.exists():
        pytest.fail(f"{ref} is not built (S4-REC)")
    return load_file(path)


def _required(pkg: dict) -> dict:
    return {f"{r['package_id']}@{r['version']}": load_file(FIX / f"{r['package_id']}@{r['version']}.json")
            for r in pkg.get("requires") or []}


def _methods(ref="methods.rectifier@1.1.0") -> dict:
    return {m["method"]: m for m in _pkg(ref)["methods"]}


def _rec() -> dict:
    return _pkg("topo.rectifiers@1.0.0")


# ------------------------------------------------------------------------------------------- builder and loader
def test_the_builder_reproduces_the_committed_files():
    b = _builder()
    assert tuple(sorted(b.BUILDS)) == tuple(sorted(NEW))
    for ref, build in b.BUILDS.items():
        assert build() == json.loads((FIX / f"{ref}.json").read_text(encoding="utf-8")), ref


def test_every_new_manifest_is_labelled_fixture():
    """tools/install/smoke_stack.py needs every installed package marked fixture: true, which is read from the label
    (peep.knowledge.shipped.is_fixture). CI fix 1: methods.rectifier 1.1.0 lacked the word."""
    from peep.knowledge.shipped import is_fixture
    for f in sorted(FIX.glob("*@*.json")):
        assert is_fixture(load_file(f).get("label")), f.name


def test_the_new_versions_pass_the_loader_checks():
    for ref in ("params.core@1.10.0", "topo.rectifiers@1.0.0"):
        pkg = _pkg(ref)
        assert schema_errors(pkg) == [], ref
        assert semantic_errors(pkg, _required(pkg)) == [], ref
    rec = _rec()
    package_hashes(rec, _required(rec))
    m = _pkg("methods.rectifier@1.1.0")
    assert schema_errors(m) == [] and method_errors(m, _required(m)) == []


def test_params_core_1_10_0_only_adds_five_definitions():
    old, new = _pkg("params.core@1.9.0"), _pkg("params.core@1.10.0")
    old_defs = {d["key"]: d for d in old["definitions"]}
    new_defs = {d["key"]: d for d in new["definitions"]}
    assert all(new_defs[k] == v for k, v in old_defs.items())
    assert new["operating_variables"] == old["operating_variables"]
    assert set(new_defs) - set(old_defs) == {"port.ac_3ph.l_c", "rec.afe.modulation", "rec.afe.headroom",
                                             "rec.afe.v_ll_in", "rec.afe.v_dc_min"}


# ------------------------------------------------------------------------------------------- methods
def test_methods_rectifier_1_1_0_holds_the_three_methods_and_1_0_0_is_unchanged():
    assert set(_methods()) == set(METHODS)
    m = _methods()
    assert m["rec.six_pulse_diode"]["version"] == m["rec.six_pulse_with_overlap"]["version"] == "1.1.0"
    assert m["rec.afe_boost"]["version"] == "1.0.0"
    old = _methods("methods.rectifier@1.0.0")
    assert set(old) == {"rec.six_pulse_diode", "rec.six_pulse_with_overlap"}
    assert all(o["version"] == "1.0.0" for o in old.values())


def test_the_1_1_0_methods_reuse_the_frozen_kernels_on_the_rectifier_stage():
    """Q3 (a): same implementation and vectors as 1.0.0; only the placement moves to rec.b6.stage."""
    old, new = _methods("methods.rectifier@1.0.0"), _methods()
    for k in ("rec.six_pulse_diode", "rec.six_pulse_with_overlap"):
        assert new[k]["implementation"] == old[k]["implementation"], k
        assert [v["id"] for v in new[k]["test_vectors"]] == [v["id"] for v in old[k]["test_vectors"]], k
        assert new[k]["applies_to"] == {"object_type": "rec.b6.stage"}, k
    afe = new["rec.afe_boost"]
    dc = {m["method"]: m for f in FIX.glob("methods.*@*.json") for m in load_file(f)["methods"]}["dc.min_voltage_2l"]
    assert afe["implementation"] == dc["implementation"]               # Q2 (a): no new code
    for m in new.values():
        assert verify_kernel(m["implementation"]) is None


@pytest.mark.parametrize("ref", [(m["method"], v["id"]) for m in load_file(FIX / "methods.rectifier@1.1.0.json")["methods"]
                                 for v in m["test_vectors"]], ids=lambda r: f"{r[0]}:{r[1]}")
def test_every_package_vector_passes_through_the_kernel(ref):
    m = _methods()[ref[0]]
    (vec,) = [v for v in m["test_vectors"] if v["id"] == ref[1]]
    assert run_vector(resolve_entry(m["implementation"]["entry"]), m, vec) is None


def test_the_afe_minimum_at_plus_ten_percent_input():
    """Q2 (a): 456.5 V line-to-line gives 2√2/√3·V_LL = 745.46 V (SPWM) and √2·V_LL = 645.59 V (SVPWM)."""
    v_ll = 415 * 1.1
    assert 2 * math.sqrt(2) / math.sqrt(3) * v_ll == pytest.approx(745.4614, abs=1e-3)
    assert math.sqrt(2) * v_ll == pytest.approx(645.5885, abs=1e-3)


# ------------------------------------------------------------------------------------------- topology
def test_the_bridge_has_three_diode_legs_and_ac_not_required():
    types = {o["key"]: o for o in _rec()["object_types"]}
    leg, stage = types["cell.diode_leg"], types["rec.b6.stage"]
    assert {s["name"]: (s["type"], s["role"]) for s in leg["slots"]} == {
        "D_hi": ("pos.diode", "RECTIFIER_DIODE"), "D_lo": ("pos.diode", "RECTIFIER_DIODE")}
    (sl,) = stage["slots"]
    assert sl["type"] == "cell.diode_leg" and sl.get("index") == "PHASE"
    ac = [t for t in stage["terminals"] if t["name"].startswith("AC")]
    assert ac and all(t.get("required") is False for t in ac)            # Q4 (a)
    assert {p["name"]: p["type"] for p in stage["ports"]} == {"AC_IN": "AC_3PH_3W", "DC_OUT": "DC_BUS_2W"}


def test_the_hard_rule_and_the_bindings():
    (top,) = _rec()["topologies"]
    assert (top["key"], top["variant"], top["conversion_function"]) == ("rec.b6", "diode", "AC_DC")
    (rule,) = top["constraints"]
    assert rule["key"] == "rec.tc01_dc_out" and rule["severity"] == "HARD" and rule["comparator"] == "GE"
    assert rule["scope_kind"] == "STAGE"
    b = {x["analysis"]: (x["required"], [c["method"] for c in x["candidates"]]) for x in top["method_bindings"]}
    assert b == {"DC_SOURCE_VOLTAGE": (True, ["rec.six_pulse_with_overlap"]),
                 "DC_SOURCE_RECTIFIER_IDEAL": (False, ["rec.six_pulse_diode"])}   # Q2 (a): rec.afe_boost unbound


# ------------------------------------------------------------------------------------------- change set
def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def test_change_set_has_no_code():
    """NFR-010 / Q1–Q6 (a): the task's own commits (subject ``S4-REC: …``) touch nothing under ``src/``,
    ``migrations/`` or ``contracts/``."""
    if shutil.which("git") is None:
        skip_without_history("git is not installed here")
    try:
        shallow = _git("rev-parse", "--is-shallow-repository").strip() == "true"
    except subprocess.CalledProcessError as e:
        if "not a git repository" in (e.stderr or ""):
            skip_without_history("not a git checkout (e.g. a git-archive copy)")
        raise
    commits = _git("log", "--no-merges", "--format=%H", "--grep=^S4-REC:", "HEAD").split()
    if shallow:
        cut = set(Path(_git("rev-parse", "--git-path", "shallow").strip()).read_text().split())
        if not commits or cut & set(commits):
            skip_without_history("shallow checkout without the complete S4-REC history")
    if not commits:
        skip_without_history("no commit with subject 'S4-REC:' yet (working tree before the first commit)")
    for c in commits:
        for line in _git("diff-tree", "--no-commit-id", "--name-status", "-r", "-m", c).splitlines():
            _, path = line.split("\t", 1)
            assert not path.startswith(("src/", "migrations/", "contracts/")), (c, path)
