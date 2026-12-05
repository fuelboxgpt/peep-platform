"""Evaluator v0 (MM-06.05 v0; DR-018, GA-06): the applicability subset of the neutral AST.

S1 needs applicability evaluation at instantiation. v0 implements the AST directly behind I-6, so the engine chosen
at gate GD (OD-01b) can replace the internals without changing callers. Semantics follow S1 §4.8 and Rev 3.0 D.5:
strong Kleene three-valued logic with an error channel in which ERROR absorbs (``contracts/fixtures/k3_truth_table.json``).

v0 subset (NEW, task CL-11c): literals ``bool``, ``num``, ``enum``; ``param``; operators ``and``, ``or``, ``not``,
``implies``, ``eq``, ``ne``, ``lt``, ``le``, ``gt``, ``ge``. Anything else evaluates to E with EXPR_UNKNOWN_FUNCTION
(the full evaluator arrives in S2). The evaluator is total: it never raises for a well-formed or malformed AST, it
returns E. It is deterministic and does no I/O; parameter values come from ``bindings``.

Bindings: key ``"<param>@<bind>"`` (for example ``"config.reverse_path_impl@self/S_hi"``); value ``UNKNOWN`` (or an
absent key) for a missing value, which yields U and never a guess (WP4A §16.5).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from peep.analysis.ports import Evaluation, Truth, TypedAst
from peep.shared.context import CallContext

UNKNOWN = object()          # sentinel: the value is not known

MAX_DEPTH = 32
MAX_NODES = 2_000

_BOOL_OPS = {"and", "or", "not", "implies"}
_CMP_OPS = {"eq", "ne", "lt", "le", "gt", "ge"}


class _Err(Exception):
    def __init__(self, code: str, msg: str):
        super().__init__(msg)
        self.code = code


def binding_key(param: str, bind: str) -> str:
    return f"{param}@{bind}"


def params_of(ast: Any) -> list[tuple[str, str]]:
    """All (param, bind) pairs referenced by an AST, in document order (for building bindings)."""
    out: list[tuple[str, str]] = []

    def walk(n: Any) -> None:
        if isinstance(n, dict):
            if "param" in n and isinstance(n.get("param"), str) and isinstance(n.get("bind"), str):
                out.append((n["param"], n["bind"]))
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)

    walk(ast)
    return out


def _not(a: Truth) -> Truth:
    return {Truth.T: Truth.F, Truth.F: Truth.T}.get(a, a)


def _and(a: Truth, b: Truth) -> Truth:
    if Truth.E in (a, b):
        return Truth.E
    if Truth.F in (a, b):
        return Truth.F
    if Truth.U in (a, b):
        return Truth.U
    return Truth.T


def _or(a: Truth, b: Truth) -> Truth:
    if Truth.E in (a, b):
        return Truth.E
    if Truth.T in (a, b):
        return Truth.T
    if Truth.U in (a, b):
        return Truth.U
    return Truth.F


class EvaluatorV0:
    """Implements ``peep.analysis.ports.Evaluator`` for the v0 subset."""

    def typecheck(self, ctx: CallContext | None, ast: dict[str, Any], signature: Mapping[str, str]) -> TypedAst:
        result_type = "BOOL" if isinstance(ast, dict) and (ast.get("op") in _BOOL_OPS | _CMP_OPS or "bool" in ast) else "VALUE"
        return TypedAst(ast=ast, result_type=result_type, dimension=None)

    def evaluate(self, ctx: CallContext | None, ast: TypedAst | dict[str, Any], bindings: Mapping[str, Any],
                 context_key: str = "DESIGN_WIDE") -> Evaluation:
        node = ast.ast if isinstance(ast, TypedAst) else ast
        trace: list[str] = []
        try:
            _count(node, 0, [0])
            v = self._eval(node, bindings, trace)
        except _Err as e:
            return Evaluation(truth=Truth.E, value=None, error_code=e.code, trace=(*trace, str(e)))
        except Exception as e:  # noqa: BLE001 — totality: nothing escapes (MM-06.05 invariant)
            return Evaluation(truth=Truth.E, value=None, error_code="EXPR_TYPE_ERROR", trace=(*trace, repr(e)))
        if isinstance(v, Truth):
            return Evaluation(truth=v, value=None, error_code=None, trace=tuple(trace))
        if v is UNKNOWN:
            return Evaluation(truth=Truth.U, value=None, error_code=None, trace=tuple(trace))
        return Evaluation(truth=None, value=v, error_code=None, trace=tuple(trace))

    # ------------------------------------------------------------------ internals
    def _truth(self, n: Any, b: Mapping[str, Any], trace: list[str]) -> Truth:
        v = self._eval(n, b, trace)
        if isinstance(v, Truth):
            return v
        if v is UNKNOWN:
            return Truth.U
        raise _Err("EXPR_TYPE_ERROR", f"expected a boolean, got {type(v).__name__}")

    def _eval(self, n: Any, b: Mapping[str, Any], trace: list[str]) -> Any:
        if not isinstance(n, dict):
            raise _Err("EXPR_TYPE_ERROR", "node is not an object")
        if "bool" in n:
            if not isinstance(n["bool"], bool):
                raise _Err("EXPR_TYPE_ERROR", "bool literal is not boolean")
            return Truth.T if n["bool"] else Truth.F
        if "num" in n:
            if isinstance(n["num"], bool) or not isinstance(n["num"], (int, float)):
                raise _Err("EXPR_TYPE_ERROR", "num literal is not a number")
            return ("NUM", float(n["num"]))
        if "enum" in n:
            if not isinstance(n["enum"], str):
                raise _Err("EXPR_TYPE_ERROR", "enum literal is not a string")
            return ("ENUM", n["enum"])
        if "param" in n:
            key = binding_key(n["param"], n.get("bind", ""))
            v = b.get(key, UNKNOWN)
            trace.append(f"{key} = {'UNKNOWN' if v is UNKNOWN else v!r}")
            if v is UNKNOWN or v is None:
                return UNKNOWN
            if isinstance(v, bool):
                return Truth.T if v else Truth.F
            if isinstance(v, (int, float)):
                return ("NUM", float(v))
            if isinstance(v, str):
                return ("ENUM", v)
            raise _Err("EXPR_TYPE_ERROR", f"unsupported value for {key}")
        op = n.get("op")
        args = n.get("args")
        if op is None or not isinstance(args, list) or not args:
            raise _Err("EXPR_UNKNOWN_FUNCTION", f"node outside the v0 subset: {sorted(n)}")
        if op == "not":
            if len(args) != 1:
                raise _Err("EXPR_TYPE_ERROR", "not takes one argument")
            return _not(self._truth(args[0], b, trace))
        if op in ("and", "or"):
            if len(args) < 2:
                raise _Err("EXPR_TYPE_ERROR", f"{op} takes at least two arguments")
            acc = self._truth(args[0], b, trace)
            for a in args[1:]:
                acc = (_and if op == "and" else _or)(acc, self._truth(a, b, trace))
            return acc
        if op == "implies":
            if len(args) != 2:
                raise _Err("EXPR_TYPE_ERROR", "implies takes two arguments")
            return _or(_not(self._truth(args[0], b, trace)), self._truth(args[1], b, trace))
        if op in _CMP_OPS:
            if len(args) != 2:
                raise _Err("EXPR_TYPE_ERROR", f"{op} takes two arguments")
            x, y = self._eval(args[0], b, trace), self._eval(args[1], b, trace)
            if isinstance(x, Truth) and isinstance(y, Truth) and op in ("eq", "ne"):
                if Truth.E in (x, y):
                    return Truth.E
                if Truth.U in (x, y):
                    return Truth.U
                same = x == y
                return Truth.T if (same if op == "eq" else not same) else Truth.F
            if x is UNKNOWN or y is UNKNOWN or Truth.U in (x, y):
                return Truth.U
            if not (isinstance(x, tuple) and isinstance(y, tuple)) or x[0] != y[0]:
                raise _Err("EXPR_TYPE_ERROR", f"{op} compares different types")
            if x[0] == "ENUM" and op not in ("eq", "ne"):
                raise _Err("EXPR_TYPE_ERROR", f"{op} is not defined for enums")
            r = {"eq": x[1] == y[1], "ne": x[1] != y[1], "lt": x[1] < y[1], "le": x[1] <= y[1],
                 "gt": x[1] > y[1], "ge": x[1] >= y[1]}[op]
            return Truth.T if r else Truth.F
        raise _Err("EXPR_UNKNOWN_FUNCTION", f"operator {op} is outside the v0 subset")


def _count(n: Any, depth: int, total: list[int]) -> None:
    if depth > MAX_DEPTH:
        raise _Err("EXPR_RESOURCE_LIMIT", f"expression deeper than {MAX_DEPTH}")
    total[0] += 1
    if total[0] > MAX_NODES:
        raise _Err("EXPR_RESOURCE_LIMIT", f"expression larger than {MAX_NODES} nodes")
    if isinstance(n, dict):
        for v in n.values():
            if isinstance(v, (dict, list)):
                _count(v, depth + 1, total)
    elif isinstance(n, list):
        for v in n:
            _count(v, depth + 1, total)
