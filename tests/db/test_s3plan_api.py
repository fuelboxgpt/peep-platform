"""S3-PLAN and S3-METH-A through HTTP against PostgreSQL (tasks/S3-PLAN/TASK_PACKET.md acceptance 1–6; DR-065).

Several methods of one revision run in dependency order (D.11.2), an undeclared cycle is refused, status propagates
per D.11.3 (OI-066), the governing context is that of the deciding branch (OI-064), every worksheet vector of G-01…G-04
passes through an API run, and a frozen revision replays with identical hashes — one stored in the S2 plan format too.

FIXTURE data only: operating values, ESR, source inductance and the test packages published here are this test's own;
methods, definitions and analysis bindings come from the shipped FIXTURE packages. Expected numbers are the worksheet
golden values (``worksheets/``) or computed from the worksheet reference implementation.
"""

import copy
import json
import math
import sys
import uuid
from pathlib import Path

import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.knowledge.loader import load_file, publish_package

from .api_support import FIX, Stack, problem
from .test_api import DCL, F_S1, draft, element, key
from .test_s2meth_api import analyses, plan, resolve
from .test_s2rel_api import freeze, tamper
from .test_s2runb_api import declare_thermal_nc, param, results, run, v
from .test_s2runb_api import setup as s2_setup

pytestmark = pytest.mark.db
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worksheets"))
import peep_methods as pm  # worksheet reference implementation (golden vectors)

INV14, DCL11 = "inv.vsi2l/3w@1.4.0", "dcl/2w@1.1.0"          # topo.inverters@2.5.0, topo.dclinks@1.1.0 (S3-METH-A)
STAGE, LINK = "sys/inverter[1]", "sys/dclink[1]"
AC, DC = f"{STAGE}:AC_OUT", f"{STAGE}:DC_IN"
ENV = "ENV-S3"
CHAIN = ("AC_LINE_CURRENT", "MODULATION_INDEX", "DC_LINK_RIPPLE_CURRENT", "DC_LINK_ESR_LOSS")
# S2-ST software (commit 7eb14de, planner 1.1.0, evaluator 1.0.0), run of the S2 reference design
# (tests/db/test_s2runb_api.py::setup with its defaults): the hashes that software stored
S2_GOLDEN = {"plan_hash": "a5d79c2f6f54b78159aaf499aa2a4753ad5490f1eb2b4eb47902135411c93986",
             "input_snapshot_hash": "bb902f4021dd78b798659f4f2736a5ad417a727a63bc52cedda6950daac738e8",
             "output_hash": "d3ee97649abadb2bd7db8da09e8ba3b6c3965136d4ffb168460826467fb093cf"}


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def k(analysis, stage=STAGE):
    return f"{stage}::{analysis}"


def op(name):
    return f"{ENV}/{name}"


def assumed(path, definition, context, value):
    """A DERIVED quantity entered as an ASSUMED value with an override reason (N-13): no method gives it here."""
    return param(path, definition, context, value, configurability="NOT_SETTABLE", behaviour="DERIVED") | {
        "status": "ASSUMED", "override_reason": "FIXTURE: assumed for this test, no method is planned for it"}


def design(s, points=("OP1",), inv=INV14, dcl=DCL11):
    _, rev = draft(s)
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=key(),
           json={"stage_path": STAGE, "topology": inv, "configuration": F_S1})
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=key(),
           json={"stage_path": LINK, "topology": dcl, "configuration": {}})
    s.call("POST", f"/revisions/{rev}/port-bindings", 201,
           json={"port_a": element(s, rev, f"{LINK}:DC_2W")["id"], "port_b": element(s, rev, DC)["id"]})
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("POST", f"/revisions/{rev}/envelopes", 201, json={"key": ENV, "variables": {},
                                                             "named_points": {p: {} for p in points}})
    return rev


def put(s, rev, *values, status=200):
    r = s.client.put(f"/api/v1/revisions/{rev}/parameters", json={"values": list(values)})
    assert r.status_code == status, r.text
    return r


def planned(s, rev, *analysis_keys):
    plan(s, rev, *analysis_keys)
    for a in analysis_keys:
        assert resolve(s, rev, a).status_code == 200, a


def outputs(s, run_id):
    """{(analysis key, output name, context): row}"""
    return {(o["binding_key"].split("::")[1], o["output"], o["context_key"].split("/")[-1]): o
            for o in results(s, run_id)["method_outputs"]}


def plan_of(s, run_id):
    return s.call("GET", f"/runs/{run_id}/evidence", 200)["document"]["plan"]


def publish(s, *packages):
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        for pkg in packages:
            publish_package(u, pkg, publisher=s.identity.user_id, tenant_id=s.tenant)


def method_copy(method, new_key, *, inputs=None, outputs_=None, **fields):
    """FIXTURE: the shipped manifest of ``method`` under another key, with other definitions / binds on its inputs
    and outputs (name -> (definition, bind)); the kernel and its vectors are unchanged."""
    for f in sorted(FIX.glob("methods.*.json")):
        for m in load_file(f)["methods"]:
            if m["method"] == method:
                m = copy.deepcopy(m)
                m["method"] = new_key
                for side, change in (("inputs", inputs or {}), ("outputs", outputs_ or {})):
                    for io in m[side]:
                        if io["name"] in change:
                            io["definition"], io["bind"] = change[io["name"]]
                return m | fields
    raise AssertionError(method)


def fixture_packages(tag, methods, bindings, *, version, constraints=()):
    """FIXTURE test packages: a METHOD package with ``methods`` and a topo.inverters version (topology revision
    ``version``) whose analysis bindings are ``bindings`` (analysis key -> method key)."""
    meth = {"package": f"test.methods_{tag}", "version": "1.0.0", "package_type": "METHOD", "change_class": "MINOR",
            "label": f"FIXTURE test package (S3-PLAN {tag})", "requires": [{"package_id": "params.core", "version": "1.3.0"}],
            "methods": methods}
    topo = copy.deepcopy(load_file(FIX / "topo.inverters@2.5.0.json"))
    topo["version"], topo["label"] = f"2.8.{version}", f"FIXTURE test package (S3-PLAN {tag})"
    t = topo["topologies"][0]
    t["revision"] = f"1.8.{version}"
    t["method_bindings"] = [{"analysis": a, "required": False, "candidates": [{"method": m}]} for a, m in bindings.items()]
    t["constraints"] = list(t["constraints"]) + list(constraints)
    return ([meth] if methods else []) + [topo], f"inv.vsi2l/3w@1.8.{version}"


def chain_values(pf=0.95, v_dc=750.0, esr_mohm=15.0, point="OP1"):
    """100 kW, 415 V, PF 0.95; V_dc 750 V (AS-02, entered as ASSUMED: no DC-source method is planned); FIXTURE ESR;
    SPWM (entered with the point OP1; other designs add ``SPWM``)."""
    vals = [param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(100, "kW")),
            param(AC, "port.ac_3ph.v_ll_rms", "DESIGN_WIDE", v(415)),
            param(DC, "port.dc_bus.esr", "DESIGN_WIDE", v(esr_mohm, "mohm")),
            assumed(DC, "port.dc_bus.v_dc", op(point), v(v_dc))]
    if pf is not None:
        vals.append(param(AC, "port.ac_3ph.pf", op(point), v(pf, "")))
    if point == "OP1":
        vals.append(SPWM)
    return vals


#: the ripple closed form is SPWM: the stage's modulation is a required input (PR-S3LOSS-001)
SPWM = param(STAGE, "inv.vsi2l.stage.modulation", "DESIGN_WIDE", {"form": "ENUM", "value": "SPWM"},
             configurability="SELECTABLE")


# ================================================================== acceptance 1 and 4: dependency order, chained example
REVERSED = {"A1_ESR_LOSS": "cap.esr_loss", "A2_RIPPLE": "ripple.dc_current_2l", "A3_MOD_INDEX": "mod.index",
            "A4_LINE_CURRENT": "ac.three_phase_current"}


@pytest.mark.parametrize("names", [CHAIN, tuple(sorted(REVERSED, reverse=True))], ids=["shipped keys", "keys fully reversed"])
def test_the_chain_runs_in_dependency_order_and_gives_the_worksheet_values(stack, names):
    """Acceptance 1 and 4. D.11.2: "order = topological_sort(condensed_graph)". The binding keys sort against the
    dependency (shipped: ESR loss and ripple sort before the modulation index they need; second case: every key
    sorts before the method it depends on), so the S2 binding-key order would leave the chain UNKNOWN_INPUT."""
    s = stack
    inv = INV14
    if names != CHAIN:
        packages, inv = fixture_packages("reversed_keys", [], REVERSED, version=1)
        publish(s, *packages)
    rev = design(s, inv=inv)
    put(s, rev, *chain_values())
    planned(s, rev, *(k(a) for a in names))
    out = run(s, rev)
    current, mod, ripple, esr = names
    assert sorted(names) != list(names)                                       # the keys do sort against the dependency
    doc = plan_of(s, out["id"])
    assert doc["plan_version"] == 2
    assert [(m["binding_key"], m["depends_on"]) for m in doc["methods"]] == [
        (k(a), deps) for a, deps in sorted([(current, []), (mod, [])]) + [
            (ripple, sorted([k(current), k(mod)])), (esr, [k(ripple)])]]
    assert out["runtime_manifest"]["planner"] == "2.1.0" and out["runtime_manifest"]["plan_version"] == 2
    o = outputs(s, out["id"])
    got = {a: o[(a, n, "OP1")] for a, n in ((current, "i_l"), (mod, "m"), (ripple, "i_c_rms"), (esr, "p_esr"))}
    assert {x["status"] for x in got.values()} == {"OK"}, got
    assert [x["unit"] for x in got.values()] == ["A", "", "A", "W"]
    i, m, ic, p = (got[a]["value"] for a in names)
    # the worksheet example (G-01, G-04, G-03): 146.44 A, m 0.9036, 82.75 A, 102.7 W
    assert (round(i, 2), round(m, 4), round(ic, 2), round(p, 1)) == (146.44, 0.9036, 82.75, 102.7)
    i_ref, m_ref = pm.three_phase_line_current(100e3, 415, 0.95), pm.modulation_index(415, 750)
    ic_ref = pm.dclink_cap_rms_2l_spwm(i_ref, m_ref, math.acos(0.95))
    assert (i, m, ic, p) == pytest.approx((i_ref, m_ref, ic_ref, pm.esr_loss(ic_ref, 15e-3)), rel=1e-12)
    assert ic == pytest.approx(pm.dclink_cap_rms_numeric(i_ref, m_ref, math.acos(0.95), n_theta=3600), rel=0.01)
    assert not [f for f in out["findings"] if "UNKNOWN_INPUT" in f]
    # the same revision and inputs give the same hashes, whatever order the analyses were planned in
    again = run(s, rev)
    assert (again["plan_hash"], again["output_hash"]) == (out["plan_hash"], out["output_hash"]) and again["id"] != out["id"]


def test_methods_without_a_dependency_run_in_binding_key_order_and_the_plan_hash_covers_the_order(stack):
    s = stack
    rev = design(s)
    put(s, rev, *chain_values())
    planned(s, rev, k("AC_POWER"), k("AC_LINE_CURRENT"), k("MODULATION_INDEX"))
    a = run(s, rev)
    assert [m["binding_key"] for m in plan_of(s, a["id"])["methods"]] == [
        k("AC_LINE_CURRENT"), k("AC_POWER"), k("MODULATION_INDEX")]
    # one more method that depends on two of them: a new plan, so the earlier run is stale
    planned(s, rev, k("AC_POWER"), k("AC_LINE_CURRENT"), k("MODULATION_INDEX"), k("DC_LINK_RIPPLE_CURRENT"))
    b = run(s, rev)
    assert b["plan_hash"] != a["plan_hash"]
    assert plan_of(s, b["id"])["methods"][-1]["depends_on"] == [k("AC_LINE_CURRENT"), k("MODULATION_INDEX")]


# ================================================================== acceptance 2: an undeclared cycle is refused
def _loop_packages(version, extra=None):
    """Two FIXTURE methods (the eff.chain kernel under other keys) that read each other's output, and a third one that
    produces the same binding as the first (``extra``)."""
    eta_in = ("port.dc_bus.eta_chain_in", "port:DC_IN")
    a = method_copy("eff.chain", "test.loop_a", inputs={"eta_in": ("inv.vsi2l.stage.eta", "self"), "eta_stage": eta_in},
                    outputs_={"eta_chain": ("inv.vsi2l.stage.m", "self")})
    b = method_copy("eff.chain", "test.loop_b", inputs={"eta_in": ("inv.vsi2l.stage.m", "self"), "eta_stage": eta_in},
                    outputs_={"eta_chain": ("inv.vsi2l.stage.eta", "self")})
    c = method_copy("eff.chain", "test.same_output", inputs={"eta_in": eta_in, "eta_stage": eta_in},
                    outputs_={"eta_chain": ("inv.vsi2l.stage.m", "self")})
    return fixture_packages(f"loop{version}", [a, b, c], {"LOOP_A": "test.loop_a", "LOOP_B": "test.loop_b",
                                                           "SAME_OUTPUT": "test.same_output"} | (extra or {}),
                            version=version)


def _rows(database, rev):
    with psycopg.connect(database) as c:
        return {t: c.execute(f"SELECT count(*) FROM {t} WHERE design_revision_id = %s", (rev,)).fetchone()[0]
                for t in ("wp5.calculation_run", "wp5.run_output", "wp5.constraint_result", "wp2.evidence",
                          "wp2.evidence_link", "wp2.assessment_record")}


def test_an_undeclared_cycle_is_refused_with_dependency_cycle_and_nothing_is_written(stack, database):
    """Acceptance 2. D.11.2: "if not all(n.coupling_declared(c.group_id) for n in c): raise DEPENDENCY_CYCLE(c)"."""
    s = stack
    packages, inv = _loop_packages(2)
    publish(s, *packages)
    rev = design(s, inv=inv)
    put(s, rev, param(DC, "port.dc_bus.eta_chain_in", "DESIGN_WIDE", v(0.97, "")))
    planned(s, rev, k("LOOP_A"), k("LOOP_B"))
    before = _rows(database, rev)
    idem = uuid.uuid4().hex
    r = s.client.post(f"/api/v1/revisions/{rev}/runs", headers={"Idempotency-Key": idem})
    body = problem(r, 409, "DEPENDENCY_CYCLE")
    assert body["details"]["cycles"] == [{"members": [
        {"binding_key": k("LOOP_A"), "method": "test.loop_a@1.0.0"}, {"binding_key": k("LOOP_B"), "method": "test.loop_b@1.0.0"}]}]
    assert k("LOOP_A") in body["detail"] and k("LOOP_B") in body["detail"] and "Nothing was run" in body["detail"]
    assert _rows(database, rev) == before == dict.fromkeys(before, 0)          # no run, output, result or evidence
    problem(s.client.post(f"/api/v1/revisions/{rev}/runs", headers={"Idempotency-Key": idem}), 409, "DEPENDENCY_CYCLE")
    # the freeze check names the cycle too (P1), so such a plan is never frozen
    s.call("POST", f"/revisions/{rev}:submit", 200)
    f = problem(s.client.post(f"/api/v1/revisions/{rev}:freeze", headers=key(), json={"freeze_class": "WORKING"}),
                409, "FREEZE_POLICY_UNMET")
    assert f["details"]["failed"] == ["P1"] and "DEPENDENCY_CYCLE" in f["detail"] and k("LOOP_B") in f["detail"]


def test_without_the_second_method_the_same_design_runs(stack, database):
    """Positive control of the cycle test: LOOP_A alone has no cycle (its input is then UNKNOWN, never defaulted)."""
    s = stack
    packages, inv = _loop_packages(3)
    publish(s, *packages)
    rev = design(s, inv=inv)
    put(s, rev, param(DC, "port.dc_bus.eta_chain_in", "DESIGN_WIDE", v(0.97, "")))
    planned(s, rev, k("LOOP_A"))
    out = run(s, rev)
    assert out["status"] == "COMPLETED_WITH_FINDINGS" and _rows(database, rev)["wp5.calculation_run"] == 1
    assert outputs(s, out["id"])[("LOOP_A", "eta_chain", "OP1")]["status"] == "UNKNOWN_INPUT"


def test_two_methods_that_produce_the_same_binding_fail_the_run(stack):
    s = stack
    packages, inv = _loop_packages(4)
    publish(s, *packages)
    rev = design(s, inv=inv)
    put(s, rev, param(DC, "port.dc_bus.eta_chain_in", "DESIGN_WIDE", v(0.97, "")))
    planned(s, rev, k("LOOP_A"), k("SAME_OUTPUT"))
    out = run(s, rev)
    assert (out["status"], out["output_hash"], out["assessment"]) == ("FAILED", None, None)
    assert out["findings"][-1] == (f"FAILED: DUPLICATE_QUANTITY_BINDING: inv.vsi2l.stage.m@{STAGE} is an output of "
                                   f"{k('LOOP_A')} and {k('SAME_OUTPUT')}; one binding has one producing method")
    assert results(s, out["id"])["method_outputs"] == []


def test_a_method_that_declares_applicability_fails_the_run_and_blocks_the_freeze(stack):
    """PR-S3PLAN-004: a method manifest may declare ``applicability`` (method_package.schema.json) and D.11.2 evaluates
    it ("app = evaluate_applicability(m, snapshot)"); this planner does not yet (RC-090). Such a method must not run
    as if it applied: the run fails naming it before anything runs, and the freeze check lists it (P1). Positive
    control: the same method without the expression runs."""
    s = stack
    eta_in = ("port.dc_bus.eta_chain_in", "port:DC_IN")
    gated = method_copy("eff.chain", "test.gated", inputs={"eta_in": eta_in, "eta_stage": eta_in},
                        outputs_={"eta_chain": ("inv.vsi2l.stage.eta", "self")}, applicability={"bool": True})
    plain = method_copy("eff.chain", "test.plain", inputs={"eta_in": eta_in, "eta_stage": eta_in},
                        outputs_={"eta_chain": ("inv.vsi2l.stage.m", "self")})
    packages, inv = fixture_packages("applicability", [gated, plain], {"GATED": "test.gated", "PLAIN": "test.plain"},
                                     version=9)
    publish(s, *packages)
    rev = design(s, inv=inv)
    put(s, rev, param(DC, "port.dc_bus.eta_chain_in", "DESIGN_WIDE", v(0.97, "")))
    planned(s, rev, k("PLAIN"))
    assert run(s, rev)["status"] != "FAILED"                                   # positive control
    planned(s, rev, k("GATED"), k("PLAIN"))                                 # PUT replaces the plan: both now
    out = run(s, rev)
    assert (out["status"], out["output_hash"]) == ("FAILED", None)
    assert out["findings"][-1] == f"FAILED: {k('GATED')}: test.gated@1.0.0: {APPLICABILITY}"
    assert results(s, out["id"])["method_outputs"] == []                    # nothing ran, PLAIN included
    s.call("POST", f"/revisions/{rev}:submit", 200)
    f = problem(s.client.post(f"/api/v1/revisions/{rev}:freeze", headers=key(), json={"freeze_class": "WORKING"}),
                409, "FREEZE_POLICY_UNMET")
    assert f["details"]["failed"] == ["P1"] and "APPLICABILITY_NOT_EVALUATED" in f["detail"] and k("GATED") in f["detail"]


APPLICABILITY = ("the method declares an applicability expression, which this planner does not evaluate yet "
                 "(D.11.2 evaluate_applicability; APPLICABILITY_NOT_EVALUATED); it is not run as if it applied")


# ================================================================== acceptance 3: every worksheet vector through an API run
def test_g01_vectors_through_an_api_run(stack):
    """TV-G01-001…005, -N1, -N2 as operating points of one run; -N3 (NaN) cannot be entered at all."""
    s = stack
    cases = {"T001": (100, "kW", 415, "V", 1.0), "T002": (100, "kW", 415, "V", 0.95), "T003": (100, "kW", 415, "V", 0.9),
             "T004": (125, "kW", 415, "V", 1.0),            # 125 kVA at PF 1 (worksheet TV-G01-004)
             "T005": (100, "kW", 0.415, "kV", 0.95),        # kV invariance: the run converts to the manifest unit
             "TN1": (100, "kW", 415, "V", 0), "TN2": (100, "kW", 0, "V", 0.9)}
    rev = design(s, points=tuple(cases))
    vals = []
    for name, (p, pu, vll, vu, pf) in cases.items():
        vals += [param(AC, "port.ac_3ph.p", op(name), v(p, pu)), param(AC, "port.ac_3ph.v_ll_rms", op(name), v(vll, vu)),
                 param(AC, "port.ac_3ph.pf", op(name), v(pf, ""))]
    put(s, rev, *vals, SPWM)
    planned(s, rev, k("AC_LINE_CURRENT"), k("AC_POWER"))
    out = run(s, rev)
    o = outputs(s, out["id"])
    i = {name: o[("AC_LINE_CURRENT", "i_l", name)] for name in cases}
    for name, want in (("T001", 139.1199), ("T002", 146.4420), ("T003", 154.5777), ("T004", 173.900)):
        assert i[name]["status"] == "OK" and i[name]["value"] == pytest.approx(want, abs=0.01), name
    assert i["T005"]["value"] == pytest.approx(i["T002"]["value"], rel=1e-12)                 # TV-G01-005
    assert (i["TN1"]["status"], i["TN1"]["value"]) == ("PARAM_RANGE_VIOLATION", None)        # TV-G01-N1: PF = 0
    assert (i["TN2"]["status"], i["TN2"]["value"]) == ("PARAM_RANGE_VIOLATION", None)        # TV-G01-N2: V = 0
    assert f"{k('AC_LINE_CURRENT')} i_l in {op('TN1')}: PARAM_RANGE_VIOLATION" in out["findings"]
    assert o[("AC_POWER", "s", "T002")]["value"] == pytest.approx(100e3 / 0.95) and o[("AC_POWER", "s", "T002")]["unit"] == "VA"
    assert o[("AC_POWER", "q", "T001")]["value"] == pytest.approx(0.0, abs=1e-6)
    # TV-G01-N3: NaN is not a value the API accepts (CL-S3PLAN-001: it used to be stored, and the next run crashed)
    item = json.dumps(param(AC, "port.ac_3ph.p", op("T001"), v(0, "W"))).replace('"value": 0,', '"value": NaN,')
    body = '{"values": [' + item + "]}"
    assert "NaN" in body
    bad = s.client.put(f"/api/v1/revisions/{rev}/parameters", headers={"Content-Type": "application/json"}, content=body)
    assert "not a finite number" in problem(bad, 422, "REQ_SCHEMA_INVALID")["detail"]
    after = run(s, rev)
    assert outputs(s, after["id"])[("AC_LINE_CURRENT", "i_l", "T001")]["value"] == pytest.approx(139.1199, abs=0.01)
    assert after["output_hash"] == out["output_hash"]


def test_g02_vectors_through_an_api_run_and_the_rectifier_gives_the_dc_voltage(stack):
    """TV-G02-001…004. rec.six_pulse_with_overlap gives ``port.dc_bus.v_dc`` (DR-058 item 1, Q-12), which mod.index
    then reads: 415 V rectified is 558.2 V, m = 1.214 — outside the SPWM closed form (the G-02 engineering consequence)."""
    s = stack
    rev = design(s, points=("R001", "R002", "R004"))
    vals = [param(DC, "port.dc_bus.src_v_ll_rms", op("R001"), v(415)), param(DC, "port.dc_bus.src_v_ll_rms", op("R002"), v(373.5)),
            param(DC, "port.dc_bus.src_v_ll_rms", op("R004"), v(415)), param(DC, "port.dc_bus.src_f", op("R004"), v(50, "Hz")),
            param(DC, "port.dc_bus.src_l_c", op("R004"), v(50, "uH")), param(DC, "port.dc_bus.i_dc", op("R004"), v(150, "A")),
            param(AC, "port.ac_3ph.v_ll_rms", "DESIGN_WIDE", v(415))]
    put(s, rev, *vals)
    planned(s, rev, k("DC_SOURCE_RECTIFIER_IDEAL"), k("DC_SOURCE_VOLTAGE"), k("MODULATION_INDEX"))
    out = run(s, rev)
    o = outputs(s, out["id"])
    assert o[("DC_SOURCE_RECTIFIER_IDEAL", "v_d0", "R001")]["value"] == pytest.approx(560.45, abs=0.01)       # TV-G02-001
    assert o[("DC_SOURCE_RECTIFIER_IDEAL", "v_d0", "R002")]["value"] == pytest.approx(504.41, abs=0.01)       # TV-G02-002
    assert o[("DC_SOURCE_RECTIFIER_IDEAL", "v_peak", "R001")]["value"] == pytest.approx(586.90, abs=0.01)     # TV-G02-003
    assert o[("DC_SOURCE_VOLTAGE", "v_drop", "R004")]["value"] == pytest.approx(2.25, abs=0.01)               # TV-G02-004
    vd = o[("DC_SOURCE_VOLTAGE", "v_d", "R004")]
    assert vd["definition"] == "port.dc_bus.v_dc" and vd["value"] == pytest.approx(pm.six_pulse_vdc_overlap(415, 50, 50e-6, 150))
    assert o[("DC_SOURCE_VOLTAGE", "v_d", "R001")]["status"] == "UNKNOWN_INPUT"           # no L_c, f, I_d there
    # the modulation index runs after the rectifier although its key sorts later only by chance: it depends on it
    methods = plan_of(s, out["id"])["methods"]
    assert next(m for m in methods if m["binding_key"] == k("MODULATION_INDEX"))["depends_on"] == [k("DC_SOURCE_VOLTAGE")]
    m = o[("MODULATION_INDEX", "m", "R004")]
    assert m["status"] == "OK" and m["value"] == pytest.approx(pm.modulation_index(415, vd["value"])) and m["value"] > 1
    assert o[("MODULATION_INDEX", "m", "R001")]["status"] == "UNKNOWN_INPUT"


def test_g03_vectors_through_an_api_run(stack):
    """TV-G03-001 (hold-up), -003 (four (m, PF) points against the independent numerical oracle), -004 (precharge);
    TV-G03-002 and the G-04 value m = 0.9036 are the chained example above."""
    s = stack
    pts = {"P1": (0.3, 1.0), "P2": (0.6, 0.8), "P3": (0.9, 0.5), "P4": (1.0, 0.0)}
    rev = design(s, points=tuple(pts))
    vals = [param(f"{LINK}:DC_2W", "port.dc_bus.p", "DESIGN_WIDE", v(100, "kW")),
            param(LINK, "dcl.2w.stage.t_holdup", "DESIGN_WIDE", v(2, "ms")),
            param(LINK, "dcl.2w.stage.v_holdup_start", "DESIGN_WIDE", v(750)),
            param(LINK, "dcl.2w.stage.v_holdup_end", "DESIGN_WIDE", v(650)),
            param(LINK, "dcl.2w.stage.v_precharge_source", "DESIGN_WIDE", v(750)),
            param(LINK, "dcl.2w.stage.r_precharge", "DESIGN_WIDE", v(20, "ohm")),
            param(LINK, "dcl.2w.stage.c_dc", "DESIGN_WIDE", v(3, "mF")),
            param(LINK, "dcl.2w.stage.k_precharge", "DESIGN_WIDE", v(0.95, ""))]
    for name, (m, pf) in pts.items():
        vals += [assumed(AC, "port.ac_3ph.i_l_rms", op(name), v(100, "A")), assumed(STAGE, "inv.vsi2l.stage.m", op(name), v(m, "")),
                 param(AC, "port.ac_3ph.pf", op(name), v(pf, ""))]
    put(s, rev, *vals, SPWM)
    planned(s, rev, k("DC_LINK_HOLDUP", LINK), k("DC_LINK_PRECHARGE", LINK), k("DC_LINK_RIPPLE_CURRENT"))
    out = run(s, rev)
    o = outputs(s, out["id"])
    hold = o[("DC_LINK_HOLDUP", "c_min", "P1")]
    assert (hold["status"], hold["unit"]) == ("OK", "F") and hold["value"] == pytest.approx(2.857142857e-3, rel=1e-6)   # TV-G03-001
    assert o[("DC_LINK_PRECHARGE", "t_k", "P1")]["value"] == pytest.approx(0.17974, abs=1e-4)                           # TV-G03-004
    assert o[("DC_LINK_PRECHARGE", "i_0", "P1")]["value"] == pytest.approx(37.5)
    assert round(o[("DC_LINK_PRECHARGE", "e_r", "P1")]["value"]) == 842
    for name, (m, pf) in pts.items():                                                                                    # TV-G03-003
        row = o[("DC_LINK_RIPPLE_CURRENT", "i_c_rms", name)]
        assert row["status"] == "OK", (name, row)
        assert row["value"] == pytest.approx(pm.dclink_cap_rms_numeric(100, m, math.acos(pf), n_theta=1800), rel=0.01)


# ================================================================== acceptance 5: status propagation (D.11.3)
def test_unknown_pf_is_unknown_down_the_chain_and_m_above_one_is_not_applicable(stack):
    """Acceptance 5. G-01 item 10: "UNKNOWN_INPUT (missing PF; never default to 1.0)"; G-03 item 10:
    "MODEL_NOT_APPLICABLE if m > 1 for the SPWM closed form"; D.11.3: "An output is UNKNOWN_INPUT if any required input
    is UNKNOWN in that context. It is ERROR if any input is ERROR or NOT_CONVERGED"."""
    s = stack
    rev = design(s, points=("OK", "NOPF", "LOWDC"))
    put(s, rev, *chain_values(point="OK"), *chain_values(pf=None, point="NOPF")[3:],
        *chain_values(v_dc=500.0, point="LOWDC")[3:], SPWM)
    planned(s, rev, *(k(a) for a in CHAIN))
    out = run(s, rev)
    o = outputs(s, out["id"])
    st = {(a, c): o[(a, n, c)] for a, n in zip(CHAIN, ("i_l", "m", "i_c_rms", "p_esr"), strict=True)
          for c in ("OK", "NOPF", "LOWDC")}
    assert {st[(a, "OK")]["status"] for a in CHAIN} == {"OK"}                                  # positive control
    # no power factor: the current, the ripple and the loss are UNKNOWN_INPUT with no value; m does not need PF
    assert [(st[(a, "NOPF")]["status"], st[(a, "NOPF")]["value"]) for a in CHAIN] == [
        ("UNKNOWN_INPUT", None), ("OK", pytest.approx(pm.modulation_index(415, 750))), ("UNKNOWN_INPUT", None),
        ("UNKNOWN_INPUT", None)]
    pf1 = pm.three_phase_line_current(100e3, 415, 1.0)
    assert all(abs((x["value"] or 0) - pf1) > 1 for x in (st[("AC_LINE_CURRENT", "NOPF")],))   # never the PF = 1 value
    # V_dc 500 V: m = 1.355 is returned; the ripple closed form does not apply; the loss gets the upstream error
    assert st[("MODULATION_INDEX", "LOWDC")]["value"] == pytest.approx(pm.modulation_index(415, 500))
    assert [(st[(a, "LOWDC")]["status"], st[(a, "LOWDC")]["value"]) for a in CHAIN[2:]] == [
        ("MODEL_NOT_APPLICABLE", None), ("MODEL_NOT_APPLICABLE", None)]
    f = out["findings"]
    assert f"{k('AC_LINE_CURRENT')} i_l in {op('NOPF')}: UNKNOWN_INPUT (input pf is UNKNOWN (binding port.ac_3ph.pf@{AC}))" in f
    assert (f"{k('DC_LINK_RIPPLE_CURRENT')} i_c_rms in {op('NOPF')}: UNKNOWN_INPUT (input i_out is UNKNOWN "
            f"(from {k('AC_LINE_CURRENT')}))") in f
    assert f"{k('DC_LINK_RIPPLE_CURRENT')} i_c_rms in {op('LOWDC')}: MODEL_NOT_APPLICABLE" in f
    assert (f"{k('DC_LINK_ESR_LOSS')} p_esr in {op('LOWDC')}: MODEL_NOT_APPLICABLE (upstream MODEL_NOT_APPLICABLE on "
            f"input i_c_rms (from {k('DC_LINK_RIPPLE_CURRENT')}))") in f
    assert out["status"] == "COMPLETED_WITH_FINDINGS"


def test_a_method_output_replaces_an_entered_value_and_says_so(stack):
    """The chain with the modulation index also entered as an ASSUMED value: the method's output is used, and the run
    says that it replaced the entered one (never silently)."""
    s = stack
    rev = design(s)
    put(s, rev, *chain_values(), assumed(STAGE, "inv.vsi2l.stage.m", op("OP1"), v(0.5, "")))
    planned(s, rev, *(k(a) for a in CHAIN))
    out = run(s, rev)
    assert outputs(s, out["id"])[("MODULATION_INDEX", "m", "OP1")]["value"] == pytest.approx(pm.modulation_index(415, 750))
    assert outputs(s, out["id"])[("DC_LINK_RIPPLE_CURRENT", "i_c_rms", "OP1")]["value"] == pytest.approx(82.75, abs=0.01)
    assert (f"inv.vsi2l.stage.m@{STAGE}: the output of mod.index@1.0.0 ({k('MODULATION_INDEX')}) replaces the entered "
            f"value in {op('OP1')}") in out["findings"]


# ================================================================== OI-066: OUT_OF_MODEL_RANGE keeps the value
REQ_M = {"key": "REQ-M-01", "statement": "FIXTURE: line-to-line RMS voltage at the AC output", "verification_method": "ANALYSIS",
         "source": "FIXTURE customer spec", "relation": "MIN", "value": 415, "unit": "V"}


def _limited(s, version, limit):
    """FIXTURE: mod.index with a model validity range on V_dc (``limit``), and a rule that reads its output: the
    DERIVED allocation of REQ-M-01 checks headroom <= m (a FIXTURE comparison, only to have a rule on the value)."""
    m = method_copy("mod.index", "test.mod_index_limited", validity_domain={"v_dc": limit})
    packages, inv = fixture_packages(f"limited{version}", [m], {"MODULATION_INDEX": "test.mod_index_limited",
                                                                 "DC_LINK_RIPPLE_CURRENT": "ripple.dc_current_2l",
                                                                 "AC_LINE_CURRENT": "ac.three_phase_current",
                                                                 "DC_LINK_ESR_LOSS": "cap.esr_loss"}, version=version)
    publish(s, *packages)
    rev = design(s, inv=inv)
    declare_thermal_nc(s, rev)
    put(s, rev, *[x for x in chain_values(v_dc=700.0) if x["definition"] != "port.ac_3ph.v_ll_rms"],
        param(STAGE, "inv.vsi2l.stage.headroom", "DESIGN_WIDE", v(0.05, "")))
    planned(s, rev, *(k(a) for a in CHAIN))
    assert s.client.post(f"/api/v1/revisions/{rev}/requirements", json=REQ_M).status_code == 201
    r = s.client.post(f"/api/v1/revisions/{rev}/allocations", json={
        "requirement": "REQ-M-01", "kind": "DERIVED", "stage_path": STAGE, "analysis_key": "MODULATION_INDEX",
        "input_definition": "port.ac_3ph.v_ll_rms", "input_bind": "self:AC_OUT",
        "checked_definition": "inv.vsi2l.stage.headroom", "checked_bind": "self", "comparator": "LE", "severity": "HARD"})
    assert r.status_code == 201, r.text
    return rev


def test_an_out_of_model_range_value_is_kept_passed_on_and_the_rule_carries_the_warning(stack):
    """OI-066, D.11.3: "It is OUT_OF_MODEL_RANGE if computed outside the validity domain: the value is kept, and the
    flag propagates to dependents as a warning". Before: the value was kept in the record only; dependents and rules
    saw a status without a value (rule ERROR)."""
    s = stack
    rev = _limited(s, 5, {"min": 720})                       # FIXTURE model range: V_dc >= 720 V; the design has 700 V
    out = run(s, rev)
    o = outputs(s, out["id"])
    m_ref = pm.modulation_index(415, 700)
    i_ref = pm.three_phase_line_current(100e3, 415, 0.95)
    ic_ref = pm.dclink_cap_rms_2l_spwm(i_ref, m_ref, math.acos(0.95))
    assert o[("AC_LINE_CURRENT", "i_l", "OP1")]["status"] == "OK"
    for a, n, want in (("MODULATION_INDEX", "m", m_ref), ("DC_LINK_RIPPLE_CURRENT", "i_c_rms", ic_ref),
                       ("DC_LINK_ESR_LOSS", "p_esr", pm.esr_loss(ic_ref, 15e-3))):
        assert (o[(a, n, "OP1")]["status"], o[(a, n, "OP1")]["value"]) == ("OUT_OF_MODEL_RANGE", pytest.approx(want)), a
    f = out["findings"]
    assert (f"{k('MODULATION_INDEX')} m in {op('OP1')}: OUT_OF_MODEL_RANGE (value kept; input v_dc = 700 is outside the "
            "validity domain >= 720 V)") in f
    assert (f"{k('DC_LINK_RIPPLE_CURRENT')} i_c_rms in {op('OP1')}: OUT_OF_MODEL_RANGE (value kept; input m is flagged "
            f"OUT_OF_MODEL_RANGE (from {k('MODULATION_INDEX')}))") in f
    (rule,) = results(s, out["id"])["results"]
    assert (rule["result"], rule["code"]) == ("PASS", None) and rule["margin"] == pytest.approx(m_ref - 0.05)
    assert rule["explanation"]["warnings"] == [
        f"OUT_OF_MODEL_RANGE: inv.vsi2l.stage.m@{STAGE} in {op('OP1')} lies outside its model's validity range; the value was used"]
    # PR-S3ST-001 (DR-064 item 12 / OI-075 b, APPROVED; supersedes OI-081 a / N-03): a planned method result that is
    # OUT_OF_MODEL_RANGE is not a valid answer, so the verdict is INCOMPLETE (was FEASIBLE with the warning only);
    # the value is still kept, passed on and evaluated, and the warning is still stated
    oomr = ("OUT_OF_MODEL_RANGE — the value lies outside its model's validity range; it is kept and shown, but it is "
            "not a valid answer")
    assert out["status"] == "COMPLETED_WITH_FINDINGS" and out["assessment"] == "INCOMPLETE"
    assert out["assessment_reasons"] == [
        f"METHOD RESULT NOT OK: {k('DC_LINK_ESR_LOSS')} (p_esr) in {op('OP1')}: {oomr}",
        f"METHOD RESULT NOT OK: {k('DC_LINK_RIPPLE_CURRENT')} (i_c_rms) in {op('OP1')}: {oomr}",
        f"METHOD RESULT NOT OK: {k('MODULATION_INDEX')} (m) in {op('OP1')}: {oomr}",
        (f"WARNING OUT_OF_MODEL_RANGE: {rule['constraint_key']} at {STAGE} in {op('OP1')} "
         "is PASS on a value outside its model's validity range")]


def test_inside_the_model_range_there_is_no_flag_and_no_warning(stack):
    s = stack
    rev = _limited(s, 6, {"min": 650})                       # positive control: 700 V is inside
    out = run(s, rev)
    assert {x["status"] for x in results(s, out["id"])["method_outputs"]} == {"OK"}
    (rule,) = results(s, out["id"])["results"]
    assert rule["result"] == "PASS" and "warnings" not in rule["explanation"]
    assert (out["status"], out["assessment"], out["assessment_reasons"]) == ("COMPLETED", "FEASIBLE", [])


# ================================================================== OI-064: the deciding branch names the governing context
def _or_rule():
    """FIXTURE rule: the lowest DC voltage over the envelope reaches the required voltage, OR the highest does. The
    first branch is false and the second true for the values below, so the second decides."""
    def over(kind):
        return {"call": kind, "args": [{"lambda": {"var": "ctx", "body": {"param": "port.dc_bus.v_dc_lo", "bind": "self:DC_IN"}}}]}
    need = {"param": "port.ac_3ph.v_ll_rms_required", "bind": "self:AC_OUT"}
    return {"key": "TC-91", "version": "1.0.0", "kind": "PARAMETRIC", "scope_kind": "STAGE",
            "scope_selector": {"call": "objects", "args": [], "filter": {"role": "STAGE", "within": "stage"}},
            "predicate": {"op": "or", "args": [{"op": "ge", "args": [over("min_over"), need]},
                                              {"op": "ge", "args": [over("max_over"), need]}]},
            "context_mode": "WORST_CASE_OVER_ENVELOPE", "severity": "HARD",
            "justification": {"text": "FIXTURE test rule (S3-PLAN OI-064)", "sources": ["FIXTURE"]}, "source_kind": "TOPOLOGY"}


def test_the_governing_context_is_the_one_of_the_branch_that_decided(stack):
    """OI-064 (DR-054 item 2): "a top-level aggregation in a logic branch that did not decide the result is still
    named" — no longer: evaluator 1.1.0 names the aggregation of the deciding branch and records which branch decided."""
    s = stack
    packages, inv = fixture_packages("or_rule", [], {}, version=7, constraints=[_or_rule()])
    publish(s, *packages)
    rev = design(s, points=("HIGH", "LOW"), inv=inv)
    put(s, rev, param(DC, "port.dc_bus.v_dc_lo", op("HIGH"), v(700)), param(DC, "port.dc_bus.v_dc_lo", op("LOW"), v(500)))
    req = REQ_M | {"key": "REQ-V-01", "value": 600}
    assert s.client.post(f"/api/v1/revisions/{rev}/requirements", json=req).status_code == 201
    r = s.client.post(f"/api/v1/revisions/{rev}/allocations", json={
        "requirement": "REQ-V-01", "kind": "DIRECT", "stage_path": STAGE, "constraint_key": "TC-91",
        "input_definition": "port.ac_3ph.v_ll_rms_required", "input_bind": "self:AC_OUT"})
    assert r.status_code == 201, r.text
    out = run(s, rev)
    (rule,) = results(s, out["id"])["results"]
    # min over the envelope is 500 V at LOW (branch 1: 500 >= 600 is false); max is 700 V at HIGH (branch 2: true)
    assert (rule["result"], rule["governing_context_key"]) == ("PASS", op("HIGH"))
    assert rule["explanation"]["deciding_branches"] == ["or = T: decided by argument 2 of 2"]
    assert out["runtime_manifest"]["evaluator"] == "1.1.0"
    assert [t for t in rule["explanation"]["trace"] if t.startswith("governing_context=")] == [
        f"governing_context={op('LOW')} (min_over)", f"governing_context={op('HIGH')} (max_over)"]


def _or_design(s):
    packages, inv = fixture_packages("or_rule", [], {}, version=7, constraints=[_or_rule()])
    publish(s, *packages)
    rev = design(s, points=("HIGH", "LOW"), inv=inv)
    put(s, rev, param(DC, "port.dc_bus.v_dc_lo", op("HIGH"), v(700)), param(DC, "port.dc_bus.v_dc_lo", op("LOW"), v(500)))
    assert s.client.post(f"/api/v1/revisions/{rev}/requirements", json=REQ_M | {"key": "REQ-V-01", "value": 600}
                         ).status_code == 201
    assert s.client.post(f"/api/v1/revisions/{rev}/allocations", json={
        "requirement": "REQ-V-01", "kind": "DIRECT", "stage_path": STAGE, "constraint_key": "TC-91",
        "input_definition": "port.ac_3ph.v_ll_rms_required", "input_bind": "self:AC_OUT"}).status_code == 201
    return rev


def test_a_format_1_run_is_replayed_with_the_evaluator_1_0_governing_context(stack, monkeypatch):
    """PR-S3PLAN-003 (a); DR-065 item 3, N-10: a run stored in plan format 1 is replayed with evaluator 1.0.0, which
    names the first aggregation evaluated (LOW), not the one of the deciding branch (HIGH, evaluator 1.1.0). The design
    has the OI-064 ``or`` rule, so the two evaluators give different stored results; replayed with evaluator 1.1.0 the
    output hash would differ and the run would be NOT_REPRODUCED."""
    from peep.analysis import runs
    s = stack
    rev = _or_design(s)
    with monkeypatch.context() as mp:
        mp.setattr(runs, "PLAN_VERSION", 1)
        old = run(s, rev)
    (rule,) = results(s, old["id"])["results"]
    assert (rule["result"], rule["governing_context_key"], old["runtime_manifest"]["evaluator"]) == (
        "PASS", op("LOW"), "1.0.0")
    assert "deciding_branches" not in rule["explanation"]
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    (r,) = rp["runs"]
    assert (r["result"], r["plan_version"], r["replay_output_hash"]) == ("REPRODUCED", 1, old["output_hash"])


def test_a_run_of_another_planner_version_lists_the_planner_difference_on_replay(stack, monkeypatch):
    """PR-S3PLAN-003 (b); DR-062 item 2: a run whose manifest names another planner version than section E is
    replayed and the difference is listed as ``planner: run …, now …`` (``runtime.run_runtime_differences``)."""
    from peep.analysis import runs
    s = stack
    _, rev = s2_setup(s)
    with monkeypatch.context() as mp:
        mp.setattr(runs, "PLANNER_VERSION", "2.0.1")                  # FIXTURE: a run stored by another planner build
        out = run(s, rev)
    assert out["runtime_manifest"]["planner"] == "2.0.1"
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    (r,) = s.call("POST", f"/revisions/{rev}:replay", 201)["runs"]
    assert r["result"] == "REPRODUCED" and r["runtime_differences"] == ["planner: run 2.0.1, now 2.1.0"]


# ================================================================== acceptance 6: replay
def _frozen_chain(s):
    rev = design(s, points=("OP1", "OP2"))
    put(s, rev, *chain_values(), *chain_values(pf=0.9, v_dc=700.0, point="OP2")[3:])
    planned(s, rev, *(k(a) for a in CHAIN))
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    return rev, out


def test_replay_of_a_frozen_revision_with_the_chain_gives_identical_hashes(stack):
    """Acceptance 6."""
    s = stack
    rev, out = _frozen_chain(s)
    assert len(results(s, out["id"])["method_outputs"]) == 8
    lf = s.call("GET", f"/revisions/{rev}/lockfile", 200)
    assert [c["binding_key"] for c in lf["C"]] == sorted(k(a) for a in CHAIN)
    assert {(x["package_id"], x["version"]) for x in lf["A"]} >= {
        ("methods.ac", "1.0.0"), ("methods.modindex", "1.0.0"), ("methods.dclink", "1.0.0"), ("params.core", "1.3.0"),
        ("topo.inverters", "2.5.0"), ("topo.dclinks", "1.1.0")}
    assert lf["E"]["planner"] == "peep-planner 2.1.0" and lf["E"]["evaluator"] == "peep-evaluator 1.1.0"
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    (r,) = rp["runs"]
    assert rp["outcome"] == "REPRODUCED"
    assert (r["result"], r["replay_output_hash"], r["plan_version"]) == ("REPRODUCED", out["output_hash"], 2)
    assert r["stored_results_ok"] is True and r["differences"] == [] and r["runtime_differences"] == []
    # PR-S3PLAN-003 (c): each method row of the hashed plan document carries the kernel hash the run used
    plan_methods = s.call("GET", f"/runs/{out['id']}/evidence", 200)["document"]["plan"]["methods"]
    assert {m["binding_key"]: m["kernel_sha256"] for m in plan_methods} == out["runtime_manifest"]["kernels"]
    assert len(plan_methods) == len(CHAIN)


@pytest.mark.parametrize("statement, table, what", [
    ("UPDATE wp5.run_output SET value = value + 1 WHERE run_id = %s AND output = 'p_esr'", "wp5.run_output", "method_outputs"),
    ("UPDATE wp5.run_output SET status = 'OK', value = 1 WHERE run_id = %s AND output = 'm' AND context_key LIKE '%%OP2'",
     "wp5.run_output", "method_outputs"),
    ("DELETE FROM wp5.run_output WHERE run_id = %s AND output = 'i_c_rms'", "wp5.run_output", "method_outputs"),
    # the plan format is taken from the hashed plan document; a manifest that disagrees is tampering (PR-S3PLAN-001)
    ("UPDATE wp5.calculation_run SET runtime_manifest = jsonb_set(runtime_manifest, '{plan_version}', '1') WHERE id = %s",
     "wp5.calculation_run", "runtime manifest names plan format 1"),
    ("UPDATE wp5.calculation_run SET runtime_manifest = runtime_manifest - 'plan_version' - 'planner' WHERE id = %s",
     "wp5.calculation_run", "runtime manifest names plan format 1"),
    ("UPDATE wp5.calculation_run SET runtime_manifest = jsonb_set(runtime_manifest, '{plan_version}', '3') WHERE id = %s",
     "wp5.calculation_run", "runtime manifest names plan format 3")])
def test_the_integrity_checks_cover_the_rows_of_the_chain(stack, database, statement, table, what):
    """Acceptance 6: "the S2-ST integrity checks cover the new rows" — a changed, forged or deleted output row of the
    chain makes the replay an integrity failure and quarantines the revision (PR-S2ST-004). So does a run manifest whose
    plan format (changed, removed, or one this software cannot replay) is not the format of the hashed plan document
    (PR-S3PLAN-001); before the fix these answered PLAN_NOT_IN_FROZEN_CONTENT or NOT_REPRODUCED, without quarantine."""
    s = stack
    rev, out = _frozen_chain(s)
    tamper(database, (statement, (out["id"],)), table=table)
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert any(what in m for m in body["details"]["mismatches"]), body["details"]["mismatches"]
    (rp,) = s.call("GET", f"/revisions/{rev}/replays", 200)
    assert rp["outcome"] == "INTEGRITY_FAILURE" and [r["result"] for r in rp["runs"]] == ["INTEGRITY_FAILURE"]
    assert rp["integrity"]["stored_results_ok"] is False and rp["runs"][0]["replay_output_hash"] is None
    problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")     # quarantined


def test_a_failed_run_whose_manifest_names_another_plan_format_is_an_integrity_failure(stack, database, monkeypatch):
    """PR-S3PLAN-001, swept to FAILED runs: such a run stores no evidence document, so its plan format is the one whose
    plan document gives the stored plan hash; a run manifest naming another format is tampering and quarantines the
    revision, as for a completed run."""
    from peep.analysis import runs
    s = stack
    _, rev = s2_setup(s)
    with monkeypatch.context() as mp:
        mp.setattr(runs, "verify_kernel", lambda impl: "kernel file changed (FIXTURE tamper)")
        failed = run(s, rev)
    assert failed["status"] == "FAILED" and failed["runtime_manifest"]["plan_version"] == 2
    run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    stmt = ("UPDATE wp5.calculation_run SET runtime_manifest = jsonb_set(runtime_manifest, '{plan_version}', '1') "
            "WHERE id = %s")
    tamper(database, (stmt, (failed["id"],)), table="wp5.calculation_run")
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert any(f"run {failed['id']}: the runtime manifest names plan format 1, its hashed plan document format 2" in m
               for m in body["details"]["mismatches"]), body["details"]["mismatches"]


def test_a_run_stored_in_the_s2_plan_format_still_replays_with_identical_hashes(stack, monkeypatch):
    """The packet's first risk: "existing frozen revisions must still replay (version the plan document)" (DR-062
    item 2). The S2 reference design is run with this software set to store plan format 1; its hashes are the ones the
    S2-ST software itself stored (S2_GOLDEN, taken from commit 7eb14de). The frozen revision is then replayed by the
    current planner: the run is recognised as format 1 and reproduces. Without the versioned plan document the replay
    builds the format-2 plan and answers PLAN_NOT_IN_FROZEN_CONTENT."""
    from peep.analysis import runs
    s = stack
    _, rev = s2_setup(s)
    with monkeypatch.context() as mp:
        mp.setattr(runs, "PLAN_VERSION", 1)
        old = run(s, rev)
    assert {h: old[h] for h in S2_GOLDEN} == S2_GOLDEN
    assert old["runtime_manifest"].keys() == {"evaluator", "unit_library", "python", "kernels"}
    assert old["runtime_manifest"]["evaluator"] == "1.0.0"
    new = run(s, rev)                                         # the same design under the current planner: another plan
    assert new["plan_hash"] != old["plan_hash"] and new["runtime_manifest"]["plan_version"] == 2
    assert new["input_snapshot_hash"] == old["input_snapshot_hash"]
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    by_id = {r["run_id"]: r for r in rp["runs"]}
    assert rp["outcome"] == "REPRODUCED"
    assert (by_id[old["id"]]["result"], by_id[old["id"]]["plan_version"], by_id[old["id"]]["replay_output_hash"]) == \
        ("REPRODUCED", 1, S2_GOLDEN["output_hash"])
    assert (by_id[new["id"]]["result"], by_id[new["id"]]["plan_version"]) == ("REPRODUCED", 2)
    # the software difference is listed, not hidden (DR-062 item 2)
    assert by_id[old["id"]]["runtime_differences"] == ["evaluator: run 1.0.0, now 1.1.0"]


# ================================================================== packages: old pins are not disturbed
S2_PACKAGES = ["vocab.porttypes@1.1.0", "topo.cells@1.4.0", "topo.inverters@2.3.0", "sys.roots@1.0.0", "topo.dclinks@1.0.0",
               "params.core@1.0.0", "params.core@1.1.0", "params.core@1.2.0", "topo.inverters@2.4.0", "methods.modulation@1.0.0"]
S3_PACKAGES = ["params.core@1.3.0", "methods.ac@1.0.0", "methods.modindex@1.0.0", "methods.dclink@1.0.0",
               "methods.rectifier@1.0.0", "methods.efficiency@1.0.0", "topo.inverters@2.5.0", "topo.dclinks@1.1.0"]


def test_publishing_the_s3_packages_does_not_disturb_a_revision_pinned_to_the_old_versions(database):
    """Packet risk 2. A revision built, run and frozen while only the S2 packages exist keeps its lockfile, its
    analyses and its replay after the S3-METH-A packages are published; a new draft can use the new versions."""
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    publish(s, *(load_file(FIX / f"{p}.json") for p in S2_PACKAGES))
    _, rev = s2_setup(s)
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    before = (s.call("GET", f"/revisions/{rev}/lockfile", 200), analyses(s, rev),
              s.call("GET", f"/revisions/{rev}/parameters", 200, params={"limit": 200})["items"])
    assert "ac.three_phase_current" not in {m["method"] for m in s.call("GET", "/methods", 200)["items"]}
    publish(s, *(load_file(FIX / f"{p}.json") for p in S3_PACKAGES))
    assert (s.call("GET", f"/revisions/{rev}/lockfile", 200), analyses(s, rev),
            s.call("GET", f"/revisions/{rev}/parameters", 200, params={"limit": 200})["items"]) == before
    assert not {(x["package_id"], x["version"]) for x in before[0]["A"]} & {tuple(p.split("@")) for p in S3_PACKAGES}
    ver = s.call("POST", f"/revisions/{rev}/lockfile:verify", 200)
    assert ver["mismatches"] == [] and ver["content_hash_ok"] and ver["lockfile_hash_ok"]
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED" and rp["runs"][0]["replay_output_hash"] == out["output_hash"]
    # the catalogue now lists the eleven S3-METH-A methods, DRAFT and FIXTURE-labelled, and a new draft binds them
    methods = {m["method"]: m for m in s.call("GET", "/methods", 200)["items"]}
    assert {"ac.three_phase_current", "ac.three_phase_power", "mod.index", "dc.holdup", "ripple.dc_current_2l", "cap.esr_loss",
            "dc.precharge", "rec.six_pulse_diode", "rec.six_pulse_with_overlap", "eff.stage", "eff.chain"} <= set(methods)
    assert all(m["status"] == "DRAFT" and m["fixture"] for k_, m in methods.items() if k_ != "dc.min_voltage_2l")
    fresh = design(s)
    a = analyses(s, fresh)
    assert a[k("AC_LINE_CURRENT")]["candidates"] == [{"method": "ac.three_phase_current", "version": "^1.0"}]
    assert {x.split("::")[1] for x in a if x.startswith(LINK)} == {"DC_LINK_HOLDUP", "DC_LINK_PRECHARGE"}
    assert DCL == "dcl/2w@1.0.0" and analyses(s, rev).keys() == before[1].keys()


def test_stage_and_chain_efficiency_through_an_api_run(stack):
    """G-12 (FIXTURE powers and upstream efficiency): η = P_out/P_in, then η_chain = η_in · η_stage; an unknown
    upstream efficiency is UNKNOWN_INPUT, never 1."""
    s = stack
    rev = design(s, points=("E1", "E2"))
    put(s, rev, param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(97.5, "kW")), param(DC, "port.dc_bus.p", "DESIGN_WIDE", v(100, "kW")),
        param(DC, "port.dc_bus.eta_chain_in", op("E1"), v(0.975 * 0.99, "")))
    planned(s, rev, k("CHAIN_EFFICIENCY"), k("STAGE_EFFICIENCY"))
    out = run(s, rev)
    o = outputs(s, out["id"])
    assert [m["binding_key"] for m in plan_of(s, out["id"])["methods"]] == [k("STAGE_EFFICIENCY"), k("CHAIN_EFFICIENCY")]
    assert o[("STAGE_EFFICIENCY", "eta", "E1")]["value"] == pytest.approx(0.975)
    assert o[("STAGE_EFFICIENCY", "p_loss", "E1")]["value"] == pytest.approx(2500.0)
    assert o[("CHAIN_EFFICIENCY", "eta_chain", "E1")]["value"] == pytest.approx(pm.chain_efficiency([0.975, 0.99, 0.975]))
    assert (o[("CHAIN_EFFICIENCY", "eta_chain", "E2")]["status"], o[("CHAIN_EFFICIENCY", "eta_chain", "E2")]["value"]) == \
        ("UNKNOWN_INPUT", None)


# ================================================================== PR-S3PLAN-002: non-finite numbers in context variables
ROUTES_WITH_VARIABLES = {
    "contexts": ("contexts", '{"context_type": "OPERATING_POINT", "key": "ENV-NF/OP-X", "variables": {"power_factor": %s}}',
                 "variables.power_factor"),
    "envelope variables": ("envelopes", '{"key": "ENV-NF", "variables": {"power_factor": %s}, "named_points": {"P1": {}}}',
                           "variables.power_factor"),
    "named points": ("envelopes", '{"key": "ENV-NF", "variables": {}, "named_points": {"P1": {"power_factor": %s}}}',
                     "named_points.P1.power_factor")}


@pytest.mark.parametrize("route", sorted(ROUTES_WITH_VARIABLES))
@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity", "1e400"])
def test_a_non_finite_context_variable_is_refused_at_entry_on_every_route(stack, route, token):
    """N-12 ("a non-finite number is refused at entry"), swept to every write path of a context's variables
    (PR-S3PLAN-002): POST /contexts, and POST /envelopes with the token in ``variables`` or in a named point. Before
    the fix the token reached PostgreSQL and the request failed with an internal error (500); now 422
    REQ_SCHEMA_INVALID naming the field, and nothing is written. The body is sent as raw JSON text, because these
    tokens are not JSON and a JSON encoder would refuse them before the request."""
    s = stack
    _, rev = draft(s)
    path, body, field = ROUTES_WITH_VARIABLES[route]
    r = s.client.post(f"/api/v1/revisions/{rev}/{path}", content=body % token,
                      headers={"Content-Type": "application/json"})
    b = problem(r, 422, "REQ_SCHEMA_INVALID")
    assert b["details"]["field"] == field and "not a finite number" in b["detail"]
    assert s.call("GET", f"/revisions/{rev}/contexts", 200, params={"limit": 200})["items"] == []
    # positive control: the same request with a finite value is accepted
    s.call("POST", f"/revisions/{rev}/{path}", 201, content=body % "0.8", headers={"Content-Type": "application/json"})


@pytest.mark.parametrize("token", ["NaN", "Infinity", "1e400"])
def test_a_non_finite_number_in_a_stage_configuration_is_refused_at_entry(stack, token):
    """The sweep of PR-S3PLAN-002 for the N-12 class found one more free-form request field: a stage configuration.
    A non-finite number there failed canonical hashing with an internal error (500); now 422 REQ_SCHEMA_INVALID and
    no stage is written."""
    s = stack
    _, rev = draft(s)
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    name = min(F_S1)
    body = json.dumps({"stage_path": STAGE, "topology": INV14, "configuration": F_S1 | {name: "@"}}).replace('"@"', token)
    r = s.client.post(f"/api/v1/revisions/{rev}/stages", content=body,
                      headers={**key(), "Content-Type": "application/json"})
    b = problem(r, 422, "REQ_SCHEMA_INVALID")
    assert b["details"]["field"] == f"configuration.{name}"
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=key(),          # positive control
           json={"stage_path": STAGE, "topology": INV14, "configuration": F_S1})
