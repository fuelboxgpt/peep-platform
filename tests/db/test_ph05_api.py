"""PH-05 contract lock through HTTP: the variant's compliance profile (built) and the locked WT-1 routes (501 until
WT-1 builds them; the WT-2 standards routes are built, tests/db/test_wp05_002_standards_api.py). Task PH-05-CONTRACT; FIXTURE data only."""

import uuid

import pytest

from .api_support import Stack

pytestmark = pytest.mark.db


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def product(s: Stack) -> str:
    prj = s.call("POST", "/projects", 201, json={"project_code": f"P-{uuid.uuid4().hex[:6]}", "name": "FIXTURE project"})
    return s.call("POST", "/products", 201, json={"project_id": prj["project_id"], "product_code": "BMS",
                                                 "name": "FIXTURE"})["product_id"]


def test_a_new_variant_is_general_pe_unless_stated(stack):
    prd = product(stack)
    v = stack.call("POST", f"/products/{prd}/variants", 201, json={"variant_code": "UPS"})
    assert (v["compliance_profile"], v["asil_level"], v["profile_decision_ref"]) == ("GENERAL_PE", None, None)
    b = stack.call("POST", f"/products/{prd}/variants", 201,
                   json={"variant_code": "BMS", "compliance_profile": "AUTOMOTIVE_ISO26262_ASPICE", "asil_level": "SEooC"})
    assert stack.call("GET", f"/variants/{b['variant_id']}", 200)["asil_level"] == "SEooC"
    for body in ({"variant_code": "X1", "compliance_profile": "AUTOMOTIVE_ISO26262_ASPICE"},
                 {"variant_code": "X2", "asil_level": "ASIL_D"}):
        stack.call("POST", f"/products/{prd}/variants", 422, json=body)


def test_the_compliance_profile_changes_and_mode_b_to_a_needs_a_decision(stack):
    prd = product(stack)
    vid = stack.call("POST", f"/products/{prd}/variants", 201, json={"variant_code": "CHG"})["variant_id"]
    path = f"/variants/{vid}/compliance-profile"
    b = stack.call("PUT", path, 200, json={"compliance_profile": "AUTOMOTIVE_ISO26262_ASPICE", "asil_level": "ASIL_D"})
    assert (b["compliance_profile"], b["asil_level"]) == ("AUTOMOTIVE_ISO26262_ASPICE", "ASIL_D")
    refused = stack.call("PUT", path, 409, json={"compliance_profile": "GENERAL_PE"})
    assert refused["code"] == "COMPLIANCE_PROFILE_CHANGE_REFUSED"
    a = stack.call("PUT", path, 200, json={"compliance_profile": "GENERAL_PE", "decision_ref": "ADR-091"})
    assert (a["compliance_profile"], a["asil_level"], a["profile_decision_ref"]) == ("GENERAL_PE", None, "ADR-091")
    stack.call("PUT", path, 422, json={"compliance_profile": "GENERAL_PE", "decision_ref": "OI-001"})
    stack.call("PUT", f"/variants/{uuid.uuid4()}/compliance-profile", 404, json={"compliance_profile": "GENERAL_PE"})


@pytest.mark.parametrize("method, path, body", [
    ("GET", "/memberships", None),
    ("GET", "/revisions/{r}/trace-links", None),
    ("POST", "/revisions/{r}/trace-links", {"link_type": "DERIVES_FROM", "source_kind": "REQUIREMENT_REVISION",
                                            "source_id": str(uuid.UUID(int=1)), "target_kind": "REQUIREMENT_REVISION",
                                            "target_id": str(uuid.UUID(int=2))}),
    ("GET", "/revisions/{r}/vmodel", None),
    ("GET", "/revisions/{r}/reviews", None),
    ("GET", "/revisions/{r}/approvals", None),
    ("GET", "/revisions/{r}/assumptions-of-use", None),                      # A1, ADR-092 section 2.5
    ("PUT", "/revisions/{r}/compliance-profile", {"compliance_profile": "AUTOMOTIVE_ISO26262_ASPICE",   # A1, A-17
                                                  "asil_level": "SEooC", "rationale": "FIXTURE"}),
])
def test_locked_routes_answer_not_implemented_until_built(stack, method, path, body):
    p = stack.call(method, path.format(r=uuid.uuid4()), 501, json=body)
    assert p["code"] == "NOT_IMPLEMENTED"


# ------------------------------------------------------------------ A-06: RequirementOut.id (ADR-092 §2.6)
def test_requirement_out_carries_its_entity_id(stack, database):
    """RequirementOut.id is the platform.entity id of kind REQUIREMENT_REVISION in the requirement's revision, and every
    requirement route returns the same id (review REV-PH-05-CONTRACT-A1-R1 FND-006)."""
    import psycopg

    from .test_api import draft
    from .test_s2runa_api import REQ

    s = stack
    _, rev = draft(s)
    created = s.call("POST", f"/revisions/{rev}/requirements", 201, json=REQ)
    rid = str(uuid.UUID(created["id"]))
    got = s.call("GET", f"/revisions/{rev}/requirements/{REQ['key']}", 200)
    listed = s.call("GET", f"/revisions/{rev}/requirements", 200)["items"]
    body = {k: v for k, v in REQ.items() if k != "key"} | {"rationale": "FIXTURE change"}
    put = s.call("PUT", f"/revisions/{rev}/requirements/{REQ['key']}", 200, json=body)
    assert got["id"] == put["id"] == rid and [r["id"] for r in listed] == [rid]
    with psycopg.connect(database) as conn:                             # the superuser DSN of the test database
        row = conn.execute("SELECT kind, design_revision_id::text FROM platform.entity WHERE id = %s", (rid,)).fetchone()
    assert row == ("REQUIREMENT_REVISION", rev)
