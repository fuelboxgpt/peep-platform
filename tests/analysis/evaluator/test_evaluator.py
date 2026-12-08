"""S2-EVAL production evaluator: acceptance 1–5 of tasks/S2-EVAL/TASK_PACKET.md (DR-050, DR-053)."""

from __future__ import annotations

import copy
import json
import math
import random
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from peep.analysis.evaluator import (
    EVALUATOR_VERSION,
    PeepEvaluator,
    check_constraint,
    check_scope,
    compile_ast,
)
from peep.analysis.evaluator import values as V
from peep.analysis.ports import Truth
from peep.shared.errors import PortError

from . import corpus

ROOT = Path(__file__).resolve().parents[3]
EV = PeepEvaluator()
CASES, FIXTURES, TOL = corpus.load()
BY_ID = {c["id"]: c for c in CASES}
K3 = json.loads((ROOT / "contracts" / "fixtures" / "k3_truth_table.json").read_text(encoding="utf-8"))
CATALOGUE = {c["code"] for c in json.loads((ROOT / "contracts" / "errors" / "error_codes.json")
                                            .read_text(encoding="utf-8"))["codes"]}
SCHEMAS = ROOT / "contracts" / "schemas"


def _registry():
    res = []
    for f in sorted(SCHEMAS.rglob("*.schema.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        res.append((doc["$id"], Resource.from_contents(doc)))
        res.append((f.name, Resource.from_contents(doc)))
    return Registry().with_resources(res)


REG = _registry()


def _validator(name: str) -> Draft202012Validator:
    return Draft202012Validator(json.loads((SCHEMAS / "domain" / name).read_text(encoding="utf-8")), registry=REG)


RESULT = _validator("evaluation_result.schema.json")
AST = _validator("expression_ast.schema.json")


def ev_dict(r) -> dict:
    return {"truth": None if r.truth is None else r.truth.value, "value": r.value, "error_code": r.error_code,
            "trace": list(r.trace), "governing_context": r.governing_context}


def q(v, u="V"):
    return {"qty": {"value": v, "unit": u}}


def p(name, bind="self"):
    return {"param": name, "bind": bind}


# --------------------------------------------------------------------------------------------- 1 corpus + K3
@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_corpus_case_matches_the_oracle(case):
    got = corpus.run(EV, case, FIXTURES)
    assert corpus.compare(case["expect"], got, TOL) == [], (case["id"], got)


def test_corpus_size_is_the_gd01_corpus():
    assert len(CASES) == 245
    assert sum(1 for c in CASES if c["id"].startswith("TC-")) >= 72


def _lit(v):
    return {"T": {"bool": True}, "F": {"bool": False}, "U": p("config.missing"),
            "E": {"op": "not", "args": [{"num": 1}]}}[v]


@pytest.mark.parametrize("row", K3["binary"], ids=lambda r: f"{r['a']}{r['b']}")
@pytest.mark.parametrize("op", ["and", "or", "implies"])
def test_k3_binary_truth_table(row, op):
    assert EV.evaluate(None, {"op": op, "args": [_lit(row["a"]), _lit(row["b"])]}, {}).truth == Truth(row[op])


@pytest.mark.parametrize("a,expect", K3["not"].items())
def test_k3_not(a, expect):
    assert EV.evaluate(None, {"op": "not", "args": [_lit(a)]}, {}).truth == Truth(expect)


def test_results_identical_on_repeat_and_with_prepared_bindings():
    for c in CASES:
        if c["kind"] != "expr":
            continue
        b = corpus.bindings_for(c, FIXTURES)
        first = ev_dict(EV.evaluate(None, c["ast"], b))
        prepared = V.prepare_bindings(b)
        comp = compile_ast(c["ast"])
        assert ev_dict(EV.evaluate(None, comp, prepared)) == first, c["id"]
        assert ev_dict(EV.evaluate(None, comp, prepared)) == first, c["id"]


def test_every_result_matches_the_result_contract():
    for c in CASES:
        b = corpus.bindings_for(c, FIXTURES)
        if c["kind"] == "constraint":
            r = check_constraint(EV, c["constraint"], c["signature"], b).as_dict()
        elif c["kind"] == "expr":
            r = ev_dict(EV.evaluate(None, c["ast"], b))
        else:
            continue
        errs = [e.message for e in RESULT.iter_errors(json.loads(json.dumps(r)))]
        assert errs == [], (c["id"], errs)


# --------------------------------------------------------------------------------------------- DR-053 item 2: codes
def test_division_by_zero_is_arithmetic_error():
    r = EV.evaluate(None, {"op": "div", "args": [q(1), q(0)]}, {})
    assert (r.truth, r.error_code) == (Truth.E, "EXPR_ARITHMETIC_ERROR")
    assert "division by zero" in r.trace[-1]


def test_overflow_is_arithmetic_error():
    r = EV.evaluate(None, {"op": "mul", "args": [{"num": 1e200}, {"num": 1e200}]}, {})
    assert (r.truth, r.error_code) == (Truth.E, "EXPR_ARITHMETIC_ERROR")


def test_undefined_role_is_arithmetic_error_for_count_and_for_tc06_v4():
    b = {"__structure__": FIXTURES["F-2L-undefined-role"], "__scope__": "sys/inverter[1]"}
    r = EV.evaluate(None, {"call": "count", "args": [{"call": "objects", "args": [],
                                                     "filter": {"role": "CONTROLLED_SWITCH"}}]}, b)
    assert (r.truth, r.error_code) == (Truth.E, "EXPR_ARITHMETIC_ERROR")
    got = corpus.run(EV, BY_ID["TC-06-V4"], FIXTURES)
    assert (got["state"], got["code"]) == ("ERROR", "EXPR_ARITHMETIC_ERROR")


def test_inconsistent_barrier_path_is_arithmetic_error_tc10_v4():
    got = corpus.run(EV, BY_ID["TC-10-V4"], FIXTURES)
    assert (got["state"], got["code"]) == ("ERROR", "EXPR_ARITHMETIC_ERROR")


def test_unknown_function_keeps_the_catalogue_name():
    r = EV.evaluate(None, {"call": "sqrt", "args": [{"num": 4}]}, {})
    assert r.error_code == "EXPR_UNKNOWN_FUNCTION"
    with pytest.raises(PortError) as e:
        EV.typecheck(None, {"op": "pow", "args": [{"num": 1}, {"num": 2}]}, {})
    assert e.value.code == "EXPR_UNKNOWN_FUNCTION"


@pytest.mark.parametrize("status", ["OUT_OF_MODEL_RANGE", "SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE"])
def test_upstream_status_keeps_its_catalogued_code(status):
    assert status in CATALOGUE
    r = EV.evaluate(None, {"op": "ge", "args": [p("x.v"), q(1)]}, {"x.v@self": {"status": status}})
    assert (r.truth, r.error_code) == (Truth.E, status)


def test_every_error_code_the_engine_emits_is_catalogued():
    for code in ("EXPR_ARITHMETIC_ERROR", "EXPR_TYPE_ERROR", "EXPR_DIMENSION_ERROR", "EXPR_RESOURCE_LIMIT",
                 "EXPR_UNKNOWN_FUNCTION", "OUT_OF_MODEL_RANGE"):
        assert code in CATALOGUE


# --------------------------------------------------------------------------------------------- DR-053 item 3
ENV = {"__contexts__": {"OP-02": {"v@s": q(780)}, "OP-01": {"v@s": q(750)}, "OP-03": {"v@s": q(780)}}}


def _over(kind, body=None):
    return {"call": kind, "args": [{"lambda": {"var": "ctx", "body": body or p("v", "s")}}]}


def test_governing_context_is_a_field_with_ties_to_the_first_sorted_key():
    r = EV.evaluate(None, _over("max_over"), ENV)
    assert r.governing_context == "OP-02" and r.value["value"] == 780
    assert EV.evaluate(None, _over("min_over"), ENV).governing_context == "OP-01"


def test_governing_context_of_a_rule_is_the_first_envelope_aggregation():
    rule = {"op": "ge", "args": [_over("min_over"), _over("max_over")]}
    r = EV.evaluate(None, rule, ENV)
    assert r.truth == Truth.F and r.governing_context == "OP-01"
    assert [t for t in r.trace if t.startswith("governing_context=")] == [
        "governing_context=OP-01 (min_over)", "governing_context=OP-02 (max_over)"]


def test_governing_context_absent_without_envelope_and_on_error():
    assert EV.evaluate(None, {"op": "ge", "args": [q(2), q(1)]}, {}).governing_context is None
    bad = {"__contexts__": {"OP-01": {"v@s": q(1)}, "OP-02": {"v@s": {"status": "SOLVER_NOT_CONVERGED"}}}}
    r = EV.evaluate(None, _over("max_over"), bad)
    assert r.truth == Truth.E and r.governing_context is None


def test_object_aggregation_reports_the_object_in_the_trace_not_as_context():
    r = EV.evaluate(None, BY_ID["AG-max-set"]["ast"], corpus.bindings_for(BY_ID["AG-max-set"], FIXTURES))
    assert r.governing_context is None
    assert corpus.governing_object(r.trace) == "sys/inverter[1]/leg[2]/S_lo"


def test_named_context_evaluation_and_unbound_context():
    r = EV.evaluate(None, {"op": "ge", "args": [p("v", "s"), q(760)]}, ENV, "OP-02")
    assert r.truth == Truth.T and r.trace[0] == "v@s[OP-02] = 780 V"
    r = EV.evaluate(None, {"op": "ge", "args": [p("v", "s"), q(760)]}, ENV, "OP-99")
    assert (r.truth, r.error_code) == (Truth.E, "EXPR_TYPE_ERROR")


# --------------------------------------------------------------------------------------------- DR-053 item 4
SIG = {"a.v": "V", "b.v": "V"}


def _rule(cmp_, form="ABSOLUTE", **kw):
    d = {"key": "R", "comparator": cmp_, "lhs": p("a.v"), "rhs": p("b.v"), "units": "V",
         "margin_definition": {"form": form, "safe_sign": "POSITIVE"}}
    d.update(kw)
    return d


def _b(a, b):
    return {"a.v@self": q(a), "b.v@self": q(b)}


def test_margin_ge_is_lhs_minus_rhs_and_le_is_rhs_minus_lhs():
    r = check_constraint(EV, _rule("GE"), SIG, _b(900, 800))
    assert (r.state, r.margin, r.margin_unit, r.relative_margin) == ("PASS", 100, "V", None)
    r = check_constraint(EV, _rule("LE"), SIG, _b(900, 800))
    assert (r.state, r.margin) == ("FAIL", -100)


def test_margin_zero_is_pass_and_margin_is_in_the_declared_unit():
    assert check_constraint(EV, _rule("GE"), SIG, _b(800, 800)).state == "PASS"
    r = check_constraint(EV, _rule("GE", units="kV"), SIG, _b(900, 800))
    assert (r.margin_unit, r.margin) == ("kV", pytest.approx(0.1))


def test_relative_margin_only_for_relative_to_limit_and_nonzero_limit():
    r = check_constraint(EV, _rule("GE", "RELATIVE_TO_LIMIT"), SIG, _b(900, 800))
    assert r.margin == 100 and r.relative_margin == pytest.approx(0.125)
    r = check_constraint(EV, _rule("LE", "RELATIVE_TO_LIMIT"), SIG, _b(900, -800))
    assert r.margin == -1700 and r.relative_margin == pytest.approx(-1700 / 800)
    r = check_constraint(EV, _rule("GE", "RELATIVE_TO_LIMIT"), SIG, _b(5, 0))
    assert r.margin == 5 and r.relative_margin is None
    assert any("relative margin not reported" in t for t in r.trace)


def test_set_rules_and_predicates_report_no_margin():
    d = {"key": "S", "comparator": "IN", "lhs": p("m"), "rhs": p("allowed")}
    r = check_constraint(EV, d, {"m": "ENUM", "allowed": "ENUM_SET"}, {"m@self": "SPWM", "allowed@self": ["SPWM"]})
    assert r.state == "PASS" and r.margin is None and r.relative_margin is None
    r = check_constraint(EV, {"key": "P", "predicate": {"bool": True}}, {}, {})
    assert r.state == "PASS" and r.margin is None


def test_unknown_and_error_states_carry_no_margin():
    r = check_constraint(EV, _rule("GE"), SIG, {"a.v@self": q(1)})
    assert r.state == "UNKNOWN" and r.margin is None
    r = check_constraint(EV, _rule("GE"), SIG, {"a.v@self": q(1), "b.v@self": {"status": "OUT_OF_MODEL_RANGE"}})
    assert (r.state, r.code, r.margin) == ("ERROR", "OUT_OF_MODEL_RANGE", None)


def test_method_and_undefined_comparators_are_rejected_not_guessed():
    for cmp_ in ("METHOD", "EXISTS", "COUNT_EQ"):
        r = check_constraint(EV, _rule(cmp_), SIG, _b(1, 1))
        assert (r.state, r.code) == ("REJECTED", "EXPR_TYPE_ERROR"), cmp_


def test_dimension_mutant_is_rejected_before_evaluation():
    r = check_constraint(EV, _rule("GE"), {"a.v": "V", "b.v": "A"}, _b(1, 1))
    assert (r.state, r.code) == ("REJECTED", "EXPR_DIMENSION_ERROR")
    assert not any("@" in t for t in r.trace)


def _wp4a(case: dict) -> tuple[dict, float]:
    """TC-03/TC-04 in the WP4A form v_block_rated · k_v ≥ stress + overshoot (GD01-N-14); returns (case, k_v)."""
    c = copy.deepcopy(case)
    d = c["constraint"]
    stress_plus_overshoot, k_v = d["rhs"]["args"]
    assert d["rhs"]["op"] == "div" and k_v == {"bind": "stage", "param": "derating.k_v"}
    d["lhs"] = {"op": "mul", "args": [d["lhs"], k_v]}
    d["rhs"] = stress_plus_overshoot
    kv = c["bindings"]["derating.k_v@stage"]
    return c, kv


# The one state the WP4A form changes: TC-03-V4 triggers ERROR by k_v = 0, a division by zero in the GD-01 form.
# In the WP4A form k_v multiplies, so k_v = 0 gives FAIL (no allowed device voltage). S2E-N-04 (owner question).
WP4A_STATE_CHANGES = {"TC-03-V4": "FAIL"}


@pytest.mark.parametrize("cid", [c["id"] for c in CASES if c["id"].startswith(("TC-03-", "TC-04-"))
                                 and c["kind"] == "constraint" and not c["id"].endswith("V6")])
def test_tc03_tc04_in_wp4a_form_margin_in_device_volts(cid):
    case = BY_ID[cid]
    wp4a, kv = _wp4a(case)
    got = corpus.run(EV, wp4a, FIXTURES)
    old = corpus.run(EV, case, FIXTURES)
    assert old["state"] == case["expect"]["state"]
    assert got["state"] == WP4A_STATE_CHANGES.get(cid, old["state"]), (cid, got)
    if cid not in WP4A_STATE_CHANGES:
        assert got.get("governing") == old.get("governing")
    if "margin" in case["expect"]:
        assert got["margin"] == pytest.approx(case["expect"]["margin"] * kv, abs=1e-9)


def test_tc03_v4_in_wp4a_form_reaches_error_by_an_upstream_status():
    wp4a, _ = _wp4a(BY_ID["TC-03-V4"])
    wp4a["bindings"]["derating.k_v@stage"] = {"status": "OUT_OF_MODEL_RANGE"}
    got = corpus.run(EV, wp4a, FIXTURES)
    assert (got["state"], got["code"]) == ("ERROR", "OUT_OF_MODEL_RANGE")


# --------------------------------------------------------------------------------------------- role-union selector
UNION = {"call": "objects", "args": [], "filter": {"role": ["CONTROLLED_SWITCH", "CLAMP_PATH"], "within": "stage"}}
NPC = {"__structure__": FIXTURES["F-NPC"], "__scope__": "sys/inverter[1]"}


def test_role_union_in_the_ast_schema():
    assert list(AST.iter_errors(UNION)) == []
    for bad in ([], ["CLAMP_PATH", "CLAMP_PATH"], [1]):
        node = {"call": "objects", "args": [], "filter": {"role": bad}}
        assert list(AST.iter_errors(node)), bad


def test_role_union_selects_both_roles_in_path_order():
    r = EV.evaluate(None, UNION, NPC)
    s = FIXTURES["F-NPC"]
    want = sorted(o["path"] for o in s["objects"]
                  if o["role"] in ("CONTROLLED_SWITCH", "CLAMP_PATH") and o.get("stage") == s["stage"])
    assert r.value == want and any(x.endswith("Dc1") for x in want) and any(x.endswith("S1") for x in want)
    assert r.trace == (f"objects(role=CONTROLLED_SWITCH|CLAMP_PATH, within=stage) = {len(want)} member(s)",)


def test_role_union_malformed_is_a_type_error_and_undefined_member_is_arithmetic_error():
    for bad in ([], ["A", "A"], [1], 5):
        with pytest.raises(PortError) as e:
            EV.typecheck(None, {"call": "count", "args": [{"call": "objects", "args": [], "filter": {"role": bad}}]},
                         {})
        assert e.value.code == "EXPR_TYPE_ERROR"
    r = EV.evaluate(None, {"call": "objects", "args": [], "filter": {"role": ["CONTROLLED_SWITCH", "NOPE"]}}, NPC)
    assert (r.truth, r.error_code) == (Truth.E, "EXPR_ARITHMETIC_ERROR")


def test_role_union_with_an_undetermined_member_is_unknown():
    s = dict(FIXTURES["F-NPC"], undetermined_roles=["CLAMP_PATH"])
    r = EV.evaluate(None, UNION, {"__structure__": s, "__scope__": "sys/inverter[1]"})
    assert r.truth == Truth.U


def test_tc04_on_switches_and_clamps_via_scope():
    """TC-04 (WP4A form) checked for every switch and clamp of the NPC fixture; one clamp too weak → FAIL there only.

    FIXTURE values (not manufacturer data): 1200 V devices, k_v 0.5, V_dc_hi 800 V, Δv_np 20 V, overshoot 65 V.
    """
    base = BY_ID["TC-04-V1"]
    wp4a, kv = _wp4a(base)
    d = dict(wp4a["constraint"], scope_selector=UNION)
    members = EV.evaluate(None, UNION, NPC).value
    weak = next(m for m in members if m.endswith("Dc2"))
    b = {**corpus.bindings_for(wp4a, FIXTURES), **NPC}
    b = {k: v for k, v in b.items() if "@self" not in k}
    for m in members:
        b[f"pos.switch.v_block_rated@{m}"] = q(900 if m == weak else 1200)
        b[f"pos.switch.v_overshoot@{m}"] = q(65)
    res = check_scope(EV, d, wp4a["signature"], b)
    assert [r.scope_object for r in res] == members
    states = {r.scope_object: r.state for r in res}
    assert states[weak] == "FAIL" and all(s == "PASS" for m, s in states.items() if m != weak)
    ctxs = base["contexts"].values()
    stress = max(c["port.dc_bus.v_dc_hi@stage:DC_IN"]["qty"]["value"] / 2 + c["port.dc_bus.dv_np@stage:DC_IN"]["qty"]
                 ["value"] for c in ctxs)                          # the TC-04-V1 envelope, from the corpus vector
    ok = next(r for r in res if r.state == "PASS")
    assert ok.margin == pytest.approx(1200 * kv - stress - 65, abs=1e-9)
    assert ok.governing_context == base["expect"]["governing"]
    assert next(r for r in res if r.scope_object == weak).margin == pytest.approx(900 * kv - stress - 65, abs=1e-9)


def test_scope_selector_unknown_or_error_or_empty():
    d = dict(_rule("GE"), scope_selector=UNION)
    s = dict(FIXTURES["F-NPC"], undetermined_roles=["CLAMP_PATH"])
    assert [r.state for r in check_scope(EV, d, SIG, {"__structure__": s})] == ["UNKNOWN"]
    assert [r.state for r in check_scope(EV, d, SIG, {})] == ["ERROR"]
    empty = {"call": "objects", "args": [], "filter": {"role": "CLAMP_PATH", "within": "stage"}}
    assert check_scope(EV, dict(d, scope_selector=empty), SIG, {"__structure__": FIXTURES["F-2L"]}) == []


def test_self_binding_reads_the_scope_object_path():
    r = EV.evaluate(None, p("x.v"), {"x.v@a/b": q(5), "x.v@self": q(1), "__self__": "a/b"})
    assert r.value["value"] == 5
    r = EV.evaluate(None, p("x.v", "self:DC_IN"), {"x.v@a/b:DC_IN": q(7), "__self__": "a/b"})
    assert r.value["value"] == 7


# --------------------------------------------------------------------------------------------- 2 safety
LEAVES = [{"bool": True}, {"bool": False}, {"num": 1}, {"num": 0}, q(1), q(2, "A"), {"enum": "SPWM"},
          p("x.v"), p("x.m"), p("x.missing"), {"var": "s"},
          {"interval": {"lo": q(1), "hi": q(2)}}]
JUNK = [None, 3, "x", [], {}, {"op": None}, {"call": 5}, {"param": 1}, {"num": float("nan")}, {"qty": {"value": 1}},
        {"interval": 3}, {"lambda": {"var": "s"}}, {"param": "x.v", "bind": 7}, {"num": 1e308}]
OPS = sorted(V.OPS) + ["pow"]
CALLS = sorted(V.FUNCTIONS) + ["sqrt"]


def random_ast(rng: random.Random, depth: int):
    r = rng.random()
    if depth <= 0 or r < 0.25:
        return rng.choice(LEAVES + JUNK if rng.random() < 0.3 else LEAVES)
    if r < 0.7:
        return {"op": rng.choice(OPS), "args": [random_ast(rng, depth - 1) for _ in range(rng.randint(0, 3))]}
    n = {"call": rng.choice(CALLS), "args": [random_ast(rng, depth - 1) for _ in range(rng.randint(0, 2))]}
    if rng.random() < 0.5:
        n["args"].append({"lambda": {"var": "s", "body": random_ast(rng, depth - 1)}})
    if rng.random() < 0.5:
        n["filter"] = rng.choice([{"role": "CONTROLLED_SWITCH", "within": "stage"}, {"name": "DC_IN"},
                                  {"from": "BAT", "to": "DC"}, {"role": "NOPE"},
                                  {"role": ["CONTROLLED_SWITCH", "PHASE_LEG"]}, {"role": []}])
    return n


def test_fuzz_10000_asts_never_escape_and_every_error_is_catalogued():
    rng = random.Random(20261208)
    b = {"x.v@self": q(1), "x.m@self": "SPWM", "__structure__": FIXTURES["F-2L"], "__scope__": "sys/inverter[1]",
         "__contexts__": {"OP-01": {}, "OP-02": {}}}
    seen = set()
    for _ in range(10_000):
        a = random_ast(rng, rng.randint(1, 5))
        r = EV.evaluate(None, a, b)                       # must not raise
        if r.truth == Truth.E:
            assert r.error_code in CATALOGUE, (a, r)
            seen.add(r.error_code)
        assert not any("internal fault" in t for t in r.trace), (a, r.trace)
        try:
            EV.typecheck(None, a, {"x.v": "V", "x.m": "ENUM"})
        except PortError as e:
            assert e.code in CATALOGUE
    assert {"EXPR_TYPE_ERROR", "EXPR_UNKNOWN_FUNCTION", "EXPR_DIMENSION_ERROR", "EXPR_ARITHMETIC_ERROR"} <= seen


def test_static_limits():
    deep = {"num": 1}
    for _ in range(V.MAX_DEPTH + 1):
        deep = {"op": "neg", "args": [deep]}
    r = EV.evaluate(None, deep, {})
    assert (r.truth, r.error_code) == (Truth.E, "EXPR_RESOURCE_LIMIT")
    wide = {"op": "add", "args": [{"num": 1}] * (V.MAX_NODES + 1)}
    assert EV.evaluate(None, wide, {}).error_code == "EXPR_RESOURCE_LIMIT"
    with pytest.raises(PortError) as e:
        EV.typecheck(None, wide, {})
    assert e.value.code == "EXPR_RESOURCE_LIMIT"


CHILD = r"""
import json, sys, time
sys.path.insert(0, sys.argv[1])
from tests.analysis.evaluator import corpus
from peep.analysis.evaluator import PeepEvaluator
from peep.shared.canonical import sha256_hex
ev = PeepEvaluator()
cases, fx, tol = corpus.load()
mode = sys.argv[2]
if mode == "hash":
    res = {c["id"]: corpus.run(ev, c, fx) for c in cases if c["id"] != "TC-12-V4"}
    print(sha256_hex(json.loads(json.dumps(res, default=repr))))
else:
    from tests.analysis.evaluator import test_evaluator as T
    def extra():
        T.test_fuzz_10000_asts_never_escape_and_every_error_is_catalogued()
        T.test_tc04_on_switches_and_clamps_via_scope()
        T.test_scope_selector_unknown_or_error_or_empty()
    for c in cases:
        if c["id"] != "TC-12-V4":
            corpus.run(ev, c, fx)
    extra()                                           # warm-up: lazy imports and unit parsing outside the hook
    events = {}
    watched = ("open", "socket.", "subprocess.", "os.system", "os.exec", "os.spawn", "import", "urllib.", "ctypes.",
               "os.remove", "shutil.")
    def hook(event, args):
        if event.startswith(watched):
            events[event] = events.get(event, 0) + 1
    sys.addaudithook(hook)
    for c in cases:
        if c["id"] != "TC-12-V4":
            corpus.run(ev, c, fx)
    extra()                                           # fuzz 10,000 and check_scope under the hook too
    t = time.perf_counter()
    got = corpus.run(ev, next(c for c in cases if c["id"] == "TC-12-V4"), fx)
    snap = dict(events)                               # after TC-12-V4 too (PR-S2EVAL-024)
    print(json.dumps({"events": snap, "state": got.get("state"), "code": got.get("code"),
                      "s": time.perf_counter() - t}))
"""


def _child(mode: str, seed: str) -> str:
    out = subprocess.run([sys.executable, "-c", CHILD, str(ROOT), mode], capture_output=True, text=True, cwd=ROOT,
                         env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"}, check=True, timeout=600)
    return out.stdout.strip().splitlines()[-1]


def test_identical_results_across_hash_seeds():
    assert _child("hash", "0") == _child("hash", "12345")


def test_no_file_or_network_access_and_cpu_limit_holds():
    """Audit hook over the corpus, the 10,000-AST fuzz and check_scope; then TC-12-V4 hits the CPU limit."""
    r = json.loads(_child("sandbox", "0"))
    assert r["events"] == {}, r
    assert (r["state"], r["code"]) == ("ERROR", "EXPR_RESOURCE_LIMIT") and r["s"] <= 1.5, r


# --------------------------------------------------------------------------------------------- port + version
def test_implements_the_i6_port_and_has_a_version():
    from peep.analysis import ports
    for name in ("typecheck", "evaluate"):
        assert callable(getattr(EV, name)) and hasattr(ports.Evaluator, name)
    assert EVALUATOR_VERSION == EV.version and EVALUATOR_VERSION.count(".") == 2


def test_k_mod_values_gd01_n10():
    for m, v in (("SPWM", math.sqrt(3) / (2 * math.sqrt(2))), ("SVPWM", 1 / math.sqrt(2)),
                 ("SPWM_3H", 1 / math.sqrt(2))):
        assert EV.evaluate(None, {"call": "k_mod", "args": [{"enum": m}]}, {}).value["value"] == pytest.approx(v)


# --------------------------------------------------------------------------------------------- review r1 fixes
def test_k3_quantifier_and_result_mapping_rows_of_the_fixture():
    qf, rm = K3["quantifiers"], K3["result_mapping"]
    two_l = {"__structure__": FIXTURES["F-2L"], "__scope__": "sys/inverter[1]"}
    none = {"call": "objects", "args": [], "filter": {"role": "CLAMP_PATH", "within": "stage"}}
    body = {"lambda": {"var": "s", "body": {"bool": False}}}
    assert EV.evaluate(None, {"call": "forall", "args": [none, body]}, two_l).truth == Truth(qf["forall_empty_known"])
    assert EV.evaluate(None, {"call": "exists", "args": [none, body]}, two_l).truth == Truth(qf["exists_empty_known"])
    und = {"__structure__": FIXTURES["F-2L-undetermined"], "__scope__": "sys/inverter[1]"}
    sw = {"call": "objects", "args": [], "filter": {"role": "CONTROLLED_SWITCH", "within": "stage"}}
    assert EV.evaluate(None, {"call": "exists", "args": [sw]}, und).truth == Truth(qf["membership_undetermined"])
    bad = {"__structure__": FIXTURES["F-2L-undefined-role"], "__scope__": "sys/inverter[1]"}
    assert EV.evaluate(None, {"call": "count", "args": [sw]}, bad).truth == Truth(qf["count_over_undefined_role"])
    base = {"key": "R", "predicate": {"bool": True}}
    states = {
        "applicability_F": check_constraint(EV, dict(base, applicability={"bool": False}), {}, {}).state,
        "applicability_U_on_unknown_BLOCK": check_constraint(EV, dict(base, applicability=p("u")), {"u": "BOOL"},
                                                             {}).state,
        "expression_T": check_constraint(EV, base, {}, {}).state,
        "expression_F": check_constraint(EV, {"key": "R", "predicate": {"bool": False}}, {}, {}).state,
        "expression_U": check_constraint(EV, {"key": "R", "predicate": p("u")}, {"u": "BOOL"}, {}).state,
        "expression_E": check_constraint(EV, {"key": "R", "predicate": {"op": "ge", "args": [
            {"op": "div", "args": [q(1), q(0)]}, {"num": 0}]}}, {}, {}).state,
        "margin_zero": check_constraint(EV, _rule("GE"), SIG, _b(800, 800)).state,
    }
    for k, v in states.items():
        assert v == rm[k], k
    act = check_constraint(EV, dict(base, applicability=p("u"), on_unknown="ACTIVATE"), {"u": "BOOL"}, {})
    assert rm["applicability_U_on_unknown_ACTIVATE"] == "EVALUATE" and act.state == "PASS"


def test_margin_in_affine_units_is_a_difference():
    sig = {"tj": "degC", "tj_max": "degC"}
    d = {"key": "TJ", "comparator": "LE", "lhs": p("tj"), "rhs": p("tj_max"), "units": "degC"}
    r = check_constraint(EV, d, sig, {"tj@self": q(125, "degC"), "tj_max@self": q(150, "degC")})
    assert (r.state, r.margin, r.margin_unit) == ("PASS", pytest.approx(25), "degC")
    r = check_constraint(EV, dict(d, units="degF"), sig, {"tj@self": q(125, "degC"), "tj_max@self": q(150, "degC")})
    assert r.margin == pytest.approx(45)
    r = check_constraint(EV, dict(d, units="K"), sig, {"tj@self": q(125, "degC"), "tj_max@self": q(150, "degC")})
    assert r.margin == pytest.approx(25)


def test_logarithmic_units_are_refused_not_converted():
    r = EV.evaluate(None, {"op": "ge", "args": [q(3, "dB"), q(0, "dB")]}, {})
    assert (r.truth, r.error_code) == (Truth.E, "EXPR_TYPE_ERROR")
    with pytest.raises(PortError) as e:
        EV.typecheck(None, {"op": "ge", "args": [p("g"), q(0, "dB")]}, {"g": "dB"})
    assert e.value.code == "EXPR_TYPE_ERROR" and "not linear" in e.value.message


def test_read_only_mapping_context_layers_are_read():
    from types import MappingProxyType
    ctxs = MappingProxyType({"OP-01": MappingProxyType({"v@s": q(900)}), "OP-02": MappingProxyType({"v@s": q(800)})})
    r = EV.evaluate(None, _over("max_over"), MappingProxyType({"v@s": q(500), "__contexts__": ctxs}))
    assert r.value["value"] == 900 and r.governing_context == "OP-01"


def test_governing_context_not_taken_from_inside_a_per_object_lambda():
    b = {"__structure__": FIXTURES["F-2L"], "__scope__": "sys/inverter[1]",
         "__contexts__": {"OP-01": {}, "OP-02": {}}}
    sw = {"call": "objects", "args": [], "filter": {"role": "CONTROLLED_SWITCH", "within": "stage"}}
    paths = EV.evaluate(None, sw, b).value
    for i, path in enumerate(paths):           # each switch has its worst case in a different context
        b["__contexts__"]["OP-01"][f"i@{path}"] = q(10 if i else 30, "A")
        b["__contexts__"]["OP-02"][f"i@{path}"] = q(20, "A")
    rule = {"call": "forall", "args": [sw, {"lambda": {"var": "s", "body": {"op": "le", "args": [
        {"call": "max_over", "args": [{"lambda": {"var": "ctx", "body": {"param": "i", "bind": {"var": "s"}}}}]},
        q(25, "A")]}}}]}
    r = EV.evaluate(None, rule, b)
    assert r.truth == Truth.F and r.governing_context is None
    assert "governing_context=OP-01 (max_over)" in r.trace and "governing_context=OP-02 (max_over)" in r.trace


def test_unhashable_operator_or_function_name_is_an_error_value():
    for node in ({"op": ["and"], "args": []}, {"call": {"x": 1}, "args": []}):
        r = EV.evaluate(None, node, {})
        assert (r.truth, r.error_code) == (Truth.E, "EXPR_UNKNOWN_FUNCTION")
        assert compile_ast(node).fn is not None
        with pytest.raises(PortError) as e:
            EV.typecheck(None, node, {})
        assert e.value.code == "EXPR_UNKNOWN_FUNCTION"


def test_upstream_status_outside_the_catalogue_is_a_binding_fault():
    r = EV.evaluate(None, p("x"), {"x@self": {"status": "WHATEVER", "code": "MADE_UP"}})
    assert (r.truth, r.error_code) == (Truth.E, "EXPR_TYPE_ERROR")


def test_unknown_result_has_no_governing_context():
    env = {"__contexts__": {"OP-01": {"v@s": q(1)}, "OP-02": {}}}
    r = EV.evaluate(None, {"op": "ge", "args": [_over("max_over"), q(0)]}, env)
    assert r.truth == Truth.U and r.governing_context is None


# --------------------------------------------------------------------------------------------- review r2 fixes
def test_relative_margin_does_not_depend_on_the_declared_units_zero():
    sig = {"tj": "degC", "tj_max": "degC"}
    d = {"key": "TJ", "comparator": "LE", "lhs": p("tj"), "rhs": p("tj_max"),
         "margin_definition": {"form": "RELATIVE_TO_LIMIT", "safe_sign": "POSITIVE"}}
    b = {"tj@self": q(125, "degC"), "tj_max@self": q(150, "degC")}
    rels = {u: check_constraint(EV, dict(d, units=u), sig, b).relative_margin for u in ("degC", "degF", "K")}
    assert rels["degC"] == pytest.approx(25 / 423.15) == rels["degF"] == rels["K"]


def test_context_layer_that_is_not_a_mapping_is_an_error_not_a_fallback():
    for bad in ([("v@s", 900)], None, "x", 3):
        b = {"v@s": q(500), "__contexts__": {"OP-01": bad, "OP-02": {"v@s": q(800)}}}
        r = EV.evaluate(None, _over("max_over"), b)
        assert (r.truth, r.error_code) == (Truth.E, "EXPR_TYPE_ERROR"), bad


def test_governing_context_not_taken_from_an_aggregation_nested_in_an_envelope_lambda():
    env = {"__contexts__": {"OP1": {"v@s": q(9)}, "OP2": {"v@s": q(1)}}}
    inner = _over("max_over")
    outer = {"call": "max_over", "args": [{"lambda": {"var": "ctx", "body": {"op": "add", "args": [p("v", "s"),
                                                                                                    inner]}}}]}
    r = EV.evaluate(None, outer, env)
    assert r.governing_context == "OP1" and r.value["value"] == 18


@pytest.mark.parametrize("ast,bindings,code", [
    ({"op": "ge", "args": [p("x"), {"num": 0}]}, {"x@self": float("inf")}, "EXPR_TYPE_ERROR"),           # (a)
    ({"op": "ge", "args": [{"num": float("nan")}, {"num": 0}]}, {}, "EXPR_TYPE_ERROR"),                  # (a)
    ({"call": "max", "args": []}, {}, "EXPR_TYPE_ERROR"),                                                # (b)
    ({"call": "max_over", "args": [{"lambda": {"var": "ctx", "body": p("v", "s")}}]},
     {"__contexts__": {"A": {"v@s": q(1)}, "B": {"v@s": q(1, "A")}}}, "EXPR_DIMENSION_ERROR"),           # (c)
    (p("x", 7), {}, "EXPR_TYPE_ERROR"),                                                                  # (d)
    ({"call": "path_crosses_barrier", "args": [], "filter": {"from": "A", "to": "B"}},
     {"__structure__": {"paths": ["A->B"]}}, "EXPR_ARITHMETIC_ERROR"),                                   # (e)
])
def test_s2e_n08_behaviour_changes_against_the_spike(ast, bindings, code):
    r = EV.evaluate(None, ast, bindings)
    assert (r.truth, r.error_code) == (Truth.E, code)


def test_s2e_n08_f_trace_labels():
    r = EV.evaluate(None, _over("max_over"), ENV)
    assert "governing_context=OP-02 (max_over)" in r.trace and not any(t.startswith("governing=") for t in r.trace)


def test_unhashable_status_is_a_binding_fault_not_an_internal_fault():
    r = EV.evaluate(None, p("x"), {"x@self": {"status": ["SOLVER_NOT_CONVERGED"]}})
    assert (r.truth, r.error_code) == (Truth.E, "EXPR_TYPE_ERROR")
    assert not any("internal fault" in t for t in r.trace)
