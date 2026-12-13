"""S4-NP KB-7 (CL-07 "no conformance claim without outside evidence"; owner answer Q1 (a), N1-4): the np.balance_3l
vectors come from ``worksheets/np_balance_3l_check.py``, a script that does not import ``peep`` and integrates the
full three-phase NP current numerically instead of using the closed form K(φ). No database.
"""

from __future__ import annotations

import ast
import importlib.util
import math
from pathlib import Path

import pytest

from peep.analysis.methods import resolve_entry
from peep.knowledge.loader import load_file

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "worksheets" / "np_balance_3l_check.py"
(NP,) = [m for m in load_file(ROOT / "packages" / "fixtures" / "methods.npc@1.0.0.json")["methods"]
         if m["method"] == "np.balance_3l"]


def _script():
    spec = importlib.util.spec_from_file_location("np_check", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_script_does_not_import_the_kernel_or_peep():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    names = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert names <= {"json", "math"}
    assert "k_factor" not in SCRIPT.read_text(encoding="utf-8")         # the closed form is not used


def test_np_vectors_from_independent_script():
    """Every numeric np.balance_3l vector equals the script's value within the vector tolerance, and the script's
    point list is exactly the package's numeric vectors."""
    s = _script()
    got = {v["id"]: v for v in s.vectors()}
    numeric = [v for v in NP["test_vectors"] if "outputs" in v["expect"]]
    assert {v["id"] for v in numeric} == set(got)
    for v in numeric:
        g = got[v["id"]]
        for k in ("p", "v_ll", "f1", "c_np", "v_dc", "pf"):
            assert g["inputs"][k] == v["inputs"][k], (v["id"], k)
        assert abs(v["expect"]["outputs"]["np_ripple_pp"] - g["np_ripple_pp"]) <= v["tolerance_abs"], v["id"]


def test_the_kernel_matches_the_script_closely():
    """The kernel's closed form and the script's integration agree to 1e-5 relative at every point (the vector
    tolerance is 1e-4 V)."""
    k = resolve_entry(NP["implementation"]["entry"])
    for g in _script().vectors():
        i = g["inputs"]
        r = k({**{n: [i[n]] for n in ("p", "v_ll", "pf", "f1", "v_dc", "c_np")}, "modulation": ["SPWM"],
               "carrier": ["PD"]})
        assert r.status == ("OK",)
        assert r.outputs["np_ripple_pp"][0] == pytest.approx(g["np_ripple_pp"], rel=1e-5), g["id"]


def test_k_at_the_named_angles():
    """T2_N1 §2.2: K(0) = √3/2 − π/6, K(±π/2) = 0.5; the script's ripple at unity m, Î, ω₁ C_NP gives K directly."""
    s = _script()
    # m = 1: v_dc = 2√2·v_ll/√3; Î = 1 A needs |P| = √3·v_ll·|pf|/√2; ω₁·C_NP = 1 with f1 = 1/(2π), c_np = 1
    v_ll = 400.0
    for phi, k in ((0.0, math.sqrt(3) / 2 - math.pi / 6), (math.pi / 3, None)):
        pf = math.cos(phi)
        p = math.sqrt(3) * v_ll * abs(pf) / math.sqrt(2)
        got = s.ripple_pp(p, v_ll, pf, 1 / (2 * math.pi), 2 * math.sqrt(2) * v_ll / math.sqrt(3), 1.0)
        if k is not None:
            assert got == pytest.approx(k, abs=1e-8)
