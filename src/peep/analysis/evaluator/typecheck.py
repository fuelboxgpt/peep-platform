"""Type and dimension pre-pass over the neutral AST (I-6 ``typecheck``), from the GD-01 spike (DR-050).

It runs before evaluation, so a V6 dimension mutant is rejected before anything is evaluated (CP §2.6 G3; OD01-N1;
GD01-N-06: a rule that fails it is REJECTED). Change against ``spikes/gd01/common/typecheck.py``: a selector's role
filter may be a list of distinct roles (role-union, GD-01 decision 3); a malformed role filter is a type error here.

Signature: parameter key -> "BOOL" | "ENUM" | "ENUM_SET" | a unit string ("1" = dimensionless). An undeclared
parameter is EXPR_TYPE_ERROR. Errors are raised as ``PortError`` with the catalogue codes EXPR_TYPE_ERROR,
EXPR_DIMENSION_ERROR and EXPR_UNKNOWN_FUNCTION.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from peep.analysis.ports import TypedAst
from peep.parameters.units import UnitError
from peep.shared.errors import PortError

from .values import FUNCTIONS, OPS, arity_ok, dim_combine, roles_of, static_limits, unit_info

BOOL, ENUM, ENUM_SET, SET, OBJ, CTX = ("BOOL",), ("ENUM",), ("ENUM_SET",), ("SET",), ("OBJ",), ("CTX",)


def QTY(dim):
    return ("QTY", dim)


def IVAL(dim):
    return ("INTERVAL", dim)


def _err(code: str, msg: str) -> PortError:
    return PortError(code, msg)


def _dim_of_unit(unit: str):
    try:
        return unit_info(unit)[2]
    except UnitError as e:
        raise _err("EXPR_TYPE_ERROR", f"unit {unit!r} not accepted: {e}") from e


def _sig_type(spec: str):
    if spec in ("BOOL", "ENUM", "ENUM_SET"):
        return (spec,)
    return QTY(_dim_of_unit(spec))


def typecheck(ast: Any, signature: Mapping[str, str]) -> TypedAst:
    lim = static_limits(ast)
    if lim is not None:
        raise _err("EXPR_RESOURCE_LIMIT", lim.msg)
    try:
        t = _check(ast, signature, {})
    except PortError:
        raise
    except Exception as e:
        raise _err("EXPR_TYPE_ERROR", f"malformed expression: {e!r}") from e
    if t[0] == "QTY":
        return TypedAst(ast=ast, result_type="QUANTITY", dimension=repr(t[1]))
    rt = {"BOOL": "BOOL", "ENUM": "ENUM", "INTERVAL": "INTERVAL"}.get(t[0], t[0])
    return TypedAst(ast=ast, result_type=rt, dimension=repr(t[1]) if t[0] == "INTERVAL" else None)


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _same_qty(op: str, a, b):
    if a[0] != "QTY" or b[0] != "QTY":
        raise _err("EXPR_TYPE_ERROR", f"{op} needs quantities, got {a[0]} and {b[0]}")
    if a[1] != b[1]:
        raise _err("EXPR_DIMENSION_ERROR", f"{op}: {a[1]} vs {b[1]}")


def _check(n: Any, sig: Mapping[str, str], env: dict[str, tuple]) -> tuple:
    if not isinstance(n, dict):
        raise _err("EXPR_TYPE_ERROR", "node is not an object")
    if "bool" in n:
        if not isinstance(n["bool"], bool):
            raise _err("EXPR_TYPE_ERROR", "bool literal is not boolean")
        return BOOL
    if "num" in n:
        if not _is_number(n["num"]):
            raise _err("EXPR_TYPE_ERROR", "num literal is not a number")
        return QTY(())
    if "qty" in n:
        q = n["qty"]
        if not isinstance(q, dict) or not isinstance(q.get("unit"), str) or not _is_number(q.get("value")):
            raise _err("EXPR_TYPE_ERROR", "bad qty literal")
        return QTY(_dim_of_unit(q["unit"]))
    if "enum" in n:
        if not isinstance(n["enum"], str):
            raise _err("EXPR_TYPE_ERROR", "enum literal is not a string")
        return ENUM
    if "interval" in n:
        iv = n["interval"]
        lo, hi = _check(iv.get("lo"), sig, env), _check(iv.get("hi"), sig, env)
        _same_qty("interval", lo, hi)
        return IVAL(lo[1])
    if "param" in n:
        key = n["param"]
        if key not in sig:
            raise _err("EXPR_TYPE_ERROR", f"parameter {key} is not declared in the signature")
        b = n.get("bind")
        if isinstance(b, dict) and env.get(b.get("var")) != OBJ:
            raise _err("EXPR_TYPE_ERROR", f"bind variable {b.get('var')!r} is not an object variable")
        return _sig_type(sig[key])
    if "var" in n:
        if n["var"] not in env:
            raise _err("EXPR_TYPE_ERROR", f"unbound variable {n['var']}")
        return env[n["var"]]
    if "op" in n:
        op, args = n["op"], n.get("args")
        if not isinstance(op, str) or op not in OPS:
            raise _err("EXPR_UNKNOWN_FUNCTION", f"operator {op!r} is not in the fixed list")
        if not isinstance(args, list) or not arity_ok(op, len(args)):
            raise _err("EXPR_TYPE_ERROR", f"{op}: wrong number of arguments")
        ts = [_check(a, sig, env) for a in args]
        if op in ("and", "or", "not", "implies"):
            if any(t != BOOL for t in ts):
                raise _err("EXPR_TYPE_ERROR", f"{op} needs booleans")
            return BOOL
        if op in ("eq", "ne"):
            a, b = ts
            if a[0] == "QTY" or b[0] == "QTY":
                _same_qty(op, a, b)
            elif a != b or a not in (BOOL, ENUM):
                raise _err("EXPR_TYPE_ERROR", f"{op}: {a[0]} vs {b[0]}")
            return BOOL
        if op in ("lt", "le", "gt", "ge"):
            _same_qty(op, *ts)
            return BOOL
        if op in ("add", "sub"):
            for t in ts[1:]:
                _same_qty(op, ts[0], t)
            return ts[0]
        if op in ("mul", "div"):
            if any(t[0] != "QTY" for t in ts):
                raise _err("EXPR_TYPE_ERROR", f"{op} needs quantities")
            d = ts[0][1]
            for t in ts[1:]:
                d = dim_combine(d, t[1], 1 if op == "mul" else -1)
            return QTY(d)
        if op == "neg":
            if ts[0][0] != "QTY":
                raise _err("EXPR_TYPE_ERROR", "neg needs a quantity")
            return ts[0]
        if op == "in":
            if ts != [ENUM, ENUM_SET]:
                raise _err("EXPR_TYPE_ERROR", f"in needs ENUM and ENUM_SET, got {ts[0][0]} and {ts[1][0]}")
            return BOOL
        if ts[0][0] != "INTERVAL" or ts[1][0] != "INTERVAL":
            raise _err("EXPR_TYPE_ERROR", "subset_of needs intervals")
        if ts[0][1] != ts[1][1]:
            raise _err("EXPR_DIMENSION_ERROR", f"subset_of: {ts[0][1]} vs {ts[1][1]}")
        return BOOL
    if "call" in n:
        return _call(n, sig, env)
    raise _err("EXPR_TYPE_ERROR", f"unrecognised node {sorted(n)}")


def _lambda(node: Any, sig, env, var_type) -> tuple:
    if not isinstance(node, dict) or "lambda" not in node:
        raise _err("EXPR_TYPE_ERROR", "expected a lambda")
    lam = node["lambda"]
    return _check(lam.get("body"), sig, {**env, lam.get("var"): var_type})


def _call(n: dict, sig, env) -> tuple:
    name, args = n["call"], n.get("args", [])
    if not isinstance(name, str) or name not in FUNCTIONS:
        raise _err("EXPR_UNKNOWN_FUNCTION", f"function {name!r} is not in the fixed list")
    if not isinstance(args, list):
        raise _err("EXPR_TYPE_ERROR", f"{name}: args must be a list")
    if name in ("objects", "children", "port", "net"):
        filt = n.get("filter")
        if filt is not None and not isinstance(filt, dict):
            raise _err("EXPR_TYPE_ERROR", f"{name}: filter must be an object")
        if isinstance(filt, dict) and "role" in filt and roles_of(filt) is None:
            raise _err("EXPR_TYPE_ERROR", f"{name}: role must be a role or a non-empty list of distinct roles")
        return SET
    if name == "count":
        if len(args) != 1 or _check(args[0], sig, env) != SET:
            raise _err("EXPR_TYPE_ERROR", "count needs one set")
        return QTY(())
    if name in ("exists", "forall"):
        if not args or _check(args[0], sig, env) != SET:
            raise _err("EXPR_TYPE_ERROR", f"{name} needs a set")
        if len(args) == 1 and name == "exists":
            return BOOL
        if len(args) != 2 or _lambda(args[1], sig, env, OBJ) != BOOL:
            raise _err("EXPR_TYPE_ERROR", f"{name} needs a boolean lambda")
        return BOOL
    if name in ("min_over", "max_over"):
        if len(args) == 1:
            t = _lambda(args[0], sig, env, CTX)
        elif len(args) == 2 and _check(args[0], sig, env) == SET:
            t = _lambda(args[1], sig, env, OBJ)
        else:
            raise _err("EXPR_TYPE_ERROR", f"{name} needs (lambda) or (set, lambda)")
        if t[0] != "QTY":
            raise _err("EXPR_TYPE_ERROR", f"{name} needs a quantity body")
        return t
    if name in ("abs", "min", "max"):
        ts = [_check(a, sig, env) for a in args]
        if not ts or (name == "abs" and len(ts) != 1):
            raise _err("EXPR_TYPE_ERROR", f"{name}: wrong number of arguments")
        for t in ts[1:]:
            _same_qty(name, ts[0], t)
        if ts[0][0] != "QTY":
            raise _err("EXPR_TYPE_ERROR", f"{name} needs quantities")
        return ts[0]
    if name == "k_mod":
        if len(args) != 1 or _check(args[0], sig, env) != ENUM:
            raise _err("EXPR_TYPE_ERROR", "k_mod needs one enum")
        return QTY(())
    if name == "assigned_type":
        return ENUM
    if name == "path_crosses_barrier":
        return BOOL
    # implies as a call
    if len(args) != 2 or any(_check(a, sig, env) != BOOL for a in args):
        raise _err("EXPR_TYPE_ERROR", "implies needs two booleans")
    return BOOL
