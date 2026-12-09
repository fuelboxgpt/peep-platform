"""``mag.core_choice_envelope`` 1.0.0 (Part G G-10, Part D D.14.3; review PR-S3MAG-003) — FROZEN kernel file: never
edit; a change is a new method version.

The core of the G-10 output-inductor core search that works over the whole operating envelope: the first candidate (in
catalogue order, D.14.3) whose rejection code from ``mag.inductor_design`` is 0 in every operating context; 0 when no
single candidate meets every hard limit at every point. H.5 asks a selected part to pass "all HARD PASS in all required
contexts"; the per-point choice of ``mag.inductor_design`` cannot say that. The same value is given in every context.

An envelope result needs every point: when any context has no rejection code (UNKNOWN, an upstream status), no context
gets a value (that context keeps its own status, the others UNKNOWN_INPUT). A code that is not a whole number 0…7
(1 window, 2 flux, 4 temperature) is PARAM_RANGE_VIOLATION. Standard library only.

Returns ``(outputs, status)``: ``{"choice"}`` and one status string per context.
"""

import math

UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT",
            "MISSING_COMPONENT_DATA", "PARAM_RANGE_VIOLATION")
NAMES = ("c1_reject", "c2_reject", "c3_reject")


def _code(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    if v != math.floor(v) or not 0 <= v <= 7:
        return None, "PARAM_RANGE_VIOLATION"
    return int(v), None


def compute(inputs):
    """Inputs, one entry per context: ``c1_reject``, ``c2_reject``, ``c3_reject`` [1]."""
    n_ctx = len(inputs[NAMES[0]])
    if any(len(inputs[x]) != n_ctx for x in NAMES):
        raise ValueError("every input needs one value per context")
    codes, status = [], []
    for i in range(n_ctx):
        row, s = [], None
        for x in NAMES:
            c, e = _code(inputs[x][i])
            row.append(c)
            s = s or e
        codes.append(row)
        status.append(s)
    if any(status):
        return {"choice": (None,) * n_ctx}, tuple(s or "UNKNOWN_INPUT" for s in status)
    choice = next((k + 1 for k in range(len(NAMES)) if all(row[k] == 0 for row in codes)), 0)
    return {"choice": (float(choice),) * n_ctx}, ("OK",) * n_ctx
