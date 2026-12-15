"""S4-BAT (DR-082, PROPOSED): the FIXTURE battery string bat/string 1.0.0 as a design stage (owner answers Q1–Q8 (a) of
2026-12-14 17:01 IST). The G-05 methods through an API run on the stage, and the HARD rule bat.autonomy_vs_backup
(E.13: autonomy ≥ backup duration) fed by a MIN requirement on bat.string.t_backup.
"""

from __future__ import annotations

import uuid

import pytest

from .api_support import Stack
from .test_s2meth_api import plan, resolve
from .test_s2runb_api import param, results, run, v
from .test_s4topo_api import root, stage

pytestmark = pytest.mark.db
BAT = "sys/battery[1]"
TOPO = "bat/string@1.0.0"
ENV = "ENV-BAT"
AUT, ENERGY, ECM = (f"{BAT}::BATTERY_AUTONOMY", f"{BAT}::BATTERY_ENERGY", f"{BAT}::BATTERY_DISCHARGE_ECM")
E_131 = 100e3 * 3600 / (0.95 * 0.80)                                  # TV-G05-001: 131.5789 kWh in J


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def values(*, e_nom=E_131, p_load=100e3, k_rate=1.0, point="OP1", ecm=False):
    op = f"{ENV}/{point}"
    dw = "DESIGN_WIDE"
    vals = [param(BAT, "bat.string.e_nom_installed", dw, v(e_nom, "J")),
            param(BAT, "bat.string.p_load_ac", op, v(p_load, "W")),
            param(BAT, "bat.string.t_backup", dw, v(3600.0, "s")),
            param(BAT, "bat.string.eta_to_ac", dw, v(0.95, "")),
            param(BAT, "bat.string.dod", dw, v(0.80, "")),
            param(BAT, "bat.string.k_rate", dw, v(k_rate, "")),
            param(BAT, "bat.string.k_temp", dw, v(1.0, "")),
            param(BAT, "bat.string.k_age", dw, v(1.0, ""))]
    if ecm:
        vals += [param(BAT, "bat.string.p_bat", op, v(104.2e3, "W")),
                 param(BAT, "bat.string.capacity", dw, v(200 * 3600.0, "C")),
                 param(BAT, "bat.string.r_int", dw, v(0.08, "ohm")),
                 param(BAT, "bat.string.v_oc0", dw, v(520.0)),
                 param(BAT, "bat.string.k_oc", dw, v(160.0)),
                 param(BAT, "bat.string.v_cutoff", dw, v(500.0)),
                 param(BAT, "bat.string.soc_start", dw, v(1.0, ""))]
    return vals


def requirement(seconds):
    """bat.autonomy_vs_backup is STAGE-scoped, so a DIRECT allocation instantiates it; the MIN value is the backup
    duration (Q4 a; S4REC-N-01 pattern)."""
    return ({"key": "REQ-BAT-01", "statement": "FIXTURE: backup at least this long", "verification_method": "ANALYSIS",
             "source": "FIXTURE spec", "relation": "MIN", "value": seconds, "unit": "s"},
            {"requirement": "REQ-BAT-01", "kind": "DIRECT", "stage_path": BAT,
             "constraint_key": "bat.autonomy_vs_backup", "input_definition": "bat.string.t_backup", "input_bind": "self"})


def battery(s, *, vals=None, points=("OP1",), backup=3600.0, analyses=(AUT,)):
    rev = root(s)
    body = stage(s, rev, BAT, TOPO, {})
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("POST", f"/revisions/{rev}/envelopes", 201,
           json={"key": ENV, "variables": {}, "named_points": {p: {} for p in points}})
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": vals if vals is not None else values()})
    req, alloc = requirement(backup)
    s.call("POST", f"/revisions/{rev}/requirements", 201, json=req)
    s.call("POST", f"/revisions/{rev}/allocations", 201, json=alloc)
    plan(s, rev, *analyses)
    for k in analyses:
        r = resolve(s, rev, k)
        assert r.status_code == 200, r.text
    return rev, body


def rule(res):
    return [r for r in res["results"] if r["constraint_key"] == "bat.autonomy_vs_backup"]


def test_the_string_instantiates_with_one_battery_and_a_clean_structure(stack):
    s = stack
    rev, body = battery(s)
    assert body["outcome"] == "INSTANTIATED", body
    found = s.call("POST", f"/revisions/{rev}/structure:validate", 200)["findings"]
    assert [f for f in found if f["severity"] in ("ERROR", "BLOCKER")] == [], found


def test_the_tv_g05_001_battery_meets_one_hour_exactly(stack):
    """131.5789 kWh at 100 kW, η 0.95, DOD 0.8 → autonomy 3600 s; margin 0 against a 1 h MIN requirement."""
    s = stack
    rev, _ = battery(s)
    o = run(s, rev)
    (row,) = rule(results(s, o["id"]))
    assert row["result"] == "PASS" and row["margin"] == pytest.approx(0.0, abs=1e-6)


def test_a_rate_derating_makes_the_same_battery_fail_the_hard_rule(stack):
    """FIXTURE k_rate 0.8: the same battery lasts 2880 s, 720 s short; the design is not FEASIBLE."""
    s = stack
    rev, _ = battery(s, vals=values(k_rate=0.8))
    o = run(s, rev)
    (row,) = rule(results(s, o["id"]))
    assert row["result"] == "FAIL" and row["margin"] == pytest.approx(-720.0, abs=1e-6)
    assert o["assessment"] != "FEASIBLE"


def test_each_operating_point_is_checked(stack):
    s = stack
    vals = values(point="OP1") + [x for x in values(p_load=80e3, point="OP2") if x["context"] != "DESIGN_WIDE"]
    rev, _ = battery(s, vals=vals, points=("OP1", "OP2"))
    o = run(s, rev)
    margins = sorted(r["margin"] for r in rule(results(s, o["id"])))
    assert margins == pytest.approx([0.0, 900.0], abs=1e-6)                   # 80 kW → 4500 s


def test_a_missing_k_factor_is_unknown_and_never_feasible(stack):
    """Q5 (a): k factors are required inputs; an unknown is never defaulted."""
    s = stack
    vals = [x for x in values() if x["definition"] != "bat.string.k_age"]
    rev, _ = battery(s, vals=vals)
    o = run(s, rev)
    (row,) = rule(results(s, o["id"]))
    assert row["result"] != "PASS"
    assert o["assessment"] != "FEASIBLE"


def test_the_energy_and_ecm_methods_run_on_the_stage(stack):
    """BATTERY_ENERGY gives TV-G05-001; BATTERY_DISCHARGE_ECM takes the FIXTURE string to SOC 0 in 67.45 min."""
    s = stack
    rev, _ = battery(s, vals=values(ecm=True), analyses=(AUT, ENERGY, ECM))
    res = results(s, run(s, rev)["id"])
    outs = {(o["binding_key"], o["output"]): o for o in res["method_outputs"]}
    e = outs[(ENERGY, "e_nom")]
    assert e["method"] == "bat.energy_nominal@1.0.0" and e["status"] == "OK"
    assert e["value"] == pytest.approx(E_131, rel=1e-9)
    t, soc = outs[(ECM, "t_cut")], outs[(ECM, "soc_end")]
    assert t["method"] == "bat.cp_discharge_ecm@1.0.0" and t["status"] == "OK" and t["unit"] == "s"
    assert t["value"] == pytest.approx(4046.874, abs=0.01)
    assert soc["value"] == pytest.approx(0.0, abs=1e-9)
    assert outs[(AUT, "t_aut")]["value"] == pytest.approx(3600.0, abs=1e-6)


def test_an_undeliverable_power_is_model_not_applicable(stack):
    """TV-G05-N1 on the stage: 300 V, 0.5 Ω cannot deliver 104.2 kW (G-05 POWER_NOT_DELIVERABLE → MODEL_NOT_APPLICABLE
    with a note, builder note S4BAT-N-02)."""
    s = stack
    vals = [x for x in values(ecm=True) if x["definition"] not in
            ("bat.string.r_int", "bat.string.v_oc0", "bat.string.k_oc", "bat.string.v_cutoff")]
    vals += [param(BAT, "bat.string.r_int", "DESIGN_WIDE", v(0.5, "ohm")),
             param(BAT, "bat.string.v_oc0", "DESIGN_WIDE", v(300.0)),
             param(BAT, "bat.string.k_oc", "DESIGN_WIDE", v(0.0)),
             param(BAT, "bat.string.v_cutoff", "DESIGN_WIDE", v(100.0))]
    rev, _ = battery(s, vals=vals, analyses=(AUT, ECM))
    res = results(s, run(s, rev)["id"])
    rows = [o for o in res["method_outputs"] if o["binding_key"] == ECM]
    assert rows and all(o["status"] == "MODEL_NOT_APPLICABLE" for o in rows)


# ================================================================== KB-5 (S4-NPCW-FIX, PR-S4ST-007, review plant 43)
K_DISTINCT = {"bat.string.eta_to_ac": 0.95, "bat.string.dod": 0.80, "bat.string.k_rate": 0.97,
              "bat.string.k_temp": 0.90, "bat.string.k_age": 0.85}     # FIXTURE: five different factors


def test_kb5_three_different_k_factors_give_the_hand_worked_autonomy_and_energy(stack):
    """η 0.95, DOD 0.80, k_rate 0.97, k_temp 0.90, k_age 0.85 (all different, so an input bound to another factor's
    definition changes the result). By hand (G-05, E.13):
    t_aut = E·η·DOD·k_rate·k_temp·k_age / P = 3600 s · 0.97 · 0.90 · 0.85 = 2671.38 s for E = 100 kW·1 h/(0.95·0.80);
    E_nom = P·t/(η·DOD·k_rate·k_temp·k_age) = 100 kW · 3600 s / 0.563958 = 638.35 MJ; the HARD rule fails by 928.62 s."""
    s = stack
    vals = [x for x in values() if x["definition"] not in K_DISTINCT]
    vals += [param(BAT, d, "DESIGN_WIDE", v(x, "")) for d, x in K_DISTINCT.items()]
    rev, _ = battery(s, vals=vals, analyses=(AUT, ENERGY))
    o = run(s, rev)
    res = results(s, o["id"])
    outs = {(x["binding_key"], x["output"]): x for x in res["method_outputs"]}
    product = 0.95 * 0.80 * 0.97 * 0.90 * 0.85
    t_aut = E_131 * product / 100e3
    assert t_aut == pytest.approx(3600 * 0.97 * 0.90 * 0.85, rel=1e-12) == pytest.approx(2671.38, abs=0.01)
    assert outs[(AUT, "t_aut")]["value"] == pytest.approx(t_aut, rel=1e-12)
    assert outs[(ENERGY, "e_nom")]["value"] == pytest.approx(100e3 * 3600 / product, rel=1e-12)
    (row,) = rule(res)
    assert row["result"] == "FAIL" and row["margin"] == pytest.approx(t_aut - 3600.0, abs=1e-6)
    assert o["assessment"] != "FEASIBLE"
