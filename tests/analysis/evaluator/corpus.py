"""Loader and oracle comparison for the GD-01 corpus (``spikes/gd01/corpus``), used as golden vectors for S2-EVAL.

Standalone on purpose: the production tests must not import spike code. Comparison rule: S1 Rev 0.2 §4.8 tolerance
(GD01-N-11), as in the GD-01 harness.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from peep.analysis.evaluator import PeepEvaluator, check_constraint
from peep.analysis.ports import Truth
from peep.parameters.units import registry
from peep.shared.errors import PortError

ROOT = Path(__file__).resolve().parents[3]
CORPUS = ROOT / "spikes" / "gd01" / "corpus"


def load() -> tuple[list[dict], dict, dict]:
    cases: list[dict] = []
    tol: dict = {}
    for f in sorted((CORPUS / "cases").glob("*.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        tol = doc["tolerance"]
        for c in doc["cases"]:
            c["group"] = doc["group"]
            cases.append(c)
    return cases, json.loads((CORPUS / "fixtures.json").read_text(encoding="utf-8")), tol


def bindings_for(case: dict, fixtures: dict) -> dict[str, Any]:
    b: dict[str, Any] = dict(case.get("bindings", {}))
    if "structure" in case:
        b["__structure__"] = fixtures[case["structure"]]
    if "contexts" in case:
        b["__contexts__"] = case["contexts"]
    if "scope" in case:
        b["__scope__"] = case["scope"]
    return b


def governing_object(trace) -> str | None:
    for t in trace:
        if t.startswith("governing_object="):
            return t.split("=", 1)[1].split(" ", 1)[0]
    return None


def run(ev: PeepEvaluator, case: dict, fixtures: dict) -> dict[str, Any]:
    b = bindings_for(case, fixtures)
    if case["kind"] == "constraint":
        out = check_constraint(ev, case["constraint"], case["signature"], b).as_dict()
        if "governing_context" in out:
            out["governing"] = out["governing_context"]
        return out
    if case["kind"] == "typecheck":
        try:
            t = ev.typecheck(None, case["ast"], case["signature"])
            return {"typecheck": "OK", "result_type": t.result_type}
        except PortError as e:
            return {"typecheck_error": e.code, "trace": [e.message]}
    r = ev.evaluate(None, case["ast"], b)
    out: dict[str, Any] = {"trace": list(r.trace)}
    if r.truth is not None:
        out["truth"] = r.truth.value
        if r.truth == Truth.E:
            out["code"] = r.error_code
    else:
        out["value"] = r.value
    g = r.governing_context or governing_object(r.trace)
    if g is not None:
        out["governing"] = g
    return out


def to_unit(value: dict, unit: str) -> float:
    reg = registry()
    q = reg.Quantity(value["value"], reg.Unit(value["unit"] or "dimensionless"))
    return float(q.to(reg.Unit(unit if unit != "1" else "dimensionless")).magnitude)


def close(x: float, ref: float, unit: str, tol: dict) -> bool:
    return math.isfinite(x) and abs(x - ref) <= max(tol["rel"] * abs(ref), tol["abs_d"].get(unit, 0.0))


def compare(expect: dict, got: dict, tol: dict) -> list[str]:
    diffs = []
    for k, v in expect.items():
        if k == "truth_in":
            if got.get("truth") not in v:
                diffs.append(f"truth {got.get('truth')} not in {v}")
        elif k == "margin":
            if "margin" not in got or not close(got["margin"], v, expect["margin_unit"], tol):
                diffs.append(f"margin {got.get('margin')} != {v}")
        elif k == "value":
            gv = got.get("value")
            if not isinstance(gv, dict) or "value" not in gv or not close(to_unit(gv, expect["unit"]), v,
                                                                          expect["unit"], tol):
                diffs.append(f"value {gv!r} != {v} {expect.get('unit')}")
        elif k in ("unit", "margin_unit"):
            continue
        elif got.get(k) != v:
            diffs.append(f"{k} {got.get(k)!r} != {v!r}")
    return diffs
