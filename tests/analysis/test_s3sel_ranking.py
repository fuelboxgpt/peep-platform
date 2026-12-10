"""S3-SEL selection: request shape, objectives, screen and Pareto ranking as pure functions (no database).

The HTTP tests (tests/db/test_s3sel_api.py) prove the same rules through the service; these pin the edge cases that a
FIXTURE design cannot reach cheaply (ties in every objective, three objectives, an objective without margins, units)."""

import uuid

import pytest

from peep.analysis.runs import RunInfo
from peep.components.selection import (
    Candidate,
    Objective,
    SelectionRequest,
    binding_constraints,
    dominates,
    objective_value,
    parse_request,
    rank,
    screen,
)
from peep.shared.errors import PortError

LOSS = Objective("loss", "OUTPUT_SUM", "MIN", definitions=("pos.switch.p_loss",))
MARGIN = Objective("margin", "RULE_MARGIN_MIN", "MAX", rules=("thermal.tj_limit_t",))


def cand(ref, **objs):
    c = Candidate(1, uuid.uuid4(), ref, "a" * 64, "NONE", True)
    c.objectives = {k: {"value": v} for k, v in objs.items()}
    return c


def test_dominance_needs_no_worse_everywhere_and_better_somewhere():
    a, b = cand("A", loss=10.0, margin=5.0), cand("B", loss=11.0, margin=5.0)
    assert dominates(a, b, (LOSS, MARGIN)) and not dominates(b, a, (LOSS, MARGIN))
    tie = cand("C", loss=10.0, margin=5.0)
    assert not dominates(a, tie, (LOSS, MARGIN)) and not dominates(tie, a, (LOSS, MARGIN))
    trade = cand("D", loss=9.0, margin=4.0)
    assert not dominates(a, trade, (LOSS, MARGIN)) and not dominates(trade, a, (LOSS, MARGIN))


def test_rank_puts_ties_on_the_front_orders_deterministically_and_names_the_dominators():
    a, b, c, d = cand("Z-part", loss=10.0, margin=5.0), cand("A-part", loss=10.0, margin=5.0), \
        cand("M-part", loss=9.0, margin=1.0), cand("X-part", loss=12.0, margin=4.0)
    rej = cand("R-part")
    rej.rejections.append({"reason": "HARD_RULE_FAIL", "rule": "TC-03"})
    for order in ([a, b, c, d, rej], [rej, d, c, b, a]):
        front = rank(list(order), (LOSS, MARGIN))
        assert [x.reference for x in front] == ["M-part", "A-part", "Z-part"]     # loss, then reference
        assert [x.front_rank for x in front] == [1, 2, 3]
        assert d.outcome == "DOMINATED" and set(d.dominated_by) == {str(a.id), str(b.id)}
        assert rej.outcome == "REJECTED" and rej.front_rank is None and rej.dominated_by == []
    # MAX sense first: the order follows the first objective in its own sense
    front = rank([a, b, c, d], (MARGIN, LOSS))
    assert [x.reference for x in front] == ["A-part", "Z-part", "M-part"]


def test_three_objectives_and_binding_constraints():
    cost = Objective("cost", "OUTPUT_SUM", "MIN", definitions=("x",))
    a, b = cand("A", loss=10.0, margin=5.0, cost=3.0), cand("B", loss=10.0, margin=5.0, cost=2.0)
    rank([a, b], (LOSS, MARGIN, cost))
    assert b.outcome == "PARETO" and a.outcome == "DOMINATED"
    r1, r2 = cand("R1"), cand("R2")
    r1.rejections += [{"reason": "HARD_RULE_FAIL", "rule": "TC-03"}, {"reason": "HARD_RULE_FAIL", "rule": "TC-03"}]
    r2.rejections += [{"reason": "HARD_RULE_FAIL", "rule": "TC-03"}, {"reason": "SOLVER_NOT_CONVERGED", "status": "X"}]
    assert binding_constraints([r1, r2]) == [{"reason": "HARD_RULE_FAIL", "what": "TC-03", "candidates": 2},
                                             {"reason": "SOLVER_NOT_CONVERGED", "what": "X", "candidates": 1}]


def out(path, ck, value, d="pos.switch.p_loss", status="OK", unit="W"):
    return {"definition": d, "element_path": path, "context_key": ck, "value": value, "status": status, "unit": unit,
            "binding_key": "s::A", "output": "o"}


def res(path, ck, margin, key="thermal.tj_limit_t", result="PASS", unit="degC", severity="HARD", code=None):
    return {"constraint_key": key, "stage_path": path, "context_key": ck, "margin": margin, "margin_unit": unit,
            "result": result, "severity": severity, "code": code}


def test_objectives_sum_over_positions_take_the_worst_context_and_refuse_what_is_missing():
    pos = ("s/a", "s/b")
    outs = [out("s/a", "C1", 1.0), out("s/b", "C1", 2.0), out("s/a", "C2", 5.0), out("s/b", "C2", 1.0),
            out("s/c", "C1", 100.0)]                                    # another position: not summed
    v, why = objective_value(LOSS, pos, outs, [], ["C1", "C2"])
    assert why is None and v["value"] == 6.0 and v["context"] == "C2" and v["per_context"] == {"C1": 3.0, "C2": 6.0}
    up = Objective("x", "OUTPUT_SUM", "MAX", definitions=("pos.switch.p_loss",))
    assert objective_value(up, pos, outs, [], ["C1", "C2"])[0]["context"] == "C1"   # worst for MAX: the smallest
    at = Objective("x", "OUTPUT_SUM", "MIN", definitions=("pos.switch.p_loss",), context="C1")
    assert objective_value(at, pos, outs, [], ["C1", "C2"])[0]["value"] == 3.0
    assert objective_value(at, pos, outs, [], ["C2"])[1] == "context C1 is not an operating context of the run"
    assert "exactly one" in objective_value(LOSS, pos, outs[:3], [], ["C1", "C2"])[1]
    bad = outs[:1] + [out("s/b", "C1", None, status="UNKNOWN_INPUT")] + outs[2:4]
    assert "UNKNOWN_INPUT" in objective_value(LOSS, pos, bad, [], ["C1", "C2"])[1]
    mixed = outs[:1] + [out("s/b", "C1", 2.0, unit="kW")] + outs[2:4]
    assert "different units" in objective_value(LOSS, pos, mixed, [], ["C1", "C2"])[1]
    rs = [res("s/a", "C1", 4.0), res("s/b", "C2", 3.0), res("s/c", "C1", -1.0), res("s", None, 9.0, key="other")]
    v, why = objective_value(MARGIN, pos, [], rs, ["C1", "C2"])
    assert v["value"] == 3.0 and v["context"] == "C2"                    # s/c is not a target position
    assert "has no margin" in objective_value(MARGIN, pos, [], [res("s/a", "C1", None, result="ERROR")], ["C1"])[1]
    stage_rule = Objective("m", "RULE_MARGIN_MIN", "MAX", rules=("other",))
    assert objective_value(stage_rule, pos, [], rs, ["C1"])[0]["value"] == 9.0   # a stage result covers its positions


def test_the_screen_rejects_every_listed_status_and_keeps_soft_failures_as_warnings():
    req = SelectionRequest(("s/a",), (), (uuid.uuid4(),), ("TC-03", "thermal.tj_limit_t"), (LOSS,))
    run = RunInfo(uuid.uuid4(), uuid.uuid4(), "COMPLETED_WITH_FINDINGS", "k", "p", "i", "l", "o", {}, (), "DRAFT",
                  None, None)
    outs = [out("s/a", "C1", 1.0), out("s/a", "C2", None, status="MISSING_COMPONENT_DATA"),
            out("s/a", "C3", 7.0, status="OUT_OF_MODEL_RANGE")]
    rs = [res("s/a", "C1", -1.0, result="FAIL"), res("s/a", "C2", None, result="UNKNOWN", code="UNKNOWN_INPUT"),
          res("s/a", "C1", -2.0, key="soft", result="FAIL", severity="SOFT")]
    groups = [{"group": "SG-ET", "contexts": [{"context_key": "C1", "status": "CONVERGED"},
                                              {"context_key": "C2", "status": "SOLVER_DIVERGED", "iterations": 9}]}]
    c = cand("A")
    c.objectives = {}
    screen(req, c, run, outs, rs, groups)
    got = [(r["reason"], r.get("status") or r.get("code") or r.get("rule")) for r in c.rejections]
    assert got == [("HARD_RULE_FAIL", "thermal.tj_limit_t"), ("HARD_RULE_UNKNOWN", "UNKNOWN_INPUT"),
                   ("CRITERION_NOT_EVALUATED", "TC-03"), ("SOLVER_NOT_CONVERGED", "SOLVER_DIVERGED"),
                   ("METHOD_OUTPUT_NOT_OK", "MISSING_COMPONENT_DATA"), ("METHOD_OUTPUT_NOT_OK", "OUT_OF_MODEL_RANGE"),
                   ("RUN_ASSESSMENT_MISSING", None), ("OBJECTIVE_UNAVAILABLE", None)]
    assert c.warnings == ["SOFT FAIL: soft at s/a in C1"]
    failed = RunInfo(uuid.uuid4(), uuid.uuid4(), "FAILED", "k", "p", "i", "l", None, {}, ("FAILED: boom",), "DRAFT",
                     None, None)
    c2 = cand("B")
    screen(req, c2, failed, [], [], [])
    assert c2.rejections == [{"reason": "RUN_FAILED", "detail": ["FAILED: boom"]}]


@pytest.mark.parametrize("raw,field", [
    ([], "body"),
    ({"positions": ["p"], "candidates": [str(uuid.uuid4())], "objectives": [], "x": 1}, "x"),
    ({"positions": [], "candidates": [str(uuid.uuid4())], "objectives": []}, "positions"),
    ({"positions": ["p"], "scratch_positions": ["p"], "candidates": [str(uuid.uuid4())],
      "objectives": [{"name": "a", "kind": "OUTPUT_SUM", "sense": "MIN", "definitions": ["d"]}]}, "scratch_positions"),
    ({"positions": ["p"], "candidates": ["not-a-uuid"], "objectives": []}, "candidates[0]"),
    ({"positions": ["p"], "candidates": [str(uuid.uuid4())] * 2, "objectives": []}, "candidates"),
    ({"positions": ["p"], "candidates": [str(uuid.uuid4()) for _ in range(21)], "objectives": []}, "candidates"),
    ({"positions": ["p"], "candidates": [str(uuid.uuid4())], "objectives": []}, "objectives"),
    ({"positions": ["p"], "candidates": [str(uuid.uuid4())],
      "objectives": [{"name": "a", "kind": "OUTPUT_SUM", "sense": "UP", "definitions": ["d"]}]}, "objectives[0].sense"),
    ({"positions": ["p"], "candidates": [str(uuid.uuid4())],
      "objectives": [{"name": "a", "kind": "RULE_MARGIN_MIN", "sense": "MAX", "definitions": ["d"]}]},
     "objectives[0].definitions"),
    ({"positions": ["p"], "candidates": [str(uuid.uuid4())],
      "objectives": [{"name": "a", "kind": "RULE_MARGIN_MIN", "sense": "MIN", "rules": ["r"]}]}, "objectives[0].sense"),
    ({"positions": ["p"], "candidates": [str(uuid.uuid4())],
      "objectives": [{"name": "a", "kind": "OUTPUT_SUM", "sense": "MIN", "definitions": ["d"], "positions": ["q"]}]},
     "objectives[0].positions[0]"),
])
def test_malformed_requests_name_the_field(raw, field):
    with pytest.raises(PortError) as e:
        parse_request(raw)
    assert e.value.code == "REQ_SCHEMA_INVALID" and e.value.details["field"] == field


def test_a_well_formed_request_round_trips():
    raw = {"positions": ["p", "q"], "candidates": [str(uuid.uuid4())], "criteria": ["TC-03"],
           "objectives": [{"name": "a", "kind": "OUTPUT_SUM", "sense": "MIN", "definitions": ["d"], "context": "C"}]}
    r = parse_request(raw)
    assert r.document() == raw | {"scratch_positions": []}


def run_info(assessment, reasons=()):
    return RunInfo(uuid.uuid4(), uuid.uuid4(), "COMPLETED_WITH_FINDINGS", "k", "p", "i", "l", "o", {}, (), "DRAFT",
                   None, None, assessment, tuple(reasons))


def test_a_hard_error_alone_rejects_and_the_run_verdict_is_read():
    """R20 and PR-S3SEL-004: a HARD ERROR alone rejects; a verdict other than FEASIBLE rejects unless its only reasons
    are the design's own structural findings, which every candidate carries as a warning."""
    req = SelectionRequest(("s/a",), (), (uuid.uuid4(),), (), (LOSS,))
    outs = [out("s/a", "C1", 1.0)]
    c = cand("A")
    c.objectives = {}
    screen(req, c, run_info("INCOMPLETE", ["ERROR X: thermal.tj_limit_t at s/a in C1"]), outs,
           [res("s/a", "C1", None, result="ERROR", code="X")], [])
    assert [r["reason"] for r in c.rejections] == ["HARD_RULE_ERROR", "RUN_ASSESSMENT_INCOMPLETE"]
    d = cand("D")
    d.objectives = {}
    screen(req, d, run_info("INCOMPLETE", ["STRUCTURAL FINDING: CV-02 l_out"]), outs, [res("s/a", "C1", 1.0)], [],
           design_findings=("CV-02 l_out",))
    assert d.rejections == [] and d.warnings == [("DESIGN FINDING (the same for every candidate): STRUCTURAL FINDING: "
                                                  "CV-02 l_out")]
    e = cand("E")
    e.objectives = {}
    screen(req, e, run_info("INCOMPLETE", ["STRUCTURAL FINDING: CV-02 new", "UNRESOLVED METHOD BINDING: X"]), outs,
           [res("s/a", "C1", 1.0)], [], design_findings=("CV-02 l_out",))
    assert e.rejections == [{"reason": "RUN_ASSESSMENT_INCOMPLETE",
                             "detail": ["STRUCTURAL FINDING: CV-02 new", "UNRESOLVED METHOD BINDING: X"]}]


def test_an_objective_reads_its_own_positions():
    o = Objective("x", "OUTPUT_SUM", "MIN", definitions=("pos.switch.p_loss",), positions=("s/c",))
    v, why = objective_value(o, ("s/a",), [out("s/a", "C1", 1.0), out("s/c", "C1", 7.0)], [], ["C1"])
    assert why is None and v["value"] == 7.0
