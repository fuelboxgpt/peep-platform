"""S4-LOUT through HTTP against PostgreSQL: the output inductor ``l_out`` connected into the AC path in topology
inv.vsi2l/3w 1.14.0 (topo.inverters 2.14.0; DR-076, PROPOSED; owner answers Q1–Q3 (a) of 2026-12-11).

One shared test per known bug type of ``tasks/S4-LOUT/TASK_BRIEF.md`` §4 (KB-2…KB-8; KB-1 is in
``tests/contracts/test_s4lout_packages.py``), plus the API boundaries of probe P6.

FIXTURE data only: the S3-INT reference inverter (``tests/db/test_s3int_api.py::reference``: the IGBT module and cores
of ``packages/components/fixture_devices.json``, the D.14.2 thermal data, the G-09…G-11 worksheet example), built once
on 1.13.0 and once on 1.14.0 with the same values. No expected number here comes from a kernel: the two topology
revisions are compared with each other.
"""

from __future__ import annotations

import copy
import uuid

import psycopg
import pytest

from peep.knowledge.loader import load_file

from .api_support import FIX, PACKAGES, Stack, problem
from .test_api import element
from .test_s2rel_api import freeze
from .test_s2runb_api import declare_thermal_nc, param, results, run, v
from .test_s3comp_api import IGBT, load_api
from .test_s3env_api import gen_points, generate, rng
from .test_s3int_api import CAND, CORES, L_OUT, MAG_RULE, MAGS, reference
from .test_s3int_api import ENVELOPE as ENVELOPE_CHOICE
from .test_s3plan_api import STAGE, design, op, publish, put

pytestmark = pytest.mark.db
INV113 = "inv.vsi2l/3w@1.13.0"                                  # topo.inverters@2.13.0 (S3-ST)
INV114 = "inv.vsi2l/3w@1.14.0"                                  # topo.inverters@2.14.0 (S4-LOUT, DR-076)
FLUX_RULE = "mag.flux_limit"
PHASES = ("A", "B", "C")
L_TERMS = [f"{L_OUT}.{t}[{p}]" for t in ("A", "B") for p in PHASES]
SWITCH_DEF = "net.switching.dv_dt_max"


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


# ------------------------------------------------------------------ helpers
def memberships(database, rev):
    """{terminal path: [path of every live net it is a member of]} of the revision (superuser read; the API exposes no
    membership list)."""
    out: dict[str, list[str]] = {}
    with psycopg.connect(database) as c:
        for net, term in c.execute(
                "SELECT n.net_path, o.path || '.' || t.name || CASE WHEN m.terminal_index = '' THEN '' "
                "ELSE '[' || m.terminal_index || ']' END FROM wp4a.net_membership m "
                "JOIN wp4a.net_instance n ON n.id = m.net_instance_id JOIN wp4a.design_object o ON o.id = m.design_object_id "
                "JOIN wp4a.terminal_def t ON t.id = m.terminal_def_id WHERE n.design_revision_id = %s "
                "AND n.merged_into IS NULL", (rev,)).fetchall():
            out.setdefault(term, []).append(net)
    return out


def net_members(database, rev):
    """{net path: {terminal path}} of the live nets."""
    nets: dict[str, set[str]] = {}
    for term, ns in memberships(database, rev).items():
        for n in ns:
            nets.setdefault(n, set()).add(term)
    return nets


def validate(s, rev):
    return s.call("POST", f"/revisions/{rev}/structure:validate", 200)["findings"]


def at_l_out(findings, code="CV-02"):
    return sorted(f["element_path"] for f in findings if f["code"] == code and f["element_path"]
                  and f["element_path"].startswith(L_OUT + "."))


def bind_ac(s, rev, status=201):
    return s.call("POST", f"/revisions/{rev}/port-bindings", status,
                  json={"port_a": element(s, rev, "sys:AC_OUT")["id"], "port_b": element(s, rev, f"{STAGE}:AC_OUT")["id"]})


def pair(s):
    """The S3-INT reference inverter on 1.13.0 and on 1.14.0 in one tenant (the library loaded once), the six switch-case
    terminals declared NOT_CONNECTED on both (the S3 Q-7 check) and the flux-limit rule instantiated on both."""
    ids = load_api(s, only=[IGBT, *CORES])
    revs = {}
    for inv in (INV113, INV114):
        rev, _ = reference(s, inv=inv, ids=ids)
        declare_thermal_nc(s, rev)
        s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": STAGE, "constraint_key": FLUX_RULE})
        revs[inv] = rev
    return revs, ids


def by_point(s, rev):
    """{context key: comparable point identity}: the named point by name, a generated point by its coordinates."""
    out = {op("OP1"): "OP1"}
    for k_, coords in gen_points(s, rev).items():
        out[k_] = tuple(sorted(coords.items()))
    return out


def comparable(s, rev, run_id):
    """Method outputs {(analysis, output, element path, point): (value, status, method)} and rule results
    {(rule, stage path, point): (result, margin, severity, code)} of a run, keyed independently of the revision."""
    where = by_point(s, rev)
    res = results(s, run_id)
    links = s.call("GET", f"/runs/{run_id}/evidence", 200)["links"]
    path = {(k_["binding_key"], k_["output"]): k_["element_path"] for k_ in links if k_["target_kind"] == "METHOD_OUTPUT"}
    outs = {(o["binding_key"].split("::")[1], o["output"], path.get((o["binding_key"], o["output"])),
             where[o["context_key"]]): (o["value"], o["status"], o["method"]) for o in res["method_outputs"]}
    rules = {(r["constraint_key"], r["stage_path"], where.get(r["context_key"], r["context_key"])):
             (r["result"], r["margin"], r["severity"], r.get("code")) for r in res["results"]}
    return outs, rules


# ================================================================== KB-2 / AC-2: every terminal in exactly one net
def test_every_inductor_terminal_is_in_exactly_one_net(stack, database):
    s = stack
    old, new = design(s, inv=INV113), design(s, inv=INV114)
    # 1.14.0: the six per-phase terminals of l_out, each in exactly one net, the stage templates as the package states
    terms = memberships(database, new)
    assert {t: terms.get(t) for t in L_TERMS} == {
        **{f"{L_OUT}.A[{p}]": [f"{STAGE}#MID[{p}]"] for p in PHASES},
        **{f"{L_OUT}.B[{p}]": [f"{STAGE}#OUT[{p}]"] for p in PHASES}}
    nets = net_members(database, new)
    for p in PHASES:
        # MID[p]: the stage template (leg[p].MID, l_out.A[p]) and the leg's own MID template (S_hi.LV, S_lo.HV)
        assert nets[f"{STAGE}#MID[{p}]"] == {f"{STAGE}/leg[{p}].MID", f"{L_OUT}.A[{p}]", f"{STAGE}/leg[{p}]/S_hi.LV",
                                             f"{STAGE}/leg[{p}]/S_lo.HV"}
        assert nets[f"{STAGE}#OUT[{p}]"] == {f"{STAGE}.AC[{p}]", f"{L_OUT}.B[{p}]"}
    domains = {e["path"]: e["type_key"] for e in s.call("GET", f"/revisions/{new}/elements", 200,
                                                        params={"kind": "NET_INSTANCE", "limit": 200})["items"]}
    assert {domains[f"{STAGE}#OUT[{p}]"] for p in PHASES} == {"AC_PHASE"}
    assert {domains[f"{STAGE}#MID[{p}]"] for p in PHASES} == {"SWITCHING_NODE"}
    assert not [t for t, ns in terms.items() if len(ns) != 1]                     # CV-01 holds for every terminal
    f_new = validate(s, new)
    assert at_l_out(f_new) == [] and not [f for f in f_new if f["code"] == "CV-01"]
    assert not [f for f in f_new if f["code"] == "CV-03" and f["severity"] != "INFO"]
    # 1.13.0 unchanged: exactly the two known CV-02 at l_out (un-indexed terminals, in no net)
    f_old = validate(s, old)
    assert at_l_out(f_old) == [f"{L_OUT}.A", f"{L_OUT}.B"]
    assert not [t for t in memberships(database, old) if t.startswith(L_OUT + ".")]


# ================================================================== KB-3: values on the switching node keep their net
def _switching_input(s, version):
    """FIXTURE params.core: the shipped 1.6.0 with net.switching.dv_dt_max as an INPUT that takes DESIGN_WIDE and
    OPERATING_POINT values, so a value can be entered and generated on the switching node (no shipped SWITCHING_NODE
    definition is an INPUT; the S3-ENV review used the same device for a DC rail, ``test_s3env_api._input_net``)."""
    doc = copy.deepcopy(load_file(FIX / "params.core@1.6.0.json"))
    doc["version"], doc["label"] = version, "FIXTURE S4-LOUT: net.switching.dv_dt_max as INPUT"
    (d,) = [x for x in doc["definitions"] if x["key"] == SWITCH_DEF]
    d["behaviour"], d["configurability"], d["contexts"] = "INPUT", "ENTERED", ["DESIGN_WIDE", "OPERATING_POINT"]
    publish(s, doc)


def _at(s, rev, definition):
    return sorted((p["path"], p["context"], p["value"]["value"] if p["value"] else None)
                  for p in s.call("GET", f"/revisions/{rev}/parameters", 200, params={"limit": 200})["items"]
                  if p["definition"] == definition)


def _layers(s, run_id, key_):
    doc = s.call("GET", f"/runs/{run_id}/evidence", 200)["document"]["inputs"]["bindings"]
    return sorted(layer[key_]["qty"]["value"] for ck, layer in doc["__contexts__"].items()
                  if ck != op("OP1") and key_ in layer)


def test_values_on_the_switching_node_keep_their_net(stack, database):
    s = stack
    _switching_input(s, "1.99.76")
    mid = f"{STAGE}#MID[A]"
    got = {}
    for inv in (INV113, INV114):
        rev = design(s, inv=inv)
        before = element(s, rev, mid)["id"]
        put(s, rev, param(mid, SWITCH_DEF, "DESIGN_WIDE", v(5e9, "V/s")))
        spec = {"ranges": {"v_in_min": rng(4e9, 6e9, "V/s", {"definition": SWITCH_DEF, "path": mid})},
                "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min"]}]}
        generate(s, rev, spec)
        bind_ac(s, rev)
        got[inv] = (rev, before)
    rev, before = got[INV114]
    # 1.14.0: the switching node is not on the AC port, so the binding leaves it alone: same net, same path, same value
    assert element(s, rev, mid)["id"] == before
    nets = {e["path"]: e for e in s.call("GET", f"/revisions/{rev}/elements", 200,
                                         params={"kind": "NET_INSTANCE", "limit": 200})["items"]}
    assert nets[mid]["id"] == before and nets[mid]["merged_into"] is None and nets[mid]["type_key"] == "SWITCHING_NODE"
    assert _at(s, rev, SWITCH_DEF) == [(mid, "DESIGN_WIDE", 5e9)]                 # OUT[A] / the outside net carry none
    regen = generate(s, rev, None)
    assert regen["changed"] is False
    assert regen["envelope"]["generation"]["spec"]["ranges"]["v_in_min"]["binds"]["path"] == mid
    assert _layers(s, run(s, rev)["id"], f"{SWITCH_DEF}@{mid}") == [4e9, 6e9]
    # 1.13.0 (unchanged, recorded): the AC terminal sits on the switching node, so the binding renames that net to the
    # outside name; the value follows the net (GC-03), MID[A] stays as an alias of it
    rev, before = got[INV113]
    assert element(s, rev, mid)["id"] == before
    ((path, ctx, val),) = _at(s, rev, SWITCH_DEF)
    assert path != mid and (ctx, val) == ("DESIGN_WIDE", 5e9)


# ================================================================== KB-4 / AC-4: magnetics equal on 1.13.0 and 1.14.0
def test_magnetics_results_equal_on_1_13_and_1_14(stack):
    s = stack
    revs, _ = pair(s)
    runs = {inv: run(s, rev) for inv, rev in revs.items()}
    (o13, r13), (o14, r14) = (comparable(s, revs[inv], runs[inv]["id"]) for inv in (INV113, INV114))
    mag = {k_ for k_ in o13 if k_[0] in (*MAGS, ENVELOPE_CHOICE)}
    assert mag and {k_[0] for k_ in mag} == {*MAGS, ENVELOPE_CHOICE}
    assert {k_: o14.get(k_) for k_ in mag} == {k_: o13[k_] for k_ in mag}         # exact values, statuses, methods
    assert any(k_[2] == L_OUT for k_ in mag)                                      # child:l_out still resolves
    assert o14 == o13                                                             # and every other output too
    for rule in (FLUX_RULE, MAG_RULE):
        a = {k_: x for k_, x in r13.items() if k_[0] == rule}
        assert a and {k_: r14.get(k_) for k_ in a} == a, rule
    assert r14 == r13
    # only the structure findings and the verdict reasons differ
    assert runs[INV113]["assessment"] == "INCOMPLETE" and runs[INV114]["assessment"] == "FEASIBLE"


# ================================================================== KB-5 / AC-5: the AC port joins the output net
def test_binding_the_ac_port_joins_the_output_net(stack, database):
    s = stack
    new, old = design(s, inv=INV114), design(s, inv=INV113)
    for rev in (new, old):
        bind_ac(s, rev)
    terms = memberships(database, new)
    for p in PHASES:
        (outside,) = terms[f"sys.AC[{p}]"]
        members = net_members(database, new)[outside]
        assert members == {f"sys.AC[{p}]", f"{STAGE}.AC[{p}]", f"{L_OUT}.B[{p}]"}, members
        assert f"{STAGE}/leg[{p}].MID" not in members
        assert terms[f"{STAGE}/leg[{p}].MID"] == [f"{STAGE}#MID[{p}]"] == terms[f"{L_OUT}.A[{p}]"]
        assert outside != f"{STAGE}#MID[{p}]"
    f = validate(s, new)
    assert not [x for x in f if x["code"] == "CV-03" and x["severity"] != "INFO"], f
    assert not [x for x in f if x["code"] in ("CV-01", "CV-04", "CV-07")]
    assert at_l_out(f) == []
    assert "sys:AC_OUT" not in {x["element_path"] for x in f if x["code"] == "PORT_UNBOUND"}
    # 1.13.0 (unchanged, recorded): the bridge midpoint is on the outside AC net
    old_terms = memberships(database, old)
    (outside,) = old_terms["sys.AC[A]"]
    assert f"{STAGE}/leg[A].MID" in net_members(database, old)[outside]


# ================================================================== KB-6 / AC-6: a design on 1.13.0 survives the upgrade
def test_design_on_1_13_survives_the_upgrade(database):
    """A tenant with the package set of main before S4-LOUT (no 2.14.0) builds, runs and freezes the reference design on
    1.13.0; then 2.14.0 is published (the upgrade) and the frozen design replays REPRODUCED with the same findings."""
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    before_task = [p for p in PACKAGES if p != "topo.inverters@2.14.0"]
    assert len(before_task) == len(PACKAGES) - 1
    publish(s, *(load_file(FIX / f"{p}.json") for p in before_task))
    rev, _ = reference(s, inv=INV113)
    declare_thermal_nc(s, rev)
    found = validate(s, rev)
    assert at_l_out(found) == [f"{L_OUT}.A", f"{L_OUT}.B"]
    out = run(s, rev)
    assert out["assessment"] == "INCOMPLETE"
    assert sorted(out["assessment_reasons"]) == [
        f"STRUCTURAL FINDING: CV-02 {L_OUT}.{t}: required terminal is in no net and not declared NOT_CONNECTED"
        for t in ("A", "B")]
    stages = s.call("GET", f"/revisions/{rev}/stages", 200)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    lf = s.call("GET", f"/revisions/{rev}/lockfile", 200)
    # the upgrade: the new topology version is published into the same tenant
    publish(s, load_file(FIX / "topo.inverters@2.14.0.json"))
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED", rp
    assert {r["result"] for r in rp["runs"]} == {"REPRODUCED"}
    assert s.call("GET", f"/revisions/{rev}/stages", 200) == stages              # same pinned structure and findings
    assert s.call("GET", f"/revisions/{rev}/lockfile", 200) == lf
    assert ("topo.inverters", "2.13.0") in {(x["package_id"], x["version"]) for x in lf["A"]}
    assert ("topo.inverters", "2.14.0") not in {(x["package_id"], x["version"]) for x in lf["A"]}
    got = s.call("GET", f"/runs/{out['id']}", 200)
    assert (got["assessment"], sorted(got["assessment_reasons"])) == (out["assessment"], sorted(out["assessment_reasons"]))


# ================================================================== KB-7 / AC-7: selection follows the topology version
def test_selection_design_findings_follow_the_topology_version(stack):
    s = stack
    revs, ids = pair(s)
    req = {"positions": [L_OUT], "scratch_positions": CAND, "candidates": [ids[c] for c in CORES],
           "criteria": [MAG_RULE], "objectives": [{"name": "peak_flux", "kind": "OUTPUT_SUM", "sense": "MIN",
                                                   "positions": [CAND[0]], "definitions": ["pos.core_candidate.b_pk"]}]}
    got = {inv: s.call("POST", f"/revisions/{rev}/selections", 201, json=req,
                       headers={"Idempotency-Key": uuid.uuid4().hex}) for inv, rev in revs.items()}

    def l_out_design_findings(c):
        return [w for w in c["warnings"] if w.startswith("DESIGN FINDING") and L_OUT in w]

    def l_out_rejections(c):
        return [r for r in c["rejections"] if r["reason"].startswith("RUN_ASSESSMENT")
                and any(x.startswith("STRUCTURAL FINDING") and L_OUT in x for x in r.get("detail") or [])]

    docs = {inv: s.call("GET", f"/selections/{x['id']}", 200)["document"] for inv, x in got.items()}
    old, new = docs[INV113], docs[INV114]
    assert len(old["candidates"]) == len(new["candidates"]) == 3
    # 1.13.0: the floating l_out is the design's own finding, on every candidate, never a rejection (DR-072 item 4)
    for c in old["candidates"]:
        assert len(l_out_design_findings(c)) == 2 and "CV-02" in l_out_design_findings(c)[0], c["warnings"]
        assert l_out_rejections(c) == []
    # 1.14.0: no candidate carries an l_out design finding
    for c in new["candidates"]:
        assert l_out_design_findings(c) == [] and l_out_rejections(c) == []
        assert not [w for w in c["warnings"] if w.startswith("DESIGN FINDING")], c["warnings"]

    def verdicts(out):
        return {c["component_revision_id"]: (c["outcome"], c["front_rank"], sorted(r["reason"] for r in c["rejections"]),
                                             c["objectives"]) for c in out["candidates"]}
    assert verdicts(got[INV114]) == verdicts(got[INV113])                         # feasible candidates identical
    assert docs[INV114]["front"] == docs[INV113]["front"] == [ids["FIX-CORE-C"]]


# ================================================================== KB-8 / AC-3: the connected design is FEASIBLE
def test_reference_design_on_1_14_is_feasible_without_inductor_reasons(stack):
    s = stack
    ids = load_api(s, only=[IGBT, *CORES])
    out = {}
    for inv in (INV113, INV114):
        rev, _ = reference(s, inv=inv, ids=ids)
        declare_thermal_nc(s, rev)                       # the S3 Q-7 check: switch-case terminals declared not connected
        out[inv] = run(s, rev)
    assert out[INV114]["assessment"] == "FEASIBLE", out[INV114]["assessment_reasons"]
    assert not [r for r in out[INV114]["assessment_reasons"] if "l_out" in r]
    assert not [f for f in out[INV114]["findings"] if "l_out" in f]
    assert out[INV113]["assessment"] == "INCOMPLETE"
    assert sorted(out[INV113]["assessment_reasons"]) == [
        f"STRUCTURAL FINDING: CV-02 {L_OUT}.{t}: required terminal is in no net and not declared NOT_CONNECTED"
        for t in ("A", "B")]


# ================================================================== P6: API boundaries on 1.14.0
def test_api_boundaries_on_the_connected_topology(stack):
    """P6: a second instantiation at the same slot is BINDING_EXISTS; a connected l_out terminal cannot be declared
    NOT_CONNECTED (PR-UI02-016: BINDING_EXISTS); the un-indexed 1.13.0 form of the path is TERMINAL_NOT_FOUND."""
    from .test_api import F_S1
    from .test_api import key as idem
    s = stack
    rev = design(s, inv=INV114)
    problem(s.client.post(f"/api/v1/revisions/{rev}/stages", headers=idem(),
                          json={"stage_path": STAGE, "topology": INV114, "configuration": F_S1}), 409, "BINDING_EXISTS")
    for t in (f"{L_OUT}.A[A]", f"{L_OUT}.B[C]"):
        body = problem(s.client.post(f"/api/v1/revisions/{rev}/not-connected", json={"terminal_path": t, "reason": "x"}),
                       409, "BINDING_EXISTS")
        assert body["details"]["element_path"] == t
    problem(s.client.post(f"/api/v1/revisions/{rev}/not-connected", json={"terminal_path": f"{L_OUT}.A", "reason": "x"}),
            404, "TERMINAL_NOT_FOUND")
    assert s.call("GET", f"/revisions/{rev}/not-connected", 200) == []
