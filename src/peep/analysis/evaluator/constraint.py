"""Constraint check over the evaluator: S1 Rev 0.2 §4.8 result mapping, margins (DR-053 item 4), governing context.

From the GD-01 harness (``spikes/gd01/harness/runner.py``, ``run_constraint``), which was the same for both candidates.

Order (GD-01 corpus README; CP §2.6 G3; GD01-N-06): type-check the applicability, the comparator expression and the
margin against the declared units; a rejection gives REJECTED with the code and nothing is evaluated. Then:
applicability F → NOT_APPLICABLE; E → ERROR; U → UNKNOWN unless ``on_unknown`` is ACTIVATE; the expression's
T/F/U/E → PASS/FAIL/UNKNOWN/ERROR.

Margin (GD01-N-05, DR-053 item 4): GE → lhs − rhs, LE → rhs − lhs, in the rule's declared unit, reported for PASS and
FAIL; a margin of 0 is PASS. ``margin_definition.form`` RELATIVE_TO_LIMIT also reports the relative margin
margin ÷ |rhs| (the right side is the limit) when the right side is not zero. Set comparisons (EQ, IN, SUBSET_OF) and
predicates report no margin. ``governing_context`` is the evaluation's (RC-072): the first envelope aggregation of the
logic branches that decided the result; ``deciding_branches`` says which arguments of and / or / implies decided
(OI-064, evaluator 1.1.0).

Scope (``check_scope``): a rule with a scope selector is checked once per selected object, with ``__self__`` and
``__scope__`` set to the object's path. The selector may be a role-union (GD-01 decision 3).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from peep.analysis.ports import Evaluator, Truth
from peep.shared.errors import PortError

from . import values as V
from .engine import DESIGN_WIDE

NUMERIC = {"GE": "ge", "LE": "le"}
SET_CMP = {"EQ": "eq", "IN": "in", "SUBSET_OF": "subset_of"}
_NOT_CHECKED = "METHOD: S2-METH; EXISTS, COUNT_EQ: no S2-EVAL definition"
STATES = ("PASS", "FAIL", "UNKNOWN", "ERROR", "NOT_APPLICABLE", "REJECTED")


@dataclass(frozen=True)
class ConstraintResult:
    state: str                               # one of STATES
    code: str | None = None                  # ERROR / REJECTED
    margin: float | None = None              # in margin_unit
    margin_unit: str | None = None
    relative_margin: float | None = None     # RELATIVE_TO_LIMIT only
    governing_context: str | None = None
    scope_object: str | None = None
    trace: tuple[str, ...] = field(default_factory=tuple)
    deciding_branches: tuple[str, ...] = field(default_factory=tuple)   # OI-064; empty when every branch was needed

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"state": self.state, "trace": list(self.trace)}
        for k in ("code", "margin", "margin_unit", "relative_margin", "governing_context", "scope_object"):
            v = getattr(self, k)
            if v is not None:
                out[k] = v
        if self.deciding_branches:
            out["deciding_branches"] = list(self.deciding_branches)
        return out


def _zero(unit: str) -> dict:
    return {"qty": {"value": 0, "unit": unit}}


def _shape(d: Mapping[str, Any]) -> tuple[dict | None, dict | None, dict | None]:
    """(expression, margin AST, limit AST); expression None when the comparator is not one S2-EVAL checks."""
    if "predicate" in d:
        return d["predicate"], None, None
    cmp_ = d.get("comparator")
    if cmp_ in NUMERIC:
        lhs, rhs = d.get("lhs"), d.get("rhs")
        margin = {"op": "sub", "args": [lhs, rhs] if cmp_ == "GE" else [rhs, lhs]}
        return {"op": NUMERIC[cmp_], "args": [lhs, rhs]}, margin, rhs
    if cmp_ in SET_CMP:
        return {"op": SET_CMP[cmp_], "args": [d.get("lhs"), d.get("rhs")]}, None, None
    return None, None, None


def _typecheck_all(ev: Evaluator, d: Mapping[str, Any], sig: Mapping[str, str], expr, margin) -> ConstraintResult | None:
    appl = d.get("applicability")
    try:
        if appl is not None and ev.typecheck(None, appl, sig).result_type != "BOOL":
            return ConstraintResult("REJECTED", "EXPR_TYPE_ERROR", trace=("applicability is not boolean",))
        if expr is None:
            return ConstraintResult("REJECTED", "EXPR_TYPE_ERROR",
                                    trace=(f"comparator {d.get('comparator')!r} is not checked: {_NOT_CHECKED}",))
        if ev.typecheck(None, expr, sig).result_type != "BOOL":
            return ConstraintResult("REJECTED", "EXPR_TYPE_ERROR", trace=("expression is not boolean",))
        units = d.get("units")
        if margin is not None:
            if not isinstance(units, str):
                return ConstraintResult("REJECTED", "EXPR_TYPE_ERROR", trace=("numeric comparator needs units",))
            ev.typecheck(None, {"op": "sub", "args": [margin, _zero(units)]}, sig)
        elif "lhs" in d and isinstance(units, str) and units:
            for side in (d["lhs"], d["rhs"]):
                if isinstance(side, dict) and "interval" in side:
                    ev.typecheck(None, {"op": "subset_of", "args": [
                        side, {"interval": {"lo": _zero(units), "hi": _zero(units)}}]}, sig)
    except PortError as e:
        return ConstraintResult("REJECTED", e.code, trace=(e.message,))
    return None


def check_constraint(ev: Evaluator, definition: Mapping[str, Any], signature: Mapping[str, str],
                     bindings: Mapping[str, Any] | V.Bindings, context_key: str = DESIGN_WIDE) -> ConstraintResult:
    d = definition
    expr, margin_ast, limit_ast = _shape(d)
    rejected = _typecheck_all(ev, d, signature, expr, margin_ast)
    if rejected is not None:
        return rejected
    bindings = V.prepare_bindings(bindings)
    scope_object = bindings.self_path
    trace: list[str] = []
    appl = d.get("applicability")
    if appl is not None:
        ar = ev.evaluate(None, appl, bindings, context_key)
        trace += ar.trace
        if ar.truth == Truth.E:
            return ConstraintResult("ERROR", ar.error_code, scope_object=scope_object, trace=tuple(trace))
        if ar.truth == Truth.F:
            return ConstraintResult("NOT_APPLICABLE", scope_object=scope_object, trace=tuple(trace))
        if ar.truth == Truth.U and d.get("on_unknown", "BLOCK") != "ACTIVATE":
            return ConstraintResult("UNKNOWN", scope_object=scope_object, trace=tuple(trace))
    r = ev.evaluate(None, expr, bindings, context_key)
    trace += r.trace
    state = {Truth.T: "PASS", Truth.F: "FAIL", Truth.U: "UNKNOWN", Truth.E: "ERROR"}.get(r.truth, "ERROR")
    if state == "ERROR":
        return ConstraintResult("ERROR", r.error_code or "EXPR_TYPE_ERROR", scope_object=scope_object,
                                trace=tuple(trace))
    margin = rel = None
    unit = None
    if margin_ast is not None and state in ("PASS", "FAIL"):
        unit = d["units"]
        margin, note = _in_unit(ev.evaluate(None, margin_ast, bindings, context_key), unit, difference=True)
        if note:
            trace.append(f"margin not reported: {note}")
            unit = None
        md = d.get("margin_definition")
        if margin is not None and isinstance(md, dict) and md.get("form") == "RELATIVE_TO_LIMIT":
            # in SI (absolute scale, e.g. kelvin), so the ratio does not depend on the declared unit's zero
            # (PR-S2EVAL-020; S2E-N-09)
            m_si = _si(ev.evaluate(None, margin_ast, bindings, context_key))
            l_si = _si(ev.evaluate(None, limit_ast, bindings, context_key))
            if m_si is None or l_si is None or l_si == 0:
                trace.append("relative margin not reported: " + ("limit is zero" if l_si == 0 else "no value"))
            else:
                rel = m_si / abs(l_si)
    governing = r.governing_context if state in ("PASS", "FAIL") else None
    return ConstraintResult(state, None, margin, unit if margin is not None else None, rel, governing,
                            scope_object, tuple(trace), tuple(r.deciding) if state in ("PASS", "FAIL") else ())


def _si(e) -> float | None:
    return e.value["value"] if e.truth is None and isinstance(e.value, dict) and "value" in e.value else None


def _in_unit(e, unit: str, *, difference: bool = False) -> tuple[float | None, str | None]:
    if e.truth == Truth.E:
        return None, f"ERROR({e.error_code})"
    if not isinstance(e.value, dict) or "value" not in e.value:
        return None, "not a quantity"
    dim = V.unit_info(e.value["unit"] or "dimensionless")[2]
    x = V.to_unit(e.value["value"], dim, unit, difference=difference)
    return (None, f"unit {unit!r} does not fit") if x is None else (x, None)


def check_scope(ev: Evaluator, definition: Mapping[str, Any], signature: Mapping[str, str],
                bindings: Mapping[str, Any] | V.Bindings, context_key: str = DESIGN_WIDE) -> list[ConstraintResult]:
    """Check a rule for every object its scope selector names (one result per object, in path order).

    No selector: one result for the bindings as given. A selector that is ERROR or UNKNOWN (structure undetermined)
    gives one result with that state and no scope object. An empty selection gives no results.
    """
    sel = definition.get("scope_selector")
    if sel is None:
        return [check_constraint(ev, definition, signature, bindings, context_key)]
    try:
        ev.typecheck(None, {"call": "count", "args": [sel]}, signature)
    except PortError as e:
        return [ConstraintResult("REJECTED", e.code, trace=(e.message,))]
    bindings = V.prepare_bindings(bindings)
    s = ev.evaluate(None, sel, bindings, context_key)
    if s.truth == Truth.E:
        return [ConstraintResult("ERROR", s.error_code, trace=s.trace)]
    if s.truth == Truth.U:
        return [ConstraintResult("UNKNOWN", trace=s.trace)]
    paths = s.value if isinstance(s.value, list) else []
    out = []
    for p in paths:
        out.append(check_constraint(ev, definition, signature, bindings.scoped(p), context_key))
    return out
