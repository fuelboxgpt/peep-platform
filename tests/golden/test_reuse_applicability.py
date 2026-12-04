"""U-AC-08: asserts every cell of the expected-results matrix in tasks/CL-01-02/TASK_PACKET.md §5.1.

All data FIXTURE. These tests verify the reference evaluator against the packet's oracle; they are not
model validation or physical validation.
"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worksheets"))

import jsonschema
import reuse_applicability as ra

SCHEMAS = ROOT / "contracts" / "schemas" / "domain"
FX = ra.load_fixture()
T, F, U = "TRUE", "FALSE", "UNKNOWN"

# (block, context) -> {criterion: (result, reason)}
EXPECTED = {
    ("FX-B1", "CTX-1"): {"C1": (T, "OK"), "C2": (T, "OK"), "C3": (T, "OK"), "C4": (T, "OK"), "C5": (T, "OK"),
                         "C6": (T, "OK"), "C7": (T, "NO_REQUIREMENT"), "C8": (T, "OK"), "C9": (T, "OK")},
    ("FX-B1", "CTX-2"): {"C1": (T, "OK"), "C2": (T, "OK"), "C3": (F, "EXCEEDS_RATING"), "C4": (T, "OK"),
                         "C5": (T, "OK"), "C6": (T, "OK"), "C7": (T, "NO_REQUIREMENT"), "C8": (T, "OK"),
                         "C9": (T, "OK")},
    ("FX-B1", "CTX-3"): {"C1": (T, "OK"), "C2": (T, "OK"), "C3": (U, "TARGET_UNSPECIFIED"),
                         "C4": (U, "TARGET_UNSPECIFIED"), "C5": (T, "OK"), "C6": (U, "TARGET_UNSPECIFIED"),
                         "C7": (T, "NO_REQUIREMENT"), "C8": (T, "OK"), "C9": (T, "OK")},
    ("FX-B1", "CTX-4"): {"C1": (F, "FUNCTION_NOT_PROVIDED"), "C2": (F, "PORT_MISSING"),
                         "C3": (U, "TARGET_UNSPECIFIED"), "C4": (U, "TARGET_UNSPECIFIED"), "C5": (T, "OK"),
                         "C6": (U, "TARGET_UNSPECIFIED"), "C7": (U, "TARGET_UNSPECIFIED"),
                         "C8": (U, "TARGET_UNSPECIFIED"), "C9": (T, "OK")},
    ("FX-B3", "CTX-4"): {"C1": (F, "FUNCTION_NOT_PROVIDED"), "C2": (T, "OK"), "C3": (U, "BLOCK_UNSPECIFIED"),
                         "C4": (U, "BLOCK_UNSPECIFIED"), "C5": (T, "OK"), "C6": (U, "BLOCK_UNSPECIFIED"),
                         "C7": (U, "TARGET_UNSPECIFIED"), "C8": (U, "TARGET_UNSPECIFIED"), "C9": (T, "OK")},
    ("FX-B1", "CTX-5a"): {"C1": (T, "OK"), "C2": (T, "OK"), "C3": (T, "OK"), "C4": (T, "OK"), "C5": (T, "OK"),
                          "C6": (T, "OK"), "C7": (T, "NO_REQUIREMENT"), "C8": (T, "OK"), "C9": (T, "OK")},
    ("FX-B1", "CTX-5b"): {"C1": (T, "OK"), "C2": (T, "OK"), "C3": (T, "OK"), "C4": (F, "OUTSIDE_ENVELOPE"),
                          "C5": (T, "OK"), "C6": (T, "OK"), "C7": (T, "NO_REQUIREMENT"), "C8": (T, "OK"),
                          "C9": (T, "OK")},
    ("FX-B2", "CTX-6-DCL"): {"C1": (T, "OK"), "C2": (T, "OK"), "C3": (T, "OK"), "C4": (T, "OK"), "C5": (T, "OK"),
                             "C6": (T, "OK"), "C7": (T, "NO_REQUIREMENT"), "C8": (T, "OK"), "C9": (T, "OK")},
}

# numeric values in the matrix, ±0.01
EXPECTED_NUMBERS = {
    ("FX-B1", "CTX-1"): {"I_rms_A": 146.44, "I_pk_A": 207.10, "Tj_T_C": 118.28},
    ("FX-B1", "CTX-2"): {"I_rms_A": 219.66, "I_pk_A": 310.65, "Tj_T_C": 182.15},
    ("FX-B1", "CTX-5a"): {"Tj_T_C": 123.41},
    ("FX-B1", "CTX-5b"): {"Tj_T_C": 123.42},
    ("FX-B2", "CTX-6-DCL"): {"I_cap_rms_A": 82.75},
}

# context -> (candidates, outcome, status, rule)
EXPECTED_RECOMMENDATION = {
    "CTX-1": (["FX-B1"], "REUSE", "RESOLVED", 6),
    "CTX-2": (["FX-B1"], "ADAPT", "RESOLVED", 4),
    "CTX-3": (["FX-B1"], "REUSE", "UNRESOLVED", 6),
    "CTX-4": (["FX-B1", "FX-B3"], "CREATE", "RESOLVED", 2),
    "CTX-5a": (["FX-B1"], "REUSE", "RESOLVED", 6),
    "CTX-5b": (["FX-B1"], "CREATE", "RESOLVED", 5),
    "CTX-6": (["FX-B1", "FX-B2"], "COMPOSE", "RESOLVED", 3),
}


def _block(bid):
    return next(b for b in FX["blocks"] if b["block_id"] == bid)


def _eval(bid, cid):
    return ra.evaluate(FX, _block(bid), ra.resolve_context(FX, cid))


@pytest.mark.parametrize("key", sorted(EXPECTED))
def test_every_criterion_cell(key):
    res = _eval(*key)
    for crit, (value, reason) in EXPECTED[key].items():
        got = res["criteria"][crit]
        assert (got["result"], got["reason"]) == (value, reason), f"{key} {crit}: {got}"


@pytest.mark.parametrize("key", sorted(EXPECTED_NUMBERS))
def test_numeric_values(key):
    res = _eval(*key)
    for name, value in EXPECTED_NUMBERS[key].items():
        assert res["derived"][name] == pytest.approx(value, abs=0.01), f"{key} {name}"


def test_dc_link_holdup_capacitance():
    res = _eval("FX-B2", "CTX-6-DCL")
    assert res["derived"]["C_F"] * 1e3 == pytest.approx(2.857, abs=0.001)
    assert res["criteria"]["C3"]["values"]["C_F"] == pytest.approx(0.002857, abs=1e-6)


@pytest.mark.parametrize("cid", sorted(EXPECTED_RECOMMENDATION))
def test_recommendation(cid):
    cands, outcome, status, rule = EXPECTED_RECOMMENDATION[cid]
    rec = ra.recommend(FX, cid, cands)
    assert (rec["outcome"], rec["status"], rec["rule"]) == (outcome, status, rule)
    schema = json.loads((SCHEMAS / "reuse_recommendation.schema.json").read_text())
    jsonschema.validate(rec, schema)


def test_adapt_lists_mismatches_and_reverification():
    rec = ra.recommend(FX, "CTX-2", ["FX-B1"])
    assert set(rec["mismatches"]) == {"I_rms_A", "Tj_C"}
    assert rec["reverification_required"] == ["G-07", "G-08"]


def test_unresolved_lists_unknowns_and_defaults_nothing():
    rec = ra.recommend(FX, "CTX-3", ["FX-B1"])
    assert rec["unknown_checks"] == ["FX-B1:C3", "FX-B1:C4", "FX-B1:C6"]
    assert "Tj_C" not in rec["candidates"][0]["derived"]


def test_composition_level_criteria():
    rec = ra.recommend(FX, "CTX-6", ["FX-B1", "FX-B2"])
    assert all(c["result"] == T for c in rec["composition_criteria"].values())
    assert rec["selected"] == ["3xFX-B1", "1xFX-B2"]


def test_inclusive_boundary():
    assert _eval("FX-B1", "CTX-5a")["criteria"]["C4"]["result"] == T
    res = _eval("FX-B1", "CTX-5b")
    assert res["criteria"]["C4"]["result"] == F
    assert res["criteria"]["C4"]["failed_quantities"] == ["V_dc_V"]


def test_invalid_manifest_rule_1():
    with pytest.raises(ra.ManifestInvalid) as exc:
        ra.evaluate(FX, FX["invalid_blocks"][0], ra.resolve_context(FX, "CTX-1"))
    assert str(exc.value).startswith("MANIFEST_INVALID")


def test_k3_values_all_occur():
    seen = {c["result"] for key in EXPECTED for c in _eval(*key)["criteria"].values()}
    assert seen == {T, F, U}


def test_all_rules_exercised():
    rules = {ra.recommend(FX, cid, c)["rule"] for cid, (c, *_rest) in EXPECTED_RECOMMENDATION.items()}
    assert rules == {2, 3, 4, 5, 6}  # rule 1: test_invalid_manifest_rule_1; rule 7: CTX-3 UNRESOLVED


def test_fixture_blocks_validate_against_schema():
    schema = json.loads((SCHEMAS / "block_manifest.schema.json").read_text())
    for b in FX["blocks"]:
        jsonschema.validate(b, schema)


@pytest.mark.parametrize("key", sorted(EXPECTED))
def test_applicability_result_schema(key):
    schema = json.loads((SCHEMAS / "applicability_result.schema.json").read_text())
    res = _eval(*key)
    jsonschema.validate({k: v for k, v in res.items() if k != "derived"}, schema)
