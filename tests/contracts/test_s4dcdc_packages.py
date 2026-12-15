"""S4-DCDC (DR-083, PROPOSED): the FIXTURE boost and buck stages topo.dcdc 1.0.0, methods.dcdc 1.0.0 and params.core
1.13.0 as packages (owner answers 1b 2a 3a 4a 5a 6a 7a 8a of 2026-12-14 20:13 IST). No database.

The builder reproducing the files, the loader checks, params.core only adding definitions, the boost method (SRC,
TV-G06-001 against the worksheet) and the buck method (FIXTURE equations, labelled so), the CCM refusals, the converter
structures (one half-bridge cell, one DC inductor, two DC_BUS_2W ports), no rule, the dual active bridge not built, and
a change set whose only code is the two kernel files (S4-NP Q5: new kernel files are allowed).
"""

from __future__ import annotations

import importlib.util
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from peep.analysis.methods import resolve_entry, verify_kernel
from peep.analysis.methods.catalogue import run_vector
from peep.analysis.methods.catalogue import semantic_errors as method_errors
from peep.knowledge.loader import load_file, package_hashes, schema_errors, semantic_errors

from ._history import skip_without_history

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
NEW = ("params.core@1.13.0", "methods.dcdc@1.0.0", "topo.dcdc@1.0.0")
KERNELS = {f"src/peep/analysis/methods/kernels/{k}_v1_0_0.py" for k in ("dcdc_boost_ccm", "dcdc_buck_ccm")}
TV = {"v_in": 480.0, "v_out": 750.0, "p": 104.2e3, "f_sw": 20e3, "ripple": 0.3}       # TV-G06-001


def _builder():
    spec = importlib.util.spec_from_file_location("b", ROOT / "tools" / "packages" / "build_s4dcdc_packages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pkg(ref: str) -> dict:
    path = FIX / f"{ref}.json"
    if not path.exists():
        pytest.fail(f"{ref} is not built (S4-DCDC)")
    return load_file(path)


def _required(pkg: dict) -> dict:
    return {f"{r['package_id']}@{r['version']}": load_file(FIX / f"{r['package_id']}@{r['version']}.json")
            for r in pkg.get("requires") or []}


def _methods() -> dict:
    return {m["method"]: m for m in _pkg("methods.dcdc@1.0.0")["methods"]}


def _run(name: str, **inputs):
    """Run a kernel on one context; returns (outputs, status, note) of that context."""
    res = resolve_entry(_methods()[name]["implementation"]["entry"])({k: [x] for k, x in inputs.items()})
    return {k: x[0] for k, x in res.outputs.items()}, res.status[0], (res.notes or (None,))[0]


# ------------------------------------------------------------------------------------------- builder and loader
def test_the_builder_reproduces_the_committed_files():
    b = _builder()
    assert tuple(sorted(b.BUILDS)) == tuple(sorted(NEW))
    for ref, build in b.BUILDS.items():
        assert build() == json.loads((FIX / f"{ref}.json").read_text(encoding="utf-8")), ref


def test_the_new_versions_pass_the_loader_checks():
    for ref in ("params.core@1.13.0", "topo.dcdc@1.0.0"):
        pkg = _pkg(ref)
        assert schema_errors(pkg) == [], ref
        assert semantic_errors(pkg, _required(pkg)) == [], ref
    top = _pkg("topo.dcdc@1.0.0")
    package_hashes(top, _required(top))
    m = _pkg("methods.dcdc@1.0.0")
    assert schema_errors(m) == [] and method_errors(m, _required(m)) == []


def test_every_new_manifest_is_labelled_fixture():
    from peep.knowledge.shipped import is_fixture
    for ref in NEW:
        assert is_fixture(_pkg(ref).get("label")), ref


def test_params_core_1_13_0_only_adds_the_dcdc_definitions():
    old, new = _pkg("params.core@1.12.0"), _pkg("params.core@1.13.0")
    old_defs = {d["key"]: d for d in old["definitions"]}
    new_defs = {d["key"]: d for d in new["definitions"]}
    assert all(new_defs[k] == v for k, v in old_defs.items())
    assert new.get("operating_variables") == old.get("operating_variables")
    added = set(new_defs) - set(old_defs)
    assert len(added) == 22
    for kind in ("boost", "buck"):
        mine = {k for k in added if k.startswith(f"dcdc.{kind}.")}
        assert len(mine) == 11 and all(new_defs[k]["applies_to"] == [f"dcdc.{kind}.stage"] for k in mine)
        assert sum(new_defs[k]["behaviour"] == "DERIVED" for k in mine) == 6
    assert all("FIXTURE" in new_defs[k]["source"] for k in added if k.startswith("dcdc.buck."))


# ------------------------------------------------------------------------------------------- methods
def test_two_methods_on_their_stages_with_their_own_kernels_and_no_dab():
    m = _methods()
    assert set(m) == {"dcdc.boost_ccm", "dcdc.buck_ccm"}                 # Q1 (b): the DAB waits (OI-186)
    assert m["dcdc.boost_ccm"]["applies_to"] == {"object_type": "dcdc.boost.stage"}
    assert m["dcdc.buck_ccm"]["applies_to"] == {"object_type": "dcdc.buck.stage"}
    for x in m.values():
        assert x["status"] == "DRAFT" and verify_kernel(x["implementation"]) is None
        assert all(i["required"] for i in x["inputs"]) and len(x["outputs"]) == 6       # Q3 (a)


def test_the_buck_is_labelled_fixture_and_the_boost_is_sourced():
    m = _methods()
    assert "FIXTURE" in m["dcdc.buck_ccm"]["assumptions"][0] and "FIXTURE" in " ".join(m["dcdc.buck_ccm"]["sources"])
    assert all("FIXTURE" in v["source"] or "DERIVED" in v["source"] for v in m["dcdc.buck_ccm"]["test_vectors"])
    assert "Rev 3.0 Part G G-06" in m["dcdc.boost_ccm"]["sources"]
    assert any(v["id"] == "TV-G06-001" for v in m["dcdc.boost_ccm"]["test_vectors"])
    assert "buck" in _pkg("methods.dcdc@1.0.0")["label"] and "FIXTURE" in _pkg("methods.dcdc@1.0.0")["label"]


def test_the_errors_are_catalogued_codes():
    doc = json.loads((ROOT / "contracts" / "errors" / "error_codes.json").read_text(encoding="utf-8"))
    codes = {c["code"] for c in doc["codes"]}
    for x in _methods().values():
        assert set(x["errors"]) <= codes, (x["method"], set(x["errors"]) - codes)


@pytest.mark.parametrize("ref", [(m["method"], v["id"]) for m in load_file(FIX / "methods.dcdc@1.0.0.json")["methods"]
                                 for v in m["test_vectors"]], ids=lambda r: f"{r[0]}:{r[1]}")
def test_every_package_vector_passes_through_the_kernel(ref):
    m = _methods()[ref[0]]
    (vec,) = [v for v in m["test_vectors"] if v["id"] == ref[1]]
    assert run_vector(resolve_entry(m["implementation"]["entry"]), m, vec) is None


def test_the_boost_matches_the_worksheet_on_all_six_outputs():
    """TV-G06-001: every value the worksheet returns, not only D (RC-151 moves to the platform for G-06)."""
    sys.path.insert(0, str(ROOT / "worksheets"))
    try:
        import peep_methods as pm
    finally:
        sys.path.remove(str(ROOT / "worksheets"))
    ws = pm.boost_ccm(480, 750, 104.2e3, 20e3, 0.3)
    out, st, _ = _run("dcdc.boost_ccm", **TV)
    assert st == "OK"
    for mine, theirs in (("d", "D"), ("i_in", "I_in"), ("di", "dI"), ("l", "L"), ("i_pk", "I_pk"),
                         ("i_l_rms", "I_L_rms")):
        assert out[mine] == pytest.approx(ws[theirs], rel=1e-12), mine
    assert out["l"] * 1e6 == pytest.approx(133, abs=0.5)                 # G-06 example: 133 µH


def test_the_buck_follows_volt_second_balance():
    """Hand check of the FIXTURE buck: V_L·D = V_out·(1 − D) … the on and off volt-seconds of L cancel, and the ripple
    from the off interval equals ΔI."""
    out, st, _ = _run("dcdc.buck_ccm", v_in=800.0, v_out=600.0, p=60e3, f_sw=50e3, ripple=0.4)
    assert st == "OK"
    d, t = out["d"], 1 / 50e3
    assert (800 - 600) * d * t == pytest.approx(600 * (1 - d) * t, rel=1e-12)
    assert 600 * (1 - d) * t / out["l"] == pytest.approx(out["di"], rel=1e-12)
    assert out["i_l_rms"] == pytest.approx(math.sqrt(100 ** 2 + 40 ** 2 / 12), rel=1e-12)


@pytest.mark.parametrize("name,inputs,note", [
    ("dcdc.boost_ccm", {**TV, "v_out": 480.0}, "V_out ≤ V_in"),
    ("dcdc.boost_ccm", {**TV, "ripple": 2.0}, "not CCM"),
    ("dcdc.buck_ccm", {**TV, "v_in": 750.0, "v_out": 750.0}, "V_in ≤ V_out"),
    ("dcdc.buck_ccm", {**TV, "v_in": 750.0, "v_out": 480.0, "ripple": 2.0}, "not CCM")])
def test_wrong_direction_and_not_ccm_are_refused_with_a_note(name, inputs, note):
    """Q4 (a): MODEL_NOT_APPLICABLE for the wrong conversion direction and for r ≥ 2 (the valley current reaches 0)."""
    out, st, n = _run(name, **inputs)
    assert st == "MODEL_NOT_APPLICABLE" and note in n and all(x is None for x in out.values())


def test_just_inside_ccm_is_still_computed():
    out, st, _ = _run("dcdc.boost_ccm", **{**TV, "ripple": 1.999})
    assert st == "OK" and out["i_pk"] - out["di"] > 0


# ------------------------------------------------------------------------------------------- topology
@pytest.mark.parametrize("kind,slot,role,inn,out", [("boost", "l_in", "INPUT_INDUCTOR", "DC_LO", "DC_HI"),
                                                    ("buck", "l_out", "OUTPUT_INDUCTOR", "DC_HI", "DC_LO")])
def test_each_converter_has_a_cell_an_inductor_and_two_dc_ports(kind, slot, role, inn, out):
    types = {o["key"]: o for o in _pkg("topo.dcdc@1.0.0")["object_types"]}
    assert set(types) == {"pos.dc_inductor", "dcdc.boost.stage", "dcdc.buck.stage"}
    st = types[f"dcdc.{kind}.stage"]
    assert [(s["name"], s["type"], s.get("role")) for s in st["slots"]] == \
        [("cell", "cell.halfbridge", None), (slot, "pos.dc_inductor", role)]
    dc = {p["name"]: (p["type"], p["power_flow"]) for p in st["ports"] if p["type"] == "DC_BUS_2W"}
    assert dc == {inn: ("DC_BUS_2W", "IN"), out: ("DC_BUS_2W", "OUT")}
    nets = {n["name"]: set(n["members"]) for n in st["nets"]}
    assert "cell.MID" in nets["SW"] and len(nets["SW"]) == 2              # the inductor sits on the switching node


def test_the_topologies_have_no_rule_and_one_binding():
    tops = {t["variant"]: t for t in _pkg("topo.dcdc@1.0.0")["topologies"]}
    assert set(tops) == {"boost", "buck"}
    for kind, t in tops.items():
        assert (t["key"], t["conversion_function"], t["constraints"]) == ("dcdc", "DC_DC", [])      # Q5 (a)
        assert t["method_bindings"] == [{"analysis": "DCDC_CCM", "required": True,
                                         "candidates": [{"method": f"dcdc.{kind}_ccm", "version": "^1.0"}]}]


# ------------------------------------------------------------------------------------------- change set
def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def test_change_set_code_is_only_the_two_kernels():
    """The task's own commits (subject ``S4-DCDC: …``) touch nothing under ``src/``, ``migrations/`` or ``contracts/``
    except the two new kernel files."""
    if shutil.which("git") is None:
        skip_without_history("git is not installed here")
    try:
        shallow = _git("rev-parse", "--is-shallow-repository").strip() == "true"
    except subprocess.CalledProcessError as e:
        if "not a git repository" in (e.stderr or ""):
            skip_without_history("not a git checkout (e.g. a git-archive copy)")
        raise
    commits = _git("log", "--no-merges", "--format=%H", "--grep=^S4-DCDC:", "HEAD").split()
    if shallow:
        cut = set(Path(_git("rev-parse", "--git-path", "shallow").strip()).read_text().split())
        if not commits or cut & set(commits):
            skip_without_history("shallow checkout without the complete S4-DCDC history")
    if not commits:
        skip_without_history("no commit with subject 'S4-DCDC:' yet (working tree before the first commit)")
    for c in commits:
        for line in _git("diff-tree", "--no-commit-id", "--name-status", "-r", "-m", c).splitlines():
            status, path = line.split("\t", 1)
            if path.startswith(("src/", "migrations/", "contracts/")):
                assert path in KERNELS and status == "A", (c, path)
