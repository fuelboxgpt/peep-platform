"""D.11.1 resolution rules without a database (S2-METH; review PR-S2METH-007)."""

import uuid

import pytest

from peep.analysis.plan import AnalysisServiceImpl, MethodInfo, _candidates, in_range
from peep.shared.actors import Actor, ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError


def m(key="dc.min_voltage_2l", ver="1.0.0", status="DRAFT", ot="inv.vsi2l.stage") -> MethodInfo:
    return MethodInfo(key, ver, status, "SCALAR_EQUATION", "L1", ot, "p", "1.0.0", "0" * 64, True, {})


def test_version_ranges():
    assert in_range("1.4.2", "^1.0") and in_range("1.0.0", "^1.0") and not in_range("2.0.0", "^1.0")
    assert in_range("1.2.3", "^1.2.3") and not in_range("1.2.2", "^1.2.3")
    assert in_range("1.0.0", "1.0.0") and not in_range("1.0.1", "1.0.0") and in_range("9.9.9", None)
    with pytest.raises(ValueError):
        in_range("1.0.0", "1.0")


def test_fixed_by_topology_takes_the_highest_version_in_range_for_the_stage_type():
    mode, c = _candidates([m(ver="1.0.0"), m(ver="1.3.0"), m(ver="2.0.0"), m(ver="1.5.0", ot="other")],
                          [{"method": "dc.min_voltage_2l", "version": "^1.0"}], "inv.vsi2l.stage")
    assert mode == "FIXED_BY_TOPOLOGY" and [x.version for x in c] == ["1.3.0"]


def test_retired_methods_are_not_candidates():
    _, c = _candidates([m(ver="1.0.0", status="RETIRED")], [{"method": "dc.min_voltage_2l"}], "inv.vsi2l.stage")
    assert c == []


def test_capability_candidates_match_nothing_yet_and_a_bad_range_matches_nothing():
    mode, c = _candidates([m()], [{"capability": "loss.conduction"}], "inv.vsi2l.stage")
    assert mode == "CANDIDATES" and c == []
    _, c = _candidates([m()], [{"method": "dc.min_voltage_2l", "version": "1.0"}], "inv.vsi2l.stage")
    assert c == []


def test_an_ai_actor_cannot_change_the_plan():
    ai = CallContext(actor=Actor(uuid.uuid4(), ActorKind.AI))
    svc = AnalysisServiceImpl(None, uuid.uuid4())
    for call in (lambda: svc.set_plan(ai, uuid.uuid4(), []), lambda: svc.resolve(ai, uuid.uuid4(), "s", "A")):
        with pytest.raises(PortError) as e:
            call()
        assert e.value.code == "STATUS_NOT_PERMITTED"
