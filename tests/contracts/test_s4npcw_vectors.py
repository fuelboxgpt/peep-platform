"""S4-NPCW KB-7 (CL-07 "no conformance claim without outside evidence"): the numeric vectors of the NPC current,
conduction, switching and ripple methods come from ``worksheets/npc3l_losses_check.py``, a time-domain PWM
simulation that does not import ``peep`` and works from switch states, not from the duty formulas. No database.
"""

from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

from peep.knowledge.loader import load_file

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "worksheets" / "npc3l_losses_check.py"
METHODS = {m["method"]: m for m in load_file(ROOT / "packages" / "fixtures" / "methods.npc@1.1.0.json")["methods"]}
SUFFIX = {"wave.npc3l_carrier_based": "-W", "loss.conduction_npc3l": "-C", "loss.switching_npc3l": "-S",
          "ripple.dc_current_3l": "-R"}


def _script():
    spec = importlib.util.spec_from_file_location("npc_check", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_script_does_not_import_the_kernels_or_peep():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    names = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert names <= {"json", "math"}


def test_every_simulated_point_is_a_numeric_vector_of_each_method():
    points = {v["id"] for v in _script().vectors()}
    assert len(points) == 5
    for method, suffix in SUFFIX.items():
        numeric = {v["id"] for v in METHODS[method]["test_vectors"] if "outputs" in v["expect"]}
        assert {p + suffix for p in points} <= numeric, method
        for v in METHODS[method]["test_vectors"]:
            if v["id"].removesuffix(suffix) in points:
                assert v["source"].startswith("INDEPENDENT: worksheets/npc3l_losses_check.py"), v["id"]


def test_the_vectors_equal_the_simulation_within_their_tolerance():
    """Each expected value is the simulation's mean of the mirror pair, within the vector's stated tolerance."""
    sims = {v["id"]: v for v in _script().vectors()}
    pair = {"t1": "t4", "t2": "t3", "d1": "d4", "d2": "d3", "dc1": "dc2"}
    pair |= {b: a for a, b in pair.items()}
    for vid, sim in sims.items():
        r = sim["result"]
        cond = METHODS["loss.conduction_npc3l"]["test_vectors"]
        (c,) = [v for v in cond if v["id"] == f"{vid}-C"]
        for s in ("s1", "s2", "s3", "s4"):
            for k in ("t", "d"):
                dev = s.replace("s", k)
                want = 0.5 * (r["p_cond"][dev] + r["p_cond"][pair[dev]])
                assert abs(c["expect"]["outputs"][f"p_cond_{k}_a_{s}"] - want) <= c["tolerance_abs"], (vid, dev)
        (rip,) = [v for v in METHODS["ripple.dc_current_3l"]["test_vectors"] if v["id"] == f"{vid}-R"]
        assert abs(rip["expect"]["outputs"]["i_c_top_rms"] - r["i_c_top_rms"]) <= rip["tolerance_abs"], vid
