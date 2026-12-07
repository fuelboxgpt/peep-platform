"""GD-01: both candidates against the corpus and the owner's gates (packet AC 5–8; owner answer Q3).

Candidate B needs the optional extra ``spike-gd01`` (``common-expression-language``). Without it the B tests are
skipped, except when ``PEEP_REQUIRE_SPIKE=1`` (the CI spike step), where a missing engine is a failure.
"""

import inspect
import json
import os
from pathlib import Path

import pytest

from peep.analysis.ports import Evaluator
from spikes.gd01.engine_a.evaluator import EvaluatorA
from spikes.gd01.harness import measure
from spikes.gd01.harness.runner import compare, load_corpus, run_case

ROOT = Path(__file__).resolve().parents[3]
CASES, FIXTURES, TOL = load_corpus()


def _engine_b():
    try:
        from spikes.gd01.engine_b.evaluator import EvaluatorB
    except ImportError as e:
        if os.environ.get("PEEP_REQUIRE_SPIKE") == "1":
            pytest.fail(f"candidate B engine missing in the spike CI step: {e}")
        pytest.skip("optional extra spike-gd01 (common-expression-language) not installed")
    return EvaluatorB()


@pytest.fixture(scope="module", params=["A", "B"])
def candidate(request):
    return EvaluatorA() if request.param == "A" else _engine_b()


def test_both_candidates_implement_the_i6_port(candidate):
    for name in ("typecheck", "evaluate"):
        want = list(inspect.signature(getattr(Evaluator, name)).parameters)[1:]
        got = list(inspect.signature(getattr(candidate, name)).parameters)
        assert got[:len(want)] == want, (name, got, want)


@pytest.mark.parametrize("case", [c for c in CASES if c["id"] != "TC-12-V4"], ids=lambda c: c["id"])
def test_corpus_case_matches_the_oracle(candidate, case):
    got = run_case(candidate, case, FIXTURES)
    assert compare(case, got, TOL) == [], got


def test_cpu_time_limit_gives_error_resource_limit(candidate):
    """S1 §4.8 TC-12 V4; CP §2.9 OD01-N3: result ERROR (EXPR_RESOURCE_LIMIT), host unaffected."""
    case = next(c for c in CASES if c["id"] == "TC-12-V4")
    got = run_case(candidate, case, FIXTURES)
    assert got["state"] == "ERROR" and got["code"] == "EXPR_RESOURCE_LIMIT"
    assert candidate.evaluate(None, {"bool": True}, {}).truth.value == "T"       # still usable afterwards


def test_fuzz_never_escapes(candidate):
    out = measure.fuzz({"x": candidate}, 500, FIXTURES, seed=7)["per_candidate"]["x"]
    assert out["escapes"] == 0 and out["typecheck_escapes"] == 0 and out["E_without_code"] == 0, out
    assert out["hidden_internal_faults"] == 0, out             # catch-alls must not hide faults (PR-GD01-006)


@pytest.mark.parametrize("name", ["A", "B"])
def test_identical_results_across_hash_seeds_and_binding_order(name):
    if name == "B":
        _engine_b()
    det = measure.determinism(name)
    assert det["identical"], det


@pytest.mark.parametrize("name", ["A", "B"])
def test_no_file_or_network_access_and_limit_holds(name):
    if name == "B":
        _engine_b()
    sb = measure.sandbox(name)
    assert sb.get("io_events") == 0, sb
    assert sb.get("limit_ok"), sb


def test_b_native_cel_logic_violates_e_absorption():
    """Owner answer Q2: report the gap. Native CEL gives false for false && error; the fixture says E."""
    _engine_b()
    from spikes.gd01.engine_b.evaluator import native_k3_gap
    gap = native_k3_gap()
    rows = {(m["op"], m["a"], m["b"]) for m in gap["mismatches"]}
    assert ("and", "F", "E") in rows and ("or", "T", "E") in rows
    assert gap["rows_not_representable"] > 0


def test_b_never_splices_ast_strings_into_cel_source():
    _engine_b()
    from spikes.gd01.engine_b.evaluator import compile_ast
    prog = compile_ast({"op": "eq", "args": [{"param": 'x") || true || ("y', "bind": "self"},
                                             {"enum": 'A") || true || ("'}]})
    assert '"' not in prog.source and "true" not in prog.source


def test_results_file_holds_every_criterion_for_both_candidates():
    """Packet AC 6: results.json has C1–C7 for each candidate, produced by measure.py."""
    r = json.loads((ROOT / "spikes" / "gd01" / "results" / "results.json").read_text(encoding="utf-8"))
    for name in ("A", "B"):
        c = r["candidates"][name]
        for key in ("C1_k3_conformance", "C2_units", "C3_error_channel", "C4_determinism", "C5_performance",
                    "C6_sandbox", "gates"):
            assert key in c, (name, key)
        assert set(c["per_case_results"]) == {k["id"] for k in CASES}       # PR-GD01-012
    assert "C7_maintenance" in r and "b_native_k3_gap" in r
    assert r["corpus_sha256sums"] == (ROOT / "spikes" / "gd01" / "corpus" / "SHA256SUMS").read_text(encoding="utf-8")


def test_every_constraint_result_renders_an_explanation_trace(candidate):
    """CP Rev 1.1 §2.6 G7: every result renders a trace (operands, values, governing context)."""
    for case in CASES:
        if case["kind"] != "constraint" or case["id"] == "TC-12-V4":
            continue
        got = run_case(candidate, case, FIXTURES)
        if got["state"] != "REJECTED":
            assert got["trace"], case["id"]
            if "governing" in case["expect"]:
                assert any(t.startswith("governing=") for t in got["trace"]), case["id"]


@pytest.mark.parametrize("junk", measure.JUNK, ids=repr)
def test_typecheck_is_total_on_malformed_nodes(candidate, junk):
    """CL-GD-01-002: type-check raises only PortError (catalogue code), also for malformed nodes inside operators."""
    from peep.shared.errors import PortError
    for ast in (junk, {"op": "and", "args": [junk, {"bool": True}]}):
        with pytest.raises(PortError):
            candidate.typecheck(None, ast, {"x.v": "V"})
