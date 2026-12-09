"""MM-07.04 curve store: validation and evaluation of datasheet curves (Rev 3.0 D.8; task S3-COMP, DR-066 item 5).

D.8: "typed axes and units ...; the source datasheet revision, page and figure; digitisation method and uncertainty;
the interpolation method per axis (LINEAR, LOG, SPLINE); the extrapolation policy: FORBIDDEN by default, CLAMP or
LINEAR only by declaration". A curve is a rectilinear grid: one strictly increasing value list per typed axis and an
N-dimensional array of the typed value. Evaluation is multilinear in each axis' interpolation coordinate (x, or ln x
for LOG). A point outside the grid on any axis is OUT_OF_MODEL_RANGE: with the default FORBIDDEN no value is returned
(never extrapolated); with a declared CLAMP or LINEAR the value is returned and flagged. Pure: no database.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from typing import Any

from peep.components.vocabulary import DESIGNATORS, EXTRAPOLATION, INTERPOLATION, QUANTITIES
from peep.parameters.units import UnitError, convert
from peep.shared.errors import PortError

MAX_AXES = 4
MAX_POINTS = 20000
OOMR = "OUT_OF_MODEL_RANGE"


@dataclass(frozen=True)
class CurveValue:
    value: float | None
    status: str                        # OK | OUT_OF_MODEL_RANGE
    note: str | None = None


def _bad(msg: str, **details: Any) -> PortError:
    return PortError("REQ_SCHEMA_INVALID", f"curve: {msg}", details={"field": "curve", **details})


def _finite(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def typed_quantity(name: str, value: Any, unit: Any, what: str) -> float:
    """``value`` in ``unit`` as a magnitude in the canonical unit of the typed quantity ``name`` (UNIT_DIMENSION_MISMATCH
    for a unit of another dimension; REQ_SCHEMA_INVALID for an unknown name or a non-number)."""
    canonical = QUANTITIES.get(name)
    if canonical is None:
        raise PortError("REQ_SCHEMA_INVALID", f"{what}: {name!r} is not a typed quantity "
                        f"({', '.join(sorted(QUANTITIES))})", details={"field": what})
    if not _finite(value):
        raise PortError("REQ_SCHEMA_INVALID", f"{what}: {name} needs a finite number", details={"field": what})
    try:
        out = convert(float(value), unit if isinstance(unit, str) else None, canonical)
    except UnitError as e:
        raise PortError("UNIT_DIMENSION_MISMATCH", f"{what}: {name} in {unit!r}: {e}",
                        details={"unit": unit, "expected_dimension": canonical, "definition": name}) from e
    if not math.isfinite(out):                 # finite after conversion too (PR-S3COMP-005)
        raise PortError("REQ_SCHEMA_INVALID", f"{what}: {name} is not finite in {canonical}", details={"field": what})
    return out


def _shape_ok(values: Any, dims: list[int]) -> bool:
    if not dims:
        return _finite(values)
    return isinstance(values, list) and len(values) == dims[0] and all(_shape_ok(v, dims[1:]) for v in values)


def _scale(values: Any, factor_fn) -> Any:
    return [_scale(v, factor_fn) for v in values] if isinstance(values, list) else factor_fn(values)


def normalise(doc: Any) -> dict[str, Any]:
    """The stored form of a curve document: axes and values converted to canonical units, policy defaulted to FORBIDDEN.
    Refuses an untyped axis, a grid that is not strictly increasing, a shape mismatch or an undeclared policy value."""
    if not isinstance(doc, dict):
        raise _bad("a curve is an object")
    axes, val = doc.get("axes"), doc.get("value")
    if not isinstance(axes, list) or not 1 <= len(axes) <= MAX_AXES:
        raise _bad(f"axes: 1 to {MAX_AXES} typed axes")
    out_axes = []
    for i, a in enumerate(axes):
        if not isinstance(a, dict) or set(a) - {"name", "unit", "interpolation", "values"}:
            raise _bad(f"axes[{i}] has the fields name, unit, interpolation, values")
        interp = a.get("interpolation", "LINEAR")
        if interp not in INTERPOLATION:
            raise _bad(f"axes[{i}].interpolation {interp!r} is not one of {', '.join(INTERPOLATION)}")
        xs = a.get("values")
        if not isinstance(xs, list) or len(xs) < 2 or not all(_finite(x) for x in xs):
            raise _bad(f"axes[{i}].values: at least two finite numbers")
        conv = [typed_quantity(a.get("name"), x, a.get("unit"), f"axes[{i}]") for x in xs]
        if any(b <= a for a, b in itertools.pairwise(conv)):
            raise _bad(f"axes[{i}].values must be strictly increasing")
        if interp == "LOG" and conv[0] <= 0:
            raise _bad(f"axes[{i}]: a LOG axis needs positive values")
        out_axes.append({"name": a["name"], "unit": QUANTITIES[a["name"]], "interpolation": interp, "values": conv})
    names = [a["name"] for a in out_axes]
    if len(set(names)) != len(names):
        raise _bad("axis names must differ")
    if not isinstance(val, dict) or set(val) - {"name", "unit", "values"}:
        raise _bad("value has the fields name, unit, values")
    dims = [len(a["values"]) for a in out_axes]
    if math.prod(dims) > MAX_POINTS:
        raise _bad(f"at most {MAX_POINTS} grid points")
    if not _shape_ok(val.get("values"), dims):
        raise _bad(f"value.values must be a nested list of finite numbers of shape {dims}")
    vname = val.get("name")
    one = typed_quantity(vname, 1.0, val.get("unit"), "value")
    zero = typed_quantity(vname, 0.0, val.get("unit"), "value")
    values = _scale(val["values"], lambda v: zero + (one - zero) * float(v))       # affine (degC) safe
    if not _shape_ok(values, dims):                                                 # finite after conversion
        raise _bad("value.values are not finite in the canonical unit")
    policy = doc.get("extrapolation", "FORBIDDEN")
    if policy not in EXTRAPOLATION:
        raise _bad(f"extrapolation {policy!r} is not one of {', '.join(EXTRAPOLATION)}")
    designator = doc.get("designator", "TYP")
    if designator not in DESIGNATORS:
        raise _bad(f"designator {designator!r} is not one of {', '.join(DESIGNATORS)}")
    extra = set(doc) - {"axes", "value", "extrapolation", "designator", "conditions", "source", "digitisation"}
    if extra:
        raise _bad(f"unknown fields {sorted(extra)}")
    dig = doc.get("digitisation")
    if not isinstance(dig, dict) or set(dig) - {"method", "uncertainty"} or not isinstance(dig.get("method"), str) \
            or not dig["method"].strip():
        raise _bad("digitisation: {\"method\": text, \"uncertainty\": {\"rel\": number ≥ 0, \"abs\": number ≥ 0}} "
                   "(uncertainty optional) is required (D.8)")
    unc = dig.get("uncertainty")
    if unc is not None and (not isinstance(unc, dict) or not unc or set(unc) - {"rel", "abs"}
                            or not all(_finite(x) and x >= 0 for x in unc.values())):
        raise _bad("digitisation.uncertainty is {\"rel\": finite ≥ 0} and/or {\"abs\": finite ≥ 0} (D.8; PR-S3COMP-011)")
    return {"axes": out_axes, "value": {"name": vname, "unit": QUANTITIES[vname], "values": values},
            "extrapolation": policy, "designator": designator, "digitisation": dig}


def _coord(x: float, interp: str) -> float:
    return math.log(x) if interp == "LOG" else x


def evaluate(doc: dict[str, Any], point: dict[str, float]) -> CurveValue:
    """The curve's value at ``point`` (axis name -> magnitude in the axis' canonical unit). A missing axis or a
    non-finite coordinate is REQ_SCHEMA_INVALID; outside the grid see the module text."""
    axes = doc["axes"]
    missing = [a["name"] for a in axes if a["name"] not in point]
    if missing:
        raise _bad(f"the point has no value for axis {', '.join(missing)}")
    conds = doc.get("conditions") or {}
    unknown = sorted(n for n in point if n not in {a["name"] for a in axes} and n not in conds)
    if unknown:                                # PR-S3COMP-011: a coordinate the curve does not have is refused
        raise _bad(f"{', '.join(unknown)} is neither an axis nor a condition of the curve")
    other = [f"{n} = {point[n]:g} {conds[n]['unit']} (curve recorded at {conds[n]['value']:g})" for n in sorted(point)
             if n in conds and not math.isclose(float(point[n]), float(conds[n]["value"]), rel_tol=1e-9, abs_tol=1e-12)]
    if other:                                  # another value of a recorded condition: never answered silently
        return CurveValue(None, OOMR, "; ".join(other) + " — the curve holds no data for these conditions")
    policy = doc.get("extrapolation", "FORBIDDEN")
    idx: list[tuple[int, float]] = []          # (lower grid index, weight of the upper neighbour) per axis
    outside: list[str] = []
    for a in axes:
        x = point[a["name"]]
        if not _finite(x):
            raise _bad(f"{a['name']} needs a finite number")
        xs = a["values"]
        lo_x, hi_x = xs[0], xs[-1]
        if x < lo_x or x > hi_x:
            outside.append(f"{a['name']} = {x:g} {a['unit']} outside [{lo_x:g}, {hi_x:g}]")
            if policy == "FORBIDDEN":
                continue
            if policy == "CLAMP":
                x = min(max(x, lo_x), hi_x)
        if a["interpolation"] == "LOG" and x <= 0:
            return CurveValue(None, OOMR, f"{a['name']} = {x:g} is not positive on a LOG axis")
        j = 0 if x <= xs[0] else len(xs) - 2 if x >= xs[-1] else max(k for k in range(len(xs) - 1) if xs[k] <= x)
        c0, c1, cx = _coord(xs[j], a["interpolation"]), _coord(xs[j + 1], a["interpolation"]), _coord(x, a["interpolation"])
        idx.append((j, (cx - c0) / (c1 - c0)))
    if outside and policy == "FORBIDDEN":
        return CurveValue(None, OOMR, "; ".join(outside) + " (extrapolation FORBIDDEN, D.8)")
    total = 0.0
    for corner in range(2 ** len(axes)):
        w, node = 1.0, doc["value"]["values"]
        for d, (j, t) in enumerate(idx):
            up = (corner >> d) & 1
            w *= t if up else 1.0 - t
            node = node[j + up]
        if w != 0.0:
            total += w * float(node)
    if outside:
        return CurveValue(total, OOMR, "; ".join(outside) + f" (extrapolation {policy} by declaration, D.8)")
    return CurveValue(total, "OK")
