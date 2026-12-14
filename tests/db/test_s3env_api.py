"""S3-ENV generated operating points through HTTP against PostgreSQL (tasks/S3-ENV/TASK_PACKET.md acceptance 1–12;
DR-071).

Rev 3.0 E.6: "An envelope holds variable ranges, generators and named points" (CORNERS, SWEEP, NAMED); "Each generated
context records its generator and parent envelope version. Re-generation with the same envelope version and generator
settings gives identical context keys". B.5: "An UNKNOWN variable makes every dependent evaluation at that point
UNKNOWN". D.14.1: "5 load levels × 3 PF × 2 ambient = 30 contexts".

FIXTURE data only: ranges, values and bindings are this test's own (the variable ``v_in_min`` bound to the DC-link
voltage of the OI-064 rule is a FIXTURE mapping); methods, definitions and analysis bindings come from the shipped
FIXTURE packages. Expected numbers are the worksheet golden values (``worksheets/``).
"""

import copy
import json
import uuid

import psycopg
import pytest

from peep.knowledge.loader import load_file
from peep.parameters import envelope_generators as G

from .api_support import FIX, Stack, problem
from .test_s2rel_api import freeze, tamper
from .test_s2runb_api import param, results, run, v
from .test_s3plan_api import (
    AC,
    CHAIN,
    DC,
    ENV,
    REQ_M,
    STAGE,
    _or_rule,
    design,
    fixture_packages,
    k,
    op,
    outputs,
    planned,
    pm,
    publish,
    put,
)

pytestmark = pytest.mark.db
CURRENT = CHAIN[0]
PF_BIND = {"definition": "port.ac_3ph.pf", "path": AC}
P_BIND = {"definition": "port.ac_3ph.p", "path": AC}


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


# ------------------------------------------------------------------ helpers
def envelope_id(s, rev, key=ENV):
    (e,) = [x for x in s.call("GET", f"/revisions/{rev}/envelopes", 200) if x["key"] == key]
    return e["id"]


def generate(s, rev, spec, status=200, headers=None):
    r = s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=spec, headers=headers or {})
    assert r.status_code == status, r.text
    return r.json()


def rng(lo, hi, unit="", binds=None):
    return {"lo": lo, "hi": hi, "unit": unit} | ({"binds": binds} if binds else {})


def keys(body):
    return [p["key"] for p in body["envelope"]["points"]]


def gen_points(s, rev):
    """{key: coordinates {var: value}} of the generated points of the envelope."""
    e = s.call("GET", f"/envelopes/{envelope_id(s, rev)}", 200)
    return {p["key"]: {v: c["value"] for v, c in p["generation"]["coordinates"].items()} for p in e["points"]}


def base_values():
    """DESIGN_WIDE inputs of the line current: 100 kW, 415 V (G-01 worksheet); PF is set by the generated points."""
    return [param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(100, "kW")), param(AC, "port.ac_3ph.v_ll_rms", "DESIGN_WIDE", v(415))]


def line_currents(s, run_id, points):
    """{point key: (status, I_L)} of the line-current analysis."""
    o = outputs(s, run_id)
    return {p: (o[(CURRENT, "i_l", p.split("/")[-1])]["status"], o[(CURRENT, "i_l", p.split("/")[-1])]["value"])
            for p in points}


SWEEP_D14 = {"ranges": {"p_out": rng(20, 100, "kW", P_BIND), "power_factor": rng(0.9, 1.0, "", PF_BIND),
                        "ambient_temperature": rng(0, 40, "degC")},
             "generators": [{"key": "S", "kind": "SWEEP",
                             "variables": {"p_out": {"steps": 5}, "power_factor": {"values": [0.9, 0.95, 1.0]},
                                           "ambient_temperature": {"steps": 2}}}]}


# ================================================================== acceptance 6 (and 1): D.14.1 over the generated set
def test_a_sweep_of_30_points_runs_the_line_current_at_every_point_with_the_worksheet_values(stack):
    """D.14.1: "A FIXTURE sweep for engineering study generates 5 load levels × 3 PF × 2 ambient = 30 contexts.
    `ac.three_phase_current` runs once on arrays of length 30 … I_L = 139.12 A at PF 1.00, 146.44 A at 0.95, 154.58 A
    at 0.90" (P = 100 kW, V_LL = 415 V)."""
    s = stack
    rev = design(s)
    put(s, rev, *base_values(), param(AC, "port.ac_3ph.pf", op("OP1"), v(0.95, "")))
    body = generate(s, rev, SWEEP_D14)
    assert len(keys(body)) == 30 and body["added"] == keys(body) and body["removed"] == [] and body["changed"]
    pts = gen_points(s, rev)
    assert sorted({c["p_out"] for c in pts.values()}) == [20, 40, 60, 80, 100]
    assert sorted({c["power_factor"] for c in pts.values()}) == [0.9, 0.95, 1.0]
    assert sorted({c["ambient_temperature"] for c in pts.values()}) == [0, 40]
    planned(s, rev, k(CURRENT))
    out = run(s, rev)
    got = line_currents(s, out["id"], pts)
    assert {st for st, _ in got.values()} == {"OK"}
    for key, c in pts.items():
        ref = pm.three_phase_line_current(c["p_out"] * 1e3, 415, c["power_factor"])
        assert got[key][1] == pytest.approx(ref, rel=1e-12), key
    at_100 = {c["power_factor"]: round(got[key][1], 2) for key, c in pts.items() if c["p_out"] == 100}
    assert at_100 == {1.0: 139.12, 0.95: 146.44, 0.9: 154.58}
    # the hand-made point keeps its entered PF; the plan lists every point, the hand-made one too
    assert outputs(s, out["id"])[(CURRENT, "i_l", "OP1")]["value"] == pytest.approx(146.44, abs=0.005)
    plan = s.call("GET", f"/runs/{out['id']}/evidence", 200)["document"]["plan"]
    assert plan["operating_points"] == sorted([*pts, op("OP1")])
    # every generated context records its generator and parent envelope version (E.6)
    ctxs = {c["key"]: c for c in s.call("GET", f"/revisions/{rev}/contexts", 200, params={"limit": 200})["items"]}
    env = s.call("GET", f"/envelopes/{envelope_id(s, rev)}", 200)
    for key in pts:
        g = ctxs[key]["generation"]
        assert (g["envelope"], g["generator"], g["kind"], g["envelope_version"], g["generator_version"]) == (
            ENV, "S", "SWEEP", env["generation"]["version"], G.GENERATOR_VERSION)
        assert ctxs[key]["context_type"] == "OPERATING_POINT" and ctxs[key]["envelope_key"] == ENV
        assert g["coordinates"]["power_factor"]["binds"] == PF_BIND
    assert ctxs[op("OP1")]["generation"] is None
    assert env["named_points"] == [op("OP1")]


# ================================================================== acceptance 1: corners, exclusions, named points
def test_corners_are_the_combinations_of_the_bounds_minus_the_exclusions_and_named_points_are_explicit(stack):
    """E.6: "CORNERS: the 2^n combinations of range bounds, filtered by declared exclusions"; "NAMED: explicit points"."""
    s = stack
    rev = design(s)
    put(s, rev, *base_values())
    spec = {"ranges": {"p_out": rng(50, 100, "kW", P_BIND), "power_factor": rng(0.8, 1.0, "", PF_BIND),
                       "ambient_temperature": rng(-10, 45, "degC")},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["p_out", "power_factor", "ambient_temperature"],
                            "exclude": [{"p_out": "lo", "power_factor": "lo"}]},
                           {"key": "N", "kind": "NAMED", "points": {"RATED": {"p_out": 100, "power_factor": 0.95}}}]}
    body = generate(s, rev, spec)
    pts = gen_points(s, rev)
    corners = {key: c for key, c in pts.items() if key.startswith(f"{ENV}/C-")}
    combos = {(c["p_out"], c["power_factor"], c["ambient_temperature"]) for c in corners.values()}
    assert combos == {(p, f, t) for p in (50, 100) for f in (0.8, 1.0) for t in (-10, 45)} - {(50, 0.8, -10), (50, 0.8, 45)}
    assert len(corners) == 6 and pts[f"{ENV}/RATED"] == {"p_out": 100, "power_factor": 0.95}
    assert len(keys(body)) == 7
    planned(s, rev, k(CURRENT))
    out = run(s, rev)
    got = line_currents(s, out["id"], pts)
    assert got[f"{ENV}/RATED"] == ("OK", pytest.approx(146.44, abs=0.005))
    worst = max(got.values(), key=lambda x: x[1])
    assert worst[1] == pytest.approx(pm.three_phase_line_current(100e3, 415, 0.8), rel=1e-12)


# ================================================================== acceptance 2: stable keys
def test_the_same_specification_gives_the_same_keys_whatever_the_order_or_the_unit_and_changes_nothing(stack):
    """E.6: "Re-generation with the same envelope version and generator settings gives identical context keys, so
    results stay comparable across runs"."""
    s = stack
    rev = design(s)
    first = generate(s, rev, SWEEP_D14)
    again = generate(s, rev, SWEEP_D14)
    assert keys(again) == keys(first) and (again["added"], again["removed"], again["changed"]) == ([], [], False)
    assert again["envelope"]["generation"]["version"] == first["envelope"]["generation"]["version"]
    # the same points written in another order and in other units (W instead of kW, values listed backwards)
    other = {"ranges": {"ambient_temperature": rng(0, 40, "degC"), "power_factor": rng(0.9, 1.0, "", PF_BIND),
                        "p_out": rng(20000, 100000, "W", P_BIND)},
             "generators": [{"key": "S", "kind": "SWEEP",
                             "variables": {"ambient_temperature": {"values": [40, 0]},
                                           "power_factor": {"values": [1.0, 0.95, 0.9]},
                                           "p_out": {"values": [100000, 80000, 60000, 40000, 20000]}}}]}
    body = generate(s, rev, other)
    assert keys(body) == keys(first) and (body["added"], body["removed"]) == ([], [])
    # the keys are a pure function of the generator key and the coordinates (no database, no ids)
    spec = G.normalise(SWEEP_D14)
    assert [p.key for p in G.points(ENV, spec)] == keys(first)
    assert keys(first) == [p.key for p in G.points(ENV, G.normalise(json.loads(json.dumps(SWEEP_D14))))]


def test_adding_a_range_or_a_generator_renames_nothing_and_a_changed_range_keeps_the_unchanged_points(stack):
    """E.6 stable keys (DR-071 item 2): a new range or generator adds points only; a moved bound replaces the points
    at that bound and keeps the others; each added or removed point has a recorded reason."""
    s = stack
    rev = design(s)
    base = {"ranges": {"p_out": rng(50, 100, "kW", P_BIND), "power_factor": rng(0.8, 1.0, "", PF_BIND)},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["p_out", "power_factor"]}]}
    first = keys(generate(s, rev, base))
    assert len(first) == 4
    wider = json.loads(json.dumps(base))
    wider["ranges"]["ambient_temperature"] = rng(0, 40, "degC")
    wider["generators"].append({"key": "T", "kind": "SWEEP", "variables": {"ambient_temperature": {"steps": 3}}})
    body = generate(s, rev, wider)
    assert body["removed"] == [] and set(first) <= set(keys(body)) and len(body["added"]) == 3
    assert {body["reasons"][x] for x in body["added"]} == {"added: generator T added"}
    moved = json.loads(json.dumps(wider))
    moved["ranges"]["power_factor"]["lo"] = 0.85
    body = generate(s, rev, moved)
    pts = gen_points(s, rev)
    kept_hi = sorted(x for x in first if pts.get(x, {}).get("power_factor") == 1.0)
    assert len(kept_hi) == 2 and set(kept_hi) <= set(body["kept"])            # the PF-hi corners keep their keys
    assert len(body["removed"]) == 2 and len(body["added"]) == 2
    assert {body["reasons"][x] for x in body["removed"] + body["added"]} == {
        "removed: range of power_factor changed", "added: range of power_factor changed"}
    last = body["envelope"]["generation"]["last_regeneration"]
    assert (last["removed"], last["added"], last["reasons"]) == (body["removed"], body["added"], body["reasons"])


# ================================================================== acceptance 3: limit
def test_more_points_than_the_limit_are_refused_and_nothing_is_written(stack, database):
    s = stack
    rev = design(s)
    big = {"ranges": {"p_out": rng(10, 100, "kW"), "power_factor": rng(0.5, 1.0, "")},
           "generators": [{"key": "S", "kind": "SWEEP", "variables": {"p_out": {"steps": 50}, "power_factor": {"steps": 21}}}]}
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=big), 422, "GENERATOR_POINT_LIMIT")
    assert (e["details"]["points"], e["details"]["limit"]) == (1050, 1000)
    small = json.loads(json.dumps(big)) | {"max_points": 20}
    small["generators"][0]["variables"] = {"p_out": {"steps": 5}, "power_factor": {"steps": 5}}
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=small), 422, "GENERATOR_POINT_LIMIT")
    assert (e["details"]["points"], e["details"]["limit"]) == (25, 20)
    huge = {"ranges": {"p_out": rng(10, 100, "kW"), "power_factor": rng(0.5, 1.0, ""), "soc": rng(0, 1, "")},
            "generators": [{"key": "S", "kind": "SWEEP", "variables": {x: {"steps": 1000} for x in ("p_out", "power_factor", "soc")}}]}
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=huge), 422, "GENERATOR_POINT_LIMIT")
    assert "before exclusions" in e["detail"]
    with psycopg.connect(database) as c:
        assert c.execute("SELECT count(*) FROM wp3.operating_context WHERE design_revision_id = %s AND generation IS NOT NULL",
                         (rev,)).fetchone()[0] == 0
        assert c.execute("SELECT generation FROM wp3.operating_envelope WHERE design_revision_id = %s", (rev,)).fetchone()[0] is None
    # exactly at the limit is allowed
    small["generators"][0]["variables"] = {"p_out": {"steps": 4}, "power_factor": {"steps": 5}}
    assert len(keys(generate(s, rev, small))) == 20


# ================================================================== acceptance 4: UNKNOWN bounds
def test_a_corner_at_an_unknown_bound_is_unknown_input_and_never_the_design_wide_value(stack):
    """B.5: "An UNKNOWN variable makes every dependent evaluation at that point UNKNOWN (AIB AP-12)"; CLAUDE.md "UNKNOWN
    is never defaulted". The DESIGN_WIDE P of 100 kW must not stand in for the UNKNOWN lower bound of the corner."""
    s = stack
    rev = design(s)
    put(s, rev, *base_values())
    spec = {"ranges": {"p_out": rng(None, 100, "kW", P_BIND), "power_factor": rng(0.9, 1.0, "", PF_BIND)},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["p_out", "power_factor"]}]}
    generate(s, rev, spec)
    pts = gen_points(s, rev)
    assert sorted((c["p_out"] is None, c["power_factor"]) for c in pts.values()) == [
        (False, 0.9), (False, 1.0), (True, 0.9), (True, 1.0)]
    ctxs = {c["key"]: c for c in s.call("GET", f"/revisions/{rev}/contexts", 200)["items"]}
    assert {ctxs[x]["variables"]["p_out"] for x in pts if pts[x]["p_out"] is None} == {"UNKNOWN"}
    planned(s, rev, k(CURRENT))
    out = run(s, rev)
    got = line_currents(s, out["id"], pts)
    for key, c in pts.items():
        if c["p_out"] is None:
            assert got[key] == ("UNKNOWN_INPUT", None), key
        else:
            assert got[key] == ("OK", pytest.approx(pm.three_phase_line_current(100e3, 415, c["power_factor"]))), key
    # the two UNKNOWN corners are different points (lo of P with PF lo / hi), with keys of their own
    assert len({x for x in pts if pts[x]["p_out"] is None}) == 2


def test_a_sweep_over_a_range_with_an_unknown_bound_is_refused(stack):
    s = stack
    rev = design(s)
    for var_spec in ({"steps": 3}, {"values": [0.95]}):
        spec = {"ranges": {"power_factor": rng(0.9, None, "", PF_BIND)},
                "generators": [{"key": "S", "kind": "SWEEP", "variables": {"power_factor": var_spec}}]}
        e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=spec), 422,
                    "ENVELOPE_RANGE_UNKNOWN")
        assert e["details"] == {"generator": "S", "variable": "power_factor"}
    # a named point inside the known side of a half-UNKNOWN range is accepted, outside it is refused
    named = {"ranges": {"power_factor": rng(0.9, None, "", PF_BIND)},
             "generators": [{"key": "N", "kind": "NAMED", "points": {"LOW": {"power_factor": 0.85}}}]}
    problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=named), 422, "PARAM_RANGE_VIOLATION")
    named["generators"][0]["points"] = {"HIGH": {"power_factor": 0.97}, "UNKNOWN_PF": {"power_factor": None}}
    assert sorted(keys(generate(s, rev, named))) == [f"{ENV}/HIGH", f"{ENV}/UNKNOWN_PF"]


# ================================================================== acceptance 5: validation
@pytest.mark.parametrize("change,code,field", [
    (lambda sp: sp["ranges"].update(mode_x=rng(0, 1)), "REQ_SCHEMA_INVALID", None),     # not snake: caught below
    (lambda sp: sp["ranges"].update(f_out=rng(40, 60, "Hz")), "CONTEXT_VARIABLE_NOT_OPERATING", None),
    (lambda sp: sp["ranges"]["power_factor"].update(lo=1.2), "REQ_SCHEMA_INVALID", "generation.ranges.power_factor"),
    (lambda sp: sp["ranges"]["power_factor"].update(unit="V"), "UNIT_DIMENSION_MISMATCH", "generation.ranges.power_factor"),
    (lambda sp: sp["ranges"]["power_factor"].update(unit="bogus_unit"), "REQ_SCHEMA_INVALID",
     "generation.ranges.power_factor.unit"),
    (lambda sp: sp["ranges"]["power_factor"].update(binds={"definition": "port.dc_bus.v_dc", "path": DC}),
     "CONFIGURABILITY_VIOLATION", "generation.ranges.power_factor.binds"),
    (lambda sp: sp["ranges"]["power_factor"].update(binds={"definition": "port.ac_3ph.pf", "path": DC}),
     "BINDABLE_TYPE_MISMATCH", "generation.ranges.power_factor.binds"),
    (lambda sp: sp["ranges"]["power_factor"].update(binds={"definition": "port.ac_3ph.nope", "path": AC}),
     "DEFINITION_NOT_FOUND", "generation.ranges.power_factor.binds"),
    (lambda sp: sp["ranges"]["power_factor"].update(binds={"definition": "port.ac_3ph.pf", "path": f"{STAGE}:NOPE"}),
     "PATH_NOT_FOUND", "generation.ranges.power_factor.binds"),
    (lambda sp: sp["generators"].append({"key": "P", "kind": "PROFILE"}), "REQ_SCHEMA_INVALID", "generation.generators[1].kind"),
    (lambda sp: sp["generators"].append({"key": "C", "kind": "CORNERS", "variables": ["power_factor"]}),
     "REQ_SCHEMA_INVALID", "generation.generators[1].key"),
    (lambda sp: sp["generators"][0]["variables"].append("soc"), "REQ_SCHEMA_INVALID", "generation.generators[0].variables"),
    (lambda sp: sp["generators"][0].update(exclude=[{"power_factor": "middle"}]), "REQ_SCHEMA_INVALID",
     "generation.generators[0].exclude[0].power_factor"),
    (lambda sp: sp.update(max_points=5000), "REQ_SCHEMA_INVALID", "generation.max_points"),
], ids=["variable-name", "not-operating", "lo-above-hi", "unit-dimension", "unit-unknown", "derived-definition",
        "wrong-element", "unknown-definition", "unknown-path", "profile", "duplicate-key", "no-range", "bad-exclusion",
        "limit-above-platform"])
def test_every_part_of_the_specification_is_checked(stack, database, change, code, field):
    s = stack
    rev = design(s)
    spec = {"ranges": {"power_factor": rng(0.9, 1.0, "", PF_BIND)},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["power_factor"]}]}
    change(spec)
    if "mode_x" in spec["ranges"]:
        spec["ranges"]["Mode-X"] = spec["ranges"].pop("mode_x")
        field = "generation.ranges.Mode-X"
    status = {"DEFINITION_NOT_FOUND": 404, "PATH_NOT_FOUND": 404}.get(code, 422)
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=spec), status, code)
    if field:
        assert e["details"]["field"] == field
    with psycopg.connect(database) as c:
        assert c.execute("SELECT count(*) FROM wp3.operating_context WHERE design_revision_id = %s AND generation IS NOT NULL",
                         (rev,)).fetchone()[0] == 0


def test_a_generated_value_outside_the_definitions_validity_range_is_refused_not_clamped(stack):
    """CLAUDE.md "out-of-validity results are reported, never extrapolated silently"; PR-S2ST-003: a value outside the
    declared validity range is refused at entry. FIXTURE params.core with a validity range on PF (0, 1]."""
    s = stack
    rev = design(s)
    spec = {"ranges": {"power_factor": rng(0.9, 1.0, "", PF_BIND)},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["power_factor"]}]}
    assert len(keys(generate(s, rev, spec))) == 2                           # no validity range declared: accepted
    doc = copy.deepcopy(load_file(FIX / "params.core@1.4.0.json"))
    doc["version"] = "1.99.1"
    doc["label"] = "FIXTURE S3-ENV: PF with a validity range (0, 1]"
    (pf,) = [d for d in doc["definitions"] if d["key"] == "port.ac_3ph.pf"]
    assert "validity" not in pf
    pf["validity"] = {"min": 0, "max": 1, "min_exclusive": True}
    publish(s, doc)
    spec["ranges"]["power_factor"]["hi"] = 1.05
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=spec), 422, "PARAM_RANGE_VIOLATION")
    assert e["details"]["field"] == "generation.ranges.power_factor"
    assert sorted(gen_points(s, rev).values(), key=lambda c: c["power_factor"]) == [{"power_factor": 0.9}, {"power_factor": 1.0}]


# ================================================================== acceptance 7, 8: governing context, regeneration
def _rule_design(s, version):
    """The OI-064 ``or`` rule (TC-91: min_over v_dc_lo ≥ V_req OR max_over v_dc_lo ≥ V_req) and the line current, on
    a design whose generated points set P, PF and v_dc_lo (FIXTURE binding of the variable v_in_min)."""
    packages, inv = fixture_packages("or_rule_env", [], {CURRENT: "ac.three_phase_current"}, version=version,
                                     constraints=[_or_rule()])
    publish(s, *packages)
    rev = design(s, inv=inv)
    put(s, rev, *base_values(), param(AC, "port.ac_3ph.pf", op("OP1"), v(0.95, "")),
        param(DC, "port.dc_bus.v_dc_lo", "DESIGN_WIDE", v(550)))
    assert s.client.post(f"/api/v1/revisions/{rev}/requirements", json=REQ_M | {"key": "REQ-V-01", "value": 600}
                         ).status_code == 201
    assert s.client.post(f"/api/v1/revisions/{rev}/allocations", json={
        "requirement": "REQ-V-01", "kind": "DIRECT", "stage_path": STAGE, "constraint_key": "TC-91",
        "input_definition": "port.ac_3ph.v_ll_rms_required", "input_bind": "self:AC_OUT"}).status_code == 201
    planned(s, rev, k(CURRENT))
    return rev


def _rule_spec(p_hi=100):
    return {"ranges": {"p_out": rng(80, p_hi, "kW", P_BIND), "power_factor": rng(0.95, 0.95, "", PF_BIND),
                       "v_in_min": rng(500, 700, "V", {"definition": "port.dc_bus.v_dc_lo", "path": DC})},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["p_out", "power_factor", "v_in_min"]}]}


def test_the_governing_context_over_generated_points_is_a_generated_point_and_the_deciding_branch_is_recorded(stack):
    """D.7: "The governing context of an ENVELOPE_AGGREGATE result is the arg-max or arg-min, with ties broken by
    canonical context key"; OI-064 (evaluator 1.1.0): the governing context is that of the deciding branch."""
    s = stack
    rev = _rule_design(s, 31)
    body = generate(s, rev, _rule_spec())
    assert len(keys(body)) == 4                                   # PF lo = hi: one value, so 2 × 1 × 2 corners
    pts = gen_points(s, rev)
    out = run(s, rev)
    (rule,) = results(s, out["id"])["results"]
    at_700 = sorted(x for x, c in pts.items() if c["v_in_min"] == 700)
    at_500 = sorted(x for x, c in pts.items() if c["v_in_min"] == 500)
    # min over the envelope is 500 V (branch 1 false), max is 700 V (branch 2 decides); the tie between the two 700 V
    # corners goes to the smaller canonical key
    assert (rule["result"], rule["governing_context_key"]) == ("PASS", at_700[0])
    assert rule["explanation"]["deciding_branches"] == ["or = T: decided by argument 2 of 2"]
    assert [t for t in rule["explanation"]["trace"] if t.startswith("governing_context=")] == [
        f"governing_context={at_500[0]} (min_over)", f"governing_context={at_700[0]} (max_over)"]


def test_regenerating_after_a_range_change_stales_exactly_the_results_of_the_points_that_disappeared(stack):
    """P.2 ST-2/ST-7 with generated points: the points at P = 100 kW disappear when the range ends at 90 kW. Their line
    currents are "no longer computed" — although the DESIGN_WIDE P is 100 kW, the value they read, so a fallback to
    DESIGN_WIDE would have left them falsely current. The points at 80 kW keep their keys and stay current; the rule
    over the envelope reads other points now and is stale."""
    s = stack
    rev = _rule_design(s, 32)
    generate(s, rev, _rule_spec())
    before = gen_points(s, rev)
    old = run(s, rev)
    body = generate(s, rev, _rule_spec(p_hi=90))
    gone = sorted(x for x, c in before.items() if c["p_out"] == 100)
    stay = sorted(x for x, c in before.items() if c["p_out"] == 80)
    assert body["removed"] == gone and sorted(body["kept"]) == stay and len(body["added"]) == 2
    assert {body["reasons"][x] for x in gone} == {"removed: range of p_out changed"}
    assert body["impact"] | {"preview": None} == {
        "stale_runs": 1, "stale_outputs": 2, "stale_constraint_results": 1, "newly_stale_outputs": 2,
        "newly_stale_constraint_results": 1, "completeness": "COMPLETE", "preview": None}
    res = results(s, old["id"])
    stale = {o["context_key"]: o["stale_reasons"] for o in res["method_outputs"] if o["calc_stale"]}
    assert sorted(stale) == gone
    assert all(any(r.startswith("no longer computed") for r in why) for why in stale.values())
    assert {o["context_key"] for o in res["method_outputs"] if not o["calc_stale"]} == {*stay, op("OP1")}
    (rule,) = res["results"]
    assert rule["calc_stale"] and any("operating points" in r for r in rule["stale_reasons"])
    assert s.call("GET", f"/runs/{old['id']}", 200)["staleness"]["current"] is False
    # a new run computes the new points; nothing of it is stale
    new = run(s, rev)
    assert not [o for o in results(s, new["id"])["method_outputs"] if o["calc_stale"]]
    got = line_currents(s, new["id"], gen_points(s, rev))
    assert sorted(round(x[1], 2) for x in got.values()) == sorted(
        [round(pm.three_phase_line_current(p * 1e3, 415, 0.95), 2) for p in (80, 80, 90, 90)])
    # regenerating the same specification again changes nothing and stales nothing more
    again = generate(s, rev, _rule_spec(p_hi=90))
    assert (again["changed"], again["impact"]["newly_stale_outputs"], again["impact"]["stale_runs"]) == (False, 0, 1)


def test_binding_a_kept_coordinate_keeps_its_results_current_and_a_moved_coordinate_makes_new_points(stack):
    """Binding a coordinate that the points already have (P = 100 kW, equal to the DESIGN_WIDE value) keeps their keys
    and their results current: they read the same value. Moving the coordinate makes new points and stales the old
    results ("no longer computed")."""
    s = stack
    rev = design(s)
    put(s, rev, *base_values(), param(AC, "port.ac_3ph.pf", op("OP1"), v(0.95, "")))
    spec = {"ranges": {"power_factor": rng(0.9, 1.0, "", PF_BIND), "p_out": rng(100, 100, "kW")},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["power_factor", "p_out"]}]}
    generate(s, rev, spec)
    planned(s, rev, k(CURRENT))
    old = run(s, rev)
    spec["ranges"]["p_out"] = rng(100, 100, "kW", P_BIND)        # P now bound: same keys, the points read it in-layer
    body = generate(s, rev, spec)
    assert (body["added"], body["removed"], len(body["kept"])) == ([], [], 2)
    # the value read is the same 100 kW but its source changed from the DESIGN_WIDE entry to the point's own layer;
    # the fingerprint covers the value, so the results stay current (the same input), and the run is not current
    res = results(s, old["id"])
    assert not [o for o in res["method_outputs"] if o["calc_stale"]]
    assert s.call("GET", f"/runs/{old['id']}", 200)["staleness"]["current"] is False
    spec["ranges"]["p_out"] = rng(90, 90, "kW", P_BIND)
    body = generate(s, rev, spec)
    assert len(body["removed"]) == 2 and len(body["added"]) == 2         # P is a coordinate: new points
    assert body["impact"]["newly_stale_outputs"] == 2


# ================================================================== acceptance 9: entered values protected
def test_an_entered_value_cannot_compete_with_a_generated_one_and_used_points_are_not_deleted(stack, database):
    s = stack
    rev = design(s)
    put(s, rev, *base_values())
    spec = {"ranges": {"power_factor": rng(0.9, 1.0, "", PF_BIND)},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["power_factor"]}]}
    generate(s, rev, spec)
    pts = gen_points(s, rev)
    lo = next(x for x, c in pts.items() if c["power_factor"] == 0.9)
    r = put(s, rev, param(AC, "port.ac_3ph.pf", lo, v(0.95, "")), status=409)
    assert r.json()["code"] == "GENERATED_VALUE_CONFLICT" and r.json()["details"]["context_key"] == lo
    put(s, rev, param(DC, "port.dc_bus.esr", lo, v(15, "mohm")))        # another binding at the point: allowed
    moved = json.loads(json.dumps(spec))
    moved["ranges"]["power_factor"]["lo"] = 0.85
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=moved), 409,
                "GENERATED_POINT_IN_USE")
    assert e["details"]["points"] == [lo]
    assert gen_points(s, rev) == pts                                      # nothing changed
    # a kept point with an entered value of a binding the new specification sets is refused too
    put(s, rev, param(AC, "port.ac_3ph.p", lo, v(90, "kW")))
    bind_p = json.loads(json.dumps(spec))
    bind_p["ranges"]["p_out"] = rng(100, 100, "kW", P_BIND)
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=bind_p), 409,
                "GENERATED_VALUE_CONFLICT")
    assert e["details"]["values"] == [f"port.ac_3ph.p at {lo}"]


# ================================================================== acceptance 10, 11: frozen designs, earlier designs
def _frozen_sweep(s):
    rev = design(s)
    put(s, rev, *base_values(), param(AC, "port.ac_3ph.pf", op("OP1"), v(0.95, "")))
    generate(s, rev, SWEEP_D14 | {"generators": [{"key": "S", "kind": "SWEEP", "variables": {
        "p_out": {"steps": 3}, "power_factor": {"values": [0.9, 1.0]}}}]})
    planned(s, rev, k(CURRENT))
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    return rev, out


def test_a_frozen_revision_with_generated_points_replays_identically_and_refuses_generation(stack):
    s = stack
    rev = design(s)
    generate(s, rev, SWEEP_D14)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=SWEEP_D14), 409, "REVISION_NOT_EDITABLE")
    rev, out = _frozen_sweep(s)
    pts = gen_points(s, rev)
    assert len(pts) == 6
    problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=SWEEP_D14), 409, "REVISION_FROZEN")
    problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate"), 409, "REVISION_FROZEN")
    ver = s.call("POST", f"/revisions/{rev}/lockfile:verify", 200)
    assert ver["content_hash_ok"] is True and not [m for m in ver["mismatches"] if "GENERATED" in m]
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    (r,) = rp["runs"]
    assert (rp["outcome"], r["result"], r["replay_output_hash"]) == ("REPRODUCED", "REPRODUCED", out["output_hash"])
    # a child draft copies the generated points and the specification, so they can be regenerated there
    variant = s.call("GET", f"/revisions/{rev}", 200)["variant_id"]
    child = s.call("POST", f"/variants/{variant}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    assert gen_points(s, child) == pts
    assert s.call("GET", f"/envelopes/{envelope_id(s, child)}", 200)["generation"]["spec"] == \
        s.call("GET", f"/envelopes/{envelope_id(s, rev)}", 200)["generation"]["spec"]
    body = generate(s, child, None)                                    # regenerate from the stored specification
    assert (body["changed"], body["added"], body["removed"]) == (False, [], [])


@pytest.mark.parametrize("statement,table,what", [
    (("UPDATE wp3.operating_context SET variables = jsonb_set(variables, '{power_factor}', '0.91') "
      "WHERE design_revision_id = %s AND generation IS NOT NULL AND (variables->>'power_factor')::float = 0.9"),
     "wp3.operating_context", "content_hash"),
    (("UPDATE wp3.operating_context SET generation = jsonb_set(generation, '{coordinates,power_factor,value}', '0.91') "
      "WHERE design_revision_id = %s AND generation IS NOT NULL AND (variables->>'power_factor')::float = 0.9"),
     "wp3.operating_context", "GENERATED_POINTS"),
    (("UPDATE wp3.operating_envelope SET generation = jsonb_set(generation, '{spec,max_points}', '999') "
      "WHERE design_revision_id = %s"), "wp3.operating_envelope", "GENERATED_POINTS"),
    (("DELETE FROM wp3.operating_context WHERE id = (SELECT id FROM wp3.operating_context WHERE design_revision_id = %s "
      "AND generation IS NOT NULL ORDER BY key LIMIT 1)"), "wp3.operating_context", "GENERATED_POINTS"),
], ids=["point-variables", "point-coordinates", "specification", "point-deleted"])
def test_a_tampered_generated_point_or_specification_quarantines_the_replay(stack, database, statement, table, what):
    """Frozen content (S1 §4.6) and DR-071 item 6: the generated points must regenerate from the stored specification."""
    s = stack
    rev, _ = _frozen_sweep(s)
    if "DELETE" in statement:
        with psycopg.connect(database) as c:
            c.execute("ALTER TABLE platform.entity DISABLE TRIGGER USER")
        tamper(database, (statement, (rev,)), table=table)
        with psycopg.connect(database) as c:
            c.execute("ALTER TABLE platform.entity ENABLE TRIGGER USER")
    else:
        tamper(database, (statement, (rev,)), table=table)
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    mism = body["details"]["mismatches"]
    assert any(what in m for m in mism), mism
    assert any("content_hash differs" in m for m in mism)
    problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")     # quarantined


def test_a_revision_without_a_generation_specification_serialises_as_before(stack, database):
    """Acceptance 11: rows written before S3-ENV (generation NULL) serialise in the S1 form — envelopes [key, variables],
    contexts [key, type, envelope, legacy key, variables] — so earlier content hashes and replays are unchanged (the S2
    golden hashes are checked in tests/db/test_s3plan_api.py)."""
    from peep.db.session import unit_of_work
    from peep.parameters import revision_port as wp3_port
    s = stack
    rev = design(s, points=("OP1", "OP2"))
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp3", s.tenant) as c:
        doc = wp3_port.serialise(c, rev)
        assert [len(e) for e in doc["operating_envelopes"]] == [2]
        assert sorted(len(x) for x in doc["operating_contexts"]) == [5, 5, 5]
        assert wp3_port.generated_bindings(c, rev) == ([], [], []) and wp3_port.generation_findings(c, rev) == []
    generate(s, rev, SWEEP_D14)
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp3", s.tenant) as c:
        doc = wp3_port.serialise(c, rev)
        assert [len(e) for e in doc["operating_envelopes"]] == [3]
        assert sorted(len(x) for x in doc["operating_contexts"]) == [5] * 3 + [6] * 30


# ================================================================== acceptance 12: HTTP
def test_generation_is_tenant_scoped_checks_if_match_and_reads_back(stack, database):
    s = stack
    rev = design(s)
    eid = envelope_id(s, rev)
    other = Stack(database, uuid.uuid4().hex[:6], publish=False)
    problem(other.client.post(f"/api/v1/envelopes/{eid}:generate", json=SWEEP_D14), 404, "RESOURCE_NOT_FOUND")
    problem(other.client.get(f"/api/v1/envelopes/{eid}"), 404, "RESOURCE_NOT_FOUND")
    problem(s.client.get(f"/api/v1/envelopes/{uuid.uuid4()}"), 404, "RESOURCE_NOT_FOUND")
    problem(s.client.get(f"/api/v1/revisions/{uuid.uuid4()}/envelopes"), 404, "REVISION_NOT_FOUND")
    problem(s.client.post(f"/api/v1/envelopes/{eid}:generate"), 422, "REQ_SCHEMA_INVALID")       # nothing stored yet
    tag = s.client.get(f"/api/v1/revisions/{rev}").headers["ETag"]
    problem(s.client.post(f"/api/v1/envelopes/{eid}:generate", json=SWEEP_D14, headers={"If-Match": '"rev-1"'}), 409,
            "REVISION_CONFLICT")
    r = s.client.post(f"/api/v1/envelopes/{eid}:generate", json=SWEEP_D14, headers={"If-Match": tag})
    assert r.status_code == 200, r.text
    assert r.headers["ETag"] == s.client.get(f"/api/v1/revisions/{rev}").headers["ETag"] != tag
    env = s.call("GET", f"/envelopes/{eid}", 200)
    assert env["generation"]["spec"] == G.normalise(SWEEP_D14) and len(env["points"]) == 30
    assert env["generation"]["version"] == G.version(G.normalise(SWEEP_D14))
    (summary,) = s.call("GET", f"/revisions/{rev}/envelopes", 200)
    assert summary == {k_: env[k_] for k_ in ("id", "revision_id", "key", "variables", "generation", "named_points")} | {
        "generated_points": 30}                                  # PR-S3ENV-007: no points in the list
    # an AI actor may not generate (it may only propose, N-01) — checked in the service
    from peep.parameters.generation import EnvelopeGenerationImpl
    from peep.shared.actors import Actor, ActorKind
    from peep.shared.context import CallContext
    from peep.shared.errors import PortError
    with psycopg.connect(s.dsn) as conn, pytest.raises(PortError) as e:
        EnvelopeGenerationImpl(conn, s.tenant).generate(CallContext(actor=Actor(uuid.uuid4(), ActorKind.AI)),
                                                        uuid.UUID(eid), SWEEP_D14)
    assert e.value.code == "STATUS_NOT_PERMITTED"


def test_after_a_milestone_a_generator_cannot_set_a_locked_value_per_point(stack):
    """N-14 / PR-S2ST-015 (S2ST-N-10) swept to generated values: a new per-point value next to a value locked at a
    passed milestone is refused, as it is for an entered value in another context."""
    s = stack
    rev = design(s)
    locked = param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(100, "kW")) | {"lock_stage": "REQUIREMENTS_BASELINE"}
    put(s, rev, locked, param(AC, "port.ac_3ph.v_ll_rms", "DESIGN_WIDE", v(415)))
    spec = {"ranges": {"p_out": rng(80, 100, "kW", P_BIND)},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["p_out"]}]}
    assert len(keys(generate(s, rev, spec))) == 2                    # no milestone yet: allowed
    s.call("POST", f"/revisions/{rev}/milestones", 201, json={"lock_stage": "REQUIREMENTS_BASELINE"})
    spec["ranges"]["p_out"]["lo"] = 70
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=spec), 409, "LOCK_STAGE_PASSED")
    assert (e["details"]["definition"], e["details"]["field"]) == ("port.ac_3ph.p", "generation.ranges.p_out.binds")
    unbound = {"ranges": {"p_out": rng(70, 100, "kW")}, "generators": spec["generators"]}
    assert len(keys(generate(s, rev, unbound))) == 2                 # a label only: not a value, allowed


# ================================================================== review round 1 (PR-S3ENV-001…005)
def _input_net(s, version):
    """FIXTURE params.core with net.dc_rail.v_dc as an INPUT that takes OPERATING_POINT values (no shipped INPUT net
    definition exists; reviewer probe A)."""
    doc = copy.deepcopy(load_file(FIX / "params.core@1.4.0.json"))
    doc["version"], doc["label"] = version, "FIXTURE S3-ENV review: net.dc_rail.v_dc as INPUT"
    (d,) = [x for x in doc["definitions"] if x["key"] == "net.dc_rail.v_dc"]
    d["behaviour"], d["configurability"], d["contexts"] = "INPUT", "ENTERED", ["DESIGN_WIDE", "OPERATING_POINT"]
    publish(s, doc)


def _nets(database, rev):
    with psycopg.connect(database) as c:
        active = [r[0] for r in c.execute("SELECT net_path FROM wp4a.net_instance WHERE design_revision_id = %s AND "
                                          "merged_into IS NULL AND domain_kind = 'DC_RAIL_POS'", (rev,)).fetchall()]
        aliases = [r[0] for r in c.execute("SELECT alias_path FROM wp4a.net_alias WHERE design_revision_id = %s",
                                           (rev,)).fetchall()]
    return active, aliases


def _layers(s, run_id, key):
    """{point: value read under ``key``} from the run's input snapshot (evidence document)."""
    doc = s.call("GET", f"/runs/{run_id}/evidence", 200)["document"]["inputs"]["bindings"]["__contexts__"]
    return {ck: layer.get(key) for ck, layer in doc.items() if ck != op("OP1")}


NET_DEF = "net.dc_rail.v_dc"


def test_a_net_bound_by_an_alias_path_is_keyed_by_its_current_path(stack, database):
    """PR-S3ENV-001: a net is found by an alias path too; the generated value must be keyed as entered values are, by
    the net's current path — otherwise the point silently reads the DESIGN_WIDE value."""
    s = stack
    _input_net(s, "1.99.7")
    rev = design(s)
    active, aliases = _nets(database, rev)
    alias = next(a for a in aliases if a.endswith("#P") and a not in active)
    put(s, rev, param(active[0], NET_DEF, "DESIGN_WIDE", v(650)))
    spec = {"ranges": {"v_in_min": rng(500, 700, "V", {"definition": NET_DEF, "path": alias})},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min"]}]}
    body = generate(s, rev, spec)
    assert body["envelope"]["generation"]["spec"]["ranges"]["v_in_min"]["binds"]["path"] == active[0]
    out = run(s, rev)
    got = _layers(s, out["id"], f"{NET_DEF}@{active[0]}")
    assert sorted(x["qty"]["value"] for x in got.values()) == [500.0, 700.0]
    assert not [f for f in out["findings"] if "GENERATED_BINDING_UNRESOLVED" in f]
    r = put(s, rev, param(active[0], NET_DEF, keys(body)[0], v(600)), status=409)
    assert r.json()["code"] == "GENERATED_VALUE_CONFLICT"


def test_a_net_merged_after_generation_still_receives_the_generated_values(stack, database):
    """PR-S3ENV-001: a port binding that merges the bound net after generation changes the net's current path; the run
    keys the generated values by the merged net's path, and regeneration rewrites the stored path."""
    from .test_api import F_S1, draft, element
    from .test_api import key as idem
    from .test_s3plan_api import DCL11, INV14, LINK
    s = stack
    _input_net(s, "1.99.8")
    _, rev = draft(s)
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=idem(), json={"stage_path": STAGE, "topology": INV14,
                                                                          "configuration": F_S1})
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=idem(), json={"stage_path": LINK, "topology": DCL11,
                                                                          "configuration": {}})
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("POST", f"/revisions/{rev}/envelopes", 201, json={"key": ENV, "variables": {}, "named_points": {"OP1": {}}})
    before = f"{STAGE}#P"
    spec = {"ranges": {"v_in_min": rng(500, 700, "V", {"definition": NET_DEF, "path": before})},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min"]}]}
    generate(s, rev, spec)
    planned(s, rev, k(CURRENT))                         # PR-S3ENV-015: a run with input fingerprints
    first = run(s, rev)
    assert sorted(x["qty"]["value"] for x in _layers(s, first["id"], f"{NET_DEF}@{before}").values()) == [500.0, 700.0]
    s.call("POST", f"/revisions/{rev}/port-bindings", 201,
           json={"port_a": element(s, rev, f"{LINK}:DC_2W")["id"], "port_b": element(s, rev, f"{STAGE}:DC_IN")["id"]})
    (now,) = _nets(database, rev)[0]
    assert now != before
    second = run(s, rev)
    assert sorted(x["qty"]["value"] for x in _layers(s, second["id"], f"{NET_DEF}@{now}").values()) == [500.0, 700.0]
    assert set(_layers(s, second["id"], f"{NET_DEF}@{before}").values()) == {None}
    # the input snapshot changed (the run is not current), but no result of the fingerprinted run read the net
    # quantity (no shipped method or rule reads an INPUT net quantity), so none is stale
    st = s.call("GET", f"/runs/{first['id']}", 200)["staleness"]
    assert (st["current"], st["fingerprinted"], st["stale_outputs"]) == (False, True, 0)
    body = generate(s, rev, None)                                   # the stored path is brought up to date
    assert body["changed"] and body["envelope"]["generation"]["spec"]["ranges"]["v_in_min"]["binds"]["path"] == now


def test_a_requested_definition_version_is_honoured_and_pinned(stack):
    """PR-S3ENV-003 (key@version honoured, as for entered values) and M08 (the bound definition's package is pinned in
    lockfile section A at generation, before any run)."""
    s = stack
    rev = design(s)
    for ver in ("1.99.2", "1.99.3"):                       # 1.99.3 is newer: a dropped version would resolve to it
        doc = copy.deepcopy(load_file(FIX / "params.core@1.4.0.json"))
        doc["version"], doc["label"] = ver, "FIXTURE S3-ENV review: another params.core version"
        publish(s, doc)
    spec = {"ranges": {"power_factor": rng(0.9, 1.0, "", {"definition": "port.ac_3ph.pf@1.99.2", "path": AC})},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["power_factor"]}]}
    body = generate(s, rev, spec)
    assert body["envelope"]["generation"]["spec"]["ranges"]["power_factor"]["binds"] == {
        "definition": "port.ac_3ph.pf", "path": AC, "version": "1.99.2"}
    spec["ranges"]["power_factor"]["binds"]["definition"] = "port.ac_3ph.pf@9.9.9"
    problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=spec), 404, "DEFINITION_NOT_FOUND")
    spec["ranges"]["power_factor"]["binds"]["definition"] = "port.ac_3ph.pf@latest"
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=spec), 422, "REQ_SCHEMA_INVALID")
    assert e["details"]["field"] == "generation.ranges.power_factor.binds.definition"
    # no parameter value uses 1.99.2: only the generation pin brings it into section A (the header is written at submit)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    a = {(x["package_id"], x["version"]) for x in s.call("GET", f"/revisions/{rev}/lockfile", 200)["A"]}
    assert ("params.core", "1.99.2") in a and ("params.core", "1.99.3") not in a


def test_a_specification_without_generators_is_refused_and_an_explicit_empty_list_clears(stack):
    """PR-S3ENV-004: ``{}`` meant as "regenerate" must not delete every point."""
    s = stack
    rev = design(s)
    generate(s, rev, SWEEP_D14)
    for body in ({}, {"ranges": SWEEP_D14["ranges"]}):
        e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=body), 422,
                    "REQ_SCHEMA_INVALID")
        assert e["details"]["field"] == "generation.generators"
    assert len(gen_points(s, rev)) == 30
    cleared = generate(s, rev, {"ranges": SWEEP_D14["ranges"], "generators": []})
    assert (len(cleared["removed"]), cleared["envelope"]["points"]) == (30, [])
    # M18: a remove-only regeneration records its reasons
    last = cleared["envelope"]["generation"]["last_regeneration"]
    assert last["added"] == [] and len(last["removed"]) == 30
    assert set(last["reasons"].values()) == {"removed: generator S removed"}


def test_after_a_milestone_unchanged_locked_values_may_be_regenerated(stack):
    """PR-S3ENV-002: only added or changed values of a locked binding are refused."""
    s = stack
    rev = design(s)
    locked = param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(100, "kW")) | {"lock_stage": "REQUIREMENTS_BASELINE"}
    put(s, rev, locked)
    spec = {"ranges": {"p_out": rng(80, 100, "kW", P_BIND), "ambient_temperature": rng(0, 40, "degC")},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["p_out"]}]}
    first = keys(generate(s, rev, spec))
    s.call("POST", f"/revisions/{rev}/milestones", 201, json={"lock_stage": "REQUIREMENTS_BASELINE"})
    assert generate(s, rev, None)["changed"] is False                                  # no-op
    spec["generators"].append({"key": "T", "kind": "SWEEP", "variables": {"ambient_temperature": {"steps": 2}}})
    body = generate(s, rev, spec)                                                       # unrelated generator
    assert set(first) <= set(keys(body)) and len(body["added"]) == 2
    spec["generators"].append({"key": "N", "kind": "NAMED", "points": {"HALF": {"p_out": 90}}})
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=spec), 409, "LOCK_STAGE_PASSED")
    assert e["details"]["points"] == [f"{ENV}/HALF"]                                   # a new value is refused


def test_an_entered_value_at_another_element_of_a_generated_point_is_accepted(stack):
    """M04: the conflict check compares the element too — the same definition at another port is not the generated
    binding (v_dc_lo bound at the inverter's DC_IN, entered at the DC link's DC_2W)."""
    from .test_s3plan_api import LINK
    s = stack
    rev = design(s)
    spec = {"ranges": {"v_in_min": rng(500, 700, "V", {"definition": "port.dc_bus.v_dc_lo", "path": DC})},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min"]}]}
    pt = keys(generate(s, rev, spec))[0]
    put(s, rev, param(f"{LINK}:DC_2W", "port.dc_bus.v_dc_lo", pt, v(600)))
    r = put(s, rev, param(DC, "port.dc_bus.v_dc_lo", pt, v(600)), status=409)
    assert r.json()["code"] == "GENERATED_VALUE_CONFLICT"


def test_a_generated_context_that_the_specification_does_not_give_is_a_finding(stack, database):
    """M13: verification lists a stored generated point that the specification no longer gives."""
    s = stack
    rev, _ = _frozen_sweep(s)
    cid = uuid.uuid4()
    with psycopg.connect(database) as c:
        tenant, env_id, gen = c.execute(
            "SELECT o.tenant_id, o.envelope_id, o.generation FROM wp3.operating_context o WHERE o.design_revision_id = %s "
            "AND o.generation IS NOT NULL ORDER BY key LIMIT 1", (rev,)).fetchone()
        for t in ("platform.entity", "wp3.operating_context"):
            c.execute(f"ALTER TABLE {t} DISABLE TRIGGER USER")
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,'OPERATING_CONTEXT',true,'CONTENT',%s)", (tenant, cid, rev))
        c.execute("INSERT INTO wp3.operating_context (tenant_id, id, design_revision_id, context_type, envelope_id, key, "
                  "variables, generation) VALUES (%s,%s,%s,'OPERATING_POINT',%s,%s,'{}',%s)",
                  (tenant, cid, rev, env_id, f"{ENV}/S-000000000000", json.dumps(gen)))
        for t in ("platform.entity", "wp3.operating_context"):
            c.execute(f"ALTER TABLE {t} ENABLE TRIGGER USER")
    ver = s.call("POST", f"/revisions/{rev}/lockfile:verify", 200)
    assert f"GENERATED_POINTS: envelope {ENV}: stored point {ENV}/S-000000000000 is not given by the specification" \
        in ver["mismatches"]


# ================================================================== review round 2 (PR-S3ENV-010…016)
I1_NET, L1_NET = f"{STAGE}#P", "sys/dclink[1]#P"


def _unbound(s):
    """Inverter and DC link instantiated but not bound: two separate DC_RAIL_POS nets (reviewer round-2 probe)."""
    from .test_api import F_S1, draft
    from .test_api import key as idem
    from .test_s3plan_api import DCL11, INV14, LINK
    _, rev = draft(s)
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    for path, topo, cfg in ((STAGE, INV14, F_S1), (LINK, DCL11, {})):
        s.call("POST", f"/revisions/{rev}/stages", 201, headers=idem(), json={"stage_path": path, "topology": topo,
                                                                              "configuration": cfg})
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("POST", f"/revisions/{rev}/envelopes", 201, json={"key": ENV, "variables": {}, "named_points": {"OP1": {}}})
    return rev


def _bind(s, rev):
    from .test_api import element
    from .test_s3plan_api import LINK
    return s.client.post(f"/api/v1/revisions/{rev}/port-bindings",
                         json={"port_a": element(s, rev, f"{LINK}:DC_2W")["id"], "port_b": element(s, rev, DC)["id"]})


V_DC_LO = {"definition": "port.dc_bus.v_dc_lo", "path": DC}


def test_two_ranges_binding_one_definition_at_one_element_are_refused(stack):
    """PR-S3ENV-010: E.9 one value per binding; the last variable must never silently win (shipped INPUT
    ``port.dc_bus.v_dc_lo`` at ``DC_IN``)."""
    s = stack
    rev = design(s)
    spec = {"ranges": {"v_in_min": rng(500, 600, "V", V_DC_LO), "v_in_max": rng(700, 800, "V", V_DC_LO)},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min", "v_in_max"]}]}
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=spec), 422, "REQ_SCHEMA_INVALID")
    assert e["details"]["ranges"] == ["v_in_max", "v_in_min"] and e["details"]["field"] == "generation.ranges.v_in_min.binds"


def test_a_stored_duplicate_binding_is_a_run_finding_and_reads_unknown(stack, database):
    """PR-S3ENV-010 (2): a pair stored before the refusal (data change in a DRAFT) is a finding and UNKNOWN."""
    s = stack
    rev = design(s)
    spec = {"ranges": {"v_in_min": rng(500, 600, "V", V_DC_LO), "v_in_max": rng(700, 800, "V")},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min", "v_in_max"]}]}
    body = generate(s, rev, spec)
    stmt = ("UPDATE wp3.operating_context SET generation = jsonb_set(generation, '{coordinates,v_in_max,binds}', "
            "%s::jsonb) WHERE design_revision_id = %s AND generation IS NOT NULL")
    tamper(database, (stmt, (json.dumps(V_DC_LO), rev)), table="wp3.operating_context")
    put(s, rev, param(DC, "port.dc_bus.v_dc_lo", "DESIGN_WIDE", v(650)))
    out = run(s, rev)
    assert set(_layers(s, out["id"], f"port.dc_bus.v_dc_lo@{DC}").values()) == {None}
    assert len([f for f in out["findings"] if f.startswith("GENERATED_BINDING_DUPLICATE")]) == len(keys(body))


def test_a_merge_of_two_nets_with_generated_values_of_one_definition_is_refused(stack, database):
    """PR-S3ENV-011 (a); DR-019 / GC-03: after the merge one binding would take two values per point."""
    s = stack
    _input_net(s, "1.99.21")
    rev = _unbound(s)
    spec = {"ranges": {"v_in_min": rng(500, 700, "V", {"definition": NET_DEF, "path": I1_NET}),
                       "v_in_max": rng(600, 800, "V", {"definition": NET_DEF, "path": L1_NET})},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min", "v_in_max"]}]}
    generate(s, rev, spec)
    e = problem(_bind(s, rev), 409, "DUPLICATE_QUANTITY_BINDING")
    assert e["details"]["definition"] == NET_DEF
    assert len(_nets(database, rev)[0]) == 2                         # nothing merged


def test_a_merge_that_would_put_an_entered_value_on_a_generated_binding_is_refused(stack, database):
    """PR-S3ENV-011 (b): an entered value on the DC-link net at a generated point whose generator binds the inverter's
    net would be moved onto the generated binding by the merge."""
    s = stack
    _input_net(s, "1.99.22")
    rev = _unbound(s)
    spec = {"ranges": {"v_in_min": rng(500, 700, "V", {"definition": NET_DEF, "path": I1_NET})},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min"]}]}
    pt = keys(generate(s, rev, spec))[0]
    put(s, rev, param(L1_NET, NET_DEF, pt, v(555)))
    e = problem(_bind(s, rev), 409, "DUPLICATE_QUANTITY_BINDING")
    assert e["details"] == {"definition": NET_DEF, "context_key": pt}
    # without the competing value the merge is accepted
    with psycopg.connect(database) as c:
        c.execute("DELETE FROM wp3.parameter_instance WHERE design_revision_id = %s AND context_id = "
                  "(SELECT id FROM wp3.operating_context WHERE design_revision_id = %s AND key = %s)", (rev, rev, pt))
        c.execute("DELETE FROM platform.entity e WHERE e.kind = 'PARAMETER_INSTANCE' AND e.design_revision_id = %s AND "
                  "NOT EXISTS (SELECT 1 FROM wp3.parameter_instance p WHERE p.id = e.id)", (rev,))
    assert _bind(s, rev).status_code == 201


def test_an_unresolved_generated_binding_reads_unknown_where_the_method_reads_it(stack, database):
    """PR-S3ENV-012 (and N03…N05): a stored path that names nothing any more (data change in a DRAFT) makes the
    definition UNKNOWN at the point wherever it is read — never the DESIGN_WIDE value — with a run finding; an entered
    write of the definition at that point is not refused with 404."""
    s = stack
    rev = design(s)
    put(s, rev, *base_values())
    spec = {"ranges": {"p_out": rng(50, 80, "kW", P_BIND), "power_factor": rng(0.9, 0.9, "", PF_BIND)},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["p_out", "power_factor"]}]}
    pts = keys(generate(s, rev, spec))
    stmt = ("UPDATE wp3.operating_context SET generation = jsonb_set(generation, '{coordinates,p_out,binds,path}', "
            "'\"sys/inverter[9]:AC_OUT\"') WHERE design_revision_id = %s AND generation IS NOT NULL")
    tamper(database, (stmt, (rev,)), table="wp3.operating_context")
    planned(s, rev, k(CURRENT))
    out = run(s, rev)
    assert line_currents(s, out["id"], pts) == {p: ("UNKNOWN_INPUT", None) for p in pts}   # not 154.58 A (DESIGN_WIDE)
    assert len([f for f in out["findings"] if f.startswith("GENERATED_BINDING_UNRESOLVED")]) == 2
    put(s, rev, param(DC, "port.dc_bus.esr", pts[0], v(15, "mohm")))
    # PR-S3ENV-018 (S3 stage review): a value of the masked definition at that point would be accepted and then
    # ignored by the run; it is refused (was 200), never 404
    r = put(s, rev, param(AC, "port.ac_3ph.p", pts[0], v(60, "kW")), status=409)
    assert r.json()["code"] == "GENERATED_VALUE_CONFLICT"


def test_after_a_milestone_a_path_rewrite_by_a_merge_is_not_a_change(stack, database):
    """PR-S3ENV-013: the lock diff compares value, unit, definition and resolved element, not the path text."""
    s = stack
    _input_net(s, "1.99.23")
    rev = _unbound(s)
    put(s, rev, param(I1_NET, NET_DEF, "DESIGN_WIDE", v(650)) | {"lock_stage": "REQUIREMENTS_BASELINE"})
    spec = {"ranges": {"v_in_min": rng(500, 700, "V", {"definition": NET_DEF, "path": I1_NET})},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min"]}]}
    generate(s, rev, spec)
    s.call("POST", f"/revisions/{rev}/milestones", 201, json={"lock_stage": "REQUIREMENTS_BASELINE"})
    assert _bind(s, rev).status_code == 201
    body = generate(s, rev, None)
    (now,) = _nets(database, rev)[0]
    assert body["changed"] and body["envelope"]["generation"]["spec"]["ranges"]["v_in_min"]["binds"]["path"] == now


def test_after_a_milestone_binding_a_kept_coordinate_to_a_locked_definition_is_refused(stack):
    """N06, N07: a kept point whose coordinate becomes bound to the locked definition (same value) is a new value."""
    s = stack
    rev = design(s)
    put(s, rev, param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(100, "kW")) | {"lock_stage": "REQUIREMENTS_BASELINE"})
    spec = {"ranges": {"p_out": rng(80, 100, "kW")}, "generators": [{"key": "C", "kind": "CORNERS", "variables": ["p_out"]}]}
    k0 = keys(generate(s, rev, spec))
    s.call("POST", f"/revisions/{rev}/milestones", 201, json={"lock_stage": "REQUIREMENTS_BASELINE"})
    spec["ranges"]["p_out"] = rng(80, 100, "kW", P_BIND)
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=spec), 409, "LOCK_STAGE_PASSED")
    assert sorted(e["details"]["points"]) == sorted(k0)


@pytest.mark.parametrize("definition", ["port.ac_3ph.pf@", "port.ac_3ph.pf@01.4.0", "port.ac_3ph.pf@1.4"])
def test_an_empty_or_malformed_version_is_refused_for_generated_and_entered_values(stack, definition):
    """PR-S3ENV-016: one shared check (``definitions.version_form_error``) for both value paths."""
    s = stack
    rev = design(s)
    spec = {"ranges": {"power_factor": rng(0.9, 1.0, "", {"definition": definition, "path": AC})},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["power_factor"]}]}
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=spec), 422, "REQ_SCHEMA_INVALID")
    assert e["details"]["field"] == "generation.ranges.power_factor.binds.definition"
    r = s.client.put(f"/api/v1/revisions/{rev}/parameters", json={"values": [param(AC, definition, op("OP1"), v(0.95, ""))]})
    assert (r.status_code, r.json()["code"]) == (422, "REQ_SCHEMA_INVALID")


def test_an_entered_and_a_generated_value_under_one_key_are_a_finding_and_read_unknown(stack, database):
    """PR-S3ENV-011 (2), run-level safeguard: if data ever hold both (here by a data change in a DRAFT, the routes
    refuse it), the run neither overwrites silently nor keeps one: a finding, and UNKNOWN at that point."""
    s = stack
    rev = design(s)
    spec = {"ranges": {"v_in_min": rng(500, 600, "V")}, "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min"]}]}
    pt = keys(generate(s, rev, spec))[0]
    put(s, rev, param(DC, "port.dc_bus.v_dc_lo", pt, v(650)))
    stmt = ("UPDATE wp3.operating_context SET generation = jsonb_set(generation, '{coordinates,v_in_min,binds}', "
            "%s::jsonb) WHERE design_revision_id = %s AND key = %s")
    tamper(database, (stmt, (json.dumps(V_DC_LO), rev, pt)), table="wp3.operating_context")
    out = run(s, rev)
    assert _layers(s, out["id"], f"port.dc_bus.v_dc_lo@{DC}")[pt] is None
    want = (f"GENERATED_VALUE_CONFLICT: port.dc_bus.v_dc_lo@{DC} at {pt} has an entered and a generated value; "
            "read as UNKNOWN there")
    assert [f for f in out["findings"] if f.startswith("GENERATED_VALUE_CONFLICT")] == [want]
