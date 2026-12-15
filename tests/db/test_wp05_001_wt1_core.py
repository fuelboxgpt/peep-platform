"""PH-05 WT-1 through HTTP: RBAC roles (MOD-01), requirement change producer (MOD-03), trace links, suspect marks and
the V-model board (MOD-14), reviews and approvals with I3 independence (MOD-15). Task WT-1 (tasks/PH-05/STAGE_PLAN.md;
ADR-089 §2, §2a, §4, §8). Users, requirements and rationales are FIXTURE values.

Every Mode B refusal is asked through the public route, as the user it is refused for (one API app per user, all in the
stack's tenant).
"""

import uuid
from dataclasses import replace

import psycopg
import pytest
from fastapi.testclient import TestClient

from peep.api.app import create_app
from peep.identity.local import bootstrap

from .api_support import BASE_URL, Stack

pytestmark = pytest.mark.db
MODE_B = "AUTOMOTIVE_ISO26262_ASPICE"
REQ = "REQUIREMENT_REVISION"


class User:
    """One more FIXTURE user of the stack's tenant, signed in on an API app of their own."""

    def __init__(self, stack: Stack, name: str):
        self.identity = replace(stack.identity, user_id=uuid.uuid4(), windows_user=f"PC01\\fixture-{name}")
        with psycopg.connect(stack.dsn) as c:
            bootstrap(c, self.identity)
        self.id = str(self.identity.user_id)
        self.client = TestClient(create_app(replace(stack.settings, identity=self.identity)), base_url=BASE_URL)
        t = self.client.post("/api/v1/session:ticket", json={"install_key": stack.key})
        assert self.client.get(t.json()["login_url"], follow_redirects=False).status_code == 303

    def call(self, method: str, path: str, status: int, **kw):
        r = self.client.request(method, "/api/v1" + path, **kw)
        assert r.status_code == status, f"{method} {path}: {r.status_code} {r.text}"
        return r.json() if r.content else None


@pytest.fixture
def stack(database):
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    s.database = database
    s.id = str(s.identity.user_id)
    return s


def revision(s: Stack, mode_b: bool = False) -> str:
    prj = s.call("POST", "/projects", 201, json={"project_code": f"P-{uuid.uuid4().hex[:6]}", "name": "FIXTURE project"})
    prd = s.call("POST", "/products", 201, json={"project_id": prj["project_id"], "product_code": "BMS", "name": "FIXTURE"})
    body = {"variant_code": "V1", **({"compliance_profile": MODE_B, "asil_level": "ASIL_D"} if mode_b else {})}
    var = s.call("POST", f"/products/{prd['product_id']}/variants", 201, json=body)
    return s.call("POST", f"/variants/{var['variant_id']}/revisions", 201)["revision_id"]


def requirement(s: Stack, rev: str, key: str, statement: str = "FIXTURE statement") -> str:
    """Create a requirement; return its entity id (the requirement body carries none, so it is read from the table)."""
    s.call("POST", f"/revisions/{rev}/requirements", 201, json=req_body(key, statement))
    with psycopg.connect(s.database) as c:
        return str(c.execute("SELECT id FROM req.requirement WHERE design_revision_id = %s AND key = %s",
                             (rev, key)).fetchone()[0])


def req_body(key: str, statement: str) -> dict:
    return {"key": key, "statement": statement, "verification_method": "TEST", "source": "FIXTURE", "relation": "NONE"}


def link_body(src: str, dst: str, link_type: str = "DERIVES_FROM") -> dict:
    return {"link_type": link_type, "source_kind": REQ, "source_id": src, "target_kind": REQ, "target_id": dst}


def suspect_link(s: Stack, rev: str) -> tuple[str, str, dict]:
    """Two requirements, a link a → b, then a change of a: returns (a, b, the suspect link)."""
    a, b = requirement(s, rev, "REQ-PLT-001"), requirement(s, rev, "REQ-PLT-002")
    s.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(a, b))
    s.call("PUT", f"/revisions/{rev}/requirements/REQ-PLT-001", 200, json=req_body("REQ-PLT-001", "FIXTURE changed"))
    (link,) = s.call("GET", f"/revisions/{rev}/trace-links?suspect_only=true", 200)["items"]
    return a, b, link


def roles(s: Stack, user_id: str, *names: str) -> dict:
    return s.call("PUT", f"/memberships/{user_id}/roles", 200, json={"roles": list(names)})


def review_body(subject: str, author: str, rnd: int = 1, verdict: str = "ACCEPT", findings=()) -> dict:
    return {"subject_kind": REQ, "subject_id": subject, "round": rnd, "author_id": author, "verdict": verdict,
            "findings": [{"finding_id": f"FND-{i:03d}", "severity": sev, "statement": "FIXTURE finding"}
                         for i, sev in enumerate(findings, 1)]}


def approval_body(subject: str, review_id: str | None, decision: str = "APPROVED", role: str = "APPROVER") -> dict:
    return {"subject_kind": REQ, "subject_id": subject, "review_id": review_id, "approval_role": role, "decision": decision}


# ------------------------------------------------------------------ MOD-01 RBAC
def test_tc_plt_501_membership_roles_are_listed_and_replaced(stack):
    """REQ-PLT-501: the tenant's members carry the four RBAC roles; a PUT replaces the complete set."""
    assert stack.call("GET", "/memberships", 200) == {"items": [], "next_cursor": None}
    m = roles(stack, stack.id, "REVIEWER", "AUTHOR")
    assert (m["user_id"], m["roles"]) == (stack.id, ["AUTHOR", "REVIEWER"])
    assert roles(stack, stack.id, "APPROVER")["roles"] == ["APPROVER"]
    other = User(stack, "second")
    roles(stack, other.id, "SAFETY_MANAGER")
    listed = stack.call("GET", "/memberships", 200)["items"]
    assert {(x["user_id"], tuple(x["roles"])) for x in listed} == {(stack.id, ("APPROVER",)), (other.id, ("SAFETY_MANAGER",))}
    assert roles(stack, other.id)["roles"] == []


def test_tc_plt_502_role_changes_are_refused_for_unknown_users_and_values(stack):
    """REQ-PLT-501: no membership for a user that does not exist; role names outside the value set are refused."""
    assert stack.call("PUT", f"/memberships/{uuid.uuid4()}/roles", 404, json={"roles": ["AUTHOR"]})["code"] == "RESOURCE_NOT_FOUND"
    for bad in (["ENGINEER"], ["AUTHOR", "AUTHOR"]):
        assert stack.call("PUT", f"/memberships/{stack.id}/roles", 422, json={"roles": bad})["code"] == "REQ_SCHEMA_INVALID"


# ------------------------------------------------------------------ MOD-14 trace links
def test_tc_plt_510_trace_links_are_created_read_from_both_ends_and_deleted(stack):
    """REQ-PLT-510: a trace link is authored between two entities of a revision and read from either end."""
    rev = revision(stack)
    a, b, c = (requirement(stack, rev, f"REQ-PLT-00{i}") for i in (1, 2, 3))
    path = f"/revisions/{rev}/trace-links"
    ab = stack.call("POST", path, 201, json=link_body(a, b))
    bc = stack.call("POST", path, 201, json=link_body(b, c, "SATISFIED_BY"))
    assert (ab["revision_id"], ab["source_id"], ab["target_id"], ab["is_suspect"], ab["suspect_change_id"],
            ab["created_by"]) == (rev, a, b, False, None, stack.id)
    assert len(ab["source_fingerprint"]) == 64

    def ids(query=""):
        return {x["id"] for x in stack.call("GET", path + query, 200)["items"]}
    assert ids() == {ab["id"], bc["id"]}
    assert ids(f"?item_id={b}") == {ab["id"], bc["id"]}              # b is the target of one and the source of the other
    assert ids(f"?item_id={a}") == {ab["id"]} and ids(f"?item_id={c}") == {bc["id"]}
    assert ids("?suspect_only=true") == set()
    page = stack.call("GET", path + "?limit=1", 200)
    assert len(page["items"]) == 1 and page["next_cursor"]

    assert stack.call("POST", path, 409, json=link_body(a, b))["code"] == "RESOURCE_EXISTS"
    assert stack.call("POST", path, 404, json=link_body(a, str(uuid.uuid4())))["code"] == "RESOURCE_NOT_FOUND"
    assert stack.call("POST", path, 404, json={**link_body(a, b), "source_kind": "DESIGN_OBJECT"})["code"] == "RESOURCE_NOT_FOUND"
    assert stack.call("POST", path, 422, json=link_body(a, a))["code"] == "REQ_SCHEMA_INVALID"
    assert stack.call("POST", f"/revisions/{uuid.uuid4()}/trace-links", 404, json=link_body(a, b))["code"] == "REVISION_NOT_FOUND"

    stack.call("DELETE", f"{path}/{ab['id']}", 204)
    assert stack.call("DELETE", f"{path}/{ab['id']}", 404)["code"] == "RESOURCE_NOT_FOUND"
    assert ids() == {bc["id"]}


def test_tc_plt_511_trace_link_writes_keep_the_if_match_edit_check(stack):
    """REQ-PLT-510: a trace-link or tag write is a revision edit: a stale If-Match is refused, a write returns the ETag."""
    rev = revision(stack)
    a, b = requirement(stack, rev, "REQ-PLT-001"), requirement(stack, rev, "REQ-PLT-002")
    etag = stack.client.get(f"/api/v1/revisions/{rev}").headers["etag"]
    r = stack.client.post(f"/api/v1/revisions/{rev}/trace-links", json=link_body(a, b), headers={"If-Match": etag})
    assert r.status_code == 201 and r.headers["etag"] != etag
    for method, path, body in (("POST", "/trace-links", link_body(b, a)),
                               ("DELETE", f"/trace-links/{r.json()['id']}", None),
                               ("PUT", f"/work-products/{a}/tag", {"entity_kind": REQ, "v_stage": "V-REQ"})):
        stale = stack.client.request(method, f"/api/v1/revisions/{rev}{path}", json=body, headers={"If-Match": etag})
        assert stale.status_code == 409 and stale.json()["code"] == "REVISION_CONFLICT", stale.text
    tag = stack.client.put(f"/api/v1/revisions/{rev}/work-products/{a}/tag", json={"entity_kind": REQ, "v_stage": "V-REQ"},
                           headers={"If-Match": r.headers["etag"]})
    assert tag.status_code == 200 and tag.headers["etag"] not in (etag, r.headers["etag"])
    gone = stack.client.delete(f"/api/v1/revisions/{rev}/trace-links/{r.json()['id']}", headers={"If-Match": tag.headers["etag"]})
    assert gone.status_code == 204 and gone.headers["etag"]


def test_tc_plt_512_a_changed_requirement_marks_its_downstream_links_suspect_and_a_confirmation_clears_it(stack):
    """REQ-PLT-511 (Mode A): changing the source marks the link suspect; in GENERAL_PE the changer may confirm it."""
    rev = revision(stack)
    a, b, link = suspect_link(stack, rev)
    assert link["is_suspect"] and link["suspect_change_id"] and (link["source_id"], link["target_id"]) == (a, b)
    path = f"/revisions/{rev}/trace-links/{link['id']}/confirmations"
    wrong = stack.call("POST", path, 409, json={"change_id": str(uuid.uuid4()), "rationale": "FIXTURE"})
    assert wrong["code"] == "TRACE_LINK_NOT_SUSPECT"
    stack.call("POST", f"/revisions/{rev}/trace-links/{uuid.uuid4()}/confirmations", 404,
               json={"change_id": link["suspect_change_id"], "rationale": "FIXTURE"})
    done = stack.call("POST", path, 201, json={"change_id": link["suspect_change_id"], "rationale": "FIXTURE re-checked"})
    assert (done["trace_link_id"], done["change_id"], done["confirmed_by"]) == (link["id"], link["suspect_change_id"], stack.id)
    (after,) = stack.call("GET", f"/revisions/{rev}/trace-links", 200)["items"]
    assert not after["is_suspect"] and after["source_fingerprint"] != link["source_fingerprint"]
    again = stack.call("POST", path, 409, json={"change_id": link["suspect_change_id"], "rationale": "FIXTURE"})
    assert again["code"] == "TRACE_LINK_NOT_SUSPECT"
    # an unchanged PUT of the source, and a change of the target, mark nothing
    stack.call("PUT", f"/revisions/{rev}/requirements/REQ-PLT-001", 200, json=req_body("REQ-PLT-001", "FIXTURE changed"))
    stack.call("PUT", f"/revisions/{rev}/requirements/REQ-PLT-002", 200, json=req_body("REQ-PLT-002", "FIXTURE target changed"))
    assert stack.call("GET", f"/revisions/{rev}/trace-links?suspect_only=true", 200)["items"] == []


def test_tc_plt_513_mode_b_suspect_link_is_confirmed_only_by_an_independent_reviewer(stack):
    """REQ-PLT-512 (Mode B, I3): the changer cannot confirm; the confirmer holds REVIEWER or SAFETY_MANAGER."""
    rev = revision(stack, mode_b=True)
    _, _, link = suspect_link(stack, rev)
    path = f"/revisions/{rev}/trace-links/{link['id']}/confirmations"
    body = {"change_id": link["suspect_change_id"], "rationale": "FIXTURE re-checked"}
    roles(stack, stack.id, "AUTHOR", "REVIEWER")
    assert stack.call("POST", path, 403, json=body)["code"] == "APPROVAL_POLICY_VIOLATION"        # the changer
    other = User(stack, "reviewer")
    assert other.call("POST", path, 403, json=body)["code"] == "APPROVAL_POLICY_VIOLATION"        # no role
    roles(stack, other.id, "SAFETY_MANAGER")
    assert other.call("POST", path, 201, json=body)["confirmed_by"] == other.id
    assert stack.call("GET", f"/revisions/{rev}/trace-links?suspect_only=true", 200)["items"] == []


# ------------------------------------------------------------------ MOD-15 reviews and approvals
def test_tc_plt_520_mode_a_review_and_self_approval_stay_flexible(stack):
    """REQ-PLT-520 (Mode A): no role is needed and the author may review; their own sign-off is SELF_APPROVED."""
    rev = revision(stack)
    a = requirement(stack, rev, "REQ-PLT-001")
    rpath, apath = f"/revisions/{rev}/reviews", f"/revisions/{rev}/approvals"
    bad = stack.call("POST", rpath, 422, json=review_body(a, stack.id, findings=("Major",)))
    assert bad["code"] == "REVIEW_VERDICT_INCONSISTENT"
    assert stack.call("POST", rpath, 409, json=review_body(a, stack.id, rnd=2))["code"] == "REVIEW_ROUND_INVALID"
    assert stack.call("POST", rpath, 404, json=review_body(str(uuid.uuid4()), stack.id))["code"] == "RESOURCE_NOT_FOUND"
    assert stack.call("POST", rpath, 404, json=review_body(a, str(uuid.uuid4())))["code"] == "RESOURCE_NOT_FOUND"
    r1 = stack.call("POST", rpath, 201, json=review_body(a, stack.id, verdict="REWORK_REQUIRED", findings=("Major", "Minor")))
    assert (r1["round"], r1["reviewer_id"], r1["independent"], [f["severity"] for f in r1["findings"]]) == \
        (1, stack.id, False, ["Major", "Minor"])
    r2 = stack.call("POST", rpath, 201, json=review_body(a, stack.id, rnd=2, verdict="ACCEPT_WITH_OBSERVATIONS", findings=("Minor",)))
    assert [x["round"] for x in stack.call("GET", rpath + f"?subject_id={a}", 200)["items"]] == [1, 2]

    for body in (approval_body(a, r1["id"], "SELF_APPROVED"),        # not the latest round
                 approval_body(a, r2["id"]),                         # the author records SELF_APPROVED, not APPROVED
                 approval_body(a, None)):                            # APPROVED needs a review round
        assert stack.call("POST", apath, 403, json=body)["code"] == "APPROVAL_POLICY_VIOLATION"
    assert stack.call("POST", apath, 404, json=approval_body(a, str(uuid.uuid4())))["code"] == "RESOURCE_NOT_FOUND"
    ok = stack.call("POST", apath, 201, json=approval_body(a, r2["id"], "SELF_APPROVED"))
    assert (ok["approver_id"], ok["decision"], ok["review_id"], ok["stale"]) == (stack.id, "SELF_APPROVED", r2["id"], False)
    stack.call("PUT", f"/revisions/{rev}/requirements/REQ-PLT-001", 200, json=req_body("REQ-PLT-001", "FIXTURE changed"))
    assert [x["stale"] for x in stack.call("GET", apath, 200)["items"]] == [True]      # P.2 ST-6


def test_tc_plt_521_mode_b_refuses_a_review_by_the_author_or_without_the_roles(stack):
    """REQ-PLT-521 (Mode B, I3): author != reviewer; the author holds AUTHOR, the reviewer REVIEWER or SAFETY_MANAGER."""
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-PLT-001")
    path = f"/revisions/{rev}/reviews"
    reviewer = User(stack, "reviewer")
    roles(stack, stack.id, "AUTHOR", "REVIEWER")
    assert stack.call("POST", path, 403, json=review_body(a, stack.id))["code"] == "APPROVAL_POLICY_VIOLATION"     # own work
    assert reviewer.call("POST", path, 403, json=review_body(a, stack.id))["code"] == "APPROVAL_POLICY_VIOLATION"  # no role
    roles(stack, reviewer.id, "REVIEWER")
    roles(stack, stack.id, "REVIEWER")
    assert reviewer.call("POST", path, 403, json=review_body(a, stack.id))["code"] == "APPROVAL_POLICY_VIOLATION"  # author role
    roles(stack, stack.id, "AUTHOR")
    ok = reviewer.call("POST", path, 201, json=review_body(a, stack.id))
    assert (ok["author_id"], ok["reviewer_id"], ok["independent"]) == (stack.id, reviewer.id, True)
    assert stack.call("GET", path, 200)["items"][0]["id"] == ok["id"]


def test_tc_plt_522_mode_b_refuses_an_approval_by_the_author_a_self_approval_or_a_missing_role(stack):
    """REQ-PLT-522 (Mode B, I3): author != approver, SELF_APPROVED is refused, the approver holds the role signed with."""
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-PLT-001")
    reviewer, approver = User(stack, "reviewer"), User(stack, "approver")
    roles(stack, stack.id, "AUTHOR", "APPROVER", "SAFETY_MANAGER")
    roles(stack, reviewer.id, "REVIEWER")
    rv = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a, stack.id))
    path = f"/revisions/{rev}/approvals"

    def refused(who, body):
        assert who.call("POST", path, 403, json=body)["code"] == "APPROVAL_POLICY_VIOLATION"
    refused(stack, approval_body(a, rv["id"]))                              # the author, even holding APPROVER
    refused(stack, approval_body(a, rv["id"], role="SAFETY_MANAGER"))       # author != safety approver
    refused(approver, approval_body(a, rv["id"]))                           # no role
    roles(stack, approver.id, "APPROVER")
    refused(approver, approval_body(a, rv["id"], "SELF_APPROVED"))
    refused(approver, approval_body(a, None))                               # an approval rests on a review round
    refused(approver, approval_body(a, rv["id"], role="SAFETY_MANAGER"))    # holds APPROVER only
    assert stack.call("GET", path, 200)["items"] == []
    ok = approver.call("POST", path, 201, json=approval_body(a, rv["id"]))
    assert (ok["approver_id"], ok["decision"], ok["approval_role"], ok["stale"]) == (approver.id, "APPROVED", "APPROVER", False)


# ------------------------------------------------------------------ V-model board and the Mode B RELEASE gate
def test_tc_plt_530_the_board_has_seven_stages_and_mode_a_names_no_release_blocker(stack):
    """REQ-PLT-530: the board always carries the seven V stages; Mode A reports suspect links but no blocker."""
    rev = revision(stack)
    a, b, _ = suspect_link(stack, rev)
    tag = stack.call("PUT", f"/revisions/{rev}/work-products/{a}/tag", 200,
                     json={"entity_kind": REQ, "v_stage": "V-REQ", "process_group": "SYS", "base_practice": "FIXTURE.BP1"})
    assert (tag["entity_id"], tag["v_stage"], tag["process_group"], tag["asil"]) == (a, "V-REQ", "SYS", None)
    stack.call("PUT", f"/revisions/{rev}/work-products/{b}/tag", 200, json={"entity_kind": REQ, "v_stage": "V-ARCH"})
    stack.call("PUT", f"/revisions/{rev}/work-products/{b}/tag", 200, json={"entity_kind": REQ, "v_stage": "V-DESIGN"})
    assert stack.call("PUT", f"/revisions/{rev}/work-products/{uuid.uuid4()}/tag", 404,
                      json={"entity_kind": REQ, "v_stage": "V-REQ"})["code"] == "RESOURCE_NOT_FOUND"
    board = stack.call("GET", f"/revisions/{rev}/vmodel", 200)
    assert [(s["v_stage"], s["verified_by"]) for s in board["stages"]] == [
        ("V-REQ", "V-SYS"), ("V-ARCH", "V-INT"), ("V-DESIGN", "V-UNIT"), ("V-IMPL", None), ("V-UNIT", None),
        ("V-INT", None), ("V-SYS", None)]
    items = {s["v_stage"]: s["items"] for s in board["stages"]}
    assert [(i["label"], i["suspect_links_out"], i["suspect_links_in"], i["review_state"], i["latest_round"])
            for i in items["V-REQ"]] == [("REQ-PLT-001", 1, 0, "NOT_REVIEWED", None)]
    assert [(i["label"], i["suspect_links_in"]) for i in items["V-DESIGN"]] == [("REQ-PLT-002", 1)] and not items["V-ARCH"]
    assert (board["compliance_profile"], board["asil_level"], board["suspect_link_count"], board["release_blockers"]) == \
        ("GENERAL_PE", None, 1, [])
    assert stack.call("GET", f"/revisions/{uuid.uuid4()}/vmodel", 404)["code"] == "REVISION_NOT_FOUND"


def test_tc_plt_531_mode_b_release_is_blocked_until_links_are_confirmed_and_work_products_independently_approved(stack):
    """REQ-PLT-531 (Mode B): a suspect link, a missing accepted review or a missing independent approval blocks the
    RELEASE freeze; a safety work product needs the SAFETY_MANAGER sign-off."""
    rev = revision(stack, mode_b=True)
    a, _, link = suspect_link(stack, rev)
    reviewer, approver = User(stack, "reviewer"), User(stack, "approver")
    roles(stack, stack.id, "AUTHOR")
    roles(stack, reviewer.id, "REVIEWER")
    roles(stack, approver.id, "APPROVER", "SAFETY_MANAGER")
    stack.call("PUT", f"/revisions/{rev}/work-products/{a}/tag", 200,
               json={"entity_kind": REQ, "v_stage": "V-REQ", "asil": "ASIL_D"})

    def board():
        b = stack.call("GET", f"/revisions/{rev}/vmodel", 200)
        return b["release_blockers"], b["stages"][0]["items"][0]["review_state"]
    blockers, state = board()
    assert state == "NOT_REVIEWED" and len(blockers) == 2 and "suspect trace link" in blockers[0]
    assert "REQ-PLT-001" in blockers[1] and "NOT_REVIEWED" in blockers[1]

    # the freeze evaluation reports the same blockers under P1 of a RELEASE freeze
    stack.call("POST", f"/revisions/{rev}:submit", 200)
    p1 = next(p for p in stack.call("GET", f"/revisions/{rev}/release-check", 200)["preconditions"] if p["precondition"] == "P1")
    assert not p1["passed"] and [f for f in p1["findings"] if f.startswith("MODE_B_GATE: ")] == [f"MODE_B_GATE: {b}" for b in blockers]

    reviewer.call("POST", f"/revisions/{rev}/trace-links/{link['id']}/confirmations", 201,
                  json={"change_id": link["suspect_change_id"], "rationale": "FIXTURE re-checked"})   # allowed IN_REVIEW
    rv = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a, stack.id))
    blockers, state = board()
    assert state == "ACCEPTED" and len(blockers) == 1 and "no independent approval" in blockers[0]
    approver.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"]))
    blockers, state = board()
    assert state == "APPROVED" and len(blockers) == 1 and "SAFETY_MANAGER" in blockers[0]
    approver.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"], role="SAFETY_MANAGER"))
    assert board() == ([], "APPROVED")
    p1 = next(p for p in stack.call("GET", f"/revisions/{rev}/release-check", 200)["preconditions"] if p["precondition"] == "P1")
    assert not [f for f in p1["findings"] if f.startswith("MODE_B_GATE")]


def test_tc_plt_532_mode_a_release_check_carries_no_mode_b_gate_finding(stack):
    """REQ-PLT-530 (Mode A unchanged): a GENERAL_PE revision with a suspect link gets no gate finding at RELEASE."""
    rev = revision(stack)
    suspect_link(stack, rev)
    stack.call("POST", f"/revisions/{rev}:submit", 200)
    checks = stack.call("GET", f"/revisions/{rev}/release-check", 200)["preconditions"]
    assert not [f for p in checks for f in p["findings"] if "MODE_B_GATE" in f]


def test_tc_plt_540_unknown_and_foreign_revisions_are_not_found_on_every_wt1_route(stack, database):
    """REQ-PLT-510: a revision of another tenant is as unknown as one that does not exist (row-level security)."""
    rev = revision(stack)
    a = requirement(stack, rev, "REQ-PLT-001")
    other = Stack(database, uuid.uuid4().hex[:6], publish=False)
    for who, r in ((stack, str(uuid.uuid4())), (other, rev)):
        for path in ("trace-links", "vmodel", "reviews", "approvals"):
            assert who.call("GET", f"/revisions/{r}/{path}", 404)["code"] == "REVISION_NOT_FOUND"
        assert who.call("POST", f"/revisions/{r}/reviews", 404, json=review_body(a, stack.id))["code"] == "REVISION_NOT_FOUND"
        assert who.call("POST", f"/revisions/{r}/approvals", 404,
                        json=approval_body(a, None, "SELF_APPROVED"))["code"] == "REVISION_NOT_FOUND"
        assert who.call("POST", f"/revisions/{r}/trace-links/{uuid.uuid4()}/confirmations", 404,
                        json={"change_id": str(uuid.uuid4()), "rationale": "FIXTURE"})["code"] == "REVISION_NOT_FOUND"
    assert other.call("GET", "/memberships", 200)["items"] == []
