"""S2-METH acceptance 1, 2 and 4: dc.min_voltage_2l golden vectors, load-time checks of the METHOD package, and TC-05
in all five result states with a method/rule cross-check (TASK_PACKET rev 0.2; DR-055).

FIXTURE operating values only; expected numbers are the worksheet golden vectors (G-04) or computed here from them.
"""

from __future__ import annotations

import copy
import itertools
import json
import math
import sys
from pathlib import Path

import pytest

from peep.analysis.evaluator import PeepEvaluator, check_constraint
from peep.analysis.methods import resolve_entry, source_sha256, verify_kernel
from peep.analysis.methods.catalogue import run_vector, semantic_errors
from peep.analysis.methods.kernels.dc_min_voltage_2l_v1_0_0 import M_MAX
from peep.knowledge.loader import load_file, schema_errors

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / "packages" / "fixtures"
METHODS = load_file(FIX / "methods.modulation@1.0.0.json")
PARAMS = load_file(FIX / "params.core@1.1.0.json")
TOPO = load_file(FIX / "topo.inverters@2.4.0.json")
REQ = {"params.core@1.1.0": PARAMS}
M = METHODS["methods"][0]
dc_min_voltage_2l = resolve_entry(M["implementation"]["entry"])
EV = PeepEvaluator()
TC05 = next(c for c in TOPO["topologies"][0]["constraints"] if c["key"] == "TC-05")
STAGE = "sys/inverter[1]"
sys.path.insert(0, str(ROOT / "worksheets"))
import peep_methods as pm  # worksheet reference implementation (golden vectors)


# ------------------------------------------------------------------ 1 golden vectors
@pytest.mark.parametrize("vec", M["test_vectors"], ids=lambda v: v["id"])
def test_every_package_vector_passes_through_the_kernel(vec):
    assert run_vector(dc_min_voltage_2l, M, vec) is None


def test_tv_g04_values_match_the_worksheet_reference():
    r = dc_min_voltage_2l({"v_ll_req": [415, 415], "modulation": ["SPWM", "SVPWM"], "headroom": [0, 0]})
    assert r.status == ("OK", "OK")
    assert r.outputs["v_dc_min"][0] == pytest.approx(pm.vdc_min_2l(415, "SPWM"), abs=1e-9)
    assert r.outputs["v_dc_min"][1] == pytest.approx(pm.vdc_min_2l(415, "SVPWM"), abs=1e-9)
    assert round(r.outputs["v_dc_min"][0], 2) == 677.69 and round(r.outputs["v_dc_min"][1], 2) == 586.90


def test_status_per_context_never_defaults_unknown():
    r = dc_min_voltage_2l({"v_ll_req": [None, float("nan"), 415, 415, 415, "SOLVER_NOT_CONVERGED", 415, 415],
                           "modulation": ["SPWM", "SPWM", None, "DPWM60", "SPWM", "SPWM", "XPWM", "OUT_OF_MODEL_RANGE"],
                           "headroom": [0, 0, 0, 0, -0.1, 0, 0, 0]})
    assert r.status == ("UNKNOWN_INPUT", "INVALID_INPUT", "UNKNOWN_INPUT", "MODEL_NOT_APPLICABLE",
                        "PARAM_RANGE_VIOLATION", "SOLVER_NOT_CONVERGED", "INVALID_INPUT", "OUT_OF_MODEL_RANGE")
    assert r.outputs["v_dc_min"] == (None,) * 8


def test_every_kernel_file_imports_only_the_standard_library(tmp_path):
    from peep.analysis.methods.base import foreign_imports
    kernels = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
    assert all(foreign_imports(f) == [] for f in kernels.glob("*.py"))
    bad = tmp_path / "k.py"
    bad.write_text("import math\nfrom peep.shared import canonical\nfrom . import base\nimport numpy\n")
    assert foreign_imports(bad) == ["peep.shared", ".", "numpy"]
    dyn = tmp_path / "d.py"
    dyn.write_text("import importlib\nm = importlib.import_module('peep.x')\nexec('1')\n")
    assert set(foreign_imports(dyn)) >= {"importlib", "exec"}


def test_frozen_kernels_match_every_shipped_manifest():
    """A shipped kernel file must never change: a change is a new method version in a new file (PR-S2METH-001)."""
    for f in sorted(FIX.glob("methods.*@*.json")):
        for m in load_file(f)["methods"]:
            assert verify_kernel(m["implementation"]) is None, (f.name, m["method"])


# ------------------------------------------------------------------ 2 load-time checks
def test_shipped_method_package_is_valid_and_bound_to_its_kernel():
    assert schema_errors(METHODS) == [] and semantic_errors(METHODS, REQ) == []
    assert M["implementation"]["source_sha256"] == source_sha256(M["implementation"]["entry"])
    assert verify_kernel(M["implementation"]) is None


@pytest.mark.parametrize("mutate,expect", [
    (lambda m: m["inputs"][0].__setitem__("unit", "A"), "another dimension"),
    (lambda m: m["inputs"][0].__setitem__("bind", "self"), "binds to PORT_INSTANCE"),
    (lambda m: m["inputs"][1].__setitem__("enum_values", ["SPWM", "XPWM"]), "are not values of"),
    (lambda m: m["inputs"][0].__setitem__("definition", "port.ac_3ph.nope"), "not in a required PARAMETER package"),
    (lambda m: m["outputs"][0].__setitem__("definition", "port.ac_3ph.v_ll_rms"), "must be a DERIVED definition"),
    (lambda m: m["errors"].append("MADE_UP_CODE"), "not in the error catalogue"),
    (lambda m: m["implementation"].__setitem__("source_sha256", "0" * 64), "changed"),
    (lambda m: m["implementation"].__setitem__("entry", "peep.shared.canonical:sha256_hex"), "not a frozen kernel entry"),
    (lambda m: m["implementation"].__setitem__("entry", "peep.analysis.methods.kernels.nope:compute"), "not found"),
    (lambda m: m["inputs"][2].__setitem__("bind", "port:AC_OUT"), "binds to DESIGN_OBJECT"),
    (lambda m: m["applies_to"].__setitem__("object_type", "inv.other.stage"), "does not apply to inv.other.stage"),
    (lambda m: m["inputs"][0].__setitem__("form", "ENUM"), "has no ENUM value form"),
    (lambda m: m["inputs"].append(dict(m["inputs"][0])), "duplicate input/output name"),
    (lambda m: m["test_vectors"][1]["expect"]["outputs"].__setitem__("v_dc_min", 600.0), "TV-G04-002"),
])
def test_load_time_checks_catch_each_defect(mutate, expect):
    bad = copy.deepcopy(METHODS)
    mutate(bad["methods"][0])
    problems = semantic_errors(bad, REQ)
    assert any(expect in msg for _, msg in problems), problems


def test_a_missing_parameter_package_is_reported():
    assert any("not published" in msg for _, msg in semantic_errors(METHODS, {}))


# ------------------------------------------------------------------ 4 TC-05: five states and the cross-check
def _signature() -> dict[str, str]:
    sig = {}
    for d in PARAMS["definitions"]:
        sig[d["key"]] = "ENUM" if "ENUM" in d["value_forms"] else (d.get("unit") or "1")
    return sig


SIG = _signature()


def _bindings(v_dc_lo: dict[str, float | dict | None], v_ll=415.0, mod="SVPWM", headroom=0.05) -> dict:
    b = {"__self__": STAGE, "__scope__": STAGE, "__contexts__": {}}
    for ctx, v in v_dc_lo.items():
        layer = {}
        if v is not None:
            layer[f"port.dc_bus.v_dc_lo@{STAGE}:DC_IN"] = v if isinstance(v, dict) else {"qty": {"value": v, "unit": "V"}}
        b["__contexts__"][ctx] = layer
    if v_ll is not None:
        b[f"port.ac_3ph.v_ll_rms_required@{STAGE}:AC_OUT"] = {"qty": {"value": v_ll, "unit": "V"}}
    b[f"inv.vsi2l.stage.modulation@{STAGE}"] = mod
    b[f"inv.vsi2l.stage.headroom@{STAGE}"] = headroom
    return b


def test_tc05_pass_and_fail_with_margin_and_governing_point():
    ok = check_constraint(EV, TC05, SIG, _bindings({"OP-01": 700.0, "OP-02": 650.0, "OP-03": 680.0}))
    kmod = M_MAX["SVPWM"] * math.sqrt(3) / (2 * math.sqrt(2))
    assert ok.state == "PASS" and ok.governing_context == "OP-02"
    assert ok.margin == pytest.approx(650.0 * kmod - 415.0 * 1.05)
    bad = check_constraint(EV, TC05, SIG, _bindings({"OP-01": 700.0, "OP-02": 600.0}))
    assert bad.state == "FAIL" and bad.margin < 0 and bad.governing_context == "OP-02"


def test_tc05_unknown_error_and_not_applicable():
    assert check_constraint(EV, TC05, SIG, _bindings({"OP-01": 700.0}, v_ll=None)).state == "UNKNOWN"
    assert check_constraint(EV, TC05, SIG, _bindings({"OP-01": None})).state == "UNKNOWN"
    up = check_constraint(EV, TC05, SIG, _bindings({"OP-01": 700.0, "OP-02": {"status": "SOLVER_NOT_CONVERGED"}}))
    assert (up.state, up.code) == ("ERROR", "SOLVER_NOT_CONVERGED")
    dpwm = check_constraint(EV, TC05, SIG, _bindings({"OP-01": 700.0}, mod="DPWM60"))
    assert dpwm.state == "ERROR"                                  # G-04 item 10: no k_mod for this enum value (TC-05 V4)
    # the shipped rule has no applicability (S2M-N-03); NOT_APPLICABLE through the corpus TC-05 copy, whose
    # applicability is WP4A's "stage kind = INVERTER"
    corpus = json.loads((ROOT / "spikes" / "gd01" / "corpus" / "cases" / "tc_vectors.json").read_text())["cases"]
    v5 = next(c for c in corpus if c["id"] == "TC-05-V5")
    b = dict(v5["bindings"], __contexts__=v5.get("contexts", {}))
    assert check_constraint(EV, v5["constraint"], v5["signature"], b).state == "NOT_APPLICABLE"


@pytest.mark.parametrize("mod,v_ll,h,lows", list(itertools.product(
    ["SPWM", "SPWM_3H", "SVPWM"], [380.0, 415.0, 480.0], [0.0, 0.05, 0.1], [(560.0, 610.0), (650.0, 700.0), (720.0, 800.0)])))
def test_tc05_and_the_method_agree(mod, v_ll, h, lows):
    """One formula, two routes: TC-05 PASS exactly when min V_dc,lo ≥ V_dc,min of dc.min_voltage_2l (which includes
    the headroom), and the TC-05 margin is k_mod · (min V_dc,lo − V_dc,min)."""
    res = check_constraint(EV, TC05, SIG, _bindings({"OP-01": lows[0], "OP-02": lows[1]}, v_ll=v_ll, mod=mod, headroom=h))
    vmin = dc_min_voltage_2l({"v_ll_req": [v_ll], "modulation": [mod], "headroom": [h]}).outputs["v_dc_min"][0]
    kmod = M_MAX[mod] * math.sqrt(3) / (2 * math.sqrt(2))
    assert res.state == ("PASS" if min(lows) >= vmin else "FAIL")
    assert res.margin == pytest.approx(kmod * (min(lows) - vmin), abs=1e-9)


def test_dpwm60_no_answer_on_both_routes():
    k = dc_min_voltage_2l({"v_ll_req": [415.0], "modulation": ["DPWM60"], "headroom": [0.0]})
    assert k.status == ("MODEL_NOT_APPLICABLE",)
    assert check_constraint(EV, TC05, SIG, _bindings({"OP-01": 700.0}, mod="DPWM60")).state == "ERROR"
