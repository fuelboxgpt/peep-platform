"""S4-NPCW-FIX (PR-S4ST-001, owner Q-1 a; pre-build answers A a, B a of 2026-12-15): the NPC switching and recovery
losses at the upper DC voltage, as packages. No database.

KB-4 (an older package version or kernel 1.0.0 changed) is checked byte for byte against the files on ``main`` at
``0ce6a56``; the static half of KB-1/KB-2 (which definition each DC-voltage input reads: review plant 42 and its
mirror); the new topology revision binding the new method version and the 1.2.0 revision still resolving the old one
(owner answer A); the package vectors through the frozen kernel (acceptance 5, the worksheet vector at
V_dc,hi ≠ V_dc,lo); the builder reproducing the files; and, for KB-5, that no input of any S4 method shares its
definition and binding with another input of the same method (review plant 43).
"""

from __future__ import annotations

import copy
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
from peep.analysis.plan import in_range
from peep.knowledge.loader import load_file, package_hashes, schema_errors, semantic_errors

from ._history import skip_without_history

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
KERNELS = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
NEW = ("methods.npc@1.3.0", "topo.inverters@2.20.0")
METHOD, VERSION = "loss.switching_npc3l", "2.0.0"          # builder proposal S4NPCWFIX-N-01 (the version number)
NEW_KERNEL = "loss_switching_npc3l_v2_0_0.py"
OLD_KERNEL = "loss_switching_npc3l_v1_0_0.py"
STAGE = "inv.npc3l.stage"
DC_IN = "port:DC_IN"
S4_METHOD_PACKAGES = ("methods.npc@1.0.0", "methods.npc@1.1.0", "methods.npc@1.2.0", "methods.npc@1.3.0",
                      "methods.rectifier@1.1.0", "methods.battery@1.0.0", "methods.dcdc@1.0.0")

# KB-4: sha256 of the published files on main at 0ce6a56 (PR #71); none of them may change
PUBLISHED = {
    "methods.npc@1.0.0": "6e648cca5761d2f9c93c7ba0b384cb6a66841e20c26bd97ff72c68dac771a957",
    "methods.npc@1.1.0": "6b27fc7bd4dd23ba53eeb96b19d41b3ce0b96a869122601eba61190dd50e1dc7",
    "methods.npc@1.2.0": "f1f4fc625b66b183ccfedddcbfe55c4e1d6a1af1d48fb9a5742484f0ac0cdd1b",
    "params.core@1.0.0": "0195dfe187662147a31b85132d658e11231a5ecf3d972a286d7ef9222ee495ae",
    "params.core@1.1.0": "55e2e7da9c7317878d3787c5ceae1e5121cf6de952f267c7d5937399e89fcd22",
    "params.core@1.2.0": "c8abe64486426d4109525415e3ffecd00567e89b3ceca0f0f099cab63c891b7f",
    "params.core@1.3.0": "ae71ab0ccf550db28412feae80787100f166687377a180ae457dd82894ecf46f",
    "params.core@1.4.0": "a16640a33e5235faa5cf689a21b55b19914f03e322f4564697ae4a90ff6e1644",
    "params.core@1.5.0": "5eb4918e04b09bdaf6cd212379e708a78d92e0b540a32395b6b8661bf0dfbe9b",
    "params.core@1.6.0": "6eb79473430d8535c23bd958a5a9f67b704663ee96ae7951044b5ddf8de0257e",
    "params.core@1.7.0": "93d538d9c9a47228bf1ee263a9eb0a207c58ed06489630d347e163a0622844a6",
    "params.core@1.8.0": "11ec456366b885cf8939e864921e74601767e073e30f74411d6bd641463b3faa",
    "params.core@1.9.0": "5fe3c9b8b6f0424bd35b8f6cd468ef1f8e69e9d862b5407a6bb5740727399e18",
    "params.core@1.10.0": "79fba8efead47d620f33e3a9001d49af52f12ad0f385bb27baaa8af29ca2a154",
    "params.core@1.11.0": "8ceef03c92c1ea318c64f2d6212579a7e427f746b08236f53e957a2132865d4f",
    "params.core@1.12.0": "1ff87c90c40884a49d0a33f9dab6822a6e7df433f33bb538afe6439796253c83",
    "params.core@1.13.0": "82414727aa74831b3d6bce321eda5550c8a389099d992f5e3ae8ccfadc1ce337",
    "params.core@1.14.0": "c5703d7a3c5a477a531f99ac2616a02be11aff71aca95bb286d48cbe87bfd239",
    "topo.inverters@2.3.0": "9cb2dd13fe23733f5058d23f44635d4ae8992fe25ef23550ed54e829323decc9",
    "topo.inverters@2.4.0": "5d13f4204eccaa125ace18484efa04105bccb0a8f6be5088b5184b191b037dac",
    "topo.inverters@2.5.0": "34ff5190efe47908474f67b70cf3f95a62a3b625c6cf1ffa1bf4e9e29dde9fa5",
    "topo.inverters@2.6.0": "ce90a945f5a3e2dcb2bcfa1fe8e694870d202c33c82aed40b63d5c8bc77aefe1",
    "topo.inverters@2.7.0": "d2781c9fde91358f94b307ebaffcd43b1e5bcb327d1aa03afc9c4edea856a392",
    "topo.inverters@2.10.0": "41f99accb4440f900b756396ceed448528e0417840638cdfa00849643b155ac4",
    "topo.inverters@2.11.0": "07db4ca14a71a2ceb1056d82dba2f0153f58342bc436857c9dc778327b7d82c0",
    "topo.inverters@2.12.0": "ac9a3cc24761eafc7c4794bae117a4f68d4ee8e26dad1a7013bb469d46bc2846",
    "topo.inverters@2.13.0": "986325230e4c68cf51bc821f41b1c71873cd07366c5066ae2525de7b8ed5dbc4",
    "topo.inverters@2.14.0": "3aa762cf149fd411ddfdaa121baf56fd1bf75eb4622946087925bf2f054cca97",
    "topo.inverters@2.15.0": "2f59a8b293b3a0fc4be5adff9dd8dabff1603caba55f5e614d15d236b51288c6",
    "topo.inverters@2.16.0": "5a6372a7e7df957ae69a18aaf96943fd19fb188927d5956be226356cc42cd42e",
    "topo.inverters@2.17.0": "f8e5b97e012309fdb4ecd50e2aa83c470a24695c062cd1a528ebca1c169c4084",
    "topo.inverters@2.18.0": "95f4ec3104be0cb26ae6d6b4aab5b5e0445f4c6dd9ab7093165ed34a5124cbe5",
    "topo.inverters@2.19.0": "401059d165a6f6fa346195e91c247a9644c917fe3b1fcdce11e4b34e07c39e48",
}
KERNEL_1_0_0_SHA = "d9bfe4af1249e3fa169065dc69920f7726a2b4684fa23a0e1c6d5652c3eaca11"


def _builder():
    path = ROOT / "tools" / "packages" / "build_s4npcwfix_packages.py"
    if not path.exists():
        pytest.fail("tools/packages/build_s4npcwfix_packages.py is not written yet (S4-NPCW-FIX)")
    spec = importlib.util.spec_from_file_location("b", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pkg(ref: str) -> dict:
    path = FIX / f"{ref}.json"
    if not path.exists():
        pytest.fail(f"{ref} is not built (S4-NPCW-FIX)")
    return load_file(path)


def _required(pkg: dict) -> dict:
    return {f"{r['package_id']}@{r['version']}": load_file(FIX / f"{r['package_id']}@{r['version']}.json")
            for r in pkg.get("requires") or []}


def _new() -> dict:
    (m,) = _pkg("methods.npc@1.3.0")["methods"]
    return m


def _old() -> dict:
    (m,) = [m for m in _pkg("methods.npc@1.1.0")["methods"] if m["method"] == METHOD]
    return m


def _npc(ref: str) -> dict:
    (top,) = [t for t in _pkg(ref)["topologies"] if (t["key"], t["variant"]) == ("inv.npc3l", "diode_clamped")]
    return top


def _binding(top: dict, analysis: str) -> dict:
    (b,) = [b for b in top["method_bindings"] if b["analysis"] == analysis]
    return b


# ------------------------------------------------------------------------------------------- KB-4: nothing old changes
@pytest.mark.parametrize("ref", sorted(PUBLISHED))
def test_kb4_every_published_npc_inverter_and_core_version_is_byte_identical(ref):
    assert hashlib.sha256((FIX / f"{ref}.json").read_bytes()).hexdigest() == PUBLISHED[ref], ref


def test_kb4_kernel_1_0_0_is_byte_identical_and_still_named_by_methods_npc_1_1_0():
    assert hashlib.sha256((KERNELS / OLD_KERNEL).read_bytes()).hexdigest() == KERNEL_1_0_0_SHA
    assert _old()["implementation"]["source_sha256"] == KERNEL_1_0_0_SHA
    assert verify_kernel(_old()["implementation"]) is None


def test_kb4_params_core_is_not_versioned_by_this_task():
    """The brief: params.core unchanged unless a definition is missing; port.dc_bus.v_dc_hi already exists for the
    three-wire DC bus in the version methods.npc 1.1.0 requires."""
    assert not (FIX / "params.core@1.15.0.json").exists()
    core = {d["key"]: d for d in _pkg("params.core@1.9.0")["definitions"]}
    assert "DC_BUS_3W" in core["port.dc_bus.v_dc_hi"]["applies_to"]
    assert core["port.dc_bus.v_dc_hi"]["unit"] == core["port.dc_bus.v_dc_lo"]["unit"] == "V"


# ------------------------------------------------------------------------------------------- builder and loader
def test_the_builder_reproduces_the_committed_files_and_builds_only_the_new_versions():
    b = _builder()
    assert tuple(b.BUILDS) == NEW
    for ref, build in b.BUILDS.items():
        assert build() == json.loads((FIX / f"{ref}.json").read_text(encoding="utf-8")), ref


def test_the_new_versions_pass_the_loader_checks_and_are_labelled_fixture():
    from peep.knowledge.shipped import is_fixture
    m = _pkg("methods.npc@1.3.0")
    assert schema_errors(m) == [] and method_errors(m, _required(m)) == []
    top = _pkg("topo.inverters@2.20.0")
    assert schema_errors(top) == [] and semantic_errors(top, _required(top)) == []
    package_hashes(top, _required(top))
    assert is_fixture(top["label"]) and is_fixture(m["label"])
    assert "S4-NPCW-FIX" in m["label"] and "S4-NPCW-FIX" in top["label"]


# ------------------------------------------------------------------------------------------- the new method version
def test_methods_npc_1_3_0_holds_only_the_new_switching_method():
    pkg = _pkg("methods.npc@1.3.0")
    assert [(m["method"], m["version"], m["applies_to"]) for m in pkg["methods"]] == [
        (METHOD, VERSION, {"object_type": STAGE})]
    assert pkg["requires"] == [{"package_id": "params.core", "version": "1.9.0"}]
    assert _new()["status"] == "DRAFT"


def test_kb1_kb2_the_commutation_voltage_reads_v_dc_hi_and_the_operating_point_v_dc_lo():
    """Plant 42 (every DC voltage read from V_dc,hi) and its mirror (the commutation voltage read from V_dc,lo), static
    half: the input names and their definitions, written out by hand."""
    ins = {i["name"]: i for i in _new()["inputs"]}
    assert (ins["v_dc"]["definition"], ins["v_dc"]["bind"]) == ("port.dc_bus.v_dc_lo", DC_IN)
    assert (ins["v_dc_comm"]["definition"], ins["v_dc_comm"]["bind"]) == ("port.dc_bus.v_dc_hi", DC_IN)
    assert ins["v_dc_comm"]["unit"] == "V" and ins["v_dc_comm"]["required"] is True
    dc = [i for i in _new()["inputs"] if (i.get("definition") or "").startswith("port.dc_bus.")]
    assert sorted(i["name"] for i in dc) == ["v_dc", "v_dc_comm"]


def test_the_new_method_is_1_0_0_plus_the_commutation_input_and_nothing_else_changes():
    new, old = copy.deepcopy(_new()), copy.deepcopy(_old())
    names = [i["name"] for i in new["inputs"]]
    assert names.index("v_dc_comm") == names.index("f_sw") + 1
    assert [i for i in new["inputs"] if i["name"] != "v_dc_comm"] == old["inputs"]
    assert new["outputs"] == old["outputs"]
    for k in ("kind", "fidelity", "axis", "numerical_policy", "errors", "vector_curves", "status"):
        assert new[k] == old[k], k
    assert new["implementation"]["entry"] == f"peep.analysis.methods.kernels.{NEW_KERNEL[:-3]}:compute"


def test_the_assumptions_say_which_dc_voltage_is_used_for_what():
    text = " ".join(_new()["assumptions"])
    assert "V_dc,lo" in text and "V_dc,hi" in text
    assert "modulation index" in text and "commutat" in text
    assert "V_dc/2" not in text.replace("V_dc,hi/2", "")          # no unqualified V_dc/2 left from 1.0.0


def test_the_new_kernel_is_frozen_hashed_and_standard_library_only():
    impl = _new()["implementation"]
    assert impl["source_sha256"] == source_sha256(impl["entry"]) == \
        hashlib.sha256((KERNELS / NEW_KERNEL).read_bytes()).hexdigest()
    assert verify_kernel(impl) is None
    assert foreign_imports(KERNELS / NEW_KERNEL) == []
    for f in sorted(FIX.glob("methods.*@*.json")):
        for m in load_file(f)["methods"]:
            assert verify_kernel(m["implementation"]) is None, (f.name, m["method"])


@pytest.mark.parametrize("vid", [v["id"] for v in load_file(FIX / "methods.npc@1.3.0.json")["methods"][0]["test_vectors"]]
                         if (FIX / "methods.npc@1.3.0.json").exists() else ["not-built"])
def test_every_package_vector_passes_through_the_kernel(vid):
    m = _new()
    (vec,) = [v for v in m["test_vectors"] if v["id"] == vid]
    assert run_vector(resolve_entry(m["implementation"]["entry"]), m, vec) is None


def test_the_independent_simulation_vector_has_the_upper_voltage_above_the_lower():
    """Acceptance 5: at least one INDEPENDENT vector from the time-domain simulation with V_dc,hi > V_dc,lo."""
    sims = [v for v in _new()["test_vectors"] if v["source"].startswith("INDEPENDENT")
            and v["inputs"]["v_dc_comm"] > v["inputs"]["v_dc"]]
    assert sims and all(v.get("tolerance_abs") for v in sims)


def _kernel_p_sw(v_dc, v_dc_comm, pf=0.9, k_v=1.0, k_vd=1.0):
    m = _new()
    dev = {}
    for ph in "abc":
        for s in ("s1", "s2", "s3", "s4"):
            dev |= {f"e_sw_{ph}_{s}": "FIX_ESW", f"e_rr_{ph}_{s}": "FIX_ERR", f"k_v_{ph}_{s}": k_v,
                    f"k_vd_{ph}_{s}": k_vd, f"t_j_{ph}_{s}": 125.0, f"t_jd_{ph}_{s}": 125.0, f"n_{ph}_{s}": 1}
        for c in ("dc1", "dc2"):
            dev |= {f"e_rr_{ph}_{c}": "FIX_ERR", f"k_vd_{ph}_{c}": k_vd, f"t_j_{ph}_{c}": 125.0, f"n_{ph}_{c}": 1}
    vec = {"id": "x", "inputs": {"p": 1e5, "v_ll": 415.0, "pf": pf, "v_dc": v_dc, "v_dc_comm": v_dc_comm, "f_sw": 1e4,
                                 "modulation": "SPWM", "carrier": "PD"} | dev, "expect": {"outputs": {}}}
    r = resolve_entry(m["implementation"]["entry"])(vector_inputs(m, vec))
    return r


def test_the_switching_loss_follows_the_commutation_voltage_and_not_the_lower_one():
    """With k_v = 1 and the current held, P_sw is linear in V_dc,hi and independent of V_dc,lo (by hand: the
    commutation set depends only on the signs of u and i)."""
    a, b, c = _kernel_p_sw(700.0, 800.0), _kernel_p_sw(700.0, 700.0), _kernel_p_sw(720.0, 800.0)
    assert a.status == b.status == c.status == ("OK",)
    assert a.outputs["p_sw_t_a_s1"][0] / b.outputs["p_sw_t_a_s1"][0] == pytest.approx(8 / 7, rel=1e-12)
    assert a.outputs["p_rr_a_dc1"][0] / b.outputs["p_rr_a_dc1"][0] == pytest.approx(8 / 7, rel=1e-12)
    assert c.outputs["p_sw_t_a_s1"][0] == pytest.approx(a.outputs["p_sw_t_a_s1"][0], rel=1e-12)
    i_pk = math.sqrt(2) * 1e5 / (math.sqrt(3) * 415 * 0.9)
    assert a.outputs["p_sw_t_a_s1"][0] == pytest.approx(1e4 * (400 / 600) * 2e-4 * i_pk * 1.9 / (2 * math.pi),
                                                        rel=1.5e-3)


def test_the_voltage_exponents_scale_the_commutated_voltage():
    """D.8 with k ≠ 1 (every FIXTURE device has k = 1; planted-bug check, plant 9): by hand, P_sw,T1 scales with
    (400/600)^k_v and P_rr,Dc1 with (400/600)^k_v,rr against the same kernel at k = 1."""
    one, k = _kernel_p_sw(700.0, 800.0), _kernel_p_sw(700.0, 800.0, k_v=1.4, k_vd=0.8)
    assert one.status == k.status == ("OK",)
    assert k.outputs["p_sw_t_a_s1"][0] == pytest.approx(one.outputs["p_sw_t_a_s1"][0] * (400 / 600) ** 0.4, rel=1e-12)
    assert k.outputs["p_rr_a_dc1"][0] == pytest.approx(one.outputs["p_rr_a_dc1"][0] * (400 / 600) ** -0.2, rel=1e-12)


def test_an_upper_voltage_below_the_lower_one_is_refused():
    r = _kernel_p_sw(700.0, 650.0)
    assert r.status == ("PARAM_RANGE_VIOLATION",) and "V_dc,hi" in (r.notes[0] or "")


def test_the_kernel_without_a_commutation_voltage_is_unknown_never_defaulted():
    m = _new()
    (vec,) = [v for v in m["test_vectors"] if v["expect"].get("status") == "UNKNOWN_INPUT"
              and v["inputs"].get("v_dc_comm", 0) is None]
    assert run_vector(resolve_entry(m["implementation"]["entry"]), m, vec) is None


# ------------------------------------------------------------------------------------------- the topology revision
def test_2_20_0_holds_npc_1_3_0_only_which_is_1_2_0_with_the_new_switching_binding():
    new, old = _pkg("topo.inverters@2.20.0"), _pkg("topo.inverters@2.17.0")
    assert [(t["key"], t["variant"], t["revision"]) for t in new["topologies"]] == [
        ("inv.npc3l", "diode_clamped", "1.3.0")]
    assert new["object_types"] == old["object_types"] and new["requires"] == old["requires"]
    n, o = _npc("topo.inverters@2.20.0"), _npc("topo.inverters@2.17.0")
    assert {k: v for k, v in n.items() if k not in ("revision", "method_bindings")} == \
           {k: v for k, v in o.items() if k not in ("revision", "method_bindings")}
    assert [b for b in n["method_bindings"] if b["analysis"] != "SWITCHING_LOSS"] == \
           [b for b in o["method_bindings"] if b["analysis"] != "SWITCHING_LOSS"]
    assert [b["analysis"] for b in n["method_bindings"]] == [b["analysis"] for b in o["method_bindings"]]
    assert _binding(n, "SWITCHING_LOSS") == {"analysis": "SWITCHING_LOSS", "required": True,
                                             "candidates": [{"method": METHOD, "version": "^2.0"}]}


def test_owner_answer_a_revision_1_2_0_still_resolves_1_0_0_and_1_3_0_only_the_new_version():
    """D.11.1 / S2M-N-04: the highest version in the binding's range. Revision 1.2.0 (``^1.0``) cannot take the new
    version, so its designs keep reading V_dc,lo (owner answer A a); revision 1.3.0 cannot take 1.0.0."""
    old_range = _binding(_npc("topo.inverters@2.17.0"), "SWITCHING_LOSS")["candidates"][0]["version"]
    new_range = _binding(_npc("topo.inverters@2.20.0"), "SWITCHING_LOSS")["candidates"][0]["version"]
    assert in_range("1.0.0", old_range) and not in_range(VERSION, old_range)
    assert in_range(VERSION, new_range) and not in_range("1.0.0", new_range)


def test_totals_and_thermal_of_1_3_0_read_the_switching_definitions_the_new_method_writes():
    """KB-3, static half: DEVICE_LOSS_TOTALS and JUNCTION_TEMPERATURE keep their bindings; the totals read exactly the
    definitions and positions the new switching method writes (so SG-ET sees V_dc,hi)."""
    totals = {m["method"]: m for m in _pkg("methods.npc@1.1.0")["methods"]}["loss.position_total_npc3l"]
    written = {(o["definition"], o["bind"]) for o in _new()["outputs"]}
    read = {(i["definition"], i["bind"]) for i in totals["inputs"]
            if i["definition"] in ("pos.switch.p_sw_t", "pos.switch.p_rr_d", "pos.clamp.p_rr")}
    assert read == written and len(written) == 30
    sg = {i["name"] for i in _new()["inputs"] if i.get("coupling") == "SG-ET"}
    assert sg == {i["name"] for i in _old()["inputs"] if i.get("coupling") == "SG-ET"} and len(sg) == 30


# ------------------------------------------------------------------------------------------- KB-5 sweep
@pytest.mark.parametrize("ref", S4_METHOD_PACKAGES)
def test_kb5_no_two_inputs_of_an_s4_method_read_the_same_definition_at_the_same_place(ref):
    """Plant 43 (battery k_temp bound to bat.string.k_age): an input bound to another input's definition. Swept over
    every S4 method package."""
    for m in _pkg(ref)["methods"]:
        seen: dict = {}
        for i in m["inputs"]:
            key = (i.get("definition") or f"curve:{i.get('curve')}", i["bind"])
            assert key not in seen, (ref, m["method"], i["name"], seen.get(key))
            seen[key] = i["name"]


# ------------------------------------------------------------------------------------------- change set
def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def test_change_set_adds_only_new_packages_and_one_new_kernel_and_no_contract_or_migration():
    """Every commit with subject ``S4-NPCW-FIX: …``: package files are only added (and only the two new versions);
    under ``src/`` only the new kernel file is added; nothing under ``migrations/`` or ``contracts/`` changes; the
    commit that adds the package files touches no ``src/`` file."""
    if shutil.which("git") is None:
        skip_without_history("git is not installed here")
    try:
        shallow = _git("rev-parse", "--is-shallow-repository").strip() == "true"
    except subprocess.CalledProcessError as e:
        if "not a git repository" in (e.stderr or ""):
            skip_without_history("not a git checkout (e.g. a git-archive copy)")
        raise
    commits = _git("log", "--no-merges", "--format=%H", "--grep=^S4-NPCW-FIX:", "HEAD").split()
    if shallow:
        cut = set(Path(_git("rev-parse", "--git-path", "shallow").strip()).read_text().split())
        if not commits or cut & set(commits):
            skip_without_history("shallow checkout without the complete S4-NPCW-FIX history")
    if not commits:
        skip_without_history("no commit with subject 'S4-NPCW-FIX:' yet (working tree before the first commit)")
    for c in commits:
        changed = [line.split("\t", 1) for line in
                   _git("diff-tree", "--no-commit-id", "--name-status", "-r", "-m", c).splitlines()]
        for status, path in changed:
            assert not path.startswith(("migrations/", "contracts/")), (c, path)
            if path.startswith("packages/"):
                assert status == "A" and Path(path).stem in NEW, (c, status, path)
            if path.startswith("src/"):
                assert status == "A" and path.endswith(f"kernels/{NEW_KERNEL}"), (c, status, path)
        if any(p.startswith("packages/") for _, p in changed):
            assert not [p for _, p in changed if p.startswith("src/")], c

