"""S2-REL interlock and transition checks through the production evaluator (S1 Rev 0.2 T2-23; S2REL-N-11).

The half-bridge cell comes from the shipped package topo.cells@1.4.0 (SRC WP4A §17.1 with the documented changes in its
label). The inconsistent cell below is this test's own FIXTURE.
"""

import copy
import json
import uuid

import pytest

from peep.analysis.switching import check_cell, check_sequence

from .api_support import FIX, Stack, problem
from .test_s2meth_api import ready13

HB = next(t for t in json.loads((FIX / "topo.cells@1.4.0.json").read_text(encoding="utf-8"))["object_types"]
          if t["key"] == "cell.halfbridge")


def test_t2_23_shoot_through_violates_the_interlock_and_the_other_states_satisfy_it():
    states = {s["state"]: s for s in check_cell(HB)["states"]}
    assert set(states) == {"P", "N", "Z", "SHOOT_THROUGH"}
    assert not states["SHOOT_THROUGH"]["interlocks_satisfied"] and states["SHOOT_THROUGH"]["interlocks"][0]["result"] == "FALSE"
    assert all(states[k]["interlocks_satisfied"] for k in ("P", "N", "Z"))
    assert all(s["consistent"] and s["finding"] is None for s in states.values())


@pytest.mark.parametrize("seq", [["P", "Z", "N"], ["N", "Z", "P"]])
def test_t2_23_through_the_transitional_state_is_legal(seq):
    r = check_sequence(HB, seq)
    assert r["legal"] and r["reasons"] == [] and all(s["legal"] for s in r["steps"])
    assert all(g["interlocks_satisfied"] for s in r["steps"] for g in s["gate_vectors"])


@pytest.mark.parametrize("seq", [["P", "N"], ["N", "P"]])
def test_t2_23_a_direct_jump_between_p_and_n_fails(seq):
    r = check_sequence(HB, seq)
    assert not r["legal"]
    (step,) = r["steps"]
    assert step["reasons"][0].startswith(f"no declared transition {seq[0]} → {seq[1]} (it would switch S_hi, S_lo at once")


def test_a_sequence_through_a_prohibited_state_or_unknown_state_is_illegal():
    r = check_sequence(HB, ["P", "SHOOT_THROUGH", "N"])
    assert not r["legal"] and r["reasons"] == ["state SHOOT_THROUGH is PROHIBITED (SHOOT_THROUGH)"]
    assert check_sequence(HB, ["P", "X"])["reasons"] == ["unknown state 'X'"]
    assert not check_sequence(HB, ["P"])["legal"]


def test_every_declared_transition_of_the_half_bridge_is_legal():
    assert [(t["sequence"], t["legal"]) for t in check_cell(HB)["transitions"]] == [
        (["P", "Z"], True), (["Z", "N"], True), (["N", "Z"], True), (["Z", "P"], True)]


def test_an_inconsistent_cell_definition_is_reported():
    bad = copy.deepcopy(HB)                       # FIXTURE: SHOOT_THROUGH mislabelled VALID; a transition through it
    for s in bad["switching_states"]:
        if s["key"] == "SHOOT_THROUGH":
            s["class"] = "VALID"
    bad["transitions"].append({"from": "P", "to": "SHOOT_THROUGH", "sequence": ["on:S_lo"]})
    states = {s["state"]: s for s in check_cell(bad)["states"]}
    assert states["SHOOT_THROUGH"]["finding"] == "VALID state SHOOT_THROUGH violates the interlocks"
    r = check_sequence(bad, ["P", "SHOOT_THROUGH"])
    assert not r["legal"] and "do not satisfy the interlocks" in r["steps"][0]["reasons"][0]


def test_an_interlock_with_an_unbound_gate_is_unknown_never_satisfied():
    cell = copy.deepcopy(HB)
    for s in cell["switching_states"]:
        s["gates"].pop("S_lo")                    # FIXTURE: gate vector without S_lo
    states = {s["state"]: s for s in check_cell(cell)["states"]}
    assert states["P"]["interlocks"][0]["result"] == "UNKNOWN" and not states["P"]["interlocks_satisfied"]


# ------------------------------------------------------------------ through the API
@pytest.mark.db
def test_the_api_checks_the_revisions_switching_cells(database):
    s = Stack(database, uuid.uuid4().hex[:6])
    _, rev = ready13(s)
    r = s.client.get(f"/api/v1/revisions/{rev}/switching", params=[("sequence", "P,Z,N"), ("sequence", "P,N")])
    assert r.status_code == 200, r.text
    (cell,) = r.json()
    assert cell["type"] == "cell.halfbridge" and cell["package"] == "topo.cells@1.4.0"
    assert len(cell["objects"]) == 3 and all(p.startswith("sys/inverter[1]/") for p in cell["objects"])
    assert [q["legal"] for q in cell["sequences"]] == [True, False]
    assert {x["state"]: x["interlocks_satisfied"] for x in cell["states"]}["SHOOT_THROUGH"] is False
    problem(s.client.get(f"/api/v1/revisions/{uuid.uuid4()}/switching"), 404, "REVISION_NOT_FOUND")
