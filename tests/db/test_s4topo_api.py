"""S4-TOPO through HTTP against PostgreSQL: the three-level diode-clamped NPC inverter (inv.npc3l/diode_clamped 1.0.0,
topo.inverters 2.15.0) and the split DC link (dcl/split 1.0.0, topo.dclinks 1.2.0); DR-077, PROPOSED; owner answers
Q1–Q8 (a) of 2026-12-12 and 1b 2a 3a 4a of 2026-12-13.

One shared test per known bug type of ``tasks/S4-TOPO/TASK_BRIEF.md`` (KB-2…KB-7, KB-9; KB-1 and KB-8 are in
``tests/contracts/test_s4topo_packages.py``) and the probes P1, P2. FIXTURE data only; every expected count is the
F.14 table worked out by hand, never read back from the code under test.
"""

from __future__ import annotations

import uuid

import pytest

from .api_support import Stack, problem
from .test_api import draft, element, key
from .test_s2runb_api import declare_thermal_nc
from .test_s4lout_api import memberships, net_members

pytestmark = pytest.mark.db
NPC, SPLIT, DCL2W, INV2L = "inv.npc3l/diode_clamped@1.0.0", "dcl/split@1.0.0", "dcl/2w@1.0.0", "inv.vsi2l/3w@1.14.0"
PHASES = ("A", "B", "C")
CFG = {"PHASE": list(PHASES), "reverse_path_impl": "CO_PACKED_DIODE"}
INV, DCL = "sys/inverter[1]", "sys/dclink[1]"
F14 = {"design_objects": 22, "virtual_terminals": 114, "power_nets": 12, "gate_nets": 24, "net_memberships": 102,
       "terminals_in_no_net": 12, "ports": 14}
THERMAL = [f"{INV}/leg[{p}]/{s}.TH_CASE" for p in PHASES for s in ("S1", "S2", "S3", "S4")]


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def root(s):
    _, rev = draft(s)
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    return rev


def stage(s, rev, path, topology, configuration, status=201):
    r = s.client.post(f"/api/v1/revisions/{rev}/stages", headers=key(),
                      json={"stage_path": path, "topology": topology, "configuration": configuration})
    assert r.status_code == status, r.text
    return r.json()


def bind(s, rev, a, b, status=201):
    return s.client.post(f"/api/v1/revisions/{rev}/port-bindings",
                         json={"port_a": element(s, rev, a)["id"], "port_b": element(s, rev, b)["id"]})


def reference(s):
    """FIXTURE reference design: sys → dcl/split → NPC through the 3-wire point, the 12 switch-case terminals declared
    NOT_CONNECTED (no thermal network is modelled, as in S2/S3)."""
    rev = root(s)
    inv = stage(s, rev, INV, NPC, CFG)
    dcl = stage(s, rev, DCL, SPLIT, {})
    r = bind(s, rev, f"{DCL}:DC_3W", f"{INV}:DC_IN")
    assert r.status_code == 201, r.text
    declare_thermal_nc(s, rev, THERMAL)
    return rev, inv, dcl


# ================================================================== KB-2 / AC-1: counts as F.14
def test_npc_instantiates_with_the_f14_counts(stack, database):
    s = stack
    rev = root(s)
    inv = stage(s, rev, INV, NPC, CFG)
    assert inv["outcome"] == "INSTANTIATED", inv
    assert {k: inv["counts"][k] for k in F14} == F14
    m = memberships(database, rev)
    assert sum(len(x) for x in m.values()) == 102
    assert all(len(x) == 1 for x in m.values())                      # no terminal in two nets
    assert not set(THERMAL) & set(m)                                     # the 12 case terminals are the ones in no net


# ================================================================== KB-3 / AC-2: per-device nets
def test_every_device_sits_on_its_f14_nets(stack, database):
    s = stack
    rev, _, _ = reference(s)
    m = memberships(database, rev)
    for p in PHASES:
        leg = f"{INV}/leg[{p}]"
        on = {t[len(leg) + 1:]: ns[0] for t, ns in m.items() if t.startswith(leg + "/")}
        # the leg's internal nodes have their own nets; the rails are shared with the DC link
        x1, x2, mid = on["S1.LV"], on["S3.LV"], on["S2.LV"]
        assert on["S2.HV"] == on["Dc1.K"] == x1 and on["S4.HV"] == on["Dc2.A"] == x2
        assert on["S3.HV"] == mid and x1 != x2 != mid != x1
        assert on["Dc1.A"] == on["Dc2.K"] == m[f"{DCL}/cap_top.K"][0] == m[f"{DCL}/cap_bot.A"][0]   # NP
        assert on["S1.HV"] == m[f"{DCL}/cap_top.A"][0]                                                 # P
        assert on["S4.LV"] == m[f"{DCL}/cap_bot.K"][0]                                                 # N
    nets = net_members(database, rev)
    rails = {m[f"{DCL}/cap_top.A"][0], m[f"{DCL}/cap_top.K"][0], m[f"{DCL}/cap_bot.K"][0]}
    assert len(rails) == 3 and all(len(nets[n]) >= 3 * 1 + 2 for n in rails)


# ================================================================== KB-4 / AC-3: DISCRETE adds objects, no net
def test_discrete_reverse_diodes_add_objects_but_no_net(stack, database):
    s = stack
    rev = root(s)
    inv = stage(s, rev, INV, NPC, {**CFG, "reverse_path_impl": "DISCRETE"})
    want = {**F14, "design_objects": 34, "virtual_terminals": 138, "net_memberships": 126}
    assert {k: inv["counts"][k] for k in F14} == want
    m = memberships(database, rev)
    for p in PHASES:
        leg = f"{INV}/leg[{p}]"
        for k, s_ in enumerate(("S1", "S2", "S3", "S4"), start=1):
            assert m[f"{leg}/D{k}.K"] == m[f"{leg}/{s_}.HV"] and m[f"{leg}/D{k}.A"] == m[f"{leg}/{s_}.LV"]


# ================================================================== P1: the configuration key is required
def test_missing_reverse_path_impl_is_structure_undetermined(stack):
    s = stack
    rev = root(s)
    inv = stage(s, rev, INV, NPC, {"PHASE": list(PHASES)})
    assert inv["outcome"] == "UNDETERMINED", inv


# ================================================================== KB-5 / AC-4: the switching route
def test_the_switching_route_checks_the_npc_cells(stack):
    s = stack
    rev, _, _ = reference(s)
    r = s.client.get(f"/api/v1/revisions/{rev}/switching",
                     params=[("sequence", "P,PO_dead,O,ON_dead,N"), ("sequence", "P,O"), ("sequence", "P,PROHIBITED_1110")])
    assert r.status_code == 200, r.text
    (c,) = r.json()                                                # one entry per cell type, all legs in it
    assert (c["type"], c["package"]) == ("cell.npc3l", "topo.cells@1.5.0")
    assert sorted(o for o in c["objects"] if o.count("/") == 2) == [f"{INV}/leg[{p}]" for p in PHASES]
    if True:
        assert [q["legal"] for q in c["sequences"]] == [True, False, False]
        st = {x["state"]: x for x in c["states"]}
        assert sum(1 for x in st.values() if x["class"] == "PROHIBITED") == 10
        assert all(x["interlocks_satisfied"] is (x["class"] != "PROHIBITED") for x in st.values())


# ================================================================== KB-7 / AC-5: 3-wire and 2-wire points
def test_the_split_link_offers_both_points_and_types_are_kept(stack):
    s = stack
    rev = root(s)
    stage(s, rev, INV, NPC, CFG)
    d = stage(s, rev, DCL, SPLIT, {})
    assert sorted(p["path"] for p in d["ports"]) == [f"{DCL}:DC_2W", f"{DCL}:DC_3W"]
    stage(s, rev, "sys/dclink[2]", DCL2W, {})
    problem(bind(s, rev, "sys/dclink[2]:DC_2W", f"{INV}:DC_IN"), 422, "PORT_TYPE_INCOMPATIBLE")
    problem(bind(s, rev, f"{DCL}:DC_2W", f"{INV}:DC_IN"), 422, "PORT_TYPE_INCOMPATIBLE")
    # a two-level inverter binds the 2-wire point of the split link, never its 3-wire point
    stage(s, rev, "sys/inverter[2]", INV2L, CFG)
    problem(bind(s, rev, f"{DCL}:DC_3W", "sys/inverter[2]:DC_IN"), 422, "PORT_TYPE_INCOMPATIBLE")
    assert bind(s, rev, f"{DCL}:DC_2W", "sys/inverter[2]:DC_IN").status_code == 201


# ================================================================== reference design, clamp assignment, P2
def test_the_reference_design_validates_clean(stack):
    s = stack
    rev, _, _ = reference(s)
    found = s.call("POST", f"/revisions/{rev}/structure:validate", 200)["findings"]
    assert [f for f in found if f["severity"] in ("ERROR", "BLOCKER")] == [], found


def test_clamp_impl_outside_its_enum_is_refused(stack):
    """P2: pos.clamp.clamp_impl takes only DIODE in 1.0.0 (owner answer Q2 (a)); ACTIVE is VALUE_FORM_MISMATCH."""
    s = stack
    rev, _, _ = reference(s)
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    base = {"path": f"{INV}/leg[A]/Dc1", "definition": "pos.clamp.clamp_impl", "context": "DESIGN_WIDE",
            "behaviour": "INPUT", "configurability": "SELECTABLE", "lock_stage": "NONE", "status": "ASSUMED",
            "provenance": {"kind": "USER_ENTRY"}}
    problem(s.client.put(f"/api/v1/revisions/{rev}/parameters",
                         json={"values": [{**base, "value": {"form": "ENUM", "value": "ACTIVE"}}]}),
            422, "VALUE_FORM_MISMATCH")
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [{**base, "value": {"form": "ENUM",
                                                                                        "value": "DIODE"}}]})


# ================================================================== KB-9 / AC-6: the two-level design is unchanged
def test_a_two_level_design_is_unchanged_by_the_new_packages(stack, database):
    s = stack
    rev = root(s)
    inv = stage(s, rev, INV, INV2L, CFG)
    stage(s, rev, DCL, DCL2W, {})
    assert bind(s, rev, f"{DCL}:DC_2W", f"{INV}:DC_IN").status_code == 201
    assert inv["outcome"] == "INSTANTIATED"
    # the 1.14.0 counts of S4-LOUT (tests/contracts/test_s4lout_packages.py) are unchanged
    assert (inv["counts"]["design_objects"], inv["counts"]["ports"]) == (14, 8)


# ================================================================== owner answer 1b: a diode can fill a clamp position
def test_a_diode_can_be_assigned_to_a_clamp_position(stack):
    """The one core line (CLAMP_PATH accepts DIODE) works end to end; a switch module there is refused."""
    from .test_s3comp_api import DIODE, IGBT, assign, load_api
    s = stack
    ids = load_api(s, only=[IGBT, DIODE])
    rev, _, _ = reference(s)
    assign(s, rev, f"{INV}/leg[A]/Dc1", ids[DIODE])
    problem(assign(s, rev, f"{INV}/leg[A]/Dc2", ids[IGBT], status=422), 422, "COMPONENT_ROLE_MISMATCH")
    problem(assign(s, rev, f"{INV}/leg[A]/S1", ids[DIODE], status=422), 422, "COMPONENT_ROLE_MISMATCH")
