"""UI-02 rework (tasks/UI-02/REVIEW_claude_UI02_r1.md) through HTTP against PostgreSQL.

1. ``POST`` / ``GET /revisions/{id}/not-connected`` (S2ST-N-04 option a, PROPOSED): S1 Rev 0.2 §7.2 I-8
   ``declare_not_connected``; AIB §6.2 (a required terminal in no net and not declared NOT_CONNECTED makes the
   assessment INCOMPLETE; tasks/S2/DECISIONS.md D-2: "Declaring them 'not connected' makes it FEASIBLE").
2. PR-UI02-012: ``POST /revisions/{id}/envelopes`` refuses a bad or repeated name and an envelope without points with
   a plain refusal instead of INTERNAL_ERROR.

FIXTURE data only: the reference design, its values and the reason texts are test data.
"""

import uuid

import pytest

from .api_support import Stack, problem
from .test_s2meth_api import ready13
from .test_s2rel_api import freeze
from .test_s2runb_api import THERMAL, run, setup

pytestmark = pytest.mark.db
REASON = "FIXTURE: no thermal network modelled in S2"
CV02 = [f"STRUCTURAL FINDING: CV-02 {t}: required terminal is in no net and not declared NOT_CONNECTED" for t in THERMAL]


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def declare(s, rev, terminal, reason=REASON, **headers):
    return s.client.post(f"/api/v1/revisions/{rev}/not-connected", json={"terminal_path": terminal, "reason": reason},
                         headers=headers)


def etag(s, rev):
    return s.call("GET", f"/revisions/{rev}", 200)["etag"]


# ================================================================== S2ST-N-04 (a): the declaration over HTTP
def test_the_reference_design_reaches_feasible_through_http_only(stack):
    """The chain of tasks/S2/DECISIONS.md D-2 without the internal service: INCOMPLETE with six CV-02 reasons, then six
    declarations over HTTP, then FEASIBLE; the freeze then records PASS."""
    s = stack
    _, rev = setup(s, thermal_nc=False)
    first = run(s, rev)
    assert (first["assessment"], first["assessment_reasons"]) == ("INCOMPLETE", CV02)
    assert s.call("GET", f"/revisions/{rev}/not-connected", 200) == []
    for i, t in enumerate(THERMAL):
        r = declare(s, rev, t, **{"If-Match": etag(s, rev)})
        assert r.status_code == 201, r.text
        body = r.json()
        assert (body["terminal_path"], body["reason"], body["revision_id"]) == (t, REASON, rev)
        assert body["declared_by"] == str(s.identity.user_id) and uuid.UUID(body["id"])
        assert r.headers["etag"] == etag(s, rev)                    # the edit raised the version (N-115)
        # one fewer reason after each declaration: the declaration, not something else, clears the finding
        again = run(s, rev)
        assert again["assessment_reasons"] == CV02[i + 1:]
        assert again["assessment"] == ("INCOMPLETE" if i < len(THERMAL) - 1 else "FEASIBLE")
    listed = s.call("GET", f"/revisions/{rev}/not-connected", 200)
    assert [(d["terminal_path"], d["reason"]) for d in listed] == [(t, REASON) for t in sorted(THERMAL)]
    assert {d["declared_by"] for d in listed} == {str(s.identity.user_id)}
    # the stored structure findings follow the declarations: no CV-02 is left for the freeze check P6
    s.call("POST", f"/revisions/{rev}:submit", 200)
    fz = freeze(s, rev)
    assert fz["assessment"] == "PASS" and not any("CV-02" in f for p in fz["preconditions"] for f in p["findings"])


def test_a_stale_if_match_is_a_conflict_and_declares_nothing(stack):
    s = stack
    _, rev = ready13(s)
    old = etag(s, rev)
    assert declare(s, rev, THERMAL[0], **{"If-Match": old}).status_code == 201
    body = problem(declare(s, rev, THERMAL[1], **{"If-Match": old}), 409, "REVISION_CONFLICT")
    assert body["retryable"] == "after_reload"
    assert [d["terminal_path"] for d in s.call("GET", f"/revisions/{rev}/not-connected", 200)] == [THERMAL[0]]
    problem(declare(s, rev, THERMAL[1], **{"If-Match": "not-an-etag"}), 422, "REQ_SCHEMA_INVALID")
    # no If-Match: no check, as for the other content edits (N-115)
    assert declare(s, rev, THERMAL[1]).status_code == 201


@pytest.mark.parametrize("terminal, status, code", [
    ("sys/inverter[1]/leg[A]/S_hi.NO_SUCH", 404, "TERMINAL_NOT_FOUND"),      # no such terminal on the object
    ("sys/nowhere[1]/S_hi.TH_CASE", 404, "TERMINAL_NOT_FOUND"),              # no such object
    ("sys/inverter[1]:AC_OUT", 404, "TERMINAL_NOT_FOUND"),                   # a port, not a terminal
    ("sys/inverter[1]/leg[A]/S_hi.TH_CASE[1]", 404, "TERMINAL_NOT_FOUND"),   # an index the terminal does not have
    ("not a path", 422, "PATH_SYNTAX"),
])
def test_a_terminal_that_does_not_exist_is_refused(stack, terminal, status, code):
    s = stack
    _, rev = ready13(s)
    before = etag(s, rev)
    body = problem(declare(s, rev, terminal), status, code)
    if code == "TERMINAL_NOT_FOUND":
        assert body["user_message"] == f"Terminal {terminal} does not exist"
    assert etag(s, rev) == before and s.call("GET", f"/revisions/{rev}/not-connected", 200) == []


def test_a_repeated_declaration_is_refused_not_an_internal_error(stack):
    s = stack
    _, rev = ready13(s)
    assert declare(s, rev, THERMAL[0]).status_code == 201
    before = etag(s, rev)
    body = problem(declare(s, rev, THERMAL[0], "FIXTURE: another reason"), 409, "RESOURCE_EXISTS")
    assert THERMAL[0] in body["detail"] and body["user_message"] == "A NOT_CONNECTED declaration with this code already exists"
    assert etag(s, rev) == before
    (only,) = s.call("GET", f"/revisions/{rev}/not-connected", 200)
    assert only["reason"] == REASON                                   # the first reason stays


@pytest.mark.parametrize("body", [
    {"terminal_path": THERMAL[0]},                                    # no reason: never defaulted
    {"terminal_path": THERMAL[0], "reason": ""},
    {"terminal_path": THERMAL[0], "reason": "   "},
    {"reason": REASON},
    {"terminal_path": "", "reason": REASON},
    {"terminal_path": THERMAL[0], "reason": REASON, "extra": 1},
])
def test_a_declaration_needs_a_terminal_and_a_reason(stack, body):
    s = stack
    _, rev = ready13(s)
    problem(s.client.post(f"/api/v1/revisions/{rev}/not-connected", json=body), 422, "REQ_SCHEMA_INVALID")
    assert s.call("GET", f"/revisions/{rev}/not-connected", 200) == []


def test_a_design_in_review_or_frozen_takes_no_declaration(stack):
    s = stack
    _, rev = setup(s, thermal_nc=False)
    assert declare(s, rev, THERMAL[0]).status_code == 201
    s.call("POST", f"/revisions/{rev}:submit", 200)
    problem(declare(s, rev, THERMAL[1]), 409, "REVISION_NOT_EDITABLE")
    freeze(s, rev)
    problem(declare(s, rev, THERMAL[1]), 409, "REVISION_FROZEN")
    # still readable, and unchanged
    assert [d["terminal_path"] for d in s.call("GET", f"/revisions/{rev}/not-connected", 200)] == [THERMAL[0]]


def test_declarations_are_tenant_scoped(database):
    a, b = Stack(database, "A" + uuid.uuid4().hex[:4]), Stack(database, "B" + uuid.uuid4().hex[:4], publish=False)
    _, rev = ready13(a)
    assert declare(a, rev, THERMAL[0]).status_code == 201
    problem(declare(b, rev, THERMAL[1]), 404, "REVISION_NOT_FOUND")
    problem(b.client.get(f"/api/v1/revisions/{rev}/not-connected"), 404, "REVISION_NOT_FOUND")
    problem(a.client.get(f"/api/v1/revisions/{uuid.uuid4()}/not-connected"), 404, "REVISION_NOT_FOUND")
    assert [d["terminal_path"] for d in a.call("GET", f"/revisions/{rev}/not-connected", 200)] == [THERMAL[0]]


def test_declaring_needs_a_session(stack):
    s = stack
    _, rev = ready13(s)
    s.client.cookies.clear()
    assert declare(s, rev, THERMAL[0]).status_code == 401
    assert s.client.get(f"/api/v1/revisions/{rev}/not-connected").status_code == 401


# ================================================================== PR-UI02-012: envelope names
def envelope(s, rev, key, points):
    return s.client.post(f"/api/v1/revisions/{rev}/envelopes", json={"key": key, "variables": {}, "named_points": points})


def contexts(s, rev):
    return sorted(c["key"] for c in s.call("GET", f"/revisions/{rev}/contexts", 200, params={"limit": 200})["items"])


@pytest.mark.parametrize("key, points, status, code", [
    ("env lower", {"OP1": {}}, 422, "CONTEXT_UNDEFINED"),             # was 500 (database check constraint)
    ("ENV/SUB", {"OP1": {}}, 422, "CONTEXT_UNDEFINED"),
    ("ENV-OK", {"op1": {}}, 422, "CONTEXT_UNDEFINED"),                # was 201; POST …/contexts refuses such a key
    ("ENV-OK", {"OP 1": {}}, 422, "CONTEXT_UNDEFINED"),               # was 201
    ("ENV-OK", {"OP1": {}, "A/B": {}}, 422, "CONTEXT_UNDEFINED"),
    ("ENV-OK", {}, 422, "REQ_SCHEMA_INVALID"),                        # was 201 with no context
])
def test_a_badly_named_or_empty_envelope_is_refused_plainly(stack, key, points, status, code):
    s = stack
    _, rev = ready13(s)
    before = etag(s, rev), contexts(s, rev)
    problem(envelope(s, rev, key, points), status, code)
    assert (etag(s, rev), contexts(s, rev)) == before                 # nothing was written


def test_a_repeated_envelope_name_is_a_conflict_not_an_internal_error(stack):
    s = stack
    _, rev = ready13(s)
    assert envelope(s, rev, "ENV-RUN", {"OP1": {}, "OP2": {}}).status_code == 201
    before = etag(s, rev), contexts(s, rev)
    body = problem(envelope(s, rev, "ENV-RUN", {"OP3": {}}), 409, "RESOURCE_EXISTS")     # was 500 (unique constraint)
    assert "ENV-RUN" in body["detail"] and body["user_message"] == "A operating envelope with this code already exists"
    assert (etag(s, rev), contexts(s, rev)) == before
    assert before[1] == ["DESIGN_WIDE", "ENV-RUN/OP1", "ENV-RUN/OP2"]
    # a point's short name is unique in the design (it is the legacy key): a second envelope reusing it was 500 too
    body = problem(envelope(s, rev, "ENV-2", {"OP2": {}, "OP9": {}}), 409, "RESOURCE_EXISTS")
    assert body["details"]["names"] == ["OP2"] and (etag(s, rev), contexts(s, rev)) == before
    # PR-UI02-017: the point key of a context made without an envelope also clashes
    assert s.client.post(f"/api/v1/revisions/{rev}/contexts",
                         json={"context_type": "OPERATING_POINT", "key": "ENV-3/OPX", "variables": {}}).status_code == 201
    problem(envelope(s, rev, "ENV-3", {"OPX": {}}), 409, "RESOURCE_EXISTS")
    assert envelope(s, rev, "ENV-2", {"OP9": {}}).status_code == 201
    assert contexts(s, rev) == ["DESIGN_WIDE", "ENV-2/OP9", "ENV-3/OPX", "ENV-RUN/OP1", "ENV-RUN/OP2"]


def test_a_repeated_context_key_is_a_conflict_not_an_internal_error(stack):
    """Sweep of PR-UI02-012: ``POST /revisions/{id}/contexts`` with a key the design already has was a database error."""
    s = stack
    _, rev = ready13(s)                                               # has the DESIGN_WIDE context
    point = {"context_type": "OPERATING_POINT", "key": "ENV-A/OP1", "variables": {}}
    assert s.client.post(f"/api/v1/revisions/{rev}/contexts", json=point).status_code == 201
    before = etag(s, rev), contexts(s, rev)
    for body in (point, {"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE", "variables": {}}):
        got = problem(s.client.post(f"/api/v1/revisions/{rev}/contexts", json=body), 409, "RESOURCE_EXISTS")
        assert body["key"] in got["detail"] and got["user_message"] == "A context with this code already exists"
    assert (etag(s, rev), contexts(s, rev)) == before == (before[0], ["DESIGN_WIDE", "ENV-A/OP1"])


# ================================================================== review round 2 (REVIEW_claude_UI02_r2.md)
def test_a_terminal_in_a_net_cannot_be_declared_not_connected(stack):
    """PR-UI02-016: F_topology T-3 "exactly one net or a NOT_CONNECTED declaration". Before, 201 and a dead end."""
    s = stack
    _, rev = setup(s, thermal_nc=False)
    before = etag(s, rev)
    body = problem(declare(s, rev, "sys/dclink[1].N"), 409, "BINDING_EXISTS")
    assert "is a member of a net" in body["detail"] and body["element_path"] == "sys/dclink[1].N"
    assert etag(s, rev) == before and s.call("GET", f"/revisions/{rev}/not-connected", 200) == []
    out = run(s, rev)                                                 # the verdict has no new CV-02 reason
    assert out["assessment_reasons"] == CV02


def test_the_reason_is_stored_trimmed_and_has_a_length_limit(stack):
    """PR-UI02-021 (B4, c): the route stores the trimmed reason; more than 2000 characters is refused (UI02-N-21)."""
    s = stack
    _, rev = ready13(s)
    r = declare(s, rev, THERMAL[0], f"  {REASON}  ")
    assert r.status_code == 201 and r.json()["reason"] == REASON
    (only,) = s.call("GET", f"/revisions/{rev}/not-connected", 200)
    assert only["reason"] == REASON
    problem(declare(s, rev, THERMAL[1], "x" * 2001), 422, "REQ_SCHEMA_INVALID")
    assert declare(s, rev, THERMAL[1], "x" * 2000).status_code == 201


def test_an_envelope_point_that_clashes_with_an_existing_context_is_a_conflict(stack):
    """PR-UI02-017: a context ENV-Z/OP1 made through POST …/contexts (no short name stored) made the envelope a 500."""
    s = stack
    _, rev = ready13(s)
    point = {"context_type": "OPERATING_POINT", "key": "ENV-Z/OP1", "variables": {}}
    assert s.client.post(f"/api/v1/revisions/{rev}/contexts", json=point).status_code == 201
    before = etag(s, rev), contexts(s, rev)
    body = problem(envelope(s, rev, "ENV-Z", {"OP1": {}, "OP2": {}}), 409, "RESOURCE_EXISTS")
    assert body["details"]["names"] == ["ENV-Z/OP1"]
    assert (etag(s, rev), contexts(s, rev)) == before
