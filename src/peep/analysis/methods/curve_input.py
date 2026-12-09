"""Kernel-level component-curve inputs (Rev 3.0 D.3.1 ``source: component_curve``, D.8; task S3-LOSS, DR-068).

A method input may read a datasheet curve of the component assigned at a position instead of a parameter value:

    {"name": "v_ce_a_hi", "source": "component_curve", "form": "CURVE", "curve": "v_ce_vs_ic_tj",
     "bind": "child:leg[A]/S_hi", "axes": {"I_C": "A", "T_j": "degC"}, "value": {"V_CE": "V"},
     "conditions": ["V_CE"], "designator": "TYP", "required": true}

``axes`` and ``value`` name the typed quantities of the curve in their canonical units (``peep.components.vocabulary``),
``conditions`` the typed test conditions the kernel reads (for example the reference voltage of a switching-energy
curve), ``designator`` the min/typ/max designator (default TYP). The run finds exactly one such curve on the component
revision assigned at the bound position (``peep.analysis.read_through.bind_component_curves``); none, several, other
axes or a missing condition is MISSING_COMPONENT_DATA, no assignment is UNKNOWN (never defaulted).

The kernel receives a ``CurveInput``. Kernels import only the standard library, so they use it by its methods only:

* ``evaluate(point) -> (value | None, status, note | None)``: D.8 evaluation by the platform's one interpolator
  (``peep.components.curves.evaluate``): multilinear interpolation; a point outside the grid is OUT_OF_MODEL_RANGE —
  with the default extrapolation policy FORBIDDEN no value is returned (never extrapolated), with a declared CLAMP or
  LINEAR the value is returned and flagged;
* ``condition(name) -> float | None``: a recorded typed test condition in its canonical unit;
* ``axis_range(name) -> (low, high)``; ``policy``: the extrapolation policy.

The interpolator is platform code, not kernel code: its version is part of the run's runtime manifest
(``INTERPOLATOR``), as the unit library is. The curve itself is pinned by its digest (``curve_digest``), which the run
records in its input snapshot, its plan document and its evidence (S3-LOSS acceptance 6).
"""

from __future__ import annotations

from typing import Any

from peep.components import curves as C
from peep.components.service import conditions_of
from peep.shared.canonical import sha256_hex

#: Version of the curve interpolation the kernels are given (``peep.components.curves.evaluate``); recorded in the
#: runtime manifest of every run that reads a curve, so a replay on other software lists the difference (DR-062 item 2).
INTERPOLATOR = "peep-curves 1.0.0 (D.8 multilinear, LINEAR/LOG axes)"


def curve_digest(key: str, document: dict[str, Any]) -> str:
    """SHA-256 of one stored curve as the component content hash covers it (``content_document``: the key and the
    document; the source without the datasheet row id), so the digest is the same entry in any tenant."""
    src = {k: v for k, v in (document.get("source") or {}).items() if k != "datasheet"}
    return sha256_hex({"key": key, **document, "source": src})


class CurveInput:
    """One datasheet curve given to a kernel (see the module text). Evaluations are cached per point."""

    __slots__ = ("_cache", "_doc")

    def __init__(self, document: dict[str, Any]):
        self._doc = document
        self._cache: dict[tuple, tuple[float | None, str, str | None]] = {}

    @property
    def policy(self) -> str:
        return self._doc.get("extrapolation", "FORBIDDEN")

    def axis_range(self, name: str) -> tuple[float, float]:
        for a in self._doc["axes"]:
            if a["name"] == name:
                return a["values"][0], a["values"][-1]
        raise KeyError(name)

    def condition(self, name: str) -> float | None:
        q = (self._doc.get("conditions") or {}).get(name)
        return None if q is None else float(q["value"])

    def evaluate(self, point: dict[str, float]) -> tuple[float | None, str, str | None]:
        key = tuple(sorted(point.items()))
        hit = self._cache.get(key)
        if hit is None:
            v = C.evaluate(self._doc, point)
            hit = self._cache[key] = (v.value, v.status, v.note)
        return hit

    def __repr__(self) -> str:                      # never the whole document in a trace
        return f"CurveInput({[a['name'] for a in self._doc['axes']]} -> {self._doc['value']['name']})"


def vector_curve(document: dict[str, Any]) -> CurveInput:
    """A curve given inline in a method's ``vector_curves`` (test vectors), checked and normalised as the component
    library stores one (``curves.normalise`` and typed conditions)."""
    doc = C.normalise({k: v for k, v in document.items() if k not in ("conditions", "source")})
    return CurveInput(doc | {"conditions": conditions_of(document.get("conditions"))})


def is_curve_input(io: dict[str, Any]) -> bool:
    return io.get("source") == "component_curve"


def mismatch(io: dict[str, Any], document: dict[str, Any]) -> str | None:
    """Why a bound curve cannot be given to the kernel input ``io`` (other axes, another value quantity, a test
    condition the kernel reads is not recorded), or None. The run then binds MISSING_COMPONENT_DATA (never a guess)."""
    axes = [a["name"] for a in document["axes"]]
    if sorted(axes) != sorted(io.get("axes", {})):
        return f"curve {io['curve']} has the axes {axes}; the method needs {sorted(io.get('axes', {}))}"
    if document["value"]["name"] not in io.get("value", {}):
        return f"curve {io['curve']} gives {document['value']['name']}; the method needs {sorted(io.get('value', {}))}"
    missing = [q for q in io.get("conditions", []) if q not in (document.get("conditions") or {})]
    if missing:
        return f"curve {io['curve']} records no test condition {', '.join(missing)}, which the method reads"
    return None


def kernel_value(entry: Any) -> Any:
    """What a kernel's curve input receives for a bound entry: None (UNKNOWN), a catalogued status name, or a
    ``CurveInput``."""
    if entry is None:
        return None
    if "status" in entry:
        return entry["status"]
    return CurveInput(entry["document"])
