"""UI-01b API reads through HTTP against PostgreSQL (TASK_PACKET rev 0.3 §3: N-113, N-114, N-119, N-120, N-121).

FIXTURE data only; every expected value below comes from the shipped FIXTURE packages or from this test's own writes.
"""

import json
import uuid
from pathlib import Path

import psycopg
import pytest

from .api_support import Stack, problem
from .test_api import F_SW, V_LL, draft, ready_draft, structure

pytestmark = pytest.mark.db
ROOT = Path(__file__).resolve().parents[2]
ORACLE = json.loads((ROOT / "contracts" / "fixtures" / "s1_inv_vsi2l_3w_oracle.json").read_text())


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def all_items(s: Stack, path: str, **params) -> list[dict]:
    out, cursor = [], None
    while True:
        q = {"limit": 7, **params, **({"cursor": cursor} if cursor else {})}   # params may override the page size
        page = s.call("GET", path, 200, params=q)
        out += page["items"]
        cursor = page["next_cursor"]
        if not cursor:
            return out


# ------------------------------------------------------------------ N-119 element list with path and type
def test_element_list_carries_path_and_type(stack):
    s = stack
    _, rev = draft(s)
    assert all_items(s, f"/revisions/{rev}/elements") == []
    structure(s, rev)
    items = all_items(s, f"/revisions/{rev}/elements")
    by_path = {x["path"]: x for x in items}
    assert by_path["sys"]["type_key"] == "sys.product_root" and by_path["sys"]["topology"] is None
    assert by_path["sys/inverter[1]"]["type_key"] == "inv.vsi2l.stage"
    assert by_path["sys/inverter[1]"]["topology"] == "inv.vsi2l/3w@1.2.0"
    assert by_path["sys/inverter[1]:AC_OUT"]["kind"] == "PORT_INSTANCE" and by_path["sys/inverter[1]:AC_OUT"]["type_key"] == "AC_3PH_3W"
    nets = [x for x in items if x["kind"] == "NET_INSTANCE"]
    assert nets and all(x["path"] and x["type_key"] for x in nets)
    merged = [x for x in nets if x["merged_into"]]
    assert merged and all(any(n["id"] == m["merged_into"] for n in nets) for m in merged)   # the binding merged nets
    # the same elements, in the same order, as the plain bindable list (kind, id): the fields are added, nothing changed
    ids = [(x["kind"], x["id"]) for x in items]
    assert ids == sorted(ids)
    objects = [x for x in items if x["kind"] == "DESIGN_OBJECT"]
    assert len([o for o in objects if o["path"].startswith("sys/inverter[1]")]) == ORACLE["counts"]["design_objects"]
    inv_ports = [x for x in items if x["kind"] == "PORT_INSTANCE" and x["path"].startswith("sys/inverter[1]:")]   # stage ports
    assert len(inv_ports) == ORACLE["counts"]["ports"]
    only_ports = all_items(s, f"/revisions/{rev}/elements", kind="PORT_INSTANCE")
    assert {x["kind"] for x in only_ports} == {"PORT_INSTANCE"} and all(x["path"] for x in only_ports)
    # the resolve form (?path=) is unchanged
    one = s.call("GET", f"/revisions/{rev}/elements", 200, params={"path": "sys/inverter[1]:AC_OUT"})["items"]
    assert one == [{"path": "sys/inverter[1]:AC_OUT", "kind": "PORT_INSTANCE", "id": by_path["sys/inverter[1]:AC_OUT"]["id"],
                    "type_key": None, "topology": None, "merged_into": None}]


def test_element_list_of_unknown_revision_is_not_found(database):
    a, b = Stack(database, "A" + uuid.uuid4().hex[:4]), Stack(database, "B" + uuid.uuid4().hex[:4], publish=False)
    _, rev = draft(a)
    problem(b.client.get(f"/api/v1/revisions/{rev}/elements"), 404, "REVISION_NOT_FOUND")
    problem(b.client.get(f"/api/v1/revisions/{rev}/contexts"), 404, "REVISION_NOT_FOUND")
    problem(b.client.get(f"/api/v1/revisions/{rev}/parameters"), 404, "REVISION_NOT_FOUND")
    # B published no packages: A's tenant packages are invisible to it (other tests may publish SYSTEM packages,
    # which every tenant sees, so the lists need not be empty)
    assert "inv.vsi2l/3w@1.2.0" not in {t["ref"] for t in all_items(b, "/topologies")}
    assert "inv.vsi2l/3w@1.3.0" in {t["ref"] for t in all_items(a, "/topologies")}   # A sees its own (PR-S2METH-017)
    # B sees exactly what another tenant without packages sees (only SYSTEM copies, published by other tests)
    c = Stack(database, "C" + uuid.uuid4().hex[:4], publish=False)
    assert all_items(b, "/parameter-definitions") == all_items(c, "/parameter-definitions")


# ------------------------------------------------------------------ N-113 contexts, N-114 parameter values
def test_contexts_and_parameter_values(stack):
    s = stack
    _, rev = draft(s)
    assert all_items(s, f"/revisions/{rev}/contexts") == []
    structure(s, rev)
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("POST", f"/revisions/{rev}/envelopes", 201, json={"key": "ENV-FIXTURE", "variables": {}, "named_points": {"OP1": {}, "OP2": {}}})
    ctxs = all_items(s, f"/revisions/{rev}/contexts")
    assert [c["key"] for c in ctxs] == ["DESIGN_WIDE", "ENV-FIXTURE/OP1", "ENV-FIXTURE/OP2"]
    assert ctxs[1]["context_type"] == "OPERATING_POINT" and ctxs[1]["envelope_key"] == "ENV-FIXTURE"
    unknown = {**F_SW, "status": "UNKNOWN", "missing_data_reason": "FIXTURE: not decided"}
    unknown.pop("value")
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [V_LL, unknown]})
    rows = all_items(s, f"/revisions/{rev}/parameters", context="DESIGN_WIDE")
    by_def = {r["definition"]: r for r in rows}
    v = by_def["port.ac_3ph.v_ll_rms"]
    assert v["path"] == "sys/inverter[1]:AC_OUT" and v["value"] == {"form": "SCALAR", "value": 415.0, "lo": None, "hi": None, "unit": "V"}
    assert (v["status"], v["source_ref"], v["context"], v["behaviour"]) == ("SPECIFIED", "SRC WP3 §3.1", "DESIGN_WIDE", "INPUT")
    f = by_def["inv.vsi2l.stage.f_sw"]
    assert f["status"] == "UNKNOWN" and f["value"] is None and f["missing_data_reason"] == "FIXTURE: not decided"   # never 0
    assert all_items(s, f"/revisions/{rev}/parameters", context="ENV-FIXTURE/OP1") == []
    assert len(all_items(s, f"/revisions/{rev}/parameters")) == 2
    problem(s.client.get(f"/api/v1/revisions/{rev}/parameters", params={"context": "NO-SUCH"}), 422, "CONTEXT_UNDEFINED")


# ------------------------------------------------------------------ N-120 topologies, N-121 definitions
def test_topology_list_from_the_loaded_packages_only(stack):
    s = stack
    page = s.call("GET", "/topologies", 200, params={"limit": 200})
    by_ref = {t["ref"]: t for t in page["items"]}
    assert {"inv.vsi2l/3w@1.2.0", "dcl/2w@1.0.0"} <= set(by_ref)       # other tests may add SYSTEM packages
    inv = by_ref["inv.vsi2l/3w@1.2.0"]
    assert (inv["root_type"], inv["package_ref"], inv["conversion_function"], inv["level_count"]) == \
        ("inv.vsi2l.stage", "topo.inverters@2.3.0", "DC_AC", 2)
    assert inv["fixture"] is True and "FIXTURE" in inv["label"]
    assert inv["index_domains"] == [{"key": "PHASE", "default_values": ["A", "B", "C"]}]      # topo.cells default
    # the option the cells' applicability reads, with the one literal the package names (not a full value list)
    assert inv["config_options"] == [{"name": "reverse_path_impl", "values_named": ["DISCRETE"]}]
    assert by_ref["dcl/2w@1.0.0"]["index_domains"] == [] and by_ref["dcl/2w@1.0.0"]["config_options"] == []
    assert any(r["key"] == "sys.product_root" and r["package_ref"] == "sys.roots@1.0.0" for r in page["system_root_types"])
    assert not any(r["key"] in ("inv.vsi2l.stage", "dcl.2w.stage") for r in page["system_root_types"])   # topology roots are not
    # S4-TOPO CI fix (option 1): a cell type is a slot child in every package version that carries it, so the copy in
    # topo.cells 1.5.0 is not offered; with the shipped set the product root is the only system root
    assert not any(r["key"].startswith(("cell.", "pos.")) for r in page["system_root_types"]), page["system_root_types"]
    assert [(r["key"], r["package_ref"]) for r in page["system_root_types"]] == [("sys.product_root", "sys.roots@1.0.0")]


def test_a_topology_from_the_list_instantiates_as_listed(stack):
    s = stack
    _, rev = draft(s)
    page = s.call("GET", "/topologies", 200, params={"limit": 200})
    root = next(r for r in page["system_root_types"] if r["package_ref"] == "sys.roots@1.0.0")
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": root["key"], "package_ref": root["package_ref"]})
    inv = next(t for t in page["items"] if t["ref"] == "inv.vsi2l/3w@1.2.0")
    cfg = {d["key"]: d["default_values"] for d in inv["index_domains"]} | {"reverse_path_impl": "CO_PACKED_DIODE"}
    r = s.call("POST", f"/revisions/{rev}/stages", 201, headers={"Idempotency-Key": uuid.uuid4().hex},
               json={"stage_path": "sys/inverter[1]", "topology": inv["ref"], "configuration": cfg})
    assert r["topology_revision"] == inv["ref"]


def test_parameter_definitions_from_the_loaded_packages(stack):
    s = stack
    defs = [d for d in all_items(s, "/parameter-definitions")
            if d["package_id"] == "params.core" and d["package_version"] == "1.0.0"]   # 1.1.0 is shipped too (S2-METH)
    fix = json.loads((ROOT / "packages" / "fixtures" / "params.core@1.0.0.json").read_text())["definitions"]
    assert sorted(d["key"] for d in defs) == sorted(d["key"] for d in fix)
    v = next(d for d in defs if d["key"] == "port.ac_3ph.v_ll_rms")
    src = next(d for d in fix if d["key"] == "port.ac_3ph.v_ll_rms")
    assert (v["bindable_kind"], v["applies_to"], v["unit"], v["value_forms"], v["contexts"], v["behaviour"], v["configurability"]) == \
        (src["bindable_kind"], src["applies_to"], src["unit"], src["value_forms"], src["contexts"], src["behaviour"], src["configurability"])
    assert (v["package_id"], v["package_version"], v["source"]) == ("params.core", "1.0.0", src["source"])


def test_reads_change_no_version(stack):
    s = stack
    _, rev = ready_draft(s)
    before = s.call("GET", f"/revisions/{rev}", 200)["version"]
    for path in (f"/revisions/{rev}/elements", f"/revisions/{rev}/contexts", f"/revisions/{rev}/parameters",
                 "/topologies", "/parameter-definitions"):
        s.call("GET", path, 200)
    assert s.call("GET", f"/revisions/{rev}", 200)["version"] == before


# ------------------------------------------------------------------ N-122 stages with their F.11 counts
def test_stage_list_with_f11_counts(stack):
    s = stack
    var, rev = draft(s)
    assert s.call("GET", f"/revisions/{rev}/stages", 200)["items"] == []
    structure(s, rev)
    stages = all_items(s, f"/revisions/{rev}/stages")
    assert [x["stage_path"] for x in stages] == ["sys/dclink[1]", "sys/inverter[1]"]
    inv = stages[1]
    assert inv["topology_revision"] == "inv.vsi2l/3w@1.2.0" and inv["outcome"] == "INSTANTIATED"
    assert inv["counts"] == ORACLE["counts"]                       # 10/56/5+12/50/6/8 (F.11), as recorded at instantiation
    # a design started from a frozen one carries its stage records (copied with the revision)
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [V_LL, F_SW]})
    s.call("POST", f"/revisions/{rev}/structure:validate", 200)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    s.call("POST", f"/revisions/{rev}:freeze", 200, headers={"Idempotency-Key": uuid.uuid4().hex}, json={"freeze_class": "WORKING"})
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    assert [x["counts"] for x in all_items(s, f"/revisions/{child}/stages")] == [x["counts"] for x in stages]


def test_stage_list_of_another_tenant_is_not_found(database):
    a, b = Stack(database, "A" + uuid.uuid4().hex[:4]), Stack(database, "B" + uuid.uuid4().hex[:4], publish=False)
    _, rev = draft(a)
    problem(b.client.get(f"/api/v1/revisions/{rev}/stages"), 404, "REVISION_NOT_FOUND")


# ------------------------------------------------------------------ PR-UI01B-002: tenant copy and SYSTEM copy listed once
def test_tenant_and_system_copies_are_listed_once_and_page_fully(stack, database):
    from peep.db.session import release_unit_of_work
    from peep.knowledge.loader import load_file, publish_package
    from peep.shared.errors import PortError

    from .api_support import FIX, PACKAGES
    s = stack
    with psycopg.connect(database, autocommit=True) as c:          # SYSTEM copies of the same packages (if not yet there)
        for p in PACKAGES:
            try:
                with release_unit_of_work(c) as u:
                    publish_package(u, load_file(FIX / f"{p}.json"), publisher=s.identity.user_id, tenant_id=None, system=True)
            except PortError as e:
                assert e.code == "PACKAGE_IMMUTABLE", e                    # already published as SYSTEM by another test
    refs = [t["ref"] for t in all_items(s, "/topologies")]           # pages of 7 (all_items) and of 1
    assert len(refs) == len(set(refs)) and refs.count("inv.vsi2l/3w@1.2.0") == 1
    one = all_items(s, "/topologies", limit=1)
    assert [t["ref"] for t in one] == refs
    # Page size 3 (was 1, 18 Dec 2026): one request per definition grew past the 300 s CI limit as packages were added
    # (203 s → 279 s → timeout). Size 3 still crosses many page boundaries and differs from the default 7.
    defs = all_items(s, "/parameter-definitions", limit=3)
    keys = [(d["key"], d["package_id"], d["package_version"]) for d in defs]
    assert len(keys) == len(set(keys)) and keys == [(d["key"], d["package_id"], d["package_version"])
                                                    for d in all_items(s, "/parameter-definitions")]
    roots = s.call("GET", "/topologies", 200, params={"limit": 200})["system_root_types"]
    assert [(r["key"], r["package_ref"]) for r in roots].count(("sys.product_root", "sys.roots@1.0.0")) == 1


def test_undetermined_attempt_is_listed_as_not_built_without_counts(stack):
    # PR-UI01B-013: an attempt with an undecided option builds nothing (S1 §4.2); its counts are absent, not 0
    s = stack
    _, rev = draft(s)
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root", "package_ref": "sys.roots@1.0.0"})
    body = {"stage_path": "sys/inverter[1]", "topology": "inv.vsi2l/3w@1.2.0", "configuration": {"PHASE": ["A", "B", "C"]}}
    first = s.call("POST", f"/revisions/{rev}/stages", 201, headers={"Idempotency-Key": uuid.uuid4().hex}, json=body)
    assert first["outcome"] == "UNDETERMINED"
    body["configuration"]["reverse_path_impl"] = "CO_PACKED_DIODE"
    s.call("POST", f"/revisions/{rev}/stages", 201, headers={"Idempotency-Key": uuid.uuid4().hex}, json=body)
    rows = all_items(s, f"/revisions/{rev}/stages")
    assert [(r["stage_path"], r["outcome"]) for r in rows] == [("sys/inverter[1]", "INSTANTIATED"), ("sys/inverter[1]", "UNDETERMINED")]
    assert rows[0]["counts"] == ORACLE["counts"] and rows[1]["counts"] is None and rows[1]["findings"]
    assert all_items(s, f"/revisions/{rev}/stages", limit=1) == rows             # unique cursor key: nothing dropped
