"""S4-NP (DR-078, PROPOSED): the three-level DC-link methods of the diode-clamped NPC as packages (owner answers
Q1–Q6 (a) of 2026-12-12; N1 approved 2026-12-13; pre-build answers 1a 2a 3a 4a 5a of 2026-12-14). No database.

Known bug types KB-5 (a changed kernel file under an existing version), the static half of KB-4 (rules bound to the
right position roles), AC-1 (TV-G04 for 3L), AC-7 (kernels frozen, standard library only; new code only in the
kernels folder, owner answer Q5 (a)), the package vectors through the kernels and the builder reproducing the files.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from peep.analysis.methods import resolve_entry, source_sha256, verify_kernel
from peep.analysis.methods.base import foreign_imports
from peep.analysis.methods.catalogue import run_vector
from peep.analysis.methods.catalogue import semantic_errors as method_errors
from peep.knowledge.loader import load_file, package_hashes, schema_errors, semantic_errors

from ._history import skip_without_history

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
KERNELS = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
NEW = ("params.core@1.8.0", "methods.npc@1.0.0", "topo.inverters@2.16.0")
NEW_KERNELS = {"dc_min_voltage_3l_v1_0_0.py", "stress_blocking_npc_v1_0_0.py", "np_balance_3l_v1_0_0.py"}

# KB-5: sha256 of every kernel file on main at 0ebe4ef (merge of PR #49); none may change
OLD_KERNELS = {
    "ac_three_phase_current_v1_0_0.py", "ac_three_phase_power_v1_0_0.py", "cap_esr_loss_v1_0_0.py",
    "dc_holdup_v1_0_0.py", "dc_min_voltage_2l_v1_0_0.py", "dc_precharge_v1_0_0.py", "eff_chain_v1_0_0.py",
    "eff_stage_v1_0_0.py", "filter_lc_standalone_v1_0_0.py", "loss_conduction_generic_v1_0_0.py",
    "loss_position_total_v1_0_0.py", "loss_switching_generic_v1_0_0.py", "mag_core_choice_envelope_v1_0_0.py",
    "mag_core_loss_igse_v1_0_0.py", "mag_inductor_design_v1_0_0.py", "mag_winding_loss_v1_0_0.py",
    "mod_index_v1_0_0.py", "rec_six_pulse_diode_v1_0_0.py", "rec_six_pulse_with_overlap_v1_0_0.py",
    "ripple_dc_current_2l_v1_0_0.py", "thermal_foster_network_v1_0_0.py", "wave_2l_carrier_based_v1_0_0.py",
}


def _builder():
    spec = importlib.util.spec_from_file_location("b", ROOT / "tools" / "packages" / "build_s4np_packages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pkg(ref: str) -> dict:
    path = FIX / f"{ref}.json"
    if not path.exists():
        pytest.fail(f"{ref} is not built (S4-NP)")
    return load_file(path)


def _required(pkg: dict) -> dict:
    return {f"{r['package_id']}@{r['version']}": load_file(FIX / f"{r['package_id']}@{r['version']}.json")
            for r in pkg.get("requires") or []}


def _methods() -> dict:
    return {m["method"]: m for m in _pkg("methods.npc@1.0.0")["methods"]}


def _top() -> dict:
    (top,) = _pkg("topo.inverters@2.16.0")["topologies"]
    return top


# ------------------------------------------------------------------------------------------- builder and loader
def test_the_builder_reproduces_the_committed_files():
    b = _builder()
    for ref, build in b.BUILDS.items():
        assert build() == json.loads((FIX / f"{ref}.json").read_text(encoding="utf-8")), ref


def test_the_new_versions_pass_the_loader_checks():
    for ref in ("params.core@1.8.0", "topo.inverters@2.16.0"):
        pkg = _pkg(ref)
        assert schema_errors(pkg) == [], ref
        assert semantic_errors(pkg, _required(pkg)) == [], ref
    inv = _pkg("topo.inverters@2.16.0")
    package_hashes(inv, _required(inv))
    m = _pkg("methods.npc@1.0.0")
    assert schema_errors(m) == [] and method_errors(m, _required(m)) == []


def test_params_core_1_8_0_only_adds_definitions():
    old, new = _pkg("params.core@1.7.0"), _pkg("params.core@1.8.0")
    old_defs = {d["key"]: d for d in old["definitions"]}
    new_defs = {d["key"]: d for d in new["definitions"]}
    assert all(new_defs[k] == v for k, v in old_defs.items())          # no existing definition changed
    assert new["operating_variables"] == old["operating_variables"]
    added = set(new_defs) - set(old_defs)
    assert added == {"inv.npc3l.stage.modulation", "inv.npc3l.stage.carrier_arrangement", "inv.npc3l.stage.headroom",
                     "inv.npc3l.stage.k_v_block", "inv.npc3l.stage.v_overshoot", "inv.npc3l.stage.v_dc_min",
                     "inv.npc3l.stage.v_block_req", "inv.npc3l.stage.np_ripple_pp", "port.dc_bus.dv_np_max",
                     "port.dc_bus.c_np", "port.ac_3ph.f", "pos.clamp.v_block_rated"}
    # Q3 (a): ΔV_np,max in volts on three-wire DC ports only, entered, no default
    dv = new_defs["port.dc_bus.dv_np_max"]
    assert dv["unit"] == "V" and dv["applies_to"] == ["DC_BUS_3W"] and "default" not in dv
    assert new_defs["pos.clamp.v_block_rated"]["read_through"] == {"fact": "v_block_rated", "designator": "MAX"}


def test_a_published_topology_revision_is_not_repeated():
    """Answer 1a: inv.npc3l/diode_clamped 1.0.0 stays in 2.15.0; 2.16.0 carries 1.1.0 with the same structure."""
    old, new = _pkg("topo.inverters@2.15.0"), _pkg("topo.inverters@2.16.0")
    assert [(t["key"], t["variant"], t["revision"]) for t in new["topologies"]] == [("inv.npc3l", "diode_clamped",
                                                                                     "1.1.0")]
    (o_stage,), (n_stage,) = old["object_types"], new["object_types"]
    for k in ("key", "kind", "terminals", "ports", "slots", "nets"):
        assert n_stage[k] == o_stage[k], k
    assert n_stage["parameters"][:3] == o_stage["parameters"]
    assert [p["key"] for p in n_stage["parameters"][3:]] == ["modulation", "carrier_arrangement"]
    assert new["requires"] == old["requires"]


# ------------------------------------------------------------------------------------------- rules (KB-4 static)
def test_3l_rules_are_bound_to_the_npc_position_roles():
    by_key = {c["key"]: c for c in _top()["constraints"]}
    assert set(by_key) == {"TC-04", "npc.tc04_clamp", "TC-05", "TC-08"}
    assert by_key["TC-04"]["scope_selector"]["filter"] == {"role": "CONTROLLED_SWITCH", "within": "stage"}
    assert by_key["npc.tc04_clamp"]["scope_selector"]["filter"] == {"role": "CLAMP_PATH", "within": "stage"}
    assert by_key["TC-04"]["lhs"]["args"][0] == {"param": "pos.switch.v_block_rated", "bind": "self"}
    assert by_key["npc.tc04_clamp"]["lhs"]["args"][0] == {"param": "pos.clamp.v_block_rated", "bind": "self"}
    assert all(by_key[k]["severity"] == "HARD" for k in by_key)        # TC-08 HARD: Q2 (a)
    assert by_key["TC-08"]["derived_inputs"] == ["inv.npc3l.stage.np_ripple_pp"]
    # KB-3 static: V_dc,hi is halved once, ΔV_np,max is added once (TC-03 has no halving)
    rhs = by_key["TC-04"]["rhs"]["args"]
    assert rhs[0]["op"] == "div" and rhs[0]["args"][1] == {"num": 2}
    assert rhs[1] == {"param": "port.dc_bus.dv_np_max", "bind": "stage:DC_IN"}
    analyses = {b["analysis"]: [c["method"] for c in b["candidates"]] for b in _top()["method_bindings"]}
    assert analyses == {"DC_LINK_MIN_VOLTAGE": ["dc.min_voltage_3l"], "DEVICE_VOLTAGE_STRESS": ["stress.blocking_npc"],
                        "NP_BALANCE": ["np.balance_3l"], "OUTPUT_FILTER": ["filter.lc_standalone"]}


def test_no_2l_topology_gets_a_3l_rule_or_method():
    """AC-5 (static): no inv.vsi2l revision of any shipped version names TC-04, TC-08 or a methods.npc method."""
    npc = set(_methods())
    for f in sorted(FIX.glob("topo.inverters@*.json")):
        for t in load_file(f)["topologies"]:
            if t["key"] in ("inv.npc3l", "inv.ttype3l"):     # S4-VAR (DR-081): the T-type is a 3L topology too
                continue
            assert not {c["key"] for c in t["constraints"]} & {"TC-04", "npc.tc04_clamp", "TC-08"}, f.name
            assert not {c.get("method") for b in t["method_bindings"] for c in b["candidates"]} & npc, f.name


# ------------------------------------------------------------------------------------------- methods and kernels
@pytest.mark.parametrize("ref", [(m, v["id"]) for m in ("dc.min_voltage_3l", "stress.blocking_npc", "np.balance_3l")
                                 for v in load_file(FIX / "methods.npc@1.0.0.json")["methods"][
                                     ("dc.min_voltage_3l", "stress.blocking_npc", "np.balance_3l").index(m)][
                                     "test_vectors"]], ids=lambda r: f"{r[0]}:{r[1]}")
def test_every_package_vector_passes_through_the_kernel(ref):
    m = _methods()[ref[0]]
    (vec,) = [v for v in m["test_vectors"] if v["id"] == ref[1]]
    assert run_vector(resolve_entry(m["implementation"]["entry"]), m, vec) is None


def test_tv_g04_holds_for_the_3l_stage():
    """AC-1: TV-G04-001/-002 at 415 V and TV-G04-N1 (DPWM60 refused) through dc.min_voltage_3l."""
    m = _methods()["dc.min_voltage_3l"]
    k = resolve_entry(m["implementation"]["entry"])
    r = k({"v_ll_req": [415, 415, 415], "modulation": ["SPWM", "SVPWM", "DPWM60"], "headroom": [0, 0, 0]})
    assert r.status == ("OK", "OK", "MODEL_NOT_APPLICABLE")
    assert round(r.outputs["v_dc_min"][0], 2) == 677.69 and round(r.outputs["v_dc_min"][1], 2) == 586.90


def test_new_kernels_are_frozen_and_hashed():
    """KB-5 / AC-7: each new kernel's hash is in its manifest; every kernel imports only the standard library; the
    kernel folder holds the older files and the three new ones (later tasks may add more)."""
    for m in _methods().values():
        assert m["implementation"]["source_sha256"] == source_sha256(m["implementation"]["entry"])
        assert verify_kernel(m["implementation"]) is None
    files = {f.name for f in KERNELS.glob("*.py")} - {"__init__.py"}
    assert files >= OLD_KERNELS | NEW_KERNELS           # later tasks add kernels as new files (S4-NPCW Q3 a)
    assert all(foreign_imports(KERNELS / f) == [] for f in NEW_KERNELS)
    for f in sorted(FIX.glob("methods.*@*.json")):                     # no shipped kernel changed under its version
        for m in load_file(f)["methods"]:
            assert verify_kernel(m["implementation"]) is None, (f.name, m["method"])


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def test_change_set_adds_code_only_in_the_kernels_folder():
    """AC-7 / owner answer Q5 (a): the task's own commits (subject ``S4-NP: …``) touch nothing under ``migrations/``
    or ``contracts/``, and under ``src/`` only add new files in the method-kernels folder."""
    if shutil.which("git") is None:
        skip_without_history("git is not installed here")
    try:
        shallow = _git("rev-parse", "--is-shallow-repository").strip() == "true"
    except subprocess.CalledProcessError as e:
        if "not a git repository" in (e.stderr or ""):
            skip_without_history("not a git checkout (e.g. a git-archive copy)")
        raise
    commits = _git("log", "--no-merges", "--format=%H", "--grep=^S4-NP:", "HEAD").split()
    if shallow:
        cut = set(Path(_git("rev-parse", "--git-path", "shallow").strip()).read_text().split())
        if not commits or cut & set(commits):
            skip_without_history("shallow checkout without the complete S4-NP history")
    if not commits:
        skip_without_history("no commit with subject 'S4-NP:' yet (working tree before the first commit)")
    for c in commits:
        changes = _git("diff-tree", "--no-commit-id", "--name-status", "-r", "-m", c).splitlines()
        for line in changes:
            status, path = line.split("\t", 1)
            assert not path.startswith(("migrations/", "contracts/")), (c, path)
            if path.startswith("src/"):
                assert status == "A" and Path(path).name in NEW_KERNELS, (c, status, path)


def test_kernel_hashes_are_recorded_for_review():
    """The three kernel hashes, for the review record (RESULT_r1)."""
    got = {f: hashlib.sha256((KERNELS / f).read_bytes()).hexdigest() for f in NEW_KERNELS}
    by_entry = {m["implementation"]["entry"].split(":")[0].rsplit(".", 1)[1] + ".py": m["implementation"]["source_sha256"]
                for m in _methods().values()}
    assert got == by_entry
