"""Value model and semantics of the production evaluator (MOD-06, I-6), from the GD-01 spike (DR-050).

Grown from ``spikes/gd01/common/semantics.py`` (engine A, owner 2026-12-07). Changes against the spike approved in
DR-053 (owner 2026-12-08):

- division by zero, a selector over an undefined role and a path search on an inconsistent structure give
  ``EXPR_ARITHMETIC_ERROR`` (G-5, OQ-5) instead of the generic type error;
- a selector may name several roles (role-union, GD-01 decision 3): ``{"role": ["CONTROLLED_SWITCH", "CLAMP_PATH"]}``;
- ``OUT_OF_MODEL_RANGE`` is a catalogued upstream status (GD01-N-13);
- envelope aggregation reports the governing context as a value, not only as trace text (RC-072).

Further changes found while building and in review, proposed to the owner (``tasks/S2-EVAL/RESULT_r2.md``):
non-finite numbers, malformed binds, context layers and status values are ERROR, not silent (S2E-N-08); logarithmic
units are refused (S2E-N-07); margins convert as differences.

Contents: the value model (truth T/F, UNKNOWN, ERROR with a catalogue code, quantity in SI with a dimension, enum,
enum set, interval, object set); strong Kleene logic with ERROR absorbing (S1 Rev 0.2 §4.8,
``contracts/fixtures/k3_truth_table.json``); quantity arithmetic and comparison with run-time dimension checks (units
from the OD-02 unit library through ``peep.parameters.units``); the structural functions; quantifier folds and envelope
aggregation; static limits and the CPU-time budget (GD01-N-12). Every function is total: faults are values.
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

MAX_DEPTH = 32               # NEW (v0, CL-11c); GD01-N-12
MAX_NODES = 2_000            # NEW (v0, CL-11c); GD01-N-12
CPU_LIMIT_S = 1.0            # I-6: 1 s per expression (CP OD01-N3)
BUDGET_STRIDE = 0xFF         # clock read every 256 steps (GD01-N-12)

T, F = Truth.T, Truth.F
# catalogue codes an upstream value may carry as its status (GD01-N-08, GD01-N-13)
# catalogued upstream statuses; INVALID_INPUT and PARAM_RANGE_VIOLATION are method statuses passed through by runs
# (S2-RUN-b, S2RB-N-06); UNKNOWN_INPUT is bound as UNKNOWN (no value), never as a status
# MISSING_COMPONENT_DATA: an assigned component revision lacks a read-through fact (C.12 MOD-07; S3-COMP, DR-066)
STATUS_CODES = frozenset({"SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "INVALID_INPUT",
                          "PARAM_RANGE_VIOLATION", "MISSING_COMPONENT_DATA",
                          "SOLVER_DIVERGED"})                   # D.6 failure state DIVERGED (S3-THERM, DR-069)

ARITH = "EXPR_ARITHMETIC_ERROR"
TYPE = "EXPR_TYPE_ERROR"
DIM = "EXPR_DIMENSION_ERROR"


class _Unknown:
    __slots__ = ()

    def __repr__(self) -> str:
        return "UNKNOWN"


UNK = _Unknown()


@dataclass(frozen=True, slots=True)
class Err:
    code: str
    msg: str


@dataclass(frozen=True, slots=True)
class Qty:
    si: float
    dim: tuple[tuple[str, float], ...]       # sorted (dimension, exponent); () = dimensionless


@dataclass(frozen=True, slots=True)
class EnumSet:
    items: frozenset[str]


@dataclass(frozen=True, slots=True)
class Interval:
    lo: Qty
    hi: Qty


@dataclass(frozen=True, slots=True)
class ObjSet:
    paths: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Ctx:
    key: str                                  # a context key bound by an envelope lambda


class ResourceLimit(Exception):
    pass


class Budget:
    """CPU-time budget for one evaluation; the clock is read every 256 steps (GD01-N-12)."""

    __slots__ = ("deadline", "steps")

    def __init__(self, seconds: float = CPU_LIMIT_S):
        self.deadline = time.monotonic() + seconds
        self.steps = 0

    def tick(self) -> None:
        self.steps += 1
        if not self.steps & BUDGET_STRIDE and time.monotonic() > self.deadline:
            raise ResourceLimit(f"expression exceeded the {CPU_LIMIT_S:g} s CPU-time limit")


def is_bad(v: Any) -> bool:
    return v is UNK or type(v) is Err


def worst(*vals: Any) -> Any:
    """ERROR before UNKNOWN (E absorbs); None when all are definite."""
    unk = False
    for v in vals:
        if type(v) is Err:
            return v
        if v is UNK:
            unk = True
    return UNK if unk else None


# ------------------------------------------------------------------------------------------------ units
@cache
def unit_info(unit: str) -> tuple[float, float, tuple[tuple[str, float], ...], str]:
    """(scale, offset, dimension, SI unit string): si = value * scale + offset (offset only for affine units).

    Only linear units (multiplicative or affine, e.g. V, kV, degC) are accepted. A logarithmic unit (dB, dBm) is not
    linear, so no scale/offset describes it; it is refused with UnitError instead of being converted wrongly
    (S2E-N-07, found in review PR-S2EVAL-002).
    """
    u = parse_unit(unit)
    reg = registry()
    q0 = reg.Quantity(0.0, u).to_base_units()
    q1 = reg.Quantity(1.0, u).to_base_units()
    q2 = reg.Quantity(2.0, u).to_base_units()
    offset = float(q0.magnitude)
    scale = float(q1.magnitude) - offset
    if not math.isclose(float(q2.magnitude) - offset, 2 * scale, rel_tol=1e-12, abs_tol=0.0) or scale == 0:
        raise UnitError(f"unit {unit!r} is not linear (logarithmic units are not supported in expressions)")
    dim = tuple(sorted((str(k), float(v)) for k, v in u.dimensionality.items()))
    return scale, offset, dim, str(q1.units) if dim else ""


def qty(value: Any, unit: Any) -> Any:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isinstance(unit, str):
        return Err(TYPE, "quantity needs a numeric value and a unit string")
    try:
        scale, offset, dim, _ = unit_info(unit)
    except UnitError:
        return Err(TYPE, f"unit {unit!r} not accepted (unknown or not linear)")
    if not math.isfinite(value):
        return Err(TYPE, "non-finite quantity")
    return Qty(float(value) * scale + offset, dim)


def num(v: Any) -> Any:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return Err(TYPE, "number literal is not a number")
    if not math.isfinite(v):
        return Err(TYPE, "non-finite number")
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


def to_unit(value_si: float, dim: tuple[tuple[str, float], ...], unit: str, *, difference: bool = False) -> float | None:
    """A quantity in SI expressed in ``unit``; None when the unit does not have the quantity's dimension.

    ``difference``: the value is a difference of two quantities (a margin), so an affine unit's offset does not apply
    (125 degC vs 150 degC is a 25 degC margin, not -248.15 degC; PR-S2EVAL-002).
    """
    try:
        scale, offset, udim, _ = unit_info(unit if unit != "1" else "dimensionless")
    except UnitError:
        return None
    if udim != dim or scale == 0:
        return None
    return value_si / scale if difference else (value_si - offset) / scale


@cache
def dim_combine(a, b, sign: int):
    out: dict[str, float] = dict(a)
    for k, v in b:
        out[k] = out.get(k, 0.0) + sign * v
    return tuple(sorted((k, v) for k, v in out.items() if v != 0))


# ------------------------------------------------------------------------------------------------ bindings
def from_binding(raw: Any) -> Any:
    """Binding value -> engine value (GD-01 corpus README 'Binding values'; GD01-N-02)."""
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
        return Err(TYPE, "list binding is not an enum set")
    if isinstance(raw, dict):
        if raw.get("unknown") is True:
            return UNK
        if "status" in raw:
            s = raw["status"]
            # only catalogued upstream statuses pass through; any other status is a binding fault (PR-S2EVAL-010)
            return Err(s if isinstance(s, str) and s in STATUS_CODES else TYPE, f"upstream status {s!r}")
        if "qty" in raw and isinstance(raw["qty"], dict):
            return qty(raw["qty"].get("value"), raw["qty"].get("unit"))
        if "interval" in raw and isinstance(raw["interval"], dict):
            return interval(from_binding(raw["interval"].get("lo")), from_binding(raw["interval"].get("hi")))
    return Err(TYPE, f"unsupported binding value {raw!r}")


class Bindings:
    """Bindings with each raw value converted at most once (DR-050: binding conversion once per run).

    Build one per calculation run with ``prepare_bindings`` and pass it to every ``evaluate`` of that run; the
    conversion cache is shared. The raw mapping must not change while a ``Bindings`` built from it is in use.
    ``scoped(path)`` gives the same bindings checked for one scope object (``__self__`` / ``__scope__``), sharing
    the cache: cache keys are full binding keys, so the object does not change what a key converts to.
    """

    __slots__ = ("_cache", "contexts", "raw", "scope", "self_path", "structure")

    def __init__(self, raw: Mapping[str, Any], _cache: dict | None = None, _self: Any = None, _scope: Any = None):
        self.raw = raw
        c = raw.get("__contexts__")
        self.contexts: Mapping[str, Mapping[str, Any]] = c if isinstance(c, Mapping) else {}
        s = raw.get("__structure__")
        self.structure: Mapping | None = s if isinstance(s, Mapping) else None
        sc = raw.get("__scope__", "") if _scope is None else _scope
        self.scope: str = sc if isinstance(sc, str) else ""
        sp = raw.get("__self__") if _self is None else _self
        self.self_path: str | None = sp if isinstance(sp, str) else None
        self._cache: dict[tuple[str | None, str], Any] = {} if _cache is None else _cache

    def scoped(self, path: str) -> Bindings:
        return Bindings(self.raw, self._cache, path, path)

    def context_keys(self) -> tuple[str, ...]:
        return tuple(sorted(self.contexts))

    def lookup(self, key: str, ctx: Ctx | None, trace: list[str]) -> Any:
        """Value of a binding key (UNKNOWN when absent; never defaulted); the context layer first, then design-wide."""
        ck = (None if ctx is None else ctx.key, key)
        hit = self._cache.get(ck)
        if hit is None:
            raw: Any = _MISSING
            bad_layer = False
            if ctx is not None:
                layer = self.contexts.get(ctx.key)
                if not isinstance(layer, Mapping):
                    bad_layer = True                     # never fall back silently (PR-S2EVAL-021, -025: null too)
                elif key in layer:
                    raw = layer[key]
            if bad_layer:
                v: Any = Err(TYPE, f"context layer {ctx.key!r} is not a mapping")
            else:
                if raw is _MISSING:
                    raw = self.raw.get(key, _MISSING)
                v = UNK if raw is _MISSING else from_binding(raw)
            hit = (v, f"{key}{'' if ctx is None else '[' + ctx.key + ']'} = {show(v)}")
            self._cache[ck] = hit
        trace.append(hit[1])
        return hit[0]


_MISSING = object()


def prepare_bindings(raw: Mapping[str, Any] | Bindings) -> Bindings:
    return raw if isinstance(raw, Bindings) else Bindings(raw)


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
    return Err(TYPE, f"expected a boolean, got {type(v).__name__}")


def k3_not(a: Any) -> Any:
    a = as_truth(a)
    if is_bad(a):
        return a
    return F if a is T else T


def k3_and(vals: list[Any]) -> Any:
    vals = [as_truth(v) for v in vals]
    w = next((v for v in vals if type(v) is Err), None)
    if w is not None:
        return w
    if F in vals:
        return F
    if UNK in vals:
        return UNK
    return T


def k3_or(vals: list[Any]) -> Any:
    vals = [as_truth(v) for v in vals]
    w = next((v for v in vals if type(v) is Err), None)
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
    if type(a) is Qty and type(b) is Qty:
        if a.dim != b.dim:
            return Err(DIM, f"{op} compares different dimensions")
        return T if _CMP[op](a.si, b.si) else F
    if op in ("eq", "ne") and type(a) is type(b) and isinstance(a, (Truth, str)):
        same = a == b
        return T if (same if op == "eq" else not same) else F
    return Err(TYPE, f"{op} is not defined for {type(a).__name__} and {type(b).__name__}")


def arith(op: str, vals: list[Any]) -> Any:
    w = worst(*vals)
    if w is not None:
        return w
    if not all(type(v) is Qty for v in vals):
        return Err(TYPE, f"{op} needs numbers or quantities")
    if op == "neg":
        return Qty(-vals[0].si, vals[0].dim)
    acc = vals[0]
    for v in vals[1:]:
        if op in ("add", "sub"):
            if v.dim != acc.dim:
                return Err(DIM, f"{op} of different dimensions")
            acc = Qty(acc.si + v.si if op == "add" else acc.si - v.si, acc.dim)
        elif op == "mul":
            acc = Qty(acc.si * v.si, dim_combine(acc.dim, v.dim, 1))
        else:
            if v.si == 0:
                return Err(ARITH, "division by zero")                      # DR-053 item 2
            acc = Qty(acc.si / v.si, dim_combine(acc.dim, v.dim, -1))
    if not math.isfinite(acc.si):
        return Err(ARITH, "arithmetic overflow (non-finite result)")       # S2E-N-02
    return acc


def interval(lo: Any, hi: Any) -> Any:
    w = worst(lo, hi)
    if w is not None:
        return w
    if not (type(lo) is Qty and type(hi) is Qty):
        return Err(TYPE, "interval endpoints must be quantities")
    if lo.dim != hi.dim:
        return Err(DIM, "interval endpoints of different dimensions")
    if lo.si > hi.si:
        return Err(TYPE, "interval with lo > hi")                         # S1 §4.8: lo > hi gives E
    return Interval(lo, hi)


def subset_of(a: Any, b: Any) -> Any:
    w = worst(a, b)
    if w is not None:
        return w
    if not (type(a) is Interval and type(b) is Interval):
        return Err(TYPE, "subset_of needs two intervals")
    if a.lo.dim != b.lo.dim:
        return Err(DIM, "subset_of of different dimensions")
    return T if (b.lo.si <= a.lo.si and a.hi.si <= b.hi.si) else F


def member_in(a: Any, b: Any) -> Any:
    w = worst(a, b)
    if w is not None:
        return w
    if not (isinstance(a, str) and type(b) is EnumSet):
        return Err(TYPE, "in needs an enum and an enum set")
    return T if a in b.items else F


# GD01-N-10 (DR-053): SPWM with 3rd harmonic grouped with SVPWM, as WP4A §11.4 does
K_MOD = {"SPWM": math.sqrt(3) / (2 * math.sqrt(2)), "SVPWM": 1 / math.sqrt(2), "SPWM_3H": 1 / math.sqrt(2)}


def k_mod(a: Any) -> Any:
    if is_bad(a):
        return a
    if not isinstance(a, str) or a not in K_MOD:
        return Err(TYPE, f"k_mod is not defined for {a!r}")                 # TC-05 V4
    return Qty(K_MOD[a], ())


def math_fn(name: str, vals: list[Any]) -> Any:
    w = worst(*vals)
    if w is not None:
        return w
    if not vals or not all(type(v) is Qty for v in vals):
        return Err(TYPE, f"{name} needs quantities")
    if len({v.dim for v in vals}) != 1:
        return Err(DIM, f"{name} needs quantities of one dimension")
    if name == "abs":
        return Qty(abs(vals[0].si), vals[0].dim)
    pick = min if name == "min" else max
    return Qty(pick(v.si for v in vals), vals[0].dim)


# ------------------------------------------------------------------------------------------------ structure
def roles_of(filt: Mapping[str, Any]) -> tuple[str, ...] | None:
    """The role filter as a tuple: one role, or a role-union (GD-01 decision 3). None when malformed."""
    r = filt.get("role")
    if isinstance(r, str):
        return (r,)
    if isinstance(r, list) and r and all(isinstance(x, str) for x in r) and len(set(r)) == len(r):
        return tuple(r)
    return None


def select(name: str, filt: Any, b: Bindings, trace: list[str]) -> Any:
    """objects / children / port / net (GD01-N-03), recorded in the trace (CP §2.6 G7)."""
    v = _select(name, filt, b)
    shown = f"{len(v.paths)} member(s)" if isinstance(v, ObjSet) else show(v)
    trace.append(f"{name}({json_filter(filt)}) = {shown}")
    return v


def json_filter(filt: Any) -> str:
    if not isinstance(filt, dict):
        return ""
    return ", ".join(f"{k}={'|'.join(v) if isinstance(v, list) else v}" for k, v in sorted(filt.items()))


def _select(name: str, filt: Any, b: Bindings) -> Any:
    s = b.structure
    if s is None:
        return Err(TYPE, f"{name}: no design structure bound")
    filt = filt if isinstance(filt, dict) else {}
    if name in ("port", "net"):
        sep = ":" if name == "port" else "#"
        path = f"{b.scope}{sep}{filt.get('name', '')}"
        return ObjSet((path,) if path in s.get(name + "s", []) else ())
    roles = roles_of(filt)
    if roles is None:
        return Err(TYPE, f"{name} needs a role filter (a role or a list of distinct roles)")
    defined = s.get("defined_roles", [])
    missing = [r for r in roles if r not in defined]
    if missing:
        return Err(ARITH, f"role {', '.join(missing)} is not defined")      # TC-06 V4; DR-053 item 2
    undetermined = s.get("undetermined_roles", [])
    if any(r in undetermined for r in roles):
        return UNK                                                            # STRUCTURE_UNDETERMINED
    within = "self" if name == "children" else filt.get("within", "stage")
    if within == "stage":
        stage = s.get("stage")

        def keep(o: dict) -> bool:
            return o.get("stage") == stage
    elif within == "parent":
        parent = b.scope.rsplit("/", 1)[0]

        def keep(o: dict) -> bool:
            return o.get("parent") == parent
    else:
        scope = b.scope

        def keep(o: dict) -> bool:
            return o.get("parent") == scope
    wanted = set(roles)
    return ObjSet(tuple(sorted(o["path"] for o in s.get("objects", []) if o.get("role") in wanted and keep(o))))


def members(sv: Any) -> tuple[str, ...]:
    return sv.paths if isinstance(sv, ObjSet) else ()


def count(sv: Any) -> Any:
    if is_bad(sv):
        return sv
    if not isinstance(sv, ObjSet):
        return Err(TYPE, "count needs a set")
    return Qty(float(len(sv.paths)), ())


def nonempty(sv: Any) -> Any:
    if is_bad(sv):
        return sv
    if not isinstance(sv, ObjSet):
        return Err(TYPE, "exists needs a set")
    return T if sv.paths else F


def fold(kind: str, sv: Any, vals: list[Any]) -> Any:
    """forall = AND fold, exists = OR fold; an undetermined set is U (S1 §4.8; GD01-N-04)."""
    if is_bad(sv):
        return sv
    if not isinstance(sv, ObjSet):
        return Err(TYPE, f"{kind} needs a set")
    return k3_and(vals) if kind == "forall" else k3_or(vals)


def aggregate(kind: str, keys: tuple[str, ...], vals: list[Any]) -> tuple[Any, str | None]:
    """max_over / min_over -> (value, governing key).

    Any E -> E, else any U -> U; an empty set is ERROR (GD01-N-09); governing = arg-max / arg-min, ties to the first
    key in canonical (sorted) order (RC-072, DR-053 item 3).
    """
    w = worst(*vals)
    if w is not None:
        return w, None
    if not vals:
        return Err(TYPE, f"{kind} over an empty set"), None
    if not all(type(v) is Qty for v in vals):
        return Err(TYPE, f"{kind} needs quantities"), None
    if len({v.dim for v in vals}) != 1:
        return Err(DIM, f"{kind} needs quantities of one dimension"), None
    best = 0
    for i in range(1, len(vals)):
        if (vals[i].si > vals[best].si) if kind == "max_over" else (vals[i].si < vals[best].si):
            best = i
    return vals[best], keys[best]


def barrier(filt: Any, b: Bindings, trace: list[str]) -> Any:
    v = _barrier(filt, b)
    trace.append(f"path_crosses_barrier({json_filter(filt)}) = {show(v)}")
    return v


def _barrier(filt: Any, b: Bindings) -> Any:
    s = b.structure
    if s is None or not isinstance(filt, dict):
        return Err(TYPE, "path_crosses_barrier needs a structure and a from/to filter")
    paths = s.get("paths", {})
    v = paths.get(f"{filt.get('from')}->{filt.get('to')}") if isinstance(paths, Mapping) else "inconsistent"
    if v is True:
        return T
    if v is False:
        return F
    if v is None:
        return UNK
    return Err(ARITH, "path search on an inconsistent structure")           # TC-10 V4; DR-053 item 2


# ------------------------------------------------------------------------------------------------ limits/result
def static_limits(ast: Any) -> Err | None:
    """Depth and size limits before anything is evaluated (GD01-N-12); iterative, so no recursion fault."""
    total = 0
    stack: list[tuple[Any, int]] = [(ast, 0)]
    while stack:
        n, depth = stack.pop()
        if depth > MAX_DEPTH:
            return Err("EXPR_RESOURCE_LIMIT", f"expression deeper than {MAX_DEPTH}")
        total += 1
        if total > MAX_NODES:
            return Err("EXPR_RESOURCE_LIMIT", f"expression larger than {MAX_NODES} nodes")
        if isinstance(n, dict):
            stack.extend((v, depth + 1) for v in n.values() if isinstance(v, (dict, list)))
        elif isinstance(n, list):
            stack.extend((v, depth + 1) for v in n)
    return None


def to_evaluation(v: Any, trace: list[str], governing: str | None = None, deciding: tuple[str, ...] = ()) -> Evaluation:
    tr = tuple(trace)
    if isinstance(v, Truth):
        return Evaluation(truth=v, value=None, error_code=None, trace=tr, governing_context=governing, deciding=deciding)
    if v is UNK:      # nothing was decided, so no context decided it (PR-S2EVAL-015)
        return Evaluation(truth=Truth.U, value=None, error_code=None, trace=tr)
    if isinstance(v, Err):
        return Evaluation(truth=Truth.E, value=None, error_code=v.code, trace=(*tr, v.msg))
    if isinstance(v, Qty):
        val: Any = {"value": v.si, "unit": si_unit(v.dim)}
    elif isinstance(v, Interval):
        val = {"lo": v.lo.si, "hi": v.hi.si, "unit": si_unit(v.lo.dim)}
    elif isinstance(v, EnumSet):
        val = sorted(v.items)
    elif isinstance(v, ObjSet):
        val = list(v.paths)
    else:
        val = v
    return Evaluation(truth=None, value=val, error_code=None, trace=tr, governing_context=governing)


def literal(n: dict[str, Any]) -> Any:
    """Value of a literal node, or None if the node is not a literal."""
    if "bool" in n:
        return (T if n["bool"] else F) if isinstance(n["bool"], bool) else Err(TYPE, "bad bool literal")
    if "num" in n:
        return num(n["num"])
    if "qty" in n:
        q = n["qty"]
        return qty(q.get("value"), q.get("unit")) if isinstance(q, dict) else Err(TYPE, "bad qty literal")
    if "enum" in n:
        return n["enum"] if isinstance(n["enum"], str) else Err(TYPE, "bad enum literal")
    return None


FUNCTIONS = frozenset({"objects", "children", "port", "net", "count", "exists", "forall", "implies", "min_over",
                       "max_over", "abs", "min", "max", "k_mod", "assigned_type", "path_crosses_barrier"})  # CP §2.6
OPS = frozenset({"and", "or", "not", "implies", "eq", "ne", "lt", "le", "gt", "ge", "add", "sub", "mul", "div", "neg",
                 "in", "subset_of"})
ARITY = {"not": (1, 1), "neg": (1, 1), "implies": (2, 2), "eq": (2, 2), "ne": (2, 2), "lt": (2, 2), "le": (2, 2),
         "gt": (2, 2), "ge": (2, 2), "sub": (2, 2), "div": (2, 2), "in": (2, 2), "subset_of": (2, 2),
         "and": (2, None), "or": (2, None), "add": (2, None), "mul": (2, None)}


def arity_ok(op: str, n: int) -> bool:
    lo, hi = ARITY[op]
    return n >= lo and (hi is None or n <= hi)
