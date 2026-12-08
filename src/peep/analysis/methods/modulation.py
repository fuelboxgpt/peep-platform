"""``dc.min_voltage_2l`` (Part G G-04): minimum DC-link voltage of a two-level VSI in linear modulation.

    V_LL,rms = √3/(2√2) · m · V_dc   ⇒   V_dc,min = 2√2 / (√3 · m_max) · V_LL,req · (1 + headroom)

m_max = 1 for SPWM; 2/√3 for SVPWM and SPWM with third harmonic (G-04 item 2; RC-031 exact coefficients). Headroom is
the declared margin term of G-04 item 5 / TC-05 (AS-12); device drops, dead time and ripple are separate terms, never
folded into k_mod (G-04 text). Golden vectors: worksheets TV-G04-001 / -002 / -N1 (headroom 0).

Per context: a missing input → UNKNOWN_INPUT (never defaulted, G-01 item 10 rule); NaN/inf → INVALID_INPUT;
V_LL,req ≤ 0 or headroom < 0 → PARAM_RANGE_VIOLATION; a modulation without a linear closed form (e.g. DPWM60) →
MODEL_NOT_APPLICABLE (TV-G04-N1); an upstream status string is passed through.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

from .base import STATUS_OK, KernelResult, n_contexts

SQRT2, SQRT3 = math.sqrt(2.0), math.sqrt(3.0)
M_MAX = {"SPWM": 1.0, "SPWM_3H": 2.0 / SQRT3, "SVPWM": 2.0 / SQRT3}       # G-04; RC-031
UPSTREAM = frozenset({"SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT"})


def _number(v: Any) -> tuple[float | None, str | None]:
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None, "INVALID_INPUT"
    if not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def dc_min_voltage_2l(inputs: Mapping[str, Sequence[Any]]) -> KernelResult:
    """Inputs (one entry per context): ``v_ll_req`` [V], ``modulation`` (enum), ``headroom`` [1]. Output ``v_dc_min`` [V]."""
    n = n_contexts({k: inputs[k] for k in ("v_ll_req", "modulation", "headroom")})
    out: list[float | None] = []
    status: list[str] = []
    for i in range(n):
        v, s1 = _number(inputs["v_ll_req"][i])
        h, s2 = _number(inputs["headroom"][i])
        mod = inputs["modulation"][i]
        s = s1 or s2
        if s is None:
            if mod is None:
                s = "UNKNOWN_INPUT"
            elif not isinstance(mod, str):
                s = "INVALID_INPUT"
            elif mod not in M_MAX:
                s = "MODEL_NOT_APPLICABLE"
            elif v <= 0 or h < 0:
                s = "PARAM_RANGE_VIOLATION"
        if s is not None:
            out.append(None)
            status.append(s)
            continue
        out.append(2.0 * SQRT2 / (SQRT3 * M_MAX[mod]) * v * (1.0 + h))
        status.append(STATUS_OK)
    return KernelResult(outputs={"v_dc_min": tuple(out)}, status=tuple(status))
