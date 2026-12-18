"""PH-05 WP-05-001-CORE (was WT-1) through HTTP: RBAC roles and their administration (MOD-01), the requirement change
producer (MOD-03), trace links, suspect marks and the V-model board with the Mode B RELEASE gate (MOD-14), reviews and
approvals with I3 independence on derived authors (MOD-15), the revision profile pin and SEooC assumptions of use.
Task WP-05-001-CORE (tasks/PH-05/STAGE_PLAN.md; ADR-089 §2, §2a, §4, §8; ADR-092; OWNER-ANSWERS-R1 A-01 … A-06,
A-17 … A-19, A-21 … A-24). Users, requirements, rationales and decision references are FIXTURE values.

Every Mode B refusal is asked through the public route, as the user it is refused for (one API app per user, all in the
stack's tenant). The stack's local user is the tenant's first ADMINISTRATOR (install grant) and a PERSON; ``deputy`` is a
second ADMINISTRATOR, so the stack's own roles can be changed by someone other than the stack (A-03).
"""

import os
import uuid
from dataclasses import replace

import psycopg
import pytest
from fastapi.testclient import TestClient

from peep.api.app import create_app
from peep.identity import rbac
from peep.identity.local import bootstrap
from peep.shared.actors import Actor, ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError

from .api_support import BASE_URL, Stack

pytestmark = pytest.mark.db
MODE_B = "AUTOMOTIVE_ISO26262_ASPICE"
REQ = "REQUIREMENT_REVISION"
AOU = "ASSUMPTION_OF_USE"


class User:
    """One more FIXTURE user of the stack's tenant (recorded as a PERSON), signed in on an API app of their own."""

    def __init__(self, stack: Stack, name: str, kind: str | None = "PERSON"):
        self.identity = replace(stack.identity, user_id=uuid.uuid4(), windows_user=f"PC01\\fixture-{name}")
        with psycopg.connect(stack.dsn) as c:
            bootstrap(c, self.identity)
            if kind:
                rbac.record_account_kind(c, stack.tenant, self.identity.user_id, kind)
        self.id = str(self.identity.user_id)
        self.client = TestClient(create_app(replace(stack.settings, identity=self.identity)), base_url=BASE_URL)
        t = self.client.post("/api/v1/session:ticket", json={"install_key": stack.key})
        assert self.client.get(t.json()["login_url"], follow_redirects=False).status_code == 303

    def call(self, method: str, path: str, status: int, **kw):
        r = self.client.request(method, "/api/v1" + path, **kw)
        assert r.status_code == status, f"{method} {path}: {r.status_code} {r.text}"
        return r.json() if r.content else None


@pytest.fixture
def bare(database):
    """A fresh install: one local user, no role holder yet."""
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    s.database = database
    s.id = str(s.identity.user_id)
    return s


@pytest.fixture
def stack(bare):
    """The install after the install command: the local user is a PERSON and the first ADMINISTRATOR; a second person,
    ``deputy``, holds ADMINISTRATOR too (two people: Mode B is allowed)."""
    with psycopg.connect(bare.dsn) as c:
        rbac.record_account_kind(c, bare.tenant, bare.identity.user_id, "PERSON")
        rbac.install_administrator(c, bare.tenant, bare.identity.user_id)
    bare.deputy = User(bare, "deputy")
    bare.call("PUT", f"/memberships/{bare.deputy.id}/roles", 200, json={"roles": ["ADMINISTRATOR"]})
    return bare


def roles(s: Stack, user_id: str, *names: str) -> dict:
    """Set a member's roles as an administrator who is not that member (the stack keeps ADMINISTRATOR)."""
    if user_id == s.id:
        return s.deputy.call("PUT", f"/memberships/{user_id}/roles", 200, json={"roles": ["ADMINISTRATOR", *names]})
    return s.call("PUT", f"/memberships/{user_id}/roles", 200, json={"roles": list(names)})


def revision(s: Stack, mode_b: bool = False, level: str = "ASIL_D") -> str:
    prj = s.call("POST", "/projects", 201, json={"project_code": f"P-{uuid.uuid4().hex[:6]}", "name": "FIXTURE project"})
    prd = s.call("POST", "/products", 201, json={"project_id": prj["project_id"], "product_code": "BMS", "name": "FIXTURE"})
    body = {"variant_code": "V1", **({"compliance_profile": MODE_B, "asil_level": level} if mode_b else {})}
    var = s.call("POST", f"/products/{prd['product_id']}/variants", 201, json=body)
    s.variant = var["variant_id"]
    return s.call("POST", f"/variants/{var['variant_id']}/revisions", 201)["revision_id"]


def req_body(key: str, statement: str) -> dict:
    return {"key": key, "statement": statement, "verification_method": "TEST", "source": "FIXTURE", "relation": "NONE"}


def requirement(who, rev: str, key: str, statement: str = "FIXTURE statement") -> str:
    """Create a requirement; its entity id comes from RequirementOut.id (A-06)."""
    return who.call("POST", f"/revisions/{rev}/requirements", 201, json=req_body(key, statement))["id"]


def change(who, rev: str, key: str, statement: str = "FIXTURE changed"):
    return who.call("PUT", f"/revisions/{rev}/requirements/{key}", 200, json=req_body(key, statement))


def link_body(src: str, dst: str, link_type: str = "DERIVES_FROM", src_kind: str = REQ, dst_kind: str = REQ) -> dict:
    return {"link_type": link_type, "source_kind": src_kind, "source_id": src, "target_kind": dst_kind, "target_id": dst}


def suspect_link(s, rev: str, changer=None) -> tuple[str, str, dict]:
    """Two requirements, a link a → b, then a change of a (by ``changer``, default the stack): (a, b, the suspect link)."""
    a, b = requirement(s, rev, "REQ-PLT-001"), requirement(s, rev, "REQ-PLT-002")
    s.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(a, b))
    change(changer or s, rev, "REQ-PLT-001")
    (link,) = s.call("GET", f"/revisions/{rev}/trace-links?suspect_only=true", 200)["items"]
    return a, b, link


def review_body(subject: str, rnd: int = 1, verdict: str = "ACCEPT", findings=(), kind: str = REQ) -> dict:
    return {"subject_kind": kind, "subject_id": subject, "round": rnd, "verdict": verdict,
            "findings": [{"finding_id": f"FND-{i:03d}", "severity": sev, "statement": "FIXTURE finding"}
                         for i, sev in enumerate(findings, 1)]}


def approval_body(subject: str, review_id: str | None, decision: str = "APPROVED", role: str = "APPROVER") -> dict:
    return {"subject_kind": REQ, "subject_id": subject, "review_id": review_id, "approval_role": role, "decision": decision}


def tag(s, rev: str, item: str, stage: str = "V-REQ", asil: str | None = "ASIL_D", kind: str = REQ) -> dict:
    return s.call("PUT", f"/revisions/{rev}/work-products/{item}/tag", 200,
                  json={"entity_kind": kind, "v_stage": stage, **({"asil": asil} if asil else {})})


def codes(blockers: list[str]) -> list[str]:
    return [b.split(":", 1)[0] for b in blockers]


def board(s, rev: str) -> dict:
    return s.call("GET", f"/revisions/{rev}/vmodel", 200)


def as_superuser(database: str, sql: str, args=()) -> None:
    """Simulate rows stored before migration 0029 (FIXTURE): the triggers are bypassed for this statement only."""
    with psycopg.connect(database) as c:
        c.execute("SET session_replication_role = replica")
        c.execute(sql, args)


def frozen_fixture(database: str, rev: str) -> None:
    """Mark a revision FROZEN (WORKING) around the triggers (FIXTURE hashes): the copy and pin rules are tested without
    building a freezable structure."""
    as_superuser(database, "UPDATE wp2.design_revision SET state = 'FROZEN', freeze_class = 'WORKING', frozen_at = now(), "
                 "lockfile_hash = coalesce(lockfile_hash, repeat('f', 64)), content_hash = repeat('e', 64) WHERE id = %s",
                 (rev,))


# ------------------------------------------------------------------ MOD-01 RBAC (A-03, A-19)
def test_tc_plt_501_membership_roles_are_listed_and_replaced(stack):
    """REQ-PLT-501: the tenant's members carry the five RBAC roles; a PUT replaces the complete set."""
    listed = {x["user_id"]: x["roles"] for x in stack.call("GET", "/memberships", 200)["items"]}
    assert listed == {stack.id: ["ADMINISTRATOR"], stack.deputy.id: ["ADMINISTRATOR"]}
    other = User(stack, "second")
    m = roles(stack, other.id, "REVIEWER", "AUTHOR")
    assert (m["user_id"], m["roles"]) == (other.id, ["AUTHOR", "REVIEWER"])
    assert roles(stack, other.id, "SAFETY_MANAGER", "APPROVER")["roles"] == ["SAFETY_MANAGER", "APPROVER"]
    assert roles(stack, stack.id, "AUTHOR")["roles"] == ["AUTHOR", "ADMINISTRATOR"]
    assert roles(stack, other.id)["roles"] == []


def test_tc_plt_502_role_changes_are_refused_for_unknown_users_and_values(stack):
    """REQ-PLT-501: no membership for a user that does not exist; role names outside the value set are refused."""
    assert stack.call("PUT", f"/memberships/{uuid.uuid4()}/roles", 404, json={"roles": ["AUTHOR"]})["code"] == "RESOURCE_NOT_FOUND"
    for bad in (["ENGINEER"], ["AUTHOR", "AUTHOR"]):
        assert stack.call("PUT", f"/memberships/{stack.deputy.id}/roles", 422, json={"roles": bad})["code"] == "REQ_SCHEMA_INVALID"


def test_tc_plt_503_only_an_approver_or_administrator_changes_roles_and_never_their_own(bare):
    """REQ-PLT-503 (A-03, A-19; review FND-004): a LOCAL_SINGLE_USER account without APPROVER or ADMINISTRATOR is refused;
    the install grant makes the first ADMINISTRATOR once; nobody changes their own roles; the last holder stays."""
    other = User(bare, "other")
    refused = bare.call("PUT", f"/memberships/{other.id}/roles", 403, json={"roles": ["REVIEWER"]})
    assert refused["code"] == "ROLE_CHANGE_REFUSED"                          # no role holder yet: nobody administers
    with psycopg.connect(bare.dsn) as c:
        assert rbac.install_administrator(c, bare.tenant, bare.identity.user_id).roles == ("ADMINISTRATOR",)
        with pytest.raises(PortError) as e:                                   # only while there is no holder
            rbac.install_administrator(c, bare.tenant, other.identity.user_id)
        assert e.value.code == "ROLE_CHANGE_REFUSED"
    own = bare.call("PUT", f"/memberships/{bare.id}/roles", 403, json={"roles": ["AUTHOR"]})
    assert (own["code"], own["details"]) == ("ROLE_CHANGE_REFUSED", {"rule": "a member never changes their own roles (A-03)"})
    bare.call("PUT", f"/memberships/{other.id}/roles", 200, json={"roles": ["AUTHOR", "REVIEWER"]})
    assert other.call("PUT", f"/memberships/{bare.id}/roles", 403, json={"roles": []})["code"] == "ROLE_CHANGE_REFUSED"
    bare.call("PUT", f"/memberships/{other.id}/roles", 200, json={"roles": ["APPROVER"]})
    # an APPROVER may change other members' roles, but not remove the last APPROVER or ADMINISTRATOR
    assert other.call("PUT", f"/memberships/{bare.id}/roles", 200, json={"roles": ["AUTHOR"]})["roles"] == ["AUTHOR"]
    last = bare.call("PUT", f"/memberships/{other.id}/roles", 403, json={"roles": []})     # bare no longer administers
    assert last["code"] == "ROLE_CHANGE_REFUSED"
    third = User(bare, "third")
    other.call("PUT", f"/memberships/{third.id}/roles", 200, json={"roles": ["REVIEWER"]})
    with psycopg.connect(bare.dsn) as c:                                      # leaving no holder is refused by the service
        with pytest.raises(PortError) as e:
            rbac.RbacServiceImpl(c, bare.tenant).set_roles(
                CallContext(actor=Actor(third.identity.user_id, ActorKind.USER)),
                replace(_principal(bare), user_id=third.identity.user_id), other.identity.user_id, [])
        assert e.value.code == "ROLE_CHANGE_REFUSED"


def _principal(s):
    from peep.identity.local import Principal
    return Principal(s.identity.user_id, s.tenant, s.identity.organisation_id, s.identity.windows_user)


def test_tc_plt_504_an_ai_actor_never_changes_roles_and_the_database_needs_the_record(stack, database):
    """REQ-PLT-503 (review FND-011 M15; ADR-092 §2.3): the service refuses an AI actor; a membership change written
    without its platform.role_change record, or one by a non-holder, is refused by the database."""
    other = User(stack, "other")
    with psycopg.connect(stack.dsn) as c:
        with pytest.raises(PortError) as e:
            rbac.RbacServiceImpl(c, stack.tenant).set_roles(CallContext(actor=Actor(uuid.uuid4(), ActorKind.AI)),
                                                            _principal(stack), other.identity.user_id, ["AUTHOR"])
        assert e.value.code == "ROLE_CHANGE_REFUSED"
        from peep.db.session import unit_of_work
        with pytest.raises(PortError) as e, unit_of_work(c, "peep_identity", stack.tenant) as u:
            u.execute("INSERT INTO platform.membership (tenant_id, user_id, roles) VALUES (%s,%s,%s)",
                      (stack.tenant, other.identity.user_id, ["APPROVER"]))
        assert e.value.code == "ROLE_CHANGE_REFUSED"
        with pytest.raises(PortError) as e, unit_of_work(c, "peep_identity", stack.tenant) as u:
            u.execute("INSERT INTO platform.role_change (tenant_id, id, user_id, changed_by, basis, old_roles, new_roles, "
                      "txid) VALUES (%s,%s,%s,%s,'MEMBER','{}',%s,0)",
                      (stack.tenant, uuid.uuid4(), stack.identity.user_id, other.identity.user_id, ["APPROVER"]))
        assert e.value.code == "ROLE_CHANGE_REFUSED"                          # other holds no administering role


def test_tc_plt_505_mode_b_needs_two_people(bare):
    """REQ-PLT-505 (A-19, A-22): Mode B is refused while the tenant has fewer than two members recorded as people;
    service and AI accounts, and accounts whose kind is not recorded, do not count."""
    prj = bare.call("POST", "/projects", 201, json={"project_code": "P-2P", "name": "FIXTURE"})
    prd = bare.call("POST", "/products", 201, json={"project_id": prj["project_id"], "product_code": "BMS", "name": "FIXTURE"})
    body = {"variant_code": "B1", "compliance_profile": MODE_B, "asil_level": "ASIL_D"}
    path = f"/products/{prd['product_id']}/variants"
    assert bare.call("POST", path, 409, json=body)["code"] == "MODE_B_NEEDS_TWO_MEMBERS"
    var = bare.call("POST", path, 201, json={"variant_code": "A1"})["variant_id"]
    with psycopg.connect(bare.dsn) as c:
        rbac.install_administrator(c, bare.tenant, bare.identity.user_id)    # a member whose kind is not recorded
    service, unknown = User(bare, "service", "SERVICE"), User(bare, "unknown", None)
    for u in (service, unknown):
        bare.call("PUT", f"/memberships/{u.id}/roles", 200, json={"roles": []})
    refused = bare.call("PUT", f"/variants/{var}/compliance-profile", 409, json={"compliance_profile": MODE_B, "asil_level": "QM"})
    assert refused["code"] == "MODE_B_NEEDS_TWO_MEMBERS"
    with psycopg.connect(bare.dsn) as c:
        rbac.record_account_kind(c, bare.tenant, bare.identity.user_id, "PERSON")
        with pytest.raises(PortError) as e:                                   # recorded once
            rbac.record_account_kind(c, bare.tenant, bare.identity.user_id, "SERVICE")
        assert e.value.code == "RECORD_IMMUTABLE"
    assert bare.call("POST", path, 409, json=body)["code"] == "MODE_B_NEEDS_TWO_MEMBERS"     # one person
    person = User(bare, "person")
    bare.call("PUT", f"/memberships/{person.id}/roles", 200, json={"roles": []})
    assert bare.call("POST", path, 201, json=body)["compliance_profile"] == MODE_B
    assert bare.call("PUT", f"/variants/{var}/compliance-profile", 200,
                     json={"compliance_profile": MODE_B, "asil_level": "QM"})["asil_level"] == "QM"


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
    tg = stack.client.put(f"/api/v1/revisions/{rev}/work-products/{a}/tag", json={"entity_kind": REQ, "v_stage": "V-REQ"},
                          headers={"If-Match": r.headers["etag"]})
    assert tg.status_code == 200 and tg.headers["etag"] not in (etag, r.headers["etag"])
    gone = stack.client.delete(f"/api/v1/revisions/{rev}/trace-links/{r.json()['id']}", headers={"If-Match": tg.headers["etag"]})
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
    change(stack, rev, "REQ-PLT-001")
    change(stack, rev, "REQ-PLT-002", "FIXTURE target changed")
    assert stack.call("GET", f"/revisions/{rev}/trace-links?suspect_only=true", 200)["items"] == []


def test_tc_plt_513_mode_b_suspect_link_is_confirmed_only_by_an_independent_reviewer(stack):
    """REQ-PLT-512 (Mode B, I3): the changer cannot confirm; the confirmer holds REVIEWER or SAFETY_MANAGER."""
    roles(stack, stack.id, "AUTHOR", "REVIEWER")
    rev = revision(stack, mode_b=True)
    _, _, link = suspect_link(stack, rev)
    path = f"/revisions/{rev}/trace-links/{link['id']}/confirmations"
    body = {"change_id": link["suspect_change_id"], "rationale": "FIXTURE re-checked"}
    assert stack.call("POST", path, 403, json=body)["code"] == "APPROVAL_POLICY_VIOLATION"        # the changer
    other = User(stack, "reviewer")
    assert other.call("POST", path, 403, json=body)["code"] == "APPROVAL_POLICY_VIOLATION"        # no role
    roles(stack, other.id, "SAFETY_MANAGER")
    assert other.call("POST", path, 201, json=body)["confirmed_by"] == other.id
    assert stack.call("GET", f"/revisions/{rev}/trace-links?suspect_only=true", 200)["items"] == []


def test_tc_plt_514_mode_b_suspect_link_is_not_cleared_by_deleting_and_creating_it_again(stack):
    """REQ-PLT-512 (review FND-002, probe P1): the changer may neither delete the suspect link nor an end of it; an
    independent REVIEWER re-traces it and the re-trace is recorded in the append-only audit trail."""
    roles(stack, stack.id, "AUTHOR", "REVIEWER")                 # the changer holds REVIEWER: still refused
    rev = revision(stack, mode_b=True)
    _, _, link = suspect_link(stack, rev)
    path = f"/revisions/{rev}/trace-links/{link['id']}"
    assert stack.call("DELETE", path, 403)["code"] == "APPROVAL_POLICY_VIOLATION"
    assert stack.call("DELETE", f"/revisions/{rev}/requirements/REQ-PLT-002", 403)["code"] == "APPROVAL_POLICY_VIOLATION"
    reviewer = User(stack, "reviewer")
    assert reviewer.call("DELETE", path, 403)["code"] == "APPROVAL_POLICY_VIOLATION"              # no role
    roles(stack, reviewer.id, "REVIEWER")
    assert reviewer.call("DELETE", path, 403)["details"] == {"required_roles": ["AUTHOR"]}       # A-30: a delete
    roles(stack, reviewer.id, "AUTHOR", "REVIEWER")
    reviewer.call("DELETE", path, 204)
    assert "SUSPECT_LINK" not in codes(board(stack, rev)["release_blockers"])
    with psycopg.connect(stack.database) as c:
        assert c.execute("SELECT actor_id::text FROM platform.audit_event WHERE action = 'RETRACE_SUSPECT_LINK' "
                         "AND object_id = %s", (link["id"],)).fetchall() == [(reviewer.id,)]
        assert c.execute("SELECT retraced_by::text, change_id::text FROM wp2.trace_link_retrace WHERE trace_link_id = %s",
                         (link["id"],)).fetchall() == [(reviewer.id, link["suspect_change_id"])]          # A-27
    # Mode A keeps the S2 behaviour: anyone may delete
    rev_a = revision(stack)
    _, _, la = suspect_link(stack, rev_a)
    stack.call("DELETE", f"/revisions/{rev_a}/trace-links/{la['id']}", 204)


# ------------------------------------------------------------------ A-24: Mode B content writes need AUTHOR
def test_tc_plt_515_mode_b_content_writes_need_the_author_role(stack):
    """REQ-PLT-515 (A-24): in Mode B a requirement is created or changed only by a holder of AUTHOR (service and
    database); Mode A needs no role."""
    rev = revision(stack, mode_b=True)
    refused = stack.call("POST", f"/revisions/{rev}/requirements", 403, json=req_body("REQ-PLT-001", "FIXTURE"))
    assert (refused["code"], refused["details"]) == ("APPROVAL_POLICY_VIOLATION", {"required_roles": ["AUTHOR"]})
    roles(stack, stack.id, "AUTHOR")
    requirement(stack, rev, "REQ-PLT-001")
    writer = User(stack, "writer")
    assert writer.call("PUT", f"/revisions/{rev}/requirements/REQ-PLT-001", 403,
                       json=req_body("REQ-PLT-001", "FIXTURE changed"))["code"] == "APPROVAL_POLICY_VIOLATION"
    with psycopg.connect(stack.dsn) as c:                    # the database refuses the CHANGED author row too
        from peep.db.session import unit_of_work
        with unit_of_work(c, "peep_wp2", stack.tenant) as u:
            rid = u.execute("SELECT id FROM req.requirement WHERE design_revision_id = %s", (rev,)).fetchone()[0]
        with pytest.raises(PortError) as e, unit_of_work(c, "peep_wp2", stack.tenant) as u:
            u.execute("INSERT INTO wp2.trace_item_change (tenant_id, id, design_revision_id, item_kind, item_id, "
                      "new_fingerprint, changed_by) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                      (stack.tenant, uuid.uuid4(), rev, REQ, rid, "1" * 64, writer.identity.user_id))
        assert e.value.code == "APPROVAL_POLICY_VIOLATION"
    requirement(writer, revision(stack), "REQ-PLT-001")                       # Mode A: no role needed


# ------------------------------------------------------------------ MOD-15 reviews and approvals (A-02, A-18)
def test_tc_plt_520_mode_a_review_and_self_approval_stay_flexible(stack):
    """REQ-PLT-520 (Mode A): no role is needed and an author may review (not independent); their sign-off is
    SELF_APPROVED."""
    rev = revision(stack)
    a = requirement(stack, rev, "REQ-PLT-001")
    rpath, apath = f"/revisions/{rev}/reviews", f"/revisions/{rev}/approvals"
    bad = stack.call("POST", rpath, 422, json=review_body(a, findings=("Major",)))
    assert bad["code"] == "REVIEW_VERDICT_INCONSISTENT"
    assert stack.call("POST", rpath, 409, json=review_body(a, rnd=2))["code"] == "REVIEW_ROUND_INVALID"
    assert stack.call("POST", rpath, 404, json=review_body(str(uuid.uuid4())))["code"] == "RESOURCE_NOT_FOUND"
    r1 = stack.call("POST", rpath, 201, json=review_body(a, verdict="REWORK_REQUIRED", findings=("Major", "Minor")))
    assert (r1["round"], r1["reviewer_id"], r1["author_ids"], r1["author_basis"], r1["independent"],
            [f["severity"] for f in r1["findings"]]) == (1, stack.id, [stack.id], "DERIVED", False, ["Major", "Minor"])
    r2 = stack.call("POST", rpath, 201, json=review_body(a, rnd=2, verdict="ACCEPT_WITH_OBSERVATIONS", findings=("Minor",)))
    assert [x["round"] for x in stack.call("GET", rpath + f"?subject_id={a}", 200)["items"]] == [1, 2]

    for body in (approval_body(a, r1["id"], "SELF_APPROVED"),        # not the latest round
                 approval_body(a, r2["id"]),                         # the author records SELF_APPROVED, not APPROVED
                 approval_body(a, None)):                            # APPROVED needs a review round
        assert stack.call("POST", apath, 403, json=body)["code"] == "APPROVAL_POLICY_VIOLATION"
    assert stack.call("POST", apath, 404, json=approval_body(a, str(uuid.uuid4())))["code"] == "RESOURCE_NOT_FOUND"
    ok = stack.call("POST", apath, 201, json=approval_body(a, r2["id"], "SELF_APPROVED"))
    assert (ok["approver_id"], ok["decision"], ok["review_id"], ok["stale"]) == (stack.id, "SELF_APPROVED", r2["id"], False)
    change(stack, rev, "REQ-PLT-001")
    assert [x["stale"] for x in stack.call("GET", apath, 200)["items"]] == [True]      # P.2 ST-6


def test_tc_plt_521_mode_b_review_authors_are_derived_and_the_reviewer_is_not_among_them(stack, database):
    """REQ-PLT-521 (A-02; review FND-003, probe P4): a body naming an author is refused; the creator and every changer
    are authors; a reviewer among them, or without the role, is refused; a subject without a recorded author cannot be
    reviewed."""
    rev = revision(stack, mode_b=True)
    roles(stack, stack.id, "AUTHOR", "REVIEWER")
    a = requirement(stack, rev, "REQ-PLT-001")
    path = f"/revisions/{rev}/reviews"
    assert stack.call("POST", path, 422, json={**review_body(a), "author_id": stack.id})["code"] == "REQ_SCHEMA_INVALID"
    assert stack.call("POST", path, 403, json=review_body(a))["code"] == "REVIEW_INDEPENDENCE_VIOLATION"     # creator
    editor, reviewer = User(stack, "editor"), User(stack, "reviewer")
    roles(stack, editor.id, "AUTHOR", "REVIEWER")
    change(editor, rev, "REQ-PLT-001")
    assert editor.call("POST", path, 403, json=review_body(a))["code"] == "REVIEW_INDEPENDENCE_VIOLATION"    # changer
    assert reviewer.call("POST", path, 403, json=review_body(a))["code"] == "APPROVAL_POLICY_VIOLATION"      # no role
    roles(stack, reviewer.id, "REVIEWER")
    ok = reviewer.call("POST", path, 201, json=review_body(a))
    assert (sorted(ok["author_ids"]), ok["author_basis"], ok["reviewer_id"], ok["independent"]) == \
        (sorted([stack.id, editor.id]), "DERIVED", reviewer.id, True)
    assert stack.call("GET", path, 200)["items"][0]["id"] == ok["id"]
    # a subject whose creation was not recorded (written around the producer, FIXTURE): REVIEW_AUTHOR_UNKNOWN
    nid = uuid.uuid4()
    with psycopg.connect(database) as c:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,%s,true,'CONTENT',%s)", (stack.tenant, nid, REQ, rev))
        c.execute("INSERT INTO req.requirement (tenant_id, id, design_revision_id, key, statement, relation, "
                  "verification_method, source) VALUES (%s,%s,%s,'REQ-PLT-009','FIXTURE','NONE','TEST','FIXTURE')",
                  (stack.tenant, nid, rev))
    assert reviewer.call("POST", path, 409, json=review_body(str(nid)))["code"] == "REVIEW_AUTHOR_UNKNOWN"


def test_tc_plt_522_mode_b_refuses_an_approval_by_an_author_a_self_approval_or_a_missing_role(stack):
    """REQ-PLT-522 (Mode B, I3): an approver among the derived authors is refused (also signing as SAFETY_MANAGER),
    SELF_APPROVED is refused, the approver holds the role signed with."""
    roles(stack, stack.id, "AUTHOR", "APPROVER", "SAFETY_MANAGER")
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-PLT-001")
    reviewer, approver, editor = User(stack, "reviewer"), User(stack, "approver"), User(stack, "editor")
    roles(stack, reviewer.id, "REVIEWER")
    roles(stack, editor.id, "AUTHOR", "APPROVER")
    change(editor, rev, "REQ-PLT-001")
    rv = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    path = f"/revisions/{rev}/approvals"

    def refused(who, body, code="APPROVAL_POLICY_VIOLATION"):
        assert who.call("POST", path, 403, json=body)["code"] == code
    refused(stack, approval_body(a, rv["id"]), "REVIEW_INDEPENDENCE_VIOLATION")                         # the creator
    refused(stack, approval_body(a, rv["id"], role="SAFETY_MANAGER"), "REVIEW_INDEPENDENCE_VIOLATION")  # author != safety
    refused(editor, approval_body(a, rv["id"]), "REVIEW_INDEPENDENCE_VIOLATION")                        # a changer
    refused(approver, approval_body(a, rv["id"]))                                                       # no role
    roles(stack, approver.id, "APPROVER")
    refused(approver, approval_body(a, rv["id"], "SELF_APPROVED"))
    refused(approver, approval_body(a, None))                               # an approval rests on a review round
    refused(approver, approval_body(a, rv["id"], role="SAFETY_MANAGER"))    # holds APPROVER only
    assert stack.call("GET", path, 200)["items"] == []
    ok = approver.call("POST", path, 201, json=approval_body(a, rv["id"]))
    assert (ok["approver_id"], ok["decision"], ok["approval_role"], ok["stale"]) == (approver.id, "APPROVED", "APPROVER", False)


def test_tc_plt_523_a_round_with_a_declared_author_is_never_independent(stack, database):
    """REQ-PLT-523 (A-18): a review round stored before migration 0029 (FIXTURE row with author_id, no author_ids) is
    DECLARED, not independent, and does not satisfy the gate even with an APPROVER's sign-off."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True, level="QM")
    a = requirement(stack, rev, "REQ-PLT-001")
    tag(stack, rev, a, asil="QM")
    reviewer, approver = User(stack, "reviewer"), User(stack, "approver")
    roles(stack, reviewer.id, "REVIEWER")
    roles(stack, approver.id, "APPROVER")
    with psycopg.connect(stack.dsn) as c:
        from peep.db.session import unit_of_work
        with unit_of_work(c, "peep_wp2", stack.tenant) as u:
            from peep.revision import trace
            fp = trace.fingerprint(u, uuid.UUID(rev), REQ, uuid.UUID(a))
    rid = uuid.uuid4()
    as_superuser(database, "INSERT INTO wp2.review (tenant_id, id, design_revision_id, subject_kind, subject_id, "
                 "subject_fingerprint, round, author_id, reviewer_id, verdict) VALUES (%s,%s,%s,%s,%s,%s,1,%s,%s,'ACCEPT')",
                 (stack.tenant, rid, rev, REQ, a, fp, uuid.UUID(stack.id), uuid.UUID(reviewer.id)))
    (rv,) = stack.call("GET", f"/revisions/{rev}/reviews", 200)["items"]
    assert (rv["author_basis"], rv["author_ids"], rv["independent"]) == ("DECLARED", [stack.id], False)
    approver.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, str(rid)))
    assert codes(board(stack, rev)["release_blockers"]) == ["NO_INDEPENDENT_APPROVAL"]
    assert "declared author" in board(stack, rev)["release_blockers"][0]


# ------------------------------------------------------------------ V-model board and the Mode B RELEASE gate (A-04)
def test_tc_plt_530_the_board_has_seven_stages_and_mode_a_names_no_release_blocker(stack):
    """REQ-PLT-530: the board always carries the seven V stages; Mode A reports suspect links, no blocker, no gap."""
    rev = revision(stack)
    a, b, _ = suspect_link(stack, rev)
    tg = stack.call("PUT", f"/revisions/{rev}/work-products/{a}/tag", 200,
                    json={"entity_kind": REQ, "v_stage": "V-REQ", "process_group": "SYS", "base_practice": "FIXTURE.BP1"})
    assert (tg["entity_id"], tg["v_stage"], tg["process_group"], tg["asil"], tg["asil_basis"]) == (a, "V-REQ", "SYS", None, None)
    tag(stack, rev, b, "V-ARCH", None)
    assert tag(stack, rev, b, "V-DESIGN", "QM")["asil_basis"] == "ASSIGNED"
    assert stack.call("PUT", f"/revisions/{rev}/work-products/{uuid.uuid4()}/tag", 404,
                      json={"entity_kind": REQ, "v_stage": "V-REQ"})["code"] == "RESOURCE_NOT_FOUND"
    bd = board(stack, rev)
    assert [(s["v_stage"], s["verified_by"]) for s in bd["stages"]] == [
        ("V-REQ", "V-SYS"), ("V-ARCH", "V-INT"), ("V-DESIGN", "V-UNIT"), ("V-IMPL", None), ("V-UNIT", None),
        ("V-INT", None), ("V-SYS", None)]
    items = {s["v_stage"]: s["items"] for s in bd["stages"]}
    assert [(i["label"], i["suspect_links_out"], i["suspect_links_in"], i["review_state"], i["latest_round"])
            for i in items["V-REQ"]] == [("REQ-PLT-001", 1, 0, "NOT_REVIEWED", None)]
    assert [(i["label"], i["suspect_links_in"]) for i in items["V-DESIGN"]] == [("REQ-PLT-002", 1)] and not items["V-ARCH"]
    assert (bd["compliance_profile"], bd["asil_level"], bd["suspect_link_count"], bd["release_blockers"], bd["trace_gaps"]) == \
        ("GENERAL_PE", None, 1, [], [])
    assert stack.call("GET", f"/revisions/{uuid.uuid4()}/vmodel", 404)["code"] == "REVISION_NOT_FOUND"


def test_tc_plt_531_mode_b_gate_covers_every_requirement_and_reports_every_code(stack):
    """REQ-PLT-531 (A-04; review FND-005, FND-006, FND-011 M09, M16): every requirement is covered, tagged or not; a
    missing ASIL blocks; a suspect link, a missing, rejected, stale review or a missing independent / safety sign-off
    blocks; a RELEASE freeze through the route is refused with the same findings under P1."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    a, b, link = suspect_link(stack, rev)
    reviewer, approver, safety = User(stack, "reviewer"), User(stack, "approver"), User(stack, "safety")
    roles(stack, reviewer.id, "REVIEWER")
    roles(stack, approver.id, "APPROVER")
    roles(stack, safety.id, "SAFETY_MANAGER")
    tag(stack, rev, a, asil=None)
    assert codes(board(stack, rev)["release_blockers"]) == [
        "SUSPECT_LINK", "UNTAGGED", "NOT_REVIEWED", "ASIL_MISSING", "NOT_REVIEWED"]       # b first: no stage yet
    tag(stack, rev, a)
    tag(stack, rev, b, "V-ARCH", "QM")
    rv = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(b, verdict="REWORK_REQUIRED",
                                                                                   findings=("Major",)))
    assert codes(board(stack, rev)["release_blockers"]) == ["SUSPECT_LINK", "NOT_REVIEWED", "REVIEW_NOT_ACCEPTED"]

    # the freeze route reports the same blockers under P1 of a RELEASE freeze and refuses it
    stack.call("POST", f"/revisions/{rev}:submit", 200)
    p1 = next(p for p in stack.call("GET", f"/revisions/{rev}/release-check", 200)["preconditions"] if p["precondition"] == "P1")
    gate = [f for f in p1["findings"] if f.startswith("MODE_B_GATE: ")]
    assert not p1["passed"] and gate == [f"MODE_B_GATE: {x}" for x in board(stack, rev)["release_blockers"]]
    refused = approver.client.post(f"/api/v1/revisions/{rev}:freeze", json={"freeze_class": "RELEASE"},
                                   headers={"Idempotency-Key": f"fixture-{uuid.uuid4().hex}"})
    assert refused.status_code == 409 and "P1" in refused.json()["details"]["failed"], refused.text
    assert "MODE_B_GATE: SUSPECT_LINK" in refused.json()["detail"]

    reviewer.call("POST", f"/revisions/{rev}/trace-links/{link['id']}/confirmations", 201,
                  json={"change_id": link["suspect_change_id"], "rationale": "FIXTURE re-checked"})   # allowed IN_REVIEW
    ra = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    rb = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(b, rnd=2))
    assert rv["round"] == 1
    assert codes(board(stack, rev)["release_blockers"]) == ["NO_INDEPENDENT_APPROVAL", "NO_SAFETY_APPROVAL",
                                                             "NO_INDEPENDENT_APPROVAL"]
    approver.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, ra["id"]))
    approver.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(b, rb["id"]))
    assert codes(board(stack, rev)["release_blockers"]) == ["NO_SAFETY_APPROVAL"]            # QM needs no safety sign-off
    safety.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, ra["id"], role="SAFETY_MANAGER"))
    bd = board(stack, rev)
    assert bd["release_blockers"] == [] and bd["stages"][0]["items"][0]["review_state"] == "APPROVED"
    p1 = next(p for p in stack.call("GET", f"/revisions/{rev}/release-check", 200)["preconditions"] if p["precondition"] == "P1")
    assert not [f for f in p1["findings"] if f.startswith("MODE_B_GATE")]


def test_tc_plt_532_mode_a_release_check_carries_no_mode_b_gate_finding(stack):
    """REQ-PLT-530 (Mode A unchanged): a GENERAL_PE revision with a suspect link gets no gate finding at RELEASE."""
    rev = revision(stack)
    suspect_link(stack, rev)
    stack.call("POST", f"/revisions/{rev}:submit", 200)
    checks = stack.call("GET", f"/revisions/{rev}/release-check", 200)["preconditions"]
    assert not [f for p in checks for f in p["findings"] if "MODE_B_GATE" in f]


def test_tc_plt_533_a_changed_approved_item_is_stale_and_a_withdrawn_safety_sign_off_blocks(stack):
    """REQ-PLT-531 (review FND-008 probe P9, FND-011 M09, probe P7): after approval a change makes the review STALE;
    the newest record per approval role counts — a SAFETY_MANAGER's REJECTED is not undone by an APPROVER's APPROVED."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-PLT-001")
    tag(stack, rev, a)
    reviewer, safety = User(stack, "reviewer"), User(stack, "safety")
    roles(stack, reviewer.id, "REVIEWER")
    roles(stack, safety.id, "SAFETY_MANAGER", "APPROVER")
    rv = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    path = f"/revisions/{rev}/approvals"
    safety.call("POST", path, 201, json=approval_body(a, rv["id"], role="SAFETY_MANAGER"))
    safety.call("POST", path, 201, json=approval_body(a, rv["id"]))
    assert board(stack, rev)["release_blockers"] == []
    safety.call("POST", path, 201, json=approval_body(a, rv["id"], "REJECTED", role="SAFETY_MANAGER"))
    safety.call("POST", path, 201, json=approval_body(a, rv["id"]))
    bd = board(stack, rev)
    assert codes(bd["release_blockers"]) == ["NO_SAFETY_APPROVAL", "APPROVAL_REJECTED"]
    assert bd["stages"][0]["items"][0]["review_state"] == "REJECTED"
    safety.call("POST", path, 201, json=approval_body(a, rv["id"], role="SAFETY_MANAGER"))
    assert board(stack, rev)["release_blockers"] == []
    change(stack, rev, "REQ-PLT-001")
    bd = board(stack, rev)
    assert codes(bd["release_blockers"]) == ["REVIEW_STALE"] and bd["stages"][0]["items"][0]["review_state"] == "STALE"


def test_tc_plt_534_untracked_kinds_are_reported_and_trace_gaps_are_listed_per_gate(stack):
    """REQ-PLT-534 (review FND-007; A-04 trace gaps, N-06): a link from, or a work product of, a kind without change
    producer is CHANGE_TRACKING_MISSING; tagged requirements report SOURCE, DESIGN and TEST_CASE gaps, a test case
    without evidence EVIDENCE."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    a, b, c = (requirement(stack, rev, f"REQ-PLT-00{i}") for i in (1, 2, 3))
    for x in (a, b, c):
        tag(stack, rev, x, asil="QM")
    stack.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(a, b, "DERIVES_FROM"))
    stack.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(a, b, "ALLOCATED_TO"))
    stack.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(a, c, "VERIFIED_BY"))
    gaps = {(g["label"], g["missing"]) for g in board(stack, rev)["trace_gaps"]}
    assert gaps == {("REQ-PLT-002", "SOURCE"), ("REQ-PLT-002", "DESIGN"), ("REQ-PLT-002", "TEST_CASE"),
                    ("REQ-PLT-003", "SOURCE"), ("REQ-PLT-003", "DESIGN"), ("REQ-PLT-003", "TEST_CASE")}
    assert all(g["v_stage"] == "V-REQ" and g["entity_kind"] == REQ for g in board(stack, rev)["trace_gaps"])
    # an entity of a kind without change producer (a freeze evaluation's registry kind is not CONTENT; use the
    # revision's own design root through the registry, FIXTURE): no tracked kind, so the gate says so
    from peep.revision import trace
    assert trace.TRACKED_KINDS == {REQ, AOU}
    from peep.revision.vmodel import Tag, _blockers, _gaps, _Gate
    g = _Gate("AUTOMOTIVE_ISO26262_ASPICE", "QM", True, [], {}, [], {},
              [trace.TraceLink(uuid.uuid4(), uuid.UUID(rev), "SATISFIED_BY", "DESIGN_OBJECT", uuid.uuid4(), REQ,
                               uuid.UUID(a), "0" * 64, False, None, uuid.UUID(stack.id), None)])
    assert codes(_blockers(g)) == ["CHANGE_TRACKING_MISSING"]
    # a tagged test case (a work product of another kind, FIXTURE) that verifies a requirement but has no evidence link
    tc = uuid.uuid4()
    verified = trace.TraceLink(uuid.uuid4(), uuid.UUID(rev), "VERIFIED_BY", REQ, uuid.UUID(a), "TEST_CASE", tc, "0" * 64,
                               False, None, uuid.UUID(stack.id), None)
    g = replace(g, links=[verified], tags=[Tag(tc, "TEST_CASE", "V-SYS", None, None, None)])
    assert [(x.entity_id, x.missing) for x in _gaps(g)] == [(tc, "EVIDENCE")]
    g = replace(g, links=[verified, replace(verified, link_type="EVIDENCED_BY", source_kind="TEST_CASE", source_id=tc,
                                            target_kind="EVIDENCE", target_id=uuid.uuid4())])
    assert _gaps(g) == []


# ------------------------------------------------------------------ profile pin (A-01, A-17, A-21, A-23)
def test_tc_plt_540_unknown_and_foreign_revisions_are_not_found_on_every_wt1_route(stack, database):
    """REQ-PLT-510: a revision of another tenant is as unknown as one that does not exist (row-level security)."""
    rev = revision(stack)
    a = requirement(stack, rev, "REQ-PLT-001")
    other = Stack(database, uuid.uuid4().hex[:6], publish=False)
    for who, r in ((stack, str(uuid.uuid4())), (other, rev)):
        for path in ("trace-links", "vmodel", "reviews", "approvals", "assumptions-of-use"):
            assert who.call("GET", f"/revisions/{r}/{path}", 404)["code"] == "REVISION_NOT_FOUND"
        assert who.call("POST", f"/revisions/{r}/reviews", 404, json=review_body(a))["code"] == "REVISION_NOT_FOUND"
        assert who.call("POST", f"/revisions/{r}/approvals", 404,
                        json=approval_body(a, None, "SELF_APPROVED"))["code"] == "REVISION_NOT_FOUND"
        assert who.call("POST", f"/revisions/{r}/trace-links/{uuid.uuid4()}/confirmations", 404,
                        json={"change_id": str(uuid.uuid4()), "rationale": "FIXTURE"})["code"] == "REVISION_NOT_FOUND"
        assert who.call("PUT", f"/revisions/{r}/compliance-profile", 404,
                        json={"compliance_profile": "GENERAL_PE", "rationale": "FIXTURE"})["code"] == "REVISION_NOT_FOUND"
    assert other.call("GET", "/memberships", 200)["items"] == []


def test_tc_plt_541_the_profile_is_pinned_at_draft_creation_and_in_the_lockfile(stack):
    """REQ-PLT-541 (A-01; review FND-001 a, probe P8): a later change of the variant's profile does not change an
    existing revision; submit writes a peep-lockfile/0.3 header with the pin."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    suspect_link(stack, rev)
    stack.call("PUT", f"/variants/{stack.variant}/compliance-profile", 200,
               json={"compliance_profile": "GENERAL_PE", "decision_ref": "DR-999"})
    bd = board(stack, rev)
    assert (bd["compliance_profile"], bd["asil_level"]) == (MODE_B, "ASIL_D") and "SUSPECT_LINK" in codes(bd["release_blockers"])
    stack.call("POST", f"/revisions/{rev}:submit", 200)
    newer = stack.call("POST", f"/variants/{stack.variant}/revisions", 201)["revision_id"]
    assert (board(stack, newer)["compliance_profile"], board(stack, newer)["release_blockers"]) == ("GENERAL_PE", [])
    head = stack.call("GET", f"/revisions/{rev}/lockfile", 200)["header"]
    assert (head["lockfile_schema"], head["compliance_profile"], head["asil_level"]) == ("peep-lockfile/0.3", MODE_B, "ASIL_D")
    v = stack.call("POST", f"/revisions/{rev}/lockfile:verify", 200)
    assert v["lockfile_hash_ok"] and v["mismatches"] == [], v
    stack.call("PUT", f"/revisions/{rev}/compliance-profile", 409,
               json={"compliance_profile": MODE_B, "asil_level": "QM", "rationale": "FIXTURE"})   # not UNKNOWN


def test_tc_plt_542_a_revision_created_before_0029_is_unknown_until_an_approver_sets_it(stack, database):
    """REQ-PLT-542 (A-17, A-21, A-23): a pre-0029 revision (FIXTURE: its columns emptied around the triggers) has an
    UNKNOWN profile, never the variant's; a Mode B variant's release is blocked with PROFILE_UNKNOWN; submit writes
    peep-lockfile/0.2 without a pin; an APPROVER sets it once; GENERAL_PE on a Mode B variant needs decision_ref."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    as_superuser(database, "UPDATE wp2.design_revision SET compliance_profile = NULL, asil_level = NULL WHERE id = %s", (rev,))
    bd = board(stack, rev)
    assert (bd["compliance_profile"], bd["asil_level"], codes(bd["release_blockers"])) == (None, None, ["PROFILE_UNKNOWN"])
    a = requirement(stack, rev, "REQ-PLT-001")                         # UNKNOWN keeps the Mode B rules (AUTHOR held)
    assert "UNTAGGED" in codes(board(stack, rev)["release_blockers"])
    stack.call("POST", f"/revisions/{rev}:submit", 200)
    head = stack.call("GET", f"/revisions/{rev}/lockfile", 200)["header"]
    assert head["lockfile_schema"] == "peep-lockfile/0.2" and "compliance_profile" not in head
    p1 = next(p for p in stack.call("GET", f"/revisions/{rev}/release-check", 200)["preconditions"] if p["precondition"] == "P1")
    assert "MODE_B_GATE: PROFILE_UNKNOWN" in " ".join(p1["findings"]) and "carries no compliance pin" not in " ".join(p1["findings"])

    path = f"/revisions/{rev}/compliance-profile"
    approver = User(stack, "approver")
    a_body = {"compliance_profile": "GENERAL_PE", "rationale": "FIXTURE: the owner moved this revision to Mode A"}
    assert approver.call("PUT", path, 403, json=a_body)["code"] == "APPROVAL_POLICY_VIOLATION"
    roles(stack, approver.id, "APPROVER")
    assert approver.call("PUT", path, 409, json=a_body)["code"] == "COMPLIANCE_PROFILE_CHANGE_REFUSED"     # A-23
    approver.call("PUT", path, 422, json={**a_body, "asil_level": "QM"})
    out = approver.call("PUT", path, 200, json={**a_body, "decision_ref": "ADR-999"})
    assert (out["compliance_profile"], out["asil_level"], out["basis"], out["set_by"], out["rationale"],
            out["decision_ref"]) == ("GENERAL_PE", None, "SET_EXPLICITLY", approver.id, a_body["rationale"], "ADR-999")
    assert approver.call("PUT", path, 409, json={**a_body, "decision_ref": "ADR-999"})["code"] == \
        "COMPLIANCE_PROFILE_CHANGE_REFUSED"                                                             # only once
    bd = board(stack, rev)
    assert (bd["compliance_profile"], bd["release_blockers"]) == ("GENERAL_PE", [])
    stack.call("POST", f"/revisions/{rev}:return", 200, json={"comments": "FIXTURE"})
    stack.call("POST", f"/revisions/{rev}:submit", 200)
    head = stack.call("GET", f"/revisions/{rev}/lockfile", 200)["header"]
    assert (head["lockfile_schema"], head["compliance_profile"], head["asil_level"]) == ("peep-lockfile/0.3", "GENERAL_PE", None)
    assert a


def test_tc_plt_543_a_mode_a_variant_never_in_mode_b_keeps_mode_a_rules_for_unknown_revisions(stack, database):
    """REQ-PLT-542 (ADR-092 §2.1): a pre-0029 revision of a variant that never was Mode B is not blocked and the APPROVER
    may set GENERAL_PE with a rationale only."""
    rev = revision(stack)
    as_superuser(database, "UPDATE wp2.design_revision SET compliance_profile = NULL, asil_level = NULL WHERE id = %s", (rev,))
    requirement(stack, rev, "REQ-PLT-001")                                 # Mode A rules: no AUTHOR needed
    assert board(stack, rev)["release_blockers"] == []
    roles(stack, stack.deputy.id, "ADMINISTRATOR", "APPROVER")
    out = stack.deputy.call("PUT", f"/revisions/{rev}/compliance-profile", 200,
                            json={"compliance_profile": "GENERAL_PE", "rationale": "FIXTURE"})
    assert (out["basis"], out["decision_ref"]) == ("SET_EXPLICITLY", None)


def test_tc_plt_544_a_frozen_revision_reads_its_lockfile_pin(stack, database):
    """REQ-PLT-541 (ADR-092 §2.1): a FROZEN revision with a 0.3 lockfile reads the pin (basis LOCKFILE_PIN)."""
    rev = revision(stack, mode_b=True, level="ASIL_B")
    stack.call("POST", f"/revisions/{rev}:submit", 200)
    frozen_fixture(database, rev)
    with psycopg.connect(database) as c:
        row = c.execute("SELECT * FROM platform.revision_profile_of(%s,%s)", (stack.tenant, rev)).fetchone()
    assert row == (MODE_B, "ASIL_B", "LOCKFILE_PIN")


# ------------------------------------------------------------------ child draft copy (review FND-001 b)
def test_tc_plt_545_a_child_draft_copies_links_tags_authors_and_suspect_marks(stack, database):
    """REQ-PLT-545 (review FND-001 b; N-03): a child draft carries the parent's trace links (a suspect link stays suspect
    with the same changer), work-product tags and authors (INHERITED)."""
    rev = revision(stack)
    a, b, link = suspect_link(stack, rev)
    tag(stack, rev, a, asil="QM")
    stack.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(b, a, "SATISFIED_BY"))
    frozen_fixture(database, rev)
    child = stack.call("POST", f"/variants/{stack.variant}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    links = stack.call("GET", f"/revisions/{child}/trace-links", 200)["items"]
    assert sorted((x["link_type"], x["is_suspect"]) for x in links) == [("DERIVES_FROM", True), ("SATISFIED_BY", False)]
    ids = {r["key"]: r["id"] for r in stack.call("GET", f"/revisions/{child}/requirements", 200)["items"]}
    sus = next(x for x in links if x["is_suspect"])
    assert (sus["source_id"], sus["target_id"]) == (ids["REQ-PLT-001"], ids["REQ-PLT-002"]) and sus["suspect_change_id"] != link["suspect_change_id"]
    with psycopg.connect(database) as c:
        assert c.execute("SELECT changed_by::text, copied_from FROM wp2.trace_item_change WHERE id = %s",
                         (sus["suspect_change_id"],)).fetchone() == (stack.id, uuid.UUID(link["suspect_change_id"]))
        assert c.execute("SELECT DISTINCT basis, user_id::text FROM wp2.work_product_author WHERE design_revision_id = %s",
                         (child,)).fetchall() == [("INHERITED", stack.id)]
    (item,) = board(stack, child)["stages"][0]["items"]
    assert (item["entity_id"], item["asil"]) == (ids["REQ-PLT-001"], "QM")


# ------------------------------------------------------------------ SEooC assumptions of use (A-05)
def test_tc_plt_550_seooc_assumptions_of_use_are_written_traced_and_copied(stack):
    """REQ-PLT-550 (A-05; review FND-009): on a SEooC revision an assumption of use is recorded for a requirement;
    the requirement's tag ASIL is ASSUMED; a change is recorded (suspect link, CHANGED author); refusals."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True, level="SEooC")
    a = requirement(stack, rev, "REQ-PLT-001")
    assert tag(stack, rev, a, asil="ASIL_C")["asil_basis"] == "ASSUMED"
    path = f"/revisions/{rev}/assumptions-of-use"
    body = {"key": "AOU-001", "requirement_id": a, "statement": "FIXTURE: the integrator limits the DC-link voltage"}
    etag = stack.client.get(f"/api/v1/revisions/{rev}").headers["etag"]
    r = stack.client.post(f"/api/v1{path}", json=body, headers={"If-Match": etag})
    assert r.status_code == 201 and r.headers["etag"] != etag, r.text
    x = r.json()
    assert (x["key"], x["requirement_id"], x["created_by"], x["revision_id"]) == ("AOU-001", a, stack.id, rev)
    assert stack.call("POST", path, 409, json=body)["code"] == "RESOURCE_EXISTS"
    assert stack.call("POST", path, 409, json={**body, "key": "AOU-002", "requirement_id": str(uuid.uuid4())})["code"] == \
        "SEOOC_ASSUMPTION_REFUSED"
    assert stack.call("GET", f"{path}?requirement_id={a}", 200)["items"][0]["id"] == x["id"]
    assert stack.call("GET", f"{path}?requirement_id={uuid.uuid4()}", 200)["items"] == []
    stack.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(x["id"], a, "DERIVES_FROM", AOU))
    stack.call("PUT", f"{path}/{x['id']}", 200, json={**body, "statement": "FIXTURE changed"})
    assert codes(board(stack, rev)["release_blockers"]).count("SUSPECT_LINK") == 1
    writer = User(stack, "writer")
    assert writer.call("PUT", f"{path}/{x['id']}", 403, json=body)["code"] == "APPROVAL_POLICY_VIOLATION"     # A-24
    assert stack.call("PUT", f"{path}/{uuid.uuid4()}", 404, json=body)["code"] == "RESOURCE_NOT_FOUND"
    # not a SEooC revision
    rev_d = revision(stack, mode_b=True)
    d = requirement(stack, rev_d, "REQ-PLT-001")
    assert stack.call("POST", f"/revisions/{rev_d}/assumptions-of-use", 409,
                      json={**body, "requirement_id": d})["code"] == "SEOOC_ASSUMPTION_REFUSED"
    # deleting: DRAFT only; deleting the requirement takes its assumptions with it
    second = stack.call("POST", path, 201, json={**body, "key": "AOU-002"})
    stack.call("DELETE", f"{path}/{second['id']}", 204)
    assert [i["key"] for i in stack.call("GET", path, 200)["items"]] == ["AOU-001"]


# ------------------------------------------------------------------ fix round 2 (review R2; owner answers A-25 … A-32)
def module(s, role: str = "peep_wp2"):
    """A module-role transaction of the stack's tenant, as a write that bypasses the services would run (FIXTURE)."""
    from peep.db.session import unit_of_work
    c = psycopg.connect(s.dsn)
    return c, unit_of_work(c, role, s.tenant)


def refused_in_db(s, statement: str, args=(), role: str = "peep_wp2") -> str:
    c, uow = module(s, role)
    with c, pytest.raises(PortError) as e, uow as u:
        u.execute(statement, args)
    return e.value.code


def p1_findings(s, rev: str) -> list[str]:
    return next(p for p in s.call("GET", f"/revisions/{rev}/release-check", 200)["preconditions"]
                if p["precondition"] == "P1")["findings"]


def test_tc_plt_516_mode_b_every_content_write_needs_the_author_role(stack):
    """REQ-PLT-515 (A-30; review R2 O-4): in Mode B create, edit, tag, link and delete all need AUTHOR; Mode A needs no
    role."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True, level="SEooC")
    a, b = requirement(stack, rev, "REQ-PLT-001"), requirement(stack, rev, "REQ-PLT-002")
    ln = stack.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(a, b))
    aou = stack.call("POST", f"/revisions/{rev}/assumptions-of-use", 201,
                     json={"key": "AOU-001", "requirement_id": a, "statement": "FIXTURE"})
    member = User(stack, "member")
    roles(stack, member.id, "REVIEWER")                                     # a role, but not AUTHOR
    for method, path, body in (("PUT", f"/work-products/{a}/tag", {"entity_kind": REQ, "v_stage": "V-REQ"}),
                               ("POST", "/trace-links", link_body(b, a)),
                               ("DELETE", f"/trace-links/{ln['id']}", None),
                               ("DELETE", "/requirements/REQ-PLT-002", None),
                               ("DELETE", f"/assumptions-of-use/{aou['id']}", None)):
        r = member.call(method, f"/revisions/{rev}{path}", 403, json=body)
        assert (r["code"], r["details"]) == ("APPROVAL_POLICY_VIOLATION", {"required_roles": ["AUTHOR"]}), (method, path)
    # the database refuses a Mode B tag-change record of a writer without AUTHOR (A-30)
    assert refused_in_db(stack, "INSERT INTO wp2.work_product_tag_change (tenant_id, id, design_revision_id, entity_id, "
                         "entity_kind, new_asil, changed_by, txid) VALUES (%s,%s,%s,%s,%s,'QM',%s,0)",
                         (stack.tenant, uuid.uuid4(), rev, a, REQ, member.identity.user_id)) == "APPROVAL_POLICY_VIOLATION"
    rev_a = revision(stack)                                                 # Mode A: no role needed
    x, y = requirement(member, rev_a, "REQ-PLT-001"), requirement(member, rev_a, "REQ-PLT-002")
    tag(member, rev_a, x)
    lk = member.call("POST", f"/revisions/{rev_a}/trace-links", 201, json=link_body(x, y))
    member.call("DELETE", f"/revisions/{rev_a}/trace-links/{lk['id']}", 204)
    member.call("DELETE", f"/revisions/{rev_a}/requirements/REQ-PLT-002", 204)


PERSON_RULE = {"rule": "account_kind PERSON (A-26)"}


def test_tc_plt_517_mode_b_signing_roles_are_held_only_by_people_and_members_are_of_the_own_tenant(stack, database):
    """REQ-PLT-503 (A-26, A-31; review R2 FND-016, O-5): in a tenant that works in Mode B, REVIEWER, APPROVER and
    SAFETY_MANAGER go only to accounts recorded as PERSON; a non-person who got a role before cannot review, sign off,
    confirm or re-trace in Mode B (service and database); only accounts of the own tenant become members."""
    service, unknown = User(stack, "service", "SERVICE"), User(stack, "unknown", None)
    roles(stack, service.id, "AUTHOR", "REVIEWER", "APPROVER", "SAFETY_MANAGER")     # Mode A tenant: allowed
    roles(stack, unknown.id, "REVIEWER")
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)                                                # the tenant now works in Mode B
    for u in (service, unknown):
        for role in ("REVIEWER", "APPROVER", "SAFETY_MANAGER"):
            r = stack.call("PUT", f"/memberships/{u.id}/roles", 403, json={"roles": [role]})
            assert r["code"] == "ROLE_CHANGE_REFUSED" and "A-26" in r["details"]["rule"]
    a, b, link = suspect_link(stack, rev)
    tag(stack, rev, a)
    rv_body = review_body(a)
    for who in (service, unknown):                                                   # held from before: cannot sign
        r = who.call("POST", f"/revisions/{rev}/reviews", 403, json=rv_body)
        assert (r["code"], r["details"]) == ("APPROVAL_POLICY_VIOLATION", PERSON_RULE)    # refused by the service
    body = {"change_id": link["suspect_change_id"], "rationale": "FIXTURE"}
    assert service.call("POST", f"/revisions/{rev}/trace-links/{link['id']}/confirmations", 403,
                        json=body)["code"] == "APPROVAL_POLICY_VIOLATION"
    assert service.call("DELETE", f"/revisions/{rev}/trace-links/{link['id']}", 403)["code"] == "APPROVAL_POLICY_VIOLATION"
    reviewer = User(stack, "reviewer")
    roles(stack, reviewer.id, "REVIEWER")
    rv = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=rv_body)
    r = service.call("POST", f"/revisions/{rev}/approvals", 403, json=approval_body(a, rv["id"]))
    assert (r["code"], r["details"]) == ("APPROVAL_POLICY_VIOLATION", PERSON_RULE)
    # the database refuses the same rows written around the services
    assert refused_in_db(stack, "INSERT INTO wp2.review (tenant_id, id, design_revision_id, subject_kind, subject_id, "
                         "subject_fingerprint, round, author_ids, reviewer_id, verdict) "
                         "VALUES (%s,%s,%s,%s,%s,%s,2,'{}',%s,'ACCEPT')",
                         (stack.tenant, uuid.uuid4(), rev, REQ, a, rv["subject_fingerprint"],
                          service.identity.user_id)) == "APPROVAL_POLICY_VIOLATION"
    assert refused_in_db(stack, "INSERT INTO wp2.approval_record (tenant_id, id, design_revision_id, subject_kind, "
                         "subject_id, review_id, approver_id, approval_role, decision) "
                         "VALUES (%s,%s,%s,%s,%s,%s,%s,'APPROVER','APPROVED')",
                         (stack.tenant, uuid.uuid4(), rev, REQ, a, rv["id"], service.identity.user_id)) == \
        "APPROVAL_POLICY_VIOLATION"
    assert refused_in_db(stack, "INSERT INTO wp2.trace_link_confirmation (tenant_id, id, design_revision_id, "
                         "trace_link_id, change_id, confirmed_by, rationale) VALUES (%s,%s,%s,%s,%s,%s,'FIXTURE')",
                         (stack.tenant, uuid.uuid4(), rev, link["id"], link["suspect_change_id"],
                          service.identity.user_id)) == "APPROVAL_POLICY_VIOLATION"
    assert refused_in_db(stack, "INSERT INTO platform.role_change (tenant_id, id, user_id, changed_by, basis, old_roles, "
                         "new_roles, txid) VALUES (%s,%s,%s,%s,'MEMBER','{}','{REVIEWER}',0)",
                         (stack.tenant, uuid.uuid4(), unknown.identity.user_id, stack.identity.user_id),
                         role="peep_identity") == "ROLE_CHANGE_REFUSED"
    # A-31: an account of another tenant, or one whose tenant is not recorded, is not added as a member
    other = Stack(database, uuid.uuid4().hex[:6], publish=False)
    r = stack.call("PUT", f"/memberships/{other.identity.user_id}/roles", 403, json={"roles": []})
    assert r["code"] == "ROLE_CHANGE_REFUSED" and "A-31" in r["details"]["rule"]
    stray = uuid.uuid4()
    with psycopg.connect(database) as c:
        c.execute("INSERT INTO platform.user_account (user_id, display_name, auth_mode, account_kind) "
                  "VALUES (%s,'fixture-stray','LOCAL_SINGLE_USER','PERSON')", (stray,))
    r = stack.call("PUT", f"/memberships/{stray}/roles", 403, json={"roles": []})
    assert r["code"] == "ROLE_CHANGE_REFUSED" and "A-31" in r["details"]["rule"]               # refused by the service
    assert refused_in_db(stack, "WITH rc AS (INSERT INTO platform.role_change (tenant_id, id, user_id, changed_by, basis, "
                         "old_roles, new_roles, txid) VALUES (%s,%s,%s,%s,'MEMBER','{}','{}',0) RETURNING 1) "
                         "INSERT INTO platform.membership (tenant_id, user_id, roles) SELECT %s,%s,'{}' FROM rc",
                         (stack.tenant, uuid.uuid4(), other.identity.user_id, stack.identity.user_id, stack.tenant,
                          other.identity.user_id), role="peep_identity") == "ROLE_CHANGE_REFUSED"
    assert b


def test_tc_plt_518_deleting_a_supported_requirement_does_not_clear_a_suspect_link_of_its_assumption(stack):
    """REQ-PLT-512 (A-27; review R2 FND-014 a, probe P1): the changer cannot delete the requirement an assumption of use
    supports when that assumption is an end of a suspect link; an independent REVIEWER can, with a re-trace record and
    an audit event; the assumption goes with the requirement."""
    roles(stack, stack.id, "AUTHOR", "REVIEWER")
    rev = revision(stack, mode_b=True, level="SEooC")
    r902, r903 = requirement(stack, rev, "REQ-PLT-902"), requirement(stack, rev, "REQ-PLT-903")
    path = f"/revisions/{rev}/assumptions-of-use"
    body = {"key": "AOU-901", "requirement_id": r903, "statement": "FIXTURE assumption"}
    aou = stack.call("POST", path, 201, json=body)
    stack.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(aou["id"], r902, src_kind=AOU))
    stack.call("PUT", f"{path}/{aou['id']}", 200, json={**body, "statement": "FIXTURE changed"})
    (link,) = stack.call("GET", f"/revisions/{rev}/trace-links?suspect_only=true", 200)["items"]
    assert stack.call("DELETE", f"/revisions/{rev}/requirements/REQ-PLT-903", 403)["code"] == "APPROVAL_POLICY_VIOLATION"
    assert [x["id"] for x in stack.call("GET", f"/revisions/{rev}/trace-links", 200)["items"]] == [link["id"]]
    reviewer = User(stack, "reviewer")
    roles(stack, reviewer.id, "AUTHOR", "REVIEWER")
    reviewer.call("DELETE", f"/revisions/{rev}/requirements/REQ-PLT-903", 204)
    assert stack.call("GET", path, 200)["items"] == []                              # taken with its requirement
    assert stack.call("GET", f"/revisions/{rev}/trace-links", 200)["items"] == []
    with psycopg.connect(stack.database) as c:
        assert c.execute("SELECT retraced_by::text FROM wp2.trace_link_retrace WHERE trace_link_id = %s",
                         (link["id"],)).fetchall() == [(reviewer.id,)]
        assert c.execute("SELECT count(*) FROM platform.audit_event WHERE action = 'RETRACE_SUSPECT_LINK' "
                         "AND object_id = %s", (link["id"],)).fetchone() == (1,)


def test_tc_plt_519_the_database_refuses_every_delete_that_clears_a_mode_b_suspect_link_without_a_retrace(stack):
    """REQ-PLT-512 (A-27; review R2 FND-014 b, probe P11): written around the services, the delete of a suspect link
    itself, or of an end entity (cascade, any kind), is refused in Mode B unless an independent REVIEWER's re-trace
    record of the same transaction exists; the changer's record is refused; Mode A is unchanged."""
    roles(stack, stack.id, "AUTHOR", "REVIEWER")
    rev = revision(stack, mode_b=True)
    a, b, link = suspect_link(stack, rev)
    for statement, args in (("DELETE FROM wp2.trace_link WHERE id = %s", (link["id"],)),
                            ("DELETE FROM req.requirement WHERE id = %s", (b,))):       # cascade through the registry
        assert refused_in_db(stack, statement, args) == "APPROVAL_POLICY_VIOLATION", statement
    # an end of another kind (FIXTURE DESIGN_OBJECT registry row), deleted as its owning module's delete would: the
    # cascade reaches the link and is refused
    obj = uuid.uuid4()
    as_superuser(stack.database, "INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                 "design_revision_id) VALUES (%s,%s,'DESIGN_OBJECT',true,'CONTENT',%s)", (stack.tenant, obj, rev))
    reviewer0 = User(stack, "reviewer0")
    roles(stack, reviewer0.id, "AUTHOR", "REVIEWER")
    reviewer0.call("POST", f"/revisions/{rev}/trace-links/{link['id']}/confirmations", 201,
                   json={"change_id": link["suspect_change_id"], "rationale": "FIXTURE"})
    stack.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(a, str(obj), "ALLOCATED_TO", dst_kind="DESIGN_OBJECT"))
    change(stack, rev, "REQ-PLT-001", "FIXTURE changed again")
    obj_link = next(x for x in stack.call("GET", f"/revisions/{rev}/trace-links?suspect_only=true", 200)["items"]
                    if x["target_id"] == str(obj))
    with psycopg.connect(stack.database) as c, pytest.raises(psycopg.errors.RaiseException) as e:
        c.execute("DELETE FROM platform.entity WHERE id = %s", (obj,))
    assert str(e.value).startswith("APPROVAL_POLICY_VIOLATION") and obj_link["id"] in str(e.value)
    (link,) = [x for x in stack.call("GET", f"/revisions/{rev}/trace-links?suspect_only=true", 200)["items"]
               if x["target_id"] == b]
    retrace = ("INSERT INTO wp2.trace_link_retrace (tenant_id, id, design_revision_id, trace_link_id, change_id, "
               "retraced_by, txid) VALUES (%s,%s,%s,%s,%s,%s,0)")
    assert refused_in_db(stack, retrace, (stack.tenant, uuid.uuid4(), rev, link["id"], link["suspect_change_id"],
                                          stack.identity.user_id)) == "APPROVAL_POLICY_VIOLATION"     # the changer
    reviewer = User(stack, "reviewer")
    roles(stack, reviewer.id, "AUTHOR", "REVIEWER")
    c, uow = module(stack)
    with c, uow as u:                                     # the record and the delete in one transaction: accepted
        u.execute(retrace, (stack.tenant, uuid.uuid4(), rev, link["id"], link["suspect_change_id"],
                            reviewer.identity.user_id))
        u.execute("DELETE FROM req.requirement WHERE id = %s", (b,))
    assert [x["id"] for x in stack.call("GET", f"/revisions/{rev}/trace-links", 200)["items"]] == [obj_link["id"]]
    rev_a = revision(stack)                                                           # Mode A: no rule
    _, b2, _ = suspect_link(stack, rev_a)
    c, uow = module(stack)
    with c, uow as u:
        u.execute("DELETE FROM req.requirement WHERE id = %s", (b2,))


def test_tc_plt_535_only_an_approver_lowers_an_asil_and_an_asil_change_makes_the_review_stale(stack):
    """REQ-PLT-531 (A-25; review R2 FND-015, probe P2): after review and both sign-offs of an ASIL_D requirement an
    AUTHOR without APPROVER cannot lower it; an APPROVER can, the change is recorded with its writer, and the review and
    its sign-offs are STALE; raising an ASIL needs no APPROVER but makes the review STALE too."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-PLT-921")
    tag(stack, rev, a, asil="ASIL_D")
    reviewer, approver, safety = User(stack, "reviewer"), User(stack, "approver"), User(stack, "safety")
    roles(stack, reviewer.id, "REVIEWER")
    roles(stack, approver.id, "AUTHOR", "APPROVER")
    roles(stack, safety.id, "SAFETY_MANAGER")
    rv = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    approver.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"]))
    safety.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"], role="SAFETY_MANAGER"))
    assert board(stack, rev)["release_blockers"] == []
    for lower in ("QM", "ASIL_C", None):
        r = stack.call("PUT", f"/revisions/{rev}/work-products/{a}/tag", 403,
                       json={"entity_kind": REQ, "v_stage": "V-REQ", **({"asil": lower} if lower else {})})
        assert (r["code"], r["details"]) == ("APPROVAL_POLICY_VIOLATION", {"required_roles": ["APPROVER"]}), lower
    # written around the service: the database refuses a Mode B ASIL change without its record, and a lowering record
    # by a writer without APPROVER
    assert refused_in_db(stack, "UPDATE wp2.work_product_tag SET asil = 'QM' WHERE design_revision_id = %s "
                         "AND entity_id = %s", (rev, a)) == "APPROVAL_POLICY_VIOLATION"
    assert refused_in_db(stack, "INSERT INTO wp2.work_product_tag_change (tenant_id, id, design_revision_id, entity_id, "
                         "entity_kind, new_asil, changed_by, txid) VALUES (%s,%s,%s,%s,%s,'QM',%s,0)",
                         (stack.tenant, uuid.uuid4(), rev, a, REQ, stack.identity.user_id)) == "APPROVAL_POLICY_VIOLATION"
    assert tag(approver, rev, a, asil="QM")["asil"] == "QM"
    bd = board(stack, rev)
    assert codes(bd["release_blockers"]) == ["REVIEW_STALE"] and bd["stages"][0]["items"][0]["review_state"] == "STALE"
    assert [x["stale"] for x in stack.call("GET", f"/revisions/{rev}/approvals", 200)["items"]] == [True, True]
    with psycopg.connect(stack.database) as c:
        assert c.execute("SELECT old_asil, new_asil, changed_by::text FROM wp2.work_product_tag_change "
                         "WHERE design_revision_id = %s ORDER BY changed_at", (rev,)).fetchall() == [
            (None, "ASIL_D", stack.id), ("ASIL_D", "QM", approver.id)]
    rv2 = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a, rnd=2))
    # A-53 (PH-05-STAGE-R1-FIX1): the approver who lowered the ASIL is now an author and cannot approve it
    assert approver.call("POST", f"/revisions/{rev}/approvals", 403,
                         json=approval_body(a, rv2["id"]))["code"] == "REVIEW_INDEPENDENCE_VIOLATION"
    other = User(stack, "approver-2")
    roles(stack, other.id, "APPROVER")
    other.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv2["id"]))
    assert board(stack, rev)["release_blockers"] == []                        # QM: no safety sign-off needed
    tag(stack, rev, a, asil="ASIL_B")                                          # raising: AUTHOR is enough
    assert codes(board(stack, rev)["release_blockers"]) == ["REVIEW_STALE"]


def test_tc_plt_546_the_freeze_check_names_a_differing_pin_and_a_0_2_lockfile_of_a_known_profile(stack, database):
    """REQ-PLT-541 (A-29; review R2 FND-018, FND-019 M11, M12): a 0.3 pin that differs from the revision's values is
    a P1 finding; a pre-0029 revision whose profile an APPROVER sets after the submit keeps its 0.2 lockfile until it is
    re-submitted, and P1 says so; after the re-submit the lockfile is 0.3 and the finding is gone."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    stack.call("POST", f"/revisions/{rev}:submit", 200)
    as_superuser(database, "UPDATE wp2.lockfile SET asil_level = 'QM' WHERE design_revision_id = %s", (rev,))   # FIXTURE
    assert any("the lockfile pin AUTOMOTIVE_ISO26262_ASPICE / QM differs from the revision's profile "
               "AUTOMOTIVE_ISO26262_ASPICE / ASIL_D" in f for f in p1_findings(stack, rev))

    old = revision(stack, mode_b=True, level="QM")
    as_superuser(database, "UPDATE wp2.design_revision SET compliance_profile = NULL, asil_level = NULL WHERE id = %s",
                 (old,))
    stack.call("POST", f"/revisions/{old}:submit", 200)
    assert not [f for f in p1_findings(stack, old) if "carries no compliance pin" in f]        # still UNKNOWN: accepted
    approver = User(stack, "approver")
    roles(stack, approver.id, "APPROVER")
    approver.call("PUT", f"/revisions/{old}/compliance-profile", 200,
                  json={"compliance_profile": MODE_B, "asil_level": "QM", "rationale": "FIXTURE set while IN_REVIEW"})
    found = [f for f in p1_findings(stack, old) if "carries no compliance pin" in f]
    assert len(found) == 1 and "re-submit" in found[0] and "A-29" in found[0]
    stack.call("POST", f"/revisions/{old}:return", 200, json={"comments": "FIXTURE"})
    stack.call("POST", f"/revisions/{old}:submit", 200)
    head = stack.call("GET", f"/revisions/{old}/lockfile", 200)["header"]
    assert (head["lockfile_schema"], head["compliance_profile"], head["asil_level"]) == ("peep-lockfile/0.3", MODE_B, "QM")
    assert not [f for f in p1_findings(stack, old) if "compliance pin" in f or "differs from the revision" in f]


def test_tc_plt_547_the_revision_profile_is_immutable_and_never_stored_without_its_variant(stack):
    """REQ-PLT-541 (ADR-092 §2.1; review R2 FND-019 M05, FND-021): the module role cannot change a revision's profile or
    ASIL level after creation; a revision whose variant the insert trigger cannot find is refused, not stored UNKNOWN."""
    rev = revision(stack)
    for sets in ("compliance_profile = 'AUTOMOTIVE_ISO26262_ASPICE', asil_level = 'QM'", "asil_level = 'QM'",
                 "compliance_profile = NULL"):
        assert refused_in_db(stack, f"UPDATE wp2.design_revision SET {sets} WHERE id = %s", (rev,)) in (
            "COMPLIANCE_PROFILE_CHANGE_REFUSED",), sets
    c, uow = module(stack)
    with c, pytest.raises(psycopg.errors.ForeignKeyViolation) as e, uow as u:     # the class S1 R-03 expects
        u.execute("INSERT INTO wp2.design_revision (tenant_id, id, variant_id, created_by) VALUES (%s,%s,%s,%s)",
                  (stack.tenant, uuid.uuid4(), uuid.uuid4(), stack.identity.user_id))
    assert "cannot take its profile" in str(e.value)                             # refused by the trigger, before the FK


def test_tc_plt_551_a_child_draft_copies_assumptions_of_use_and_flags_them_once_the_variant_leaves_seooc(stack, database):
    """REQ-PLT-545 (A-32; review R2 FND-019 M17, O-2): a child of a SEooC parent carries its assumptions of use with the
    requirement remapped; after the variant leaves SEooC the child is still created and carries them as records flagged
    for review: never changed there (SEOOC_ASSUMPTION_REFUSED), deleted by an AUTHOR."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True, level="SEooC")
    a = requirement(stack, rev, "REQ-PLT-931")
    body = {"key": "AOU-931", "requirement_id": a, "statement": "FIXTURE: the integrator limits the input current"}
    stack.call("POST", f"/revisions/{rev}/assumptions-of-use", 201, json=body)
    frozen_fixture(database, rev)

    def child_aous():
        child = stack.call("POST", f"/variants/{stack.variant}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
        req_id = stack.call("GET", f"/revisions/{child}/requirements", 200)["items"][0]["id"]
        return child, req_id, stack.call("GET", f"/revisions/{child}/assumptions-of-use", 200)["items"]

    child, req_id, items = child_aous()
    assert [(x["key"], x["requirement_id"], x["statement"], x["flagged_for_review"]) for x in items] == [
        ("AOU-931", req_id, body["statement"], False)]
    frozen_fixture(database, child)                                            # one DRAFT per variant
    stack.call("PUT", f"/variants/{stack.variant}/compliance-profile", 200,
               json={"compliance_profile": MODE_B, "asil_level": "ASIL_D"})
    child, req_id, items = child_aous()
    assert [(x["key"], x["requirement_id"], x["flagged_for_review"]) for x in items] == [("AOU-931", req_id, True)]
    aou = items[0]["id"]
    put = stack.call("PUT", f"/revisions/{child}/assumptions-of-use/{aou}", 409,
                     json={**body, "requirement_id": req_id, "statement": "FIXTURE changed"})
    assert put["code"] == "SEOOC_ASSUMPTION_REFUSED"
    stack.call("DELETE", f"/revisions/{child}/assumptions-of-use/{aou}", 204)
    assert stack.call("GET", f"/revisions/{child}/assumptions-of-use", 200)["items"] == []
    # the database takes an assumption into the non-SEooC child only as a flagged copy of the parent's
    insert = ("INSERT INTO wp2.assumption_of_use (tenant_id, id, design_revision_id, key, requirement_id, statement, "
              "created_by, flagged_for_review) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)")
    for flagged, statement in ((False, body["statement"]), (True, "FIXTURE not the parent's statement")):
        assert refused_in_db(stack, insert, (stack.tenant, uuid.uuid4(), child, "AOU-931", req_id, statement,
                                             stack.identity.user_id, flagged)) == "SEOOC_ASSUMPTION_REFUSED"


def test_tc_plt_524_the_database_refuses_the_declared_author_of_a_round_as_its_approver(stack, database):
    """REQ-PLT-523 (A-18; review R2 FND-019 M19): the declared author of a round stored before migration 0029 is an
    author for the approval check, in the service and in the database."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True, level="QM")
    a = requirement(stack, rev, "REQ-PLT-001")
    reviewer, declared = User(stack, "reviewer"), User(stack, "declared")
    roles(stack, reviewer.id, "REVIEWER")
    roles(stack, declared.id, "APPROVER")
    c, uow = module(stack)
    with c, uow as u:
        from peep.revision import trace
        fp = trace.fingerprint(u, uuid.UUID(rev), REQ, uuid.UUID(a))
    rid = uuid.uuid4()
    as_superuser(database, "INSERT INTO wp2.review (tenant_id, id, design_revision_id, subject_kind, subject_id, "
                 "subject_fingerprint, round, author_id, reviewer_id, verdict) VALUES (%s,%s,%s,%s,%s,%s,1,%s,%s,'ACCEPT')",
                 (stack.tenant, rid, rev, REQ, a, fp, declared.identity.user_id, reviewer.identity.user_id))
    assert declared.call("POST", f"/revisions/{rev}/approvals", 403,
                         json=approval_body(a, str(rid)))["code"] == "REVIEW_INDEPENDENCE_VIOLATION"
    assert refused_in_db(stack, "INSERT INTO wp2.approval_record (tenant_id, id, design_revision_id, subject_kind, "
                         "subject_id, review_id, approver_id, approval_role, decision) "
                         "VALUES (%s,%s,%s,%s,%s,%s,%s,'APPROVER','APPROVED')",
                         (stack.tenant, uuid.uuid4(), rev, REQ, a, rid, declared.identity.user_id)) == \
        "REVIEW_INDEPENDENCE_VIOLATION"


def test_tc_plt_536_a_kind_without_change_producer_blocks_through_the_route(stack, database):
    """REQ-PLT-534 (review FND-007; R2 FND-019): a link from, and a work product of, a kind without a change producer
    (FIXTURE DESIGN_OBJECT registry row) are CHANGE_TRACKING_MISSING on the board, and the item cannot be reviewed."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True, level="QM")
    a = requirement(stack, rev, "REQ-PLT-001")
    obj = uuid.uuid4()
    as_superuser(database, "INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                 "design_revision_id) VALUES (%s,%s,'DESIGN_OBJECT',true,'CONTENT',%s)", (stack.tenant, obj, rev))
    stack.call("POST", f"/revisions/{rev}/trace-links", 201,
               json=link_body(str(obj), a, "SATISFIED_BY", src_kind="DESIGN_OBJECT"))
    tag(stack, rev, str(obj), "V-DESIGN", "QM", kind="DESIGN_OBJECT")
    missing = [b for b in board(stack, rev)["release_blockers"] if b.startswith("CHANGE_TRACKING_MISSING")]
    # the kind as such (A-54, PH-05-STAGE-R1-FIX1), then the link from it and the tagged work product of it
    assert len(missing) == 3 and missing[0].startswith("CHANGE_TRACKING_MISSING: DESIGN_OBJECT (1 in this design)")
    assert "SATISFIED_BY" in missing[1] and "review staleness" in missing[2]
    reviewer = User(stack, "reviewer")
    roles(stack, reviewer.id, "REVIEWER")
    assert reviewer.call("POST", f"/revisions/{rev}/reviews", 409,
                         json=review_body(str(obj), kind="DESIGN_OBJECT"))["code"] == "REVIEW_AUTHOR_UNKNOWN"


def test_tc_plt_560_an_upgrade_from_0028_keeps_existing_rows_unknown_and_fills_nothing():
    """REQ-PLT-542 (A-17, A-18, A-21, A-31; review R2 FND-019): a database at 0028 with FIXTURE rows (a revision of a
    Mode B and one of a Mode A variant, a 0.2 lockfile, a review round with its declared author, a member) is upgraded
    to head: nothing is backfilled, the old rows satisfy the new checks, the Mode B variant's revision keeps the Mode B
    rules, the Mode A one the Mode A rules."""
    from alembic import command
    from alembic.config import Config

    from .conftest import DSN, ROOT, _with_db, cluster_role_lock, sqlalchemy_url

    name = f"peep_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(DSN, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
    dsn = _with_db(DSN, name)
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    os.environ["PEEP_DATABASE_URL"] = sqlalchemy_url(dsn)
    t, user, var_b, var_a, rev_b, rev_a = (uuid.uuid4() for _ in range(6))
    try:
        with cluster_role_lock():
            command.upgrade(cfg, "0028")
        with psycopg.connect(dsn) as c:                       # FIXTURE rows as 0028 stored them (triggers bypassed)
            c.execute("SET session_replication_role = replica")
            c.execute("INSERT INTO platform.tenant (tenant_id, name) VALUES (%s,'FIXTURE')", (t,))
            c.execute("INSERT INTO platform.user_account (user_id, display_name, auth_mode) "
                      "VALUES (%s,'fixture-old','LOCAL_SINGLE_USER')", (user,))
            c.execute("INSERT INTO platform.membership (tenant_id, user_id, roles) VALUES (%s,%s,'{REVIEWER}')", (t, user))
            c.execute("INSERT INTO ws.product_variant (tenant_id, variant_id, product_id, variant_code, compliance_profile, "
                      "asil_level) VALUES (%s,%s,%s,'B1','AUTOMOTIVE_ISO26262_ASPICE','ASIL_D'), "
                      "(%s,%s,%s,'A1','GENERAL_PE',NULL)", (t, var_b, uuid.uuid4(), t, var_a, uuid.uuid4()))
            c.execute("INSERT INTO wp2.design_revision (tenant_id, id, variant_id, created_by) VALUES (%s,%s,%s,%s), "
                      "(%s,%s,%s,%s)", (t, rev_b, var_b, user, t, rev_a, var_a, user))
            c.execute("INSERT INTO wp2.lockfile (tenant_id, design_revision_id, lockfile_schema, generator_version, "
                      "lockfile_hash) VALUES (%s,%s,'peep-lockfile/0.2','fixture',%s)", (t, rev_b, "a" * 64))
            c.execute("INSERT INTO wp2.review (tenant_id, id, design_revision_id, subject_kind, subject_id, "
                      "subject_fingerprint, round, author_id, reviewer_id, verdict) "
                      "VALUES (%s,%s,%s,'REQUIREMENT_REVISION',%s,%s,1,%s,%s,'ACCEPT')",
                      (t, uuid.uuid4(), rev_b, uuid.uuid4(), "b" * 64, user, user))
        with cluster_role_lock():
            command.upgrade(cfg, "head")
        with psycopg.connect(dsn) as c:
            assert c.execute("SELECT compliance_profile, asil_level FROM wp2.design_revision ORDER BY id").fetchall() == \
                [(None, None), (None, None)]
            assert c.execute("SELECT * FROM platform.revision_profile_of(%s,%s)", (t, rev_b)).fetchone() == \
                (None, None, "UNKNOWN")
            assert c.execute("SELECT platform.revision_mode_b(%s,%s), platform.revision_mode_b(%s,%s)",
                             (t, rev_b, t, rev_a)).fetchone() == (True, False)
            assert c.execute("SELECT lockfile_schema, compliance_profile, asil_level FROM wp2.lockfile").fetchall() == \
                [("peep-lockfile/0.2", None, None)]
            assert c.execute("SELECT author_id = %s, author_ids, subject_asil FROM wp2.review", (user,)).fetchall() == \
                [(True, None, None)]
            assert c.execute("SELECT account_kind, home_tenant_id FROM platform.user_account").fetchall() == [(None, None)]
            assert c.execute("SELECT platform.person_member_count(%s), (SELECT count(*) FROM wp2.revision_profile_set)",
                             (t,)).fetchone() == (0, 0)
            # the old rows pass the new checks: 0029 adds its CHECKs validated (not NOT VALID), so the upgrade above
            # would have failed on a row that breaks one
            assert c.execute("SELECT count(*) FROM pg_constraint WHERE NOT convalidated AND connamespace::regnamespace::text "
                             "IN ('wp2','platform','ws')").fetchone() == (0,)
    finally:
        with psycopg.connect(DSN, autocommit=True) as admin:
            admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')


# ------------------------------------------------------------------ fix round 3 (review R3; owner answers A-37, A-38)
CHANGER_RULE = {"rule": "changer since the last confirmation (A-37)"}
RETRACE = ("INSERT INTO wp2.trace_link_retrace (tenant_id, id, design_revision_id, trace_link_id, change_id, retraced_by, "
           "txid) VALUES (%s,%s,%s,%s,%s,%s,0)")
CONFIRM = ("INSERT INTO wp2.trace_link_confirmation (tenant_id, id, design_revision_id, trace_link_id, change_id, "
           "confirmed_by, rationale) VALUES (%s,%s,%s,%s,%s,%s,'FIXTURE')")
TAG_CHANGE = ("INSERT INTO wp2.work_product_tag_change (tenant_id, id, design_revision_id, entity_id, entity_kind, "
              "new_asil, changed_by, txid) VALUES (%s,%s,%s,%s,%s,%s,%s,0)")


def suspect(s, rev: str, source: str) -> dict:
    (x,) = [x for x in s.call("GET", f"/revisions/{rev}/trace-links?suspect_only=true", 200)["items"]
            if x["source_id"] == source]
    return x


def confirm(who, rev: str, link: dict, status: int):
    return who.call("POST", f"/revisions/{rev}/trace-links/{link['id']}/confirmations", status,
                    json={"change_id": link["suspect_change_id"], "rationale": "FIXTURE re-confirmed"})


def test_tc_plt_570_every_changer_since_the_last_confirmation_is_the_changer_of_a_suspect_link(stack, database):
    """REQ-PLT-513 (A-37; review R3 FND-022, probe R3-P1): A changes the source of a link, B edits it again; A cannot
    confirm or delete the link (nor B), an independent reviewer can. After a confirmation the window starts again: a
    change made before it no longer counts."""
    roles(stack, stack.id, "AUTHOR", "REVIEWER")
    bob, carol = User(stack, "bob"), User(stack, "carol")
    roles(stack, bob.id, "AUTHOR", "REVIEWER")
    roles(stack, carol.id, "AUTHOR", "REVIEWER")
    rev = revision(stack, mode_b=True)
    a, b = requirement(stack, rev, "REQ-PLT-001"), requirement(stack, rev, "REQ-PLT-002")
    stack.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(a, b))
    change(stack, rev, "REQ-PLT-001", "FIXTURE v1")                                     # A
    change(bob, rev, "REQ-PLT-001", "FIXTURE v2")                                       # B, one more edit
    link = suspect(stack, rev, a)
    with psycopg.connect(database) as c:
        assert c.execute("SELECT changed_by::text FROM wp2.trace_item_change WHERE id = %s",
                         (link["suspect_change_id"],)).fetchone() == (bob.id,)          # the newest change is B's
    for who in (stack, bob):
        r = confirm(who, rev, link, 403)
        assert (r["code"], r["details"]) == ("APPROVAL_POLICY_VIOLATION", CHANGER_RULE), who.id
        r = who.call("DELETE", f"/revisions/{rev}/trace-links/{link['id']}", 403)
        assert (r["code"], r["details"]) == ("APPROVAL_POLICY_VIOLATION", CHANGER_RULE), who.id
    # written around the services: the database refuses A's confirmation and A's re-trace record
    for statement in (CONFIRM, RETRACE):
        assert refused_in_db(stack, statement, (stack.tenant, uuid.uuid4(), rev, link["id"], link["suspect_change_id"],
                                                stack.identity.user_id)) == "APPROVAL_POLICY_VIOLATION", statement
    assert suspect(stack, rev, a)["id"] == link["id"]
    confirm(carol, rev, link, 201)                                                      # independent: accepted
    change(bob, rev, "REQ-PLT-001", "FIXTURE v3")
    confirm(stack, rev, suspect(stack, rev, a), 201)            # A's change came before the last confirmation
    change(stack, rev, "REQ-PLT-001", "FIXTURE v4")
    change(bob, rev, "REQ-PLT-001", "FIXTURE v5")
    link = suspect(stack, rev, a)
    r = stack.call("DELETE", f"/revisions/{rev}/trace-links/{link['id']}", 403)
    assert r["details"] == CHANGER_RULE
    carol.call("DELETE", f"/revisions/{rev}/trace-links/{link['id']}", 204)
    assert stack.call("GET", f"/revisions/{rev}/trace-links", 200)["items"] == []


def test_tc_plt_571_a_child_draft_carries_the_changers_of_a_copied_suspect_link(stack, database):
    """REQ-PLT-545 (A-37, N-03): a link copied into a child draft names the parent's link (copied_from_link) and keeps
    every changer of the parent's window; a forged copy is refused; a new link of a writer without AUTHOR is refused
    in the database (A-38)."""
    roles(stack, stack.id, "AUTHOR", "REVIEWER")
    bob, carol = User(stack, "bob"), User(stack, "carol")
    roles(stack, bob.id, "AUTHOR", "REVIEWER")
    roles(stack, carol.id, "AUTHOR", "REVIEWER")
    rev = revision(stack, mode_b=True)
    a, b = requirement(stack, rev, "REQ-PLT-001"), requirement(stack, rev, "REQ-PLT-002")
    stack.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(a, b))
    change(stack, rev, "REQ-PLT-001", "FIXTURE v1")
    change(bob, rev, "REQ-PLT-001", "FIXTURE v2")
    parent_link = suspect(stack, rev, a)
    frozen_fixture(database, rev)
    child = stack.call("POST", f"/variants/{stack.variant}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    ids = {r["key"]: r["id"] for r in stack.call("GET", f"/revisions/{child}/requirements", 200)["items"]}
    link = suspect(stack, child, ids["REQ-PLT-001"])
    with psycopg.connect(database) as c:
        assert c.execute("SELECT copied_from_link::text FROM wp2.trace_link WHERE id = %s",
                         (link["id"],)).fetchone() == (parent_link["id"],)
    for who in (stack, bob):
        assert confirm(who, child, link, 403)["details"] == CHANGER_RULE, who.id
    assert refused_in_db(stack, CONFIRM, (stack.tenant, uuid.uuid4(), child, link["id"], link["suspect_change_id"],
                                          stack.identity.user_id)) == "APPROVAL_POLICY_VIOLATION"
    confirm(carol, child, link, 201)
    insert = ("INSERT INTO wp2.trace_link (tenant_id, id, design_revision_id, link_type, source_kind, source_id, "
              "target_kind, target_id, source_fingerprint, created_by, created_at, copied_from_link) "
              "VALUES (%s,%s,%s,'SATISFIED_BY',%s,%s,%s,%s,%s,%s,now(),%s)")
    member = User(stack, "member")
    roles(stack, member.id, "REVIEWER")                                         # a role, but not AUTHOR
    x, y = ids["REQ-PLT-002"], ids["REQ-PLT-001"]
    assert refused_in_db(stack, insert, (stack.tenant, uuid.uuid4(), child, REQ, x, REQ, y, "0" * 64,
                                         member.identity.user_id, None)) == "APPROVAL_POLICY_VIOLATION"     # A-38
    assert refused_in_db(stack, insert, (stack.tenant, uuid.uuid4(), child, REQ, x, REQ, y, "0" * 64,
                                         member.identity.user_id, parent_link["id"])) == "TRACE_LINK_IMMUTABLE"
    c, uow = module(stack)
    with c, uow as u:                                                           # an AUTHOR's link: accepted
        u.execute(insert, (stack.tenant, uuid.uuid4(), child, REQ, x, REQ, y, "0" * 64, stack.identity.user_id, None))


@pytest.fixture
def full(database):
    """``stack`` on an install with the knowledge packages published (structure, parameters, methods, components)."""
    s = Stack(database, uuid.uuid4().hex[:6])
    s.database = database
    s.id = str(s.identity.user_id)
    with psycopg.connect(s.dsn) as c:
        rbac.record_account_kind(c, s.tenant, s.identity.user_id, "PERSON")
        rbac.install_administrator(c, s.tenant, s.identity.user_id)
    s.deputy = User(s, "deputy")
    s.call("PUT", f"/memberships/{s.deputy.id}/roles", 200, json={"roles": ["ADMINISTRATOR"]})
    return s


def test_tc_plt_572_mode_b_every_content_write_route_of_every_module_needs_the_author_role(full):
    """REQ-PLT-515 (A-30, A-38; review R3 FND-023, probe R3-P6): in a Mode B revision a member without AUTHOR is
    refused every content write route of the other modules — structure, parameters, assignments, rule instances,
    analyses, allocations — through WP2's port; an AUTHOR writes; Mode A needs no role."""
    from .test_api import DCL, F_SW, V_LL, key, structure

    s = full
    roles(s, s.id, "AUTHOR")
    rev = revision(s, mode_b=True)
    structure(s, rev)                                                       # an AUTHOR builds the structure
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [V_LL, F_SW]})
    s.call("POST", f"/revisions/{rev}/envelopes", 201, json={"key": "ENV-A", "variables": {}, "named_points": {"OP1": {}}})
    with psycopg.connect(s.database) as c:
        (env,) = c.execute("SELECT id::text FROM wp3.operating_envelope WHERE design_revision_id = %s", (rev,)).fetchone()
    member = User(s, "member")
    roles(s, member.id, "REVIEWER")
    comp = str(uuid.uuid4())
    writes = (
        ("POST", "/system-root", {"json": {"root_type_key": "sys.product_root", "package_ref": "sys.roots@1.0.0"}}),
        ("POST", "/stages", {"headers": key(), "json": {"stage_path": "sys/dclink[2]", "topology": DCL,
                                                        "configuration": {}}}),
        ("POST", "/port-bindings", {"json": {"port_a": str(uuid.uuid4()), "port_b": str(uuid.uuid4())}}),
        ("POST", "/not-connected", {"json": {"terminal_path": "sys/inverter[1]/leg[A]/S_hi.TH_CASE",
                                             "reason": "FIXTURE"}}),
        ("POST", "/contexts", {"json": {"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"}}),
        ("PUT", "/parameters", {"json": {"values": [V_LL]}}),
        ("POST", "/envelopes", {"json": {"key": "ENV", "variables": {}, "named_points": {"P1": {}}}}),
        ("PUT", "/component-assignments", {"json": {"path": "sys/inverter[1]/leg[A]/S_hi", "component_revision_id": comp}}),
        ("DELETE", "/component-assignments?path=sys/inverter[1]/leg[A]/S_hi", {}),
        ("POST", "/rule-instances", {"json": {"stage_path": "sys/inverter[1]", "constraint_key": "TC-03"}}),
        ("DELETE", "/rule-instances?stage_path=sys/inverter[1]&constraint_key=TC-03", {}),
        ("PUT", "/analyses", {"json": {"analyses": []}}),
        ("POST", "/analyses:resolve", {"json": {"stage_path": "sys/inverter[1]", "analysis": "x"}}),
        ("POST", "/allocations", {"json": {"requirement": "REQ-PLT-001", "kind": "DIRECT", "stage_path": "sys/inverter[1]",
                                           "input_definition": "x", "input_bind": "self", "constraint_key": "TC-03"}}),
        ("DELETE", f"/allocations/{uuid.uuid4()}", {}),
    )
    for method, path, kw in writes:
        r = member.call(method, f"/revisions/{rev}{path}", 403, **kw)
        assert (r["code"], r["details"]) == ("APPROVAL_POLICY_VIOLATION", {"required_roles": ["AUTHOR"]}), (method, path)
    r = member.call("POST", f"/envelopes/{env}:generate", 403)
    assert (r["code"], r["details"]) == ("APPROVAL_POLICY_VIOLATION", {"required_roles": ["AUTHOR"]})
    rev_a = revision(s)                                                     # Mode A: the same member writes
    member.call("POST", f"/revisions/{rev_a}/system-root", 201,
                json={"root_type_key": "sys.product_root", "package_ref": "sys.roots@1.0.0"})


def test_tc_plt_573_mode_b_deleting_and_inserting_a_tag_again_needs_the_asil_record(stack, database):
    """REQ-PLT-531 (A-25; review R3 FND-025, probe R3-P3): written around the service, deleting a tag that carries an
    ASIL removes the ASIL and needs an APPROVER's record; a tag written again for an entity with recorded ASIL changes
    needs a record naming its ASIL; the cascade of deleting the entity needs none; Mode A has no rule."""
    roles(stack, stack.id, "AUTHOR")
    approver = User(stack, "approver")
    roles(stack, approver.id, "AUTHOR", "APPROVER")
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-PLT-001")
    tag(stack, rev, a, asil="ASIL_D")
    delete = "DELETE FROM wp2.work_product_tag WHERE design_revision_id = %s AND entity_id = %s"
    insert = ("INSERT INTO wp2.work_product_tag (tenant_id, design_revision_id, entity_id, entity_kind, v_stage, asil) "
              "VALUES (%s,%s,%s,%s,'V-REQ',%s)")
    assert refused_in_db(stack, delete, (rev, a)) == "APPROVAL_POLICY_VIOLATION"
    c, uow = module(stack)
    with c, pytest.raises(PortError) as e, uow as u:                        # delete and insert again: refused
        u.execute(delete, (rev, a))
        u.execute(insert, (stack.tenant, rev, a, REQ, "QM"))
    assert e.value.code == "APPROVAL_POLICY_VIOLATION"
    # the removal record of an AUTHOR without APPROVER is refused (A-25: removing an ASIL lowers it)
    assert refused_in_db(stack, TAG_CHANGE, (stack.tenant, uuid.uuid4(), rev, a, REQ, None,
                                             stack.identity.user_id)) == "APPROVAL_POLICY_VIOLATION"
    c, uow = module(stack)
    with c, uow as u:                                                       # the APPROVER removes it, with the record
        u.execute(TAG_CHANGE, (stack.tenant, uuid.uuid4(), rev, a, REQ, None, approver.identity.user_id))
        u.execute(delete, (rev, a))
    # the entity had recorded ASIL changes: a new tag row needs a record of its own transaction naming its ASIL
    assert refused_in_db(stack, insert, (stack.tenant, rev, a, REQ, "QM")) == "APPROVAL_POLICY_VIOLATION"
    c, uow = module(stack)
    with c, pytest.raises(PortError) as e, uow as u:
        u.execute(TAG_CHANGE, (stack.tenant, uuid.uuid4(), rev, a, REQ, "ASIL_B", stack.identity.user_id))
        u.execute(insert, (stack.tenant, rev, a, REQ, "QM"))                # the record names another ASIL
    assert e.value.code == "APPROVAL_POLICY_VIOLATION"
    c, uow = module(stack)
    with c, uow as u:
        u.execute(TAG_CHANGE, (stack.tenant, uuid.uuid4(), rev, a, REQ, "QM", stack.identity.user_id))
        u.execute(insert, (stack.tenant, rev, a, REQ, "QM"))
    assert board(stack, rev)["stages"][0]["items"][0]["asil"] == "QM"
    stack.call("DELETE", f"/revisions/{rev}/requirements/REQ-PLT-001", 204)   # the cascade from the entity: allowed
    rev_a = revision(stack)                                                 # Mode A: no rule
    x = requirement(stack, rev_a, "REQ-PLT-001")
    tag(stack, rev_a, x, asil="ASIL_D")
    c, uow = module(stack)
    with c, uow as u:
        u.execute(delete, (rev_a, x))
        u.execute(insert, (stack.tenant, rev_a, x, REQ, "QM"))


def test_tc_plt_574_database_rules_behind_the_service_refusals(stack, database):
    """Review R3 FND-024: the database rules that the services refuse first, written around them as the module role:
    the re-trace record needs AUTHOR and a person (A-30, A-26); a record of an earlier transaction does not license a
    delete (A-27); the A-26 role rule covers APPROVER and SAFETY_MANAGER; a tag change needs a record naming the new
    ASIL (A-25)."""
    roles(stack, stack.id, "AUTHOR")
    service = User(stack, "service", "SERVICE")
    roles(stack, service.id, "AUTHOR", "REVIEWER")                           # granted while the tenant is Mode A
    rev = revision(stack, mode_b=True)
    a, b, link = suspect_link(stack, rev)
    no_author, reviewer = User(stack, "no-author"), User(stack, "reviewer")
    roles(stack, no_author.id, "REVIEWER")
    roles(stack, reviewer.id, "AUTHOR", "REVIEWER")
    for who in (no_author, service):                                          # A-30, A-26
        assert refused_in_db(stack, RETRACE, (stack.tenant, uuid.uuid4(), rev, link["id"], link["suspect_change_id"],
                                              who.identity.user_id)) == "APPROVAL_POLICY_VIOLATION", who.id
    c, uow = module(stack)
    with c, uow as u:                       # a valid re-trace record, committed without the delete
        u.execute(RETRACE, (stack.tenant, uuid.uuid4(), rev, link["id"], link["suspect_change_id"],
                            reviewer.identity.user_id))
    assert refused_in_db(stack, "DELETE FROM wp2.trace_link WHERE id = %s", (link["id"],)) == "APPROVAL_POLICY_VIOLATION"
    for role in ("APPROVER", "SAFETY_MANAGER"):                               # A-26 in the role-change rule
        assert refused_in_db(stack, "INSERT INTO platform.role_change (tenant_id, id, user_id, changed_by, basis, "
                             "old_roles, new_roles, txid) VALUES (%s,%s,%s,%s,'MEMBER','{AUTHOR,REVIEWER}',%s,0)",
                             (stack.tenant, uuid.uuid4(), service.identity.user_id, stack.identity.user_id,
                              ["AUTHOR", role]), role="peep_identity") == "ROLE_CHANGE_REFUSED", role
    approver = User(stack, "approver")
    roles(stack, approver.id, "AUTHOR", "APPROVER")
    tag(stack, rev, a, asil="ASIL_D")
    c, uow = module(stack)
    with c, pytest.raises(PortError) as e, uow as u:                          # the record names ASIL_C, the tag QM
        u.execute(TAG_CHANGE, (stack.tenant, uuid.uuid4(), rev, a, REQ, "ASIL_C", approver.identity.user_id))
        u.execute("UPDATE wp2.work_product_tag SET asil = 'QM' WHERE design_revision_id = %s AND entity_id = %s", (rev, a))
    assert e.value.code == "APPROVAL_POLICY_VIOLATION"
    assert b


def test_tc_plt_575_a_non_person_never_sets_a_revision_profile_in_mode_b(stack, database):
    """REQ-PLT-542 (A-26; review R3 FND-024): an APPROVER account recorded as SERVICE (role granted while the tenant
    was Mode A) cannot set the profile of an UNKNOWN revision of a Mode B variant, through the route or written around
    it; a person APPROVER can."""
    service = User(stack, "service", "SERVICE")
    roles(stack, service.id, "APPROVER")
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    as_superuser(database, "UPDATE wp2.design_revision SET compliance_profile = NULL, asil_level = NULL WHERE id = %s",
                 (rev,))
    path = f"/revisions/{rev}/compliance-profile"
    body = {"compliance_profile": MODE_B, "asil_level": "ASIL_B", "rationale": "FIXTURE: set by the owner"}
    r = service.call("PUT", path, 403, json=body)
    assert (r["code"], r["details"]) == ("APPROVAL_POLICY_VIOLATION", PERSON_RULE)
    assert refused_in_db(stack, "INSERT INTO wp2.revision_profile_set (tenant_id, design_revision_id, compliance_profile, "
                         "asil_level, set_by, rationale) VALUES (%s,%s,%s,'ASIL_B',%s,'FIXTURE')",
                         (stack.tenant, rev, MODE_B, service.identity.user_id)) == "APPROVAL_POLICY_VIOLATION"
    approver = User(stack, "approver")
    roles(stack, approver.id, "APPROVER")
    assert approver.call("PUT", path, 200, json=body)["set_by"] == approver.id


def test_tc_plt_576_an_assumption_flagged_for_review_stays_flagged_in_a_seooc_child(stack, database):
    """REQ-PLT-545 (A-32, N-19; review R3 FND-024): a flagged assumption of use copied into the child of a revision
    whose variant is a SEooC again keeps its flag."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True, level="SEooC")
    a = requirement(stack, rev, "REQ-PLT-961")
    stack.call("POST", f"/revisions/{rev}/assumptions-of-use", 201,
               json={"key": "AOU-961", "requirement_id": a, "statement": "FIXTURE: the integrator limits the current"})
    frozen_fixture(database, rev)
    profile = f"/variants/{stack.variant}/compliance-profile"
    stack.call("PUT", profile, 200, json={"compliance_profile": MODE_B, "asil_level": "ASIL_D"})
    first = stack.call("POST", f"/variants/{stack.variant}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    assert [x["flagged_for_review"] for x in
            stack.call("GET", f"/revisions/{first}/assumptions-of-use", 200)["items"]] == [True]
    frozen_fixture(database, first)
    stack.call("PUT", profile, 200, json={"compliance_profile": MODE_B, "asil_level": "SEooC"})
    second = stack.call("POST", f"/variants/{stack.variant}/revisions", 201,
                        json={"parent_revision_id": first})["revision_id"]
    assert board(stack, second)["asil_level"] == "SEooC"
    assert [(x["key"], x["flagged_for_review"]) for x in
            stack.call("GET", f"/revisions/{second}/assumptions-of-use", 200)["items"]] == [("AOU-961", True)]


# ------------------------------------------------------------------ PH-05-TESTGAP (planted defects S12, S18 of R3)
def test_tc_plt_577_a_copied_link_repeats_a_link_of_the_parent_revision_only(stack, database):
    """REQ-PLT-545 (A-38, N-03; PH-05-TESTGAP, planted defect S12 of WP-05-001-CORE R3): written around the service, a
    copy in a child draft whose ``copied_from_link`` names a link of a revision that is not the parent — another
    revision, or the child itself — is refused, although its link type, writer and time equal that link's. The same
    row naming the parent's link is accepted, so the revision is the reason of the refusal."""
    roles(stack, stack.id, "AUTHOR", "REVIEWER")
    rev = revision(stack, mode_b=True)
    a, b = requirement(stack, rev, "REQ-PLT-001"), requirement(stack, rev, "REQ-PLT-002")
    parent_link = stack.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(a, b))
    frozen_fixture(database, rev)
    child = stack.call("POST", f"/variants/{stack.variant}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    other = revision(stack, mode_b=True)                                    # an unrelated Mode B revision, same writer
    p, q = requirement(stack, other, "REQ-PLT-001"), requirement(stack, other, "REQ-PLT-002")
    other_link = stack.call("POST", f"/revisions/{other}/trace-links", 201, json=link_body(p, q))
    ids = {r["key"]: r["id"] for r in stack.call("GET", f"/revisions/{child}/requirements", 200)["items"]}
    (child_link,) = stack.call("GET", f"/revisions/{child}/trace-links", 200)["items"]
    with psycopg.connect(database) as c:
        def origin(link_id):
            return c.execute("SELECT design_revision_id::text, link_type, created_by, created_at FROM wp2.trace_link "
                             "WHERE id = %s", (link_id,)).fetchone()
        sources = {name: (link_id, *origin(link_id)) for name, link_id in
                   (("parent", parent_link["id"]), ("other", other_link["id"]), ("child", child_link["id"]))}
    assert [sources[n][1] for n in ("parent", "other", "child")] == [rev, other, child]
    assert {(t, by) for _, _, t, by, _ in sources.values()} == {("DERIVES_FROM", stack.identity.user_id)}
    assert sources["child"][4] == sources["parent"][4]                     # the child's copy kept the parent's time
    insert = ("INSERT INTO wp2.trace_link (tenant_id, id, design_revision_id, link_type, source_kind, source_id, "
              "target_kind, target_id, source_fingerprint, created_by, created_at, copied_from_link) "
              "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)")
    x, y = ids["REQ-PLT-002"], ids["REQ-PLT-001"]                           # not the copied a → b of the child

    def forged(name):
        link_id, _, link_type, by, at = sources[name]
        return (stack.tenant, uuid.uuid4(), child, link_type, REQ, x, REQ, y, "0" * 64, by, at, link_id)

    for name in ("other", "child"):                                         # type, writer and time as the source's
        c, uow = module(stack)
        with c, pytest.raises(PortError) as e, uow as u:
            u.execute(insert, forged(name))
        assert e.value.code == "TRACE_LINK_IMMUTABLE", name
        assert "repeats a link of the parent revision" in e.value.message, name
    c, uow = module(stack)
    with c, uow as u:                                                       # the same row from the parent: accepted
        u.execute(insert, forged("parent"))


def test_tc_plt_579_a_copied_link_repeats_the_parent_links_type_writer_and_time(stack, database):
    """REQ-PLT-545 (A-38; task review PH-05-TESTGAP r1 PR-PH-05-TESTGAP-001, owner 2026-12-18 "add now"): a copy in a
    child draft that names a link of the parent revision is refused when it differs from that link in one condition
    only — its link type, its time, or its writer. The writer case is the one A-38 needs: a member without AUTHOR cannot
    write a Mode B link by naming a parent link as its source under their own name. The exact copy is accepted
    (``test_tc_plt_577_…``)."""
    from datetime import timedelta

    roles(stack, stack.id, "AUTHOR", "REVIEWER")
    rev = revision(stack, mode_b=True)
    a, b = requirement(stack, rev, "REQ-PLT-001"), requirement(stack, rev, "REQ-PLT-002")
    parent_link = stack.call("POST", f"/revisions/{rev}/trace-links", 201, json=link_body(a, b))
    frozen_fixture(database, rev)
    child = stack.call("POST", f"/variants/{stack.variant}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    ids = {r["key"]: r["id"] for r in stack.call("GET", f"/revisions/{child}/requirements", 200)["items"]}
    member = User(stack, "reviewer-only")
    roles(stack, member.id, "REVIEWER")                                     # no AUTHOR
    with psycopg.connect(database) as c:
        link_type, by, at = c.execute("SELECT link_type, created_by, created_at FROM wp2.trace_link WHERE id = %s",
                                      (parent_link["id"],)).fetchone()
    assert link_type == "DERIVES_FROM"
    insert = ("INSERT INTO wp2.trace_link (tenant_id, id, design_revision_id, link_type, source_kind, source_id, "
              "target_kind, target_id, source_fingerprint, created_by, created_at, copied_from_link) "
              "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)")
    x, y = ids["REQ-PLT-002"], ids["REQ-PLT-001"]

    def row(t=link_type, writer=by, when=at):
        return (stack.tenant, uuid.uuid4(), child, t, REQ, x, REQ, y, "0" * 64, writer, when, parent_link["id"])

    for name, forged in (("type", row(t="ALLOCATED_TO")), ("time", row(when=at + timedelta(seconds=1))),
                         ("earlier time", row(when=at - timedelta(microseconds=1))),          # review r3 009
                         ("writer", row(writer=uuid.UUID(member.id)))):
        c, uow = module(stack)
        with c, pytest.raises(PortError) as e, uow as u:
            u.execute(insert, forged)
        assert e.value.code == "TRACE_LINK_IMMUTABLE", name
        assert "repeats a link of the parent revision" in e.value.message, name


def test_tc_plt_578_mode_b_applying_a_selection_needs_the_author_role(full, monkeypatch):
    """REQ-PLT-515 (A-30, A-38; PH-05-TESTGAP, planted defect S18 of WP-05-001-CORE R3): in a Mode B revision a member
    without AUTHOR is refused ``POST /selections/{id}:apply`` and nothing is assigned; with AUTHOR the same apply
    succeeds. The design, library and candidates are the FIXTURE ones of the S3-SEL tests (``fixture_devices.json``,
    ``fixture_selection_variants.json``); only the draft of the reference design is made in a Mode B variant."""
    from . import test_s3plan_api
    from .test_s3comp_api import IGBT, SWITCHES
    from .test_s3sel_api import LSW150, load_variants, select, switch_design

    s = full
    roles(s, s.id, "AUTHOR")                                              # the stack builds the design in Mode B

    def mode_b_draft(st):
        rev = revision(st, mode_b=True)
        return st.variant, rev
    monkeypatch.setattr(test_s3plan_api, "draft", mode_b_draft)
    rev, ids = switch_design(s)
    assert board(s, rev)["compliance_profile"] == MODE_B
    var = load_variants(s, only=[LSW150])
    sel = select(s, rev, [ids[IGBT], var[LSW150]])
    member = User(s, "member")
    roles(s, member.id, "REVIEWER")                                       # a role, but not AUTHOR

    def apply(who, status):
        tag = who.client.get(f"/api/v1/revisions/{rev}").headers["ETag"]
        return who.call("POST", f"/selections/{sel['id']}:apply", status, headers={"If-Match": tag},
                        json={"component_revision_id": var[LSW150], "rationale": "FIXTURE: lowest loss"})

    def assigned():
        return {a["path"]: a["component_revision_id"]
                for a in s.call("GET", f"/revisions/{rev}/component-assignments", 200)["items"]}
    r = apply(member, 403)
    assert (r["code"], r["details"]) == ("APPROVAL_POLICY_VIOLATION", {"required_roles": ["AUTHOR"]})
    assert all(assigned()[p] == ids[IGBT] for p in SWITCHES)                # nothing was applied
    assert s.call("GET", f"/selections/{sel['id']}", 200)["applied"] is False
    roles(s, member.id, "AUTHOR", "REVIEWER")
    got = apply(member, 200)
    assert got["selection"]["applied"] is True
    assert {a["component_revision_id"] for a in got["assignments"]} == {var[LSW150]}
    assert all(assigned()[p] == var[LSW150] for p in SWITCHES)
