"""Benchmark B-02 (NFR-005) and the selection timing of S3-SEL, through HTTP against PostgreSQL. FIXTURE data only.

Source. A_product NFR-005: "Impact preview ≤ 3 s at 10,000 instance nodes / 50,000 edges (PROPOSED). Instance graphs
are derived per method-binding, not per (method, context)"; R_deployment R.5: verification "Benchmark B-02 on a
synthetic NPC + 3-stage design". B-02 is therefore an impact-preview benchmark, not a selection benchmark (RC-143). No
NPC topology exists before S4, so it is measured on the merged 2-level reference inverter of S3-INT with enough
generated operating points (a SWEEP over the power factor and the ambient temperature) that one run's fingerprint graph
(``wp5.run_input``) reaches the NFR-005 size. Nodes are the results (a method output set of one analysis in one context,
or a rule result in one context) plus the inputs they read; edges are the fingerprint rows (one per result and input).

Run ``PEEP_BENCH=1 pytest tests/db/test_s3sel_bench.py -s`` for the full size; ``PEEP_BENCH_OUT=<file>`` writes the
measurement as JSON. Without PEEP_BENCH the same code runs at a small size and only checks that it measures (no time
is asserted in either case: the result is recorded in tasks/S3-SEL/RESULT_r1.md, pass or not).
"""

import json
import os
import platform
import statistics
import time
import urllib.parse
import uuid

import psycopg
import pytest

from .api_support import Stack
from .test_s2runb_api import run
from .test_s3env_api import generate, rng
from .test_s3int_api import PF_BIND, TAMB_BIND
from .test_s3plan_api import STAGE
from .test_s3sel_api import IGBT, load_variants, select, switch_design

pytestmark = pytest.mark.db
FULL = os.environ.get("PEEP_BENCH") == "1"
NFR005 = {"seconds": 3.0, "nodes": 10_000, "edges": 50_000}


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def sweep(n_pf: int, n_t: int):
    return {"ranges": {"power_factor": rng(0.95, 1.0, "", PF_BIND), "ambient_temperature": rng(25, 40, "degC", TAMB_BIND)},
            "generators": [{"key": "G", "kind": "SWEEP", "variables": {"power_factor": {"steps": n_pf},
                                                                     "ambient_temperature": {"steps": n_t}}}]}


def graph_size(database, run_id):
    with psycopg.connect(database) as c:
        results, inputs, edges, produced = c.execute(
            "SELECT count(DISTINCT (consumer_kind, consumer_key, consumer_context)), "
            "count(DISTINCT (input_kind, input_key, read_context)), count(*), "
            "count(*) FILTER (WHERE input_kind = 'PRODUCED') FROM wp5.run_input WHERE run_id = %s", (run_id,)).fetchone()
    return {"result_nodes": results, "input_nodes": inputs, "nodes": results + inputs, "edges": edges,
            "edges_between_results": produced}


def timed(fn, n):
    out = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        out.append(time.perf_counter() - t0)
    return {"runs": n, "median_s": round(statistics.median(out), 3), "max_s": round(max(out), 3),
            "min_s": round(min(out), 3)}


def test_b02_impact_preview_and_selection_timing(stack, database):
    s = stack
    rev, ids = switch_design(s)
    n_pf, n_t = (14, 13) if FULL else (2, 2)                # 183 points: ≈ 300 edges and ≈ 200 nodes per point
    body = generate(s, rev, sweep(n_pf, n_t))
    points = len(body["added"]) + len(body["kept"])
    t0 = time.perf_counter()
    first = run(s, rev)
    run_s = time.perf_counter() - t0
    size = graph_size(database, first["id"])
    change = urllib.parse.quote(json.dumps([{"path": STAGE, "definition": "inv.vsi2l.stage.r_th_ha",
                                             "context": "DESIGN_WIDE"}]))
    preview = s.call("GET", f"/revisions/{rev}/impact-preview?changes={change}", 200)
    assert preview["would_stale_outputs"] > 0                              # the preview reaches the loop at every point
    n = 5 if FULL else 2
    t_preview = timed(lambda: s.call("GET", f"/revisions/{rev}/impact-preview?changes={change}", 200), n)
    t_report = timed(lambda: s.call("GET", f"/revisions/{rev}/impact", 200), n)
    # selection timing on the same design (no source target; recorded alongside): two FIXTURE candidates
    var = load_variants(s, only=["FIX-IGBTMOD-1200-300-LSW"])
    t1 = time.perf_counter()
    sel = select(s, rev, [ids[IGBT], var["FIX-IGBTMOD-1200-300-LSW"]])
    sel_s = time.perf_counter() - t1
    per = [c["run_hashes"]["seconds"] for c in sel["candidates"] if c["run_hashes"]]
    result = {"benchmark": "B-02 (NFR-005 impact preview)", "full_size": FULL, "target": NFR005,
              "design": "S3-INT 2-level reference inverter + TC-03, OP1 + SWEEP " + f"{n_pf} x {n_t}",
              "operating_points": points + 1, "graph": size, "run_seconds": round(run_s, 2),
              "impact_preview": t_preview, "impact_report": t_report,
              "would_stale_outputs": preview["would_stale_outputs"],
              "selection": {"candidates": len(sel["candidates"]), "seconds": round(sel_s, 2),
                            "per_candidate_run_seconds": per, "status": sel["status"],
                            "binding_constraints": s.call("GET", f"/selections/{sel['id']}", 200)["document"][
                                "binding_constraints"]},
              "machine": {"cpus": os.cpu_count(), "python": platform.python_version(),
                          "load_average": list(os.getloadavg())}}
    print(json.dumps(result, indent=1))
    if os.environ.get("PEEP_BENCH_OUT"):
        with open(os.environ["PEEP_BENCH_OUT"], "w", encoding="utf-8") as f:
            json.dump(result, f, indent=1)
    assert size["edges"] > size["result_nodes"] > 0 and t_preview["runs"] == n
    if FULL:                                                               # the size, not the time, is asserted
        assert size["nodes"] >= NFR005["nodes"] and size["edges"] >= NFR005["edges"], size
