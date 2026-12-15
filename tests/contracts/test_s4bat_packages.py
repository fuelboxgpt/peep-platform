"""S4-BAT (DR-082, PROPOSED): the FIXTURE battery string bat/string 1.0.0, methods.battery 1.0.0 and params.core 1.12.0
as packages (owner answers Q1–Q8 (a) of 2026-12-14 17:01 IST). No database.

The builder reproducing the files, the loader checks, params.core only adding definitions, the three G-05 methods on
their new frozen kernels, the package vectors through the kernels, the worksheet discharge figures, the string
structure (one battery position, one DC_BUS_2W port), the HARD rule bat.autonomy_vs_backup and a change set whose
only code is the three kernel files (S4-NP Q5: new kernel files are allowed).
"""

from __future__ import annotations

import importlib.util
import json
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
NEW = ("params.core@1.12.0", "methods.battery@1.0.0", "topo.storage@1.0.0")
METHODS = ("bat.energy_nominal", "bat.autonomy", "bat.cp_discharge_ecm")
KERNELS = {f"src/peep/analysis/methods/kernels/{k}_v1_0_0.py"
           for k in ("bat_energy_nominal", "bat_autonomy", "bat_cp_discharge_ecm")}


def _builder():
    spec = importlib.util.spec_from_file_location("b", ROOT / "tools" / "packages" / "build_s4bat_packages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pkg(ref: str) -> dict:
    path = FIX / f"{ref}.json"
    if not path.exists():
        pytest.fail(f"{ref} is not built (S4-BAT)")
    return load_file(path)


def _required(pkg: dict) -> dict:
    return {f"{r['package_id']}@{r['version']}": load_file(FIX / f"{r['package_id']}@{r['version']}.json")
            for r in pkg.get("requires") or []}


def _methods() -> dict:
    return {m["method"]: m for m in _pkg("methods.battery@1.0.0")["methods"]}


def _kernel(name: str):
    return resolve_entry(_methods()[name]["implementation"]["entry"])


def _one(name: str, **inputs):
    """Run a kernel on one context; returns (outputs of that context, status of that context)."""
    out = _kernel(name)({k: [x] for k, x in inputs.items()})
    outputs, status = out.outputs, out.status
    return {k: x[0] for k, x in outputs.items()}, status[0]


# ------------------------------------------------------------------------------------------- builder and loader
def test_the_builder_reproduces_the_committed_files():
    b = _builder()
    assert tuple(sorted(b.BUILDS)) == tuple(sorted(NEW))
    for ref, build in b.BUILDS.items():
        assert build() == json.loads((FIX / f"{ref}.json").read_text(encoding="utf-8")), ref


def test_the_new_versions_pass_the_loader_checks():
    for ref in ("params.core@1.12.0", "topo.storage@1.0.0"):
        pkg = _pkg(ref)
        assert schema_errors(pkg) == [], ref
        assert semantic_errors(pkg, _required(pkg)) == [], ref
    top = _pkg("topo.storage@1.0.0")
    package_hashes(top, _required(top))
    m = _pkg("methods.battery@1.0.0")
    assert schema_errors(m) == [] and method_errors(m, _required(m)) == []


def test_every_new_manifest_is_labelled_fixture():
    from peep.knowledge.shipped import is_fixture
    for ref in NEW:
        assert is_fixture(_pkg(ref).get("label")), ref


def test_params_core_1_12_0_only_adds_the_battery_string_definitions():
    old, new = _pkg("params.core@1.11.0"), _pkg("params.core@1.12.0")
    old_defs = {d["key"]: d for d in old["definitions"]}
    new_defs = {d["key"]: d for d in new["definitions"]}
    assert all(new_defs[k] == v for k, v in old_defs.items())
    assert new.get("operating_variables") == old.get("operating_variables")
    added = set(new_defs) - set(old_defs)
    assert len(added) == 20 and all(k.startswith("bat.string.") for k in added)
    assert all(new_defs[k]["applies_to"] == ["bat.string.stage"] for k in added)
    derived = {k for k in added if new_defs[k]["behaviour"] == "DERIVED"}
    assert derived == {"bat.string.e_nom_required", "bat.string.autonomy", "bat.string.t_cutoff",
                       "bat.string.i_end", "bat.string.soc_end"}


# ------------------------------------------------------------------------------------------- methods
def test_the_three_methods_sit_on_the_string_stage_with_their_own_kernels():
    m = _methods()
    assert set(m) == set(METHODS)
    assert {x["implementation"]["entry"] for x in m.values()} == {
        f"peep.analysis.methods.kernels.{k}_v1_0_0:compute"
        for k in ("bat_energy_nominal", "bat_autonomy", "bat_cp_discharge_ecm")}
    for x in m.values():
        assert x["applies_to"] == {"object_type": "bat.string.stage"} and x["status"] == "DRAFT"
        assert verify_kernel(x["implementation"]) is None
        assert all(i["required"] for i in x["inputs"])          # Q5 (a): no optional input, no default


def test_the_errors_are_catalogued_codes():
    doc = json.loads((ROOT / "contracts" / "errors" / "error_codes.json").read_text(encoding="utf-8"))
    codes = {c["code"] for c in doc["codes"]}
    for x in _methods().values():
        assert set(x["errors"]) <= codes, (x["method"], set(x["errors"]) - codes)
        assert "POWER_NOT_DELIVERABLE" not in x["errors"]                  # S4BAT-N-02


@pytest.mark.parametrize("ref", [(m["method"], v["id"]) for m in load_file(FIX / "methods.battery@1.0.0.json")["methods"]
                                 for v in m["test_vectors"]], ids=lambda r: f"{r[0]}:{r[1]}")
def test_every_package_vector_passes_through_the_kernel(ref):
    m = _methods()[ref[0]]
    (vec,) = [v for v in m["test_vectors"] if v["id"] == ref[1]]
    assert run_vector(resolve_entry(m["implementation"]["entry"]), m, vec) is None


def test_energy_and_autonomy_are_inverses():
    """Q3 (a): bat.autonomy is the G-05 energy equation solved for t."""
    f = {"eta": 0.93, "dod": 0.7, "k_rate": 0.9, "k_temp": 0.95, "k_age": 0.8}
    e, st = _one("bat.energy_nominal", p_load=60e3, t=5400.0, **f)
    assert st == "OK"
    t, st = _one("bat.autonomy", e_nom=e["e_nom"], p_load=60e3, **f)
    assert st == "OK" and t["t_aut"] == pytest.approx(5400.0, rel=1e-12)


def test_the_ecm_discharge_converges_to_the_worksheet_figure():
    """The worksheet's 5 s Euler step gives 67.5 min for the FIXTURE string; the step-free SOC integral gives
    67.448 min with the end current 206.97 A (P / V at SOC 0: 104.2 kW over V = (520 + √(520² − 4·0.08·104200))/2)."""
    out, st = _one("bat.cp_discharge_ecm", p_bat=104.2e3, q=720000.0, r_int=0.08, v_oc0=520.0, k_oc=160.0,
                   v_cut=500.0, soc_0=1.0)
    assert st == "OK"
    assert out["t_cut"] / 60 == pytest.approx(67.448, abs=1e-3)
    assert out["t_cut"] / 60 == pytest.approx(67.5, abs=0.1)
    v_end = (520 + (520 ** 2 - 4 * 0.08 * 104.2e3) ** 0.5) / 2
    assert out["i_end"] == pytest.approx(104.2e3 / v_end, rel=1e-9)


def test_zero_resistance_and_a_start_below_cut_off():
    out, st = _one("bat.cp_discharge_ecm", p_bat=52e3, q=360000.0, r_int=0.0, v_oc0=500.0, k_oc=0.0,
                   v_cut=400.0, soc_0=1.0)
    assert st == "OK" and out["t_cut"] == pytest.approx(360000.0 * 500.0 / 52e3, rel=1e-9)   # Q·V/P
    out, st = _one("bat.cp_discharge_ecm", p_bat=52e3, q=360000.0, r_int=0.0, v_oc0=500.0, k_oc=0.0,
                   v_cut=510.0, soc_0=1.0)
    assert st == "OK" and out["t_cut"] == 0.0


# ------------------------------------------------------------------------------------------- topology
def test_the_string_has_one_battery_position_and_one_dc_port():
    types = {o["key"]: o for o in _pkg("topo.storage@1.0.0")["object_types"]}
    assert set(types) == {"pos.battery", "bat.string.stage"}
    stage = types["bat.string.stage"]
    assert [(s["name"], s["type"], s["role"]) for s in stage["slots"]] == [("battery", "pos.battery", "BATTERY")]
    assert [(p["name"], p["type"], p["power_flow"]) for p in stage["ports"]] == [("DC", "DC_BUS_2W", "BIDIR")]


def test_the_hard_rule_and_the_bindings():
    (top,) = _pkg("topo.storage@1.0.0")["topologies"]
    assert (top["key"], top["variant"], top["conversion_function"], top["family"]) == \
        ("bat", "string", "DC_LINK", "BATTERY")                          # S4BAT-N-01
    (rule,) = top["constraints"]
    assert (rule["key"], rule["severity"], rule["comparator"], rule["scope_kind"]) == \
        ("bat.autonomy_vs_backup", "HARD", "GE", "STAGE")
    assert rule["lhs"]["param"] == "bat.string.autonomy" and rule["rhs"]["param"] == "bat.string.t_backup"
    b = {x["analysis"]: (x["required"], [c["method"] for c in x["candidates"]]) for x in top["method_bindings"]}
    assert b == {"BATTERY_ENERGY": (False, ["bat.energy_nominal"]), "BATTERY_AUTONOMY": (True, ["bat.autonomy"]),
                 "BATTERY_DISCHARGE_ECM": (False, ["bat.cp_discharge_ecm"])}


# ------------------------------------------------------------------------------------------- KB-5 (S4-NPCW-FIX)
BOUND = {"p_load": "bat.string.p_load_ac", "t": "bat.string.t_backup", "e_nom": "bat.string.e_nom_installed",
         "eta": "bat.string.eta_to_ac", "dod": "bat.string.dod", "k_rate": "bat.string.k_rate",
         "k_temp": "bat.string.k_temp", "k_age": "bat.string.k_age", "p_bat": "bat.string.p_bat",
         "q": "bat.string.capacity", "r_int": "bat.string.r_int", "v_oc0": "bat.string.v_oc0", "k_oc": "bat.string.k_oc",
         "v_cut": "bat.string.v_cutoff", "soc_0": "bat.string.soc_start"}


@pytest.mark.parametrize("name", METHODS)
def test_kb5_each_battery_method_input_is_bound_to_its_own_definition(name):
    """PR-S4ST-007, review plant 43 (``k_temp`` bound to ``bat.string.k_age``): every input of the three battery
    methods reads the definition of its own name, written out by hand from G-05 and the S4-BAT definitions, on the
    stage itself; no two inputs share a definition."""
    ins = _methods()[name]["inputs"]
    assert {i["name"]: i["definition"] for i in ins} == {i["name"]: BOUND[i["name"]] for i in ins}
    assert {i["bind"] for i in ins} == {"self"}
    assert len({i["definition"] for i in ins}) == len(ins)


# ------------------------------------------------------------------------------------------- change set
def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def test_change_set_code_is_only_the_three_kernels():
    """The task's own commits (subject ``S4-BAT: …``) touch nothing under ``src/``, ``migrations/`` or ``contracts/``
    except the three new kernel files."""
    if shutil.which("git") is None:
        skip_without_history("git is not installed here")
    try:
        shallow = _git("rev-parse", "--is-shallow-repository").strip() == "true"
    except subprocess.CalledProcessError as e:
        if "not a git repository" in (e.stderr or ""):
            skip_without_history("not a git checkout (e.g. a git-archive copy)")
        raise
    commits = _git("log", "--no-merges", "--format=%H", "--grep=^S4-BAT:", "HEAD").split()
    if shallow:
        cut = set(Path(_git("rev-parse", "--git-path", "shallow").strip()).read_text().split())
        if not commits or cut & set(commits):
            skip_without_history("shallow checkout without the complete S4-BAT history")
    if not commits:
        skip_without_history("no commit with subject 'S4-BAT:' yet (working tree before the first commit)")
    for c in commits:
        for line in _git("diff-tree", "--no-commit-id", "--name-status", "-r", "-m", c).splitlines():
            status, path = line.split("\t", 1)
            if path.startswith(("src/", "migrations/", "contracts/")):
                assert path in KERNELS and status == "A", (c, path)
