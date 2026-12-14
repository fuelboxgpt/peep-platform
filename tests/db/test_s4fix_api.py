"""S4-FIX through HTTP against PostgreSQL (DR-086, PROPOSED; owner answers 1a–8a of 2026-12-14 21:01 IST,
``tasks/S4-FIX/DECISIONS.md``): one shared test per known bug type of ``tasks/S4-FIX/TASK_BRIEF.md`` §4 (KB-1…KB-4,
KB-6; KB-5 is in ``tests/db/test_knowledge.py``) and the acceptance criteria 1–4.

* F1 / OI-178 (Q1 a): a ``slot`` key in the existing selector filter — comma-separated slot names, exact match on the
  slot name — so the T-type TC-04 gives its outer (S1, S4) and inner (S2, S3) positions their own limits.
* F2 / OI-152 (Q2 a): a run with any stale result is not current, and a WORKING freeze no longer accepts it as current.
* F3 / OI-153 (Q3 a): the allocation pin loop with definitions from params.core and params.magnetics.
* F4 / OI-156 (Q4 a): NOT_CONNECTED with an index value outside the terminal's domain is PATH_NOT_FOUND.
* F6 / SG-7 (Q6 a): the winding check finds the copper area by the method output name ``a_cu`` of the same binding and
  context.

FIXTURE data only. The test packages built here (``topo.s4fixkb`` 1.0.0, a tenant package) are test-only copies of the
shipped T-type leg with one slot renamed, never shipped. Every expected count and voltage is worked out by hand here,
never read back from the code under test.
"""

from __future__ import annotations

import copy
import json
import uuid

import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.knowledge.loader import load_file, publish_package

from .api_support import FIX, PACKAGES, Stack, problem
from .test_s2rel_api import freeze
from .test_s2runb_api import param, results, run, v
from .test_s3comp_api import LOW, assign, load_api
from .test_s4topo_api import INV, PHASES, root, stage
from .test_s4var_api import DV, K_V, TSW, V_HI, V_OS, design, operate, values

pytestmark = pytest.mark.db
TT11 = "inv.ttype3l/common_emitter@1.1.0"                       # topo.inverters 2.19.0 (S4-FIX, packages commit)
KB_TOPO = "fix.s4fixkb/slot@1.0.0"
DISCRETE = {"PHASE": list(PHASES), "reverse_path_impl": "DISCRETE"}
INVALID = "ALLOCATION_TARGET_INVALID"


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def publish_own(s, pkg: dict) -> None:
    """Publish a test-only package in the stack's tenant (as ``test_s2rel_api.publish_newer_method``)."""
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        publish_package(u, pkg, publisher=s.identity.user_id, tenant_id=s.tenant)


# ================================================================== the KB-1 / KB-2 / OI-153 test package
def _rule(base: dict, key: str, filt: dict) -> dict:
    r = copy.deepcopy(base)
    r["key"] = key
    r["scope_selector"] = {"call": "objects", "args": [], "filter": filt}
    return r


def kb_package() -> dict:
    """FIXTURE test package ``topo.s4fixkb`` 1.0.0: the shipped common-emitter T-type leg (topo.cells 1.6.0) with its
    slot D1 renamed **S10**, so one leg has the slots S1…S4 and S10 (KB-1: ``S1`` must never select ``S10``), and rules
    whose selectors carry slot filters. Test-only; never shipped."""
    cells = load_file(FIX / "topo.cells@1.6.0.json")
    (cell,) = [o for o in cells["object_types"] if o["key"] == "cell.ttype3l"]
    cell = json.loads(json.dumps(cell).replace('"D1"', '"S10"').replace('"D1.', '"S10.'))
    cell["key"] = "fix.cell_s10"
    cell["label"] = "FIXTURE test-only copy of cell.ttype3l with slot D1 renamed S10 (S4-FIX KB-1)"
    assert [s["name"] for s in cell["slots"]] == ["S1", "S2", "S3", "S4", "S10", "D2", "D3", "D4"]
    inv = load_file(FIX / "topo.inverters@2.18.0.json")
    (st,) = [o for o in inv["object_types"] if o["key"] == "inv.ttype3l.stage"]
    st = copy.deepcopy(st)
    st["key"] = "fix.s4fixkb.stage"
    st["slots"][0]["type"] = "fix.cell_s10"
    st["label"] = "FIXTURE test-only stage (S4-FIX KB-1, KB-2, OI-153)"
    tops = {t["variant"]: t for t in inv["topologies"]}
    (tc04,) = [c for c in tops["active_npc"]["constraints"] if c["key"] == "TC-04"]
    (tc05,) = [c for c in tops["common_emitter"]["constraints"] if c["key"] == "TC-05"]
    both = ["CONTROLLED_SWITCH", "REVERSE_PATH_DIODE"]
    rules = [
        _rule(tc04, "kb.s1", {"role": both, "slot": "S1", "within": "stage"}),
        _rule(tc04, "kb.s1_s10", {"role": both, "slot": "S1,S10", "within": "stage"}),
        _rule(tc04, "kb.s1_one_role", {"role": "CONTROLLED_SWITCH", "slot": "S1,S4", "within": "stage"}),
        _rule(tc04, "kb.prefix", {"role": both, "slot": "S", "within": "stage"}),
        _rule(tc04, "kb.wrong_role", {"role": "CONTROLLED_SWITCH", "slot": "S10", "within": "stage"}),
        _rule(tc04, "kb.missing", {"role": "CONTROLLED_SWITCH", "slot": "S1,S9", "within": "stage"}),
        _rule(tc04, "kb.empty", {"role": "CONTROLLED_SWITCH", "slot": "", "within": "stage"}),
        _rule(tc04, "kb.blank_item", {"role": "CONTROLLED_SWITCH", "slot": "S1,,S4", "within": "stage"}),
        _rule(tc04, "kb.spaced", {"role": "CONTROLLED_SWITCH", "slot": "S1, S4", "within": "stage"}),
        _rule(tc04, "kb.repeated", {"role": "CONTROLLED_SWITCH", "slot": "S1,S1", "within": "stage"}),
        _rule(tc04, "kb.no_slot", {"role": both, "within": "stage"}),
        # KB-2: a STAGE-scoped rule whose selector carries a slot key is still a STAGE rule (allocated, not selected)
        _rule(tc05, "kb.stage_slot", {"role": "STAGE", "slot": "S1", "within": "stage"}),
    ]
    # OI-153: a STAGE rule reading one params.magnetics definition (port.ac_3ph.f_out) and one params.core definition
    # (port.ac_3ph.v_ll_rms_required); in code-point order the magnetics key comes first, so a pin loop that skips the
    # first or every later definition leaves one package unpinned. V·(Hz/Hz) ≥ V.
    f_out = {"param": "port.ac_3ph.f_out", "bind": "self:AC_OUT"}
    v_ll = {"param": "port.ac_3ph.v_ll_rms_required", "bind": "self:AC_OUT"}
    pins = copy.deepcopy(tc05)
    pins.pop("derived_inputs", None)
    pins.update({"key": "kb.pins", "lhs": {"op": "mul", "args": [v_ll, {"op": "div", "args": [f_out, f_out]}]},
                 "comparator": "GE", "rhs": v_ll, "units": "V"})
    pins["justification"] = {"text": "FIXTURE test rule (S4-FIX OI-153): reads one definition of each parameter package",
                             "sources": ["tasks/S4-FIX/DECISIONS.md Q3 (a)"]}
    rules.append(pins)
    # OI-153: an OBJECT rule (instantiated without an allocation, so it pins nothing) that reads the params.magnetics
    # definition only; with it in place, the allocation's pin loop sees the magnetics key first both times it runs
    f_stage = {"param": "port.ac_3ph.f_out", "bind": "stage:AC_OUT"}
    reads = _rule(tc04, "kb.reads_f_out", {"role": "CONTROLLED_SWITCH", "slot": "S1", "within": "stage"})
    reads.update({"lhs": f_stage, "comparator": "GE", "rhs": f_stage, "units": "Hz"})
    rules.append(reads)
    top = copy.deepcopy(tops["common_emitter"])
    top.update({"key": "fix.s4fixkb", "variant": "slot", "revision": "1.0.0", "root": "fix.s4fixkb.stage",
                "constraints": rules, "method_bindings": []})
    return {"package": "topo.s4fixkb", "version": "1.0.0", "package_type": "TOPOLOGY", "change_class": "MINOR",
            "label": "FIXTURE test-only package (S4-FIX KB-1, KB-2, OI-153); never shipped",
            "requires": [{"package_id": "topo.cells", "version": "1.6.0"},
                         {"package_id": "vocab.porttypes", "version": "1.1.0"}],
            "object_types": [cell, st], "topologies": [top]}


def kb_design(s):
    publish_own(s, kb_package())
    rev = root(s)
    inv = stage(s, rev, INV, KB_TOPO, DISCRETE)
    assert inv["outcome"] == "INSTANTIATED", inv
    return rev


def instantiate(s, rev, key, status=201):
    r = s.client.post(f"/api/v1/revisions/{rev}/rule-instances", json={"stage_path": INV, "constraint_key": key})
    assert r.status_code == status, r.text
    return r


def selected(s, rev, key) -> set[str]:
    return {i["object_path"] for i in instantiate(s, rev, key).json()["items"]}


def at(*slots) -> set[str]:
    return {f"{INV}/leg[{p}]/{x}" for p in PHASES for x in slots}


# ================================================================== KB-1: exact slot names only
def test_kb1_a_slot_filter_selects_the_named_slot_never_a_longer_name_or_a_prefix(stack):
    s = stack
    rev = kb_design(s)
    assert selected(s, rev, "kb.no_slot") == at("S1", "S2", "S3", "S4", "S10", "D2", "D3", "D4")   # 24, as before
    assert selected(s, rev, "kb.s1") == at("S1")                       # 3: S1 of each leg, never S10
    # "S" names no slot: a prefix match would select S1…S4 and S10; the rule is refused, nothing is stored
    body = problem(instantiate(s, rev, "kb.prefix", 422), 422, INVALID)
    assert "S" in body["detail"]
    keys = {i["constraint_key"] for i in s.call("GET", f"/revisions/{rev}/rule-instances", 200)["items"]}
    assert keys == {"kb.no_slot", "kb.s1"}


@pytest.mark.parametrize("key", ["kb.missing", "kb.empty", "kb.blank_item", "kb.spaced", "kb.repeated",
                                 "kb.wrong_role"])
def test_kb1_a_malformed_or_unmatched_slot_filter_is_refused_and_stores_nothing(stack, key):
    """P2: an empty list, an empty or repeated item, a name with a space, a slot the stage does not have (S9) and a slot
    without the selected role (S10 is a REVERSE_PATH_DIODE) are refused; never a silently shorter selection."""
    s = stack
    rev = kb_design(s)
    problem(instantiate(s, rev, key, 422), 422, INVALID)
    assert s.call("GET", f"/revisions/{rev}/rule-instances", 200)["items"] == []


# ================================================================== KB-2: role lists and STAGE rules
def test_kb2_the_slot_filter_applies_together_with_a_role_list(stack):
    s = stack
    rev = kb_design(s)
    assert selected(s, rev, "kb.s1_s10") == at("S1", "S10")           # 6, not the 24 of the role list alone
    assert selected(s, rev, "kb.s1_one_role") == at("S1", "S4")        # one role and two slots


def test_kb2_a_stage_rule_with_a_slot_key_stays_a_stage_rule(stack):
    """A STAGE-scoped rule is instantiated by a requirement allocation at the stage, whatever its selector says; the
    rule-instance route refuses it as before."""
    from .test_s3plan_api import REQ_M
    s = stack
    rev = kb_design(s)
    body = problem(instantiate(s, rev, "kb.stage_slot", 422), 422, INVALID)
    assert "STAGE-scoped" in body["detail"]
    assert s.client.post(f"/api/v1/revisions/{rev}/requirements", json=REQ_M).status_code == 201
    r = s.client.post(f"/api/v1/revisions/{rev}/allocations", json={
        "requirement": REQ_M["key"], "kind": "DIRECT", "stage_path": INV, "constraint_key": "kb.stage_slot",
        "input_definition": "port.ac_3ph.v_ll_rms_required", "input_bind": "self:AC_OUT"})
    assert r.status_code == 201, r.text
    a = r.json()
    assert (a["stage_path"], a["instance"]["constraint_key"]) == (INV, "kb.stage_slot")
    assert a["instance"]["definition"]["scope_kind"] == "STAGE"


# ================================================================== acceptance 1: T-type TC-04 outer and inner
def _need_2_19():
    if "topo.inverters@2.19.0" not in PACKAGES:
        pytest.skip("topo.inverters 2.19.0 (inv.ttype3l/common_emitter 1.1.0) is built in the S4-FIX packages commit")


def test_ttype_tc04_gives_the_outer_and_the_inner_positions_their_own_limit(stack):
    """Q1 (a): two rules on inv.ttype3l/common_emitter 1.1.0 — ``ttype.tc04_outer`` on S1, S4 (V_dc,hi + V_os) and
    ``TC-04`` on S2, S3 (V_dc,hi/2 + ΔV_np,max + V_os), the two stress.blocking_ttype values (T2-B, DR-081). By hand with
    the 650 V FIXTURE part and k_v 0.8 (limit 520 V): outer 800 + 50 = 850 V, margin −330 V, FAIL; inner 400 + 40 + 50 =
    490 V, margin +30 V, PASS."""
    _need_2_19()
    s = stack
    ids = load_api(s, only=[LOW])
    rev, _ = design(s, TT11, TSW)
    operate(s, rev, values("inv.ttype3l.stage") + [
        param(INV, "inv.ttype3l.stage.k_v_block", "DESIGN_WIDE", v(K_V, ""), behaviour="CONSTRAINT")])
    outer, inner = selected(s, rev, "ttype.tc04_outer"), selected(s, rev, "TC-04")
    assert (outer, inner) == (at("S1", "S4"), at("S2", "S3"))
    for p in PHASES:
        for sw in TSW:
            assign(s, rev, f"{INV}/leg[{p}]/{sw}", ids[LOW])
    res = results(s, run(s, rev)["id"])["results"]
    got = {r["stage_path"]: (r["constraint_key"], r["result"], round(r["margin"], 9))
           for r in res if r["constraint_key"] in ("TC-04", "ttype.tc04_outer")}
    want = {p: ("ttype.tc04_outer", "FAIL", round(650 * K_V - (V_HI + V_OS), 9)) for p in outer}
    want |= {p: ("TC-04", "PASS", round(650 * K_V - (V_HI / 2 + DV + V_OS), 9)) for p in inner}
    assert got == want


def test_ttype_1_0_0_still_has_no_tc04(stack):
    """The published 1.0.0 (topo.inverters 2.18.0) is unchanged: TC-04 is not a rule of it (S4VAR-N-02 option 1)."""
    s = stack
    rev, _ = design(s, "inv.ttype3l/common_emitter@1.0.0", TSW)
    r = instantiate(s, rev, "TC-04", 404)
    assert r.json()["code"] == "RESOURCE_NOT_FOUND"


def test_npc_and_2l_rules_select_the_same_positions_as_before(stack):
    """Acceptance 1: rules without a slot key select as on main — NPC TC-04 on the 12 switches (4 per leg), the 2L TC-03
    on the 6 switches."""
    from .test_s4topo_api import CFG
    s = stack
    rev = root(s)
    stage(s, rev, INV, "inv.npc3l/diode_clamped@1.2.0", CFG)
    assert selected(s, rev, "TC-04") == at("S1", "S2", "S3", "S4")
    assert selected(s, rev, "npc.tc04_clamp") == at("Dc1", "Dc2")
    rev2 = root(s)
    stage(s, rev2, INV, "inv.vsi2l/3w@1.14.0", {"PHASE": list(PHASES), "reverse_path_impl": "CO_PACKED_DIODE"})
    assert selected(s, rev2, "TC-03") == at("S_hi", "S_lo")


# ================================================================== KB-3 / OI-152: current and the freeze
def _allocation(s, rev):
    (a,) = s.call("GET", f"/revisions/{rev}/allocations", 200)["items"]
    return a


def _staleness(s, run_id):
    return s.call("GET", f"/runs/{run_id}", 200)["staleness"]


def test_kb3_a_run_with_a_stale_result_is_not_current_and_the_freeze_does_not_accept_it(stack, monkeypatch):
    """The PR-S4QC-006 sequence: the allocation is deleted and saved again (a new constraint instance of the same rule,
    so the input snapshot and the plan hash are as before). The earlier run's rule result is stale, so the run is not
    current (GET /runs/{id}, GET /impact), and a WORKING freeze names it with run_current false. A run without
    fingerprints and a FAILED run keep the run-level answer (both current: their hashes still equal the revision's)."""
    from peep.analysis import impact
    from peep.analysis import runs as wp5_runs

    from .test_s3plan_api import _or_design
    s = stack
    rev = _or_design(s)
    with monkeypatch.context() as mp:
        mp.setattr(impact, "record_run_inputs", lambda *a, **kw: 0)
        bare = run(s, rev)                                             # stored as before S3-IMP: no fingerprints
    real = wp5_runs.execute_methods

    def failing(*a, **kw):
        out, find, _, fids = real(*a, **kw)
        return out, find, "FIXTURE: forced failure (S4-FIX KB-3)", fids
    with monkeypatch.context() as mp:
        mp.setattr(wp5_runs, "execute_methods", failing)
        failed = run(s, rev)
    assert failed["status"] == "FAILED"
    good = run(s, rev)
    assert good["status"] != "FAILED"
    assert _staleness(s, good["id"])["current"] is True
    a = _allocation(s, rev)
    s.call("DELETE", f"/revisions/{rev}/allocations/{a['id']}", 204)
    assert _staleness(s, good["id"])["current"] is False               # the instance is gone
    spec = {k: a[k] for k in ("requirement", "kind", "stage_path", "constraint_key", "input_definition", "input_bind")}
    s.call("POST", f"/revisions/{rev}/allocations", 201, json=spec)
    st = _staleness(s, good["id"])
    assert (st["current"], st["stale_constraint_results"]) == (False, 1)
    rep = {r["run_id"]: r for r in s.call("GET", f"/revisions/{rev}/impact", 200)["runs"]}
    assert rep[good["id"]]["current"] is False and len(rep[good["id"]]["stale_constraint_results"]) == 1
    # KB-3: the run without fingerprints and the FAILED run keep the run-level answer
    assert (rep[bare["id"]]["current"], rep[bare["id"]]["fingerprinted"]) == (True, False)
    assert rep[failed["id"]]["current"] is True and rep[failed["id"]]["status"] == "FAILED"
    assert _staleness(s, bare["id"])["current"] is True
    # the WORKING freeze names the latest run as not current: assessment UNKNOWN, and P7 says why
    s.call("POST", f"/revisions/{rev}:submit", 200)
    fz = freeze(s, rev)
    assert (fz["run_id"], fz["run_current"], fz["assessment"]) == (good["id"], False, "UNKNOWN")
    assert f"latest run {good['id']} is stale" in fz["assessment_basis"]
    (p7,) = [p for p in fz["preconditions"] if p["precondition"] == "P7"]
    assert p7["passed"] is False and any("TC-91" in f and "stale" in f for f in p7["findings"]), p7


def test_kb3_a_new_run_after_the_resave_is_current_again(stack):
    from .test_s3plan_api import _or_design
    s = stack
    rev = _or_design(s)
    first = run(s, rev)
    a = _allocation(s, rev)
    s.call("DELETE", f"/revisions/{rev}/allocations/{a['id']}", 204)
    spec = {k: a[k] for k in ("requirement", "kind", "stage_path", "constraint_key", "input_definition", "input_bind")}
    s.call("POST", f"/revisions/{rev}/allocations", 201, json=spec)
    second = run(s, rev)
    assert _staleness(s, first["id"])["current"] is False
    st = _staleness(s, second["id"])
    assert (st["current"], st["stale_constraint_results"], st["stale_outputs"]) == (True, 0, 0)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    fz = freeze(s, rev)
    assert (fz["run_id"], fz["run_current"]) == (second["id"], True)


# ================================================================== F3 / OI-153: two parameter packages pinned
def _pinned_packages(database, rev) -> set[str]:
    with psycopg.connect(database) as conn:
        return {r[0] for r in conn.execute(
            "SELECT p.package_id FROM wp2.lockfile_package_pin l JOIN wp2.package_version p ON p.id = l.package_version_id "
            "WHERE l.design_revision_id = %s", (rev,)).fetchall()}


@pytest.mark.parametrize("object_rule_first", [False, True], ids=["allocation_only", "object_rule_first"])
def test_oi153_an_allocation_pins_the_package_of_every_definition_its_rules_read(stack, database, object_rule_first):
    """Q3 (a): the rule kb.pins reads port.ac_3ph.f_out (params.magnetics 1.0.0) and port.ac_3ph.v_ll_rms_required
    (params.core); nothing else of the design reads a parameter package (no value entered, no method resolved), so
    after the allocation both packages are in lockfile section A because the allocation pinned them. With
    ``object_rule_first`` an OBJECT rule instance reading the magnetics definition exists before the allocation (it pins
    nothing itself): the pin loop then sees the magnetics key first at both of its calls, so a loop that pins only the
    first definition (R13) or skips it (R12) leaves one package out."""
    from .test_s3plan_api import REQ_M
    s = stack
    rev = kb_design(s)
    if object_rule_first:
        assert selected(s, rev, "kb.reads_f_out") == at("S1")
    assert not _pinned_packages(database, rev) & {"params.core", "params.magnetics"}
    assert s.client.post(f"/api/v1/revisions/{rev}/requirements", json=REQ_M).status_code == 201
    r = s.client.post(f"/api/v1/revisions/{rev}/allocations", json={
        "requirement": REQ_M["key"], "kind": "DIRECT", "stage_path": INV, "constraint_key": "kb.pins",
        "input_definition": "port.ac_3ph.v_ll_rms_required", "input_bind": "self:AC_OUT"})
    assert r.status_code == 201, r.text
    assert {"params.core", "params.magnetics"} <= _pinned_packages(database, rev)


# ================================================================== KB-4 / OI-156: index domain of NOT_CONNECTED
def _indexed_terminals(database, rev) -> list[str]:
    """Every indexed terminal position of the revision (object path + terminal name), read from the structure."""
    with psycopg.connect(database) as conn:
        return sorted(f"{o}.{t}" for o, t in conn.execute(
            "SELECT o.path, t.name FROM wp4a.design_object o JOIN wp4a.terminal_def t ON t.object_type_id = o.object_type_id "
            "WHERE o.design_revision_id = %s AND t.index_domain_id IS NOT NULL", (rev,)).fetchall())


def _nc(s, rev, path):
    return s.client.post(f"/api/v1/revisions/{rev}/not-connected", json={"terminal_path": path, "reason": "FIXTURE"})


@pytest.mark.parametrize("topology", ["inv.vsi2l/3w@1.12.0", "inv.vsi2l/3w@1.13.0", "inv.vsi2l/3w@1.14.0"])
def test_kb4_an_index_outside_the_domain_is_path_not_found_at_every_index_position(stack, database, topology):
    """Q4 (a): every indexed terminal of the design (the system root's AC, the stage's AC and, from 1.14.0, l_out.A and
    l_out.B) refuses D (no such phase) and a (the case differs) with PATH_NOT_FOUND and stores nothing; a valid index
    gets the answer it got before (201, or BINDING_EXISTS for a terminal in a net)."""
    s = stack
    rev = root(s)
    stage(s, rev, INV, topology, {"PHASE": list(PHASES), "reverse_path_impl": "CO_PACKED_DIODE"})
    terms = _indexed_terminals(database, rev)
    want = {"sys.AC", f"{INV}.AC"} | ({f"{INV}/l_out.A", f"{INV}/l_out.B"} if topology.endswith("1.14.0") else set())
    assert set(terms) == want
    for t in terms:
        for bad in ("D", "a", "A,B"):
            body = problem(_nc(s, rev, f"{t}[{bad}]"), 404, "PATH_NOT_FOUND")
            assert body["details"]["element_path"] == f"{t}[{bad}]"
    assert s.call("GET", f"/revisions/{rev}/not-connected", 200) == []
    for t in terms:
        r = _nc(s, rev, f"{t}[B]")
        assert r.status_code in (201, 409), r.text
        if r.status_code == 409:
            assert r.json()["code"] == "BINDING_EXISTS"


def test_kb4_a_value_of_another_stage_domain_is_refused(stack, database):
    """KB-4: a second stage whose PHASE domain is U, V, W. U is valid on its terminals and refused on the first stage's
    (A, B, C) and on the system root's (package default A, B, C): the check reads the domain of the terminal's own
    stage, never a value some other domain of the design has."""
    s = stack
    rev = root(s)
    second = "sys/inverter[2]"
    stage(s, rev, INV, "inv.vsi2l/3w@1.12.0", {"PHASE": list(PHASES), "reverse_path_impl": "CO_PACKED_DIODE"})
    stage(s, rev, second, "inv.vsi2l/3w@1.12.0", {"PHASE": ["U", "V", "W"], "reverse_path_impl": "CO_PACKED_DIODE"})
    problem(_nc(s, rev, f"{INV}.AC[U]"), 404, "PATH_NOT_FOUND")
    problem(_nc(s, rev, "sys.AC[U]"), 404, "PATH_NOT_FOUND")
    problem(_nc(s, rev, f"{second}.AC[A]"), 404, "PATH_NOT_FOUND")
    for t in (f"{second}.AC[U]", f"{INV}.AC[A]"):
        r = _nc(s, rev, t)
        assert r.status_code in (201, 409) and (r.status_code == 201 or r.json()["code"] == "BINDING_EXISTS"), r.text


# ================================================================== KB-6 / SG-7: a_cu of the same binding and context
def test_kb6_the_winding_check_takes_a_cu_from_the_same_binding_and_context_only():
    """KB-6 (Q6 a): the copper area is the output named ``a_cu`` of the binding that designed the turns, in the same
    context. No shipped design has two bindings with an ``a_cu`` output, so the binding half is shown on the function
    the selection service calls, with FIXTURE outputs; the context half also through the API below."""
    from peep.components.selection import winding_check
    slot, target = "sys/inverter[1]/l_core_1", "sys/inverter[1]/l_out"
    mine, other = "sys/inverter[1]::OUTPUT_INDUCTOR_DESIGN", "sys/inverter[2]::OUTPUT_INDUCTOR_DESIGN"

    def out(b, name, d, ck, val, path="sys/inverter[1]"):
        return {"binding_key": b, "output": name, "definition": d, "context_key": ck, "value": val,
                "element_path": path}
    outputs = [out(other, "a_cu", "x.other.a_cu", "E/OP1", 9.0, "sys/inverter[2]"),      # another binding first
               out(mine, "a_cu", "x.mine.a_cu", "E/OP2", 7.0),                               # another context
               out(mine, "ap_req", "x.mine.ap_req", "E/OP1", 3.0),                           # another output name
               out(mine, "a_cu", "x.mine.a_cu", "E/OP1", 5.0),
               out(mine, "c1_n", "pos.core_candidate.n_turns", "E/OP1", 29.0, slot)]
    bindings = {"pos.inductor.n_turns@" + target: {"qty": {"value": 29.0}},
                "pos.inductor.a_cu@" + target: {"qty": {"value": 5.0}}}
    w = winding_check(target, slot, outputs, bindings)
    assert w["per_context"]["E/OP1"]["designed_a_cu"] == 5.0 and w["fits"] is True
    assert w["matching_contexts"] == ["E/OP1"]


def test_kb6_the_designed_copper_area_of_each_context_is_that_contexts_g10_output(stack):
    """Through the API: the S3-SEL core search on the S3-INT reference inverter. For each candidate core and each
    operating context, ``designed_a_cu`` equals the a_cu that G-10 (mag.inductor_design) gives in that context in a
    design run, and the reference's a_cu differs between contexts, so a value taken from another context would show."""
    from .test_s3int_api import CAND, L_OUT, MAG_RULE, reference
    from .test_s3sel_api import CORE_L, FLUX, IND_LOSS, load_variants
    s = stack
    rev, ids = reference(s)
    design_run = run(s, rev)
    a_cu = {o["context_key"]: o["value"] for o in results(s, design_run["id"])["method_outputs"]
            if o["output"] == "a_cu" and o["binding_key"].endswith("::OUTPUT_INDUCTOR_DESIGN")}
    assert len(a_cu) == 5 and len(set(a_cu.values())) > 1, a_cu
    var = load_variants(s, only=[CORE_L])
    cands = [ids["FIX-CORE-C"], var[CORE_L]]
    req = {"positions": [L_OUT], "scratch_positions": CAND, "candidates": cands, "criteria": [MAG_RULE],
           "objectives": [IND_LOSS, FLUX]}
    out = s.call("POST", f"/revisions/{rev}/selections", 201, json=req, headers={"Idempotency-Key": "kb6"})
    doc = s.call("GET", f"/selections/{out['id']}", 200)["document"]
    for c in doc["candidates"]:
        per = c["winding_check"]["per_context"]
        assert set(per) == set(a_cu)
        assert {ck: x["designed_a_cu"] for ck, x in per.items()} == pytest.approx(a_cu, rel=1e-12)
