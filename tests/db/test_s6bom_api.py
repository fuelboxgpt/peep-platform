"""S6-BOM through HTTP against PostgreSQL (tasks/S6-BOM/TASK_BRIEF.md; T-BOM-03..10 as numbered in H.11; DR-023 approved, A-71).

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
from .test_s3comp_api import CAP, CAPN, IGBT, LOW, SWITCHES, assign, fact, load_api, new_part, tc03_design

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


REVIEW = {k: "FIXTURE statement" for k in ("electrical", "thermal", "mechanical", "firmware", "compliance")}


def pb_truth(bom):
    return next(x for x in bom["lines"] if x["effectivity"])["effectivity"]["truth"]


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
    s.call("PUT", f"/revisions/{rev}/bom-lines/{line['id']}/effectivity", 200, json={"predicate": PRED})
    sw = next(x for x in bom["lines"] if x["assignment_path"] == SWITCHES[0])
    alt = locked_part(s, "FIX-ALT-KB1", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    a = s.call("POST", f"/revisions/{rev}/bom-lines/{sw['id']}/alternates", 201,
               json={"alternate_component_revision_id": alt["id"]})
    s.call("POST", f"/revisions/{rev}/bom-alternates/{a['id']}:approve", 200, json={"impact_review": REVIEW})
    s.call("POST", f"/revisions/{rev}:submit", 200)
    frozen = freeze(s, rev)
    assert frozen["content_hash"]
    var = s.call("GET", f"/revisions/{rev}", 200)["variant_id"]
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    pb, cb = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING", 200), s.call("GET", f"/revisions/{child}/boms/ENGINEERING", 200)
    key = lambda b: sorted((x["item_path"], x["component"], x["quantity"], x["quantity_rule"]) for x in b["lines"])
    assert key(pb) == key(cb) and len(cb["lines"]) == 3
    assert cb["id"] != pb["id"] and cb["revision_id"] == child
    # PR-S6-BOM-006 (M02): the child keeps the effectivity and the approved alternate, so the serialised BOMs are equal
    cap = next(x for x in cb["lines"] if x["assignment_path"] == CAP)
    assert cap["effectivity"]["predicate"] == PRED and cap["effectivity"]["truth"] == pb_truth(pb)
    csw = next(x for x in cb["lines"] if x["assignment_path"] == SWITCHES[0])
    assert [(x["component_revision_id"], x["status"]) for x in csw["alternates"]] == [(alt["id"], "APPROVED")]
    from peep.bom import revision_port as bom_port
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_bom", s.tenant) as u:
        assert bom_port.serialise(u, uuid.UUID(rev)) == bom_port.serialise(u, uuid.UUID(child))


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


def test_unknown_option_gives_effectivity_conflict(stack):                                              # KB-2, T-BOM-06/07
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
                                                        params={"format": "csv"}).content.decode("utf-8-sig"))))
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
    assert one == two
    # PR-S6-BOM-001: ``one`` holds (change, path, detail); compare (change, path) pairs
    pairs = {(c, p) for c, p, _ in one}
    assert ("PART_CHANGED", "p/a") in pairs and ("QTY_CHANGED", "p/b") in pairs and ("ADDED", "p/d") in pairs
    assert not [x for x in one if x[1] == "p/c"], "the same two parts on both sides in another order: no change"
    # several lines on one item pair up by component first: c2 stays, only c1 -> c3 changes (M07: positional pairing)
    pf = full([lv("p/f", "c1", 1), lv("p/f", "c2", 1)], [lv("p/f", "c2", 1), lv("p/f", "c3", 1)])
    assert pf == [("PART_CHANGED", "p/f", str({"from": "c1", "to": "c3"}))], pf


def test_edit_frozen_bom_refused(stack):                                                                # KB-7, T-BOM-09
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
def test_generate_gives_lines_items_and_goes_stale_when_an_assignment_changes(stack):                   # T-BOM-01 (assignment part), P3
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


def test_alternates_proposal_approval_and_ai_limits(stack, database):                                  # T-BOM-05 / T-BOM-10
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
    review = REVIEW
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


def test_lifecycle_events_validation_and_waiver(stack):                                                 # T-BOM-04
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


def test_snapshot_import_cost_and_diff_split(stack):                                                    # T-BOM-08 (design change vs price change)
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


def test_part_changed_diff_carries_the_impact_query(stack):                                             # T-BOM-03, P8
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


def test_export_csv_is_injection_safe_and_marks_unknown(stack):                                         # T-BOM-07 (UNKNOWN shown), LS-19
    s = stack
    rev, _ = bom_design(s)
    bom = gen(s, rev)
    line = bom["lines"][0]
    s.call("PUT", f"/revisions/{rev}/bom-lines/{line['id']}/effectivity", 200, json={"predicate": PRED_UNKNOWN})
    r = s.client.get(f"/api/v1/revisions/{rev}/boms/ENGINEERING/export", params={"format": "csv"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert r.content.startswith(b"\xef\xbb\xbf"), "A-89: a UTF-8 byte-order mark first (Excel)"
    rows = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert len(rows) == 2 and "UNKNOWN" in r.text
    assert s.client.get(f"/api/v1/revisions/{rev}/boms/ENGINEERING/export", params={"format": "ipc2581"}).status_code == 422
    from peep.bom import rules
    text = rules.export_csv([{"item_path": "p", "mpn": "=CMD|' /C calc'!A0", "manufacturer": "@x", "note": "-1+1",
                              "quantity": "1"}])
    cells = [c for row in list(csv.reader(io.StringIO(text)))[1:] for c in row if c]
    assert cells and not any(c[0] in "=+-@" for c in cells), cells
    spaced = rules.export_csv([{"item_path": "p", "mpn": "  =1+1", "manufacturer": " @x", "note": "ok =1", "quantity": "1"}])
    row = list(csv.reader(io.StringIO(spaced)))[1]
    assert "'  =1+1" in row and "' @x" in row and "ok =1" in row, row               # PR-S6-BOM-014: spaces then a formula
    odd = rules.export_csv([{"item_path": "p", "mpn": "\xa0=1+1", "manufacturer": "\u3000@x", "note": "\n=1+1",
                             "quantity": "1", "alternates": "\r\n-2", "lifecycle": "Kühlkörper µF Ω ="}])
    row = list(csv.reader(io.StringIO(odd)))[1]
    assert "'\xa0=1+1" in row and "'\u3000@x" in row and "'\n=1+1" in row and "'\r\n-2" in row, row    # PR-S6-BOM-024
    assert "Kühlkörper µF Ω =" in row                                                      # text is not touched
    hidden = rules.export_csv([{"item_path": "p", "mpn": "\ufeff=1+1", "manufacturer": "\u200b@x", "note": "＝1+1",
                                "quantity": "1", "alternates": " \u200b＋2", "lifecycle": "－3", "unit": "＠y"}])
    row = list(csv.reader(io.StringIO(hidden)))[1]
    for cell in ("'\ufeff=1+1", "'\u200b@x", "'＝1+1", "' \u200b＋2", "'－3", "'＠y"):
        assert cell in row, (cell, row)                                                     # PR-S6-BOM-031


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


# ================================================================== fix round 1 (REV-S6-BOM-R1)
MODE_B = "AUTOMOTIVE_ISO26262_ASPICE"
CSV_SNAP = ("manufacturer,mpn,qty_break,unit_price,stock,lead_time_days\n"
            "FIXTURE-MFR,FIX-IGBTMOD-1200-300,1,100.00,10,30\nFIXTURE-MFR,FIX-CAP-FILM-1000U-900V,1,10.00,100,14\n"
            "FIXTURE-MFR,FIX-CAP-FILM-1000U-900V,10,8.00,100,14\n")


def user_ctx(uid):
    from peep.shared.actors import Actor, ActorKind
    from peep.shared.context import CallContext
    return CallContext(actor=Actor(uid, ActorKind.USER))


def import_snap(s, label, csv_text=CSV_SNAP, status=201):
    return s.call("POST", "/sourcing-snapshots", status, json={"label": label, "retrieved_at": "2026-12-01T00:00:00Z",
                                                                "currency": "EUR", "fixture": True, "csv": csv_text})


def switch_line(bom):
    return next(x for x in bom["lines"] if x["assignment_path"] == SWITCHES[0])


def test_concurrent_snapshot_imports_give_one_snapshot_and_clean_409s(stack):                           # PR-S6-BOM-005
    s = stack
    body = {"label": "FIXTURE-RACE", "retrieved_at": "2026-12-01T00:00:00Z", "currency": "EUR", "fixture": True,
            "csv": CSV_SNAP}
    with cf.ThreadPoolExecutor(4) as ex:
        rs = list(ex.map(lambda _: s.client.post("/api/v1/sourcing-snapshots", json=body), range(4)))
    assert sorted(r.status_code for r in rs) == [201, 409, 409, 409], [(r.status_code, r.text[:80]) for r in rs]
    assert {r.json()["code"] for r in rs if r.status_code == 409} == {"RESOURCE_EXISTS"}
    assert len(s.call("GET", "/sourcing-snapshots", 200)["items"]) == 1


def test_a_future_dated_lifecycle_event_is_not_in_force_today(stack):                                   # PR-S6-BOM-006 (M12)
    import datetime as dt
    s = stack
    ids = load_api(s, only=[IGBT, CAPN])
    rev, _ = bom_design(s, ids=ids)
    comp = s.call("GET", f"/component-revisions/{ids[CAPN]}", 200)["component_id"]
    gen(s, rev)
    future = (dt.date.today() + dt.timedelta(days=730)).isoformat()
    s.call("POST", f"/components/{comp}/lifecycle-events", 201,
           json={"lifecycle_status": "OBSOLETE", "effective_on": future, "source_note": "FIXTURE announced"})
    got = s.call("GET", f"/components/{comp}/lifecycle-events", 200)
    assert got["current_status"] == "UNKNOWN" and len(got["items"]) == 1                    # only a future event: UNKNOWN
    v = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)
    assert "LIFECYCLE_BLOCKED" not in {x["code"] for x in v["findings"]}
    s.call("POST", f"/components/{comp}/lifecycle-events", 201,
           json={"lifecycle_status": "NRND", "effective_on": "2020-01-01", "source_note": "FIXTURE"})
    assert s.call("GET", f"/components/{comp}/lifecycle-events", 200)["current_status"] == "NRND"
    bom = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING", 200)
    assert by_comp(bom)[next(c for c in by_comp(bom) if "CAP" in c)]["lifecycle"] == "NRND"
    v = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)
    assert "LIFECYCLE_BLOCKED" not in {x["code"] for x in v["findings"]}


def test_a_service_actor_cannot_add_or_approve_an_alternate(stack):                                     # PR-S6-BOM-006 (M15)
    from peep.bom.service import BomServiceImpl
    from peep.shared.actors import Actor, ActorKind
    from peep.shared.context import CallContext
    s = stack
    rev, _ = bom_design(s)
    line = switch_line(gen(s, rev))
    alt = locked_part(s, "FIX-ALT-SVC", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    a = s.call("POST", f"/revisions/{rev}/bom-lines/{line['id']}/alternates", 201,
               json={"alternate_component_revision_id": alt["id"]})
    svc_ctx = CallContext(actor=Actor(uuid.uuid4(), ActorKind.SERVICE))
    with psycopg.connect(s.dsn) as conn:
        svc = BomServiceImpl(conn, s.tenant)
        for call in (lambda: svc.approve_alternate(svc_ctx, uuid.UUID(rev), uuid.UUID(a["id"]), REVIEW, None),
                     lambda: svc.add_alternate(svc_ctx, uuid.UUID(rev), uuid.UUID(line["id"]), uuid.UUID(alt["id"])),
                     lambda: svc.waive_lifecycle(svc_ctx, uuid.UUID(rev), uuid.UUID(alt["id"]), "FIXTURE")):
            with pytest.raises(PortError) as e:
                call()
            assert e.value.code == "STATUS_NOT_PERMITTED", e.value
    assert all(x["status"] == "UNAPPROVED" for ln in s.call("GET", f"/revisions/{rev}/boms/ENGINEERING", 200)["lines"]
               for x in ln["alternates"])


def test_quantity_factor_multiplies_the_count_and_survives_regeneration(stack):                         # PR-S6-BOM-006 (M17)
    from peep.bom import rules
    assert rules.per_parallel_count(3, 2) == Decimal(6)
    s = stack
    rev, ids = bom_design(s, cap_n=3)
    cap = next(x for x in gen(s, rev)["lines"] if x["assignment_path"] == CAP)
    got = s.call("PATCH", f"/revisions/{rev}/bom-lines/{cap['id']}", 200, json={"quantity_factor": 2})
    assert got["quantity_factor"] == 2 and float(got["quantity"]) == 6
    again = gen(s, rev, status=200)
    assert float(next(x for x in again["lines"] if x["assignment_path"] == CAP)["quantity"]) == 6
    assert again["stale"] is False
    assign(s, rev, CAP, ids[CAPN], 4)                                                      # the factor stays on a new count
    assert float(next(x for x in gen(s, rev, status=200)["lines"] if x["assignment_path"] == CAP)["quantity"]) == 8


def test_cost_names_the_lines_it_could_not_decide_and_is_not_complete(stack):                            # PR-S6-BOM-007 (M19)
    s = stack
    ids = load_api(s, only=[IGBT, CAPN])
    a, _ = bom_design(s, ids=ids, cap_n=2)
    ba = gen(s, a)
    b, _ = bom_design(s, ids=ids, cap_n=4)
    gen(s, b)
    snap = import_snap(s, "FIXTURE-COST")
    cap = next(x for x in ba["lines"] if x["assignment_path"] == CAP)
    params = {"revision_a": a, "revision_b": b, "snapshot": snap["id"]}
    full = s.call("GET", "/bom-diff", 200, params=params)["cost"]
    assert (full["total_a"], full["total_b"], full["delta"], full["complete"]) == ("120", "140", "20", True)
    # UNKNOWN effectivity: the line is neither in nor out; the total says so, never a silent F (LS-10)
    s.call("PUT", f"/revisions/{a}/bom-lines/{cap['id']}/effectivity", 200, json={"predicate": PRED_UNKNOWN})
    c = s.call("GET", "/bom-diff", 200, params=params)["cost"]
    assert c["complete"] is False and c["delta"] is None and c["design_change"] is None
    assert c["not_evaluated_a"] == [f"{CAP} {cap['component']}"] and c["not_evaluated_b"] == []
    assert c["total_a"] == "100"
    # effectivity FALSE: the line is not in this variant; the total is complete without it
    s.call("PUT", f"/revisions/{a}/bom-lines/{cap['id']}/effectivity", 200, json={"predicate": PRED_NO})
    c = s.call("GET", "/bom-diff", 200, params=params)["cost"]
    assert c["complete"] is True and c["total_a"] == "100" and c["not_evaluated_a"] == [] and c["delta"] == "40"


def test_same_snapshot_attributes_the_whole_delta_to_the_design(stack):                                # T-BOM-08
    s = stack
    ids = load_api(s, only=[IGBT, CAPN])
    a, _ = bom_design(s, ids=ids, cap_n=2)
    gen(s, a)
    b, _ = bom_design(s, ids=ids, cap_n=4)
    gen(s, b)
    snap = import_snap(s, "FIXTURE-ONE")
    c = s.call("GET", "/bom-diff", 200, params={"revision_a": a, "revision_b": b, "snapshot": snap["id"]})["cost"]
    assert c["snapshot_a"] == c["snapshot_b"] == snap["id"]
    assert (c["delta"], c["design_change"], c["price_change"]) == ("20", "20", "0")


def test_part_changed_impact_is_partial_and_names_what_a_stored_run_would_stale(stack):               # T-BOM-03, PR-S6-BOM-008
    from .test_s2runb_api import run
    s = stack
    ids = load_api(s, only=[IGBT, CAPN, LOW])
    a, _ = bom_design(s, ids=ids)
    gen(s, a)
    b = tc03_design(s)
    for p in SWITCHES:
        assign(s, b, p, ids[IGBT])
    assign(s, b, SWITCHES[0], ids[LOW], 1)                                                 # the other part on S_hi of leg A
    assign(s, b, CAP, ids[CAPN], 3)
    gen(s, b)
    run(s, b)                                                                              # a current stored run with TC-03 results
    d = s.call("GET", "/bom-diff", 200, params={"revision_a": a, "revision_b": b})
    (imp,) = [i for i in d["impact"] if i["item_path"] == SWITCHES[0]]
    assert imp["completeness"] == "PARTIAL", imp                                           # the four areas are not covered
    assert set(imp["not_covered"]) == {"SCHEMATIC_SYMBOL_AND_PIN_COMPATIBILITY", "PCB_FOOTPRINT", "FIRMWARE_PARAMETERS",
                                       "TESTS"}
    assert imp["read_through_definitions"] and "analysis_completeness" in imp
    assert imp["would_stale_rules"], imp                                                   # the TC-03 instance (an id)


def test_a_changed_main_part_returns_approved_alternates_to_unapproved(stack):                           # A-86, PR-S6-BOM-003
    s = stack
    rev, _ = bom_design(s)
    line = switch_line(gen(s, rev))
    alt = locked_part(s, "FIX-ALT-A86", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    new_main = locked_part(s, "FIX-NEWMAIN", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    a = s.call("POST", f"/revisions/{rev}/bom-lines/{line['id']}/alternates", 201,
               json={"alternate_component_revision_id": alt["id"]})
    ok = s.call("POST", f"/revisions/{rev}/bom-alternates/{a['id']}:approve", 200, json={"impact_review": REVIEW})
    v = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)
    assert "ALTERNATE_UNAPPROVED" not in {x["code"] for x in v["findings"]}
    # a regenerate that changes nothing keeps the approval
    assert switch_line(gen(s, rev, status=200))["alternates"][0]["status"] == "APPROVED"
    assign(s, rev, SWITCHES[0], new_main["id"], 1)                                         # the main part changes
    after = switch_line(gen(s, rev, status=200))
    assert after["component_revision_id"] == new_main["id"]
    assert [(x["component_revision_id"], x["status"], x["approval_record_id"]) for x in after["alternates"]] == [
        (alt["id"], "UNAPPROVED", None)]
    v = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)
    assert "ALTERNATE_UNAPPROVED" in {x["code"] for x in v["findings"]}
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_bom", s.tenant) as u:           # the old approval stays as history
        assert u.execute("SELECT count(*) FROM bom.alternate_approval WHERE id = %s", (ok["approval_record_id"],)
                         ).fetchone()[0] == 1
    again = s.call("POST", f"/revisions/{rev}/bom-alternates/{a['id']}:approve", 200, json={"impact_review": REVIEW})
    assert again["status"] == "APPROVED" and again["approval_record_id"] != ok["approval_record_id"]


def test_a_manual_line_part_edit_returns_its_alternates_to_unapproved(stack):                            # A-86, PR-S6-BOM-003
    s = stack
    rev, _ = bom_design(s)
    gen(s, rev)
    main, other_main, alt = (locked_part(s, n) for n in ("FIX-M-MAIN", "FIX-M-OTHER", "FIX-M-ALT"))
    man = s.call("POST", f"/revisions/{rev}/boms/ENGINEERING/lines", 201,
                 json={"item_path": f"{SYS}/misc", "component_revision_id": main["id"], "quantity": 2})
    a = s.call("POST", f"/revisions/{rev}/bom-lines/{man['id']}/alternates", 201,
               json={"alternate_component_revision_id": alt["id"]})
    s.call("POST", f"/revisions/{rev}/bom-alternates/{a['id']}:approve", 200, json={"impact_review": REVIEW})
    got = s.call("PATCH", f"/revisions/{rev}/bom-lines/{man['id']}", 200, json={"note": "FIXTURE note", "quantity": 3})
    assert [x["status"] for x in got["alternates"]] == ["APPROVED"]                         # not the part: nothing lapses
    got = s.call("PATCH", f"/revisions/{rev}/bom-lines/{man['id']}", 200, json={"component_revision_id": other_main["id"]})
    assert [(x["status"], x["approval_record_id"]) for x in got["alternates"]] == [("UNAPPROVED", None)]
    v = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)
    assert "ALTERNATE_UNAPPROVED" in {x["code"] for x in v["findings"]}


# ------------------------------------------------------------------ Mode B (A-84, A-85; PR-S6-BOM-002, -010)
def mode_b_world(s):
    """FIXTURE: a DRAFT child of a frozen revision whose variant is now Mode B. The local user holds ADMINISTRATOR and
    AUTHOR; the second person holds APPROVER only. Returns (child revision, second person, component ids)."""
    from .api_support import two_people
    other = two_people(s)
    rev, ids = bom_design(s)
    gen(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    var = s.call("GET", f"/revisions/{rev}", 200)["variant_id"]
    s.call("PUT", f"/variants/{var}/compliance-profile", 200, json={"compliance_profile": MODE_B, "asil_level": "ASIL_D"})
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    s.call("PUT", f"/memberships/{other}/roles", 200, json={"roles": ["APPROVER"]})
    set_roles_by(s, other, s.identity.user_id, ["ADMINISTRATOR", "AUTHOR"])
    return child, other, ids


def set_roles_by(s, caller, target, roles):
    from peep.identity.local import Principal
    from peep.identity.rbac import RbacServiceImpl
    with psycopg.connect(s.dsn) as c:
        RbacServiceImpl(c, s.tenant).set_roles(user_ctx(caller), Principal(caller, s.tenant, s.identity.organisation_id, "x"),
                                               target, roles)


def test_mode_b_alternate_is_approved_by_an_approver_who_did_not_add_it(stack):                          # A-84, PR-S6-BOM-010
    from peep.bom.service import BomServiceImpl
    s = stack
    child, other, _ids = mode_b_world(s)
    me = s.identity.user_id
    bom = s.call("GET", f"/revisions/{child}/boms/ENGINEERING", 200)
    line = switch_line(bom)
    alt1 = locked_part(s, "FIX-MB-ALT1", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    alt2 = locked_part(s, "FIX-MB-ALT2", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    a1 = s.call("POST", f"/revisions/{child}/bom-lines/{line['id']}/alternates", 201,
                json={"alternate_component_revision_id": alt1["id"]})
    approve = f"/api/v1/revisions/{child}/bom-alternates/{a1['id']}:approve"
    # the adder holds AUTHOR but not APPROVER
    r = s.client.post(approve, json={"impact_review": REVIEW})
    problem(r, 403, "APPROVAL_POLICY_VIOLATION")
    assert "needs the role APPROVER" in r.text, r.text                                     # the service's own refusal
    set_roles_by(s, other, me, ["ADMINISTRATOR", "AUTHOR", "APPROVER"])
    # ... and with APPROVER, the adder still does not approve their own alternate
    r = s.client.post(approve, json={"impact_review": REVIEW})
    problem(r, 403, "REVIEW_INDEPENDENCE_VIOLATION")                                       # PR-S6-BOM-021: as wp2.tr_approval_check
    assert "another APPROVER does (A-84)" in r.text, r.text                                # the service's, not the trigger's
    # another APPROVER (no AUTHOR role needed) approves
    with psycopg.connect(s.dsn) as conn:
        svc = BomServiceImpl(conn, s.tenant)
        ok = svc.approve_alternate(user_ctx(other), uuid.UUID(child), uuid.UUID(a1["id"]), REVIEW, None)
        assert ok.status == "APPROVED"
        # a person with no APPROVER role cannot, whoever they are: the second person without the role
        a2 = s.call("POST", f"/revisions/{child}/bom-lines/{line['id']}/alternates", 201,
                    json={"alternate_component_revision_id": alt2["id"]})
        set_roles_by(s, me, other, [])
        with pytest.raises(PortError) as e:
            svc.approve_alternate(user_ctx(other), uuid.UUID(child), uuid.UUID(a2["id"]), REVIEW, None)
        assert e.value.code == "APPROVAL_POLICY_VIOLATION" and e.value.details["required_roles"] == ["APPROVER"]
    # the database refuses the same without the service: an approval row of a member without APPROVER
    with psycopg.connect(s.dsn) as c:
        with pytest.raises(PortError) as e, unit_of_work(c, "peep_bom", s.tenant) as u:
            u.execute("INSERT INTO bom.alternate_approval (tenant_id, id, design_revision_id, item_path, "
                      "component_revision_id, alternate_component_revision_id, scope, impact_review, approver_id, "
                      "approver_kind) VALUES (%s,%s,%s,'p',%s,%s,'ALL',%s,%s,'USER')",
                      (s.tenant, uuid.uuid4(), child, line["component_revision_id"], alt2["id"], Jsonb(REVIEW), other))
        assert e.value.code == "APPROVAL_POLICY_VIOLATION"
        # ... and the adder's own approval is refused by the database too (the approver holds APPROVER)
        rid = uuid.uuid4()
        with pytest.raises(PortError) as e, unit_of_work(c, "peep_bom", s.tenant) as u:
            u.execute("INSERT INTO bom.alternate_approval (tenant_id, id, design_revision_id, item_path, "
                      "component_revision_id, alternate_component_revision_id, scope, impact_review, approver_id, "
                      "approver_kind) VALUES (%s,%s,%s,'p',%s,%s,'ALL',%s,%s,'USER')",
                      (s.tenant, rid, child, line["component_revision_id"], alt2["id"], Jsonb(REVIEW), me))
            u.execute("UPDATE bom.bom_alternate SET status = 'APPROVED', approval_record_id = %s WHERE id = %s",
                      (rid, a2["id"]))
        assert e.value.code == "REVIEW_INDEPENDENCE_VIOLATION"


def test_mode_b_waiver_needs_an_approver_and_mode_a_stays_open(stack):                                   # A-85, PR-S6-BOM-002
    from peep.bom.service import BomServiceImpl
    s = stack
    child, other, ids = mode_b_world(s)
    comp = ids[CAPN]
    me = s.identity.user_id
    body = {"component_revision_id": comp, "reason": "FIXTURE last-time buy done"}
    r = s.client.post(f"/api/v1/revisions/{child}/lifecycle-waivers", json=body)
    problem(r, 403, "APPROVAL_POLICY_VIOLATION")
    assert "needs the role APPROVER" in r.text, r.text                                     # the service's own refusal
    assert s.call("GET", f"/revisions/{child}/lifecycle-waivers", 200)["items"] == []
    with psycopg.connect(s.dsn) as conn:
        w = BomServiceImpl(conn, s.tenant).waive_lifecycle(user_ctx(other), uuid.UUID(child), uuid.UUID(comp), body["reason"])
    assert w.approver_id == other
    assert [x["id"] for x in s.call("GET", f"/revisions/{child}/lifecycle-waivers", 200)["items"]] == [str(w.id)]
    # the database refuses a waiver row of a member without APPROVER (the local user has none)
    with psycopg.connect(s.dsn) as c, pytest.raises(PortError) as e, unit_of_work(c, "peep_bom", s.tenant) as u:
        u.execute("INSERT INTO bom.lifecycle_waiver (tenant_id, id, design_revision_id, component_revision_id, reason, "
                  "approver_id, approver_kind) VALUES (%s,%s,%s,%s,'x',%s,'USER')", (s.tenant, uuid.uuid4(), child, comp, me))
    assert e.value.code == "APPROVAL_POLICY_VIOLATION"
    # Mode A is unchanged: anyone in the tenant waives (test_lifecycle_events_validation_and_waiver)


def test_mode_b_bom_writes_need_author_and_approval_does_not(stack):                                     # PR-S6-BOM-010
    from peep.bom.service import BomServiceImpl
    s = stack
    child, other, _ = mode_b_world(s)
    with psycopg.connect(s.dsn) as conn:
        svc = BomServiceImpl(conn, s.tenant)
        with pytest.raises(PortError) as e:                                                # APPROVER without AUTHOR
            svc.generate(user_ctx(other), uuid.UUID(child), "ENGINEERING")
        assert e.value.code == "APPROVAL_POLICY_VIOLATION" and e.value.details["required_roles"] == ["AUTHOR"]
    assert gen(s, child, status=200)["revision_id"] == child                               # AUTHOR regenerates


# ================================================================== fix round 2 (REV-S6-BOM-R2)
PRED_ERROR = {"op": "eq", "args": [{"param": "config.reverse_path_impl", "bind": SYS}, {"num": 1}]}   # evaluates to E


def test_export_starts_with_a_utf8_byte_order_mark_and_keeps_special_characters(stack):                 # A-89
    s = stack
    rev, _ = bom_design(s)
    gen(s, rev)
    extra = locked_part(s, "FIX-UNI")
    s.call("POST", f"/revisions/{rev}/boms/ENGINEERING/lines", 201,
           json={"item_path": f"{SYS}/misc", "component_revision_id": extra["id"], "quantity": 1, "note": "Kühlkörper 10 µF ±5 % 90 Ω °C"})
    r = s.client.get(f"/api/v1/revisions/{rev}/boms/ENGINEERING/export", params={"format": "csv"})
    assert r.content[:3] == b"\xef\xbb\xbf" and r.content[3:6] != b"\xef\xbb\xbf"           # exactly one mark
    assert "charset=utf-8" in r.headers["content-type"]
    rows = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert rows[0].keys() >= {"item_path", "mpn"} and any(x["note"] == "Kühlkörper 10 µF ±5 % 90 Ω °C" for x in rows)
    again = s.client.get(f"/api/v1/revisions/{rev}/boms/ENGINEERING/export", params={"format": "csv"})
    assert again.content == r.content                                                       # still byte-identical


def snap_params(a, b, snap):
    return {"revision_a": a, "revision_b": b, "snapshot": snap}


def test_cost_is_incomplete_for_an_undecided_line_on_side_b_and_for_an_error_line(stack):              # PR-S6-BOM-022
    s = stack
    ids = load_api(s, only=[IGBT, CAPN])
    a, _ = bom_design(s, ids=ids, cap_n=2)
    gen(s, a)
    b, _ = bom_design(s, ids=ids, cap_n=4)
    bb = gen(s, b)
    snap = import_snap(s, "FIXTURE-SIDEB")
    capb = next(x for x in bb["lines"] if x["assignment_path"] == CAP)
    s.call("PUT", f"/revisions/{b}/bom-lines/{capb['id']}/effectivity", 200, json={"predicate": PRED_UNKNOWN})
    c = s.call("GET", "/bom-diff", 200, params=snap_params(a, b, snap["id"]))["cost"]
    assert c["complete"] is False and c["delta"] is None and c["design_change"] is None and c["price_change"] is None
    assert c["not_evaluated_b"] == [f"{CAP} {capb['component']}"] and c["not_evaluated_a"] == []
    # an effectivity that evaluates to an ERROR is not "false": the line is listed, not silently left out (LS-10)
    got = s.call("PUT", f"/revisions/{b}/bom-lines/{capb['id']}/effectivity", 200, json={"predicate": PRED_ERROR})
    assert got["effectivity"]["truth"] == "E"
    c = s.call("GET", "/bom-diff", 200, params=snap_params(a, b, snap["id"]))["cost"]
    assert c["complete"] is False and c["not_evaluated_b"] == [f"{CAP} {capb['component']}"] and c["total_b"] == "100"
    v = s.call("GET", f"/revisions/{b}/boms/ENGINEERING/validation", 200)
    assert "EFFECTIVITY_CONFLICT" in {x["code"] for x in v["findings"]}                    # and validation blocks it too


def test_the_cost_of_a_stale_bom_says_so_and_is_not_complete(stack):                                    # PR-S6-BOM-023
    s = stack
    ids = load_api(s, only=[IGBT, CAPN])
    rev, _ = bom_design(s, ids=ids, cap_n=2)
    gen(s, rev)
    snap = import_snap(s, "FIXTURE-STALE")
    c = s.call("GET", "/bom-diff", 200, params=snap_params(rev, rev, snap["id"]))["cost"]
    assert c["stale_a"] is False and c["stale_b"] is False and c["complete"] is True and c["total_a"] == "120"
    assign(s, rev, CAP, ids[CAPN], 5)                                                      # the design moved on
    c = s.call("GET", "/bom-diff", 200, params=snap_params(rev, rev, snap["id"]))["cost"]
    assert c["stale_a"] is True and c["stale_b"] is True
    assert c["complete"] is False and c["delta"] is None, c
    gen(s, rev, status=200)
    c = s.call("GET", "/bom-diff", 200, params=snap_params(rev, rev, snap["id"]))["cost"]
    assert c["stale_a"] is False and c["complete"] is True and c["total_a"] == "150"      # 100 + 5 * 10


def a91_world(s, approver_role):
    """FIXTURE: a Mode A revision with two alternates. A1 is added and approved by the local user (against A-84). A2 is
    added by the local user and approved by the second person, who holds APPROVER or not (``approver_role``). Frozen; the
    variant is then set to Mode B and a child draft made. Returns (child, parent, alternates, second person)."""
    from peep.bom.service import BomServiceImpl

    from .api_support import two_people
    other = two_people(s)
    rev, _ids = bom_design(s)
    bom = gen(s, rev)
    sw, cap = switch_line(bom), next(x for x in bom["lines"] if x["assignment_path"] == CAP)
    a1_part = locked_part(s, "FIX-A91-1", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    a2_part = locked_part(s, "FIX-A91-2")
    alts = {}
    for key, line, part in (("A1", sw, a1_part), ("A2", cap, a2_part)):
        alts[key] = s.call("POST", f"/revisions/{rev}/bom-lines/{line['id']}/alternates", 201,
                           json={"alternate_component_revision_id": part["id"]})
    s.call("POST", f"/revisions/{rev}/bom-alternates/{alts['A1']['id']}:approve", 200, json={"impact_review": REVIEW})
    if approver_role:
        s.call("PUT", f"/memberships/{other}/roles", 200, json={"roles": ["APPROVER"]})
    with psycopg.connect(s.dsn) as conn:                                                   # Mode A: no role is needed
        BomServiceImpl(conn, s.tenant).approve_alternate(user_ctx(other), uuid.UUID(rev), uuid.UUID(alts["A2"]["id"]),
                                                         REVIEW, None)
    parent = s.call("GET", f"/revisions/{rev}/boms/ENGINEERING", 200)
    assert {a["id"]: a["status"] for ln in parent["lines"] for a in ln["alternates"]} == {
        alts["A1"]["id"]: "APPROVED", alts["A2"]["id"]: "APPROVED"}
    assert "ALTERNATE_UNAPPROVED" not in {x["code"] for x in s.call(
        "GET", f"/revisions/{rev}/boms/ENGINEERING/validation", 200)["findings"]}          # Mode A: both count
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    var = s.call("GET", f"/revisions/{rev}", 200)["variant_id"]
    s.call("PUT", f"/variants/{var}/compliance-profile", 200, json={"compliance_profile": MODE_B, "asil_level": "ASIL_D"})
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    return child, rev, alts, other


@pytest.mark.parametrize("approver_role", [True, False])
def test_an_approval_copied_into_a_mode_b_child_counts_only_if_it_meets_the_mode_b_rule(stack, approver_role):   # A-91
    s = stack
    child, parent, alts, other = a91_world(s, approver_role)
    cb = s.call("GET", f"/revisions/{child}/boms/ENGINEERING", 200)
    pb = s.call("GET", f"/revisions/{parent}/boms/ENGINEERING", 200)
    old = {a["component_revision_id"]: a for ln in pb["lines"] for a in ln["alternates"]}
    got = {a["component_revision_id"]: a for ln in cb["lines"] for a in ln["alternates"]}
    assert len(got) == 2
    c1 = got[alts["A1"]["component_revision_id"]]                                          # the adder approved: lapses
    assert (c1["status"], c1["approval_record_id"]) == ("UNAPPROVED", None)
    c2 = got[alts["A2"]["component_revision_id"]]
    if approver_role:                                                                      # independent APPROVER: survives
        assert c2["status"] == "APPROVED"
        assert c2["approval_record_id"] == old[c2["component_revision_id"]]["approval_record_id"]
    else:                                                                                  # no APPROVER role: lapses
        assert (c2["status"], c2["approval_record_id"]) == ("UNAPPROVED", None)
    v = s.call("GET", f"/revisions/{child}/boms/ENGINEERING/validation", 200)
    assert len([x for x in v["findings"] if x["code"] == "ALTERNATE_UNAPPROVED"]) == (1 if approver_role else 2)
    assert v["blocks_release"]
    # the parent is untouched: Mode A approvals stay what they were there
    assert {a["status"] for ln in s.call("GET", f"/revisions/{parent}/boms/ENGINEERING", 200)["lines"]
            for a in ln["alternates"]} == {"APPROVED"}
    if not approver_role:
        return
    # the database refuses the same without the service: an APPROVED alternate on a record that breaks A-84
    sw = switch_line(cb)
    cap = next(x for x in cb["lines"] if x["assignment_path"] == CAP)
    fresh = locked_part(s, "FIX-A91-FRESH", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    adder_record = old[alts["A1"]["component_revision_id"]]["approval_record_id"]
    other_record = old[alts["A2"]["component_revision_id"]]["approval_record_id"]
    me = s.identity.user_id

    def insert(line, alt, record):
        sql = ("INSERT INTO bom.bom_alternate (tenant_id, id, bom_id, design_revision_id, bom_line_id, "
               "alternate_component_revision_id, scope, status, approval_record_id, added_by) "
               "VALUES (%s,%s,%s,%s,%s,%s,'ALL','APPROVED',%s,%s)")
        return sql, (s.tenant, uuid.uuid4(), cb["id"], child, line["id"], alt, record, me)
    with psycopg.connect(s.dsn) as c:
        for line, alt, record, code in (
                (sw, alts["A1"]["component_revision_id"], adder_record, "REVIEW_INDEPENDENCE_VIOLATION"),
                (sw, fresh["id"], other_record, "APPROVAL_POLICY_VIOLATION"),               # the record of another alternate
                (sw, alts["A2"]["component_revision_id"], other_record, "APPROVAL_POLICY_VIOLATION"),   # another main part
                (sw, fresh["id"], None, "APPROVAL_POLICY_VIOLATION")):                       # APPROVED without a record
            with pytest.raises(PortError) as e, unit_of_work(c, "peep_bom", s.tenant) as u:
                u.execute(*insert(line, alt, record))
            assert e.value.code == code, (code, e.value)
        a_new = uuid.uuid4()
        with unit_of_work(c, "peep_bom", s.tenant) as u:
            u.execute("INSERT INTO bom.bom_alternate (tenant_id, id, bom_id, design_revision_id, bom_line_id, "
                      "alternate_component_revision_id, scope, status, added_by) VALUES (%s,%s,%s,%s,%s,%s,'ALL','UNAPPROVED',%s)",
                      (s.tenant, a_new, cb["id"], child, cap["id"], fresh["id"], me))
        with pytest.raises(PortError) as e, unit_of_work(c, "peep_bom", s.tenant) as u:
            u.execute("UPDATE bom.bom_alternate SET status = 'APPROVED', approval_record_id = %s WHERE id = %s",
                      (other_record, a_new))                                               # a valid approver, another alternate
        assert e.value.code == "APPROVAL_POLICY_VIOLATION"
        with pytest.raises(PortError) as e, unit_of_work(c, "peep_bom", s.tenant) as u:    # who added it is never changed
            u.execute("UPDATE bom.bom_alternate SET added_by = %s WHERE id = %s", (other, a_new))
        assert e.value.code == "APPROVAL_POLICY_VIOLATION"


def test_the_mode_b_functions_are_owned_by_peep_integrity_like_the_other_ones(stack):                   # PR-S6-BOM-026
    with psycopg.connect(stack.dsn) as c:
        rows = dict(c.execute("SELECT p.proname, pg_get_userbyid(p.proowner) FROM pg_proc p JOIN pg_namespace n ON "
                              "n.oid = p.pronamespace WHERE n.nspname = 'bom'").fetchall())
        ref = c.execute("SELECT pg_get_userbyid(proowner) FROM pg_proc WHERE proname = 'revision_mode_b'").fetchone()[0]
    mine = {k: v for k, v in rows.items() if k in ("alternate_approval_problem", "tr_modeb_approver", "tr_modeb_alternate")}
    assert len(mine) == 3, rows
    assert set(mine.values()) == {ref} == {"peep_integrity"}, rows


def test_a_row_changed_behind_the_service_is_not_counted_approved_in_mode_b(stack):                      # PR-S6-BOM-028, -029 (P1)
    s = stack
    child, parent, alts, _other = a91_world(s, True)
    cb = s.call("GET", f"/revisions/{child}/boms/ENGINEERING", 200)
    sw = switch_line(cb)
    cap = next(x for x in cb["lines"] if x["assignment_path"] == CAP)
    a2 = next(a for a in cap["alternates"])
    assert a2["status"] == "APPROVED"
    pb = s.call("GET", f"/revisions/{parent}/boms/ENGINEERING", 200)
    adder_record = next(a["approval_record_id"] for ln in pb["lines"] for a in ln["alternates"]
                        if a["component_revision_id"] == alts["A1"]["component_revision_id"])
    fresh = locked_part(s, "FIX-R3-FRESH")

    def refused(sql, args):
        with psycopg.connect(s.dsn) as c, pytest.raises(PortError) as e, unit_of_work(c, "peep_bom", s.tenant) as u:
            u.execute(sql, args)
        assert e.value.code == "APPROVAL_POLICY_VIOLATION", e.value
    # an APPROVED row gets another approval record (of another main part): re-checked on the record change (P1)
    refused("UPDATE bom.bom_alternate SET approval_record_id = %s WHERE id = %s", (adder_record, a2["id"]))
    # another alternate part, or another line, on an APPROVED row
    refused("UPDATE bom.bom_alternate SET alternate_component_revision_id = %s WHERE id = %s", (fresh["id"], a2["id"]))
    refused("UPDATE bom.bom_alternate SET bom_line_id = %s WHERE id = %s", (sw["id"], a2["id"]))
    still = s.call("GET", f"/revisions/{child}/boms/ENGINEERING/validation", 200)
    assert len([x for x in still["findings"] if x["code"] == "ALTERNATE_UNAPPROVED"]) == 1          # A1 only
    # the main part of the line changed behind the service: the status column still says APPROVED, the rule says no
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_bom", s.tenant) as u:
        u.execute("UPDATE bom.bom_line SET component_revision_id = %s WHERE id = %s", (fresh["id"], cap["id"]))
    after = s.call("GET", f"/revisions/{child}/boms/ENGINEERING", 200)
    assert next(a for ln in after["lines"] if ln["id"] == cap["id"] for a in ln["alternates"])["status"] == "APPROVED"
    v = s.call("GET", f"/revisions/{child}/boms/ENGINEERING/validation", 200)
    unapproved = [x for x in v["findings"] if x["code"] == "ALTERNATE_UNAPPROVED"]
    assert len(unapproved) == 2 and v["blocks_release"], unapproved                                # A1 and A2 now


def test_an_approval_by_a_non_person_approver_does_not_survive_the_copy_into_mode_b(stack):             # PR-S6-BOM-029 (P4)
    from dataclasses import replace

    from peep.bom.service import BomServiceImpl
    from peep.identity import rbac
    from peep.identity.local import bootstrap

    from .api_support import two_people
    s = stack
    other = two_people(s)
    third = replace(s.identity, user_id=uuid.uuid4(), windows_user=f"PC01\\fixture-service-{uuid.uuid4().hex[:6]}")
    with psycopg.connect(s.dsn) as c:
        bootstrap(c, third)
        rbac.record_account_kind(c, s.tenant, third.user_id, "SERVICE")                      # an account that is no person
    s.call("PUT", f"/memberships/{third.user_id}/roles", 200, json={"roles": ["APPROVER"]})  # Mode A: allowed
    rev, _ = bom_design(s)
    line = switch_line(gen(s, rev))
    alt = locked_part(s, "FIX-NP-ALT", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    a = s.call("POST", f"/revisions/{rev}/bom-lines/{line['id']}/alternates", 201,
               json={"alternate_component_revision_id": alt["id"]})
    with psycopg.connect(s.dsn) as conn:
        BomServiceImpl(conn, s.tenant).approve_alternate(user_ctx(third.user_id), uuid.UUID(rev), uuid.UUID(a["id"]),
                                                         REVIEW, None)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    var = s.call("GET", f"/revisions/{rev}", 200)["variant_id"]
    s.call("PUT", f"/variants/{var}/compliance-profile", 200, json={"compliance_profile": MODE_B, "asil_level": "ASIL_D"})
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    got = switch_line(s.call("GET", f"/revisions/{child}/boms/ENGINEERING", 200))["alternates"]
    assert [(x["status"], x["approval_record_id"]) for x in got] == [("UNAPPROVED", None)]
    assert other != third.user_id


def test_cost_of_a_fresh_a_and_a_stale_b_flags_only_side_b(stack):                                       # PR-S6-BOM-029 (P15)
    s = stack
    ids = load_api(s, only=[IGBT, CAPN])
    a, _ = bom_design(s, ids=ids, cap_n=2)
    gen(s, a)
    b, _ = bom_design(s, ids=ids, cap_n=4)
    gen(s, b)
    assign(s, b, CAP, ids[CAPN], 6)                                                         # only b moves on
    snap = import_snap(s, "FIXTURE-SIDE-B-STALE")
    c = s.call("GET", "/bom-diff", 200, params=snap_params(a, b, snap["id"]))["cost"]
    assert (c["stale_a"], c["stale_b"], c["complete"], c["delta"]) == (False, True, False, None), c
