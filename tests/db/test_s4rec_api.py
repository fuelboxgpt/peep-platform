"""S4-REC (DR-080, PROPOSED): the six-pulse diode bridge rec.b6/diode 1.0.0 as a design stage (owner answers Q1–Q7 (a) of
2026-12-14 03:28 IST). The G-02 vectors through an API run on the rectifier stage, the HARD rule rec.tc01_dc_out with
the REV §11.2 engineering consequence (a passive bridge cannot feed the SVPWM minimum at −10 % input), the stage
structure (6 diode positions, AC terminals not required) and the S3 placement of rec.six_pulse_* 1.0.0 unchanged.
"""

from __future__ import annotations

import math
import uuid

import pytest

from .api_support import Stack
from .test_s2meth_api import plan, resolve
from .test_s2runb_api import param, results, run, v
from .test_s4topo_api import DCL, PHASES, bind, memberships, root, stage

pytestmark = pytest.mark.db
REC = "sys/rectifier[1]"
B6 = "rec.b6/diode@1.0.0"
DCL2W = "dcl/2w@1.1.0"
ENV = "ENV-REC"
AC_IN, DC_OUT = f"{REC}:AC_IN", f"{REC}:DC_OUT"
K = f"{REC}::DC_SOURCE_VOLTAGE"
V_D0 = 3 * math.sqrt(2) / math.pi                                  # G-02: V_d0 = 3√2/π·V_LL


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def values(*, v_ll=415.0, l_c=50e-6, i_d=150.0, point="OP1"):
    op = f"{ENV}/{point}"
    return [param(AC_IN, "port.ac_3ph.v_ll_rms", op, v(v_ll)),
            param(AC_IN, "port.ac_3ph.f", "DESIGN_WIDE", v(50.0, "Hz")),
            param(AC_IN, "port.ac_3ph.l_c", "DESIGN_WIDE", v(l_c, "H")),
            param(DC_OUT, "port.dc_bus.i_dc", op, v(i_d, "A"))]


def requirement(value):
    """rec.tc01_dc_out is STAGE-scoped, so it is instantiated by a DIRECT allocation (S4REC-N-01): the requirement's MIN
    value is the v_dc_lo that the rule compares V_d with."""
    return ({"key": "REQ-DC-01", "statement": "FIXTURE: DC bus at least this voltage", "verification_method": "ANALYSIS",
             "source": "FIXTURE spec", "relation": "MIN", "value": value, "unit": "V"},
            {"requirement": "REQ-DC-01", "kind": "DIRECT", "stage_path": REC, "constraint_key": "rec.tc01_dc_out",
             "input_definition": "port.dc_bus.v_dc_lo", "input_bind": "self:DC_OUT"})


def rectifier(s, *, dclink=False, points=("OP1",), vals=None, v_dc_lo=500.0):
    """FIXTURE rectifier design: sys → rec.b6/diode (→ dcl/2w when asked), one envelope, DC_SOURCE_VOLTAGE planned and
    resolved, rec.tc01_dc_out instantiated by a MIN requirement on v_dc_lo."""
    rev = root(s)
    body = stage(s, rev, REC, B6, {"PHASE": list(PHASES)})
    if dclink:
        stage(s, rev, DCL, DCL2W, {})
        assert bind(s, rev, DC_OUT, f"{DCL}:DC_2W").status_code == 201
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("POST", f"/revisions/{rev}/envelopes", 201,
           json={"key": ENV, "variables": {}, "named_points": {p: {} for p in points}})
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": vals if vals is not None else values()})
    req, alloc = requirement(v_dc_lo)
    s.call("POST", f"/revisions/{rev}/requirements", 201, json=req)
    s.call("POST", f"/revisions/{rev}/allocations", 201, json=alloc)
    plan(s, rev, K)
    r = resolve(s, rev, K)
    assert r.status_code == 200, r.text
    return rev, body


def rule(res):
    (row,) = [r for r in res["results"] if r["constraint_key"] == "rec.tc01_dc_out"]
    return row


def test_the_bridge_instantiates_with_six_diode_positions_and_no_required_ac_terminal(stack, database):
    s = stack
    rev, body = rectifier(s)
    assert body["outcome"] == "INSTANTIATED", body
    m = memberships(database, rev)
    for p in PHASES:                                                  # D_hi K on P, A on MID; D_lo K on MID, A on N
        leg = f"{REC}/leg[{p}]"
        assert m[f"{leg}/D_hi.A"] == m[f"{leg}/D_lo.K"]
        assert m[f"{leg}/D_hi.K"] == m[f"{REC}/leg[A]/D_hi.K"] and m[f"{leg}/D_lo.A"] == m[f"{REC}/leg[A]/D_lo.A"]
    assert len({t for t in m if t.startswith(f"{REC}/leg[") and t.endswith((".A", ".K"))}) == 12   # 6 diodes
    found = s.call("POST", f"/revisions/{rev}/structure:validate", 200)["findings"]
    assert [f for f in found if f["severity"] in ("ERROR", "BLOCKER")] == [], found   # Q4 (a): AC not required


def test_g02_through_the_rectifier_stage_and_the_rule_passes_at_nominal_input(stack):
    """TV-G02-004 on the stage: 415 V, L_c 50 µH, I_d 150 A → V_d = 560.45 − 2.25 = 558.2 V ≥ 500 V."""
    s = stack
    rev, _ = rectifier(s)
    o = run(s, rev)
    res = results(s, o["id"])
    row = rule(res)
    v_d = V_D0 * 415 - 3 * 2 * math.pi * 50 * 50e-6 * 150 / math.pi
    assert v_d == pytest.approx(558.2, abs=0.01)
    assert row["result"] == "PASS" and row["margin"] == pytest.approx(v_d - 500.0, abs=1e-6)
    assert o["assessment"] == "FEASIBLE", o["assessment_reasons"]


def test_a_passive_bridge_cannot_feed_the_svpwm_minimum_at_minus_ten_percent(stack):
    """REV §11.2 / RC-018: 373.5 V input gives V_d0 = 504.41 V, below the ideal SVPWM minimum 586.9 V for 415 V out, so
    the HARD rule fails and the design is not FEASIBLE (the vertical slice reports the causing parameters)."""
    s = stack
    rev, _ = rectifier(s, vals=values(v_ll=373.5, l_c=0.0), v_dc_lo=586.9)
    o = run(s, rev)
    row = rule(results(s, o["id"]))
    assert row["result"] == "FAIL"
    assert row["margin"] == pytest.approx(V_D0 * 373.5 - 586.9, abs=1e-6)
    assert row["margin"] == pytest.approx(504.40 - 586.9, abs=0.01)
    assert o["assessment"] != "FEASIBLE"


def test_each_operating_point_is_checked_and_the_lowest_input_governs(stack):
    s = stack
    vals = values(point="OP1") + values(v_ll=373.5, point="OP2")
    rev, _ = rectifier(s, points=("OP1", "OP2"), vals=vals)
    o = run(s, rev)
    rows = [r for r in results(s, o["id"])["results"] if r["constraint_key"] == "rec.tc01_dc_out"]
    assert len(rows) == 2
    margins = sorted(r["margin"] for r in rows)
    drop = 3 * 2 * math.pi * 50 * 50e-6 * 150 / math.pi
    assert margins[0] == pytest.approx(V_D0 * 373.5 - drop - 500.0, abs=1e-6)
    assert margins[1] == pytest.approx(V_D0 * 415 - drop - 500.0, abs=1e-6)
    assert all(r["result"] == "PASS" for r in rows)


def test_missing_commutation_inductance_is_unknown_and_never_feasible(stack):
    s = stack
    vals = [x for x in values() if x["definition"] != "port.ac_3ph.l_c"]
    rev, _ = rectifier(s, vals=vals)
    o = run(s, rev)
    row = rule(results(s, o["id"]))
    assert row["result"] != "PASS"
    assert o["assessment"] != "FEASIBLE"


def test_the_bridge_feeds_a_dc_link_through_its_dc_output(stack):
    s = stack
    rev, _ = rectifier(s, dclink=True)
    o = run(s, rev)
    assert rule(results(s, o["id"]))["result"] == "PASS"
