"""S2-EVAL speed report (acceptance 5; DR-050: target 100,000 checks/s, not a gate).

Measures the 13 GD-01 expressions (TC-01…TC-12 V1 and the NPC interlock) as the GD-01 harness did: median checks per
second over 5 runs. Two figures per expression: a fresh raw mapping per call (conversion every call) and bindings
prepared once per calculation run (``prepare_bindings``), both with the expression compiled once.

    python -m tools.evaluator.speed            # full (5 x 3000)
    python -m tools.evaluator.speed --quick    # 3 x 300
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from peep.analysis.evaluator import EVALUATOR_VERSION, PeepEvaluator
from peep.analysis.evaluator.values import prepare_bindings
from tests.analysis.evaluator import corpus

TARGET = 100_000


def _rate(f, reps: int, n: int) -> float:
    rs = []
    for _ in range(reps):
        t = time.perf_counter()
        for _ in range(n):
            f()
        rs.append(n / (time.perf_counter() - t))
    return statistics.median(rs)


def measure(quick: bool) -> dict:
    reps, n = (3, 300) if quick else (5, 3000)
    cases, fx, _ = corpus.load()
    ev = PeepEvaluator()
    rows = {}
    for c in cases:
        if not ((c["id"].endswith("-V1") and c["id"].startswith(("TC-", "IL-"))) or c["id"] == "IL-NPC-P"):
            continue
        d = c["constraint"]
        expr = d.get("predicate") or {"op": {"GE": "ge", "LE": "le", "SUBSET_OF": "subset_of"}.get(
            d.get("comparator"), "in"), "args": [d["lhs"], d["rhs"]]}
        raw = corpus.bindings_for(c, fx)
        comp = ev.compile(expr)
        prepared = prepare_bindings(raw)
        rows[c["id"]] = {
            "fresh_per_s": round(_rate(lambda comp=comp, raw=raw: ev.evaluate(None, comp, raw), reps, n)),
            "prepared_per_s": round(_rate(lambda comp=comp, b=prepared: ev.evaluate(None, comp, b), reps, n))}
    med_f = statistics.median(r["fresh_per_s"] for r in rows.values())
    med_p = statistics.median(r["prepared_per_s"] for r in rows.values())
    return {"evaluator_version": EVALUATOR_VERSION, "python": platform.python_version(),
            "machine": platform.machine(), "expressions": len(rows), "runs": reps, "evals_per_run": n,
            "per_expression": rows, "median_fresh_per_s": round(med_f), "median_prepared_per_s": round(med_p),
            "target_per_s": TARGET, "prepared_meets_target": med_p >= TARGET}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    print(json.dumps(measure(ap.parse_args(argv).quick), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
