"""Envelope generators without a database (S3-ENV, DR-071): keys, combinations, exclusions, limits, UNKNOWN bounds.

Rev 3.0 E.6: CORNERS "the 2^n combinations of range bounds, filtered by declared exclusions"; SWEEP "a grid over
selected variables"; "Re-generation with the same envelope version and generator settings gives identical context
keys". FIXTURE ranges only.
"""

import itertools
import random

import pytest

from peep.parameters import envelope_generators as G
from peep.shared.errors import PortError


def spec(**gens):
    return {"ranges": {"p_out": {"lo": 50, "hi": 100, "unit": "kW"}, "power_factor": {"lo": 0.8, "hi": 1.0, "unit": ""},
                       "ambient_temperature": {"lo": -10, "hi": 45, "unit": "degC"}},
            "generators": [{"key": k} | g for k, g in gens.items()]}


def keys(raw, env="ENV"):
    return [p.key for p in G.points(env, G.normalise(raw))]


def test_corners_are_two_to_the_n_and_keys_are_deterministic():
    raw = spec(C={"kind": "CORNERS", "variables": ["p_out", "power_factor", "ambient_temperature"]})
    pts = G.points("ENV", G.normalise(raw))
    assert len(pts) == 8 and len({p.key for p in pts}) == 8
    assert {tuple(c.at for c in p.coordinates.values()) for p in pts} == set(itertools.product(("lo", "hi"), repeat=3))
    assert keys(raw) == keys(raw) == sorted(keys(raw))
    assert all(k.startswith("ENV/C-") and len(k) == len("ENV/C-") + 12 for k in keys(raw))


def test_keys_do_not_depend_on_order_units_or_unrelated_ranges():
    raw = spec(S={"kind": "SWEEP", "variables": {"p_out": {"steps": 3}, "power_factor": {"values": [0.8, 0.9, 1.0]}}})
    base = keys(raw)
    shuffled = dict(raw)
    shuffled["ranges"] = dict(reversed(list(raw["ranges"].items())))
    vals = [0.8, 0.9, 1.0]
    random.Random(1).shuffle(vals)
    shuffled["generators"] = [{"key": "S", "kind": "SWEEP", "variables": {"power_factor": {"values": vals},
                                                                          "p_out": {"values": [100000, 50000, 75000]}}}]
    shuffled["ranges"] = shuffled["ranges"] | {"p_out": {"lo": 50000, "hi": 100000, "unit": "W"}}
    assert keys(shuffled) == base
    more = spec(S=raw["generators"][0], T={"kind": "CORNERS", "variables": ["ambient_temperature"]})
    assert set(base) <= set(keys(more)) and len(keys(more)) == len(base) + 2
    # grid arithmetic noise is not a new point: 0.8 + 2 × 0.1 is the same coordinate as 1.0
    noisy = spec(S={"kind": "SWEEP", "variables": {"power_factor": {"steps": 3}}})
    exact = spec(S={"kind": "SWEEP", "variables": {"power_factor": {"values": [0.8, 0.9, 1.0]}}})
    assert keys(noisy) == keys(exact)


def test_exclusions_and_degenerate_ranges():
    raw = spec(C={"kind": "CORNERS", "variables": ["p_out", "power_factor"], "exclude": [{"p_out": "lo", "power_factor": "lo"}]})
    pts = G.points("ENV", G.normalise(raw))
    assert sorted((p.coordinates["p_out"].at, p.coordinates["power_factor"].at) for p in pts) == [
        ("hi", "hi"), ("hi", "lo"), ("lo", "hi")]
    raw["ranges"]["power_factor"] = {"lo": 0.95, "hi": 0.95, "unit": ""}
    raw["generators"][0]["exclude"] = []
    assert len(keys(raw)) == 2                                   # one PF value: no duplicate corner
    sw = spec(S={"kind": "SWEEP", "variables": {"p_out": {"steps": 3}}, "exclude": [{"p_out": 75}]})
    assert [p.coordinates["p_out"].value for p in G.points("ENV", G.normalise(sw))] in ([50, 100], [100, 50])


def test_unknown_bounds_are_never_defaulted():
    raw = spec(C={"kind": "CORNERS", "variables": ["p_out"]})
    raw["ranges"]["p_out"]["lo"] = None
    pts = G.points("ENV", G.normalise(raw))
    assert sorted((p.coordinates["p_out"].value, p.coordinates["p_out"].at) for p in pts if p.coordinates["p_out"].value) \
        == [(100.0, "hi")]
    assert [p.coordinates["p_out"].at for p in pts if p.coordinates["p_out"].value is None] == ["lo"]
    raw["generators"] = [{"key": "S", "kind": "SWEEP", "variables": {"p_out": {"steps": 2}}}]
    with pytest.raises(PortError) as e:
        G.points("ENV", G.normalise(raw))
    assert e.value.code == "ENVELOPE_RANGE_UNKNOWN"


@pytest.mark.parametrize("raw,code", [
    (spec(S={"kind": "SWEEP", "variables": {"p_out": {"steps": 1000}, "power_factor": {"steps": 2}}}), "GENERATOR_POINT_LIMIT"),
    (spec(S={"kind": "SWEEP", "variables": {"p_out": {"steps": 10}}}) | {"max_points": 9}, "GENERATOR_POINT_LIMIT"),
    (spec(S={"kind": "SWEEP", "variables": {"p_out": {"values": [40]}}}), "PARAM_RANGE_VIOLATION"),
    (spec(P={"kind": "PROFILE"}), "REQ_SCHEMA_INVALID"),
    (spec(S={"kind": "SWEEP", "variables": {"p_out": {"steps": 2, "values": [60]}}}), "REQ_SCHEMA_INVALID"),
    ({"ranges": {"p_out": {"lo": float("nan"), "hi": 1, "unit": "kW"}}, "generators": []}, "REQ_SCHEMA_INVALID"),
    ({"ranges": {"p_out": {"lo": 2, "hi": 1, "unit": "kW"}}, "generators": []}, "REQ_SCHEMA_INVALID"),
], ids=["platform-limit", "max-points", "value-outside-range", "profile", "steps-and-values", "nan", "lo-above-hi"])
def test_refusals(raw, code):
    with pytest.raises(PortError) as e:
        G.points("ENV", G.normalise(raw))
    assert e.value.code == code


def test_version_is_the_hash_of_the_normalised_specification():
    a = spec(C={"kind": "CORNERS", "variables": ["power_factor", "p_out"]})
    b = spec(C={"kind": "CORNERS", "variables": ["p_out", "power_factor"]})
    assert G.version(G.normalise(a)) == G.version(G.normalise(b))
    b["ranges"]["p_out"]["hi"] = 99
    assert G.version(G.normalise(a)) != G.version(G.normalise(b))


def test_values_differing_in_the_seventh_digit_are_two_points():
    """M01: the key keeps 12 significant digits."""
    raw = spec(S={"kind": "SWEEP", "variables": {"p_out": {"values": [60.0000001, 60.0000002]}}})
    assert len(set(keys(raw))) == 2


def test_both_bounds_unknown_give_two_corners_with_their_own_keys():
    """M06: an UNKNOWN corner's key carries its bound position."""
    raw = spec(C={"kind": "CORNERS", "variables": ["p_out"]})
    raw["ranges"]["p_out"] = {"lo": None, "hi": None, "unit": "kW"}
    pts = G.points("ENV", G.normalise(raw))
    assert len({p.key for p in pts}) == 2 and sorted(p.coordinates["p_out"].at for p in pts) == ["hi", "lo"]


def test_an_exclusion_of_either_bound_removes_the_point_of_a_degenerate_range():
    """M07: on a lo = hi range the single value is both bounds."""
    raw = spec(C={"kind": "CORNERS", "variables": ["p_out"], "exclude": [{"p_out": "hi"}]})
    raw["ranges"]["p_out"] = {"lo": 80, "hi": 80, "unit": "kW"}
    assert keys(raw) == []


def test_a_specification_needs_its_generators_key():
    with pytest.raises(PortError) as e:
        G.normalise({"ranges": {}})
    assert e.value.details["field"] == "generation.generators"
    assert G.normalise({"ranges": {}, "generators": []})["generators"] == []
