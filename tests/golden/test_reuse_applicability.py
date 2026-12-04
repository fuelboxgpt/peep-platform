"""U-AC-08: asserts every cell of the expected-results matrix in tasks/CL-01-02/TASK_PACKET.md §5.1.

All data FIXTURE. These tests verify the reference evaluator against the packet's oracle; they are not
model validation or physical validation.
"""
import copy
import json
import pathlib
import re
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
    ("FX-B3", "CTX-4"): {"C1": (F, "FUNCTION_NOT_PROVIDED"), "C2": (F, "DIRECTION_INCOMPATIBLE"),
                         "C3": (U, "BLOCK_UNSPECIFIED"),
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
    c3 = rec["composition_criteria"]["C3"]["values"]
    assert c3["C_provided_F"] >= c3["C_required_F"] == pytest.approx(0.002857, abs=1e-6)
    instances = [r["instance"] for r in rec["candidates"] if "instance" in r]
    assert instances == ["leg[1]", "leg[2]", "leg[3]", "dc_link[1]"]
    # rule 3 'only': each single candidate fails C1 against the stage function before composition is tried
    singles = [r for r in rec["candidates"] if "instance" not in r]
    assert [r["criteria"]["C1"]["result"] for r in singles] == [F, F]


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


# ---------------------------------------------------------------- CX-CL0102-D-002: interface dimensions
def _ctx_with_port(change):
    fx = copy.deepcopy(FX)
    fx["contexts"]["CTX-X"] = copy.deepcopy(fx["contexts"]["CTX-1"])
    change(fx["contexts"]["CTX-X"]["required_ports"][0])
    return fx


@pytest.mark.parametrize("change, result, reason", [
    (lambda p: p.update(direction="BIDIRECTIONAL"), T, "OK"),                    # block DC_IN is bidirectional
    (lambda p: p.update(port_type="DC_BUS_3W"), F, "PORT_MISSING"),
    (lambda p: p.update(polarity="N_P"), F, "POLARITY_INCOMPATIBLE"),
    (lambda p: p["units"].update(voltage="kV"), F, "UNITS_INCOMPATIBLE"),
    (lambda p: p["units"].update(power="W"), U, "BLOCK_UNSPECIFIED"),          # block states no power unit
])
def test_c2_port_dimensions(change, result, reason):
    fx = _ctx_with_port(change)
    res = ra.evaluate(fx, _block("FX-B1"), ra.resolve_context(fx, "CTX-X"))
    assert (res["criteria"]["C2"]["result"], res["criteria"]["C2"]["reason"]) == (result, reason)


def test_c2_direction_incompatible_for_output_only_port():
    fx = copy.deepcopy(FX)
    blk = copy.deepcopy(_block("FX-B1"))
    blk["interfaces"][0]["direction"] = "OUTPUT"                                 # DC_IN wrongly output-only
    res = ra.evaluate(fx, blk, ra.resolve_context(fx, "CTX-1"))
    assert (res["criteria"]["C2"]["result"], res["criteria"]["C2"]["reason"]) == (F, "DIRECTION_INCOMPATIBLE")


def test_c2_block_without_polarity_is_unknown():
    blk = copy.deepcopy(_block("FX-B1"))
    del blk["interfaces"][0]["polarity"]
    res = ra.evaluate(FX, blk, ra.resolve_context(FX, "CTX-1"))
    assert (res["criteria"]["C2"]["result"], res["criteria"]["C2"]["reason"]) == (U, "BLOCK_UNSPECIFIED")


# ---------------------------------------------------------------- CX-CL0102-D-003: composition validation
def _recipe_variant(change):
    fx = copy.deepcopy(FX)
    change(fx["composition_recipes"]["RCP-INV2L-3PH"])
    return fx


def test_composition_wrong_function_is_not_composed():
    fx = _recipe_variant(lambda r: r.update(provides="INVERTER_STAGE_3PH_2L"))
    fx["contexts"]["CTX-6"]["function_required"] = "INVERTER_STAGE_3PH_3L_NPC"
    rec = ra.recommend(fx, "CTX-6", ["FX-B1", "FX-B2"], recipes=["RCP-INV2L-3PH"])
    attempt = rec["composition_attempts"][0]
    assert attempt["criteria"]["C1"]["result"] == F
    assert rec["outcome"] == "CREATE"


@pytest.mark.parametrize("change, message", [
    (lambda r: r["slots"][0].update(count=0), "count 0"),
    (lambda r: r["slots"][0].update(count="3"), "count '3'"),
    (lambda r: r["slots"].pop(1) and r["bindings"].clear(), None),             # missing DC-link role: see below
    (lambda r: r["slots"][1].update(function="DC_LINK_3W"), "no candidate for role dc_link"),
    (lambda r: r["bindings"][0].update(to="dc_link[1].DC_MISSING"), "unknown port"),
    (lambda r: r["bindings"][0].update(to="dc_link[2].DC_OUT"), "exceeds slot count"),
    (lambda r: r["bindings"][0].update(to="filter[1].DC_OUT"), "unknown role"),
])
def test_composition_invalid_recipes(change, message):
    fx = _recipe_variant(change)
    if message is None:
        # A recipe without its DC-link role cannot meet the stage hold-up requirement (2.857 mF needed,
        # nothing provided): composition C3 is FALSE and COMPOSE is not recommended.
        comp, _members, sel = ra.evaluate_composition(fx, ra.resolve_context(fx, "CTX-6"), "RCP-INV2L-3PH",
                                                     ["FX-B1", "FX-B2"])
        assert sel == ["3xFX-B1"]
        assert (comp["C3"]["result"], comp["C3"]["reason"]) == (F, "REQUIREMENT_NOT_COVERED")
        assert ra.recommend(fx, "CTX-6", ["FX-B1", "FX-B2"])["outcome"] == "CREATE"
        return
    with pytest.raises(ra.CompositionInvalid) as exc:
        ra.evaluate_composition(fx, ra.resolve_context(fx, "CTX-6"), "RCP-INV2L-3PH", ["FX-B1", "FX-B2"])
    assert message in str(exc.value)
    rec = ra.recommend(fx, "CTX-6", ["FX-B1", "FX-B2"])
    assert rec["outcome"] == "CREATE" and "error" in rec["composition_attempts"][0]


def test_composition_incompatible_binding():
    fx = copy.deepcopy(FX)
    next(b for b in fx["blocks"] if b["block_id"] == "FX-B2")["interfaces"][0]["polarity"] = "N_P"
    rec = ra.recommend(fx, "CTX-6", ["FX-B1", "FX-B2"])
    assert rec["composition_attempts"][0]["criteria"]["C2"]["result"] == F
    assert rec["outcome"] != "COMPOSE"


# ---------------------------------------------------------------- CX-CL0102-D-004: evidence references
EVIDENCE_PATTERN = re.compile(r"^(manifest|context|lockfile|calc|recipe):.+$")


@pytest.mark.parametrize("key", sorted(EXPECTED))
def test_every_criterion_has_evidence_ref(key):
    res = _eval(*key)
    for crit, value in res["criteria"].items():
        assert EVIDENCE_PATTERN.match(value["evidence_ref"]), f"{key} {crit}: {value['evidence_ref']}"


def test_calculated_criteria_reference_the_calculation():
    res = _eval("FX-B1", "CTX-1")
    calc = res["derived"]["calc_ref"]
    assert calc.startswith("calc:G-01+G-07+G-08:")
    assert res["criteria"]["C3"]["evidence_ref"] == calc
    assert res["criteria"]["C6"]["evidence_ref"] == calc
    assert _eval("FX-B1", "CTX-1")["derived"]["calc_ref"] == calc               # deterministic fingerprint
    assert _eval("FX-B1", "CTX-2")["derived"]["calc_ref"] != calc               # input change -> new reference


def test_missing_data_reference_says_absent():
    res = _eval("FX-B1", "CTX-3")
    assert res["criteria"]["C4"]["evidence_ref"].endswith(":absent")
    assert "T_amb_C" in res["criteria"]["C4"]["evidence_ref"]


def test_composition_criteria_reference_recipe():
    rec = ra.recommend(FX, "CTX-6", ["FX-B1", "FX-B2"])
    assert all(c["evidence_ref"] == "recipe:RCP-INV2L-3PH" for c in rec["composition_criteria"].values())
