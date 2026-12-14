"""S4-VAR through HTTP against PostgreSQL: the active NPC (inv.npc3l/active_npc 1.0.0) and the common-emitter T-type
(inv.ttype3l/common_emitter 1.0.0) of topo.inverters 2.18.0 on topo.cells 1.6.0, params.core 1.11.0 and methods.npc
1.2.0; DR-081, PROPOSED; owner answers Q1–Q8 (a) of 2026-12-14.

FIXTURE data only. Every expected count is the T2 table of ``tasks/S4-entry/T2_N1_PROPOSAL.md`` worked out by hand,
and every expected voltage is worked out by hand here, never read back from the code under test.
"""

from __future__ import annotations

import uuid

import pytest

from .api_support import Stack
from .test_s2meth_api import plan, resolve
from .test_s2runb_api import declare_thermal_nc, param, results, run, v
from .test_s3comp_api import LOW, assign, load_api
from .test_s4topo_api import CFG, DCL, INV, PHASES, SPLIT, bind, root, stage

pytestmark = pytest.mark.db
ANPC, TT = "inv.npc3l/active_npc@1.0.0", "inv.ttype3l/common_emitter@1.0.0"
ASW, TSW = ("S1", "S2", "S3", "S4", "S5", "S6"), ("S1", "S2", "S3", "S4")
T2A = {"design_objects": 22, "virtual_terminals": 144, "power_nets": 12, "gate_nets": 36, "net_memberships": 126,
       "terminals_in_no_net": 18, "ports": 20}
T2B = {"design_objects": 16, "virtual_terminals": 102, "power_nets": 9, "gate_nets": 24, "net_memberships": 90,
       "terminals_in_no_net": 12, "ports": 14}
ENV = "ENV-VAR"
OP1 = f"{ENV}/OP1"
DC = f"{INV}:DC_IN"
V_HI, DV, V_OS, K_V = 800.0, 40.0, 50.0, 0.8


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def thermal(sw):
    return [f"{INV}/leg[{p}]/{s}.TH_CASE" for p in PHASES for s in sw]


def design(s, topology, sw):
    rev = root(s)
    inv = stage(s, rev, INV, topology, CFG)
    stage(s, rev, DCL, SPLIT, {})
    assert bind(s, rev, f"{DCL}:DC_3W", DC).status_code == 201
    declare_thermal_nc(s, rev, thermal(sw))
    return rev, inv


def values(prefix):
    return [param(INV, f"{prefix}.modulation", "DESIGN_WIDE", {"form": "ENUM", "value": "SPWM"},
                  configurability="SELECTABLE"),
            param(INV, f"{prefix}.carrier_arrangement", "DESIGN_WIDE", {"form": "ENUM", "value": "PD"},
                  configurability="SELECTABLE"),
            param(INV, f"{prefix}.v_overshoot", "DESIGN_WIDE", v(V_OS), behaviour="CONSTRAINT"),
            param(DC, "port.dc_bus.v_dc_hi", OP1, v(V_HI)),
            param(DC, "port.dc_bus.v_dc_lo", OP1, v(700.0)),
            param(DC, "port.dc_bus.dv_np_max", "DESIGN_WIDE", v(DV), behaviour="CONSTRAINT")]


def operate(s, rev, vals):
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("POST", f"/revisions/{rev}/envelopes", 201, json={"key": ENV, "variables": {}, "named_points": {"OP1": {}}})
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": vals})


@pytest.mark.parametrize("topology,sw,want", [(ANPC, ASW, T2A), (TT, TSW, T2B)], ids=["anpc", "ttype"])
def test_each_leg_instantiates_with_the_t2_counts(stack, topology, sw, want):
    s = stack
    rev = root(s)
    inv = stage(s, rev, INV, topology, CFG)
    assert inv["outcome"] == "INSTANTIATED", inv
    assert {k: inv["counts"][k] for k in want} == want


@pytest.mark.parametrize("topology,sw,cell,seq,n_prohibited", [
    (ANPC, ASW, "cell.anpc3l", "P,PO_dead,O_U,OU_S6,O_UL,OL_S5,O_L,ON_dead,N", None),
    (TT, TSW, "cell.ttype3l", "P,PO_dead,O,ON_dead,N", 8)], ids=["anpc", "ttype"])
def test_the_switching_route_checks_the_new_cells(stack, topology, sw, cell, seq, n_prohibited):
    s = stack
    rev, _ = design(s, topology, sw)
    r = s.client.get(f"/api/v1/revisions/{rev}/switching", params=[("sequence", seq), ("sequence", "P,N")])
    assert r.status_code == 200, r.text
    (c,) = r.json()
    assert (c["type"], c["package"]) == (cell, "topo.cells@1.6.0")
    assert [q["legal"] for q in c["sequences"]] == [True, False]
    st = c["states"]
    assert all(x["interlocks_satisfied"] is (x["class"] != "PROHIBITED") for x in st)
    if n_prohibited is not None:          # T-type by hand: 1001, 1011, 1101, 1111 (S1·S4), 1010, 1110 (S1·S3), 0101, 0111 (S2·S4)
        assert sum(1 for x in st if x["class"] == "PROHIBITED") == n_prohibited


def test_the_reference_designs_validate_clean(stack):
    s = stack
    for topology, sw in ((ANPC, ASW), (TT, TSW)):
        rev, _ = design(s, topology, sw)
        found = s.call("POST", f"/revisions/{rev}/structure:validate", 200)["findings"]
        assert [f for f in found if f["severity"] in ("ERROR", "BLOCKER")] == [], (topology, found)


def test_anpc_tc04_checks_all_eighteen_positions_at_half_the_bus(stack):
    """Every ANPC position, the active clamps S5/S6 included, blocks half the bus: 800/2 + 40 + 50 = 490 V ≤ 650·0.8."""
    s = stack
    ids = load_api(s, only=[LOW])
    rev, _ = design(s, ANPC, ASW)
    operate(s, rev, values("inv.npc3l.anpc_stage") + [
        param(INV, "inv.npc3l.anpc_stage.k_v_block", "DESIGN_WIDE", v(K_V, ""), behaviour="CONSTRAINT")])
    s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": INV, "constraint_key": "TC-04"})
    for p in PHASES:
        for sw in ASW:
            assign(s, rev, f"{INV}/leg[{p}]/{sw}", ids[LOW])
    res = results(s, run(s, rev)["id"])
    rows = [r for r in res["results"] if r["constraint_key"] == "TC-04"]
    assert len(rows) == 18 and {r["result"] for r in rows} == {"PASS"}
    assert {round(r["margin"], 9) for r in rows} == {round(650 * K_V - (V_HI / 2 + DV + V_OS), 9)}    # 30 V


def test_ttype_blocking_method_gives_outer_and_inner(stack):
    """stress.blocking_ttype 1.0.0 on the stage: outer 800 + 50 = 850 V, inner 800/2 + 40 + 50 = 490 V."""
    s = stack
    rev, _ = design(s, TT, TSW)
    operate(s, rev, values("inv.ttype3l.stage"))
    key = f"{INV}::DEVICE_VOLTAGE_STRESS"
    plan(s, rev, key)
    r = resolve(s, rev, key)
    assert r.status_code == 200, r.text
    res = results(s, run(s, rev)["id"])
    outs = {o["output"]: o for o in res["method_outputs"] if o["binding_key"] == key}
    assert set(outs) == {"v_block_req_outer", "v_block_req_inner"}
    assert {o["method"] for o in outs.values()} == {"stress.blocking_ttype@1.0.0"}
    assert all(o["status"] == "OK" and o["unit"] == "V" for o in outs.values())
    assert outs["v_block_req_outer"]["value"] == pytest.approx(V_HI + V_OS)                  # 850 V
    assert outs["v_block_req_inner"]["value"] == pytest.approx(V_HI / 2 + DV + V_OS)         # 490 V
