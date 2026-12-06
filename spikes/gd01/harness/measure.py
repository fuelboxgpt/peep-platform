"""GD-01 measurements C1–C7 for both candidates (packet §6). Writes ``spikes/gd01/results/results.json``.

Run from the repository root:

    PYTHONPATH=src python3 -m spikes.gd01.harness.measure            # full run (about 2 minutes)
    PYTHONPATH=src python3 -m spikes.gd01.harness.measure --quick    # CI-sized run (fewer fuzz cases, short timings)

Gates (owner answer Q3): 100 % match with the K3 fixture, no exception escapes, identical results on every run, no
file or network access. Then compare speed, units and upkeep; 100k evaluations/s is a target, not a gate.
"""

from __future__ import annotations

import argparse
import ast as pyast
import importlib.metadata as md
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from peep.shared.canonical import sha256_hex
from peep.shared.errors import PortError

from .runner import compare, load_corpus, run_case

ROOT = Path(__file__).resolve().parents[3]
SPIKE = ROOT / "spikes" / "gd01"
RESULTS = SPIKE / "results" / "results.json"
CATALOGUE = {c["code"] for c in json.loads((ROOT / "contracts" / "errors" / "error_codes.json")
                                            .read_text(encoding="utf-8"))["codes"]}
CATALOGUE |= {"OUT_OF_MODEL_RANGE"}       # AIB §12.3 status name passed through as the upstream reason
PERF_TARGET = 100_000
HIDDEN = ("internal fault", "extension fault", "engine fault", "compile fault")   # catch-all conversions (PR-GD01-006)


def hidden_fault(trace) -> bool:
    return any(h in t for t in trace or () for h in HIDDEN)                     # S.4 MM-06.05 row 17 (Rev 3.0 text, PROPOSED): a target, not a gate


def candidate(name: str) -> Any:
    """Import only the requested candidate, so A runs where the optional CEL extra is not installed."""
    if name == "A":
        from ..engine_a.evaluator import EvaluatorA
        return EvaluatorA()
    from ..engine_b.evaluator import EvaluatorB
    return EvaluatorB()


def candidates() -> dict[str, Any]:
    return {"A": candidate("A"), "B": candidate("B")}


# ------------------------------------------------------------------------------------------------ C1, C2, C3 corpus
UNIT_GROUPS = {"units", "typecheck"}


def corpus_run(ev, cases, fixtures, tol) -> dict[str, Any]:
    per_group: dict[str, list[int]] = {}
    fails, results = [], {}
    k3_ok = k3_n = 0
    unit_ok = unit_n = 0
    masked = 0
    no_code = []
    trace_missing = 0
    hidden = []
    for c in cases:
        got = run_case(ev, c, fixtures)
        results[c["id"]] = got
        if hidden_fault(got.get("trace")):
            hidden.append(c["id"])
        diffs = compare(c, got, tol)
        g = per_group.setdefault(c["group"], [0, 0])
        g[1] += 1
        g[0] += not diffs
        if diffs:
            fails.append({"id": c["id"], "diffs": diffs})
        if c["id"].startswith(("K3-NOT-", "K3-BIN-")):
            k3_n += 1
            k3_ok += not diffs
        is_unit = c["group"] in UNIT_GROUPS or c["id"].endswith(("-V6", "-V7"))
        if is_unit:
            unit_n += 1
            unit_ok += not diffs
        exp = c["expect"]
        expects_error = exp.get("truth") == "E" or exp.get("state") == "ERROR"
        if expects_error and (got.get("truth") in ("F", "U") or got.get("state") in ("FAIL", "UNKNOWN", "PASS")):
            masked += 1
        code = got.get("code")
        if (got.get("truth") == "E" or got.get("state") == "ERROR") and code not in CATALOGUE:
            no_code.append(c["id"])
        if c["kind"] == "constraint" and got.get("state") not in ("REJECTED",) and not got.get("trace"):
            trace_missing += 1
    total_ok = sum(v[0] for v in per_group.values())
    return {"per_group": per_group, "pass": total_ok, "total": len(cases), "fails": fails,
            "k3_fixture_rows": [k3_ok, k3_n], "unit_cases": [unit_ok, unit_n], "error_masked": masked,
            "error_without_catalogue_code": no_code, "constraint_results_without_trace": trace_missing,
            "hidden_internal_faults": hidden, "results": results}


# ------------------------------------------------------------------------------------------------ C3 fuzz
LEAVES = [{"bool": True}, {"bool": False}, {"num": 1.5}, {"num": 0}, {"qty": {"value": 2, "unit": "V"}},
          {"qty": {"value": 3, "unit": "A"}}, {"enum": "SPWM"}, {"param": "x.v", "bind": "self"},
          {"param": "x.m", "bind": "self"}, {"var": "s"}, {"interval": {"lo": {"num": 1}, "hi": {"num": 0}}}]
OPS = ["and", "or", "not", "implies", "eq", "ne", "lt", "le", "gt", "ge", "add", "sub", "mul", "div", "neg", "in",
       "subset_of", "pow", "exec"]
CALLS = ["objects", "children", "port", "net", "count", "exists", "forall", "min_over", "max_over", "abs", "min", "max",
         "k_mod", "assigned_type", "path_crosses_barrier", "implies", "eval", "__import__"]
JUNK = [None, 1, "x", [], {}, {"op": "and"}, {"op": "and", "args": "x"}, {"call": "count"}, {"lambda": {}},
        {"bool": 1}, {"num": True}, {"qty": {"value": "a", "unit": "V"}}, {"qty": {"value": 1, "unit": "furlongs!"}},
        {"param": 3, "bind": {"var": 7}}, {"interval": "x"}]


def random_ast(rng: random.Random, depth: int) -> Any:
    r = rng.random()
    if depth <= 0 or r < 0.25:
        return rng.choice(LEAVES + JUNK if rng.random() < 0.3 else LEAVES)
    if r < 0.7:
        return {"op": rng.choice(OPS), "args": [random_ast(rng, depth - 1) for _ in range(rng.randint(0, 3))]}
    n = {"call": rng.choice(CALLS), "args": [random_ast(rng, depth - 1) for _ in range(rng.randint(0, 2))]}
    if rng.random() < 0.5:
        n["args"].append({"lambda": {"var": "s", "body": random_ast(rng, depth - 1)}})
    if rng.random() < 0.5:
        n["filter"] = rng.choice([{"role": "CONTROLLED_SWITCH", "within": "stage"}, {"name": "DC_IN"},
                                  {"from": "BAT", "to": "DC"}, {"role": "NOPE"}])
    return n


def fuzz(evs: dict[str, Any], n: int, fixtures: dict, seed: int = 20261206) -> dict[str, Any]:
    rng = random.Random(seed)
    b = {"x.v@self": {"qty": {"value": 1, "unit": "V"}}, "x.m@self": "SPWM", "__structure__": fixtures["F-2L"],
         "__scope__": "sys/inverter[1]", "__contexts__": {"OP-01": {}, "OP-02": {}}}
    out = {k: {"escapes": 0, "escape_examples": [], "E_without_code": 0, "typecheck_escapes": 0,
               "hidden_internal_faults": 0} for k in evs}
    agree = 0
    for _ in range(n):
        a = random_ast(rng, rng.randint(1, 5))
        truths = {}
        for k, ev in evs.items():
            try:
                r = ev.evaluate(None, a, b)
                truths[k] = (r.truth, json.dumps(r.value, sort_keys=True, default=repr))
                if r.truth is not None and r.truth.value == "E" and r.error_code not in CATALOGUE:
                    out[k]["E_without_code"] += 1
                if hidden_fault(r.trace):
                    out[k]["hidden_internal_faults"] += 1
            except Exception as e:  # noqa: BLE001 - an escape is what we count
                out[k]["escapes"] += 1
                if len(out[k]["escape_examples"]) < 3:
                    out[k]["escape_examples"].append(f"{type(e).__name__}: {e}"[:200])
            try:
                ev.typecheck(None, a, {"x.v": "V", "x.m": "ENUM"})
            except PortError:
                pass
            except Exception:  # noqa: BLE001
                out[k]["typecheck_escapes"] += 1
        if len(set(truths.values())) == 1 and len(truths) == len(evs):
            agree += 1
    return {"n": n, "seed": seed, "per_candidate": out, "a_b_identical_results": agree}


# ------------------------------------------------------------------------------------------------ C4 determinism
def determinism_child(name: str, permute: bool) -> str:
    cases, fixtures, _tol = load_corpus()
    ev = candidate(name)
    if permute:
        for c in cases:
            c["bindings"] = dict(reversed(list(c.get("bindings", {}).items())))
            if "contexts" in c:
                c["contexts"] = {k: dict(reversed(list(v.items()))) for k, v in c["contexts"].items()}
    hashes = []
    for _ in range(3):
        res = {c["id"]: run_case(ev, c, fixtures) for c in cases if c["id"] != "TC-12-V4"}
        hashes.append(sha256_hex(json.loads(json.dumps(res, default=repr))))
    return json.dumps(hashes)


def determinism(name: str) -> dict[str, Any]:
    runs = []
    for seed, permute in (("1", False), ("2", True)):
        env = {**os.environ, "PYTHONHASHSEED": seed}
        p = subprocess.run([sys.executable, "-m", "spikes.gd01.harness.measure", "--determinism-child", name] +
                           (["--permute"] if permute else []), capture_output=True, text=True, cwd=ROOT, env=env,
                           check=False)
        line = [x for x in p.stdout.splitlines() if x.startswith("[")]
        runs.append({"PYTHONHASHSEED": seed, "permuted_bindings": permute,
                     "hashes": json.loads(line[-1]) if line else None, "stderr": p.stderr[-300:] if not line else ""})
    allh = [h for r in runs for h in (r["hashes"] or [None])]
    return {"runs": runs, "identical": None not in allh and len(set(allh)) == 1,
            "note": "TC-12-V4 (CPU-time limit) excluded: its trace length depends on machine speed; its result "
                    "state is checked in C6"}


# ------------------------------------------------------------------------------------------------ C5 performance
def perf(ev, cases, fixtures, quick: bool) -> dict[str, Any]:
    from .runner import bindings_for
    out = {}
    reps, n = (3, 300) if quick else (5, 3000)
    for c in cases:
        if not (c["id"].endswith("-V1") and c["id"].startswith(("TC-", "IL-"))) and c["id"] not in ("IL-NPC-P",):
            continue
        d = c["constraint"]
        expr = d.get("predicate") or {"op": {"GE": "ge", "LE": "le", "SUBSET_OF": "subset_of"}.get(
            d.get("comparator"), "in"), "args": [d["lhs"], d["rhs"]]}
        b = bindings_for(c, fixtures)
        t0 = time.perf_counter()
        ev.evaluate(None, expr, b)                                   # first call includes compile (B)
        first = time.perf_counter() - t0
        rates = []
        for _ in range(reps):
            t = time.perf_counter()
            for _ in range(n):
                ev.evaluate(None, expr, b)
            rates.append(n / (time.perf_counter() - t))
        out[c["id"]] = {"first_call_s": round(first, 6), "evals_per_s": round(statistics.median(rates))}
    p3 = next(c for c in cases if c["id"] == "TC-03-P3")
    b = bindings_for(p3, fixtures)
    times = []
    for _ in range(reps):
        t = time.perf_counter()
        run_case(ev, p3, fixtures)
        times.append(time.perf_counter() - t)
    del b
    med = statistics.median(v["evals_per_s"] for v in out.values())
    return {"per_expression": out, "median_evals_per_s": round(med), "target": PERF_TARGET,
            "meets_target": med >= PERF_TARGET, "tc03_1000_contexts_s": round(statistics.median(times), 4),
            "runs": reps, "evals_per_run": n}


# ------------------------------------------------------------------------------------------------ C6 sandbox
def sandbox_child(name: str) -> str:
    cases, fixtures, _tol = load_corpus()
    ev = candidate(name)
    for c in cases:                                   # warm-up: lazy imports and unit registry outside the hook
        if c["id"] != "TC-12-V4":
            run_case(ev, c, fixtures)
    events: dict[str, int] = {}
    watched = ("open", "socket.", "subprocess.", "os.system", "os.exec", "os.spawn", "import", "urllib.", "ctypes.",
               "os.remove", "shutil.")

    def hook(event, args):
        if event.startswith(watched):
            events[event] = events.get(event, 0) + 1
    sys.addaudithook(hook)
    for c in cases:
        if c["id"] != "TC-12-V4":
            run_case(ev, c, fixtures)
    snapshot = dict(events)
    t = time.perf_counter()
    lim = next(c for c in cases if c["id"] == "TC-12-V4")
    got = run_case(ev, lim, fixtures)
    return json.dumps({"events": snapshot, "limit_state": got.get("state"), "limit_code": got.get("code"),
                       "time_to_limit_s": round(time.perf_counter() - t, 3)})


def sandbox(name: str) -> dict[str, Any]:
    p = subprocess.run([sys.executable, "-m", "spikes.gd01.harness.measure", "--sandbox-child", name],
                       capture_output=True, text=True, cwd=ROOT, check=False)
    line = [x for x in p.stdout.splitlines() if x.startswith("{")]
    r = json.loads(line[-1]) if line else {"error": p.stderr[-500:]}
    if line:
        r["io_events"] = sum(r["events"].values())
        r["limit_ok"] = r["limit_state"] == "ERROR" and r["limit_code"] == "EXPR_RESOURCE_LIMIT" and \
            r["time_to_limit_s"] <= 1.5
    return r


# ------------------------------------------------------------------------------------------------ C7 maintenance
def sloc(path: Path) -> int:
    n = 0
    in_doc = False
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith(('"""', "'''")):
            if not (len(s) > 3 and s.endswith(('"""', "'''"))):
                in_doc = not in_doc
            continue
        if in_doc or not s or s.startswith("#"):
            continue
        n += 1
    return n


def dep_tree(dist: str) -> list[dict[str, Any]]:
    seen: dict[str, dict] = {}

    def walk(name: str) -> None:
        key = name.lower().replace("_", "-")
        if key in seen:
            return
        try:
            m = md.metadata(name)
        except md.PackageNotFoundError:
            seen[key] = {"name": name, "installed": False}
            return
        lic = m.get("License-Expression") or m.get("License") or ""
        if not lic:
            lic = "; ".join(c.split("::")[-1].strip() for c in m.get_all("Classifier") or [] if "License" in c)
        seen[key] = {"name": m["Name"], "version": m["Version"], "license": lic[:60] or "not stated in metadata"}
        for req in md.requires(name) or []:
            if "extra ==" in req:
                continue
            rname = req.split(";")[0].strip()
            for ch in "<>=!~[ (":
                rname = rname.split(ch)[0]
            if rname:
                walk(rname)
    walk(dist)
    return list(seen.values())


def maintenance() -> dict[str, Any]:
    common = {p.name: sloc(p) for p in sorted((SPIKE / "common").glob("*.py")) if p.name != "__init__.py"}
    a = {p.name: sloc(p) for p in sorted((SPIKE / "engine_a").glob("*.py")) if p.name != "__init__.py"}
    b = {p.name: sloc(p) for p in sorted((SPIKE / "engine_b").glob("*.py")) if p.name != "__init__.py"}
    src_b = (SPIKE / "engine_b" / "evaluator.py").read_text(encoding="utf-8")
    ext = sorted({n.value for n in pyast.walk(pyast.parse(src_b))
                  if isinstance(n, pyast.Constant) and isinstance(n.value, str) and n.value.startswith("p_")
                  and n.value.replace("_", "").isalnum()})
    return {
        "sloc_shared_semantics_and_typecheck": common,
        "sloc_engine_a": a, "sloc_engine_b": b,
        "sloc_total_A": sum(common.values()) + sum(a.values()),
        "sloc_total_B": sum(common.values()) + sum(b.values()),
        "b_extension_functions": ext,
        "third_party_A": [], "third_party_B": dep_tree("common-expression-language"),
        "add_one_function_touch_points": {
            "A": ["common/semantics.py (operation)", "common/typecheck.py (type rule)",
                  "engine_a/evaluator.py (dispatch branch)"],
            "B": ["common/semantics.py (operation)", "common/typecheck.py (type rule)",
                  "engine_b/evaluator.py (compiler branch)", "engine_b/evaluator.py (extension registration)"],
            "note": "counted from the code structure; not measured by a timed change"},
        "lockfile_E": {"A": "PEEP evaluator version", "B": "PEEP extension version + CEL library version (CP §2.4)"},
    }


# ------------------------------------------------------------------------------------------------ main
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--determinism-child")
    ap.add_argument("--permute", action="store_true")
    ap.add_argument("--sandbox-child")
    ap.add_argument("--out", default=str(RESULTS))
    args = ap.parse_args(argv)
    if args.determinism_child:
        print(determinism_child(args.determinism_child, args.permute))
        return 0
    if args.sandbox_child:
        print(sandbox_child(args.sandbox_child))
        return 0
    cases, fixtures, tol = load_corpus()
    evs = candidates()
    report: dict[str, Any] = {
        "machine": {"python": platform.python_version(), "platform": platform.platform(),
                    "processor": platform.processor() or platform.machine()},
        "mode": "quick" if args.quick else "full",
        "corpus_sha256sums": (SPIKE / "corpus" / "SHA256SUMS").read_text(encoding="utf-8"),
        "candidates": {},
    }
    fz = fuzz(evs, 1_000 if args.quick else 10_000, fixtures)
    from ..engine_b.evaluator import ENGINE, ENGINE_VERSION, native_k3_gap
    for name, ev in evs.items():
        cr = corpus_run(ev, cases, fixtures, tol)
        det = determinism(name)
        sb = sandbox(name)
        pf = perf(ev, cases, fixtures, args.quick)
        fzc = fz["per_candidate"][name]
        gates = {
            "G-K3 100% match with the K3 fixture": cr["k3_fixture_rows"][0] == cr["k3_fixture_rows"][1],
            "G-ESC no exception escapes (corpus + fuzz)": fzc["escapes"] == 0 and fzc["typecheck_escapes"] == 0,
            "G-DET identical results on every run": det["identical"],
            "G-IO no file or network access": sb.get("io_events") == 0,
        }
        report["candidates"][name] = {
            "name": ev.name,
            "gates": gates, "all_gates_pass": all(gates.values()),
            "C1_k3_conformance": {"corpus_pass": [cr["pass"], cr["total"]], "per_group": cr["per_group"],
                                  "k3_fixture_rows": cr["k3_fixture_rows"], "fails": cr["fails"]},
            "C2_units": {"unit_and_dimension_cases": cr["unit_cases"],
                         "v6_rejected_at_typecheck": sum(
                             1 for c in cases if c["id"].endswith("-V6")
                             and cr["results"][c["id"]].get("state") == "REJECTED"),
                         "v6_total": sum(1 for c in cases if c["id"].endswith("-V6"))},
            "C3_error_channel": {"error_masked_as_fail_or_unknown": cr["error_masked"],
                                 "corpus_E_without_catalogue_code": cr["error_without_catalogue_code"],
                                 "corpus_hidden_internal_faults": cr["hidden_internal_faults"],
                                 "fuzz": fzc},
            "C4_determinism": det,
            "C5_performance": pf,
            "C6_sandbox": {**sb, "sandbox_group": cr["per_group"].get("sandbox")},
            "G7_explanation_trace": {"constraint_results_without_trace": cr["constraint_results_without_trace"]},
            "per_case_results": {cid: {k: v for k, v in got.items() if k != "trace"}
                                 for cid, got in cr["results"].items()},          # PR-GD01-012
        }
    report["fuzz"] = {"n": fz["n"], "seed": fz["seed"], "a_b_identical_results": fz["a_b_identical_results"]}
    report["C7_maintenance"] = maintenance()
    report["engine_b"] = {"library": ENGINE, "version": ENGINE_VERSION}
    report["b_native_k3_gap"] = native_k3_gap()
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=1, sort_keys=True, default=repr) + "\n", encoding="utf-8")
    for name, c in report["candidates"].items():
        print(name, "gates", c["all_gates_pass"], "corpus", c["C1_k3_conformance"]["corpus_pass"],
              "perf", c["C5_performance"]["median_evals_per_s"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
