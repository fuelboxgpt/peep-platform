"""S3-INT: the merged inverter topology ``topo.inverters`` 2.12.0 / ``inv.vsi2l/3w`` 1.12.0 (PR-S3THERM-007, OI-097,
OI-111, PR-S3MAG-010/011/013), and the consistency of the S3 parameter and method packages on the merged tree.

Modelled on S3-MAG's "1.10.0 keeps everything of 1.5.0" test: 1.12.0 must keep every binding, slot, object type and
constraint of S3-THERM's 1.11.0 and of S3-MAG's 1.10.0. The only 1.10.0 entries not kept unchanged are the two
bindings 1.10.0 inherited from 1.5.0 and that S3-LOSS replaced (DEVICE_CURRENT_WAVEFORMS ^2.0, CONDUCTION_LOSS by
capability); there 1.12.0 binds as 1.11.0. The output inductor's terminals are required again (PR-S3MAG-011).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from peep.knowledge.loader import load_file

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"


def topo(version):
    return load_file(FIX / f"topo.inverters@{version}.json")


NEW, THERM, MAG, BASE = topo("2.12.0"), topo("2.11.0"), topo("2.10.0"), topo("2.6.0")
REPLACED_BY_LOSS = {"DEVICE_CURRENT_WAVEFORMS", "CONDUCTION_LOSS"}


def bindings(p):
    return {b["analysis"]: b for b in p["topologies"][0]["method_bindings"]}


def test_the_builder_reproduces_the_committed_file():
    spec = importlib.util.spec_from_file_location("b", ROOT / "tools" / "packages" / "build_s3int_packages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.topo_inverters() == json.loads((FIX / "topo.inverters@2.12.0.json").read_text(encoding="utf-8"))


def test_topology_1_12_keeps_every_binding_of_1_11_and_1_10():
    new, therm, mag = bindings(NEW), bindings(THERM), bindings(MAG)
    assert NEW["topologies"][0]["revision"] == "1.12.0" and NEW["version"] == "2.12.0"
    for a, b in therm.items():
        assert new[a] == b, a                                                  # every 1.11.0 binding, unchanged
    for a, b in mag.items():
        if a in REPLACED_BY_LOSS:
            assert b == bindings(BASE)[a] and new[a] == therm[a], a             # 1.5.0's, superseded by S3-LOSS
        else:
            assert new[a] == b, a                                              # every other 1.10.0 binding
    assert set(new) == set(therm) | set(mag)
    assert new["DEVICE_CURRENT_WAVEFORMS"]["candidates"] == [{"method": "wave.2l_carrier_based", "version": "^1.0"}]
    assert new["CONDUCTION_LOSS"]["candidates"] == [{"method": "loss.conduction_generic", "version": "^1.1"}]
    assert new["JUNCTION_TEMPERATURE"]["candidates"] == [{"method": "thermal.foster_network", "version": "^1.0"}]


def test_topology_1_12_keeps_every_constraint_slot_and_object_type():
    tn, tt, tm = NEW["topologies"][0], THERM["topologies"][0], MAG["topologies"][0]
    cons = {c["key"]: c for c in tn["constraints"]}
    for c in tt["constraints"] + tm["constraints"]:
        assert cons[c["key"]] == c, c["key"]                                   # TC-03 unchanged; T_j rules; mag rule
    assert len(cons) == len(tn["constraints"]) == 6
    for key in ("thermal.tj_limit_t", "thermal.tj_limit_d"):
        assert cons[key]["derived_inputs"] in (["pos.switch.t_j"], ["pos.switch.t_j_diode"])
    # PR-S3MAG-013: the HARD rule reads the envelope result, not the per-point choice
    assert cons["mag.core_choice"]["lhs"] == {"param": "inv.vsi2l.stage.l_f_core_choice_envelope", "bind": "stage"}
    assert cons["mag.core_choice"]["severity"] == "HARD"
    types = {o["key"]: o for o in NEW["object_types"]}
    stage_t = next(o for o in THERM["object_types"] if o["key"] == "inv.vsi2l.stage")
    stage_m = next(o for o in MAG["object_types"] if o["key"] == "inv.vsi2l.stage")
    assert [s["name"] for s in types["inv.vsi2l.stage"]["slots"]] == ["leg", "l_out", "l_core_1", "l_core_2", "l_core_3"]
    for s in stage_t["slots"] + stage_m["slots"]:
        assert s in types["inv.vsi2l.stage"]["slots"]
    for o in MAG["object_types"]:
        if o["key"] == "pos.core_candidate":
            assert types[o["key"]] == o
    assert {k: v for k, v in tn.items() if k not in ("revision", "method_bindings", "constraints")} == \
        {k: v for k, v in tt.items() if k not in ("revision", "method_bindings", "constraints")}


def test_the_output_inductor_terminals_are_required_and_the_candidate_terminal_is_not():
    """PR-S3MAG-011: CV-02 (F T-3) must see a physical series part that is in no net; a catalogue entry need not."""
    types = {o["key"]: o for o in NEW["object_types"]}
    assert {t["name"]: t["required"] for t in types["pos.inductor"]["terminals"]} == {"A": True, "B": True}
    assert {t["name"]: t["required"] for t in types["pos.core_candidate"]["terminals"]} == {"A": False}
    old = {o["key"]: o for o in MAG["object_types"]}                         # 2.10.0 stays as published
    assert {t["name"]: t["required"] for t in old["pos.inductor"]["terminals"]} == {"A": False, "B": False}


def test_params_core_versions_are_supersets_and_params_magnetics_shares_no_key():
    core = {v: {d["key"]: d for d in load_file(FIX / f"params.core@{v}.json")["definitions"]}
            for v in ("1.4.0", "1.5.0", "1.6.0")}
    for a, b in (("1.4.0", "1.5.0"), ("1.5.0", "1.6.0")):
        assert all(core[b][k] == d for k, d in core[a].items()), (a, b)        # nothing dropped or changed
    mag = {d["key"]: d for d in load_file(FIX / "params.magnetics@1.0.0.json")["definitions"]}
    assert not set(mag) & set(core["1.6.0"])
    seen = {}
    for src, defs in (("core", core["1.6.0"]), ("magnetics", mag)):
        for d in defs.values():
            for applies in d.get("applies_to", []):
                seen.setdefault((applies, d["quantity_identity"]), set()).add(src)
    assert not [k for k, v in seen.items() if len(v) > 1]                     # no quantity identity in both


@pytest.mark.parametrize("path", sorted(FIX.glob("methods.*@*.json")), ids=lambda p: p.name)
def test_exactly_one_version_of_each_method_package_and_its_kernels_match(path):
    pkg = load_file(path)
    assert len(list(FIX.glob(f"{pkg['package']}@{pkg['version']}*.json"))) == 1
    for m in pkg["methods"]:
        module = m["implementation"]["entry"].split(":")[0]
        src = ROOT / "src" / (module.replace(".", "/") + ".py")
        assert hashlib.sha256(src.read_bytes()).hexdigest() == m["implementation"]["source_sha256"], m["method"]


def test_the_coupled_loss_methods_use_the_kernels_of_1_0_0():
    old = {m["method"]: m for m in load_file(FIX / "methods.losses@1.0.0.json")["methods"]}
    for m in load_file(FIX / "methods.losses@1.1.0.json")["methods"]:
        assert m["implementation"] == old[m["method"]]["implementation"], m["method"]
