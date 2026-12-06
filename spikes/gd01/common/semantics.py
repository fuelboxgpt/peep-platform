"""PEEP expression semantics shared by both GD-01 candidates (spike code; production behaviour unchanged).

CP Rev 1.1 §2.3 describes option B as an engine "with a typed Quantity value …, registered functions for structure
navigation and envelope aggregation, a PEEP dimensional pre-pass on the AST, and a three-valued wrapper". Those
PEEP-owned parts are the same whichever engine dispatches them, so they live here once:

- the value model (truth T/F, UNKNOWN, ERROR with a catalogue code, quantity in SI with a dimension, enum, enum set,
  interval, object set);
- strong Kleene logic with ERROR absorbing (S1 Rev 0.2 §4.8; ``contracts/fixtures/k3_truth_table.json``);
- quantity arithmetic and comparison with run-time dimension checks (units parsed by the OD-02 unit library through
  ``peep.parameters.units``);
- the structural functions on the FIXTURE model, quantifier folds and envelope aggregation with the governing context;
- the static limits (depth, size) and the CPU-time budget (EXPR_RESOURCE_LIMIT).

Candidate A (``engine_a``) dispatches these by recursive descent over the AST. Candidate B (``engine_b``) compiles the
AST to CEL and registers them as CEL extension functions. The maintenance count (C7) charges this module to both.
"""

from __future__ import annotations

import math
import time
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from typing import Any

from peep.analysis.ports import Evaluation, Truth
from peep.parameters.units import UnitError, parse_unit, registry

MAX_DEPTH = 32               # NEW (v0, CL-11c)
MAX_NODES = 2_000            # NEW (v0, CL-11c)
CPU_LIMIT_S = 1.0            # I-6: 1 s per expression (CP OD01-N3)

T, F = Truth.T, Truth.F
STATUS_CODES = {"SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE"}   # catalogue codes usable as upstream statuses


class _Unknown:
    __slots__ = ()

    def __repr__(self) -> str:
        return "UNKNOWN"


UNK = _Unknown()


@dataclass(frozen=True)
class Err:
    code: str
    msg: str


@dataclass(frozen=True)
class Qty:
    si: float
    dim: tuple[tuple[str, float], ...]       # sorted (dimension, exponent); () = dimensionless


@dataclass(frozen=True)
class EnumSet:
    items: frozenset[str]


@dataclass(frozen=True)
class Interval:
    lo: Qty
    hi: Qty


@dataclass(frozen=True)
class ObjSet:
    paths: tuple[str, ...]


@dataclass(frozen=True)
class Ctx:
    key: str                                  # a context key bound by an envelope lambda


class ResourceLimit(Exception):
    pass


class Budget:
    """CPU-time budget for one evaluation; checked every 256 steps."""

    __slots__ = ("deadline", "steps")

    def __init__(self, seconds: float = CPU_LIMIT_S):
        self.deadline = time.monotonic() + seconds
        self.steps = 0

    def tick(self) -> None:
        self.steps += 1
        if not self.steps & 0xFF and time.monotonic() > self.deadline:
            raise ResourceLimit(f"expression exceeded the {CPU_LIMIT_S:g} s CPU-time limit")


def is_bad(v: Any) -> bool:
    return v is UNK or isinstance(v, Err)


def worst(*vals: Any) -> Any:
    """ERROR before UNKNOWN (E absorbs); None when all are definite."""
    for v in vals:
        if isinstance(v, Err):
            return v
    for v in vals:
        if v is UNK:
            return UNK
    return None


# ------------------------------------------------------------------------------------------------ units
@cache
def unit_info(unit: str) -> tuple[float, float, tuple[tuple[str, float], ...], str]:
    """(scale, offset, dimension, SI unit string): si = value * scale + offset (offset only for affine units)."""
    u = parse_unit(unit)
    reg = registry()
    q0 = reg.Quantity(0.0, u).to_base_units()
    q1 = reg.Quantity(1.0, u).to_base_units()
    offset = float(q0.magnitude)
    scale = float(q1.magnitude) - offset
    dim = tuple(sorted((str(k), float(v)) for k, v in u.dimensionality.items()))
    return scale, offset, dim, str(q1.units) if dim else ""


def qty(value: Any, unit: Any) -> Any:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isinstance(unit, str):
        return Err("EXPR_TYPE_ERROR", "quantity needs a numeric value and a unit string")
    try:
        scale, offset, dim, _ = unit_info(unit)
    except UnitError:
        return Err("EXPR_TYPE_ERROR", f"unknown unit {unit!r}")
    if not math.isfinite(value):
        return Err("EXPR_TYPE_ERROR", "non-finite quantity")
    return Qty(float(value) * scale + offset, dim)


def num(v: Any) -> Any:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return Err("EXPR_TYPE_ERROR", "number literal is not a number")
    return Qty(float(v), ())


PREFERRED = ("V", "A", "s", "Hz", "K", "W", "ohm", "F", "H", "J", "C", "m", "kg")


@cache
def si_unit(dim: tuple[tuple[str, float], ...]) -> str:
    """SI unit string for a dimension: a named SI unit where one matches (V, A, s, Hz, K …), else base units."""
    if not dim:
        return ""
    for name in PREFERRED:
        if unit_info(name)[2] == dim:
            return name
    base = {"[length]": "m", "[mass]": "kg", "[time]": "s", "[current]": "A", "[temperature]": "K",
            "[substance]": "mol", "[luminosity]": "cd"}
    return "*".join(f"{base.get(d, d)}**{e:g}" for d, e in dim)


def dim_combine(a, b, sign: int):
    out: dict[str, float] = dict(a)
    for k, v in b:
        out[k] = out.get(k, 0.0) + sign * v
    return tuple(sorted((k, v) for k, v in out.items() if v != 0))


# ------------------------------------------------------------------------------------------------ bindings
def from_binding(raw: Any) -> Any:
    """Corpus README 'Binding values'."""
    if raw is None:
        return UNK
    if isinstance(raw, bool):
        return T if raw else F
    if isinstance(raw, (int, float)):
        return num(raw)
    if isinstance(raw, str):
        return raw
    if isinstance(raw, list):
        if all(isinstance(x, str) for x in raw):
            return EnumSet(frozenset(raw))
        return Err("EXPR_TYPE_ERROR", "list binding is not an enum set")
    if isinstance(raw, dict):
        if raw.get("unknown") is True:
            return UNK
        if "status" in raw:
            s = raw["status"]
            code = s if s in STATUS_CODES or s == "OUT_OF_MODEL_RANGE" else raw.get("code", "EXPR_TYPE_ERROR")
            return Err(code, f"upstream status {s}")
        if "qty" in raw and isinstance(raw["qty"], dict):
            return qty(raw["qty"].get("value"), raw["qty"].get("unit"))
        if "interval" in raw and isinstance(raw["interval"], dict):
            return interval(from_binding(raw["interval"].get("lo")), from_binding(raw["interval"].get("hi")))
    return Err("EXPR_TYPE_ERROR", f"unsupported binding value {raw!r}")


def lookup(bindings: Mapping[str, Any], key: str, ctx: Ctx | None, trace: list[str]) -> Any:
    raw: Any = None
    found = False
    if ctx is not None:
        layer = bindings.get("__contexts__", {}).get(ctx.key, {})
        if key in layer:
            raw, found = layer[key], True
    if not found and key in bindings:
        raw, found = bindings[key], True
    v = from_binding(raw) if found else UNK
    trace.append(f"{key}{'' if ctx is None else '[' + ctx.key + ']'} = {show(v)}")
    return v


def show(v: Any) -> str:
    if isinstance(v, Qty):
        u = si_unit(v.dim)
        return f"{v.si:.12g} {u}".strip()
    if isinstance(v, Truth):
        return v.value
    if isinstance(v, Err):
        return f"ERROR({v.code})"
    if isinstance(v, EnumSet):
        return "{" + ", ".join(sorted(v.items)) + "}"          # sorted: frozenset order depends on the hash seed
    if isinstance(v, Interval):
        return f"[{show(v.lo)}, {show(v.hi)}]"
    return repr(v)


# ------------------------------------------------------------------------------------------------ logic
def as_truth(v: Any) -> Any:
    if isinstance(v, Truth) or is_bad(v):
        return v
    return Err("EXPR_TYPE_ERROR", f"expected a boolean, got {type(v).__name__}")


def k3_not(a: Any) -> Any:
    a = as_truth(a)
    if is_bad(a):
        return a
    return F if a is T else T


def k3_and(vals: list[Any]) -> Any:
    vals = [as_truth(v) for v in vals]
    w = next((v for v in vals if isinstance(v, Err)), None)
    if w is not None:
        return w
    if F in vals:
        return F
    if UNK in vals:
        return UNK
    return T


def k3_or(vals: list[Any]) -> Any:
    vals = [as_truth(v) for v in vals]
    w = next((v for v in vals if isinstance(v, Err)), None)
    if w is not None:
        return w
    if T in vals:
        return T
    if UNK in vals:
        return UNK
    return F


def k3_implies(a: Any, b: Any) -> Any:
    return k3_or([k3_not(a), b])


# ------------------------------------------------------------------------------------------------ values
_CMP = {"eq": lambda x, y: x == y, "ne": lambda x, y: x != y, "lt": lambda x, y: x < y, "le": lambda x, y: x <= y,
        "gt": lambda x, y: x > y, "ge": lambda x, y: x >= y}


def compare(op: str, a: Any, b: Any) -> Any:
    w = worst(a, b)
    if w is not None:
        return w
    if isinstance(a, Qty) and isinstance(b, Qty):
        if a.dim != b.dim:
            return Err("EXPR_DIMENSION_ERROR", f"{op} compares different dimensions")
        return T if _CMP[op](a.si, b.si) else F
    if op in ("eq", "ne") and type(a) is type(b) and isinstance(a, (Truth, str)):
        same = a == b
        return T if (same if op == "eq" else not same) else F
    return Err("EXPR_TYPE_ERROR", f"{op} is not defined for {type(a).__name__} and {type(b).__name__}")


def arith(op: str, vals: list[Any]) -> Any:
    w = worst(*vals)
    if w is not None:
        return w
    if not all(isinstance(v, Qty) for v in vals):
        return Err("EXPR_TYPE_ERROR", f"{op} needs numbers or quantities")
    if op == "neg":
        return Qty(-vals[0].si, vals[0].dim)
    acc = vals[0]
    for v in vals[1:]:
        if op in ("add", "sub"):
            if v.dim != acc.dim:
                return Err("EXPR_DIMENSION_ERROR", f"{op} of different dimensions")
            acc = Qty(acc.si + v.si if op == "add" else acc.si - v.si, acc.dim)
        elif op == "mul":
            acc = Qty(acc.si * v.si, dim_combine(acc.dim, v.dim, 1))
        else:
            if v.si == 0:
                return Err("EXPR_TYPE_ERROR", "division by zero")       # no catalogue code (gap G-5)
            acc = Qty(acc.si / v.si, dim_combine(acc.dim, v.dim, -1))
    if not math.isfinite(acc.si):
        return Err("EXPR_TYPE_ERROR", "non-finite result")
    return acc


def interval(lo: Any, hi: Any) -> Any:
    w = worst(lo, hi)
    if w is not None:
        return w
    if not (isinstance(lo, Qty) and isinstance(hi, Qty)):
        return Err("EXPR_TYPE_ERROR", "interval endpoints must be quantities")
    if lo.dim != hi.dim:
        return Err("EXPR_DIMENSION_ERROR", "interval endpoints of different dimensions")
    if lo.si > hi.si:
        return Err("EXPR_TYPE_ERROR", "interval with lo > hi")             # S1 §4.8: lo > hi gives E
    return Interval(lo, hi)


def subset_of(a: Any, b: Any) -> Any:
    w = worst(a, b)
    if w is not None:
        return w
    if not (isinstance(a, Interval) and isinstance(b, Interval)):
        return Err("EXPR_TYPE_ERROR", "subset_of needs two intervals")
    if a.lo.dim != b.lo.dim:
        return Err("EXPR_DIMENSION_ERROR", "subset_of of different dimensions")
    return T if (b.lo.si <= a.lo.si and a.hi.si <= b.hi.si) else F


def member_in(a: Any, b: Any) -> Any:
    w = worst(a, b)
    if w is not None:
        return w
    if not (isinstance(a, str) and isinstance(b, EnumSet)):
        return Err("EXPR_TYPE_ERROR", "in needs an enum and an enum set")
    return T if a in b.items else F


K_MOD = {"SPWM": math.sqrt(3) / (2 * math.sqrt(2)), "SVPWM": 1 / math.sqrt(2), "SPWM_3H": 1 / math.sqrt(2)}


def k_mod(a: Any) -> Any:
    if is_bad(a):
        return a
    if not isinstance(a, str) or a not in K_MOD:
        return Err("EXPR_TYPE_ERROR", f"k_mod is not defined for {a!r}")       # TC-05 V4
    return Qty(K_MOD[a], ())


def math_fn(name: str, vals: list[Any]) -> Any:
    w = worst(*vals)
    if w is not None:
        return w
    if not vals or not all(isinstance(v, Qty) for v in vals) or len({v.dim for v in vals}) != 1:
        return Err("EXPR_TYPE_ERROR" if not all(isinstance(v, Qty) for v in vals) else "EXPR_DIMENSION_ERROR",
                   f"{name} needs quantities of one dimension")
    if name == "abs":
        return Qty(abs(vals[0].si), vals[0].dim)
    pick = min if name == "min" else max
    return Qty(pick(v.si for v in vals), vals[0].dim)


# ------------------------------------------------------------------------------------------------ structure
def _structure(bindings: Mapping[str, Any]) -> Any:
    s = bindings.get("__structure__")
    return s if isinstance(s, dict) else None


def select(name: str, filt: Any, bindings: Mapping[str, Any], trace: list[str]) -> Any:
    """objects / children / port / net on the FIXTURE model (corpus README), recorded in the trace (G7)."""
    v = _select(name, filt, bindings)
    shown = f"{len(v.paths)} member(s)" if isinstance(v, ObjSet) else show(v)
    trace.append(f"{name}({json_filter(filt)}) = {shown}")
    return v


def json_filter(filt: Any) -> str:
    return ", ".join(f"{k}={v}" for k, v in sorted(filt.items())) if isinstance(filt, dict) else ""


def _select(name: str, filt: Any, bindings: Mapping[str, Any]) -> Any:
    s = _structure(bindings)
    scope = bindings.get("__scope__", "")
    if s is None:
        return Err("EXPR_TYPE_ERROR", f"{name}: no design structure bound")
    filt = filt if isinstance(filt, dict) else {}
    if name in ("port", "net"):
        sep = ":" if name == "port" else "#"
        path = f"{scope}{sep}{filt.get('name', '')}"
        return ObjSet((path,) if path in s.get(name + "s", []) else ())
    role = filt.get("role")
    if not isinstance(role, str):
        return Err("EXPR_TYPE_ERROR", f"{name} needs a role filter")
    if role not in s.get("defined_roles", []):
        return Err("EXPR_TYPE_ERROR", f"role {role} is not defined")             # TC-06 V4
    if role in s.get("undetermined_roles", []):
        return UNK                                                            # STRUCTURE_UNDETERMINED
    within = "self" if name == "children" else filt.get("within", "stage")
    if within == "stage":
        keep = (lambda o: o.get("stage") == s.get("stage"))
    elif within == "parent":
        parent = scope.rsplit("/", 1)[0]
        keep = (lambda o: o.get("parent") == parent)
    else:
        keep = (lambda o: o.get("parent") == scope)
    return ObjSet(tuple(sorted(o["path"] for o in s.get("objects", []) if o.get("role") == role and keep(o))))


def members(sv: Any) -> tuple[str, ...]:
    return sv.paths if isinstance(sv, ObjSet) else ()


def count(sv: Any) -> Any:
    if is_bad(sv):
        return sv
    if not isinstance(sv, ObjSet):
        return Err("EXPR_TYPE_ERROR", "count needs a set")
    return Qty(float(len(sv.paths)), ())


def nonempty(sv: Any) -> Any:
    if is_bad(sv):
        return sv
    if not isinstance(sv, ObjSet):
        return Err("EXPR_TYPE_ERROR", "exists needs a set")
    return T if sv.paths else F


def fold(kind: str, sv: Any, vals: list[Any]) -> Any:
    """forall = AND fold, exists = OR fold; an undetermined set is U (S1 §4.8)."""
    if is_bad(sv):
        return sv
    if not isinstance(sv, ObjSet):
        return Err("EXPR_TYPE_ERROR", f"{kind} needs a set")
    return k3_and(vals) if kind == "forall" else k3_or(vals)


def aggregate(kind: str, keys: tuple[str, ...], vals: list[Any], trace: list[str]) -> Any:
    """max_over / min_over: any E -> E, else any U -> U; governing = arg-max/arg-min, ties by canonical key order."""
    w = worst(*vals)
    if w is not None:
        return w
    if not vals:
        return Err("EXPR_TYPE_ERROR", f"{kind} over an empty set")                # not fixed by the sources
    if not all(isinstance(v, Qty) for v in vals) or len({v.dim for v in vals}) != 1:
        return Err("EXPR_TYPE_ERROR", f"{kind} needs quantities of one dimension")
    best = 0
    for i in range(1, len(vals)):
        if (vals[i].si > vals[best].si) if kind == "max_over" else (vals[i].si < vals[best].si):
            best = i
    trace.append(f"governing={keys[best]} ({kind})")
    return vals[best]


def context_keys(bindings: Mapping[str, Any]) -> tuple[str, ...]:
    c = bindings.get("__contexts__")
    return tuple(sorted(c)) if isinstance(c, dict) else ()


def assigned_type(bindings: Mapping[str, Any], path: str, trace: list[str]) -> Any:
    return lookup(bindings, f"assigned_type@{path}", None, trace)


def barrier(filt: Any, bindings: Mapping[str, Any], trace: list[str]) -> Any:
    v = _barrier(filt, bindings)
    trace.append(f"path_crosses_barrier({json_filter(filt)}) = {show(v)}")
    return v


def _barrier(filt: Any, bindings: Mapping[str, Any]) -> Any:
    s = _structure(bindings)
    if s is None or not isinstance(filt, dict):
        return Err("EXPR_TYPE_ERROR", "path_crosses_barrier needs a structure and a from/to filter")
    v = s.get("paths", {}).get(f"{filt.get('from')}->{filt.get('to')}")
    if v is True:
        return T
    if v is False:
        return F
    if v is None:
        return UNK
    return Err("EXPR_TYPE_ERROR", "path search on an inconsistent structure")      # TC-10 V4


# ------------------------------------------------------------------------------------------------ limits/result
def static_limits(ast: Any) -> Err | None:
    total = [0]

    def walk(n: Any, depth: int) -> None:
        if depth > MAX_DEPTH:
            raise ResourceLimit(f"expression deeper than {MAX_DEPTH}")
        total[0] += 1
        if total[0] > MAX_NODES:
            raise ResourceLimit(f"expression larger than {MAX_NODES} nodes")
        if isinstance(n, dict):
            for v in n.values():
                if isinstance(v, (dict, list)):
                    walk(v, depth + 1)
        elif isinstance(n, list):
            for v in n:
                walk(v, depth + 1)
    try:
        walk(ast, 0)
    except ResourceLimit as e:
        return Err("EXPR_RESOURCE_LIMIT", str(e))
    return None


def to_evaluation(v: Any, trace: list[str]) -> Evaluation:
    tr = tuple(trace)
    if isinstance(v, Truth):
        return Evaluation(truth=v, value=None, error_code=None, trace=tr)
    if v is UNK:
        return Evaluation(truth=Truth.U, value=None, error_code=None, trace=tr)
    if isinstance(v, Err):
        return Evaluation(truth=Truth.E, value=None, error_code=v.code, trace=(*tr, v.msg))
    if isinstance(v, Qty):
        return Evaluation(truth=None, value={"value": v.si, "unit": si_unit(v.dim)}, error_code=None, trace=tr)
    if isinstance(v, Interval):
        return Evaluation(truth=None, value={"lo": v.lo.si, "hi": v.hi.si, "unit": si_unit(v.lo.dim)},
                          error_code=None, trace=tr)
    if isinstance(v, EnumSet):
        return Evaluation(truth=None, value=sorted(v.items), error_code=None, trace=tr)
    if isinstance(v, ObjSet):
        return Evaluation(truth=None, value=list(v.paths), error_code=None, trace=tr)
    return Evaluation(truth=None, value=v, error_code=None, trace=tr)


def literal(n: dict[str, Any]) -> Any:
    """Value of a literal node, or None if the node is not a literal."""
    if "bool" in n:
        return (T if n["bool"] else F) if isinstance(n["bool"], bool) else Err("EXPR_TYPE_ERROR", "bad bool literal")
    if "num" in n:
        return num(n["num"])
    if "qty" in n:
        q = n["qty"]
        return qty(q.get("value"), q.get("unit")) if isinstance(q, dict) else Err("EXPR_TYPE_ERROR", "bad qty")
    if "enum" in n:
        return n["enum"] if isinstance(n["enum"], str) else Err("EXPR_TYPE_ERROR", "bad enum literal")
    return None


FUNCTIONS = {"objects", "children", "port", "net", "count", "exists", "forall", "implies", "min_over", "max_over",
             "abs", "min", "max", "k_mod", "assigned_type", "path_crosses_barrier"}      # CP §2.6 fixed list
OPS = {"and", "or", "not", "implies", "eq", "ne", "lt", "le", "gt", "ge", "add", "sub", "mul", "div", "neg", "in",
       "subset_of"}
ARITY = {"not": (1, 1), "neg": (1, 1), "implies": (2, 2), "eq": (2, 2), "ne": (2, 2), "lt": (2, 2), "le": (2, 2),
         "gt": (2, 2), "ge": (2, 2), "sub": (2, 2), "div": (2, 2), "in": (2, 2), "subset_of": (2, 2),
         "and": (2, None), "or": (2, None), "add": (2, None), "mul": (2, None)}


def arity_ok(op: str, n: int) -> bool:
    lo, hi = ARITY[op]
    return n >= lo and (hi is None or n <= hi)
