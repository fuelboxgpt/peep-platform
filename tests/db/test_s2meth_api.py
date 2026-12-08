"""S2-METH through HTTP against PostgreSQL: method catalogue, analysis plan, D.11.1 resolution, lockfile section C,
freeze check, copy (TASK_PACKET rev 0.2 acceptance 3; DR-055).

FIXTURE data only; expected values come from the shipped FIXTURE packages (topo.inverters@2.4.0, methods.modulation@1.0.0)
or from this test's own writes.
"""

import json
import uuid
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from .api_support import Stack, problem
from .test_api import DCL, F_S1, F_SW, V_LL, draft, element, key

pytestmark = pytest.mark.db
ROOT = Path(__file__).resolve().parents[2]
INV13 = "inv.vsi2l/3w@1.3.0"                    # topo.inverters@2.4.0: binding DC_LINK_MIN_VOLTAGE + TC-05
STAGE = "sys/inverter[1]"
KEY = f"{STAGE}::DC_LINK_MIN_VOLTAGE"


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def structure13(s: Stack, rev: str) -> None:
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=key(),
           json={"stage_path": STAGE, "topology": INV13, "configuration": F_S1})
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=key(),
           json={"stage_path": "sys/dclink[1]", "topology": DCL, "configuration": {}})
    s.call("POST", f"/revisions/{rev}/port-bindings", 201,
           json={"port_a": element(s, rev, "sys/dclink[1]:DC_2W")["id"],
                 "port_b": element(s, rev, f"{STAGE}:DC_IN")["id"]})


def ready13(s: Stack) -> tuple[str, str]:
    var, rev = draft(s)
    structure13(s, rev)
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [V_LL, F_SW]})
    s.call("POST", f"/revisions/{rev}/structure:validate", 200)
    return var, rev


def analyses(s: Stack, rev: str) -> dict[str, dict]:
    return {a["binding_key"]: a for a in s.call("GET", f"/revisions/{rev}/analyses", 200, params={"limit": 200})["items"]}


def plan(s: Stack, rev: str, *keys: str, status: int = 200, **kw):
    body = {"analyses": [{"stage_path": k.split("::")[0], "analysis": k.split("::")[1]} for k in keys]}
    return s.client.put(f"/api/v1/revisions/{rev}/analyses", json=body, **kw) if status != 200 else \
        s.call("PUT", f"/revisions/{rev}/analyses", 200, json=body)


def resolve(s: Stack, rev: str, k: str = KEY, **extra):
    sp, an = k.split("::")
    return s.client.post(f"/api/v1/revisions/{rev}/analyses:resolve", json={"stage_path": sp, "analysis": an, **extra})


def lockfile_validator() -> Draft202012Validator:
    res = []
    for f in sorted((ROOT / "contracts" / "schemas").rglob("*.schema.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        res.append((doc["$id"], Resource.from_contents(doc)))
    schema = json.loads((ROOT / "contracts" / "schemas" / "domain" / "lockfile.schema.json").read_text())
    return Draft202012Validator(schema, registry=Registry().with_resources(res))


# ------------------------------------------------------------------ catalogue
def test_method_catalogue_lists_the_shipped_method_with_fidelity_and_status(stack):
    items = stack.call("GET", "/methods", 200)["items"]
    m = next(x for x in items if x["method"] == "dc.min_voltage_2l")
    assert (m["version"], m["status"], m["fidelity"], m["kind"], m["object_type"]) == \
        ("1.0.0", "DRAFT", "L1", "SCALAR_EQUATION", "inv.vsi2l.stage")
    assert (m["package_id"], m["package_version"], m["fixture"]) == ("methods.modulation", "1.0.0", True)
    assert [i["name"] for i in m["inputs"]] == ["v_ll_req", "modulation", "headroom"] and len(m["method_hash"]) == 64


# ------------------------------------------------------------------ plan and resolution
def test_analyses_come_from_the_stage_topology(stack):
    s = stack
    _, rev = draft(s)
    assert analyses(s, rev) == {}                                            # nothing instantiated yet
    structure13(s, rev)
    a = analyses(s, rev)
    assert set(a) == {f"{STAGE}::{k}" for k in ("CONDUCTION_LOSS", "DC_LINK_MIN_VOLTAGE", "DC_LINK_RIPPLE_CURRENT",
                                                 "DEVICE_CURRENT_WAVEFORMS")}
    dc = a[KEY]
    assert (dc["topology"], dc["required"], dc["requested"], dc["resolution"]) == (INV13, False, False, None)
    assert dc["candidates"] == [{"method": "dc.min_voltage_2l", "version": "^1.0"}]


def test_plan_resolve_pins_section_c_and_freeze_passes(stack):
    s = stack
    var, rev = ready13(s)
    before = s.call("GET", f"/revisions/{rev}", 200)["version"]
    r = s.client.put(f"/api/v1/revisions/{rev}/analyses", json={"analyses": [{"stage_path": STAGE,
                                                                              "analysis": "DC_LINK_MIN_VOLTAGE"}]})
    assert r.status_code == 200 and r.headers["ETag"] == f'"rev-{before + 1}"'
    assert analyses(s, rev)[KEY]["requested"] is True
    r = resolve(s, rev)
    assert r.status_code == 200, r.text
    res = r.json()["resolution"]
    assert (res["method"], res["resolution_mode"], res["selected_by"]) == ("dc.min_voltage_2l@1.0.0", "FIXED_BY_TOPOLOGY", None)
    assert s.call("POST", f"/revisions/{rev}:submit", 200)["state"] == "IN_REVIEW"
    lf = s.call("GET", f"/revisions/{rev}/lockfile", 200)
    assert list(lockfile_validator().iter_errors(lf)) == []
    (c,) = lf["C"]
    m = next(x for x in s.call("GET", "/methods", 200)["items"] if x["method"] == "dc.min_voltage_2l")
    assert c == {"binding_key": KEY, "method": "dc.min_voltage_2l@1.0.0", "method_hash": m["method_hash"],
                 "method_package": {"package_id": "methods.modulation", "semver": "1.0.0"},
                 "resolution_mode": "FIXED_BY_TOPOLOGY"}
    a_refs = {(x["package_id"], x["version"]) for x in lf["A"]}
    assert {("methods.modulation", "1.0.0"), ("params.core", "1.1.0")} <= a_refs          # the method package closure
    ev = s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})
    assert ev["passed"] and ev["lockfile_hash"] == lf["header"]["lockfile_hash"]
    v = s.call("POST", f"/revisions/{rev}/lockfile:verify", 200)
    assert v["lockfile_hash_ok"] and v["content_hash_ok"] and v["mismatches"] == [], v
    # a copy carries the plan, the resolution and the section C pin
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    ca = analyses(s, child)[KEY]
    assert ca["requested"] and ca["resolution"]["method"] == "dc.min_voltage_2l@1.0.0"
    s.call("POST", f"/revisions/{child}:submit", 200)
    assert s.call("GET", f"/revisions/{child}/lockfile", 200)["C"] == [c]


def test_unresolved_analysis_blocks_the_freeze_with_method_binding_unresolved(stack):
    s = stack
    _, rev = ready13(s)
    plan(s, rev, KEY)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:freeze", headers=key(), json={"freeze_class": "WORKING"}),
                   409, "FREEZE_POLICY_UNMET")
    assert "METHOD_BINDING_UNRESOLVED" in json.dumps(body)


def test_empty_plan_keeps_section_c_empty_and_the_freeze_unchanged(stack):
    s = stack
    _, rev = ready13(s)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    assert s.call("GET", f"/revisions/{rev}/lockfile", 200)["C"] == []
    assert s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})["passed"]


def test_removing_an_analysis_drops_its_resolution_and_pin(stack):
    s = stack
    _, rev = ready13(s)
    plan(s, rev, KEY)
    assert resolve(s, rev).status_code == 200
    out = plan(s, rev)
    assert all(not a["requested"] and a["resolution"] is None for a in out["items"])
    s.call("POST", f"/revisions/{rev}:submit", 200)
    assert s.call("GET", f"/revisions/{rev}/lockfile", 200)["C"] == []


def test_resolution_refusals(stack):
    s = stack
    _, rev = ready13(s)
    problem(resolve(s, rev), 404, "RESOURCE_NOT_FOUND")                                     # not in the plan yet
    problem(plan(s, rev, "sys/nowhere[1]::DC_LINK_MIN_VOLTAGE", status=404), 404, "PATH_NOT_FOUND")
    problem(plan(s, rev, f"{STAGE}::NO_SUCH_ANALYSIS", status=404), 404, "RESOURCE_NOT_FOUND")
    plan(s, rev, KEY, f"{STAGE}::CONDUCTION_LOSS")
    body = problem(resolve(s, rev, f"{STAGE}::CONDUCTION_LOSS"), 409, "METHOD_BINDING_UNRESOLVED")   # capability only
    assert body["code"] == "METHOD_BINDING_UNRESOLVED"
    problem(resolve(s, rev, KEY, method="dc.min_voltage_3l@1.0.0"), 409, "METHOD_BINDING_UNRESOLVED")
    assert resolve(s, rev, KEY, method="dc.min_voltage_2l@1.0.0").status_code == 200        # naming the only one is fine


def test_plan_writes_need_a_draft_and_a_current_version(stack):
    s = stack
    _, rev = ready13(s)
    current = s.call("GET", f"/revisions/{rev}", 200)["version"]
    problem(plan(s, rev, KEY, status=409, headers={"If-Match": f'"rev-{current - 1}"'}), 409, "REVISION_CONFLICT")
    s.call("POST", f"/revisions/{rev}:submit", 200)
    problem(plan(s, rev, KEY, status=409), 409, "REVISION_NOT_EDITABLE")


def test_an_old_topology_revision_offers_no_dc_link_analysis(stack):
    s = stack
    _, rev = draft(s)
    from .test_api import structure
    structure(s, rev)                                                       # inv.vsi2l/3w@1.2.0 (topo.inverters@2.3.0)
    assert KEY not in analyses(s, rev)


# ------------------------------------------------------------------ AUTO_SINGLE_CANDIDATE and ENGINEER_SELECTED
def _publish_multi_candidate_fixtures(s: Stack) -> str:
    """A FIXTURE tenant method (same kernel, other key) and a FIXTURE topology revision 1.9.0 whose bindings give one
    analysis with two method candidates and one with a method plus a capability candidate."""
    import copy

    import psycopg

    from peep.db.session import unit_of_work
    from peep.knowledge.loader import load_file, publish_package

    from .api_support import FIX
    meth = copy.deepcopy(load_file(FIX / "methods.modulation@1.0.0.json"))
    meth["package"], meth["label"] = "test.methods_alt", "FIXTURE test package (S2-METH multi-candidate tests)"
    meth["methods"][0]["method"] = "test.dc_min_voltage_alt"
    topo = copy.deepcopy(load_file(FIX / "topo.inverters@2.4.0.json"))
    topo["version"], topo["label"] = "2.9.0", "FIXTURE test package (S2-METH multi-candidate tests)"
    t = topo["topologies"][0]
    t["revision"] = "1.9.0"
    t["method_bindings"] = [
        {"analysis": "DC_LINK_MIN_VOLTAGE", "required": False,
         "candidates": [{"method": "dc.min_voltage_2l", "version": "^1.0"}, {"method": "test.dc_min_voltage_alt"}]},
        {"analysis": "DC_LINK_MIN_VOLTAGE_AUTO", "required": False,
         "candidates": [{"method": "dc.min_voltage_2l", "version": "^1.0"}, {"capability": "loss.conduction"}]}]
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        for pkg in (meth, topo):
            publish_package(u, pkg, publisher=s.identity.user_id, tenant_id=s.tenant)
    return "inv.vsi2l/3w@1.9.0"


def test_auto_single_candidate_and_engineer_selection(stack):
    s = stack
    ref = _publish_multi_candidate_fixtures(s)
    _, rev = draft(s)
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=key(),
           json={"stage_path": STAGE, "topology": ref, "configuration": F_S1})
    auto, multi = f"{STAGE}::DC_LINK_MIN_VOLTAGE_AUTO", KEY
    plan(s, rev, auto, multi)
    r = resolve(s, rev, auto)
    assert r.status_code == 200, r.text
    assert r.json()["resolution"]["resolution_mode"] == "AUTO_SINGLE_CANDIDATE"
    body = problem(resolve(s, rev, multi), 409, "METHOD_BINDING_UNRESOLVED")        # two candidates, no selection
    assert "2 candidates" in body["detail"]
    r = resolve(s, rev, multi, method="test.dc_min_voltage_alt@1.0.0")
    assert r.status_code == 200, r.text
    res = r.json()["resolution"]
    assert (res["method"], res["resolution_mode"]) == ("test.dc_min_voltage_alt@1.0.0", "ENGINEER_SELECTED")
    assert res["selected_by"] == str(s.identity.user_id)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    modes = {c["binding_key"]: c["resolution_mode"] for c in s.call("GET", f"/revisions/{rev}/lockfile", 200)["C"]}
    assert modes == {auto: "AUTO_SINGLE_CANDIDATE", multi: "ENGINEER_SELECTED"}


# ------------------------------------------------------------------ review r1 gaps (PR-S2METH-007, -001)
def _resolved(s: Stack) -> tuple[str, str]:
    var, rev = ready13(s)
    plan(s, rev, KEY)
    assert resolve(s, rev).status_code == 200
    return var, rev


def _denied(sql, role, tenant, statement) -> None:
    """The statement must fail with a permission error, nothing else (review PR-S2METH-015)."""
    import psycopg

    from peep.shared.errors import PortError
    with pytest.raises((psycopg.errors.InsufficientPrivilege, PortError)) as e:
        sql(role, tenant, statement, fetch=statement.startswith("SELECT"))
    text = str(e.value).lower()
    assert isinstance(e.value, psycopg.errors.InsufficientPrivilege) or "permission denied" in text, text


@pytest.mark.parametrize("role", ["peep_wp2", "peep_wp3", "peep_wp4a", "peep_ai"])
def test_only_wp5_reads_and_writes_its_plan_tables(stack, sql, role):
    _resolved(stack)
    for table in ("wp5.analysis_request", "wp5.method_resolution"):
        _denied(sql, role, stack.tenant, f"SELECT count(*) FROM {table}")
        _denied(sql, role, stack.tenant, f"DELETE FROM {table}")
    _denied(sql, role, stack.tenant, "INSERT INTO wp5.analysis_request (tenant_id, id, design_revision_id, stage_path, "
                                     "analysis_key) VALUES (gen_random_uuid(), gen_random_uuid(), gen_random_uuid(), 'x', 'X')")
    assert sql("peep_wp5", stack.tenant, "SELECT count(*) FROM wp5.method_resolution", fetch=True)[0][0] == 1


@pytest.mark.parametrize("role", ["peep_wp3", "peep_wp4a", "peep_wp5", "peep_ai"])
def test_only_wp2_reads_and_writes_section_c(stack, sql, role):
    _resolved(stack)
    _denied(sql, role, stack.tenant, "SELECT count(*) FROM wp2.lockfile_method_pin")
    _denied(sql, role, stack.tenant, "DELETE FROM wp2.lockfile_method_pin")
    _denied(sql, role, stack.tenant, "UPDATE wp2.lockfile_method_pin SET resolution_mode = 'ENGINEER_SELECTED'")
    assert sql("peep_wp2", stack.tenant, "SELECT count(*) FROM wp2.lockfile_method_pin", fetch=True)[0][0] == 1


def test_lockfile_hash_covers_section_c(stack):
    """Same header, C filled vs C emptied: the hash must differ (review PR-S2METH-012: generated_at alone differs
    between two submits, so comparing two submits would pass even if C were not hashed)."""
    from peep.revision.lockfile import lockfile_hash
    s = stack
    _, rev = _resolved(s)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    doc = s.call("GET", f"/revisions/{rev}/lockfile", 200)
    header, body = doc["header"], {k: doc[k] for k in ("A", "B", "C", "D", "E")}      # E since S2-REL (DR-062)
    assert body["C"] and lockfile_hash(header, body) == header["lockfile_hash"]
    assert lockfile_hash(header, {**body, "C": []}) != header["lockfile_hash"]
    e = {**body["E"], "python": "0.0"}                                                 # and E is hashed too
    assert lockfile_hash(header, {**body, "E": e}) != header["lockfile_hash"]


def test_resolving_again_replaces_the_resolution_and_pin(stack):
    s = stack
    _, rev = _resolved(s)
    assert resolve(s, rev).status_code == 200
    s.call("POST", f"/revisions/{rev}:submit", 200)
    assert [c["binding_key"] for c in s.call("GET", f"/revisions/{rev}/lockfile", 200)["C"]] == [KEY]


def test_resolve_needs_a_draft(stack):
    s = stack
    _, rev = ready13(s)
    plan(s, rev, KEY)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    problem(resolve(s, rev), 409, "REVISION_NOT_EDITABLE")


def test_freeze_refuses_a_section_c_that_differs_from_the_resolutions(stack, sql):
    s = stack
    _, rev = _resolved(s)
    sql("peep_wp2", s.tenant, "DELETE FROM wp2.lockfile_method_pin WHERE design_revision_id = %s", (rev,))
    s.call("POST", f"/revisions/{rev}:submit", 200)
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:freeze", headers=key(), json={"freeze_class": "WORKING"}),
                   409, "FREEZE_POLICY_UNMET")
    assert "section C differs" in json.dumps(body)


def test_freeze_refuses_a_changed_kernel_file(stack, monkeypatch):
    from peep.analysis import revision_port
    s = stack
    _, rev = _resolved(s)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    monkeypatch.setattr(revision_port, "verify_kernel", lambda impl: f"kernel file of {impl['entry']} changed")
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:freeze", headers=key(), json={"freeze_class": "WORKING"}),
                   409, "FREEZE_POLICY_UNMET")
    assert "kernel file" in json.dumps(body)


def test_a_method_version_is_defined_by_one_package_only(stack):
    import copy

    import psycopg

    from peep.db.session import unit_of_work
    from peep.knowledge.loader import load_file, publish_package
    from peep.shared.errors import PortError

    from .api_support import FIX
    again = copy.deepcopy(load_file(FIX / "methods.modulation@1.0.0.json"))
    again["version"] = "1.0.1"                                   # a later package carrying the same method version
    with psycopg.connect(stack.dsn) as c, pytest.raises(PortError) as e, unit_of_work(c, "peep_wp2", stack.tenant) as u:
        publish_package(u, again, publisher=stack.identity.user_id, tenant_id=stack.tenant)
    assert e.value.code == "PACKAGE_SCHEMA_INVALID" and "already defined" in e.value.message


def test_a_bad_candidate_range_is_refused_at_load():
    import copy

    from peep.knowledge.loader import load_file, semantic_errors

    from .api_support import FIX
    topo = copy.deepcopy(load_file(FIX / "topo.inverters@2.4.0.json"))
    topo["topologies"][0]["method_bindings"][-1]["candidates"][0]["version"] = "1.0"
    assert any("is not a version range" in msg for _, msg in semantic_errors(topo, {}))


def test_a_tenant_and_a_system_method_with_different_content_are_both_withheld(stack, database):
    """Order the publication-time check cannot see (TENANT first, SYSTEM later, review PR-S2METH-013): neither copy is
    offered, so the tenant's method never silently hides the SYSTEM one (S2M-N-19)."""
    import copy

    import psycopg

    from peep.db.session import release_unit_of_work, unit_of_work
    from peep.knowledge.loader import load_file, publish_package
    from peep.shared.errors import PortError

    from .api_support import FIX
    s = stack
    base = load_file(FIX / "methods.modulation@1.0.0.json")
    tenant_pkg, system_pkg = copy.deepcopy(base), copy.deepcopy(base)
    for pkg, name, note in ((tenant_pkg, "test.conflict_tenant", "tenant copy"), (system_pkg, "test.conflict_system", "system copy")):
        pkg["package"], pkg["label"] = name, f"FIXTURE test package ({note}, S2-METH PR-S2METH-013)"
        pkg["methods"][0]["method"] = "test.x_first"
        pkg["methods"][0]["assumptions"] = [f"FIXTURE {note}"]
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        publish_package(u, tenant_pkg, publisher=s.identity.user_id, tenant_id=s.tenant)
    with psycopg.connect(database, autocommit=True) as c:
        try:
            with release_unit_of_work(c) as u:
                publish_package(u, load_file(FIX / "params.core@1.1.0.json"), publisher=s.identity.user_id,
                                tenant_id=None, system=True)
        except PortError as e:
            assert e.code == "PACKAGE_IMMUTABLE", e                       # already SYSTEM from another test
        with release_unit_of_work(c) as u:
            publish_package(u, system_pkg, publisher=s.identity.user_id, tenant_id=None, system=True)
    listed = [m["method"] for m in s.call("GET", "/methods", 200, params={"limit": 200})["items"]]
    assert "test.x_first" not in listed and "dc.min_voltage_2l" in listed
