"""S3-MAG through HTTP against PostgreSQL (tasks/S3-MAG/TASK_PACKET.md acceptance 3–9; DR-070).

The output-inductor and output-filter methods of G-09…G-11 run at the inverter stage of topology ``inv.vsi2l/3w``
1.10.0 (``topo.inverters`` 2.10.0), reading the FIXTURE cores of S3-COMP assigned at the output-inductor position
``l_out`` and the candidate-core positions ``l_core_1…3``: the chain ``ac.three_phase_current`` →
``mag.inductor_design``, ``mag.core_loss_igse``, ``mag.winding_loss``, ``filter.lc_standalone`` gives the worksheet
values; statuses are never defaulted; a frozen revision replays and a tampered core fact is detected; a revision pinned
to the older packages is undisturbed.

FIXTURE data only: the cores of ``packages/components/fixture_devices.json`` (worksheet catalogue CORE-A/B/C),
this test's operating values and entered limits (the worksheet example's). Expected numbers are the worksheet golden
values (``worksheets/results.md`` G09, G11) or computed by the worksheet reference implementation.
"""

import math
import sys
import uuid
from pathlib import Path

import psycopg
import pytest

from peep.knowledge.loader import load_file

from .api_support import FIX, PACKAGES, Stack, problem
from .test_s2meth_api import analyses
from .test_s2rel_api import freeze
from .test_s2runb_api import param, results, run, v
from .test_s3comp_api import assign, fact, load_api, new_part
from .test_s3plan_api import AC, DC, STAGE, assumed, design, op, outputs, plan_of, planned, publish, put

pytestmark = pytest.mark.db
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worksheets"))
import peep_methods as pm  # worksheet reference implementation (golden vectors)

INV110 = "inv.vsi2l/3w@1.10.0"                                       # topo.inverters@2.10.0 (S3-MAG)
CORES = ("FIX-CORE-A", "FIX-CORE-B", "FIX-CORE-C")
L_OUT = f"{STAGE}/l_out"
CAND = [f"{STAGE}/l_core_{c}" for c in (1, 2, 3)]
DESIGN, CORE_LOSS, WINDING, FILTER, LINE = ("OUTPUT_INDUCTOR_DESIGN", "OUTPUT_INDUCTOR_CORE_LOSS",
                                            "OUTPUT_INDUCTOR_WINDING_LOSS", "OUTPUT_FILTER", "AC_LINE_CURRENT")
ENVELOPE = "OUTPUT_INDUCTOR_CORE_CHOICE"
MAG = (LINE, DESIGN, CORE_LOSS, WINDING, FILTER, ENVELOPE)
RULE = "mag.core_choice"
I_RMS = pm.three_phase_line_current(100e3, 415, 0.95)


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def k(analysis):
    return f"{STAGE}::{analysis}"


def dv(path, definition, value, behaviour="DESIGN_VARIABLE"):
    return param(path, definition, "DESIGN_WIDE", value, behaviour=behaviour)


def mag_values(point="OP1", pf=0.95, v_dc=750.0, gap_ratio_max=0.1, dt_max=60.0):
    """The worksheet example (G-09…G-11): 100 kW, 415 V, PF 0.95, 50 Hz, V_dc 750 V (ASSUMED: no DC-source method is
    planned), f_sw 16 kHz, L 300 µH, C 50 µF; design limits B_max 1.2 T, J 3.5 A/mm², k_u 0.4, window ≤ 0.85,
    ΔT ≤ 60 K, winding at 100 °C; FIXTURE gap-ratio limit (no source, DECISIONS M-05); the inductor built on CORE-C
    with N = 29 and A_cu = I_rms/J."""
    vals = [param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(100, "kW")),
            param(AC, "port.ac_3ph.v_ll_rms", "DESIGN_WIDE", v(415)),
            param(AC, "port.ac_3ph.f_out", "DESIGN_WIDE", v(50, "Hz")),
            assumed(DC, "port.dc_bus.v_dc", op(point), v(v_dc)),
            dv(STAGE, "inv.vsi2l.stage.f_sw", v(16, "kHz")),
            dv(STAGE, "inv.vsi2l.stage.l_f", v(300, "uH")),
            dv(STAGE, "inv.vsi2l.stage.c_f", v(50, "uF")),
            dv(STAGE, "inv.vsi2l.stage.l_f_b_max", v(1.2, "T"), "CONSTRAINT"),
            dv(STAGE, "inv.vsi2l.stage.l_f_j_rms", v(3.5, "A/mm**2")),
            dv(STAGE, "inv.vsi2l.stage.l_f_k_u", v(0.4, "")),
            dv(STAGE, "inv.vsi2l.stage.l_f_fill_max", v(0.85, ""), "CONSTRAINT"),
            dv(STAGE, "inv.vsi2l.stage.l_f_dt_max", v(dt_max, "K"), "CONSTRAINT"),
            dv(STAGE, "inv.vsi2l.stage.l_f_t_winding", v(100, "degC"), "CONSTRAINT"),
            dv(STAGE, "inv.vsi2l.stage.l_f_gap_ratio_max", v(gap_ratio_max, ""), "CONSTRAINT"),
            dv(L_OUT, "pos.inductor.n_turns", v(29, "")),
            dv(L_OUT, "pos.inductor.a_cu", v(I_RMS / 3.5e6, "m**2"))]
    if pf is not None:
        vals.append(param(AC, "port.ac_3ph.pf", op(point), v(pf, "")))
    return vals


def core_ids(s):
    """The FIXTURE cores, entered through the API once per tenant: MPN -> locked component revision id."""
    have = {c["mpn"]: c["id"] for c in s.call("GET", "/components", 200)["items"] if c["mpn"] in CORES}
    if not have:
        return load_api(s, only=list(CORES))
    return {mpn: s.call("GET", f"/components/{cid}", 200)["revisions"][0]["id"] for mpn, cid in have.items()}


def mag_design(s, cores=CORES, out_core="FIX-CORE-C", **values):
    ids = core_ids(s)
    rev = design(s, inv=INV110)
    put(s, rev, *mag_values(**values))
    for path, mpn in zip(CAND, cores):
        if mpn:
            assign(s, rev, path, ids[mpn])
    if out_core:
        assign(s, rev, L_OUT, ids[out_core])
    planned(s, rev, *(k(a) for a in MAG))
    s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": STAGE, "constraint_key": RULE})
    return rev, ids


def rule_result(s, run_id):
    """The results of the HARD rule mag.core_choice (one per context): the set of their verdicts."""
    return {x["result"] for x in results(s, run_id)["results"] if x["constraint_key"] == RULE}


def worksheet_loop():
    """The worksheet G-10 loop values per core (worksheets/run_worksheets.py G-09)."""
    d_i = pm.inverter_ripple_pp_max(750, 300e-6, 16e3)
    cat = {"FIX-CORE-A": (1.0e-3, 2.0e-3, 0.30, 0.6e-3, 0.25), "FIX-CORE-B": (1.5e-3, 4.0e-3, 0.36, 1.0e-3, 0.18),
           "FIX-CORE-C": (2.0e-3, 4.5e-3, 0.40, 1.4e-3, 0.14)}
    out = {}
    for mpn, (ae, aw, mlt, ve, rth) in cat.items():
        ind = pm.gapped_inductor(300e-6, math.sqrt(2) * I_RMS + d_i / 2, I_RMS, 1.2, ae, 3.5e6, 0.4, aw, mlt)
        out[mpn] = ind | {"ae": ae, "ve": ve, "rth": rth}
    return d_i, out


# ================================================================== acceptance 8 (and 3, 5, 6): the chain
def test_the_magnetics_chain_runs_through_the_api_and_gives_the_worksheet_values(stack):
    s = stack
    rev, _ = mag_design(s, gap_ratio_max=1.0)
    out = run(s, rev)
    doc = plan_of(s, out["id"])
    order = [m["binding_key"] for m in doc["methods"]]
    assert order.index(k(LINE)) < min(order.index(k(a)) for a in (DESIGN, WINDING))         # dependency order
    deps = {m["binding_key"]: m["depends_on"] for m in doc["methods"]}
    assert deps[k(DESIGN)] == [k(LINE)] and deps[k(WINDING)] == [k(LINE)] and deps[k(CORE_LOSS)] == [k(LINE)]
    o = outputs(s, out["id"])
    assert {r["status"] for key, r in o.items() if key[0] != LINE} == {"OK"}, o
    val = {(a, n): r["value"] for (a, n, ck), r in o.items() if ck == "OP1"}
    _, loop = worksheet_loop()
    # G-10 example table (TV-G09-002): CORE-A and CORE-B rejected for window use, CORE-C chosen
    assert val[(DESIGN, "choice")] == 3 and val[(ENVELOPE, "choice")] == 3
    assert rule_result(s, out["id"]) == {"PASS"}
    assert not any(r.startswith("HARD FAIL") or "/l_out" in r or "/l_core_" in r for r in out["assessment_reasons"])
    assert val[(CORE_LOSS, "b_pk")] == pytest.approx(loop["FIX-CORE-C"]["B_pk"], rel=1e-12)       # 1.172 T ≤ 1.2 T
    assert [val[(DESIGN, f"c{c}_reject")] for c in (1, 2, 3)] == [1, 1, 0]
    assert [val[(DESIGN, f"c{c}_n")] for c in (1, 2, 3)] == [57, 38, 29]
    assert [round(val[(DESIGN, f"c{c}_window")], 3) for c in (1, 2, 3)] == [2.981, 0.994, 0.674]
    assert [round(val[(DESIGN, f"c{c}_p_cu")], 1) for c in (1, 2, 3)] == [198.1, 158.5, 134.4]
    assert [round(val[(DESIGN, f"c{c}_d_t")], 1) for c in (1, 2, 3)] == [56.5, 36.9, 27.7]
    for c, mpn in zip((1, 2, 3), CORES):
        ws = loop[mpn]
        assert (val[(DESIGN, f"c{c}_n")], val[(DESIGN, f"c{c}_window")], val[(DESIGN, f"c{c}_l_gap")],
                val[(DESIGN, f"c{c}_r_dc")]) == pytest.approx((ws["N"], ws["window_use"], ws["l_gap"], ws["R_dc"]),
                                                               rel=1e-12)
    assert (round(val[(DESIGN, "di_pp")], 2), round(val[(DESIGN, "i_pk")], 2)) == (39.06, 226.63)
    assert round(val[(DESIGN, "c3_l_gap")] * 1e3, 3) == 7.046
    # G-09 on the inductor built on CORE-C: iGSE 63.26 W (worksheet's sampled triangle; closed form within 0.1 %),
    # Steinmetz for a sinusoid 69.38 W (TV-G09-001), R_dc 6.268 mΩ, P_cu 134.4 W
    assert val[(CORE_LOSS, "p_core")] == pytest.approx(63.26, rel=2e-3)
    assert round(val[(CORE_LOSS, "p_core_sine")], 2) == 69.38 and round(val[(CORE_LOSS, "b_ripple_pk")], 3) == 0.101
    assert val[(CORE_LOSS, "p_core")] == pytest.approx(val[(DESIGN, "c3_p_core")], rel=1e-12)
    assert round(val[(WINDING, "r_dc")] * 1e3, 3) == 6.268 and round(val[(WINDING, "p_cu")], 1) == 134.4
    # G-11 (TV-G11-001 and the example): 1299.5 Hz, 3.764 A, gain 1.00148, −43.6 dB; margins of 10·f_out < f_r < f_sw/2
    assert round(val[(FILTER, "f_res")], 1) == 1299.5 and round(val[(FILTER, "i_c")], 3) == 3.764
    assert round(val[(FILTER, "gain_fout")], 5) == 1.00148 and round(val[(FILTER, "atten_fsw_db")], 1) == -43.6
    assert val[(FILTER, "margin_low")] > 0 and val[(FILTER, "margin_high")] > 0
    # read-through provenance: every core value names the component revision and its section D content hash
    ev = s.call("GET", f"/runs/{out['id']}/evidence", 200)["document"]["inputs"]
    pins = {d["path"]: d for d in s.call("GET", f"/revisions/{rev}/component-assignments", 200)["items"]}
    src = ev["sources"][f"pos.core_candidate.a_w@{CAND[0]}"]
    assert src["provenance"] == "DATASHEET" and src["fixture"] is True and src["designator"] == "NOM"
    assert src["content_hash"] == pins[CAND[0]]["content_hash"] and src["component_revision"].startswith("FIXTURE-MFR:FIXCOREA")
    assert ev["bindings"][f"pos.inductor.v_e@{L_OUT}"] == {"qty": {"value": pytest.approx(1.4e-3), "unit": "m**3"}}
    # the outputs of each candidate are bound at its position
    res = {(r["binding_key"], r["output"]): r for r in results(s, out["id"])["method_outputs"]}
    assert res[(k(DESIGN), "c2_reject")]["definition"] == "pos.core_candidate.reject_code"


def test_the_fringing_flag_keeps_the_values_and_marks_the_design_out_of_model_range(stack):
    """G-10 item 4 and example: a 7 mm single gap on 2000 mm² makes fringing significant; with the FIXTURE gap-ratio
    limit 0.1 the chosen CORE-C (l_g/√A_e = 0.158) is flagged OUT_OF_MODEL_RANGE, values kept (D.11.3)."""
    s = stack
    rev, _ = mag_design(s)
    out = run(s, rev)
    o = outputs(s, out["id"])
    rows = [r for (a, _n, _c), r in o.items() if a == DESIGN]
    assert {r["status"] for r in rows} == {"OUT_OF_MODEL_RANGE"} and all(r["value"] is not None for r in rows)
    assert o[(DESIGN, "choice", "OP1")]["value"] == 3
    assert o[(DESIGN, "c3_gap_ratio", "OP1")]["value"] == pytest.approx(0.0070455 / math.sqrt(0.002), rel=1e-4)
    assert any(f.startswith(f"{k(DESIGN)} choice in ") and "OUT_OF_MODEL_RANGE" in f for f in out["findings"])
    assert {r["status"] for (a, _n, _c), r in o.items() if a in (CORE_LOSS, WINDING, FILTER)} == {"OK"}


def test_no_feasible_core_records_every_rejection_and_the_catalogue_order_decides(stack):
    s = stack
    rev, _ = mag_design(s, dt_max=20.0, gap_ratio_max=1.0)
    out = run(s, rev)
    o = outputs(s, out["id"])
    assert o[(DESIGN, "choice", "OP1")]["value"] == 0 and o[(ENVELOPE, "choice", "OP1")]["value"] == 0
    assert [o[(DESIGN, f"c{c}_reject", "OP1")]["value"] for c in (1, 2, 3)] == [5, 5, 4]
    # PR-S3MAG-003: no feasible core is a HARD rule failure with a finding, never a plain OK
    assert rule_result(s, out["id"]) == {"FAIL"} and out["assessment"] == "INFEASIBLE"
    assert any(r.startswith(f"HARD FAIL: {RULE} at {L_OUT}") for r in out["assessment_reasons"])
    assert not any("CV-02" in r and ("/l_out" in r or "/l_core_" in r) for r in out["assessment_reasons"])
    # CORE-C first in the catalogue: chosen at once (D.14.3 stopping rule)
    rev2, _ = mag_design(s, cores=("FIX-CORE-C", "FIX-CORE-A", "FIX-CORE-B"), gap_ratio_max=1.0)
    assert outputs(s, run(s, rev2)["id"])[(DESIGN, "choice", "OP1")]["value"] == 1


# ================================================================== acceptance 6: never defaulted
def test_an_unassigned_candidate_or_a_missing_core_fact_is_never_defaulted(stack):
    s = stack
    rev, _ = mag_design(s, cores=("FIX-CORE-A", "FIX-CORE-B", None), out_core=None, gap_ratio_max=1.0)
    out = run(s, rev)
    o = outputs(s, out["id"])
    assert {r["status"] for (a, _n, _c), r in o.items() if a in (DESIGN, CORE_LOSS, WINDING)} == {"UNKNOWN_INPUT"}
    assert all(r["value"] is None for (a, _n, _c), r in o.items() if a in (DESIGN, CORE_LOSS, WINDING))
    assert o[(FILTER, "f_res", "OP1")]["status"] == "OK"                       # needs no core
    # a core without its Steinmetz exponent at the inductor position: MISSING_COMPONENT_DATA, nothing chosen
    _, bare = new_part(s, "FIX-CORE-NOBETA", "MAGNETIC_CORE", "MAGNETIC")
    for key, value, unit in (("a_e", 0.002, "m**2"), ("a_w", 0.0045, "m**2"), ("mlt", 0.4, "m"), ("v_e", 0.0014, "m**3"),
                             ("r_th_sa", 0.14, "K/W"), ("steinmetz_k", 1.2, ""), ("steinmetz_alpha", 1.51, "")):
        fact(s, bare["id"], key, value, unit, designator="NOM" if key in ("a_e", "a_w", "mlt", "v_e") else "TYP")
    s.call("POST", f"/component-revisions/{bare['id']}:lock", 200)
    assign(s, rev, CAND[2], bare["id"])
    assign(s, rev, L_OUT, bare["id"])
    out = run(s, rev)
    o = outputs(s, out["id"])
    assert {r["status"] for (a, _n, _c), r in o.items() if a in (DESIGN, CORE_LOSS)} == {"MISSING_COMPONENT_DATA"}
    assert o[(WINDING, "p_cu", "OP1")]["status"] == "OK"                        # reads no Steinmetz data
    assert any(f.startswith(f"MISSING_COMPONENT_DATA: pos.core_candidate.steinmetz_beta@{CAND[2]}") for f in out["findings"])
    # unknown PF upstream: the line current is UNKNOWN and so is everything that needs it, never defaulted
    rev3, _ = mag_design(s, pf=None, gap_ratio_max=1.0)
    o3 = outputs(s, run(s, rev3)["id"])
    assert {r["status"] for (a, _n, _c), r in o3.items() if a in (LINE, DESIGN, WINDING)} == {"UNKNOWN_INPUT"}


def test_a_core_cannot_sit_at_a_switch_position_and_a_switch_cannot_be_a_candidate(stack):
    s = stack
    ids = load_api(s, only=["FIX-CORE-A", "FIX-IGBTMOD-1200-300"])
    rev = design(s, inv=INV110)
    problem(assign(s, rev, CAND[0], ids["FIX-IGBTMOD-1200-300"], status=422), 422, "COMPONENT_ROLE_MISMATCH")
    problem(assign(s, rev, f"{STAGE}/leg[A]/S_hi", ids["FIX-CORE-A"], status=422), 422, "COMPONENT_ROLE_MISMATCH")
    assign(s, rev, CAND[0], ids["FIX-CORE-A"])
    assign(s, rev, L_OUT, ids["FIX-CORE-A"])


# ================================================================== acceptance 9: replay and tampering
def test_replay_reproduces_and_a_tampered_core_fact_is_detected(stack, database):
    s = stack
    rev, ids = mag_design(s, gap_ratio_max=1.0)
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    lf = s.call("GET", f"/revisions/{rev}/lockfile", 200)
    assert sorted(d["assignment_path"] for d in lf["D"]) == sorted(CAND + [L_OUT])
    assert {(x["package_id"], x["version"]) for x in lf["A"]} >= {
        ("params.magnetics", "1.0.0"), ("methods.magnetics", "1.0.0"), ("topo.inverters", "2.10.0")}
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    (r,) = rp["runs"]
    assert rp["outcome"] == "REPRODUCED" and r["replay_output_hash"] == out["output_hash"]
    assert rp["integrity"]["component_hashes_ok"] is True
    with psycopg.connect(database) as conn:
        conn.execute("SET session_replication_role = replica")            # triggers off, as a superuser could
        conn.execute("UPDATE comp.spec_fact SET value = 0.9 WHERE component_revision_id = %s AND key = 'steinmetz_k'",
                     (ids["FIX-CORE-B"],))
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert any(m.startswith(f"section D {CAND[1]}") and "content" in m for m in body["details"]["mismatches"])
    (bad, _) = s.call("GET", f"/revisions/{rev}/replays", 200)
    assert bad["outcome"] == "INTEGRITY_FAILURE" and bad["integrity"]["component_hashes_ok"] is False


def test_a_changed_assignment_changes_the_inputs_of_the_next_run(stack):
    s = stack
    rev, ids = mag_design(s, gap_ratio_max=1.0)
    first = run(s, rev)
    assign(s, rev, L_OUT, ids["FIX-CORE-B"])
    second = run(s, rev)
    assert second["input_snapshot_hash"] != first["input_snapshot_hash"]
    a = outputs(s, first["id"])[(CORE_LOSS, "p_core", "OP1")]["value"]
    b = outputs(s, second["id"])[(CORE_LOSS, "p_core", "OP1")]["value"]
    assert a != b                                             # CORE-B: other A_e and V_e at the same N


# ================================================================== acceptance 7: older pinned designs undisturbed
# S3-ST: methods.magnetics 1.1.0 needs params.magnetics, so it and topo.inverters 2.13.0 are left out of OLD too
OLD = [p for p in PACKAGES if p not in ("params.magnetics@1.0.0", "methods.magnetics@1.0.0", "topo.inverters@2.10.0",
                                        "methods.magnetics@1.1.0", "topo.inverters@2.13.0")]
NEW = ["params.magnetics@1.0.0", "methods.magnetics@1.0.0", "topo.inverters@2.10.0"]


def test_publishing_the_s3mag_packages_does_not_disturb_a_revision_pinned_to_the_old_versions(database):
    from .test_s3plan_api import CHAIN, INV14, chain_values
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    publish(s, *(load_file(FIX / f"{p}.json") for p in OLD))
    rev = design(s, inv=INV14)
    put(s, rev, *chain_values())
    planned(s, rev, *(k(a) for a in CHAIN))
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    before = (s.call("GET", f"/revisions/{rev}/lockfile", 200), analyses(s, rev),
              s.call("GET", f"/revisions/{rev}/parameters", 200, params={"limit": 200})["items"])
    publish(s, *(load_file(FIX / f"{p}.json") for p in NEW))
    assert (s.call("GET", f"/revisions/{rev}/lockfile", 200), analyses(s, rev),
            s.call("GET", f"/revisions/{rev}/parameters", 200, params={"limit": 200})["items"]) == before
    assert not {(x["package_id"], x["version"]) for x in before[0]["A"]} & {tuple(p.split("@")) for p in NEW}
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED" and rp["runs"][0]["replay_output_hash"] == out["output_hash"]
    # the older topology revision has no inductor positions; the new one has them and binds the four analyses
    problem(s.client.get(f"/api/v1/revisions/{rev}/elements", params={"path": L_OUT}), 404, "PATH_NOT_FOUND")
    fresh = design(s, inv=INV110)
    assert s.call("GET", f"/revisions/{fresh}/elements", 200, params={"path": L_OUT})["items"]
    a = analyses(s, fresh)
    assert {x.split("::")[1] for x in a} >= {DESIGN, CORE_LOSS, WINDING, FILTER}
    assert a[k(FILTER)]["candidates"] == [{"method": "filter.lc_standalone", "version": "^1.0"}]


# ================================================================== review round 1 (PR-S3MAG-001 … -007)
def test_the_choice_over_the_envelope_needs_one_core_feasible_at_every_point(stack):
    """PR-S3MAG-003: OP1 (750 V, PF 0.95) chooses CORE-C; OP2 (600 V, PF 0.8: larger current) rejects every core. The
    per-point choice differs; the envelope choice is 0 in both contexts and the HARD rule fails."""
    s = stack
    rev = design(s, points=("OP1", "OP2"), inv=INV110)
    ids = core_ids(s)
    put(s, rev, *mag_values(gap_ratio_max=1.0), assumed(DC, "port.dc_bus.v_dc", op("OP2"), v(600.0)),
        param(AC, "port.ac_3ph.pf", op("OP2"), v(0.8, "")))
    for path, mpn in zip(CAND, CORES):
        assign(s, rev, path, ids[mpn])
    assign(s, rev, L_OUT, ids["FIX-CORE-C"])
    planned(s, rev, *(k(a) for a in MAG))
    s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": STAGE, "constraint_key": RULE})
    out = run(s, rev)
    o = outputs(s, out["id"])
    assert (o[(DESIGN, "choice", "OP1")]["value"], o[(DESIGN, "choice", "OP2")]["value"]) == (3, 0)
    assert (o[(ENVELOPE, "choice", "OP1")]["value"], o[(ENVELOPE, "choice", "OP2")]["value"]) == (0, 0)
    assert out["assessment"] == "INFEASIBLE"
    # OP2 at 80 kW: CORE-B is the first feasible core there, CORE-C at OP1; the core that works at both is CORE-C
    put(s, rev, assumed(DC, "port.dc_bus.v_dc", op("OP2"), v(750.0)), param(AC, "port.ac_3ph.pf", op("OP2"), v(0.95, "")),
        param(AC, "port.ac_3ph.p", op("OP2"), v(80, "kW"), behaviour="INPUT"))
    out = run(s, rev)
    o = outputs(s, out["id"])
    assert (o[(DESIGN, "choice", "OP1")]["value"], o[(DESIGN, "choice", "OP2")]["value"]) == (3, 2)
    assert (o[(ENVELOPE, "choice", "OP1")]["value"], o[(ENVELOPE, "choice", "OP2")]["value"]) == (3, 3)
    assert rule_result(s, out["id"]) == {"PASS"}


def test_a_filter_at_or_near_resonance_is_never_ok(stack):
    """PR-S3MAG-001: C entered in µF at the resonance with f_out and with f_sw gives MODEL_NOT_APPLICABLE (numerical
    tolerance 1e-6, M-11); 0.1 % off resonance with f_out the values are kept and flagged OUT_OF_MODEL_RANGE."""
    s = stack
    rev, _ = mag_design(s, gap_ratio_max=1.0)
    at_fout, at_fsw = 1e6 / ((2 * math.pi * 50) ** 2 * 300e-6), 1e6 / ((2 * math.pi * 16e3) ** 2 * 300e-6)
    for c_uf, want in ((round(at_fout, 6), "MODEL_NOT_APPLICABLE"),             # 33774.2 µF: f_r = f_out
                       (round(at_fsw, 10), "MODEL_NOT_APPLICABLE"),             # 0.3298 µF: f_r = f_sw
                       (round(at_fsw, 4), "OUT_OF_MODEL_RANGE"),                # 0.006 % off f_sw (tolerance 1e-6)
                       (round(at_fout * 1.001, 4), "OUT_OF_MODEL_RANGE"),       # 0.05 % below f_out
                       (round(1e6 / ((2 * math.pi * 9e3) ** 2 * 300e-6), 4), "OUT_OF_MODEL_RANGE")):  # f_r 9 kHz > f_sw/2
        put(s, rev, dv(STAGE, "inv.vsi2l.stage.c_f", v(c_uf, "uF")))
        out = run(s, rev)
        rows = [r for (a, _n, _c), r in outputs(s, out["id"]).items() if a == FILTER]
        assert {r["status"] for r in rows} == {want}, (c_uf, rows)
        assert all((r["value"] is None) == (want == "MODEL_NOT_APPLICABLE") for r in rows)
        assert any(f.startswith(f"{k(FILTER)} f_res in ") and want in f for f in out["findings"])


@pytest.mark.parametrize("out_core, n, b_pk", [("FIX-CORE-A", 29, 2.344), ("FIX-CORE-C", 3, 11.33)])
def test_the_inductor_as_built_is_checked_against_the_flux_limit(stack, out_core, n, b_pk):
    """PR-S3MAG-002 (G-10 item 9): the core at l_out with the entered N runs above B_max = 1.2 T: core-loss results kept
    and flagged OUT_OF_MODEL_RANGE, B̂ reported; the core search in the same run still chooses CORE-C (M-04)."""
    s = stack
    rev, _ = mag_design(s, out_core=out_core, gap_ratio_max=1.0)
    put(s, rev, dv(L_OUT, "pos.inductor.n_turns", v(n, "")))
    out = run(s, rev)
    o = outputs(s, out["id"])
    rows = [r for (a, _n, _c), r in o.items() if a == CORE_LOSS]
    assert {r["status"] for r in rows} == {"OUT_OF_MODEL_RANGE"} and all(r["value"] is not None for r in rows)
    assert round(o[(CORE_LOSS, "b_pk", "OP1")]["value"], 3 if n == 29 else 2) == b_pk
    assert any(f.startswith(f"{k(CORE_LOSS)} b_pk in ") and "OUT_OF_MODEL_RANGE" in f for f in out["findings"])
    assert o[(DESIGN, "choice", "OP1")]["value"] == 3


@pytest.mark.parametrize("path, definition, value", [
    (STAGE, "inv.vsi2l.stage.l_f_k_u", v(40, "")), (STAGE, "inv.vsi2l.stage.l_f_fill_max", v(85, "")),
    (STAGE, "inv.vsi2l.stage.l_f_gap_ratio_max", v(-1, "")), (STAGE, "inv.vsi2l.stage.l_f_b_max", v(-1, "T")),
    (STAGE, "inv.vsi2l.stage.l_f_t_winding", v(-300, "degC")), (STAGE, "inv.vsi2l.stage.c_f", v(0, "uF")),
    (L_OUT, "pos.inductor.n_turns", v(0.5, "")), (AC, "port.ac_3ph.f_out", v(0, "Hz"))])
def test_entered_values_outside_their_range_are_refused_at_entry(stack, path, definition, value):
    """PR-S3MAG-004: ranges that follow from the quantity (fraction in (0, 1], positive limit, above absolute zero,
    N ≥ 1); PROPOSED, no engineering data."""
    s = stack
    rev = design(s, inv=INV110)
    behaviour = "INPUT" if path == AC else "DESIGN_VARIABLE"
    r = s.client.put(f"/api/v1/revisions/{rev}/parameters",
                     json={"values": [param(path, definition, "DESIGN_WIDE", value, behaviour=behaviour)]})
    problem(r, 422, "PARAM_RANGE_VIOLATION")


def test_inductor_parts_go_to_the_output_inductor_and_capacitors_nowhere(stack):
    """PR-S3MAG-007 (Pa, Pb, Pd): an INDUCTOR part is accepted at l_out and refused at a candidate position; a film
    capacitor is refused at both."""
    s = stack
    ids = core_ids(s)
    _, ind = new_part(s, "FIX-IND-300U", "INDUCTOR", "MAGNETIC")
    fact(s, ind["id"], "a_e", 0.002, "m**2", designator="NOM")
    s.call("POST", f"/component-revisions/{ind['id']}:lock", 200)
    _, cap = new_part(s, "FIX-CAP-ROLE")
    fact(s, cap["id"], "c_rated", 50, "uF", designator="NOM")
    s.call("POST", f"/component-revisions/{cap['id']}:lock", 200)
    rev = design(s, inv=INV110)
    assign(s, rev, L_OUT, ind["id"])
    problem(assign(s, rev, CAND[0], ind["id"], status=422), 422, "COMPONENT_ROLE_MISMATCH")
    for path in (L_OUT, CAND[1]):
        problem(assign(s, rev, path, cap["id"], status=422), 422, "COMPONENT_ROLE_MISMATCH")
    assign(s, rev, CAND[0], ids["FIX-CORE-A"])
    roles = {a["path"]: a["component_role"] for a in s.call("GET", f"/revisions/{rev}/component-assignments", 200)["items"]}
    assert roles == {L_OUT: "OUTPUT_INDUCTOR", CAND[0]: "CORE_CANDIDATE"}


def test_the_release_check_names_a_candidate_core_as_a_catalogue_entry(stack):
    """PR-S3MAG-005 (RC-109): the P1 finding for a candidate core says it is a catalogue entry of the core search."""
    s = stack
    rev, _ = mag_design(s, gap_ratio_max=1.0)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    rc = s.call("GET", f"/revisions/{rev}/release-check", 200)
    p1 = next(p for p in rc["preconditions"] if p["precondition"] == "P1")
    (cand,) = [f for f in p1["findings"] if f"at {CAND[0]} " in f]
    assert "COMPONENT NOT APPROVED_FOR_DESIGN" in cand and "candidate core of the output-inductor core search" in cand
    (lout,) = [f for f in p1["findings"] if f.endswith(f"at {L_OUT} (FIXTURE data)")]
    assert "candidate" not in lout
