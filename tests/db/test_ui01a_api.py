"""UI-01a API additions through HTTP against PostgreSQL (tasks/UI-01/TASK_PACKET.md §3–§4; N-111, N-112, N-115, N-116).

FIXTURE data only. The edit check (N-115): every revision write takes ``If-Match: "rev-<n>"`` and answers with the new
``ETag``; a stale value is 409 REVISION_CONFLICT and writes nothing.
"""

import uuid

import pytest

from .api_support import Stack, problem
from .test_api import F_SW, V_LL, draft, element, key, ready_draft, structure

pytestmark = pytest.mark.db


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def rev_of(s: Stack, rev: str) -> dict:
    r = s.client.get(f"/api/v1/revisions/{rev}")
    assert r.status_code == 200, r.text
    body = r.json()
    assert r.headers["etag"] == body["etag"] == f'"rev-{body["version"]}"'
    return body


def im(version: int) -> dict[str, str]:
    return {"If-Match": f'"rev-{version}"'}


# ------------------------------------------------------------------ N-112 / N-116 read one revision
def test_read_revision_state_version_and_fixture_flag(stack):
    s = stack
    var, rev = draft(s)
    r = rev_of(s, rev)
    assert (r["state"], r["version"], r["variant_id"], r["parent_revision_id"]) == ("DRAFT", 1, var, None)
    assert r["packages"] == [] and r["fixture"] is False          # nothing pinned yet: nothing to flag
    assert r["freeze_class"] is None and r["content_hash"] is None and r["lockfile_hash"] is None
    structure(s, rev)
    r = rev_of(s, rev)
    pinned = {p["package_id"] for p in r["packages"]}
    assert {"topo.inverters", "topo.dclinks"} <= pinned            # lockfile section A: what the structure was built from
    # every shipped package is FIXTURE-labelled (PKG-01), so the design built on them is flagged
    assert r["fixture"] is True and all(p["fixture"] and "fixture" in p["label"].lower() for p in r["packages"])


def test_read_unknown_or_other_tenant_revision_is_not_found(database):
    a, b = Stack(database, "A" + uuid.uuid4().hex[:4]), Stack(database, "B" + uuid.uuid4().hex[:4], publish=False)
    var, rev = draft(a)
    problem(b.client.get(f"/api/v1/revisions/{rev}"), 404, "REVISION_NOT_FOUND")
    problem(b.client.get(f"/api/v1/variants/{var}/revisions"), 404, "RESOURCE_NOT_FOUND")
    problem(a.client.get(f"/api/v1/revisions/{uuid.uuid4()}"), 404, "REVISION_NOT_FOUND")
    problem(a.client.get(f"/api/v1/variants/{uuid.uuid4()}/revisions"), 404, "RESOURCE_NOT_FOUND")


# ------------------------------------------------------------------ N-111 list a variant's revisions
def test_list_revisions_newest_first_with_cursor(stack):
    s = stack
    var, rev = ready_draft(s)
    v = rev_of(s, rev)["version"]
    s.call("POST", f"/revisions/{rev}:submit", 200, headers=im(v))
    v += 1
    s.call("POST", f"/revisions/{rev}:freeze", 200, headers={**key(), **im(v)}, json={"freeze_class": "WORKING"})
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    page = s.call("GET", f"/variants/{var}/revisions", 200)
    assert [x["revision_id"] for x in page["items"]] == [child, rev] and page["next_cursor"] is None
    assert [x["state"] for x in page["items"]] == ["DRAFT", "FROZEN"]
    assert page["items"][1]["freeze_class"] == "WORKING" and page["items"][0]["parent_revision_id"] == rev
    first = s.call("GET", f"/variants/{var}/revisions", 200, params={"limit": 1})
    assert [x["revision_id"] for x in first["items"]] == [child] and first["next_cursor"]
    second = s.call("GET", f"/variants/{var}/revisions", 200, params={"limit": 1, "cursor": first["next_cursor"]})
    assert [x["revision_id"] for x in second["items"]] == [rev] and second["next_cursor"] is None
    problem(s.client.get(f"/api/v1/variants/{var}/revisions", params={"cursor": "not-a-cursor"}), 422, "REQ_SCHEMA_INVALID")


# ------------------------------------------------------------------ N-115 edit check
def test_every_content_write_checks_if_match_and_returns_the_new_etag(stack):
    s = stack
    _, rev = draft(s)
    steps = [
        ("POST", f"/revisions/{rev}/system-root", 201, {}, {"root_type_key": "sys.product_root", "package_ref": "sys.roots@1.0.0"}),
        ("POST", f"/revisions/{rev}/stages", 201, key(), {"stage_path": "sys/inverter[1]", "topology": "inv.vsi2l/3w@1.2.0",
                                                          "configuration": {"PHASE": ["A", "B", "C"],
                                                                            "reverse_path_impl": "CO_PACKED_DIODE"}}),
        ("POST", f"/revisions/{rev}/stages", 201, key(), {"stage_path": "sys/dclink[1]", "topology": "dcl/2w@1.0.0",
                                                          "configuration": {}}),
        ("BIND", None, 201, {}, None),
        ("POST", f"/revisions/{rev}/contexts", 201, {}, {"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"}),
        ("POST", f"/revisions/{rev}/envelopes", 201, {}, {"key": "ENV-FIXTURE", "variables": {}, "named_points": {"P1": {}}}),
        ("PUT", f"/revisions/{rev}/parameters", 200, {}, {"values": [V_LL, F_SW]}),
        ("POST", f"/revisions/{rev}/structure:validate", 200, {}, None),
    ]
    for method, path, status, hdr, body in steps:
        if method == "BIND":
            method, path = "POST", f"/revisions/{rev}/port-bindings"
            body = {"port_a": element(s, rev, "sys/dclink[1]:DC_2W")["id"], "port_b": element(s, rev, "sys/inverter[1]:DC_IN")["id"]}
        v = rev_of(s, rev)["version"]
        stale = s.client.request(method, "/api/v1" + path, headers={**hdr, **im(v - 1 if v > 1 else v + 5)}, json=body)
        p = problem(stale, 409, "REVISION_CONFLICT")
        assert "etag" not in stale.headers and p["details"]["current_version"] == v, p
        assert rev_of(s, rev)["version"] == v                    # nothing written by the refused call
        ok = s.client.request(method, "/api/v1" + path, headers={**hdr, **im(v)}, json=body)
        assert ok.status_code == status, f"{path}: {ok.text}"
        assert ok.headers["etag"] == f'"rev-{v + 1}"' and rev_of(s, rev)["version"] == v + 1, path


def test_lifecycle_writes_check_if_match(stack):
    s = stack
    _, rev = ready_draft(s)
    v = rev_of(s, rev)["version"]
    problem(s.client.post(f"/api/v1/revisions/{rev}:submit", headers=im(v - 1)), 409, "REVISION_CONFLICT")
    assert rev_of(s, rev)["state"] == "DRAFT"
    assert s.client.post(f"/api/v1/revisions/{rev}:submit", headers=im(v)).headers["etag"] == f'"rev-{v + 1}"'
    problem(s.client.post(f"/api/v1/revisions/{rev}:return", headers=im(v), json={"comments": "FIXTURE"}), 409,
            "REVISION_CONFLICT")
    r = s.client.post(f"/api/v1/revisions/{rev}:return", headers=im(v + 1), json={"comments": "FIXTURE"})
    assert r.status_code == 200 and r.headers["etag"] == f'"rev-{v + 2}"'
    s.call("POST", f"/revisions/{rev}:submit", 200, headers=im(v + 2))
    problem(s.client.post(f"/api/v1/revisions/{rev}:reject", headers=im(v + 2), json={"reason": "FIXTURE"}), 409,
            "REVISION_CONFLICT")
    k = key()
    problem(s.client.post(f"/api/v1/revisions/{rev}:freeze", headers={**k, **im(v + 2)}, json={"freeze_class": "WORKING"}),
            409, "REVISION_CONFLICT")
    assert rev_of(s, rev)["state"] == "IN_REVIEW"
    fr = s.client.post(f"/api/v1/revisions/{rev}:freeze", headers={**k, **im(v + 3)}, json={"freeze_class": "WORKING"})
    assert fr.status_code == 200 and fr.json()["passed"] and fr.headers["etag"] == f'"rev-{v + 4}"'
    # a replay with the same key returns the stored result whatever If-Match says (N.2 idempotency); no edit, no ETag
    again = s.client.post(f"/api/v1/revisions/{rev}:freeze", headers={**k, **im(v + 3)}, json={"freeze_class": "WORKING"})
    assert again.status_code == 200 and again.json() == fr.json() and "etag" not in again.headers
    assert rev_of(s, rev)["version"] == v + 4


def test_reject_with_current_if_match(stack):
    s = stack
    _, rev = ready_draft(s)
    v = rev_of(s, rev)["version"]
    s.call("POST", f"/revisions/{rev}:submit", 200, headers=im(v))
    r = s.client.post(f"/api/v1/revisions/{rev}:reject", headers=im(v + 1), json={"reason": "FIXTURE"})
    assert r.status_code == 200 and r.json()["state"] == "REJECTED" and r.headers["etag"] == f'"rev-{v + 2}"'


def test_two_tabs_second_write_is_a_conflict(stack):
    s = stack
    _, rev = draft(s)
    seen = rev_of(s, rev)["version"]                              # both tabs read the same version
    s.call("POST", f"/revisions/{rev}/system-root", 201, headers=im(seen),
           json={"root_type_key": "sys.product_root", "package_ref": "sys.roots@1.0.0"})
    problem(s.client.post(f"/api/v1/revisions/{rev}/contexts", headers=im(seen),
                          json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"}), 409, "REVISION_CONFLICT")


def test_one_request_raises_the_version_once(stack):
    s = stack
    _, rev = draft(s)
    structure(s, rev)
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    v = rev_of(s, rev)["version"]
    r = s.client.put(f"/api/v1/revisions/{rev}/parameters", headers=im(v), json={"values": [V_LL, F_SW]})   # two writes
    assert r.status_code == 200 and r.headers["etag"] == f'"rev-{v + 1}"'


def test_stage_replay_returns_the_stored_result_without_a_version_check(stack):
    s = stack
    _, rev = draft(s)
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root", "package_ref": "sys.roots@1.0.0"})
    v, k = rev_of(s, rev)["version"], key()
    body = {"stage_path": "sys/dclink[1]", "topology": "dcl/2w@1.0.0", "configuration": {}}
    first = s.client.post(f"/api/v1/revisions/{rev}/stages", headers={**k, **im(v)}, json=body)
    assert first.status_code == 201 and first.headers["etag"] == f'"rev-{v + 1}"'
    replay = s.client.post(f"/api/v1/revisions/{rev}/stages", headers={**k, **im(v)}, json=body)
    assert replay.status_code == 201 and replay.json() == first.json() and "etag" not in replay.headers
    assert rev_of(s, rev)["version"] == v + 1


def test_if_match_absent_or_star_skips_the_check_and_bad_values_are_rejected(stack):
    s = stack
    _, rev = draft(s)
    body = {"root_type_key": "sys.product_root", "package_ref": "sys.roots@1.0.0"}
    for bad in ('rev-1', '"rev-0"', '"rev-x"', 'W/"rev-1"', '"rev-1", "rev-2"'):
        p = problem(s.client.post(f"/api/v1/revisions/{rev}/system-root", headers={"If-Match": bad}, json=body), 422,
                    "REQ_SCHEMA_INVALID")
        assert p["details"]["field"] == "If-Match"
    assert rev_of(s, rev)["version"] == 1
    r = s.client.post(f"/api/v1/revisions/{rev}/system-root", headers={"If-Match": "*"}, json=body)
    assert r.status_code == 201 and r.headers["etag"] == '"rev-2"'
    r = s.client.post(f"/api/v1/revisions/{rev}/contexts", json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    assert r.status_code == 201 and r.headers["etag"] == '"rev-3"'


def test_state_errors_come_before_the_version_check(stack):
    s = stack
    _, rev = ready_draft(s)
    v = rev_of(s, rev)["version"]
    s.call("POST", f"/revisions/{rev}:submit", 200, headers=im(v))
    # a stale tab writing to a revision that left DRAFT learns why, not only that its copy is old
    problem(s.client.post(f"/api/v1/revisions/{rev}/system-root", headers=im(v),
                          json={"root_type_key": "sys.product_root", "package_ref": "sys.roots@1.0.0"}), 409,
            "REVISION_NOT_EDITABLE")


def test_sign_in_lands_on_the_web_ui(stack):
    r = stack.login()
    assert r.headers["location"] == "/"


def test_refused_freeze_checks_but_does_not_raise_the_version(stack):
    # owner answer 2026-12-08 (tasks/UI-01/DECISIONS.md): a refused freeze changes nothing, so other tabs stay current
    s = stack
    _, rev = draft(s)
    structure(s, rev, bind=False)                         # no binding, no structure check: P3 fails
    v = rev_of(s, rev)["version"]
    s.call("POST", f"/revisions/{rev}:submit", 200, headers=im(v))
    v += 1
    problem(s.client.post(f"/api/v1/revisions/{rev}:freeze", headers={**key(), **im(v - 1)},
                          json={"freeze_class": "WORKING"}), 409, "REVISION_CONFLICT")       # still compared
    refused = s.client.post(f"/api/v1/revisions/{rev}:freeze", headers={**key(), **im(v)}, json={"freeze_class": "WORKING"})
    problem(refused, 409, "FREEZE_POLICY_UNMET")
    assert "etag" not in refused.headers and rev_of(s, rev)["version"] == v
    r = s.client.post(f"/api/v1/revisions/{rev}:return", headers=im(v), json={"comments": "FIXTURE: fix P3"})
    assert r.status_code == 200 and r.headers["etag"] == f'"rev-{v + 1}"'     # the same tab carries on without a reload


def test_failed_write_with_current_if_match_leaves_the_version(stack):
    s = stack
    _, rev = draft(s)
    v = rev_of(s, rev)["version"]
    problem(s.client.post(f"/api/v1/revisions/{rev}/system-root", headers=im(v),
                          json={"root_type_key": "sys.no_such_root", "package_ref": "sys.roots@1.0.0"}), 404, "PATH_NOT_FOUND")
    assert rev_of(s, rev)["version"] == v                 # the whole transaction rolled back, the version with it
