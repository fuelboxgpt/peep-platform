"""WP-05-002-STANDARDS (PH-05 WT-2): standard packages published, listed, read and pinned, through HTTP and PostgreSQL.

The two shipped packages are used as they are (their content is sourced, not FIXTURE; see the packages'
``licence_note``); every changed copy made here is FIXTURE.
"""

import copy
import json
import uuid

import psycopg
import pytest

from peep.db.session import release_unit_of_work, unit_of_work
from peep.knowledge import standards
from peep.knowledge.loader import load_file
from peep.revision import lockfile
from peep.shared.actors import Actor, ActorKind
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

from .api_support import Stack, problem

pytestmark = pytest.mark.db

ISO = standards.STANDARDS_DIR / "iso26262.v2018.json"
ASPICE = standards.STANDARDS_DIR / "aspice.v4_1.json"


def publish(s: Stack):
    with psycopg.connect(s.dsn) as c:
        return standards.publish_shipped_standards(c, tenant_id=s.tenant, publisher=s.identity.user_id)


@pytest.fixture
def stack(database):
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    assert s.call("GET", "/standards", 200) == {"items": [], "next_cursor": None}      # nothing loaded: an empty list
    assert [p.action for p in publish(s)] == ["PUBLISHED", "PUBLISHED"]
    return s


def test_standard_packages_are_listed_read_and_tenant_isolated(stack, database):
    page = stack.call("GET", "/standards", 200)
    assert [(i["package_id"], i["version"], i["edition"]) for i in page["items"]] == [
        ("aspice", "1.0.0", "4.1"), ("iso26262", "1.0.0", "2018 (second edition)")]
    assert [i["content_hash"] for i in page["items"]] == [sha256_hex(load_file(ASPICE)), sha256_hex(load_file(ISO))]
    first = stack.call("GET", "/standards?limit=1", 200)
    assert [i["package_id"] for i in first["items"]] == ["aspice"] and first["next_cursor"]
    rest = stack.call("GET", f"/standards?limit=1&cursor={first['next_cursor']}", 200)
    assert [i["package_id"] for i in rest["items"]] == ["iso26262"] and rest["next_cursor"] is None

    iso = stack.call("GET", "/standards/iso26262/1.0.0", 200)
    assert iso["content_hash"] == page["items"][1]["content_hash"]
    assert {f["asil"]: (f["spfm_min_pct"], f["lfm_min_pct"], f["pmhf_max_fit"], f["verification"])
            for f in iso["fmeda_targets"]} == {"ASIL_B": (90, 60, 100, "OWNER_STATED"),
                                               "ASIL_C": (97, 80, 100, "OWNER_STATED"),
                                               "ASIL_D": (99, 90, 10, "OWNER_STATED")}
    assert iso["tailoring"] == [] and iso["work_products"] == []
    assert len(iso["clauses"]) == len(load_file(ISO)["clauses"]) and "5:8" in [c["clause_id"] for c in iso["clauses"]]

    asp = stack.call("GET", "/standards/aspice/1.0.0", 200)
    file = load_file(ASPICE)
    clause = {c["clause_id"]: c for c in asp["clauses"]}
    assert clause["SYS.2"]["work_products"] == [w["work_product_id"] for w in file["work_products"]
                                                if "SYS.2" in w["clause_refs"]] != []
    assert clause["SYS.2.BP1"]["work_products"] == [] and asp["fmeda_targets"] == []
    assert [(w["work_product_id"], w["process_group"]) for w in asp["work_products"]] == [
        (w["work_product_id"], w.get("process_group")) for w in file["work_products"]]

    problem(stack.client.get("/api/v1/standards/iso26262/9.9.9"), 404, "RESOURCE_NOT_FOUND")
    assert stack.client.get("/api/v1/standards/iec61508/1.0.0").status_code == 422     # not a standard package id
    other = Stack(database, uuid.uuid4().hex[:6], publish=False)
    assert other.call("GET", "/standards", 200)["items"] == []
    problem(other.client.get("/api/v1/standards/iso26262/1.0.0"), 404, "RESOURCE_NOT_FOUND")


def test_standard_publication_is_idempotent_immutable_and_checked(stack):
    assert [p.action for p in publish(stack)] == ["ALREADY_PUBLISHED", "ALREADY_PUBLISHED"]
    changed = copy.deepcopy(load_file(ISO))
    changed["title"] = "FIXTURE changed title"
    invalid = copy.deepcopy(load_file(ISO))
    invalid["version"] = "9.0.0"
    del invalid["clauses"][0]["source_ref"]
    with psycopg.connect(stack.dsn) as c:
        for pkg, code in ((changed, "PACKAGE_IMMUTABLE"), (invalid, "PACKAGE_SCHEMA_INVALID")):
            with pytest.raises(PortError) as e, unit_of_work(c, "peep_wp2", stack.tenant) as u:
                standards.publish_standard(u, pkg, publisher=stack.identity.user_id, tenant_id=stack.tenant)
            assert e.value.code == code
        with pytest.raises(PortError) as e, unit_of_work(c, "peep_wp3", stack.tenant) as u:
            standards.publish_standard(u, load_file(ISO), publisher=stack.identity.user_id, tenant_id=stack.tenant)
        assert e.value.code == "FORBIDDEN"
        with unit_of_work(c, "peep_wp2", stack.tenant) as u:
            rows = u.execute("SELECT package_id, version, package_type, scope, structure_hash FROM wp2.package_version "
                             "ORDER BY package_id").fetchall()
    assert rows == [("aspice", "1.0.0", "STANDARD", "TENANT", None), ("iso26262", "1.0.0", "STANDARD", "TENANT", None)]
    assert [p["package_type"] for p in stack.call("GET", "/packages", 200)["items"]] == ["STANDARD", "STANDARD"]


def test_standard_tenant_package_wins_over_a_system_package_of_the_same_id_and_version(stack, database):
    """FND-006 (N-30): a SYSTEM ``iso26262@1.0.0`` with other content (FIXTURE) does not hide the tenant's own."""
    system = copy.deepcopy(load_file(ISO))
    system["title"] = "FIXTURE system copy, other content"
    system_id = uuid.uuid4()
    with psycopg.connect(database) as c, release_unit_of_work(c) as u:
        u.execute("INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, "
                  "declared_change_class, content, content_hash, published_by) VALUES "
                  "(%s,'SYSTEM',NULL,'iso26262','1.0.0','STANDARD','MAJOR',%s,%s,%s)",
                  (system_id, json.dumps(system), sha256_hex(system), stack.identity.user_id))
    try:
        own_hash = sha256_hex(load_file(ISO))
        listed = {i["package_id"]: i for i in stack.call("GET", "/standards", 200)["items"]}
        assert listed["iso26262"]["content_hash"] == own_hash
        assert not listed["iso26262"]["title"].startswith("FIXTURE")
        assert stack.call("GET", "/standards/iso26262/1.0.0", 200)["content_hash"] == own_hash
        assert len([i for i in listed.values() if i["package_id"] == "iso26262"]) == 1
        other = Stack(database, uuid.uuid4().hex[:6], publish=False)        # another tenant sees the SYSTEM one
        assert other.call("GET", "/standards/iso26262/1.0.0", 200)["content_hash"] == sha256_hex(system)
    finally:                                  # the database is shared by the tests of this session
        with psycopg.connect(database, autocommit=True) as c:
            c.execute("ALTER TABLE wp2.package_version DISABLE TRIGGER USER")
            c.execute("DELETE FROM wp2.package_version WHERE id = %s", (system_id,))
            c.execute("ALTER TABLE wp2.package_version ENABLE TRIGGER USER")


def test_standard_package_is_pinned_in_lockfile_section_a_of_a_variant_revision(stack):
    """Variant pinning: ``resolve`` gives the package version, ``peep.revision.lockfile.pin_packages`` (WT-1 calls it
    for a Mode B variant) writes the section A pin with package_type STANDARD and the file's content hash."""
    prj = stack.call("POST", "/projects", 201, json={"project_code": f"P-{uuid.uuid4().hex[:6]}", "name": "FIXTURE"})
    prd = stack.call("POST", "/products", 201, json={"project_id": prj["project_id"], "product_code": "BMS",
                                                     "name": "FIXTURE"})["product_id"]
    var = stack.call("POST", f"/products/{prd}/variants", 201, json={
        "variant_code": "BMS", "compliance_profile": "AUTOMOTIVE_ISO26262_ASPICE", "asil_level": "ASIL_D"})["variant_id"]
    rev = uuid.UUID(stack.call("POST", f"/variants/{var}/revisions", 201, json={})["revision_id"])
    ctx = CallContext(actor=Actor(stack.identity.user_id, ActorKind.USER))
    with psycopg.connect(stack.dsn) as c:
        cat = standards.StandardCatalogueImpl(c, stack.tenant)
        refs = [cat.resolve(ctx, p, "1.0.0") for p in ("iso26262", "aspice")]
        with unit_of_work(c, "peep_wp2", stack.tenant) as u:
            for r in refs:
                assert lockfile.pin_packages(u, stack.tenant, rev, r.package_version_id) == [r.package_version_id]
            pins = u.execute("SELECT p.package_id, p.version, p.package_type, l.content_hash FROM wp2.lockfile_package_pin l "
                             "JOIN wp2.package_version p ON p.id = l.package_version_id WHERE l.design_revision_id = %s "
                             "AND p.package_type = 'STANDARD' ORDER BY p.package_id", (rev,)).fetchall()
    assert [(a, b, t, h.strip()) for a, b, t, h in pins] == [
        ("aspice", "1.0.0", "STANDARD", sha256_hex(load_file(ASPICE))),
        ("iso26262", "1.0.0", "STANDARD", sha256_hex(load_file(ISO)))]
