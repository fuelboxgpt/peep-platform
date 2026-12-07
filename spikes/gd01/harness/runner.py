"""Shared GD-01 harness: runs any I-6 ``Evaluator`` over the corpus and compares with the oracle.

The harness reaches a candidate only through ``peep.analysis.ports.Evaluator`` (packet AC 5). The constraint layer
(type-check, S1 §4.8 result mapping, margin in the declared unit, governing context from the trace) is the same code
for both candidates, so it does not differentiate them.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from peep.analysis.ports import Evaluator, Truth
from peep.parameters.units import registry
from peep.shared.errors import PortError

CORPUS = Path(__file__).resolve().parents[1] / "corpus"
NUMERIC = {"GE": ("ge", False), "LE": ("le", True)}            # comparator -> (op, margin = rhs - lhs)
SET_CMP = {"EQ": "eq", "IN": "in", "SUBSET_OF": "subset_of"}


def load_corpus() -> tuple[list[dict], dict, dict]:
    cases: list[dict] = []
    tol: dict = {}
    for f in sorted((CORPUS / "cases").glob("*.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        tol = doc["tolerance"]
        for c in doc["cases"]:
            c["group"] = doc["group"]
            cases.append(c)
    fixtures = json.loads((CORPUS / "fixtures.json").read_text(encoding="utf-8"))
    return cases, fixtures, tol


def bindings_for(case: dict, fixtures: dict) -> dict[str, Any]:
    b: dict[str, Any] = dict(case.get("bindings", {}))
    if "structure" in case:
        b["__structure__"] = fixtures[case["structure"]]
    if "contexts" in case:
        b["__contexts__"] = case["contexts"]
    if "scope" in case:
        b["__scope__"] = case["scope"]
    return b


def governing(trace) -> str | None:
    for t in trace:
        if t.startswith("governing="):
            return t.split("=", 1)[1].split(" ", 1)[0]
    return None


def to_unit(value: Mapping[str, Any], unit: str) -> float:
    reg = registry()
    q = reg.Quantity(value["value"], reg.Unit(value["unit"] or "dimensionless"))
    return float(q.to(reg.Unit(unit if unit != "1" else "dimensionless")).magnitude)


def run_constraint(ev: Evaluator, case: dict, bindings: Mapping[str, Any]) -> dict[str, Any]:
    d, sig = case["constraint"], case["signature"]
    appl = d.get("applicability")
    if "predicate" in d:
        expr, margin_ast = d["predicate"], None
    elif d["comparator"] in NUMERIC:
        op, flip = NUMERIC[d["comparator"]]
        expr = {"op": op, "args": [d["lhs"], d["rhs"]]}
        a, b = (d["rhs"], d["lhs"]) if flip else (d["lhs"], d["rhs"])
        margin_ast = {"op": "sub", "args": [a, b]}
    else:
        expr, margin_ast = {"op": SET_CMP[d["comparator"]], "args": [d["lhs"], d["rhs"]]}, None
    # type-check first; nothing is evaluated after a rejection (CP §2.6 G3)
    try:
        if appl is not None and ev.typecheck(None, appl, sig).result_type != "BOOL":
            return {"state": "REJECTED", "code": "EXPR_TYPE_ERROR", "trace": ["applicability is not boolean"]}
        typed = ev.typecheck(None, expr, sig)
        if typed.result_type != "BOOL":
            return {"state": "REJECTED", "code": "EXPR_TYPE_ERROR", "trace": ["expression is not boolean"]}
        if margin_ast is not None:
            ev.typecheck(None, {"op": "sub", "args": [margin_ast, {"qty": {"value": 0, "unit": d["units"]}}]}, sig)
        elif "lhs" in d and d.get("units"):
            for side in (d["lhs"], d["rhs"]):
                if "interval" in side:
                    ev.typecheck(None, {"op": "subset_of", "args": [
                        side, {"interval": {"lo": {"qty": {"value": 0, "unit": d["units"]}},
                                            "hi": {"qty": {"value": 0, "unit": d["units"]}}}}]}, sig)
    except PortError as e:
        return {"state": "REJECTED", "code": e.code, "trace": [e.message]}
    trace: list[str] = []
    if appl is not None:
        ar = ev.evaluate(None, appl, bindings)
        trace += list(ar.trace)
        if ar.truth == Truth.E:
            return {"state": "ERROR", "code": ar.error_code, "trace": trace}
        if ar.truth == Truth.F:
            return {"state": "NOT_APPLICABLE", "trace": trace}
        if ar.truth == Truth.U and d.get("on_unknown", "BLOCK") != "ACTIVATE":
            return {"state": "UNKNOWN", "trace": trace}
    r = ev.evaluate(None, typed, bindings)
    trace += list(r.trace)
    state = {Truth.T: "PASS", Truth.F: "FAIL", Truth.U: "UNKNOWN", Truth.E: "ERROR"}.get(r.truth, "ERROR")
    out: dict[str, Any] = {"state": state, "trace": trace}
    if state == "ERROR":
        out["code"] = r.error_code
    if margin_ast is not None and state in ("PASS", "FAIL"):
        m = ev.evaluate(None, margin_ast, bindings)
        if isinstance(m.value, dict) and "value" in m.value:
            out["margin"] = to_unit(m.value, d["units"])
            out["margin_unit"] = d["units"]
        else:
            out["margin_error"] = m.error_code
    g = governing(r.trace)
    if g is not None:
        out["governing"] = g
    return out


def run_case(ev: Evaluator, case: dict, fixtures: dict) -> dict[str, Any]:
    b = bindings_for(case, fixtures)
    if case["kind"] == "constraint":
        return run_constraint(ev, case, b)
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
    g = governing(r.trace)
    if g is not None:
        out["governing"] = g
    return out


def close(x: float, ref: float, unit: str, tol: dict) -> bool:
    return math.isfinite(x) and abs(x - ref) <= max(tol["rel"] * abs(ref), tol["abs_d"].get(unit, 0.0))


def compare(case: dict, got: dict, tol: dict) -> list[str]:
    """Differences between the oracle and a result; empty = match (S1 §4.8 tolerance rule)."""
    exp, diffs = case["expect"], []
    for k, v in exp.items():
        if k == "truth_in":
            if got.get("truth") not in v:
                diffs.append(f"truth {got.get('truth')} not in {v}")
        elif k == "margin":
            if "margin" not in got or not close(got["margin"], v, exp["margin_unit"], tol):
                diffs.append(f"margin {got.get('margin')} != {v}")
        elif k == "value":
            gv = got.get("value")
            if not isinstance(gv, dict) or "value" not in gv:
                diffs.append(f"value {gv!r} != {v} {exp.get('unit')}")
            else:
                try:
                    x = to_unit(gv, exp["unit"])
                except Exception as e:  # noqa: BLE001 - a unit mismatch is a difference
                    diffs.append(f"value unit {gv.get('unit')} vs {exp['unit']}: {e}")
                    continue
                if not close(x, v, exp["unit"], tol):
                    diffs.append(f"value {x} != {v}")
        elif k in ("unit", "margin_unit"):
            continue
        elif got.get(k) != v:
            diffs.append(f"{k} {got.get(k)!r} != {v!r}")
    return diffs
