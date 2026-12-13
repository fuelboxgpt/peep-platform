"""S4-NPCW through HTTP against PostgreSQL: device currents, losses, junction temperatures and DC-link ripple of the
diode-clamped NPC (inv.npc3l/diode_clamped 1.2.0, topo.inverters 2.17.0, methods.npc 1.1.0, params.core 1.9.0);
DR-079, PROPOSED; owner answers Q1–Q7 (a) of 2026-12-14 01:49 IST.

FIXTURE data only: the FIXTURE 1200 V IGBT module of S3-COMP on the 12 switch positions and a test-local copy of the
FIXTURE 1200 V diode on the 6 clamp positions (the shipped diode has no R_th,ch and no T_j,max; this copy adds the
author-chosen values below). Expected relations are worked out by hand; the numbers come from the package vectors,
whose sources are the independent simulation ``worksheets/npc3l_losses_check.py``.
"""

from __future__ import annotations

import json
import uuid

import pytest

from .api_support import Stack
from .test_s2meth_api import plan, resolve
from .test_s2runb_api import param, results, run, v
from .test_s3comp_api import DIODE, IGBT, assign, new_part
from .test_s4np_api import AC, CLAMPS, NP_KEY, OP1, ROOT, ST, SWITCHES
from .test_s4np_api import npc as npc_11

pytestmark = pytest.mark.db
NPC = "inv.npc3l/diode_clamped@1.2.0"
ANALYSES = ("DEVICE_CURRENT_WAVEFORMS", "CONDUCTION_LOSS", "SWITCHING_LOSS", "DEVICE_LOSS_TOTALS",
            "JUNCTION_TEMPERATURE", "DC_LINK_RIPPLE_CURRENT")
TJ_RULES = ("thermal.tj_limit_t", "thermal.tj_limit_d", "npc.tj_limit_clamp")
DEVICES = json.loads((ROOT / "packages" / "components" / "fixture_devices.json").read_text())["devices"]
R_CH_CLAMP, TJ_MAX_CLAMP = 0.05, 175.0           # FIXTURE, author-chosen for the test-local clamp diode


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def clamp_diode(s, mpn="FIX-NPCW-CLAMP", *, complete=True):
    """FIXTURE: the shipped 1200 V diode's facts and curves, plus R_th,ch and T_j,max when ``complete``; locked."""
    (dev,) = [d for d in DEVICES if d["mpn"] == DIODE]
    _, r = new_part(s, mpn, ctype="DIODE", cls="POWER_SEMICONDUCTOR")
    facts = list(dev["facts"])
    if complete:
        note = {"page": 1, "note": "FIXTURE, author-chosen for S4-NPCW tests"}
        facts += [{"key": "r_th_ch", "designator": "TYP", "value": R_CH_CLAMP, "unit": "K/W", "source": note},
                  {"key": "t_j_max", "designator": "MAX", "value": TJ_MAX_CLAMP, "unit": "degC", "source": note}]
    for f in facts:
        s.call("POST", f"/component-revisions/{r['id']}/facts", 201, json={"conditions": {}, "unit": ""} | f)
    for c in dev.get("curves") or []:
        s.call("POST", f"/component-revisions/{r['id']}/curves", 201, json={"key": c["key"], "curve": c["curve"]})
    s.call("POST", f"/component-revisions/{r['id']}:lock", 200)
    return r["id"]


def thermal_values(*, f_sw=10.0, t_amb=40.0, r_th_ha=0.01, margin=10.0):
    return [param(ST, "inv.npc3l.stage.f_sw", "DESIGN_WIDE", v(f_sw, "kHz"), behaviour="DESIGN_VARIABLE"),
            param(ST, "inv.npc3l.stage.t_amb", OP1, v(t_amb, "degC")),
            param(ST, "inv.npc3l.stage.r_th_ha", "DESIGN_WIDE", v(r_th_ha, "K/W"), behaviour="DESIGN_VARIABLE"),
            param(ST, "inv.npc3l.stage.t_j_margin", "DESIGN_WIDE", v(margin, "K"), behaviour="CONSTRAINT")]


def k(analysis):
    return f"{ST}::{analysis}"


def npcw(s, *, complete=True, analyses=ANALYSES, therm=None, **kw):
    """The S4-NP reference design on revision 1.2.0 with the six F.12 3L analyses planned, the 1200 V IGBT on the
    switches, the clamp diode on the clamps and the T_j rules instantiated."""
    rev, ids = npc_11(s, parts=False, npc_ref=NPC, **kw)
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": therm or thermal_values()})
    plan(s, rev, NP_KEY, *(k(a) for a in analyses))
    for a in analyses:
        r = resolve(s, rev, k(a))
        assert r.status_code == 200, (a, r.text)
    igbt = ids[IGBT]
    diode = clamp_diode(s, complete=complete)
    for p in SWITCHES:
        assign(s, rev, p, igbt)
    for p in CLAMPS:
        assign(s, rev, p, diode)
    for r in TJ_RULES:
        s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": ST, "constraint_key": r})
    return rev


def outs(s, run_id):
    return {(o["binding_key"].split("::")[1], o["output"]): o for o in results(s, run_id)["method_outputs"]
            if o["context_key"].endswith("OP1")}


def rows(res, key):
    return [r for r in res["results"] if r["constraint_key"] == key]


# ================================================================== the chain runs, SG-ET converges, 18 T_j checked
def test_the_npc_loss_and_thermal_chain_runs_and_checks_t_j_on_all_18_positions(stack):
    s = stack
    out = run(s, npcw(s))
    res = results(s, out["id"])
    o = outs(s, out["id"])
    bad = [(a, n, x["status"]) for (a, n), x in o.items() if x["status"] != "OK"]
    assert bad == []
    (g,) = s.call("GET", f"/runs/{out['id']}/evidence", 200)["document"]["outputs"]["solver_groups"]
    assert g["group"] == "SG-ET" and len(g["unknowns"]) == 30
    assert {c["status"] for c in g["contexts"]} == {"CONVERGED"}
    tj = {key: rows(res, key) for key in TJ_RULES}
    assert len(tj["thermal.tj_limit_t"]) == len(tj["thermal.tj_limit_d"]) == 12 and len(tj["npc.tj_limit_clamp"]) == 6
    assert {r["result"] for key in TJ_RULES for r in tj[key]} == {"PASS"}
    # the clamp's margin is T_j,max − margin − T_j of that clamp diode
    for r in tj["npc.tj_limit_clamp"]:
        leg, slot = r["stage_path"].split("leg[")[1].split("]/")
        t_j = o[("JUNCTION_TEMPERATURE", f"t_j_{leg.lower()}_{slot.lower()}")]["value"]
        assert r["margin"] == pytest.approx(TJ_MAX_CLAMP - 10.0 - t_j)
    # TC-06 selects legs by type, which the rule-instance service cannot instantiate yet (OI-168): like the 2-level
    # TC-06 it is named on the run as a HARD rule that was not evaluated (S2-ST D-2), and the verdict stands
    assert rows(res, "TC-06") == []
    assert "TC-06 at sys/inverter[1]" in out["assessment_coverage"]["unevaluated_hard_rules"]
    assert out["assessment"] == "FEASIBLE", out["assessment_reasons"]
    # T_h = T_amb + R_th,ha · P_semis
    assert o[("JUNCTION_TEMPERATURE", "t_h")]["value"] == pytest.approx(
        40.0 + 0.01 * o[("DEVICE_LOSS_TOTALS", "p_semis")]["value"], rel=1e-6)


def test_outer_switches_lose_more_in_conduction_than_inner_ones_at_pf_near_1(stack):
    s = stack
    rev = npcw(s)
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [
        param(AC, "port.ac_3ph.pf", OP1, v(0.99, ""))]})
    o = outs(s, run(s, rev)["id"])
    for ph in "abc":
        assert o[("CONDUCTION_LOSS", f"p_cond_t_{ph}_s1")]["value"] < o[("CONDUCTION_LOSS", f"p_cond_t_{ph}_s2")]["value"]
        assert o[("CONDUCTION_LOSS", f"p_cond_d_{ph}_s1")]["value"] < 0.05 * o[("CONDUCTION_LOSS",
                                                                                  f"p_cond_t_{ph}_s1")]["value"]


def test_the_ripple_current_goes_to_the_dc_port_and_the_np_result_is_unchanged(stack):
    s = stack
    out = run(s, npcw(s))
    o = outs(s, out["id"])
    top, bot = (o[("DC_LINK_RIPPLE_CURRENT", n)]["value"] for n in ("i_c_top_rms", "i_c_bot_rms"))
    assert o[("DC_LINK_RIPPLE_CURRENT", "i_c_rms")]["value"] == pytest.approx(max(top, bot))
    assert top == pytest.approx(bot, rel=1e-6)                         # balanced three-phase PD SPWM: symmetric
    (np_out,) = [x for x in results(s, out["id"])["method_outputs"] if x["binding_key"] == NP_KEY]
    assert np_out["status"] == "OK"


# ================================================================== KB-1: a missing clamp fact → INCOMPLETE
def test_a_clamp_diode_without_r_th_ch_leaves_its_t_j_unknown_and_the_design_incomplete(stack):
    s = stack
    out = run(s, npcw(s, complete=False))
    res = results(s, out["id"])
    assert {r["result"] for r in rows(res, "npc.tj_limit_clamp")} <= {"UNKNOWN", "ERROR"}
    assert out["assessment"] in ("INCOMPLETE", "ERROR") and out["assessment"] != "FEASIBLE"


# ================================================================== KB-2: outside the model → never a pass
def test_svpwm_is_not_applicable_to_the_npc_loss_methods_and_never_feasible(stack):
    s = stack
    out = run(s, npcw(s, mod="SVPWM"))
    o = outs(s, out["id"])
    assert o[("DEVICE_CURRENT_WAVEFORMS", "i_avg_t_a_s1")]["status"] == "MODEL_NOT_APPLICABLE"
    assert out["assessment"] != "FEASIBLE"


# ================================================================== AC-5: the 2-level topology is untouched
def test_the_npc_1_1_0_design_still_runs_as_before(stack):
    """A design on revision 1.1.0 (S4-NP) has none of the new analyses or rules and stays FEASIBLE."""
    s = stack
    rev, _ = npc_11(s)
    out = run(s, rev)
    keys = {r["constraint_key"] for r in results(s, out["id"])["results"]}
    assert not keys & {*TJ_RULES, "TC-06"}
    assert out["assessment"] == "FEASIBLE"

