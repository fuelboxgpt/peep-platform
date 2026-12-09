"""OI-064 (DR-054 item 2): the governing context is the one of the logic branch that decided the result, and the
deciding branch is recorded (evaluator 1.1.0, S3-PLAN). Evaluator 1.0.0 named the first envelope aggregation evaluated;
that behaviour is kept behind ``PeepEvaluator(deciding_branches=False)`` for the replay of runs it stored.

FIXTURE bindings.
"""

import pytest

from peep.analysis.evaluator import PeepEvaluator, check_constraint
from peep.analysis.evaluator.engine import EVALUATOR_VERSION, LEGACY_EVALUATOR_VERSION
from peep.analysis.ports import Truth

EV, EV10 = PeepEvaluator(), PeepEvaluator(deciding_branches=False)


def q(x):
    return {"qty": {"value": x, "unit": "V"}}


ENV = {"__contexts__": {"OP-01": {"v@s": q(500)}, "OP-02": {"v@s": q(700)}, "OP-03": {"v@s": q(600)}}}


def over(kind):
    return {"call": kind, "args": [{"lambda": {"var": "ctx", "body": {"param": "v", "bind": "s"}}}]}


def ge(a, x):
    return {"op": "ge", "args": [a, {"qty": {"value": x, "unit": "V"}}]}


LOW, HIGH = ge(over("min_over"), 600), ge(over("max_over"), 600)        # F (governed by OP-01), T (governed by OP-02)
PLAIN_T, PLAIN_F = ge({"qty": {"value": 2, "unit": "V"}}, 1), ge({"qty": {"value": 0, "unit": "V"}}, 1)


def test_versions():
    assert (EV.version, EV10.version) == (EVALUATOR_VERSION, LEGACY_EVALUATOR_VERSION) == ("1.1.0", "1.0.0")


@pytest.mark.parametrize("ast, truth, governing, deciding, legacy", [
    # or: the true branch decides
    ({"op": "or", "args": [LOW, HIGH]}, Truth.T, "OP-02", ("or = T: decided by argument 2 of 2",), "OP-01"),
    ({"op": "or", "args": [HIGH, LOW]}, Truth.T, "OP-02", ("or = T: decided by argument 1 of 2",), "OP-02"),
    # and: the false branch decides
    ({"op": "and", "args": [HIGH, LOW]}, Truth.F, "OP-01", ("and = F: decided by argument 2 of 2",), "OP-02"),
    # every argument was needed: the first aggregation in order, nothing to record
    ({"op": "and", "args": [HIGH, HIGH]}, Truth.T, "OP-02", (), "OP-02"),
    ({"op": "or", "args": [LOW, LOW]}, Truth.F, "OP-01", (), "OP-01"),
    # the deciding branch has no aggregation: no governing context, although another branch has one
    ({"op": "or", "args": [LOW, PLAIN_T]}, Truth.T, None, ("or = T: decided by argument 2 of 2",), "OP-01"),
    ({"op": "and", "args": [PLAIN_F, HIGH]}, Truth.F, None, ("and = F: decided by argument 1 of 2",), "OP-02"),
    # implies(a, b) = or(not a, b): a false premise decides; a true conclusion decides
    ({"op": "implies", "args": [LOW, HIGH]}, Truth.T, "OP-01", (), "OP-01"),          # both not-a and b are true
    ({"op": "implies", "args": [HIGH, HIGH]}, Truth.T, "OP-02", ("implies = T: decided by argument 2 of 2",), "OP-02"),
    ({"op": "implies", "args": [PLAIN_F, LOW]}, Truth.T, None, ("implies = T: decided by argument 1 of 2",), "OP-01"),
    # nested: the inner decision is kept by the outer one
    ({"op": "and", "args": [PLAIN_T, {"op": "or", "args": [LOW, HIGH]}]}, Truth.T, "OP-02",
     ("or = T: decided by argument 2 of 2",), "OP-01"),
    ({"op": "or", "args": [{"op": "and", "args": [HIGH, LOW]}, HIGH]}, Truth.T, "OP-02",
     ("and = F: decided by argument 2 of 2", "or = T: decided by argument 2 of 2"), "OP-02"),
    # not passes its only argument through
    ({"op": "not", "args": [{"op": "or", "args": [LOW, HIGH]}]}, Truth.F, "OP-02", ("or = T: decided by argument 2 of 2",),
     "OP-01"),
])
def test_governing_context_follows_the_deciding_branch(ast, truth, governing, deciding, legacy):
    r = EV.evaluate(None, ast, ENV)
    assert (r.truth, r.governing_context, r.deciding) == (truth, governing, deciding)
    old = EV10.evaluate(None, ast, ENV)                       # 1.0.0: the first aggregation evaluated, no record
    assert (old.truth, old.governing_context, old.deciding) == (truth, legacy, ())
    assert old.trace == r.trace                               # the trace itself did not change


def test_without_an_envelope_aggregation_nothing_is_recorded():
    r = EV.evaluate(None, {"op": "or", "args": [PLAIN_F, PLAIN_T]}, {})
    assert (r.truth, r.governing_context, r.deciding) == (Truth.T, None, ())


def test_an_unknown_or_erroneous_branch_decides_and_no_context_is_named():
    env = {"__contexts__": {"OP-01": {"v@s": q(500), "w@s": q(1)}, "OP-02": {"v@s": q(700)}}}
    unknown = ge({"call": "min_over", "args": [{"lambda": {"var": "ctx", "body": {"param": "w", "bind": "s"}}}]}, 1)
    r = EV.evaluate(None, {"op": "and", "args": [HIGH, unknown]}, env)
    assert (r.truth, r.governing_context) == (Truth.U, None)
    bad = dict(env, __contexts__={**env["__contexts__"], "OP-02": {"v@s": {"status": "SOLVER_NOT_CONVERGED"}}})
    r = EV.evaluate(None, {"op": "or", "args": [HIGH, PLAIN_T]}, bad)
    assert (r.truth, r.error_code, r.governing_context) == (Truth.E, "SOLVER_NOT_CONVERGED", None)


def test_the_rule_result_carries_the_record():
    rule = {"predicate": {"op": "or", "args": [LOW, HIGH]}}
    r = check_constraint(EV, rule, {"v": "V"}, ENV)
    assert (r.state, r.governing_context, r.deciding_branches) == ("PASS", "OP-02", ("or = T: decided by argument 2 of 2",))
    assert r.as_dict()["deciding_branches"] == ["or = T: decided by argument 2 of 2"]
    old = check_constraint(EV10, rule, {"v": "V"}, ENV)
    assert (old.state, old.governing_context, old.deciding_branches) == ("PASS", "OP-01", ())
    assert "deciding_branches" not in old.as_dict()
