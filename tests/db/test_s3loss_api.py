"""S3-LOSS through HTTP against PostgreSQL (tasks/S3-LOSS/TASK_PACKET.md acceptance 3–11; DR-068).

The G-07 chain on the reference inverter: ``ac.three_phase_current`` → ``mod.index`` → ``wave.2l_carrier_based`` →
``loss.conduction_generic``, ``loss.switching_generic`` → ``loss.position_total``, with the FIXTURE IGBT module of
S3-COMP assigned at the six switch positions (lockfile section D). Curves reach the kernels through component-curve
inputs; the run records which curve it used (plan document, input snapshot, evidence) and replay re-checks it.

FIXTURE data only: the devices of ``packages/components/fixture_devices.json`` (worksheet SwitchModel data, fictitious
manufacturer), variants of it entered by this test, and this test's own operating values. Expected numbers: the G-07
example table and the worksheet closed forms (``worksheets/peep_methods.py``), never the kernels.
"""

import copy
import json
import math
import sys
import uuid
from pathlib import Path

import psycopg
import pytest

from peep.analysis.methods.curve_input import curve_digest

from .api_support import Stack, problem
from .test_s2rel_api import freeze
from .test_s2runb_api import param, results, run, v
from .test_s3comp_api import IGBT, SWITCHES, assign, load_api, new_part
from .test_s3plan_api import AC, DC, STAGE, assumed, design, k, op, plan_of, planned, put

pytestmark = pytest.mark.db
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worksheets"))
import peep_methods as pm  # worksheet reference implementation (golden vectors)

INV16 = "inv.vsi2l/3w@1.6.0"                                   # topo.inverters@2.7.0 (S3-LOSS)
LOSS = ("AC_LINE_CURRENT", "MODULATION_INDEX", "DEVICE_CURRENT_WAVEFORMS", "CONDUCTION_LOSS", "SWITCHING_LOSS",
        "DEVICE_LOSS_TOTALS")
POS = {f"{STAGE}/leg[{p[0].upper()}]/S_{p[2:]}": p for p in ("a_hi", "a_lo", "b_hi", "b_lo", "c_hi", "c_lo")}
DEVICE = json.loads((ROOT / "packages" / "components" / "fixture_devices.json").read_text())["devices"][0]
IGBT_WS = pm.SwitchModel(v0_25=0.80, r_25=2.2e-3, tc_v0=-1.0e-3, tc_r=0.004, e_sw_ref=0.060, i_ref=300, v_ref=600,
                         tc_esw=0.003)
DIODE_WS = pm.SwitchModel(v0_25=0.90, r_25=1.6e-3, tc_v0=-1.5e-3, tc_r=0.003, e_sw_ref=0.018, i_ref=300, v_ref=600,
                          tc_esw=0.004)
CURVE_INPUTS = {"CONDUCTION_LOSS": ("v_ce_vs_ic_tj", "v_f_vs_if_tj"), "SWITCHING_LOSS": ("e_sw_vs_ic_tj", "e_rr_vs_if_tj")}


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def modulation(mod):
    """The stage's modulation scheme (ENUM, DESIGN_WIDE, SELECTABLE): a required input of the G-07 methods and of the
    ripple closed form (PR-S3LOSS-001)."""
    return param(STAGE, "inv.vsi2l.stage.modulation", "DESIGN_WIDE", {"form": "ENUM", "value": mod},
                 configurability="SELECTABLE")


def loss_values(point="OP1", p_kw=100.0, pf=0.95, v_dc=750.0, t_j=125.0, t_jd=125.0, skip=(), mod="SPWM"):
    """100 kW, 415 V, PF 0.95, V_dc 750 V (ASSUMED), f_sw 16 kHz, SPWM; T_j of every transistor and diode entered as
    ASSUMED values per operating point (DERIVED definitions: SG-ET of S3-THERM gives them later)."""
    vals = [param(AC, "port.ac_3ph.v_ll_rms", "DESIGN_WIDE", v(415)),
            modulation(mod) if mod and point == "OP1" else None,
            param(STAGE, "inv.vsi2l.stage.f_sw", "DESIGN_WIDE", v(16, "kHz"), behaviour="DESIGN_VARIABLE"),
            param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(p_kw, "kW")) if point == "OP1" else None,
            assumed(DC, "port.dc_bus.v_dc", op(point), v(v_dc)), param(AC, "port.ac_3ph.pf", op(point), v(pf, ""))]
    for path in SWITCHES:
        if (path, "t_j") not in skip:
            vals.append(assumed(path, "pos.switch.t_j", op(point), v(t_j, "degC")))
        if (path, "t_jd") not in skip:
            vals.append(assumed(path, "pos.switch.t_j_diode", op(point), v(t_jd, "degC")))
    return [x for x in vals if x is not None]


def loss_design(s, points=("OP1",), parts=None, n=1, values=None):
    """The reference inverter on topology 1.6.0 with the six G-07 analyses planned and, if ``parts`` is given
    (path -> component revision id), the parts assigned with multiplicity ``n``."""
    rev = design(s, points=points, inv=INV16)
    put(s, rev, *(values or loss_values()))
    planned(s, rev, *(k(a) for a in LOSS))
    for path, rid in (parts or {}).items():
        assign(s, rev, path, rid, n)
    return rev


def outs(s, run_id):
    """{(analysis, output, context): row}"""
    return {(o["binding_key"].split("::")[1], o["output"], o["context_key"].split("/")[-1]): o
            for o in results(s, run_id)["method_outputs"]}


def oracle(i_l, pf, m, v_dc, f_sw, t_t, t_d, n=1):
    """Worksheet G-07 closed forms per device (Î/n per device)."""
    ipk = math.sqrt(2) * i_l / n
    return {"p_cond_t": pm.conduction_2l_closed_form(ipk, m, pf, IGBT_WS.v0(t_t), IGBT_WS.r(t_t), "T"),
            "p_cond_d": pm.conduction_2l_closed_form(ipk, m, pf, DIODE_WS.v0(t_d), DIODE_WS.r(t_d), "D"),
            "p_sw_t": pm.switching_closed_form(ipk, v_dc, f_sw, IGBT_WS, t_t),
            "p_rr_d": pm.switching_closed_form(ipk, v_dc, f_sw, DIODE_WS, t_d)}


def igbt_variant(s, mpn, *, curves=None, drop_facts=(), extra_curves=()):
    """FIXTURE: a variant of the FIXTURE IGBT module entered through the API (``curves``: key -> document or None to
    leave it out; ``extra_curves``: further (key, document)); locked; returns its revision id."""
    _, r = new_part(s, mpn, ctype="IGBT_MODULE", cls="POWER_SEMICONDUCTOR")
    for f in DEVICE["facts"]:
        if f["key"] not in drop_facts:
            s.call("POST", f"/component-revisions/{r['id']}/facts", 201, json={"conditions": {}, "unit": ""} | f)
    docs = {c["key"]: c["curve"] for c in DEVICE["curves"]} | (curves or {})
    for key, doc in [*docs.items(), *extra_curves]:
        if doc is not None:
            s.call("POST", f"/component-revisions/{r['id']}/curves", 201, json={"key": key, "curve": doc})
    s.call("POST", f"/component-revisions/{r['id']}:lock", 200)
    return r["id"]


def curve_doc(key, **change):
    return copy.deepcopy(next(c["curve"] for c in DEVICE["curves"] if c["key"] == key)) | change


# ================================================================== acceptance 4, 7, 8, 10: the chain
def test_the_loss_chain_runs_on_the_reference_inverter_and_records_the_curves_it_used(stack):
    s = stack
    ids = load_api(s, only=[IGBT])
    rev = loss_design(s, points=("OP1", "OP2"), parts=dict.fromkeys(SWITCHES, ids[IGBT]),
                      values=loss_values() + loss_values("OP2", pf=0.9, v_dc=700.0, t_j=100.0, t_jd=90.0))
    out = run(s, rev)
    o = outs(s, out["id"])
    doc = plan_of(s, out["id"])
    order = [m["binding_key"].split("::")[1] for m in doc["methods"]]
    # D.11.2: dependency order (the waveform and the switching loss need only the line current; the conduction loss
    # needs the modulation index too; the totals need both losses)
    for before, after in (("AC_LINE_CURRENT", "DEVICE_CURRENT_WAVEFORMS"), ("MODULATION_INDEX", "CONDUCTION_LOSS"),
                          ("AC_LINE_CURRENT", "SWITCHING_LOSS"), ("CONDUCTION_LOSS", "DEVICE_LOSS_TOTALS"),
                          ("SWITCHING_LOSS", "DEVICE_LOSS_TOTALS")):
        assert order.index(before) < order.index(after), order
    assert {r["status"] for r in o.values()} == {"OK"}, [x for x in o.values() if x["status"] != "OK"][:3]
    i_l, m = o[("AC_LINE_CURRENT", "i_l", "OP1")]["value"], o[("MODULATION_INDEX", "m", "OP1")]["value"]
    # G-07 example table (FIXTURE IGBT/diode, T_j 125 °C; 100 kW, PF 0.95, 750 V, 16 kHz), per device at every position
    for p in POS.values():
        got = [round(o[(a, f"{q}_{p}", "OP1")]["value"], 2) for a, q in (
            ("CONDUCTION_LOSS", "p_cond_t"), ("SWITCHING_LOSS", "p_sw_t"), ("CONDUCTION_LOSS", "p_cond_d"),
            ("SWITCHING_LOSS", "p_rr_d"))]
        assert got == [67.17, 263.69, 11.08, 79.11], (p, got)
        assert [round(o[("DEVICE_CURRENT_WAVEFORMS", f"{q}_{p}", "OP1")]["value"], 2) for q in (
            "i_rms_t", "i_avg_t", "i_rms_d", "i_avg_d")] == [96.27, 55.18, 38.14, 10.74]
    # acceptance 4: the worksheet closed forms within 0.5 % at both operating points (OP2: PF 0.9, 700 V, 100/90 °C)
    for ck, pf, vdc, tt, td in (("OP1", 0.95, 750.0, 125.0, 125.0), ("OP2", 0.9, 700.0, 100.0, 90.0)):
        il, mm = o[("AC_LINE_CURRENT", "i_l", ck)]["value"], o[("MODULATION_INDEX", "m", ck)]["value"]
        want = oracle(il, pf, mm, vdc, 16e3, tt, td)
        for p in POS.values():
            for q, a in (("p_cond_t", "CONDUCTION_LOSS"), ("p_cond_d", "CONDUCTION_LOSS"), ("p_sw_t", "SWITCHING_LOSS"),
                         ("p_rr_d", "SWITCHING_LOSS")):
                assert o[(a, f"{q}_{p}", ck)]["value"] == pytest.approx(want[q], rel=0.005), (ck, p, q)
                assert o[(a, f"{q}_{p}", ck)]["unit"] == "W"
            # totals per device, per position, per stage (D.14.2; OD-08 a with n = 1)
            p_t = o[("DEVICE_LOSS_TOTALS", f"p_t_{p}", ck)]["value"]
            p_d = o[("DEVICE_LOSS_TOTALS", f"p_d_{p}", ck)]["value"]
            assert p_t == pytest.approx(o[("CONDUCTION_LOSS", f"p_cond_t_{p}", ck)]["value"]
                                        + o[("SWITCHING_LOSS", f"p_sw_t_{p}", ck)]["value"], rel=1e-12)
            assert o[("DEVICE_LOSS_TOTALS", f"p_pos_{p}", ck)]["value"] == pytest.approx(p_t + p_d, rel=1e-12)
        assert o[("DEVICE_LOSS_TOTALS", "p_semis", ck)]["value"] == pytest.approx(
            sum(o[("DEVICE_LOSS_TOTALS", f"p_pos_{p}", ck)]["value"] for p in POS.values()), rel=1e-12)
    assert (round(i_l, 2), round(m, 4)) == (146.44, 0.9036)
    assert round(o[("DEVICE_LOSS_TOTALS", "p_semis", "OP1")]["value"], 0) == 2526       # 6 × 421.05 W
    # acceptance 7: the plan document and the evidence name every curve the kernels were given
    lf_d = {a["path"]: a for a in s.call("GET", f"/revisions/{rev}/component-assignments", 200)["items"]}
    info = s.call("GET", f"/component-revisions/{ids[IGBT]}", 200)
    digests = {c["key"]: curve_digest(c["key"], c["document"]) for c in info["curves"]}
    rows = doc["component_curves"]
    assert len(rows) == 24 and {r["status"] for r in rows} == {"BOUND"}
    for r in rows:
        analysis = r["binding_key"].split("::")[1]
        assert r["curve"] in CURVE_INPUTS[analysis]
        path = r["binding"].split("@", 1)[1]
        assert r["component_revision"] == "FIXTURE-MFR:FIXIGBTMOD1200300#A" and r["designator"] == "TYP"
        assert r["curve_sha256"] == digests[r["curve"]] and r["content_hash"] == lf_d[path]["content_hash"]
    ev = s.call("GET", f"/runs/{out['id']}/evidence", 200)["document"]
    key = f"curve:e_sw_vs_ic_tj:TYP@{STAGE}/leg[B]/S_lo"
    assert ev["inputs"]["sources"][key] == {
        "provenance": "DATASHEET", "component_revision": "FIXTURE-MFR:FIXIGBTMOD1200300#A", "multiplicity": 1,
        "content_hash": lf_d[f"{STAGE}/leg[B]/S_lo"]["content_hash"], "curve": "e_sw_vs_ic_tj", "designator": "TYP",
        "curve_sha256": digests["e_sw_vs_ic_tj"], "fixture": True}
    stored = ev["inputs"]["curves"][key]["document"]
    assert stored["conditions"] == {"V_CE": {"value": 600.0, "unit": "V"}} and "datasheet" not in stored["source"]
    assert ev["inputs"]["bindings"][f"pos.switch.k_v_esw@{STAGE}/leg[A]/S_hi"] == {"qty": {"value": 1.0, "unit": ""}}
    assert out["runtime_manifest"]["curve_interpolator"].startswith("peep-curves 1.0.0")
    # the same revision and inputs give the same hashes
    again = run(s, rev)
    assert (again["input_snapshot_hash"], again["plan_hash"], again["output_hash"]) == (
        out["input_snapshot_hash"], out["plan_hash"], out["output_hash"])


# ================================================================== acceptance 6, 9: UNKNOWN is never defaulted
def test_no_assignment_or_no_junction_temperature_is_unknown_input(stack):
    s = stack
    ids = load_api(s, only=[IGBT])
    hi_a = f"{STAGE}/leg[A]/S_hi"
    rev = loss_design(s, values=loss_values(skip={(hi_a, "t_jd")}))
    o = outs(s, run(s, rev)["id"])
    assert o[("DEVICE_CURRENT_WAVEFORMS", "i_avg_t_a_hi", "OP1")]["status"] == "OK"     # needs no device
    for a in ("CONDUCTION_LOSS", "SWITCHING_LOSS", "DEVICE_LOSS_TOTALS"):
        assert {r["status"] for (an, _, _), r in o.items() if an == a} == {"UNKNOWN_INPUT"}, a
        assert {r["value"] for (an, _, _), r in o.items() if an == a} == {None}
    for path in SWITCHES:
        assign(s, rev, path, ids[IGBT])
    out = run(s, rev)
    o = outs(s, out["id"])
    # the diode junction temperature of one position is not entered: UNKNOWN, never 25 °C or 125 °C
    assert o[("CONDUCTION_LOSS", "p_cond_d_a_hi", "OP1")]["status"] == "UNKNOWN_INPUT"
    assert any("UNKNOWN" in f and "t_jd_a_hi" in f for f in out["findings"]), out["findings"]
    put(s, rev, assumed(hi_a, "pos.switch.t_j_diode", op("OP1"), v(125, "degC")))
    o = outs(s, run(s, rev)["id"])
    assert {r["status"] for r in o.values()} == {"OK"}


# ================================================================== acceptance 6: MISSING_COMPONENT_DATA
@pytest.mark.parametrize(("case", "make", "analysis", "finding"), [
    ("no curve", lambda s: igbt_variant(s, "FIX-NOVCE", curves={"v_ce_vs_ic_tj": None}), "CONDUCTION_LOSS",
     "has no curve v_ce_vs_ic_tj TYP"),
    ("two curves", lambda s: igbt_variant(s, "FIX-TWOESW", extra_curves=[("e_sw_vs_ic_tj", curve_doc(
        "e_sw_vs_ic_tj", conditions={"V_CE": {"value": 800, "unit": "V"}}))]), "SWITCHING_LOSS",
     "has 2 curves e_sw_vs_ic_tj TYP"),
    ("no reference voltage", lambda s: igbt_variant(s, "FIX-NOVREF", curves={"e_sw_vs_ic_tj": curve_doc(
        "e_sw_vs_ic_tj", conditions={})}), "SWITCHING_LOSS", "records no test condition V_CE"),
    ("other axes", lambda s: igbt_variant(s, "FIX-AXES", curves={"v_f_vs_if_tj": curve_doc("v_ce_vs_ic_tj")}),
     "CONDUCTION_LOSS", "has the axes ['I_C', 'T_j']"),
    ("no k_v fact", lambda s: igbt_variant(s, "FIX-NOKV", drop_facts=("k_v_err",)), "SWITCHING_LOSS",
     "has no fact k_v_err"),
], ids=["no curve", "two curves", "no reference voltage", "other axes", "no k_v fact"])
def test_a_missing_or_ambiguous_curve_or_fact_is_missing_component_data(stack, case, make, analysis, finding):
    s = stack
    ids = load_api(s, only=[IGBT])
    bad = make(s)
    parts = dict.fromkeys(SWITCHES, ids[IGBT]) | {f"{STAGE}/leg[C]/S_lo": bad}
    out = run(s, loss_design(s, parts=parts))
    o = outs(s, out["id"])
    assert {r["status"] for (an, _, _), r in o.items() if an == analysis} == {"MISSING_COMPONENT_DATA"}, case
    assert {r["status"] for (an, _, _), r in o.items() if an == "DEVICE_LOSS_TOTALS"} == {"MISSING_COMPONENT_DATA"}
    other = "SWITCHING_LOSS" if analysis == "CONDUCTION_LOSS" else "CONDUCTION_LOSS"
    assert {r["status"] for (an, _, _), r in o.items() if an == other} == {"OK"}      # the other method is not touched
    assert any(f.startswith("MISSING_COMPONENT_DATA") and finding in f for f in out["findings"]), out["findings"]


# ================================================================== acceptance 5, 8: curve range and parallel devices
def test_out_of_curve_range_is_withheld_and_parallel_devices_bring_the_current_back_into_range(stack):
    """G-07 item 9: 250 kW gives Î = 518 A, above the curve maximum of 400 A: no loss (FORBIDDEN, D.8). Two devices in
    parallel carry 259 A each (OD-08 a): in range, per-device losses at Î/2, the position twice the device."""
    s = stack
    ids = load_api(s, only=[IGBT])
    rev = loss_design(s, parts=dict.fromkeys(SWITCHES, ids[IGBT]), values=loss_values(p_kw=250.0))
    out = run(s, rev)
    o = outs(s, out["id"])
    for a in ("CONDUCTION_LOSS", "SWITCHING_LOSS", "DEVICE_LOSS_TOTALS"):
        rows = [r for (an, _, _), r in o.items() if an == a]
        assert {(r["status"], r["value"]) for r in rows} == {("OUT_OF_MODEL_RANGE", None)}, a
    assert any("OUT_OF_MODEL_RANGE" in f and "p_sw_t_a_hi: I_C = " in f and "outside [0, 400]" in f and "FORBIDDEN" in f
               for f in out["findings"]), out["findings"]
    for path in SWITCHES:
        assign(s, rev, path, ids[IGBT], 2)
    out = run(s, rev)
    o = outs(s, out["id"])
    assert {r["status"] for r in o.values()} == {"OK"}
    il, m = o[("AC_LINE_CURRENT", "i_l", "OP1")]["value"], o[("MODULATION_INDEX", "m", "OP1")]["value"]
    want = oracle(il, 0.95, m, 750.0, 16e3, 125.0, 125.0, n=2)
    for p in POS.values():
        dev = 0.0
        for q, a in (("p_cond_t", "CONDUCTION_LOSS"), ("p_cond_d", "CONDUCTION_LOSS"), ("p_sw_t", "SWITCHING_LOSS"),
                     ("p_rr_d", "SWITCHING_LOSS")):
            assert o[(a, f"{q}_{p}", "OP1")]["value"] == pytest.approx(want[q], rel=0.005)
            dev += o[(a, f"{q}_{p}", "OP1")]["value"]
        assert o[("DEVICE_LOSS_TOTALS", f"p_pos_{p}", "OP1")]["value"] == pytest.approx(2 * dev, rel=1e-12)
    ev = s.call("GET", f"/runs/{out['id']}/evidence", 200)["document"]["inputs"]
    assert ev["sources"][f"curve:v_ce_vs_ic_tj:TYP@{STAGE}/leg[A]/S_hi"]["multiplicity"] == 2


def test_a_junction_temperature_outside_the_curve_is_withheld_and_a_declared_clamp_is_kept_and_flagged(stack):
    s = stack
    ids = load_api(s, only=[IGBT])
    hot = loss_values(t_j=160.0)
    out = run(s, loss_design(s, parts=dict.fromkeys(SWITCHES, ids[IGBT]), values=hot))
    o = outs(s, out["id"])
    assert {(r["status"], r["value"]) for (a, _, _), r in o.items() if a == "CONDUCTION_LOSS"} == {
        ("OUT_OF_MODEL_RANGE", None)}
    assert any("OUT_OF_MODEL_RANGE" in f and "T_j = 160" in f for f in out["findings"]), out["findings"]
    # a curve that declares CLAMP (D.8 "CLAMP or LINEAR only by declaration"): value kept at 150 °C, flagged (D.11.3)
    clamp = igbt_variant(s, "FIX-CLAMP", curves={k_: curve_doc(k_, extrapolation="CLAMP") for k_ in (
        "v_ce_vs_ic_tj", "v_f_vs_if_tj", "e_sw_vs_ic_tj", "e_rr_vs_if_tj")})
    out = run(s, loss_design(s, parts=dict.fromkeys(SWITCHES, clamp), values=hot))
    o = outs(s, out["id"])
    row = o[("CONDUCTION_LOSS", "p_cond_t_a_hi", "OP1")]
    il, m = o[("AC_LINE_CURRENT", "i_l", "OP1")]["value"], o[("MODULATION_INDEX", "m", "OP1")]["value"]
    assert row["status"] == "OUT_OF_MODEL_RANGE"
    assert row["value"] == pytest.approx(oracle(il, 0.95, m, 750, 16e3, 150.0, 125.0)["p_cond_t"], rel=0.005)
    assert o[("DEVICE_LOSS_TOTALS", "p_t_a_hi", "OP1")]["status"] == "OUT_OF_MODEL_RANGE"     # the flag propagates
    assert o[("DEVICE_LOSS_TOTALS", "p_t_a_hi", "OP1")]["value"] is not None
    assert any("CLAMP by declaration" in f for f in out["findings"])


# ================================================================== acceptance 7: replay, tamper, staleness
def _frozen_losses(s):
    """Two runs, then a freeze: the first run (T_j 100 °C) is replayed from the input snapshot in its evidence — the
    curve documents included — because the frozen content (T_j 125 °C) no longer gives its snapshot hash."""
    ids = load_api(s, only=[IGBT])
    rev = loss_design(s, parts=dict.fromkeys(SWITCHES, ids[IGBT]), values=loss_values(t_j=100.0))
    old = run(s, rev)
    put(s, rev, *loss_values())
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    return ids, rev, out, old


@pytest.mark.parametrize("tamper", [
    ("UPDATE comp.curve SET document = jsonb_set(document, '{value,values,6,1}', '0.07') "
     "WHERE component_revision_id = %s AND key = 'e_sw_vs_ic_tj'"),
    ("UPDATE comp.curve SET document = jsonb_set(document, '{extrapolation}', '\"CLAMP\"') "
     "WHERE component_revision_id = %s AND key = 'v_ce_vs_ic_tj'"),
    ("UPDATE comp.curve SET document = jsonb_set(document, '{conditions,V_CE,value}', '800') "
     "WHERE component_revision_id = %s AND key = 'e_sw_vs_ic_tj'"),
    "DELETE FROM comp.curve WHERE component_revision_id = %s AND key = 'v_f_vs_if_tj'"],
    ids=["curve value", "curve policy", "test condition", "deleted curve"])
def test_replay_reproduces_the_losses_and_a_changed_curve_quarantines_the_revision(stack, database, tamper):
    s = stack
    ids, rev, out, old = _frozen_losses(s)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    runs = {r["run_id"]: r for r in rp["runs"]}
    assert rp["outcome"] == "REPRODUCED", rp
    for x, frm in ((out, "frozen content"), (old, "run evidence (inputs changed after this run)")):
        r = runs[x["id"]]
        assert (r["result"], r["replay_output_hash"], r["inputs_from"]) == ("REPRODUCED", x["output_hash"], frm)
        assert r["differences"] == []
    assert old["output_hash"] != out["output_hash"]
    assert rp["integrity"]["component_hashes_ok"] is True
    with psycopg.connect(database) as conn:
        conn.execute("SET session_replication_role = replica")
        assert conn.execute(tamper, (ids[IGBT],)).rowcount == 1
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert any("section D" in m for m in body["details"]["mismatches"]), body["details"]["mismatches"]
    problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")      # quarantined
    with psycopg.connect(database) as conn:                    # PR-S3LOSS-003 g: one security event, not one per call
        assert conn.execute("SELECT count(*) FROM platform.audit_event WHERE action = "
                            "'SECURITY:LOCKFILE_INTEGRITY_FAILURE' AND object_id = %s", (rev,)).fetchone()[0] == 1


def test_another_part_at_one_position_makes_the_run_stale(stack):
    s = stack
    ids = load_api(s, only=[IGBT])
    rev = loss_design(s, parts=dict.fromkeys(SWITCHES, ids[IGBT]))
    first = run(s, rev)
    other = igbt_variant(s, "FIX-SLOWER", curves={"e_sw_vs_ic_tj": curve_doc("e_sw_vs_ic_tj") | {"value": {
        **curve_doc("e_sw_vs_ic_tj")["value"],
        "values": [[2 * x for x in row] for row in curve_doc("e_sw_vs_ic_tj")["value"]["values"]]}}})
    assign(s, rev, f"{STAGE}/leg[B]/S_hi", other)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    f = freeze(s, rev)
    assert f["run_current"] is False and f"latest run {first['id']} is stale" in f["assessment_basis"], f


# ================================================================== review round 1 (PR-S3LOSS-001…006, PR-S3IMP-010)
def test_a_modulation_other_than_spwm_is_not_applicable_and_an_unentered_one_is_unknown(stack):
    """PR-S3LOSS-001: the G-07 waveform model and the G-03 ripple closed form are SPWM. DPWM60 (offered by the topology
    as a selectable stage parameter) gives MODEL_NOT_APPLICABLE with a finding naming it — never the SPWM numbers;
    an unentered modulation gives UNKNOWN_INPUT (never defaulted); SPWM gives the G-07 example values."""
    s = stack
    ids = load_api(s, only=[IGBT])
    rev = loss_design(s, parts=dict.fromkeys(SWITCHES, ids[IGBT]), values=loss_values(mod="DPWM60"))
    planned(s, rev, *(k(a) for a in (*LOSS, "DC_LINK_RIPPLE_CURRENT")))
    out = run(s, rev)
    o = outs(s, out["id"])
    gated = ("DEVICE_CURRENT_WAVEFORMS", "CONDUCTION_LOSS", "SWITCHING_LOSS", "DC_LINK_RIPPLE_CURRENT")
    for (a, name, ck), r in o.items():
        if a in gated or a == "DEVICE_LOSS_TOTALS":
            assert (r["status"], r["value"]) == ("MODEL_NOT_APPLICABLE", None), (a, name, r)
        else:                                                 # line current and modulation index do not depend on it
            assert r["status"] == "OK", (a, name, r)
    for a in gated:
        assert any(f.startswith(f"{STAGE}::{a} ") and "MODEL_NOT_APPLICABLE" in f and "modulation DPWM60" in f
                   for f in out["findings"]), (a, out["findings"])
    # not entered: UNKNOWN_INPUT for the same four, nothing computed as SPWM
    put(s, rev, {k_: x for k_, x in modulation("DPWM60").items() if k_ != "value"}
        | {"status": "UNKNOWN", "missing_data_reason": "FIXTURE: not chosen yet"})
    o = outs(s, run(s, rev)["id"])
    assert {o[(a, n, c)]["status"] for (a, n, c) in o if a in gated} == {"UNKNOWN_INPUT"}
    # SPWM: the G-07 example values
    put(s, rev, modulation("SPWM"))
    o = outs(s, run(s, rev)["id"])
    assert {r["status"] for r in o.values()} == {"OK"}
    assert round(o[("SWITCHING_LOSS", "p_sw_t_a_hi", "OP1")]["value"], 2) == 263.69


def test_a_part_with_a_typ_and_a_max_curve_of_one_key_binds_the_typ_curve(stack):
    """PR-S3LOSS-003 a (planted defect F02): the designator is part of the match; the MAX curve beside the TYP one is
    not a second candidate."""
    s = stack
    both = igbt_variant(s, "FIX-TYPMAX", extra_curves=[("e_sw_vs_ic_tj", curve_doc("e_sw_vs_ic_tj", designator="MAX"))])
    rev = loss_design(s, parts=dict.fromkeys(SWITCHES, both))
    out = run(s, rev)
    o = outs(s, out["id"])
    assert {r["status"] for r in o.values()} == {"OK"}, [f for f in out["findings"] if "MISSING" in f][:2]
    assert round(o[("SWITCHING_LOSS", "p_sw_t_a_hi", "OP1")]["value"], 2) == 263.69
    rows = [r for r in plan_of(s, out["id"])["component_curves"] if r["curve"] == "e_sw_vs_ic_tj"]
    assert len(rows) == 6 and {(r["status"], r["designator"]) for r in rows} == {("BOUND", "TYP")}


def test_a_curve_with_the_right_axes_but_another_value_quantity_is_missing_component_data(stack):
    """PR-S3LOSS-003 e (planted defect F06): the value quantity is checked as well as the axes."""
    s = stack
    wrong = curve_doc("v_f_vs_if_tj")
    wrong["value"] = dict(wrong["value"], name="V_CE")
    part = igbt_variant(s, "FIX-VFQTY", curves={"v_f_vs_if_tj": wrong})
    rev = loss_design(s, parts=dict.fromkeys(SWITCHES, part))
    out = run(s, rev)
    o = outs(s, out["id"])
    assert {o[(a, n, c)]["status"] for (a, n, c) in o if a == "CONDUCTION_LOSS"} == {"MISSING_COMPONENT_DATA"}
    assert any("v_f_vs_if_tj gives V_CE" in f for f in out["findings"]), out["findings"]
    assert {o[(a, n, c)]["status"] for (a, n, c) in o if a == "SWITCHING_LOSS"} == {"OK"}


def test_the_curve_digest_is_the_same_in_two_tenants(database):
    """PR-S3LOSS-003 b (planted defect F04): the recorded curve digest covers the curve, not the tenant's datasheet row
    id, so the same FIXTURE entry gives the same digest in another tenant."""
    got = []
    for _ in range(2):
        s = Stack(database, uuid.uuid4().hex[:6])
        ids = load_api(s, only=[IGBT])
        info = s.call("GET", f"/component-revisions/{ids[IGBT]}", 200)
        assert all("datasheet" in c["document"]["source"] for c in info["curves"])      # a row id is there to drop
        rev = loss_design(s, parts=dict.fromkeys(SWITCHES, ids[IGBT]))
        out = run(s, rev)
        got.append(sorted((r["binding"], r["curve_sha256"]) for r in plan_of(s, out["id"])["component_curves"]))
    assert got[0] == got[1] and len(got[0]) == 24 and all(d for _, d in got[0])


def test_replay_on_another_curve_interpolator_lists_the_difference(stack, monkeypatch):
    """PR-S3LOSS-003 c (planted defect F03): DR-062 item 2 — a replay on other software lists the difference; the
    interpolator the kernels are given is part of the run manifest."""
    from peep.analysis import runs as wp5_runs
    s = stack
    ids = load_api(s, only=[IGBT])
    rev = loss_design(s, parts=dict.fromkeys(SWITCHES, ids[IGBT]))
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    monkeypatch.setattr(wp5_runs, "INTERPOLATOR", "peep-curves 9.9.9 (FIXTURE: another interpolator)")
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    diffs = next(r for r in rp["runs"] if r["run_id"] == out["id"])["differences"]
    assert any("curve interpolator differs" in d and "9.9.9" in d for d in diffs), diffs


def test_a_changed_curve_stales_exactly_the_results_that_read_it(stack, database):
    """PR-S3IMP-010 / PR-S3LOSS-005 (planted defect F05): a curve of the assigned part changes in a DRAFT while every
    fact stays the same. Per result (impact engine): the switching losses that read the curve and the totals built on
    them are stale, in every point; the line current, modulation index, waveform and conduction losses are current.
    Run level: the stale list names the changed curve inputs."""
    s = stack
    ids = load_api(s, only=[IGBT])
    rev = loss_design(s, points=("OP1", "OP2"), parts=dict.fromkeys(SWITCHES, ids[IGBT]),
                      values=loss_values() + loss_values("OP2", pf=0.9, v_dc=700.0))
    out = run(s, rev)
    assert not any(o["calc_stale"] for o in results(s, out["id"])["method_outputs"])
    with psycopg.connect(database) as conn:
        conn.execute("SET session_replication_role = replica")
        assert conn.execute("UPDATE comp.curve SET document = jsonb_set(document, '{value,values,6,1}', '0.07') "
                            "WHERE component_revision_id = %s AND key = 'e_sw_vs_ic_tj'", (ids[IGBT],)).rowcount == 1
    rows = results(s, out["id"])["method_outputs"]
    stale = {(o["binding_key"].split("::")[1], o["output"], o["context_key"].split("/")[-1]) for o in rows
             if o["calc_stale"]}
    want = {(a, o["output"], o["context_key"].split("/")[-1]) for o in rows
            for a in [o["binding_key"].split("::")[1]] if a in ("SWITCHING_LOSS", "DEVICE_LOSS_TOTALS")}
    assert stale == want and len(want) == 2 * (12 + 19)
    sw = next(o for o in rows if o["output"] == "p_sw_t_b_lo" and o["context_key"].endswith("OP2"))
    assert any(f"curve:e_sw_vs_ic_tj:TYP@{STAGE}/leg[B]/S_lo" in r for r in sw["stale_reasons"]), sw["stale_reasons"]
    # run level (the freeze itself is refused by P1: a locked part's content changed): the release check lists P7
    s.call("POST", f"/revisions/{rev}:submit", 200)
    p7 = next(p for p in s.call("GET", f"/revisions/{rev}/release-check", 200)["preconditions"]
              if p["precondition"] == "P7")
    assert not p7["passed"]
    named = [x for x in p7["findings"] if "curve:e_sw_vs_ic_tj:TYP@" in x]
    assert {x.split("@", 1)[1].split(" ")[0] for x in named} == set(SWITCHES), p7["findings"]
    assert any("(curve) changed" in x for x in named) and any("(source) changed" in x for x in named)


# ================================================================== acceptance 11: older designs are not disturbed
def test_a_design_on_the_older_topology_is_unchanged_and_its_run_carries_no_curve_record(stack):
    s = stack
    rev = design(s, inv="inv.vsi2l/3w@1.5.0")                                # topo.inverters@2.6.0 (S3-COMP)
    analyses = {a["analysis"]: a for a in s.call("GET", f"/revisions/{rev}/analyses", 200, params={"limit": 200})["items"]
                if a["stage_path"] == STAGE}
    assert analyses["DEVICE_CURRENT_WAVEFORMS"]["candidates"] == [{"method": "wave.2l_carrier_based", "version": "^2.0"}]
    assert "SWITCHING_LOSS" not in analyses
    put(s, rev, *[x for x in loss_values() if x["definition"] in ("port.ac_3ph.p", "port.ac_3ph.v_ll_rms",
                                                                   "port.ac_3ph.pf")])
    planned(s, rev, k("AC_LINE_CURRENT"))
    out = run(s, rev)
    doc = s.call("GET", f"/runs/{out['id']}/evidence", 200)["document"]
    assert "component_curves" not in doc["plan"] and "curves" not in doc["inputs"]
    assert "curve_interpolator" not in out["runtime_manifest"]
    new = {a["analysis"]: a for a in s.call("GET", f"/revisions/{loss_design(s)}/analyses", 200,
                                            params={"limit": 200})["items"] if a["stage_path"] == STAGE}
    assert new["DEVICE_CURRENT_WAVEFORMS"]["resolution"]["method"] == "wave.2l_carrier_based@1.0.0"
