"""S4-NPCW-FIX through HTTP against PostgreSQL (PR-S4ST-001, owner Q-1 a; pre-build answers A a, B a of 2026-12-15):
the NPC switching and recovery losses at the upper DC voltage. ``inv.npc3l/diode_clamped`` 1.3.0 (topo.inverters
2.20.0) binds ``loss.switching_npc3l`` 2.0.0 (methods.npc 1.3.0): the commutation voltage from ``port.dc_bus.v_dc_hi``,
the modulation index and the device currents from ``port.dc_bus.v_dc_lo`` as before.

Known bug types (brief §4): KB-1 the commutation voltage read from V_dc,lo; KB-2 the modulation index or currents read
from V_dc,hi; KB-3 the totals and junction temperatures not following the new switching method. Owner answer A: a design
on revision 1.2.0 keeps reading V_dc,lo. Probe P3 (acceptance 2) and P8/P4 (freeze and replay) are tests here too.

FIXTURE data only: the FIXTURE 1200 V IGBT module of S3-COMP on the switches and the S4-NPCW test-local clamp diode.
The expected losses of KB-1 are worked out by hand in the test from the FIXTURE curve values and the closed form
P = f_sw·((V_dc,hi/2)/V_ref)^k·s(T_j)·Î·(1 + pf)/(2π) (T1 switches while u > 0 and i > 0; Dc1 recovers then too),
never copied from a platform run.
"""

from __future__ import annotations

import math
import uuid

import pytest

from .api_support import PACKAGES, Stack, problem
from .test_s2meth_api import plan, resolve
from .test_s2rel_api import freeze, tamper
from .test_s2runb_api import param, results, run, v
from .test_s3comp_api import DIODE, IGBT, assign
from .test_s3plan_api import assumed
from .test_s4np_api import CLAMPS, DC, NP_KEY, OP1, ST, SWITCHES
from .test_s4np_api import npc as npc_base
from .test_s4npcw_api import ANALYSES, DEVICES, TJ_MAX_CLAMP, TJ_RULES, clamp_diode, thermal_values

pytestmark = pytest.mark.db
NPC13 = "inv.npc3l/diode_clamped@1.3.0"
NPC12 = "inv.npc3l/diode_clamped@1.2.0"
NEW_METHOD = "loss.switching_npc3l@2.0.0"
OLD_METHOD = "loss.switching_npc3l@1.0.0"
P, V_LL, PF, F_SW = 100000.0, 415.0, 0.9, 10000.0           # the S4-NP reference operating point, f_sw 10 kHz
LOSS_ONLY = ("DEVICE_CURRENT_WAVEFORMS", "CONDUCTION_LOSS", "SWITCHING_LOSS")
MARGIN = 10.0                                                 # t_j_margin of thermal_values()


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def _need_1_3_0():
    if "topo.inverters@2.20.0" not in PACKAGES:
        pytest.skip("topo.inverters 2.20.0 (inv.npc3l/diode_clamped 1.3.0) is built in the S4-NPCW-FIX packages commit")


def k(analysis):
    return f"{ST}::{analysis}"


def entered_tj(t_j=125.0):
    """T_j of every device entered as ASSUMED (no JUNCTION_TEMPERATURE planned): the curves are then read at a grid
    temperature and the closed form holds exactly."""
    out = []
    for p in SWITCHES:
        out += [assumed(p, "pos.switch.t_j", OP1, v(t_j, "degC")), assumed(p, "pos.switch.t_j_diode", OP1, v(t_j, "degC"))]
    return out + [assumed(p, "pos.clamp.t_j", OP1, v(t_j, "degC")) for p in CLAMPS]


def design(s, *, ref=NPC13, analyses=ANALYSES, v_hi=800.0, v_lo=700.0, tj=None):
    """The S4-NP reference design on ``ref`` with ``analyses`` planned and resolved, the 1200 V IGBT on the switches,
    the S4-NPCW clamp diode on the clamps, V_dc,lo / V_dc,hi entered, the T_j rules when the thermal chain is planned."""
    rev, ids = npc_base(s, parts=False, npc_ref=ref, v_lo=v_lo)
    vals = thermal_values() + [param(DC, "port.dc_bus.v_dc_hi", OP1, v(v_hi))]
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": vals + (entered_tj(tj) if tj else [])})
    plan(s, rev, NP_KEY, *(k(a) for a in analyses))
    for a in analyses:
        r = resolve(s, rev, k(a))
        assert r.status_code == 200, (a, r.text)
    diode = clamp_diode(s)
    for p in SWITCHES:
        assign(s, rev, p, ids[IGBT])
    for p in CLAMPS:
        assign(s, rev, p, diode)
    if "JUNCTION_TEMPERATURE" in analyses:
        for r in TJ_RULES:
            s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": ST, "constraint_key": r})
    return rev


def at(s, rev, *, v_hi=None, v_lo=None):
    """Enter V_dc,hi and / or V_dc,lo on the same design (one stack loads the FIXTURE parts once) and run it."""
    vals = [param(DC, f"port.dc_bus.{d}", OP1, v(x)) for d, x in (("v_dc_hi", v_hi), ("v_dc_lo", v_lo)) if x is not None]
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": vals})
    return run(s, rev)


def outs(s, run_id):
    return {(o["binding_key"].split("::")[1], o["output"]): o for o in results(s, run_id)["method_outputs"]
            if o["context_key"].endswith("OP1")}


def methods_used(o, analysis):
    return {x["method"] for (a, _), x in o.items() if a == analysis}


def tj_rows(s, run_id):
    return [r for r in results(s, run_id)["results"] if r["constraint_key"] in TJ_RULES]


# ------------------------------------------------------------------ the hand-worked closed form (FIXTURE curves)
def _device(mpn):
    (d,) = [d for d in DEVICES if d["mpn"] == mpn]
    return d


def _slope_and_vref(mpn, curve_key, t_j):
    """E(I, T_j) of the FIXTURE curve is linear in I at each tabulated T_j: slope [J/A] at the grid temperature and
    the curve's recorded reference voltage."""
    (c,) = [c["curve"] for c in _device(mpn)["curves"] if c["key"] == curve_key]
    i_axis, t_axis = c["axes"][0]["values"], c["axes"][1]["values"]
    col = t_axis.index(t_j)
    slopes = {round(c["value"]["values"][n][col] / i, 15) for n, i in enumerate(i_axis) if i}
    assert len(slopes) == 1                                        # linear in I: the closed form is exact
    (cond,) = c["conditions"].values()
    return slopes.pop(), cond["value"]


def _k(mpn, fact):
    (f,) = [f for f in _device(mpn)["facts"] if f["key"] == fact]
    return f["value"]


def hand_p(v_hi, *, mpn, curve, fact, t_j=125.0):
    """f_sw·((V_dc,hi/2)/V_ref)^k·s·(1/2π)∫ Î cos(θ − φ) dθ over u > 0, i > 0 = f_sw·(…)^k·s·Î·(1 + pf)/(2π)."""
    slope, v_ref = _slope_and_vref(mpn, curve, t_j)
    i_pk = math.sqrt(2) * P / (math.sqrt(3) * V_LL * PF)
    return F_SW * (0.5 * v_hi / v_ref) ** _k(mpn, fact) * slope * i_pk * (1 + PF) / (2 * math.pi)


REL = 1.5e-3      # the kernel sums N = 720 samples; against the integral the sum differs by 1.0e-3 here (by hand)


# ================================================================== KB-1: the commutation voltage is V_dc,hi
def test_kb1_switching_and_recovery_loss_at_700_800_v_equal_the_hand_worked_values(stack):
    _need_1_3_0()
    s = stack
    o = outs(s, run(s, design(s, analyses=LOSS_ONLY, tj=125.0))["id"])
    assert methods_used(o, "SWITCHING_LOSS") == {NEW_METHOD}
    p_t1 = hand_p(800.0, mpn=IGBT, curve="e_sw_vs_ic_tj", fact="k_v_esw")
    p_dc1 = hand_p(800.0, mpn=DIODE, curve="e_rr_vs_if_tj", fact="k_v_err")
    for ph in "abc":
        assert o[("SWITCHING_LOSS", f"p_sw_t_{ph}_s1")]["status"] == "OK"
        assert o[("SWITCHING_LOSS", f"p_sw_t_{ph}_s1")]["value"] == pytest.approx(p_t1, rel=REL)
        assert o[("SWITCHING_LOSS", f"p_rr_{ph}_dc1")]["value"] == pytest.approx(p_dc1, rel=REL)
    # and not the value at V_dc,lo (the commutation at 350 V would be 7/8 of it)
    assert o[("SWITCHING_LOSS", "p_sw_t_a_s1")]["value"] != pytest.approx(hand_p(700.0, mpn=IGBT,
                                                                                 curve="e_sw_vs_ic_tj",
                                                                                 fact="k_v_esw"), rel=REL)


def test_kb1_kb2_against_700_700_v_only_the_switching_losses_change(stack):
    """The same design at V_dc,hi = V_dc,lo = 700 V: switching and recovery losses fall by 7/8 (k = 1), every device
    current, conduction loss and the NP ripple (m from V_dc,lo) stay exactly as they are."""
    _need_1_3_0()
    s = stack
    analyses = LOSS_ONLY + ("DC_LINK_RIPPLE_CURRENT",)
    rev = design(s, analyses=analyses, tj=125.0)
    hi = outs(s, run(s, rev)["id"])
    eq = outs(s, at(s, rev, v_hi=700.0)["id"])
    assert eq[("SWITCHING_LOSS", "p_sw_t_a_s1")]["value"] == pytest.approx(
        hand_p(700.0, mpn=IGBT, curve="e_sw_vs_ic_tj", fact="k_v_esw"), rel=REL)
    sw = [n for (a, n) in hi if a == "SWITCHING_LOSS"]
    assert len(sw) == 30
    for n in sw:
        a, b = hi[("SWITCHING_LOSS", n)]["value"], eq[("SWITCHING_LOSS", n)]["value"]
        assert a == pytest.approx(b * 8 / 7, rel=1e-9), n                 # every device that commutates, by 8/7
    same = [key for key in hi if key[0] in ("DEVICE_CURRENT_WAVEFORMS", "CONDUCTION_LOSS", "DC_LINK_RIPPLE_CURRENT",
                                            "NP_BALANCE")]
    assert len(same) == 60 + 30 + 3 + 1                                 # currents, conduction, ripple, NP
    for key in same:
        assert hi[key]["status"] == eq[key]["status"] == "OK", key
        assert hi[key]["value"] == pytest.approx(eq[key]["value"], rel=1e-12), key


def test_kb2_raising_the_lower_voltage_changes_the_currents_but_not_the_switching_loss(stack):
    """V_dc,lo 700 → 750 V at V_dc,hi 800 V: m (and so the device currents and conduction losses) moves; the phase
    current and the commutated voltage do not, so the switching loss of T1 stays (with T_j entered)."""
    _need_1_3_0()
    s = stack
    rev = design(s, analyses=LOSS_ONLY, tj=125.0)
    a = outs(s, run(s, rev)["id"])
    b = outs(s, at(s, rev, v_lo=750.0)["id"])
    assert b[("CONDUCTION_LOSS", "p_cond_t_a_s1")]["value"] != pytest.approx(a[("CONDUCTION_LOSS",
                                                                                "p_cond_t_a_s1")]["value"], rel=1e-6)
    assert b[("DEVICE_CURRENT_WAVEFORMS", "i_avg_t_a_s1")]["value"] < a[("DEVICE_CURRENT_WAVEFORMS",
                                                                          "i_avg_t_a_s1")]["value"]   # m falls
    assert b[("SWITCHING_LOSS", "p_sw_t_a_s1")]["value"] == pytest.approx(a[("SWITCHING_LOSS",
                                                                              "p_sw_t_a_s1")]["value"], rel=1e-9)


def test_kb2_overmodulation_at_the_lower_voltage_withholds_the_switching_loss_too(stack):
    """V_dc,lo 600 V gives m = 2√2·415/(√3·600) = 1.130 > 1 (outside the linear model), V_dc,hi 800 V would give
    0.847. The switching method takes m from V_dc,lo like the currents, so it is OUT_OF_MODEL_RANGE without values;
    a switching method that took m from V_dc,hi would return values (planted-bug check, plant 2a)."""
    _need_1_3_0()
    s = stack
    assert 2 * math.sqrt(2) * V_LL / (math.sqrt(3) * 600.0) > 1 > 2 * math.sqrt(2) * V_LL / (math.sqrt(3) * 800.0)
    rev = design(s, analyses=LOSS_ONLY, tj=125.0)
    o = outs(s, at(s, rev, v_lo=600.0)["id"])
    for a in LOSS_ONLY:
        rows = [x for (an, _), x in o.items() if an == a]
        assert rows and {x["status"] for x in rows} == {"OUT_OF_MODEL_RANGE"}, a
        assert {x["value"] for x in rows} == {None}, a


# ================================================================== KB-3: totals, T_j and the HARD rules follow
def test_kb3_totals_junction_temperatures_and_tj_rules_move_with_the_upper_voltage(stack):
    _need_1_3_0()
    s = stack
    rev, runs = design(s), {}
    for v_hi in (800.0, 700.0):
        out = at(s, rev, v_hi=v_hi)
        runs[v_hi] = (out, outs(s, out["id"]), tj_rows(s, out["id"]))
    (out8, o8, r8), (_, o7, r7) = runs[800.0], runs[700.0]
    assert methods_used(o8, "SWITCHING_LOSS") == {NEW_METHOD}
    (g,) = s.call("GET", f"/runs/{out8['id']}/evidence", 200)["document"]["outputs"]["solver_groups"]
    assert g["group"] == "SG-ET" and {c["status"] for c in g["contexts"]} == {"CONVERGED"}
    for ph in "abc":
        p = f"{ph}_s1"
        # the totals read the new method's outputs of the same run
        assert o8[("DEVICE_LOSS_TOTALS", f"p_t_{p}")]["value"] == pytest.approx(
            o8[("CONDUCTION_LOSS", f"p_cond_t_{p}")]["value"] + o8[("SWITCHING_LOSS", f"p_sw_t_{p}")]["value"],
            rel=1e-9)
        assert o8[("DEVICE_LOSS_TOTALS", f"p_d_{ph}_dc1")]["value"] == pytest.approx(
            o8[("CONDUCTION_LOSS", f"p_cond_{ph}_dc1")]["value"] + o8[("SWITCHING_LOSS", f"p_rr_{ph}_dc1")]["value"],
            rel=1e-9)
        assert o8[("JUNCTION_TEMPERATURE", f"t_j_{p}")]["value"] > o7[("JUNCTION_TEMPERATURE", f"t_j_{p}")]["value"]
    assert o8[("DEVICE_LOSS_TOTALS", "p_semis")]["value"] > o7[("DEVICE_LOSS_TOTALS", "p_semis")]["value"]
    assert o8[("JUNCTION_TEMPERATURE", "t_h")]["value"] == pytest.approx(
        40.0 + 0.01 * o8[("DEVICE_LOSS_TOTALS", "p_semis")]["value"], rel=1e-6)
    # the three HARD T_j rules read the junction temperatures of this run: margin = T_j,max − margin − T_j
    assert len(r8) == len(r7) == 30 and {r["result"] for r in r8} == {"PASS"}
    m8 = {(r["constraint_key"], r["stage_path"]): r["margin"] for r in r8}
    m7 = {(r["constraint_key"], r["stage_path"]): r["margin"] for r in r7}
    for (key, path), margin in m8.items():
        if key == "npc.tj_limit_clamp":
            leg, slot = path.split("leg[")[1].split("]/")
            t_j = o8[("JUNCTION_TEMPERATURE", f"t_j_{leg.lower()}_{slot.lower()}")]["value"]
            assert margin == pytest.approx(TJ_MAX_CLAMP - MARGIN - t_j)
    assert sum(m8.values()) < sum(m7.values())
    s1a = f"{ST}/leg[A]/S1"
    assert m8[("thermal.tj_limit_t", s1a)] < m7[("thermal.tj_limit_t", s1a)]


# ================================================================== owner answer A: revision 1.2.0 unchanged
def test_owner_answer_a_a_design_on_revision_1_2_0_keeps_reading_the_lower_voltage(stack):
    """A design on 1.2.0, resolved after methods.npc 1.3.0 is published, resolves loss.switching_npc3l 1.0.0 and
    gives the same switching losses at 700/800 V as at 700/700 V (as on main)."""
    _need_1_3_0()
    s = stack
    rev = design(s, ref=NPC12, analyses=LOSS_ONLY, tj=125.0)
    a = outs(s, run(s, rev)["id"])
    b = outs(s, at(s, rev, v_hi=700.0)["id"])
    assert methods_used(a, "SWITCHING_LOSS") == methods_used(b, "SWITCHING_LOSS") == {OLD_METHOD}
    for key in a:
        assert a[key]["value"] == pytest.approx(b[key]["value"], rel=1e-12), key
    assert a[("SWITCHING_LOSS", "p_sw_t_a_s1")]["value"] == pytest.approx(
        hand_p(700.0, mpn=IGBT, curve="e_sw_vs_ic_tj", fact="k_v_esw"), rel=REL)


# ================================================================== acceptance 2: probe P3 as a test
def _stale(s, run_id):
    return {(o["binding_key"].split("::")[1], o["output"]) for o in results(s, run_id)["method_outputs"]
            if o["calc_stale"] and o["context_key"].endswith("OP1")}


def _stale_rules(s, run_id):
    return {r["constraint_key"] for r in results(s, run_id)["results"] if r["calc_stale"]}


def test_p3_raising_the_upper_voltage_stales_switching_totals_and_thermal_and_the_new_run_moves(stack):
    _need_1_3_0()
    s = stack
    rev = design(s)
    first = run(s, rev)
    o1 = outs(s, first["id"])
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [param(DC, "port.dc_bus.v_dc_hi", OP1,
                                                                              v(900.0))]})
    st = _stale(s, first["id"])
    analyses = {a for a, _ in st}
    assert {"SWITCHING_LOSS", "DEVICE_LOSS_TOTALS", "JUNCTION_TEMPERATURE"} <= analyses
    assert not analyses & {"DEVICE_CURRENT_WAVEFORMS", "NP_BALANCE", "DC_LINK_RIPPLE_CURRENT"}
    assert ("SWITCHING_LOSS", "p_sw_t_a_s1") in st and ("JUNCTION_TEMPERATURE", "t_j_a_s1") in st
    assert set(TJ_RULES) <= _stale_rules(s, first["id"])
    o2 = outs(s, run(s, rev)["id"])
    assert o2[("SWITCHING_LOSS", "p_sw_t_a_s1")]["value"] > o1[("SWITCHING_LOSS", "p_sw_t_a_s1")]["value"]
    tj = lambda o: max(x["value"] for (a, n), x in o.items() if a == "JUNCTION_TEMPERATURE" and n.startswith("t_j"))
    assert tj(o2) > tj(o1)
    for key in o1:
        if key[0] in ("DEVICE_CURRENT_WAVEFORMS", "NP_BALANCE"):
            assert o2[key]["value"] == pytest.approx(o1[key]["value"], rel=1e-12), key


def test_p3_raising_the_lower_voltage_changes_the_modulation_and_conduction_as_before(stack):
    _need_1_3_0()
    s = stack
    rev = design(s)
    first = run(s, rev)
    o1 = outs(s, first["id"])
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [param(DC, "port.dc_bus.v_dc_lo", OP1,
                                                                              v(750.0))]})
    analyses = {a for a, _ in _stale(s, first["id"])}
    assert {"DEVICE_CURRENT_WAVEFORMS", "CONDUCTION_LOSS", "NP_BALANCE"} <= analyses
    o2 = outs(s, run(s, rev)["id"])
    assert o2[("CONDUCTION_LOSS", "p_cond_t_a_s1")]["value"] != pytest.approx(o1[("CONDUCTION_LOSS",
                                                                                  "p_cond_t_a_s1")]["value"], rel=1e-6)
    (np1,), (np2,) = ([x["value"] for (a, _), x in o.items() if a == "NP_BALANCE"] for o in (o1, o2))
    assert np2 != pytest.approx(np1, rel=1e-6)


# ================================================================== P8 / P4: freeze and replay on both revisions
def _freeze_and_replay(s, rev):
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED", rp
    return out, s.call("GET", f"/revisions/{rev}/lockfile", 200)


def test_p8_a_1_3_0_design_freezes_pins_the_new_method_replays_and_a_tampered_loss_is_an_integrity_failure(stack,
                                                                                                           database):
    _need_1_3_0()
    s = stack
    out, lf = _freeze_and_replay(s, design(s))
    pinned = {(x["package_id"], x["version"]) for x in lf["A"]}
    assert {("topo.inverters", "2.20.0"), ("methods.npc", "1.3.0"), ("methods.npc", "1.1.0")} <= pinned, pinned
    sw = [c for c in lf["C"] if c["binding_key"] == k("SWITCHING_LOSS")]
    assert [(c["method"], c["method_package"]) for c in sw] == [
        (NEW_METHOD, {"package_id": "methods.npc", "semver": "1.3.0"})], sw
    tamper(database, ("UPDATE wp5.run_output SET value = value + 1 WHERE run_id = %s AND output = 'p_sw_t_a_s1'",
                      (out["id"],)), table="wp5.run_output")
    body = problem(s.client.post(f"/api/v1/revisions/{out['revision_id']}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert any("method_outputs" in m for m in body["details"]["mismatches"]), body["details"]["mismatches"]


def test_replay_of_a_1_2_0_design_is_reproduced_with_the_old_method(stack):
    _need_1_3_0()
    s = stack
    _, lf = _freeze_and_replay(s, design(s, ref=NPC12))
    sw = [c for c in lf["C"] if c["binding_key"] == k("SWITCHING_LOSS")]
    assert [(c["method"], c["method_package"]) for c in sw] == [
        (OLD_METHOD, {"package_id": "methods.npc", "semver": "1.1.0"})], sw
    assert ("methods.npc", "1.3.0") not in {(x["package_id"], x["version"]) for x in lf["A"]}
