"""S3-COMP without a database: D.8 curve normalisation and evaluation, the spec-fact vocabulary, read-through
definitions in the PARAMETER package format, and the child bind (tasks/S3-COMP/TASK_PACKET.md acceptance 2, 5, 9)."""

import copy
import math

import pytest

from peep.analysis.planner import method_bind, resolve_bind
from peep.components import curves as C
from peep.components.service import conditions_of, normalise_code
from peep.components.vocabulary import fact_unit
from peep.parameters.definitions import semantic_errors
from peep.shared.errors import PortError

GRID = {"axes": [{"name": "I_C", "unit": "A", "values": [0, 100, 200]},
                 {"name": "T_j", "unit": "degC", "values": [25, 125]}],
        "value": {"name": "V_CE", "unit": "V", "values": [[0.8, 0.7], [1.02, 1.008], [1.24, 1.316]]},
        "digitisation": {"method": "FIXTURE grid"}}


def test_defaults_units_and_exact_grid_values():
    doc = C.normalise(GRID)
    assert doc["extrapolation"] == "FORBIDDEN" and doc["designator"] == "TYP"            # D.8 default
    assert [a["interpolation"] for a in doc["axes"]] == ["LINEAR", "LINEAR"]
    assert C.evaluate(doc, {"I_C": 100, "T_j": 125}) == C.CurveValue(1.008, "OK")
    kilo = copy.deepcopy(GRID)
    kilo["axes"][0] = {"name": "I_C", "unit": "kA", "values": [0, 0.1, 0.2]}
    kilo["value"]["unit"] = "mV"
    kilo["value"]["values"] = [[x * 1000 for x in row] for row in GRID["value"]["values"]]
    assert C.normalise(kilo)["axes"] == doc["axes"]
    assert C.evaluate(C.normalise(kilo), {"I_C": 150, "T_j": 75}).value == pytest.approx(
        C.evaluate(doc, {"I_C": 150, "T_j": 75}).value)


def test_bilinear_between_grid_points():
    doc = C.normalise(GRID)
    # at I = 150 A: 25 °C → 1.13, 125 °C → 1.162; at T_j = 75 °C the mean 1.146
    assert C.evaluate(doc, {"I_C": 150, "T_j": 75}).value == pytest.approx(1.146, abs=1e-12)


def test_log_axis_interpolates_in_log_coordinates():
    doc = C.normalise({"axes": [{"name": "f", "unit": "Hz", "interpolation": "LOG", "values": [100, 10000]}],
                       "value": {"name": "ESR", "unit": "mohm", "values": [20, 10]}, "digitisation": {"method": "x"}})
    assert C.evaluate(doc, {"f": 1000}).value == pytest.approx(0.015)                     # half-way in log f


@pytest.mark.parametrize("point", [{"I_C": 201, "T_j": 25}, {"I_C": -1, "T_j": 25}, {"I_C": 100, "T_j": 126}])
def test_outside_the_grid_is_out_of_model_range_without_a_value(point):
    r = C.evaluate(C.normalise(GRID), point)
    assert (r.value, r.status) == (None, "OUT_OF_MODEL_RANGE") and "FORBIDDEN" in r.note


def test_clamp_and_linear_only_by_declaration_and_still_flagged():
    clamp = C.normalise(GRID | {"extrapolation": "CLAMP"})
    linear = C.normalise(GRID | {"extrapolation": "LINEAR"})
    assert C.evaluate(clamp, {"I_C": 300, "T_j": 25}) == C.CurveValue(1.24, "OUT_OF_MODEL_RANGE", C.evaluate(
        clamp, {"I_C": 300, "T_j": 25}).note)
    r = C.evaluate(linear, {"I_C": 300, "T_j": 25})
    assert r.status == "OUT_OF_MODEL_RANGE" and r.value == pytest.approx(1.46) and "LINEAR by declaration" in r.note


@pytest.mark.parametrize("change, code", [
    (lambda d: d["axes"][0].update(values=[0, 200, 100]), "REQ_SCHEMA_INVALID"),
    (lambda d: d["axes"][0].update(values=[0, 100, 100]), "REQ_SCHEMA_INVALID"),         # M02: duplicate point
    (lambda d: d["digitisation"].update(uncertainty="big"), "REQ_SCHEMA_INVALID"),       # PR-S3COMP-011
    (lambda d: d["digitisation"].update(uncertainty={"rel": -0.1}), "REQ_SCHEMA_INVALID"),
    (lambda d: d["value"].update(unit="GV", values=[[1e300, 1], [1, 1], [1, 1]]), "REQ_SCHEMA_INVALID"),  # -005
    (lambda d: d["axes"][0].update(name="current"), "REQ_SCHEMA_INVALID"),
    (lambda d: d["axes"][0].update(unit="V"), "UNIT_DIMENSION_MISMATCH"),
    (lambda d: d["value"].update(values=[[1, 2]]), "REQ_SCHEMA_INVALID"),
    (lambda d: d.update(extrapolation="SPLINE"), "REQ_SCHEMA_INVALID"),
    (lambda d: d["axes"][0].update(interpolation="SPLINE"), "REQ_SCHEMA_INVALID"),
    (lambda d: d.pop("digitisation"), "REQ_SCHEMA_INVALID"),
    (lambda d: d["value"]["values"][0].__setitem__(0, math.nan), "REQ_SCHEMA_INVALID")])
def test_malformed_curves_are_refused(change, code):
    d = copy.deepcopy(GRID)
    change(d)
    with pytest.raises(PortError) as e:
        C.normalise(d)
    assert e.value.code == code


def test_vocabulary_conditions_and_mpn_normalisation():
    assert fact_unit("v_block_rated") == "V" and fact_unit("foster_diode_tau_3") == "s" and fact_unit("colour") is None
    assert conditions_of({"T_j": {"value": 398.15, "unit": "K"}})["T_j"]["value"] == pytest.approx(125)
    with pytest.raises(PortError):
        conditions_of("T_j = 125 °C")
    with pytest.raises(PortError):
        conditions_of({"T_j": 125})
    assert normalise_code("fix-igbt 1200/300") == "FIXIGBT1200300"


BASE = {"package": "t", "version": "1.0.0", "package_type": "PARAMETER", "change_class": "MINOR"}


def _def(**kw):
    return {"key": "pos.switch.x", "bindable_kind": "DESIGN_OBJECT", "applies_to": ["pos.switch"],
            "quantity_identity": "switch.x", "unit": "V", "value_forms": ["SCALAR"], "contexts": ["DESIGN_WIDE"],
            "behaviour": "CONSTRAINT", "configurability": "NOT_SETTABLE", "read_through": {"fact": "v_block_rated"}} | kw


def test_read_through_definitions_are_checked_at_publication():
    assert semantic_errors(BASE | {"definitions": [_def()]}) == []
    bad = semantic_errors(BASE | {"definitions": [_def(configurability="ENTERED")]})
    assert any("read_through" in p for p, _ in bad)                                       # never entered (B.8)
    assert semantic_errors(BASE | {"definitions": [_def(unit="A")]})                      # V fact into an A definition
    assert semantic_errors(BASE | {"definitions": [_def(read_through={"fact": "colour"})]})
    assert semantic_errors(BASE | {"definitions": [_def(unit="", read_through={"assignment": "multiplicity"})]}) == []


def test_child_bind_reaches_a_descendant_position():
    assert method_bind("child:cap_bank") == "self/cap_bank"
    assert resolve_bind("sys/dclink[1]", "self/cap_bank") == "sys/dclink[1]/cap_bank"
    assert resolve_bind("sys/inverter[1]", "self:DC_IN") == "sys/inverter[1]:DC_IN"
    assert resolve_bind("sys/inverter[1]/leg[A]/S_hi", "sys/inverter[1]:DC_IN") == "sys/inverter[1]:DC_IN"


def test_a_point_is_checked_against_the_curve_axes_and_conditions():
    """PR-S3COMP-011: an unknown coordinate is refused; a recorded condition at another value gives no value."""
    doc = C.normalise(GRID | {"digitisation": {"method": "x", "uncertainty": {"rel": 0.02}}})
    doc["conditions"] = {"V_GE": {"value": 15.0, "unit": "V"}}
    assert C.evaluate(doc, {"I_C": 100, "T_j": 125, "V_GE": 15}).value == pytest.approx(1.008)
    r = C.evaluate(doc, {"I_C": 100, "T_j": 125, "V_GE": 20})
    assert (r.value, r.status) == (None, "OUT_OF_MODEL_RANGE") and "recorded at 15" in r.note
    with pytest.raises(PortError):
        C.evaluate(doc, {"I_C": 100, "T_j": 125, "R_g": 2})


@pytest.mark.parametrize("bind", ["parent", "net:dc_plus"])
def test_binds_that_runs_do_not_resolve_fail_the_run(bind):
    """PR-S3COMP-010: parent and net: binds are refused (PATH_NOT_FOUND), never resolved to a literal path."""
    from peep.analysis.runs import _bad_port
    man = {"inputs": [{"name": "x", "definition": "pos.cap_bank.esr", "bind": bind}], "outputs": []}
    assert _bad_port(man, "sys/dclink[1]", None).startswith("PATH_NOT_FOUND: input x binds " + bind)
    assert _bad_port(man | {"inputs": [{"name": "x", "bind": "child:cap_bank"}]}, "sys/dclink[1]", None) is None


def test_read_through_reports_a_fact_whose_unit_does_not_convert():
    """PR-S3COMP-019: one matching fact whose unit does not convert to the definition's unit gives a reason (the run
    binds MISSING_COMPONENT_DATA), never an IndexError."""
    from types import SimpleNamespace

    from peep.analysis.read_through import _value
    f = SimpleNamespace(key="v_block_rated", designator="MAX", value=1200.0, unit="V", conditions={})
    info = SimpleNamespace(reference="FIXTURE-MFR:X#A", facts=(f,))
    assert _value({"fact": "v_block_rated"}, info, 1, "V") == (1200.0, None)
    value, why = _value({"fact": "v_block_rated"}, info, 1, "A")
    assert value is None and why == "FIXTURE-MFR:X#A fact v_block_rated in 'V' does not convert to 'A'"
