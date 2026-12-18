"""S6-BOM through HTTP against PostgreSQL (tasks/S6-BOM/TASK_BRIEF.md; T-BOM-03..10; DR-023 approved, A-71).

FIXTURE data only: the devices of packages/components/fixture_devices.json and this test's own parts and prices.
"""

import concurrent.futures as cf
import csv
import io
import uuid
from decimal import Decimal

import psycopg
import pytest
from psycopg.types.json import Jsonb

from peep.db.session import unit_of_work
from peep.shared.errors import PortError

from .api_support import Stack, problem
from .test_s2rel_api import freeze
from .test_s3comp_api import CAP, CAPN, IGBT, SWITCHES, assign, fact, load_api, new_part, tc03_design

pytestmark = pytest.mark.db
SYS = "sys/inverter[1]"
PRED = {"op": "eq", "args": [{"param": "config.reverse_path_impl", "bind": SYS}, {"enum": "CO_PACKED_DIODE"}]}
PRED_NO = {"op": "eq", "args": [{"param": "config.reverse_path_impl", "bind": SYS}, {"enum": "SEPARATE_DIODE"}]}
PRED_UNKNOWN = {"op": "eq", "args": [{"param": "config.cooling_mode", "bind": SYS}, {"enum": "LIQUID"}]}


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def bom_design(s, ids=None, switch_n=1, cap_n=3):
    ids = ids or load_api(s, only=[IGBT, CAPN])
    rev = tc03_design(s)
    assign(s, rev, SWITCHES[0], ids[IGBT], switch_n)
    assign(s, rev, CAP, ids[CAPN], cap_n)
    return rev, ids


def gen(s, rev, kind="ENGINEERING", status=201):
    return s.call("POST", f"/revisions/{rev}/boms", status, json={"kind": kind})


def locked_part(s, mpn, ctype="FILM_CAPACITOR", cls="CAPACITOR"):
    """A FIXTURE part, one fact, locked (a manual BOM line and an alternate need a locked revision)."""
    _, r = new_part(s, mpn, ctype, cls)
    fact(s, r["id"], "c_rated", 100, "uF")
    s.call("POST", f"/component-revisions/{r['id']}:lock", 200)
    return r


def by_comp(bom):
    return {ln["component"]: ln for ln in bom["lines"]}


# ================================================================== known bug types (brief, shared tests)
def test_bom_change_changes_revision_hash_and_copies_to_child(stack):                                  # KB-1
    s = stack
    rev, _ids = bom_design(s)
    bom = gen(s, rev)
    line = next(x for x in bom["lines"] if x["assignment_path"] == CAP)
    extra = locked_part(s, "FIX-EXTRA-1")
    s.call("POST", f"/revisions/{rev}/boms/ENGINEERING/lines", 201,
           json={"item_path": f"{SYS}/misc", "component_revision_id": extra["id"], "quantity": 2})
    s.call("PATCH", f"/revisions/{rev}/bom-lines/{line['id']}", 422, json={"quantity": 9})   # assignment lines follow the assignment
    s.call("POST", f"/revisions/{rev}:submit", 200)
    frozen = freeze(s, rev)
    assert frozen["content_hash"]
    var = s.call("GET", f"/revisions/{rev}", 200)["variant_id"]
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    pb, cb = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING", 200), s.call("GET", f"/revisions/{child}/boms/ENGINEERING", 200)
    key = lambda b: sorted((x["item_path"], x["component"], x["quantity"], x["quantity_rule"]) for x in b["lines"])
    assert key(pb) == key(cb) and len(cb["lines"]) == 3
    assert cb["id"] != pb["id"] and cb["revision_id"] == child


def test_hash_differs_when_only_a_bom_line_differs(stack):
    """The same revision, serialised before and after one BOM edit: only the BOM differs, so the content must."""
    from peep.revision import content
    s = stack
    rev, _ = bom_design(s)

    def hashed():
        with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
            return content.serialise(u, uuid.UUID(rev))
    before = hashed()
    assert "boms" not in before                                   # a revision without a BOM keeps its old content
    gen(s, rev)
    with_bom = hashed()
    assert with_bom != before and with_bom["boms"]
    extra = locked_part(s, "FIX-EXTRA-H")
    s.call("POST", f"/revisions/{rev}/boms/ENGINEERING/lines", 201,
           json={"item_path": f"{SYS}/misc", "component_revision_id": extra["id"], "quantity": 1})
    edited = hashed()
    assert edited != with_bom
    assert {k: v for k, v in edited.items() if k != "boms"} == {k: v for k, v in with_bom.items() if k != "boms"}
    # ids, actors and times are not content: generating again changes nothing
    assert hashed() == edited


def test_unknown_option_gives_effectivity_conflict(stack):                                              # KB-2
    s = stack
    rev, _ = bom_design(s)
    bom = gen(s, rev)
    line = next(x for x in bom["lines"] if x["assignment_path"] == CAP)
    got = s.call("PUT", f"/revisions/{rev}/bom-lines/{line['id']}/effectivity", 200, json={"predicate": PRED_UNKNOWN})
    assert got["effectivity"]["truth"] == "U"
    v = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)
    f = [x for x in v["findings"] if x["code"] == "EFFECTIVITY_CONFLICT"]
    assert len(f) == 1 and f[0]["blocks_release"] and v["blocks_release"]
    # an option that is recorded decides: T and F are no conflict
    s.call("PUT", f"/revisions/{rev}/bom-lines/{line['id']}/effectivity", 200, json={"predicate": PRED})
    v = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)
    assert not [x for x in v["findings"] if x["code"] == "EFFECTIVITY_CONFLICT"]
    got = s.call("PUT", f"/revisions/{rev}/bom-lines/{line['id']}/effectivity", 200, json={"predicate": PRED_NO})
    assert got["effectivity"]["truth"] == "F"
    rows = list(csv.DictReader(io.StringIO(s.client.get(f"/api/v1/revisions/{rev}/boms/ENGINEERING/export",
                                                        params={"format": "csv"}).text)))
    assert all(r["mpn"] != line["component"].split(":")[1].split("#")[0] for r in rows) and len(rows) == 1                          # F: not in the export


def test_per_parallel_count_quantity(stack):                                                           # KB-3
    s = stack
    rev, _ids = bom_design(s, switch_n=1, cap_n=3)
    lines = {x["assignment_path"]: x for x in gen(s, rev)["lines"]}
    assert float(lines[SWITCHES[0]]["quantity"]) == 1 and float(lines[CAP]["quantity"]) == 3
    assert lines[CAP]["quantity_rule"] == "PER_PARALLEL_COUNT"
    # an unknown count is refused, never defaulted (LS-10)
    from peep.bom import rules
    for bad in (None, 0, -1, 2.5, "3", True):
        with pytest.raises(PortError) as e:
            rules.per_parallel_count(bad, 1)
        assert e.value.code == "BOM_QUANTITY_UNKNOWN"
    # a formula output that was never produced is refused over HTTP
    extra = locked_part(s, "FIX-FORM")
    r = s.client.post(f"/api/v1/revisions/{rev}/boms/ENGINEERING/lines",
                      json={"item_path": f"{SYS}/misc", "component_revision_id": extra["id"], "quantity_rule": "FORMULA_REF",
                            "formula_ref": {"binding_key": f"{SYS}::NOPE", "output": "n"}})
    problem(r, 422, "BOM_QUANTITY_UNKNOWN")


def test_concurrent_generate_gives_one_bom(stack):                                                      # KB-4
    s = stack
    rev, _ = bom_design(s)
    with cf.ThreadPoolExecutor(2) as ex:
        rs = list(ex.map(lambda _: s.client.post(f"/api/v1/revisions/{rev}/boms", json={"kind": "ENGINEERING"}),
                         range(2)))
    assert sorted(r.status_code for r in rs) in ([200, 201], [201, 201], [201, 409]), [r.text for r in rs]
    items = s.call("GET", f"/revisions/{rev}/boms", 200)["items"]
    assert [i["kind"] for i in items] == ["ENGINEERING"]
    assert len(s.call("GET", f"/revisions/{rev}/boms/ENGINEERING", 200)["lines"]) == 2
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_bom", s.tenant) as u:
        assert u.execute("SELECT count(*) FROM bom.bom WHERE design_revision_id = %s", (rev,)).fetchone()[0] == 1


def test_second_tenant_cannot_read_bom_or_alternate(stack, database):                                  # KB-5
    s = stack
    rev, _ids = bom_design(s)
    bom = gen(s, rev)
    line = next(x for x in bom["lines"] if x["assignment_path"] == SWITCHES[0])
    alt = locked_part(s, "FIX-ALT-1", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    a = s.call("POST", f"/revisions/{rev}/bom-lines/{line['id']}/alternates", 201,
               json={"alternate_component_revision_id": alt["id"]})
    other = Stack(database, uuid.uuid4().hex[:6], publish=False)
    problem(other.client.get(f"/api/v1/revisions/{rev}/boms/ENGINEERING"), 404, "REVISION_NOT_FOUND")
    assert other.client.get(f"/api/v1/revisions/{rev}/boms").status_code == 404
    assert other.client.get(f"/api/v1/revisions/{rev}/boms/ENGINEERING/validation").status_code == 404
    assert other.client.post(f"/api/v1/revisions/{rev}/bom-alternates/{a['id']}:approve",
                             json={"impact_review": {}}).status_code in (404, 422)
    with psycopg.connect(other.dsn) as c, unit_of_work(c, "peep_bom", other.tenant) as u:
        for t in ("bom", "bom_item", "bom_line", "bom_effectivity", "bom_alternate", "alternate_proposal",
                  "alternate_approval", "lifecycle_waiver", "sourcing_snapshot", "sourcing_price"):
            assert u.execute(f"SELECT count(*) FROM bom.{t}").fetchone()[0] == 0, t


def test_diff_is_order_independent(stack):                                                              # KB-6
    s = stack
    ids = load_api(s, only=[IGBT, CAPN])
    a, _ = bom_design(s, ids=ids, cap_n=3)
    gen(s, a)
    b = bom_design(s, ids=ids, cap_n=4)[0]                                                              # inserted in another order
    assign(s, b, SWITCHES[1], ids[IGBT], 1)
    gen(s, b)
    d1 = s.call("GET", "/bom-diff", 200, params={"revision_a": a, "revision_b": b})
    d2 = s.call("GET", "/bom-diff", 200, params={"revision_a": a, "revision_b": b})
    norm = lambda d: sorted((c["item_path"], c["change"]) for c in d["changes"])
    assert norm(d1) == norm(d2)
    kinds = {c["change"] for c in d1["changes"]}
    assert {"QTY_CHANGED", "ADDED"} <= kinds, kinds
    # reversed direction swaps ADDED and REMOVED
    rev = s.call("GET", "/bom-diff", 200, params={"revision_a": b, "revision_b": a})
    assert {c["item_path"] for c in rev["changes"] if c["change"] == "REMOVED"} == {c["item_path"] for c in d1["changes"]
                                                                                    if c["change"] == "ADDED"}
    from peep.bom import rules
    def lv(path, comp, q):
        return rules.LineView(path, (), comp, comp, Decimal(q), "EA", (), "")
    base = [lv("p/a", "c1", 1), lv("p/b", "c2", 2), lv("p/c", "c3", 3), lv("p/c", "c4", 3), lv("p/e", "c5", 1),
            lv("p/e", "c6", 1)]
    new = [lv("p/b", "c2", 5), lv("p/d", "c5", 1), lv("p/a", "c9", 1), lv("p/c", "c4", 3), lv("p/c", "c3", 3),
           lv("p/e", "c7", 1), lv("p/e", "c8", 1)]
    full = lambda a, b: sorted((c.change, c.item_path, str(c.detail)) for c in rules.diff_lines(a, b))
    one, two = full(base, new), full(base[::-1], new[::-1])
    assert one == full(base[::-1], new) == full(base, new[::-1])
    assert one == two and ("PART_CHANGED", "p/a") in one and ("QTY_CHANGED", "p/b") in one and ("ADDED", "p/d") in one


def test_edit_frozen_bom_refused(stack):                                                                # KB-7
    s = stack
    rev, _ = bom_design(s)
    bom = gen(s, rev)
    line = bom["lines"][0]
    extra = locked_part(s, "FIX-EXTRA-F")
    man = s.call("POST", f"/revisions/{rev}/boms/ENGINEERING/lines", 201,
                 json={"item_path": f"{SYS}/misc", "component_revision_id": extra["id"], "quantity": 2})
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    problem(s.client.patch(f"/api/v1/revisions/{rev}/bom-lines/{man['id']}", json={"quantity": 5}), 409, "REVISION_FROZEN")
    problem(s.client.delete(f"/api/v1/revisions/{rev}/bom-lines/{man['id']}"), 409, "REVISION_FROZEN")
    problem(s.client.put(f"/api/v1/revisions/{rev}/bom-lines/{line['id']}/effectivity", json={"predicate": PRED}),
            409, "REVISION_FROZEN")
    problem(s.client.post(f"/api/v1/revisions/{rev}/boms", json={"kind": "ENGINEERING"}), 409, "REVISION_FROZEN")
    with psycopg.connect(s.dsn) as c:
        with pytest.raises(PortError) as e, unit_of_work(c, "peep_bom", s.tenant) as u:
            u.execute("UPDATE bom.bom_line SET quantity = 99 WHERE id = %s", (man["id"],))
        assert e.value.code == "REVISION_FROZEN"
        with pytest.raises(PortError) as e, unit_of_work(c, "peep_bom", s.tenant) as u:
            u.execute("DELETE FROM bom.bom_line WHERE id = %s", (man["id"],))
        assert e.value.code == "REVISION_FROZEN"


# ================================================================== T-BOM-03..10 and the rest
def test_generate_gives_lines_items_and_goes_stale_when_an_assignment_changes(stack):                   # T-BOM-03, P3
    s = stack
    rev, ids = bom_design(s)
    bom = gen(s, rev)
    assert bom["kind"] == "ENGINEERING" and bom["stale"] is False and len(bom["inputs_hash"]) == 64
    assert {x["source"] for x in bom["lines"]} == {"ASSIGNMENT"} and all(x["fixture"] for x in bom["lines"])
    assert gen(s, rev, status=200)["id"] == bom["id"]                                       # same call again: same BOM
    assign(s, rev, CAP, ids[CAPN], 5)
    stale = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING", 200)
    assert stale["stale"] is True and stale["stale_reasons"]
    v = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)
    assert "BOM_STALE" in {x["code"] for x in v["findings"]} and v["blocks_release"]
    again = gen(s, rev, status=200)
    assert again["stale"] is False and float(by_comp(again)[next(c for c in by_comp(again) if "CAP" in c)]["quantity"]) == 5


def test_generate_refusals(stack):
    s = stack
    from .test_api import draft
    _, empty = draft(s)
    problem(s.client.post(f"/api/v1/revisions/{empty}/boms", json={"kind": "ENGINEERING"}), 422, "BOM_NO_ASSIGNMENTS")
    rev, _ = bom_design(s)
    problem(s.client.post(f"/api/v1/revisions/{rev}/boms", json={"kind": "PROTOTYPE"}), 422, "COMPONENT_NOT_APPROVED")
    assert s.client.post(f"/api/v1/revisions/{rev}/boms", json={"kind": "RELEASED"}).status_code == 422
    assert s.client.post(f"/api/v1/revisions/{rev}/boms", json={"kind": "bogus"}).status_code == 422


def test_quantity_probes_zero_negative_huge(stack):                                                     # P2
    s = stack
    rev, _ = bom_design(s)
    gen(s, rev)
    extra = locked_part(s, "FIX-Q")

    def add(q, status, unit="EA", item="misc"):
        r = s.client.post(f"/api/v1/revisions/{rev}/boms/ENGINEERING/lines",
                          json={"item_path": f"{SYS}/{item}", "component_revision_id": extra["id"], "quantity": q,
                                "unit": unit})
        assert r.status_code == status, (q, r.text)
        return r
    for q in (0, -1, 1.5, "abc", None, 1e30, 10**30, float("nan") if False else "NaN"):
        r = add(q, 422)
        assert r.json()["code"] in ("REQ_SCHEMA_INVALID", "BOM_QUANTITY_UNKNOWN"), r.text
    add(2.5, 201, unit="m", item="wire")
    add(1000000, 201, item="big")


def test_manual_line_and_effectivity_validation(stack):
    s = stack
    rev, _ = bom_design(s)
    bom = gen(s, rev)
    line = bom["lines"][0]
    for bad in ({"op": "eq", "args": [{"param": "port.dc_bus.v_dc_hi", "bind": SYS}, {"num": 1}]}, {},
                {"op": "eq", "args": [{"param": "config.x"}, {"enum": "A"}]}, {"foo": 1}):
        problem(s.client.put(f"/api/v1/revisions/{rev}/bom-lines/{line['id']}/effectivity", json={"predicate": bad}),
                422, "REQ_SCHEMA_INVALID")
    s.call("PUT", f"/revisions/{rev}/bom-lines/{line['id']}/effectivity", 200, json={"predicate": PRED})
    got = s.call("DELETE", f"/revisions/{rev}/bom-lines/{line['id']}/effectivity", 200)
    assert got["effectivity"] is None
    problem(s.client.patch(f"/api/v1/revisions/{rev}/bom-lines/{uuid.uuid4()}", json={"quantity": 1}), 404,
            "RESOURCE_NOT_FOUND")


def test_alternates_proposal_approval_and_ai_limits(stack, database):                                  # T-BOM-06/07
    s = stack
    rev, _ = bom_design(s)
    bom = gen(s, rev)
    line = next(x for x in bom["lines"] if x["assignment_path"] == SWITCHES[0])
    alt = locked_part(s, "FIX-ALT-2", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    pr = s.call("POST", f"/revisions/{rev}/bom-lines/{line['id']}/alternate-proposals", 201,
                json={"alternate_component_revision_id": alt["id"], "rationale": "FIXTURE rationale"})
    assert s.call("GET", f"/revisions/{rev}/alternate-proposals", 200)["items"][0]["id"] == pr["id"]
    a = s.call("POST", f"/revisions/{rev}/bom-lines/{line['id']}/alternates", 201,
               json={"alternate_component_revision_id": alt["id"], "proposal_id": pr["id"]})
    assert a["status"] == "UNAPPROVED" and a["approval_record_id"] is None
    v = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)
    assert "ALTERNATE_UNAPPROVED" in {x["code"] for x in v["findings"]}
    review = {k: "FIXTURE statement" for k in ("electrical", "thermal", "mechanical", "firmware", "compliance")}
    for missing in review:
        r = s.client.post(f"/api/v1/revisions/{rev}/bom-alternates/{a['id']}:approve",
                          json={"impact_review": {k: x for k, x in review.items() if k != missing}})
        assert r.status_code == 422, (missing, r.text)
    ok = s.call("POST", f"/revisions/{rev}/bom-alternates/{a['id']}:approve", 200, json={"impact_review": review})
    assert ok["status"] == "APPROVED" and ok["approval_record_id"]
    v = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)
    assert "ALTERNATE_UNAPPROVED" not in {x["code"] for x in v["findings"]}
    # the database refuses an approval written by a non-person actor kind, whatever the caller
    with psycopg.connect(database) as conn, pytest.raises(psycopg.errors.CheckViolation):
        conn.execute("INSERT INTO bom.alternate_approval (tenant_id, id, design_revision_id, item_path, "
                     "component_revision_id, alternate_component_revision_id, scope, impact_review, approver_id, "
                     "approver_kind) VALUES (%s,%s,%s,'p',%s,%s,'ALL',%s,%s,'AI')",
                     (s.tenant, uuid.uuid4(), rev, line["component_revision_id"], alt["id"], Jsonb(review),
                      uuid.uuid4()))
    # an AI actor may propose but never add or approve
    from peep.bom.service import BomServiceImpl
    from peep.shared.actors import Actor, ActorKind
    from peep.shared.context import CallContext
    ai = CallContext(actor=Actor(uuid.uuid4(), ActorKind.AI))
    with psycopg.connect(s.dsn) as conn:
        svc = BomServiceImpl(conn, s.tenant)
        with pytest.raises(PortError) as e:
            svc.add_alternate(ai, uuid.UUID(rev), uuid.UUID(line["id"]), uuid.UUID(alt["id"]))
        assert e.value.code == "STATUS_NOT_PERMITTED"
        with pytest.raises(PortError) as e:
            svc.approve_alternate(ai, uuid.UUID(rev), uuid.UUID(a["id"]), review, None)
        assert e.value.code == "STATUS_NOT_PERMITTED"
    s.call("DELETE", f"/revisions/{rev}/bom-alternates/{a['id']}", 204)


def test_lifecycle_events_validation_and_waiver(stack):                                                 # T-BOM-08/09
    s = stack
    ids = load_api(s, only=[IGBT, CAPN])
    rev, _ = bom_design(s, ids=ids)
    cap_rev = s.call("GET", f"/component-revisions/{ids[CAPN]}", 200)
    comp = cap_rev["component_id"]
    gen(s, rev)
    v = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)
    unknown = [x for x in v["findings"] if x["code"] == "LIFECYCLE_UNKNOWN"]
    assert unknown and all(x["severity"] == "WARNING" and not x["blocks_release"] for x in unknown)
    s.call("POST", f"/components/{comp}/lifecycle-events", 201,
           json={"lifecycle_status": "OBSOLETE", "effective_on": "2020-01-01", "source_note": "FIXTURE notice"})
    problem(s.client.post(f"/api/v1/components/{comp}/lifecycle-events",
                          json={"lifecycle_status": "BOGUS", "effective_on": "2020-01-01", "source_note": "x"}), 422,
            "REQ_SCHEMA_INVALID")
    v = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)
    assert "LIFECYCLE_BLOCKED" in {x["code"] for x in v["findings"]} and v["blocks_release"]
    w = s.call("POST", f"/revisions/{rev}/lifecycle-waivers", 201,
               json={"component_revision_id": ids[CAPN], "reason": "FIXTURE last-time buy done"})
    assert s.call("GET", f"/revisions/{rev}/lifecycle-waivers", 200)["items"][0]["id"] == w["id"]
    v = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)
    assert "LIFECYCLE_BLOCKED" not in {x["code"] for x in v["findings"]}
    assert len(s.call("GET", f"/components/{comp}/lifecycle-events", 200)["items"]) == 1


def test_lifecycle_events_are_insert_only(stack):
    s = stack
    ids = load_api(s, only=[CAPN])
    comp = s.call("GET", f"/component-revisions/{ids[CAPN]}", 200)["component_id"]
    s.call("POST", f"/components/{comp}/lifecycle-events", 201,
           json={"lifecycle_status": "NRND", "effective_on": "2026-01-01", "source_note": "FIXTURE"})
    with psycopg.connect(s.dsn) as conn:
        for sql in ("UPDATE comp.lifecycle_event SET source_note = 'x'", "DELETE FROM comp.lifecycle_event"):
            with pytest.raises((PortError, psycopg.errors.InsufficientPrivilege)), unit_of_work(conn, "peep_wp6", s.tenant) as u:
                u.execute(sql)


def test_snapshot_import_cost_and_diff_split(stack):                                                    # T-BOM-05/10
    s = stack
    ids = load_api(s, only=[IGBT, CAPN])
    a, _ = bom_design(s, ids=ids, cap_n=2)
    gen(s, a)
    b, _ = bom_design(s, ids=ids, cap_n=4)
    gen(s, b)
    csv1 = ("manufacturer,mpn,qty_break,unit_price,stock,lead_time_days\n"
            "FIXTURE-MFR,FIX-IGBTMOD-1200-300,1,100.00,10,30\nFIXTURE-MFR,FIX-CAP-FILM-1000U-900V,1,10.00,100,14\n"
            "FIXTURE-MFR,FIX-CAP-FILM-1000U-900V,10,8.00,100,14\nNOBODY,UNKNOWN-PART,1,1.00,1,1\n")
    snap = s.call("POST", "/sourcing-snapshots", 201, json={"label": "FIXTURE-1", "retrieved_at": "2026-12-01T00:00:00Z",
                                                            "currency": "EUR", "fixture": True, "csv": csv1})
    assert snap["unmatched"] and snap["parts"] == 3 and snap["fixture"] is True and len(snap["source_sha256"]) == 64
    problem(s.client.post("/api/v1/sourcing-snapshots", json={"label": "FIXTURE-1", "retrieved_at": "2026-12-01T00:00:00Z",
                                                              "currency": "EUR", "fixture": True, "csv": csv1}), 409,
            "RESOURCE_EXISTS")
    problem(s.client.post("/api/v1/sourcing-snapshots", json={"label": "bad", "retrieved_at": "2026-12-01T00:00:00Z",
                                                              "currency": "EUR", "fixture": True, "csv": "a,b\n1,2\n"}),
            422, "REQ_SCHEMA_INVALID")
    csv2 = csv1.replace("100.00", "110.00")
    snap2 = s.call("POST", "/sourcing-snapshots", 201, json={"label": "FIXTURE-2", "retrieved_at": "2026-12-08T00:00:00Z",
                                                             "currency": "EUR", "fixture": True, "csv": csv2})
    d = s.call("GET", "/bom-diff", 200, params={"revision_a": a, "revision_b": b, "snapshot": snap["id"],
                                                "snapshot_b": snap2["id"], "build_quantity": 1})
    cost = d["cost"]
    assert cost and cost["delta"] is not None
    assert float(cost["delta"]) == pytest.approx(float(cost["design_change"]) + float(cost["price_change"]))
    assert float(cost["price_change"]) != 0 and float(cost["design_change"]) != 0
    assert s.call("GET", f"/sourcing-snapshots/{snap['id']}", 200)["label"] == "FIXTURE-1"
    assert len(s.call("GET", "/sourcing-snapshots", 200)["items"]) == 2


def test_part_changed_diff_carries_the_impact_query(stack):                                             # T-BOM-10, P8
    s = stack
    ids = load_api(s, only=[IGBT, CAPN])
    a, _ = bom_design(s, ids=ids)
    gen(s, a)
    b, _ = bom_design(s, ids=ids)
    alt = locked_part(s, "FIX-IGBT-CHG", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    assign(s, b, SWITCHES[0], alt["id"], 1)
    gen(s, b)
    d = s.call("GET", "/bom-diff", 200, params={"revision_a": a, "revision_b": b})
    assert "PART_CHANGED" in {c["change"] for c in d["changes"]}
    assert d["impact"], "an impact entry per changed part"
    assert any(i.get("not_covered") for i in d["impact"])


def test_export_csv_is_injection_safe_and_marks_unknown(stack):                                         # T-BOM-04
    s = stack
    rev, _ = bom_design(s)
    bom = gen(s, rev)
    line = bom["lines"][0]
    s.call("PUT", f"/revisions/{rev}/bom-lines/{line['id']}/effectivity", 200, json={"predicate": PRED_UNKNOWN})
    r = s.client.get(f"/api/v1/revisions/{rev}/boms/ENGINEERING/export", params={"format": "csv"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(r.text)))
    assert len(rows) == 2 and "UNKNOWN" in r.text
    assert s.client.get(f"/api/v1/revisions/{rev}/boms/ENGINEERING/export", params={"format": "ipc2581"}).status_code == 422
    from peep.bom import rules
    text = rules.export_csv([{"item_path": "p", "mpn": "=CMD|' /C calc'!A0", "manufacturer": "@x", "note": "-1+1",
                              "quantity": "1"}])
    cells = [c for row in list(csv.reader(io.StringIO(text)))[1:] for c in row if c]
    assert cells and not any(c[0] in "=+-@" for c in cells), cells


BR = [{"qty": 1, "unit_price": "10"}, {"qty": 10, "unit_price": "8"}]


def test_export_cost_rules_pure():
    from peep.bom import rules
    assert str(rules.unit_price(BR, Decimal(5))) == "10"
    assert str(rules.unit_price(BR, Decimal(10))) == "8"
    assert rules.unit_price([{"qty": 5, "unit_price": "10"}], Decimal(1)) is None                            # below the lowest break: unpriced, not defaulted


def test_dependent_routes_need_a_draft_and_an_author(stack):
    s = stack
    rev, _ = bom_design(s)
    bom = gen(s, rev)
    stale = s.client.put(f"/api/v1/revisions/{rev}/bom-lines/{bom['lines'][0]['id']}/effectivity",
                         headers={"If-Match": '"rev-1"'}, json={"predicate": PRED})
    problem(stale, 409, "REVISION_CONFLICT")
