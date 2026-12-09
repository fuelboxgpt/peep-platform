"""PR-S3ST-001 (DR-064 item 12 / OI-075 b, APPROVED) at the level of ``runs.assess``, for the statuses that no shipped
method gives through the HTTP path of a test design: INVALID_INPUT and an error code without a text of its own; and the
rule that a non-converged solver group's member outputs are named by the group's line, not twice. The HTTP cases are in
``tests/db/test_s3st_api.py``. No database."""

from peep.analysis.runs import NOT_OK_CONTEXTS, assess, not_ok_outputs

PASS = {"constraint_key": "TC-03", "stage_path": "S", "context_key": None, "result": "PASS", "code": None,
        "severity": "HARD"}


def out(bkey, status, ck="ENV/OP1", name="y"):
    return {"binding_key": bkey, "output": name, "context_key": ck, "status": status}


def test_invalid_input_and_an_uncatalogued_error_code_are_reasons_and_incomplete():
    a, _, reasons = assess([PASS], outputs=[out("S::A", "INVALID_INPUT"), out("S::B", "SOME_ERROR"), out("S::C", "OK")])
    assert a == "INCOMPLETE"
    assert reasons == [
        ("METHOD RESULT NOT OK: S::A (y) in ENV/OP1: INVALID_INPUT — an input has a form the method cannot use, so the "
         "analysis gave no value"),
        ("METHOD RESULT NOT OK: S::B (y) in ENV/OP1: SOME_ERROR — the method reported this error, so the analysis gave "
         "no valid answer")]


def test_all_ok_stays_feasible_and_a_hard_fail_keeps_precedence():
    assert assess([PASS], outputs=[out("S::A", "OK")])[0] == "FEASIBLE"
    fail = dict(PASS, result="FAIL")
    assert assess([fail], outputs=[out("S::A", "UNKNOWN_INPUT")])[0] == "INFEASIBLE"


def test_one_line_per_analysis_and_status_with_the_contexts_counted_beyond_six():
    rows = [out("S::A", "UNKNOWN_INPUT", f"ENV/P{i:02d}", n) for i in range(9) for n in ("y", "z")]
    (line,) = not_ok_outputs(rows)
    assert line.startswith("S::A (y, z) in ENV/P00, ENV/P01, ENV/P02, ENV/P03, ENV/P04, ENV/P05 and 3 more context(s): "
                           "UNKNOWN_INPUT")
    assert NOT_OK_CONTEXTS == 6


def test_members_of_a_group_that_did_not_converge_are_named_by_the_group_line_only():
    groups = [{"group": "SG-ET", "owner": "S::T", "members": ["S::L", "S::T"],
               "contexts": [{"context_key": "ENV/OP1", "status": "CONVERGED"},
                            {"context_key": "ENV/OP2", "status": "SOLVER_NOT_CONVERGED", "reason": "budget"}]}]
    rows = [out("S::L", "OUT_OF_MODEL_RANGE", "ENV/OP1"), out("S::L", "SOLVER_NOT_CONVERGED", "ENV/OP2"),
            out("S::T", "SOLVER_NOT_CONVERGED", "ENV/OP2"), out("S::E", "SOLVER_NOT_CONVERGED", "ENV/OP2")]
    a, _, reasons = assess([PASS], outputs=rows, groups=groups)
    assert a == "INCOMPLETE"
    assert [x.split(" — ")[0] for x in reasons] == [
        "SOLVER GROUP DID NOT CONVERGE: SG-ET in ENV/OP2: SOLVER_NOT_CONVERGED (budget)",
        "METHOD RESULT NOT OK: S::E (y) in ENV/OP2: SOLVER_NOT_CONVERGED",     # downstream of the group: its own line
        "METHOD RESULT NOT OK: S::L (y) in ENV/OP1: OUT_OF_MODEL_RANGE"]       # converged context: a flagged value


def test_param_range_violation_keeps_its_own_line_and_is_not_listed_twice():
    _, _, reasons = assess([PASS], outputs=[out("S::A", "PARAM_RANGE_VIOLATION")])
    assert reasons == [("METHOD INPUT OUT OF RANGE: S::A y in ENV/OP1: the method reports PARAM_RANGE_VIOLATION (an "
                        "input is outside the method's validity domain)")]
