"""Evaluator v0 (CL-11c R-04): K3 with ERROR absorption against contracts/fixtures/k3_truth_table.json."""

import json
from pathlib import Path

import pytest

from peep.analysis.evaluator_v0 import MAX_DEPTH, UNKNOWN, EvaluatorV0
from peep.analysis.ports import Truth

ROOT = Path(__file__).resolve().parents[2]
K3 = json.loads((ROOT / "contracts" / "fixtures" / "k3_truth_table.json").read_text())
EV = EvaluatorV0()


def lit(v):
    """A node evaluating to T, F, U (missing parameter) or E (type error)."""
    return {"T": {"bool": True}, "F": {"bool": False}, "U": {"param": "config.missing", "bind": "self"},
            "E": {"op": "not", "args": [{"num": 1}]}}[v]


def run(ast, bindings=None):
    return EV.evaluate(None, ast, bindings or {})


@pytest.mark.parametrize("row", K3["binary"], ids=lambda r: f"{r['a']}{r['b']}")
@pytest.mark.parametrize("op", ["and", "or", "implies"])
def test_binary_truth_table(row, op):
    assert run({"op": op, "args": [lit(row["a"]), lit(row["b"])]}).truth == Truth(row[op])


@pytest.mark.parametrize("a,expect", K3["not"].items())
def test_not(a, expect):
    assert run({"op": "not", "args": [lit(a)]}).truth == Truth(expect)


def test_applicability_example_from_the_fixture_package():
    ast = {"op": "eq", "args": [{"param": "config.reverse_path_impl", "bind": "self/S_hi"}, {"enum": "DISCRETE"}]}
    key = "config.reverse_path_impl@self/S_hi"
    assert run(ast, {key: "DISCRETE"}).truth == Truth.T
    assert run(ast, {key: "CO_PACKED_DIODE"}).truth == Truth.F
    assert run(ast, {key: UNKNOWN}).truth == Truth.U
    assert run(ast, {}).truth == Truth.U                                  # missing value: never a guess


def test_type_mismatch_is_error_not_exception():
    r = run({"op": "eq", "args": [{"num": 1}, {"enum": "A"}]})
    assert r.truth == Truth.E and r.error_code == "EXPR_TYPE_ERROR"
    assert run({"op": "lt", "args": [{"enum": "A"}, {"enum": "B"}]}).truth == Truth.E


def test_numeric_comparisons():
    assert run({"op": "lt", "args": [{"num": 1}, {"num": 2}]}).truth == Truth.T
    assert run({"op": "ge", "args": [{"num": 1}, {"num": 2}]}).truth == Truth.F


def test_outside_v0_subset_is_error():
    r = run({"call": "count", "args": []})
    assert r.truth == Truth.E and r.error_code == "EXPR_UNKNOWN_FUNCTION"
    assert run({"op": "add", "args": [{"num": 1}, {"num": 2}]}).error_code == "EXPR_UNKNOWN_FUNCTION"


@pytest.mark.parametrize("bad", [None, [], "x", {"op": "and", "args": [{"bool": True}]}, {"bool": 1}, {"num": True}])
def test_malformed_input_never_raises(bad):
    assert run(bad).truth == Truth.E


def test_depth_limit():
    node = {"bool": True}
    for _ in range(MAX_DEPTH + 2):
        node = {"op": "not", "args": [node]}
    r = run(node)
    assert r.truth == Truth.E and r.error_code == "EXPR_RESOURCE_LIMIT"


def test_deterministic():
    ast = {"op": "or", "args": [lit("U"), lit("T")]}
    assert {run(ast).truth for _ in range(5)} == {Truth.T}
