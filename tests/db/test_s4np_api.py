"""S4-NP through HTTP against PostgreSQL: the NPC rules TC-04 (switches and clamps), TC-05 and TC-08 and the methods
dc.min_voltage_3l, stress.blocking_npc and np.balance_3l (inv.npc3l/diode_clamped 1.1.0, topo.inverters 2.16.0,
methods.npc 1.0.0, params.core 1.8.0); DR-078, PROPOSED; owner answers 1a–5a of 2026-12-14.

FIXTURE data only. Every expected number is worked out by hand here or comes from the independent worksheet
``worksheets/np_balance_3l_check.py`` (numeric integration, not the kernel's closed form).
"""

from __future__ import annotations

import math
import sys
import uuid
from pathlib import Path

import pytest

from .api_support import Stack
from .test_s2meth_api import plan, resolve
from .test_s2runb_api import declare_thermal_nc, param, results, run, v
from .test_s3comp_api import DIODE, IGBT, LOW, assign, load_api
from .test_s4topo_api import CFG, DCL, INV, SPLIT, THERMAL, bind, root, stage

pytestmark = pytest.mark.db
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worksheets"))
import np_balance_3l_check as ws  # independent worksheet (numeric integration)

NPC = "inv.npc3l/diode_clamped@1.1.0"
PHASES = ("A", "B", "C")
SWITCHES = [f"{INV}/leg[{p}]/{s}" for p in PHASES for s in ("S1", "S2", "S3", "S4")]
CLAMPS = [f"{INV}/leg[{p}]/{d}" for p in PHASES for d in ("Dc1", "Dc2")]
ENV = "ENV-NP"
OP1 = f"{ENV}/OP1"
DC, AC, ST = f"{INV}:DC_IN", f"{INV}:AC_OUT", INV
REQ_AC = {"key": "REQ-AC-01", "statement": "FIXTURE: deliver 400 V line-to-line RMS", "verification_method": "ANALYSIS",
          "source": "FIXTURE spec", "relation": "MIN", "value": 400, "unit": "V"}
REQ_NP = {"key": "REQ-NP-01", "statement": "FIXTURE: neutral point within 40 V of mid-bus",
          "verification_method": "ANALYSIS", "source": "FIXTURE spec", "relation": "MAX", "value": 40, "unit": "V"}
TC05 = {"requirement": "REQ-AC-01", "kind": "DIRECT", "stage_path": INV, "constraint_key": "TC-05",
        "input_definition": "port.ac_3ph.v_ll_rms_required", "input_bind": "self:AC_OUT"}
TC08 = {"requirement": "REQ-NP-01", "kind": "DIRECT", "stage_path": INV, "constraint_key": "TC-08",
        "input_definition": "port.dc_bus.dv_np_max", "input_bind": "self:DC_IN"}
NP_KEY = f"{INV}::NP_BALANCE"
# hand values: V_dc,hi 800 V, ΔV_np,max 40 V (entered for TC-04), V_os 50 V, k_v 0.8
V_HI, DV, V_OS, K_V = 800.0, 40.0, 50.0, 0.8
V_REQ = V_HI / 2 + DV + V_OS                                   # 470 V (decision 2a: the entered ΔV_np,max)


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def values(*, dv=DV, c_np=0.004, v_lo=700.0, mod="SPWM", carrier="PD"):
    out = [param(ST, "inv.npc3l.stage.modulation", "DESIGN_WIDE", {"form": "ENUM", "value": mod},
                 configurability="SELECTABLE"),
           param(ST, "inv.npc3l.stage.carrier_arrangement", "DESIGN_WIDE", {"form": "ENUM", "value": carrier},
                 configurability="SELECTABLE"),
           param(ST, "inv.npc3l.stage.headroom", "DESIGN_WIDE", v(0.05, "")),
           param(ST, "inv.npc3l.stage.k_v_block", "DESIGN_WIDE", v(K_V, ""), behaviour="CONSTRAINT"),
           param(ST, "inv.npc3l.stage.v_overshoot", "DESIGN_WIDE", v(V_OS), behaviour="CONSTRAINT"),
           param(DC, "port.dc_bus.v_dc_hi", OP1, v(V_HI)),
           param(DC, "port.dc_bus.v_dc_lo", OP1, v(v_lo)),
           param(DC, "port.dc_bus.c_np", "DESIGN_WIDE", v(c_np, "F")),
           param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(100000.0, "W")),
           param(AC, "port.ac_3ph.v_ll_rms", "DESIGN_WIDE", v(415.0)),
           param(AC, "port.ac_3ph.pf", OP1, v(0.9, "")),
           param(AC, "port.ac_3ph.f", "DESIGN_WIDE", v(50.0, "Hz"))]
    if dv is not None:
        out.append(param(DC, "port.dc_bus.dv_np_max", "DESIGN_WIDE", v(dv), behaviour="CONSTRAINT"))
    return out


def npc(s, *, parts=True, switch=LOW, allocate=True, npc_ref=NPC, **kw):
    """FIXTURE NPC reference design: sys → dcl/split → NPC 1.1.0, 12 case terminals NOT_CONNECTED, one operating point,
    TC-04 on the 12 switches, npc.tc04_clamp on the 6 clamps, NP_BALANCE planned and resolved, TC-05 and TC-08
    allocated; 650 V class switches and 1200 V clamp diodes."""
    ids = load_api(s, only=[IGBT, LOW, DIODE])
    rev = root(s)
    stage(s, rev, INV, npc_ref, CFG)
    stage(s, rev, DCL, SPLIT, {})
    assert bind(s, rev, f"{DCL}:DC_3W", DC).status_code == 201
    declare_thermal_nc(s, rev, THERMAL)
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("POST", f"/revisions/{rev}/envelopes", 201, json={"key": ENV, "variables": {}, "named_points": {"OP1": {}}})
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": values(**kw)})
    for k in ("TC-04", "npc.tc04_clamp"):
        s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": INV, "constraint_key": k})
    plan(s, rev, NP_KEY)
    r = resolve(s, rev, NP_KEY)
    assert r.status_code == 200, r.text
    if allocate:
        for req, alloc in ((REQ_AC, TC05), (REQ_NP, TC08)):
            r = s.client.post(f"/api/v1/revisions/{rev}/requirements", json=req)
            assert r.status_code == 201, r.text
            r = s.client.post(f"/api/v1/revisions/{rev}/allocations", json=alloc)
            assert r.status_code == 201, r.text
    if parts:
        for p in SWITCHES:
            assign(s, rev, p, ids[switch])
        for p in CLAMPS:
            assign(s, rev, p, ids[DIODE])
    return rev, ids


def by(res, k):
    return {r["stage_path"] if r.get("object_path") is None else r["object_path"]: r
            for r in res["results"] if r["constraint_key"] == k}


def rows(res, k):
    return [r for r in res["results"] if r["constraint_key"] == k]


def ripple(**over):
    p = {"p": 100000.0, "v_ll": 415.0, "pf": 0.9, "f1": 50.0, "v_dc": 700.0, "c_np": 0.004} | over
    return ws.ripple_pp(**p)


# ================================================================== AC-6: the NPC reference design is FEASIBLE
def test_the_npc_reference_design_is_feasible(stack):
    s = stack
    rev, _ = npc(s)
    out = run(s, rev)
    res = results(s, out["id"])
    assert out["assessment"] == "FEASIBLE", out["assessment_reasons"]
    (tc05,) = rows(res, "TC-05")
    k_spwm = math.sqrt(3) / (2 * math.sqrt(2))
    assert tc05["result"] == "PASS" and tc05["margin"] == pytest.approx(700 * k_spwm - 400 * 1.05)
    (tc08,) = rows(res, "TC-08")
    assert tc08["result"] == "PASS" and tc08["margin"] == pytest.approx(40 - ripple() / 2, rel=1e-5)
    (np_out,) = [o for o in res["method_outputs"] if o["binding_key"] == NP_KEY]
    assert np_out["status"] == "OK"


# ================================================================== KB-3: TC-04 uses V_dc/2 + ΔV_np,max
def test_tc04_uses_half_dc_plus_np_deviation(stack):
    """A 650 V class switch passes on an 800 V NPC bus (half the bus plus ΔV_np,max plus overshoot = 470 V) and fails
    the 2-level form (800 + 50 = 850 V); the 1200 V clamp diodes pass with the same right-hand side."""
    s = stack
    rev, _ = npc(s)
    res = results(s, run(s, rev)["id"])
    sw, cl = rows(res, "TC-04"), rows(res, "npc.tc04_clamp")
    assert len(sw) == 12 and {r["result"] for r in sw} == {"PASS"}
    assert [r["margin"] for r in sw] == [pytest.approx(650 * K_V - V_REQ)] * 12          # 50 V
    assert 650 * K_V < V_HI + V_OS                                                   # the 2L form would fail
    assert len(cl) == 6 and {r["result"] for r in cl} == {"PASS"}
    assert [r["margin"] for r in cl] == [pytest.approx(1200 * K_V - V_REQ)] * 6         # 490 V


def test_a_larger_np_deviation_fails_tc04_on_the_switches(stack):
    s = stack
    rev, _ = npc(s, dv=100.0, allocate=False)                      # 400 + 100 + 50 = 550 V > 520 V
    out = run(s, rev)
    sw = rows(results(s, out["id"]), "TC-04")
    assert {r["result"] for r in sw} == {"FAIL"} and sw[0]["margin"] == pytest.approx(520 - 550)
    assert out["assessment"] == "INFEASIBLE"


def test_an_np_requirement_sets_the_one_np_limit_for_tc04_and_tc08(stack):
    """S4NP-N-05: with REQ-NP-01 (40 V) allocated to TC-08, its value replaces the entered ΔV_np,max at DC_IN for
    every rule there, TC-04 included, and the run says so; one design has one NP limit."""
    s = stack
    rev, _ = npc(s, dv=100.0)
    out = run(s, rev)
    res = results(s, out["id"])
    assert [r["margin"] for r in rows(res, "TC-04")] == [pytest.approx(520 - V_REQ)] * 12
    assert rows(res, "TC-08")[0]["margin"] == pytest.approx(40 - ripple() / 2, rel=1e-5)
    assert any("requirement REQ-NP-01 replaces the entered value" in f for f in out["findings"])


# ================================================================== KB-4: 3L rules only on NPC positions
def test_3l_rules_bind_only_to_npc_positions(stack):
    s = stack
    rev, _ = npc(s, parts=False, allocate=False)
    inst = s.call("GET", f"/revisions/{rev}/rule-instances", 200)["items"]
    got = {(i["constraint_key"], i["object_path"]) for i in inst}
    assert got == {("TC-04", p) for p in SWITCHES} | {("npc.tc04_clamp", p) for p in CLAMPS}


# ================================================================== KB-1: missing NP limit → INCOMPLETE
def test_missing_np_limit_gives_incomplete(stack):
    """No ΔV_np,max entered and no NP requirement: TC-04 cannot be evaluated (UNKNOWN on every position) and TC-08 is
    not instantiated, so the design is INCOMPLETE, never FEASIBLE (no default, Q3 (a))."""
    s = stack
    rev, _ = npc(s, dv=None, allocate=False)
    out = run(s, rev)
    res = results(s, out["id"])
    assert {r["result"] for r in rows(res, "TC-04") + rows(res, "npc.tc04_clamp")} == {"UNKNOWN"}
    assert rows(res, "TC-08") == [] and out["assessment"] == "INCOMPLETE"


# ================================================================== KB-2: outside the model → not a pass
@pytest.mark.parametrize("over, status", [
    ({"v_lo": 600.0}, "OUT_OF_MODEL_RANGE"),          # m = 2√2·415/(√3·600) = 1.13 > 1
    ({"mod": "SVPWM"}, "MODEL_NOT_APPLICABLE"),       # the closed form is SPWM + PD only
    ({"carrier": "POD"}, "MODEL_NOT_APPLICABLE")])
def test_np_balance_outside_validity_is_not_a_pass(stack, over, status):
    s = stack
    rev, _ = npc(s, **over)
    out = run(s, rev)
    res = results(s, out["id"])
    (np_out,) = [o for o in res["method_outputs"] if o["binding_key"] == NP_KEY]
    assert np_out["status"] == status
    assert {r["result"] for r in rows(res, "TC-08")} != {"PASS"} and out["assessment"] != "FEASIBLE"


# ================================================================== KB-6: bank capacitance moves TC-08 only
def test_changing_bank_capacitance_moves_np_results_only(stack):
    s = stack
    rev, _ = npc(s)
    a = results(s, run(s, rev)["id"])
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [
        param(DC, "port.dc_bus.c_np", "DESIGN_WIDE", v(0.002, "F"))]})
    b = results(s, run(s, rev)["id"])
    (t8a,), (t8b,) = rows(a, "TC-08"), rows(b, "TC-08")
    assert t8b["margin"] == pytest.approx(40 - ripple(c_np=0.002) / 2, rel=1e-5) and t8b["result"] == "FAIL"
    assert t8a["margin"] != t8b["margin"]
    for k in ("TC-04", "npc.tc04_clamp", "TC-05"):
        assert [r["margin"] for r in rows(a, k)] == [r["margin"] for r in rows(b, k)]
