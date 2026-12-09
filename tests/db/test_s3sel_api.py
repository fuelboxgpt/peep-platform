"""S3-SEL component selection through HTTP against PostgreSQL (tasks/S3-SEL/TASK_PACKET.md acceptance 1–11).

FIXTURE data only: the devices of ``packages/components/fixture_devices.json`` and the selection candidates of
``fixture_selection_variants.json`` (derived from them by stated factors), on the merged reference inverter of S3-INT
(topology 1.12.0, OP1 and four generated corners) with TC-03 instantiated on the six switches. Expected numbers come from
the worksheets (TV-G08-001 at OP1: T_j,T 118.3 °C; T_j,max 175 °C, margin 10 K; G-10: CORE-C feasible, copper loss
134.4 W), from the H.5 worked example (TC-03: 650 V × 0.8 < 800 V + 100 V) and from comparisons between candidates or
with a design run, never from the kernels.
"""

import json
import re
import uuid

import psycopg
import pytest

from peep.components import fixtures
from peep.components.selection import SelectionServiceImpl
from peep.db.session import unit_of_work
from peep.shared.actors import ActorKind
from peep.shared.errors import PortError

from .api_support import Stack, problem
from .test_s2rel_api import freeze, tamper
from .test_s2runb_api import param, results, run, v
from .test_s3comp_api import IGBT, SWITCHES, load_api, new_part, svc_ctx
from .test_s3int_api import CAND, CORES, L_OUT, MAG_RULE, TJ_RULES, reference
from .test_s3plan_api import DC, STAGE, op, put

pytestmark = pytest.mark.db

LOSS = {"name": "semiconductor_loss", "kind": "OUTPUT_SUM", "sense": "MIN", "definitions": ["pos.switch.p_loss"]}
MARGIN = {"name": "tj_margin", "kind": "RULE_MARGIN_MIN", "sense": "MAX", "rules": list(TJ_RULES)}
IND_LOSS = {"name": "inductor_loss", "kind": "OUTPUT_SUM", "sense": "MIN",
            "definitions": ["pos.inductor.p_core", "pos.inductor.p_cu"]}
FLUX = {"name": "peak_flux", "kind": "OUTPUT_SUM", "sense": "MIN", "definitions": ["pos.inductor.b_pk"]}
CRITERIA = ["TC-03", *TJ_RULES]
# TC-03 inputs (FIXTURE, the H.5 worked example): V_dc,hi 800 V over the whole envelope, k_v 0.8, overshoot 100 V
TC03 = [param(DC, "port.dc_bus.v_dc_hi", "DESIGN_WIDE", v(800)),
        param(STAGE, "inv.vsi2l.stage.k_v_block", "DESIGN_WIDE", v(0.8, ""), behaviour="CONSTRAINT"),
        param(STAGE, "inv.vsi2l.stage.v_overshoot", "DESIGN_WIDE", v(100), behaviour="CONSTRAINT")]
LSW, TWIN, LSW150 = "FIX-IGBTMOD-1200-300-LSW", "FIX-IGBTMOD-1200-300-LSW-TWIN", "FIX-IGBTMOD-1200-300-LSW150"
HRTH, TJ125, RUNAWAY = "FIX-IGBTMOD-1200-300-HRTH", "FIX-IGBTMOD-1200-300-TJ125", "FIX-IGBTMOD-1200-300-RUNAWAY"
CORE_L = "FIX-CORE-C-L"
V650 = "FIX-IGBTMOD-650-300"


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def load_variants(s, only=None):
    """The FIXTURE selection candidates through the HTTP API, as a person enters them: MPN -> locked revision id."""
    m = fixtures.document()["manufacturer"]
    out = {}
    for d in fixtures.selection_variants():
        if only and d["mpn"] not in only:
            continue
        c = s.call("POST", "/components", 201, json={"manufacturer": m["key"], "mpn": d["mpn"], "component_class":
                                                     d["component_class"], "component_type": d["component_type"],
                                                     "description": d["description"]})
        ds = s.call("POST", f"/components/{c['id']}/datasheets", 201, json=d["datasheet"])
        r = s.call("POST", f"/components/{c['id']}/revisions", 201,
                   json={"spec_revision": d["spec_revision"], "datasheet_id": ds["id"]})
        for f in d["facts"]:
            s.call("POST", f"/component-revisions/{r['id']}/facts", 201, json={"conditions": {}, "unit": ""} | f)
        for x in d["curves"]:
            s.call("POST", f"/component-revisions/{r['id']}/curves", 201, json=x)
        assert s.call("POST", f"/component-revisions/{r['id']}:lock", 200)["fixture"] is True
        out[d["mpn"]] = r["id"]
    return out


def switch_design(s):
    """The S3-INT reference inverter with the TC-03 inputs and TC-03 on the six switches (FIXTURE)."""
    rev, ids = reference(s)
    put(s, rev, *TC03)
    s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": STAGE, "constraint_key": "TC-03"})
    return rev, ids


def body(cands, **extra):
    return {"positions": SWITCHES, "candidates": cands, "criteria": CRITERIA, "objectives": [LOSS, MARGIN]} | extra


def select(s, rev, cands, key=None, status=201, **extra):
    return s.call("POST", f"/revisions/{rev}/selections", status, json=body(cands, **extra),
                  headers={"Idempotency-Key": key or uuid.uuid4().hex})


def by_ref(out):
    """{normalised MPN: candidate row}"""
    return {c["reference"].split(":")[1].split("#")[0]: c for c in out["candidates"]}


def mpn(name):
    return name.replace("-", "")


def reasons(c):
    return {(r["reason"], r.get("rule") or r.get("code") or r.get("status")) for r in c["rejections"]}


def etag_of(s, rev):
    r = s.client.get(f"/api/v1/revisions/{rev}")
    assert r.status_code == 200
    return r.headers["ETag"]


def switch_loss(s, run_id):
    """{context: Σ pos.switch.p_loss over the six switches} of a design run (element paths from its evidence links)."""
    links = s.call("GET", f"/runs/{run_id}/evidence", 200)["links"]
    where = {(k["binding_key"], k["output"]): k["element_path"] for k in links if k["target_kind"] == "METHOD_OUTPUT"}
    total: dict[str, float] = {}
    for o in results(s, run_id)["method_outputs"]:
        if o["definition"] == "pos.switch.p_loss" and where[(o["binding_key"], o["output"])] in SWITCHES:
            total[o["context_key"]] = total.get(o["context_key"], 0.0) + o["value"]
    return total


def design_view(s, rev):
    """What design-side readers see: revision (version, hashes), assignments, rule instances, parameters, envelopes,
    impact report (runs' staleness), lockfile, the variant's revisions and the product's variants."""
    r = s.call("GET", f"/revisions/{rev}", 200)
    variant = s.call("GET", f"/variants/{r['variant_id']}", 200)
    lf = s.client.get(f"/api/v1/revisions/{rev}/lockfile")              # a DRAFT has no lockfile header yet: 404

    def stable(resp):                                                   # a refusal: status and code (no correlation id)
        return (resp.status_code, resp.json() if resp.status_code == 200 else resp.json()["code"])
    return {"revision": r, "etag": etag_of(s, rev), "lockfile": stable(lf),
            "assignments": s.call("GET", f"/revisions/{rev}/component-assignments", 200),
            "rules": s.call("GET", f"/revisions/{rev}/rule-instances", 200),
            "parameters": s.call("GET", f"/revisions/{rev}/parameters", 200),
            "envelopes": s.call("GET", f"/revisions/{rev}/envelopes", 200),
            "impact": s.call("GET", f"/revisions/{rev}/impact", 200),
            "revisions": s.call("GET", f"/variants/{r['variant_id']}/revisions", 200),
            "variants": s.call("GET", f"/products/{variant['product_id']}/variants", 200)}


def no_ids(doc):
    """The JSON text with every UUID (run and evidence ids) replaced, to compare two release checks."""
    return re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", "<id>", json.dumps(doc))


def row_counts(database):
    """Rows a leaked scratch scope would leave behind (as the superuser: every tenant), and the audit chain."""
    with psycopg.connect(database) as c:
        return {t: c.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in (
            "wp2.design_revision", "ws.product_variant", "wp5.calculation_run", "wp5.run_output", "wp5.run_input",
            "wp5.constraint_result", "wp2.evidence", "wp2.assessment_record", "wp4a.component_assignment",
            "wp2.lockfile_component_pin", "wp3.operating_context", "platform.entity", "platform.audit_event")}


# ================================================================== acceptance 2, 3, 6, 8: screen, front, report
def test_the_switch_selection_screens_ranks_and_records_every_candidate(stack):
    s = stack
    rev, ids = switch_design(s)
    var = load_variants(s, only=[LSW, TWIN, LSW150, HRTH, TJ125, RUNAWAY])
    ids |= load_api(s, only=[V650])
    _, open_rev = new_part(s, "FIX-IGBT-OPEN", ctype="IGBT_MODULE", cls="POWER_SEMICONDUCTOR")   # never locked
    order = [ids[IGBT], var[LSW], var[TWIN], var[LSW150], var[HRTH], var[TJ125], var[RUNAWAY], ids[V650],
             ids["FIX-CORE-A"], open_rev["id"]]
    out = select(s, rev, order)
    c = by_ref(out)
    assert out["status"] == "COMPLETED"
    assert out["counts"] == {"candidates": 10, "rejected": 5, "dominated": 2, "pareto": 3}
    assert [x["component_revision_id"] for x in out["candidates"]] == order          # every candidate is recorded

    # --- pre-screen: the assignment rules refuse a core at a switch and an OPEN revision; neither is evaluated ----
    assert c["FIXCOREA"]["stage"] == "PRE_SCREEN"
    assert reasons(c["FIXCOREA"]) == {("ASSIGNMENT_REFUSED", "COMPONENT_ROLE_MISMATCH")}
    assert c["FIXIGBTOPEN"]["stage"] == "PRE_SCREEN"
    assert reasons(c["FIXIGBTOPEN"]) == {("ASSIGNMENT_REFUSED", "COMPONENT_REVISION_OPEN")}
    assert c["FIXCOREA"]["run_hashes"] is None and c["FIXCOREA"]["result_digest"] is None

    # --- evaluation screen (H.5): TC-03 for the 650 V class, the T_j limit for a 125 °C part, no convergence --------
    tc03 = [r for r in c[mpn(V650)]["rejections"] if r["reason"] == "HARD_RULE_FAIL" and r["rule"] == "TC-03"]
    assert {r["position"] for r in tc03} == set(SWITCHES)
    assert all(r["margin"] == pytest.approx(650 * 0.8 - 900) and r["unit"] == "V" for r in tc03)   # 520 V < 900 V
    assert ("METHOD_OUTPUT_NOT_OK", "MISSING_COMPONENT_DATA") in reasons(c[mpn(V650)])            # it has no curves
    tj = c[mpn(TJ125)]["rejections"]
    assert {r["reason"] for r in tj} == {"HARD_RULE_FAIL"} and {r["rule"] for r in tj} == {"thermal.tj_limit_t"}
    # T_j,T 118.3 °C at OP1 (TV-G08-001) against 125 °C − 10 K: margin −3.3 K at all six switches
    at_op1 = [r for r in tj if r["context"] == op("OP1")]
    assert len(at_op1) == 6 and all(round(r["margin"], 1) == -3.3 for r in at_op1)
    run_away = [r for r in c[mpn(RUNAWAY)]["rejections"] if r["reason"] == "SOLVER_NOT_CONVERGED"]
    assert run_away and all(r["status"] != "CONVERGED" and r["group"] for r in run_away)
    assert c[mpn(RUNAWAY)]["objectives"] == {}

    # --- objectives: worst context; the base part is the worksheet point (T_j margin 175 − 10 − 118.3) -----------
    base = c[mpn(IGBT)]["objectives"]
    assert round(base["tj_margin"]["value"], 1) == 46.7 and base["tj_margin"]["unit"] == "degC"
    assert len(base["semiconductor_loss"]["per_context"]) == 5                      # OP1 and the four corners
    assert base["semiconductor_loss"]["value"] == max(base["semiconductor_loss"]["per_context"].values())
    assert c[mpn(LSW)]["objectives"]["semiconductor_loss"]["value"] < base["semiconductor_loss"]["value"]

    # --- Pareto front: LSW150 (lowest loss), then LSW and its twin (equal vectors, both on the front, by reference) --
    assert [c[mpn(n)]["front_rank"] for n in (LSW150, LSW, TWIN)] == [1, 2, 3]
    assert c[mpn(LSW)]["objectives"] == c[mpn(TWIN)]["objectives"]
    assert c[mpn(LSW)]["result_digest"] == c[mpn(TWIN)]["result_digest"]
    assert c[mpn(IGBT)]["outcome"] == "DOMINATED" and set(c[mpn(IGBT)]["dominated_by"]) == {var[LSW], var[TWIN]}
    assert c[mpn(HRTH)]["outcome"] == "DOMINATED"
    assert set(c[mpn(HRTH)]["dominated_by"]) == {ids[IGBT], var[LSW], var[TWIN]}    # not LSW150: smaller margin
    for n in (TJ125, RUNAWAY, V650):
        assert c[mpn(n)]["outcome"] == "REJECTED" and c[mpn(n)]["front_rank"] is None

    # --- the report artefact: inputs, every candidate's results, the front, software versions; re-hashed on read ---
    got = s.call("GET", f"/selections/{out['id']}", 200)
    doc = got["document"]
    assert doc["kind"] == "SELECTION_REPORT" and "rolled back" in doc["scope"]
    assert doc["front"] == [var[LSW150], var[LSW], var[TWIN]]
    assert doc["request"]["candidates"] == order and doc["design"]["revision"] == rev
    assert doc["design"]["version"] == s.call("GET", f"/revisions/{rev}", 200)["version"]
    assert doc["software"]["selection_service"] == "1.0.0"
    assert doc["software"]["run_runtime"]["planner"] and doc["software"]["run_runtime"]["kernels"]
    d650 = next(x for x in doc["candidates"] if x["component_revision_id"] == ids[V650])
    assert len(d650["rejections"]) > 100                                  # every rejection in the artefact …
    assert c[mpn(V650)]["rejections"][-1]["reason"] == "TRUNCATED"        # … the record row keeps 100 and says so
    dra = next(x for x in doc["candidates"] if x["component_revision_id"] == var[RUNAWAY])
    assert {g["status"] for g in dra["solver_groups"][0]["contexts"]} - {"CONVERGED"}
    dl = next(x for x in doc["candidates"] if x["component_revision_id"] == var[LSW])
    assert dl["run"]["output_hash"] and dl["run"]["plan_hash"] and "not a run of the design" in dl["run"]["note"]
    assert {r["context_key"] for r in dl["rule_results"] if r["constraint_key"] == "TC-03"} == {None}
    assert {x["status"] for x in dl["solver_groups"][0]["contexts"]} == {"CONVERGED"}
    assert dl["fixture"] is True and dl["approval"] == "NONE" and dl["validation_state"] == "CANDIDATE"
    assert {x["element_path"] for x in dl["outputs"]} == set(SWITCHES)    # its own positions, all OK
    assert len(got["artifact_sha256"]) == 64
    assert got["current"] is True and got["decision"] is None
    lst = s.call("GET", f"/revisions/{rev}/selections", 200)["items"]
    assert [x["id"] for x in lst] == [out["id"]] and lst[0]["applied"] is False


# ================================================================== acceptance 4, 5, 6: scratch scope, determinism
def test_the_scratch_scope_never_changes_the_design_and_results_are_deterministic(stack, database):
    s = stack
    rev, ids = switch_design(s)
    var = load_variants(s, only=[LSW, LSW150, RUNAWAY])
    run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    check = no_ids(s.call("GET", f"/revisions/{rev}/release-check", 200))
    s.call("POST", f"/revisions/{rev}:return", 200, json={"comments": "selection next"})
    first = run(s, rev)                                                   # the design's own run, current
    before, rows = design_view(s, rev), row_counts(database)
    a = select(s, rev, [var[RUNAWAY], var[LSW], ids[IGBT], var[LSW150]])
    assert design_view(s, rev) == before                                  # version, hashes, runs' currency, lockfile
    assert row_counts(database) == rows                                   # nothing left behind in any table
    assert s.call("GET", f"/runs/{first['id']}", 200)["staleness"]["current"] is True
    s.call("POST", f"/revisions/{rev}:submit", 200)
    again = no_ids(s.call("GET", f"/revisions/{rev}/release-check", 200))
    assert not any(x in again for x in ("LSW", "RUNAWAY", "SCRATCH"))
    assert again == check                                                 # the release check sees no candidate
    s.call("POST", f"/revisions/{rev}:return", 200, json={"comments": "second selection next"})
    before = design_view(s, rev)
    # the candidate covers every context of the design (named and generated: the envelope regenerated in the copy)
    contexts = {o["context_key"] for o in results(s, first["id"])["method_outputs"]}
    ca = by_ref(a)
    assert set(ca[mpn(LSW)]["objectives"]["semiconductor_loss"]["per_context"]) == contexts
    assert ca[mpn(LSW)]["run_hashes"]["envelopes_regenerated"] == [{"envelope": "ENV-S3", "added": [], "removed": [],
                                                                     "kept": 4}]
    # the design's own run with the design's part equals that part's scratch evaluation
    assert ca[mpn(IGBT)]["objectives"]["semiconductor_loss"]["per_context"] == switch_loss(s, first["id"])
    assert ca[mpn(IGBT)]["run_hashes"]["output_hash"] == first["output_hash"]
    # the same request in another order: same front, objectives and result digests (a failed candidate before another
    # one does not change it)
    b = select(s, rev, [var[LSW150], ids[IGBT], var[LSW], var[RUNAWAY]])
    cb = by_ref(b)

    def front(x):
        return [y["component_revision_id"] for y in sorted(x["candidates"], key=lambda y: y["front_rank"] or 99)
                if y["front_rank"]]
    assert front(a) == front(b) == [var[LSW150], var[LSW]]
    for n in (IGBT, LSW, LSW150):
        assert ca[mpn(n)]["objectives"] == cb[mpn(n)]["objectives"]
        assert ca[mpn(n)]["result_digest"] == cb[mpn(n)]["result_digest"]
        assert ca[mpn(n)]["run_hashes"]["output_hash"] == cb[mpn(n)]["run_hashes"]["output_hash"]
    assert design_view(s, rev) == before


# ================================================================== acceptance 7: empty set
def test_no_feasible_candidate_gives_an_empty_set_with_the_binding_constraints(stack):
    s = stack
    rev, ids = switch_design(s)
    var = load_variants(s, only=[TJ125])
    ids |= load_api(s, only=[V650])
    out = select(s, rev, [var[TJ125], ids[V650]])
    assert out["status"] == "EMPTY_FEASIBLE_SET" and out["counts"]["pareto"] == 0
    doc = s.call("GET", f"/selections/{out['id']}", 200)["document"]
    assert doc["front"] == [] and set(doc["rejected"]) == {var[TJ125], ids[V650]}
    bc = {(x["reason"], x["what"]): x["candidates"] for x in doc["binding_constraints"]}
    assert bc[("HARD_RULE_FAIL", "thermal.tj_limit_t")] == 1 and bc[("HARD_RULE_FAIL", "TC-03")] == 1


# ================================================================== acceptance 9: apply
def test_apply_is_a_separate_command_with_if_match_and_the_decision_record(stack):
    s = stack
    rev, ids = switch_design(s)
    var = load_variants(s, only=[LSW150, TJ125, HRTH])
    out = select(s, rev, [ids[IGBT], var[LSW150], var[TJ125]])
    sid = out["id"]

    def assigned():
        return {a["path"]: a["component_revision_id"]
                for a in s.call("GET", f"/revisions/{rev}/component-assignments", 200)["items"]}
    assert all(assigned()[p] == ids[IGBT] for p in SWITCHES)             # the selection itself assigned nothing
    url = f"/api/v1/selections/{sid}:apply"
    ok = {"component_revision_id": var[LSW150], "rationale": "lowest loss on the front; a 34 K margin is enough"}
    tag = etag_of(s, rev)
    problem(s.client.post(url, json=ok), 428, "PRECONDITION_REQUIRED")
    problem(s.client.post(url, json=ok, headers={"If-Match": "*"}), 428, "PRECONDITION_REQUIRED")
    problem(s.client.post(url, json=ok | {"component_revision_id": var[TJ125]}, headers={"If-Match": tag}), 409,
            "SELECTION_CANDIDATE_REJECTED")
    problem(s.client.post(url, json=ok | {"component_revision_id": ids["FIX-CORE-A"]}, headers={"If-Match": tag}), 422,
            "REQ_SCHEMA_INVALID")
    problem(s.client.post(url, json=ok | {"rationale": "  "}, headers={"If-Match": tag}), 422, "REQ_SCHEMA_INVALID")
    problem(s.client.post(url, json=ok, headers={"If-Match": '"rev-1"'}), 409, "REVISION_CONFLICT")
    problem(s.client.post(f"/api/v1/selections/{uuid.uuid4()}:apply", json=ok, headers={"If-Match": tag}), 404,
            "RESOURCE_NOT_FOUND")
    assert etag_of(s, rev) == tag                                         # every refusal changed nothing
    r = s.client.post(url, json=ok, headers={"If-Match": tag})
    assert r.status_code == 200, r.text
    assert r.headers["ETag"] == etag_of(s, rev) != tag
    got = r.json()
    assert {a["path"] for a in got["assignments"]} == set(SWITCHES)
    assert {a["component_revision_id"] for a in got["assignments"]} == {var[LSW150]}
    view = assigned()
    assert all(view[p] == var[LSW150] for p in SWITCHES)
    assert [view[p] for p in CAND] == [ids[m] for m in CORES]           # nothing else changed
    dec = got["selection"]["decision"]
    assert dec["on_front"] is True and dec["validation_state"] == "SELECTED" and dec["positions"] == SWITCHES
    assert dec["rationale"] == ok["rationale"] and got["selection"]["applied"] is True
    assert s.call("GET", f"/selections/{sid}", 200)["current"] is False
    problem(s.client.post(url, json=ok, headers={"If-Match": etag_of(s, rev)}), 409, "SELECTION_ALREADY_APPLIED")
    # the design run with the applied part gives the objective values the scratch evaluation reported
    after = run(s, rev)
    obj = by_ref(out)[mpn(LSW150)]["objectives"]
    assert obj["semiconductor_loss"]["per_context"] == switch_loss(s, after["id"])
    margins = [x["margin"] for x in results(s, after["id"])["results"] if x["constraint_key"] in TJ_RULES]
    assert min(margins) == obj["tj_margin"]["value"]
    # a selection on a changed design is stale
    second = select(s, rev, [ids[IGBT], var[LSW150]])
    put(s, rev, param(STAGE, "inv.vsi2l.stage.t_amb", op("OP1"), v(41, "degC")))
    assert s.call("GET", f"/selections/{second['id']}", 200)["current"] is False
    problem(s.client.post(f"/api/v1/selections/{second['id']}:apply", headers={"If-Match": etag_of(s, rev)},
                          json={"component_revision_id": ids[IGBT], "rationale": "back"}), 409, "SELECTION_STALE")
    # a dominated (feasible) candidate may be applied; the decision records that it was not on the front
    third = select(s, rev, [ids[IGBT], var[HRTH]])
    assert by_ref(third)[mpn(HRTH)]["outcome"] == "DOMINATED"
    r = s.client.post(f"/api/v1/selections/{third['id']}:apply", headers={"If-Match": etag_of(s, rev)},
                      json={"component_revision_id": var[HRTH], "rationale": "stock part, dominated but accepted"})
    assert r.status_code == 200, r.text
    assert r.json()["selection"]["decision"]["on_front"] is False


# ================================================================== acceptance 10: cores (S3-MAG M-02 option b)
def test_the_core_search_runs_as_a_selection_over_library_cores(stack):
    s = stack
    rev, ids = reference(s)
    var = load_variants(s, only=[CORE_L])
    cands = [ids["FIX-CORE-A"], ids["FIX-CORE-B"], ids["FIX-CORE-C"], var[CORE_L]]
    req = {"positions": [L_OUT], "scratch_positions": CAND, "candidates": cands, "criteria": [MAG_RULE],
           "objectives": [IND_LOSS, FLUX]}
    # the design keeps no catalogue entry: the candidate positions are empty, the search still runs (scratch only)
    for p in CAND:
        s.call("DELETE", f"/revisions/{rev}/component-assignments", 204, params={"path": p})
    before = design_view(s, rev)
    out = s.call("POST", f"/revisions/{rev}/selections", 201, json=req, headers={"Idempotency-Key": "cores"})
    c = by_ref(out)
    # G-10 rejects CORE-A and CORE-B (core-choice rule FAIL: no feasible core at any point) and their peak flux at
    # l_out is above the 1.2 T limit (OUT_OF_MODEL_RANGE); CORE-C is the worksheet's feasible core
    for n in ("FIXCOREA", "FIXCOREB"):
        assert ("HARD_RULE_FAIL", MAG_RULE) in reasons(c[n])
        assert any(r["reason"] == "METHOD_OUTPUT_NOT_OK" and r["status"] == "OUT_OF_MODEL_RANGE"
                   and r["output"] == "b_pk" and r["position"] == L_OUT for r in c[n]["rejections"])
    assert c["FIXCOREC"]["outcome"] == "PARETO" and c[mpn(CORE_L)]["outcome"] == "PARETO"
    # the larger FIXTURE core trades loss for flux: both on the front
    pc, pl = c["FIXCOREC"]["objectives"], c[mpn(CORE_L)]["objectives"]
    assert pl["peak_flux"]["value"] < pc["peak_flux"]["value"] < 1.2
    assert pl["inductor_loss"]["value"] > pc["inductor_loss"]["value"]
    doc = s.call("GET", f"/selections/{out['id']}", 200)["document"]
    dc = next(x for x in doc["candidates"] if x["component_revision_id"] == ids["FIX-CORE-C"])
    cu = [o for o in dc["outputs"] if o["output"] == "p_cu" and o["context_key"] == op("OP1")]
    assert round(cu[0]["value"], 1) == 134.4                              # G-10 worksheet copper loss of CORE-C
    assert {o["element_path"] for o in dc["outputs"]} == {L_OUT, *CAND}
    assert design_view(s, rev) == before                                  # the positions are still empty in the design
    # apply writes l_out only, never the scratch-only candidate positions
    r = s.client.post(f"/api/v1/selections/{out['id']}:apply", headers={"If-Match": etag_of(s, rev)},
                      json={"component_revision_id": var[CORE_L], "rationale": "lower flux"})
    assert r.status_code == 200, r.text
    view = {a["path"]: a["component_revision_id"] for a in s.call("GET", f"/revisions/{rev}/component-assignments",
                                                                  200)["items"]}
    assert view[L_OUT] == var[CORE_L] and not set(CAND) & set(view)


# ================================================================== acceptance 11: frozen, tenant, AI, replay
def test_frozen_revisions_tenants_and_ai_actors_are_refused_and_replay_is_untouched(stack, database):
    s = stack
    rev, _ = switch_design(s)
    var = load_variants(s, only=[LSW])
    sel = select(s, rev, [var[LSW]])                                      # evaluated, never applied
    other = Stack(database, uuid.uuid4().hex[:6])
    hdr = {"Idempotency-Key": "x"}
    problem(other.client.post(f"/api/v1/revisions/{rev}/selections", json=body([var[LSW]]), headers=hdr), 404,
            "REVISION_NOT_FOUND")
    problem(other.client.get(f"/api/v1/selections/{sel['id']}"), 404, "RESOURCE_NOT_FOUND")
    problem(other.client.get(f"/api/v1/revisions/{rev}/selections"), 404, "REVISION_NOT_FOUND")
    problem(other.client.post(f"/api/v1/selections/{sel['id']}:apply", headers={"If-Match": '"rev-1"'},
                              json={"component_revision_id": var[LSW], "rationale": "x"}), 404, "RESOURCE_NOT_FOUND")
    with psycopg.connect(s.dsn) as conn, pytest.raises(PortError) as e:
        SelectionServiceImpl(conn, s.tenant).start(svc_ctx(s, ActorKind.AI), rev, "ai", body([var[LSW]]))
    assert e.value.code == "STATUS_NOT_PERMITTED"
    with psycopg.connect(s.dsn) as conn, pytest.raises(PortError) as e:
        SelectionServiceImpl(conn, s.tenant).apply(svc_ctx(s, ActorKind.AI), sel["id"], uuid.UUID(var[LSW]), "x")
    assert e.value.code == "STATUS_NOT_PERMITTED"
    s.call("POST", f"/revisions/{rev}:submit", 200)
    problem(s.client.post(f"/api/v1/revisions/{rev}/selections", json=body([var[LSW]]), headers=hdr), 409,
            "REVISION_NOT_EDITABLE")
    s.call("POST", f"/revisions/{rev}:return", 200, json={"comments": "back for the freeze test"})
    run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    fz = freeze(s, rev)
    assert fz["passed"] is True, fz
    problem(s.client.post(f"/api/v1/revisions/{rev}/selections", json=body([var[LSW]]), headers=hdr), 409,
            "REVISION_FROZEN")
    problem(s.client.post(f"/api/v1/selections/{sel['id']}:apply", headers={"If-Match": etag_of(s, rev)},
                          json={"component_revision_id": var[LSW], "rationale": "too late"}), 409, "REVISION_FROZEN")
    pinned = {p["component_revision"] for p in s.call("GET", f"/revisions/{rev}/lockfile", 200)["D"]}
    assert pinned and not any("LSW" in p for p in pinned)                 # no candidate in section D
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED", rp
    assert s.call("GET", f"/selections/{sel['id']}", 200)["current"] is False


# ================================================================== acceptance 1: request checks and idempotency
def test_the_request_is_checked_against_the_revision_and_is_idempotent(stack):
    s = stack
    rev, ids = switch_design(s)
    url = f"/api/v1/revisions/{rev}/selections"
    one = [ids[IGBT]]

    def bad(b, field):
        r = problem(s.client.post(url, json=b, headers={"Idempotency-Key": "k"}), 422, "REQ_SCHEMA_INVALID")
        assert field in json.dumps(r), (field, r)
    bad(body(one, positions=[f"{STAGE}/leg[A]/nope"]), "positions[0]")
    bad(body(one, positions=[SWITCHES[0], L_OUT]), "positions")                          # two component roles
    bad(body(one, scratch_positions=[SWITCHES[0]]), "scratch_positions")
    bad(body([ids[IGBT], ids[IGBT]]), "candidates")
    bad(body([str(uuid.uuid4())]), "candidates[0]")
    bad(body(one, criteria=["TC-99"]), "criteria[0]")
    bad(body(one, objectives=[MARGIN | {"rules": ["thermal.tj_limit_x"]}]), "objectives[0].rules[0]")
    bad(body(one, objectives=[LOSS, LOSS]), "objectives")
    bad(body(one, objectives=[LOSS | {"kind": "WEIGHTED"}]), "kind")
    bad(body(one, objectives=[LOSS | {"rules": ["TC-03"]}]), "objectives[0].rules")
    problem(s.client.post(url, json=body(one)), 422, "REQ_SCHEMA_INVALID")                # no Idempotency-Key
    problem(s.client.post(f"/api/v1/revisions/{uuid.uuid4()}/selections", json=body(one),
                          headers={"Idempotency-Key": "k"}), 404, "REVISION_NOT_FOUND")
    assert s.call("GET", f"/revisions/{rev}/selections", 200)["items"] == []          # nothing was stored
    first = select(s, rev, one, key="same")
    again = select(s, rev, one, key="same", status=200)
    assert again["id"] == first["id"] and again["candidates"] == first["candidates"]
    problem(s.client.post(url, json=body(one, criteria=["TC-03"]), headers={"Idempotency-Key": "same"}), 422,
            "IDEMPOTENCY_KEY_REUSED")
    # an objective at a named context gives the value there; an unknown context leaves the candidate unrankable
    named = select(s, rev, one, objectives=[LOSS | {"context": op("OP1")}])
    o = by_ref(named)[mpn(IGBT)]["objectives"]["semiconductor_loss"]
    assert o["context"] == op("OP1") and list(o["per_context"]) == [op("OP1")]
    none = select(s, rev, one, objectives=[LOSS | {"context": "ENV-S3/NOPE"}])
    assert reasons(by_ref(none)[mpn(IGBT)]) == {("OBJECTIVE_UNAVAILABLE", None)}


# ================================================================== acceptance 8: records insert-only, artefact hash
def test_selection_records_are_insert_only_and_the_artefact_is_verified_on_read(stack, database):
    s = stack
    rev, ids = switch_design(s)
    out = select(s, rev, [ids[IGBT]])
    for table, col in (("comp.selection_report", "id"), ("comp.candidate_evaluation", "selection_report_id")):
        for stmt in (f"UPDATE {table} SET tenant_id = tenant_id WHERE {col} = %s", f"DELETE FROM {table} WHERE {col} = %s"):
            # the module role has no UPDATE or DELETE privilege …
            with psycopg.connect(s.dsn) as conn, pytest.raises(psycopg.errors.InsufficientPrivilege), \
                    unit_of_work(conn, "peep_wp6", s.tenant) as c:
                c.execute(stmt, (out["id"],))
            # … and even the owner meets the insert-only trigger
            with psycopg.connect(database) as conn, pytest.raises(psycopg.errors.RaiseException) as e:
                conn.execute(stmt, (out["id"],))
            assert "RECORD_IMMUTABLE" in str(e.value), stmt
    art = s.call("GET", f"/selections/{out['id']}", 200)["artifact_id"]
    tamper(database, ("UPDATE wp2.artifact SET content = overlay(content placing 'X'::bytea from 3 for 1) WHERE id = %s",
                      (art,)),
           table="wp2.artifact")
    problem(s.client.get(f"/api/v1/selections/{out['id']}"), 409, "ARTIFACT_HASH_MISMATCH")


# ================================================================== acceptance 3: an entered T_j without the thermal loop
def test_an_entered_junction_temperature_without_the_thermal_analysis_rejects_with_the_rule_status(stack):
    """S3-THERM round 2 (derived_inputs): with the T_j-limit rules instantiated, an entered T_j and no thermal analysis
    in the plan, the rules give UNKNOWN; the candidate is rejected with that reason, never ranked."""
    from .test_s2meth_api import plan
    from .test_s3int_api import ANALYSES
    from .test_s3loss_api import POS
    from .test_s3plan_api import assumed, k

    s = stack
    rev, ids = switch_design(s)
    plan(s, rev, *(k(a) for a in ANALYSES if a != "JUNCTION_TEMPERATURE"))
    put(s, rev, *[assumed(p, d, op("OP1"), v(125, "degC")) for p in POS for d in ("pos.switch.t_j",
                                                                                 "pos.switch.t_j_diode")])
    out = select(s, rev, [ids[IGBT]])
    c = by_ref(out)[mpn(IGBT)]
    assert out["status"] == "EMPTY_FEASIBLE_SET" and c["outcome"] == "REJECTED"
    unknown = [r for r in c["rejections"] if r["reason"] == "HARD_RULE_UNKNOWN"]
    assert {r["rule"] for r in unknown if r["context"] == op("OP1")} == set(TJ_RULES)    # entered T_j: UNKNOWN
    assert c["objectives"].get("tj_margin") is None
