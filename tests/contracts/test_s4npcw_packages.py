"""S4-NPCW (DR-079, PROPOSED): device currents, losses, junction temperatures and DC-link ripple of the diode-clamped
NPC as packages (owner answers Q1–Q7 (a) of 2026-12-14 01:49 IST). No database.

Known bug types KB-5 (a changed kernel file under an existing version), the static half of KB-4 (rules bound to the
right position roles), AC-7 (kernels frozen, standard library only; new code only as new kernel files, Q3 (a)), the
package vectors through the kernels, the builder reproducing the files, and the physics the card named: outer
switches carry more conduction loss than inner ones at pf near 1, the clamps carry more as m falls, switching at
V_dc/2, and no 2-level topology or method touched.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from peep.analysis.methods import resolve_entry, source_sha256, verify_kernel
from peep.analysis.methods.base import foreign_imports
from peep.analysis.methods.catalogue import run_vector, vector_inputs
from peep.analysis.methods.catalogue import semantic_errors as method_errors
from peep.knowledge.loader import load_file, package_hashes, schema_errors, semantic_errors

from ._history import skip_without_history

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
KERNELS = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
NEW = ("params.core@1.9.0", "methods.npc@1.1.0", "topo.inverters@2.17.0")
NEW_KERNELS = {"wave_npc3l_carrier_based_v1_0_0.py", "loss_conduction_npc3l_v1_0_0.py",
               "loss_switching_npc3l_v1_0_0.py", "loss_position_total_npc3l_v1_0_0.py",
               "thermal_foster_network_npc3l_v1_0_0.py", "ripple_dc_current_3l_v1_0_0.py"}
METHODS = ("wave.npc3l_carrier_based", "loss.conduction_npc3l", "loss.switching_npc3l", "loss.position_total_npc3l",
           "thermal.foster_network_npc3l", "ripple.dc_current_3l")
# KB-5: sha256 of the kernel files on main at 2cf1211 (merge of PR #51) are checked through verify_kernel below


def _builder():
    spec = importlib.util.spec_from_file_location("b", ROOT / "tools" / "packages" / "build_s4npcw_packages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pkg(ref: str) -> dict:
    path = FIX / f"{ref}.json"
    if not path.exists():
        pytest.fail(f"{ref} is not built (S4-NPCW)")
    return load_file(path)


def _required(pkg: dict) -> dict:
    return {f"{r['package_id']}@{r['version']}": load_file(FIX / f"{r['package_id']}@{r['version']}.json")
            for r in pkg.get("requires") or []}


def _methods() -> dict:
    return {m["method"]: m for m in _pkg("methods.npc@1.1.0")["methods"]}


def _top() -> dict:
    (top,) = _pkg("topo.inverters@2.17.0")["topologies"]
    return top


def _kernel(method: str):
    return resolve_entry(_methods()[method]["implementation"]["entry"])


# ------------------------------------------------------------------------------------------- builder and loader
def test_the_builder_reproduces_the_committed_files():
    b = _builder()
    assert tuple(b.BUILDS) == NEW
    for ref, build in b.BUILDS.items():
        assert build() == json.loads((FIX / f"{ref}.json").read_text(encoding="utf-8")), ref


def test_the_new_versions_pass_the_loader_checks():
    for ref in ("params.core@1.9.0", "topo.inverters@2.17.0"):
        pkg = _pkg(ref)
        assert schema_errors(pkg) == [], ref
        assert semantic_errors(pkg, _required(pkg)) == [], ref
    inv = _pkg("topo.inverters@2.17.0")
    package_hashes(inv, _required(inv))
    m = _pkg("methods.npc@1.1.0")
    assert schema_errors(m) == [] and method_errors(m, _required(m)) == []


def test_params_core_1_9_0_only_adds_definitions():
    old, new = _pkg("params.core@1.8.0"), _pkg("params.core@1.9.0")
    old_defs = {d["key"]: d for d in old["definitions"]}
    new_defs = {d["key"]: d for d in new["definitions"]}
    assert all(new_defs[k] == v for k, v in old_defs.items())          # no existing definition changed
    assert new["operating_variables"] == old["operating_variables"]
    added = set(new_defs) - set(old_defs)
    stage = {f"inv.npc3l.stage.{k}" for k in ("f_sw", "t_amb", "r_th_ha", "t_heatsink", "t_j_margin", "p_semis")}
    clamp = {f"pos.clamp.{k}" for k in ("t_j", "t_case", "n_parallel", "i_avg", "i_rms", "p_cond", "p_rr", "p_d",
                                        "p_loss", "k_v_err", "r_th_jc", "r_th_ch", "t_j_max")}
    assert added == stage | clamp | {"port.dc_bus.i_ripple_top_rms", "port.dc_bus.i_ripple_bot_rms"}
    assert all(new_defs[k]["applies_to"] == ["pos.clamp"] for k in clamp)
    assert new_defs["pos.clamp.t_j_max"]["read_through"] == {"fact": "t_j_max", "designator": "MAX"}
    assert new_defs["pos.clamp.n_parallel"]["read_through"] == {"assignment": "multiplicity"}


def test_methods_npc_1_1_0_holds_only_the_six_new_methods():
    """A method key@version is defined once (Q3 a): 1.0.0's three methods stay in methods.npc 1.0.0."""
    assert tuple(_methods()) == METHODS
    old = {m["method"] for m in _pkg("methods.npc@1.0.0")["methods"]}
    assert not old & set(METHODS)
    assert all(m["version"] == "1.0.0" and m["status"] == "DRAFT" for m in _methods().values())


def test_the_topology_revision_keeps_the_structure_of_1_1_0():
    """Q6 (a): inv.npc3l/diode_clamped 1.1.0 stays in 2.16.0; 2.17.0 carries 1.2.0 with the same structure."""
    old, new = _pkg("topo.inverters@2.16.0"), _pkg("topo.inverters@2.17.0")
    assert [(t["key"], t["variant"], t["revision"]) for t in new["topologies"]] == [("inv.npc3l", "diode_clamped",
                                                                                     "1.2.0")]
    assert new["object_types"] == old["object_types"] and new["requires"] == old["requires"]
    (o,), (n,) = old["topologies"], new["topologies"]
    assert {k: v for k, v in n.items() if k not in ("revision", "constraints", "method_bindings")} == \
           {k: v for k, v in o.items() if k not in ("revision", "constraints", "method_bindings")}
    assert n["constraints"][:len(o["constraints"])] == o["constraints"]
    assert n["method_bindings"][-len(o["method_bindings"]):] == o["method_bindings"]


# ------------------------------------------------------------------------------------------- rules (KB-4 static)
def test_tj_rules_and_tc06_are_bound_to_the_npc_roles():
    by_key = {c["key"]: c for c in _top()["constraints"]}
    assert set(by_key) == {"TC-04", "npc.tc04_clamp", "TC-05", "TC-08", "thermal.tj_limit_t", "thermal.tj_limit_d",
                           "npc.tj_limit_clamp", "TC-06"}
    for key, role, lhs, tmax in (("thermal.tj_limit_t", "CONTROLLED_SWITCH", "pos.switch.t_j", "pos.switch.t_j_max"),
                                 ("thermal.tj_limit_d", "CONTROLLED_SWITCH", "pos.switch.t_j_diode",
                                  "pos.switch.t_j_max"),
                                 ("npc.tj_limit_clamp", "CLAMP_PATH", "pos.clamp.t_j", "pos.clamp.t_j_max")):
        r = by_key[key]
        assert r["scope_selector"]["filter"] == {"role": role, "within": "stage"}, key
        assert r["lhs"] == {"param": lhs, "bind": "self"} and r["comparator"] == "LE", key
        assert r["rhs"]["args"] == [{"param": tmax, "bind": "self"},
                                    {"param": "inv.npc3l.stage.t_j_margin", "bind": "stage"}], key
        assert r["severity"] == "HARD" and r["context_mode"] == "EACH_CONTEXT", key
    tc06 = by_key["TC-06"]
    assert tc06["kind"] == "STRUCTURAL" and tc06["scope_selector"]["filter"] == {"type": "cell.npc3l"}
    counts = [(a["args"][0]["args"][0]["filter"]["role"], a["args"][1]["num"]) for a in tc06["predicate"]["args"]]
    assert counts == [("CONTROLLED_SWITCH", 4), ("CLAMP_PATH", 2)]


def test_the_six_methods_are_bound_to_the_f12_analyses():
    analyses = {b["analysis"]: ([c["method"] for c in b["candidates"]], b["required"])
                for b in _top()["method_bindings"]}
    (old,) = _pkg("topo.inverters@2.16.0")["topologies"]
    kept = {b["analysis"]: ([c["method"] for c in b["candidates"]], b["required"]) for b in old["method_bindings"]}
    assert analyses == kept | {
        "DEVICE_CURRENT_WAVEFORMS": (["wave.npc3l_carrier_based"], True),
        "CONDUCTION_LOSS": (["loss.conduction_npc3l"], True), "SWITCHING_LOSS": (["loss.switching_npc3l"], True),
        "DEVICE_LOSS_TOTALS": (["loss.position_total_npc3l"], False),
        "JUNCTION_TEMPERATURE": (["thermal.foster_network_npc3l"], False),
        "DC_LINK_RIPPLE_CURRENT": (["ripple.dc_current_3l"], False)}


def test_no_2l_topology_gets_an_npc_rule_or_method():
    """AC-5 (static): no inv.vsi2l revision of any shipped version names an NPC rule or a methods.npc 1.1.0 method."""
    for f in sorted(FIX.glob("topo.inverters@*.json")):
        for t in load_file(f)["topologies"]:
            if t["key"] == "inv.npc3l":
                continue
            assert not {c["key"] for c in t["constraints"]} & {"npc.tj_limit_clamp"}, f.name
            assert not {c.get("method") for b in t["method_bindings"] for c in b["candidates"]} & set(METHODS), f.name


# ------------------------------------------------------------------------------------------- SG-ET
def test_the_thermal_method_owns_sg_et_with_30_unknowns():
    m = _methods()
    sg = m["thermal.foster_network_npc3l"]["solver_group"]
    two_l = load_file(FIX / "methods.thermal@1.0.0.json")["methods"][0]["solver_group"]
    assert {k: v for k, v in sg.items() if k not in ("unknowns", "sources")} == \
           {k: v for k, v in two_l.items() if k not in ("unknowns", "sources")}
    assert len(sg["unknowns"]) == len(set(sg["unknowns"])) == 30
    coupled_out = {o["name"] for o in m["thermal.foster_network_npc3l"]["outputs"] if o.get("coupling") == "SG-ET"}
    assert coupled_out == set(sg["unknowns"])
    for name in ("loss.conduction_npc3l", "loss.switching_npc3l"):
        assert {i["name"] for i in m[name]["inputs"] if i.get("coupling") == "SG-ET"} == set(sg["unknowns"]), name
    assert len([o for o in m["loss.position_total_npc3l"]["outputs"] if o.get("coupling") == "SG-ET"]) == 30


# ------------------------------------------------------------------------------------------- methods and kernels
@pytest.mark.parametrize("ref", [(m["method"], v["id"]) for m in load_file(FIX / "methods.npc@1.1.0.json")["methods"]
                                 for v in m["test_vectors"]], ids=lambda r: f"{r[0]}:{r[1]}")
def test_every_package_vector_passes_through_the_kernel(ref):
    m = _methods()[ref[0]]
    (vec,) = [v for v in m["test_vectors"] if v["id"] == ref[1]]
    assert run_vector(resolve_entry(m["implementation"]["entry"]), m, vec) is None


def test_new_kernels_are_frozen_and_hashed():
    """KB-5 / AC-7: each new kernel's hash is in its manifest; it imports only the standard library; no shipped
    kernel changed under its version."""
    for m in _methods().values():
        assert m["implementation"]["source_sha256"] == source_sha256(m["implementation"]["entry"])
        assert verify_kernel(m["implementation"]) is None
    files = {f.name for f in KERNELS.glob("*.py")} - {"__init__.py"}
    assert files >= NEW_KERNELS
    assert all(foreign_imports(KERNELS / f) == [] for f in NEW_KERNELS)
    for f in sorted(FIX.glob("methods.*@*.json")):
        for m in load_file(f)["methods"]:
            assert verify_kernel(m["implementation"]) is None, (f.name, m["method"])


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def test_change_set_adds_code_only_as_new_kernel_files():
    """AC-7 / Q3 (a): the task's own commits (subject ``S4-NPCW: …``) touch nothing under ``migrations/`` or
    ``contracts/``, and under ``src/`` only add the six new kernel files."""
    if shutil.which("git") is None:
        skip_without_history("git is not installed here")
    try:
        shallow = _git("rev-parse", "--is-shallow-repository").strip() == "true"
    except subprocess.CalledProcessError as e:
        if "not a git repository" in (e.stderr or ""):
            skip_without_history("not a git checkout (e.g. a git-archive copy)")
        raise
    commits = _git("log", "--no-merges", "--format=%H", "--grep=^S4-NPCW:", "HEAD").split()
    if shallow:
        cut = set(Path(_git("rev-parse", "--git-path", "shallow").strip()).read_text().split())
        if not commits or cut & set(commits):
            skip_without_history("shallow checkout without the complete S4-NPCW history")
    if not commits:
        skip_without_history("no commit with subject 'S4-NPCW:' yet (working tree before the first commit)")
    for c in commits:
        for line in _git("diff-tree", "--no-commit-id", "--name-status", "-r", "-m", c).splitlines():
            status, path = line.split("\t", 1)
            assert not path.startswith(("migrations/", "contracts/")), (c, path)
            if path.startswith("src/"):
                assert status == "A" and Path(path).name in NEW_KERNELS, (c, status, path)


def test_kernel_hashes_are_recorded_for_review():
    got = {f: hashlib.sha256((KERNELS / f).read_bytes()).hexdigest() for f in NEW_KERNELS}
    by_entry = {m["implementation"]["entry"].split(":")[0].rsplit(".", 1)[1] + ".py": m["implementation"]["source_sha256"]
                for m in _methods().values()}
    assert got == by_entry


# ------------------------------------------------------------------------------------------- physics (card tests)
def _op(**kw):
    base = {"p": 1e5, "v_ll": 415.0, "pf": 0.99, "v_dc": 700.0, "modulation": "SPWM", "carrier": "PD"}
    return {k: [v] for k, v in (base | kw).items()}


def _wave(**kw):
    r = _kernel("wave.npc3l_carrier_based")(_op(**kw))
    assert r.status == ("OK",)
    return {k: v[0] for k, v in r.outputs.items()}


def _conduction(**kw):
    m = _methods()["loss.conduction_npc3l"]
    vec = {"id": "x", "inputs": {k: v[0] for k, v in _op(**kw).items()} | _builder()._device_vector_inputs(
        {"v_ce": "FIX_VCE", "v_f": "FIX_VF", "t_j": 125.0, "t_jd": 125.0, "n": 1},
        {"v_f": "FIX_VF", "t_j": 125.0, "n": 1}), "expect": {"outputs": {}}}
    r = _kernel("loss.conduction_npc3l")(vector_inputs(m, vec))
    assert r.status == ("OK",)
    return {k: v[0] for k, v in r.outputs.items()}


def test_outer_switches_carry_more_conduction_loss_than_inner_at_pf_near_1():
    p = _conduction(pf=0.99)
    for ph in "abc":
        assert p[f"p_cond_t_{ph}_s1"] < p[f"p_cond_t_{ph}_s2"]       # S2 conducts the whole positive half
        assert p[f"p_cond_t_{ph}_s4"] < p[f"p_cond_t_{ph}_s3"]
        assert p[f"p_cond_t_{ph}_s1"] > p[f"p_cond_{ph}_dc1"]          # at m ≈ 0.97 the outer one leads the clamp
        assert p[f"p_cond_d_{ph}_s1"] < 0.05 * p[f"p_cond_t_{ph}_s1"]  # pf ≈ 1: the co-packed diode barely conducts


def test_the_clamps_carry_more_as_the_modulation_index_falls():
    hi, lo = _wave(v_ll=415.0), _wave(v_ll=230.0, p=5.54e4)          # the same current, m 0.97 → 0.54
    assert lo["i_avg_a_dc1"] > hi["i_avg_a_dc1"]
    assert lo["i_avg_t_a_s1"] < hi["i_avg_t_a_s1"]
    # outer + clamp = inner transistor (S2 carries the positive half of the current through S1 or Dc1)
    for w in (hi, lo):
        assert w["i_avg_t_a_s1"] + w["i_avg_a_dc1"] == pytest.approx(w["i_avg_t_a_s2"], rel=1e-9)


def test_switching_loss_scales_with_half_the_dc_bus():
    """The commutated voltage is V_dc/2: with k_v = 1 and the current held, P_sw is linear in V_dc."""
    m = _methods()["loss.switching_npc3l"]
    dev = _builder()._device_vector_inputs(
        {"e_sw": "FIX_ESW", "e_rr": "FIX_ERR", "k_v": 1.0, "k_vd": 1.0, "t_j": 125.0, "t_jd": 125.0, "n": 1},
        {"e_rr": "FIX_ERR", "k_vd": 1.0, "t_j": 125.0, "n": 1})
    out = []
    for v_dc, v_ll in ((700.0, 415.0), (800.0, 415.0 * 8 / 7)):      # the same m, the same current
        vec = {"id": "x", "inputs": {"p": 1e5 * 8 / 7 if v_dc == 800 else 1e5, "v_ll": v_ll, "pf": 0.9, "v_dc": v_dc,
                                     "f_sw": 1e4, "modulation": "SPWM", "carrier": "PD"} | dev,
               "expect": {"outputs": {}}}
        r = _kernel("loss.switching_npc3l")(vector_inputs(m, vec))
        assert r.status == ("OK",)
        out.append(r.outputs["p_sw_t_a_s1"][0])
    assert out[1] / out[0] == pytest.approx(8 / 7, rel=1e-9)
    i_pk = math.sqrt(2) * 1e5 / (math.sqrt(3) * 415 * 0.9)
    assert out[0] == pytest.approx(1e4 * (350 / 600) * 2e-4 * i_pk * 1.9 / (2 * math.pi), rel=2e-3)
