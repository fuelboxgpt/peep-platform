"""Solver-group runner (MM-06.04; Rev 3.0 D.6, D.11.3; DR-014; task S3-THERM, DR-069).

A solver group is a cycle of methods that every member declares (D.3.1 ``coupling: <group>``) and whose solver policy
one member defines (D.3.2 "Solver requirements: unknowns, residual definition, initial guess policy, tolerance,
iteration budget, relaxation"). The unknowns x are outputs of that member which the other members read; Φ(x) is what
the member computes when the other members have run with x. Per context (D.4, "non-convergence at one context never
hides convergence at another"):

* fixed point with relaxation (D.6): x_{k+1} = x_k + ω (Φ(x_k) − x_k), 0 < ω ≤ 1;
* convergence (D.6): ‖Φ(x_k) − x_k‖∞ ≤ τ_abs + τ_rel ‖x_k‖∞ — then x_k is the solution and Φ(x_k) the member's output;
* fallback (D.6): "after k_fp fixed-point iterations without monotone residual decrease, the runner switches to Broyden
  on the residual function F(x) = Φ(x) − x and records the switch" (Broyden's "good" update of the inverse Jacobian,
  started from −I because F'(x) = Φ'(x) − I);
* failure states (D.6): SOLVER_NOT_CONVERGED when the iteration budget is spent; SOLVER_DIVERGED when Φ is not finite,
  or after the switch when the residual exceeds ``diverge_factor`` times the smallest residual seen;
* a member that gives a context no usable value (OUT_OF_MODEL_RANGE without a value, MISSING_COMPONENT_DATA, UNKNOWN,
  any error) ends that context with that status: the group never iterates on a withheld value.

The residual history of every context is returned, so an engineer can tell runaway (residual growing) from slow
convergence (D.6). Pure: no database; Φ is a callback that evaluates all contexts at once (vectorised kernels).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

CONVERGED = "CONVERGED"
NOT_CONVERGED = "SOLVER_NOT_CONVERGED"
DIVERGED = "SOLVER_DIVERGED"
RUNNER_VERSION = "peep-solver-groups 1.0.0"


@dataclass(frozen=True)
class Policy:
    group: str
    unknowns: tuple[str, ...]           # names of the owner's outputs that close the loop
    relaxation: float
    tol_abs: float
    tol_rel: float
    max_iter: int
    guess_input: str                    # owner input whose value (plus offset) is the initial guess of every unknown
    guess_offset: float
    fallback: str | None                # "BROYDEN" or None
    k_fp: int
    diverge_factor: float

    @staticmethod
    def of(spec: dict[str, Any]) -> Policy:
        fb = spec.get("fallback") or {}
        return Policy(spec["group"], tuple(spec["unknowns"]), float(spec["relaxation"]), float(spec["tol_abs"]),
                      float(spec.get("tol_rel", 0.0)), int(spec["max_iter"]), spec["initial_guess"]["input"],
                      float(spec["initial_guess"].get("offset", 0.0)), fb.get("method"),
                      int(fb.get("after_non_decreasing", 0)), float(fb.get("diverge_factor", 0.0)))


@dataclass
class ContextResult:
    status: str                         # CONVERGED, SOLVER_NOT_CONVERGED, SOLVER_DIVERGED or a member's status
    x: list[float] | None
    iterations: int = 0
    method: str = "FIXED_POINT"
    switched_at: int | None = None
    residuals: list[float] = field(default_factory=list)
    reason: str | None = None
    stability: dict[str, Any] | None = None      # eigenvalues of J_Φ at a Broyden solution (PR-S3THERM-002)

    def record(self, context_key: str) -> dict[str, Any]:
        return {"context_key": context_key, "status": self.status, "iterations": self.iterations,
                "method": self.method, "switched_at": self.switched_at, "residuals": self.residuals,
                **({"reason": self.reason} if self.reason else {}),
                **({"stability": self.stability} if self.stability is not None else {})}


#: Φ: per context the current x (None: nothing to evaluate) → per context (Φ(x) or None, status, reason or None)
Phi = Callable[[Sequence[list[float] | None]], Sequence[tuple[list[float] | None, str, str | None]]]


def solve(phi: Phi, x0: Sequence[list[float] | None], pol: Policy,
          start: Sequence[ContextResult | None] | None = None) -> list[ContextResult]:
    """Run the group for every context (see the module text). ``x0[i]`` None: the context is not iterated; its result
    must be given in ``start[i]`` (for example UNKNOWN_INPUT for an unknown initial guess)."""
    n = len(x0)
    res: list[ContextResult] = [start[i] if start and start[i] is not None else ContextResult("RUNNING", list(x0[i]))
                                for i in range(n)]
    x = [np.array(r.x, dtype=float) if r.status == "RUNNING" else None for r in res]
    count = [0] * n                     # consecutive iterations without residual decrease
    best = [math.inf] * n
    jinv: list[np.ndarray | None] = [None] * n
    last: list[tuple[np.ndarray, np.ndarray] | None] = [None] * n       # (x, F) of the previous Broyden step
    for k in range(1, pol.max_iter + 1):
        running = [i for i in range(n) if res[i].status == "RUNNING"]
        if not running:
            break
        out = phi([list(map(float, x[i])) if x[i] is not None else (res[i].x if res[i].x is not None else None)
                   for i in range(n)])
        for i in running:
            r = res[i]
            fx, status, why = out[i]
            r.iterations = k
            if status != "OK" or fx is None:
                r.status, r.reason = status, why
                continue
            f = np.array(fx, dtype=float)
            if not np.all(np.isfinite(f)):
                r.status, r.reason = DIVERGED, "Φ(x) is not finite"
                continue
            F = f - x[i]
            resid = float(np.max(np.abs(F))) if F.size else 0.0
            r.residuals.append(resid)
            if resid <= pol.tol_abs + pol.tol_rel * float(np.max(np.abs(x[i]))):
                r.status, r.x = CONVERGED, list(map(float, x[i]))
                continue
            if r.method == "BROYDEN" and resid > pol.diverge_factor * best[i]:
                r.status, r.reason = DIVERGED, (f"residual {resid:.6g} exceeds {pol.diverge_factor:g} × the smallest "
                                                f"residual {best[i]:.6g} after the switch to Broyden")
                continue
            count[i] = count[i] + 1 if resid >= best[i] else 0
            best[i] = min(best[i], resid)
            if r.method == "FIXED_POINT" and pol.fallback == "BROYDEN" and pol.k_fp and count[i] >= pol.k_fp:
                r.method, r.switched_at = "BROYDEN", k
                best[i] = resid
                jinv[i] = -np.eye(F.size)
            if r.method == "BROYDEN":
                if last[i] is not None:                                    # good Broyden update of J⁻¹
                    dx, dF = x[i] - last[i][0], F - last[i][1]
                    hdf = jinv[i] @ dF
                    den = float(dx @ hdf)
                    if den != 0.0 and math.isfinite(den):
                        jinv[i] = jinv[i] + np.outer(dx - hdf, dx @ jinv[i]) / den
                last[i] = (x[i].copy(), F.copy())
                x[i] = x[i] - jinv[i] @ F
            else:
                x[i] = x[i] + pol.relaxation * F
            r.x = list(map(float, x[i]))
    for r in res:
        if r.status == "RUNNING":
            r.status, r.reason = NOT_CONVERGED, f"iteration budget {pol.max_iter} spent"
    _check_stability(phi, res)
    return res


def _check_stability(phi: Phi, res: list[ContextResult]) -> None:
    """D.6: "Local convergence requires the spectral radius of the relaxed Jacobian to be below 1 … for the
    electrothermal loop … ω·R_th·∂P/∂T_j < 1 approximately … or the device is in thermal runaway. Non-convergence is
    then a real engineering finding." A relaxed fixed point cannot settle on an equilibrium whose Jacobian J_Φ has a
    real eigenvalue ≥ 1, but Broyden finds any root of Φ(x) − x — also an unstable one, from which the device runs away.
    So a context that converged on the Broyden branch is accepted only after J_Φ is estimated at the solution (one
    forward-difference sweep of Φ over the unknowns, all contexts at once): a real eigenvalue ≥ 1 is runaway and the
    context is SOLVER_DIVERGED (an equilibrium exists but the device diverges from it; PR-S3THERM-002, RC-101). The
    eigenvalue estimate is recorded. Afterwards Φ is evaluated once more at the final x of every context, so the
    members' last results are those of the solution."""
    check = [i for i, r in enumerate(res) if r.status == CONVERGED and r.method == "BROYDEN"]
    if not check:
        return
    base = [r.x for r in res]
    f0 = phi(base)
    m = len(res[check[0]].x)
    cols = []
    for j in range(m):
        xs = []
        for i, r in enumerate(res):
            if i in check:
                h = 1e-3 * max(1.0, float(np.max(np.abs(r.x))))
                xs.append([v + (h if k == j else 0.0) for k, v in enumerate(r.x)])
            else:
                xs.append(base[i])
        cols.append(phi(xs))
    for i in check:
        r = res[i]
        if f0[i][1] != "OK" or f0[i][0] is None or any(c[i][1] != "OK" or c[i][0] is None for c in cols):
            r.status, r.reason = DIVERGED, "the stability of the Broyden solution could not be checked (Φ gave no value)"
            continue
        h = 1e-3 * max(1.0, float(np.max(np.abs(r.x))))
        jac = np.array([[(cols[j][i][0][k] - f0[i][0][k]) / h for j in range(m)] for k in range(m)])
        ev = np.linalg.eigvals(jac)
        real = [float(e.real) for e in ev if abs(e.imag) <= 1e-9 * max(1.0, abs(e.real))]
        lam = max(real) if real else None
        r.stability = {"spectral_radius": float(np.max(np.abs(ev))), "max_real_eigenvalue": lam}
        if lam is not None and lam >= 1.0:
            r.status, r.reason = DIVERGED, (f"unstable equilibrium (thermal runaway, D.6): J_Φ has the real eigenvalue "
                                            f"{lam:.4g} ≥ 1 at the Broyden solution")
    phi(base)
