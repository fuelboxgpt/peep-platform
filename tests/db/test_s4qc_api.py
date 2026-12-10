"""S4-QC: a calculation run no longer records parameter packages in lockfile section A (DR-064 item 13; PR-S2ST-020;
DR-075, APPROVED 2026-12-10). Shared tests of the task brief's known bug types KB-1…KB-6, through HTTP against PostgreSQL.

Owner answers 2026-12-10: Q1 (a) a DRAFT run states each newer permitted range it checks that the design has not
recorded yet, and when it will be recorded; Q2 (a) in draft the range follows the newest published package until submit
or an allocation records it. Allocations and submit keep recording packages (they raise the revision ETag).

FIXTURE data only: the install starts with params.core 1.1.0 as its newest parameter package (no validity ranges,
``old_install``) and the shipped FIXTURE params.core 1.2.0 is published later; params.core 1.2.1 below is this test's own
FIXTURE copy of 1.2.0 with a tighter headroom range.
"""

import copy
import uuid

import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.knowledge.loader import load_file, publish_package
from peep.revision import lockfile
from peep.shared.canonical import sha256_hex

from .api_support import FIX
from .test_s2rel_api import freeze, pre
from .test_s2runa_api import DIRECT
from .test_s2runb_api import results, run, setup, tc05
from .test_s2st_api import HEADROOM, RANGE_ERROR, V_REQ, old_install, params_core_pins, publish

pytestmark = pytest.mark.db


def unrecorded(definition, rng, package="params.core 1.2.0"):
    """The Q1 (a) note of a DRAFT run."""
    return (f"NOTE: {definition}: the permitted range ({rng}) declared by {package} is checked here; it is recorded in "
            "the design when you submit or save an allocation")


def blocking(definition, rng, package="params.core 1.2.0"):
    """The IN_REVIEW blocking finding (P1), with the corrected wording."""
    return (f"{definition}: {package} declares a permitted range ({rng}) that this design has not recorded in its "
            "lockfile, so it cannot be frozen as it is; return the design to draft and submit it again (submitting "
            "or saving an allocation records the package)")


def snapshot(s, database, rev):
    """(version, ETag, section A as GET /revisions shows it, hash of the stored lockfile sections A–D, pin rows)."""
    r = s.client.get(f"/api/v1/revisions/{rev}")
    assert r.status_code == 200, r.text
    body = r.json()
    with psycopg.connect(database) as conn:
        secs = sha256_hex(lockfile.sections(conn, uuid.UUID(rev)))
        rows = conn.execute("SELECT package_version_id, content_hash FROM wp2.lockfile_package_pin "
                            "WHERE design_revision_id = %s ORDER BY 1", (rev,)).fetchall()
    assert r.headers["ETag"] == body["etag"]
    return body["version"], body["etag"], body["packages"], secs, rows


def tighter_core(s, version="1.2.1", minimum=0.01):
    """FIXTURE: params.core ``version``, the shipped 1.2.0 with headroom >= ``minimum`` (a later range change)."""
    params = copy.deepcopy(load_file(FIX / "params.core@1.2.0.json"))
    params["version"], params["label"] = version, f"FIXTURE test package (S4-QC: headroom >= {minimum})"
    next(d for d in params["definitions"] if d["key"] == HEADROOM)["validity"] = {"min": minimum}
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        publish_package(u, params, publisher=s.identity.user_id, tenant_id=s.tenant)


# ------------------------------------------------------------------ KB-1
def test_run_never_writes_section_a(database):
    """KB-1 (PR-S2ST-020): no run path writes a section A pin: the first run with a newer unrecorded range in play, the
    same request repeated with its Idempotency-Key, a run after a further range change, a run in IN_REVIEW and a run
    in a child draft of a design frozen before the range was published. Section A, the stored lockfile sections, the
    version and the ETag are the same before and after each, and the run's lockfile_hash is that of the sections as
    they were (AC-1)."""
    s = old_install(database)
    _, rev = setup(s, headroom=-0.1)
    publish(s, "params.core@1.2.0")
    before = snapshot(s, database, rev)
    k = uuid.uuid4().hex
    first = run(s, rev, k=k)
    assert snapshot(s, database, rev) == before and params_core_pins(database, rev) == ["1.1.0"]
    assert first["lockfile_hash"] == before[3]
    again = run(s, rev, status=200, k=k)                                  # the stored run, nothing written
    assert again["id"] == first["id"] and snapshot(s, database, rev) == before
    tighter_core(s)                                                       # a further range change
    second = run(s, rev)
    assert snapshot(s, database, rev) == before and second["plan_hash"] != first["plan_hash"]
    # IN_REVIEW (submit records 1.2.1 and raises the version; the IN_REVIEW run writes nothing)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    review = snapshot(s, database, rev)
    assert review[0] > before[0] and params_core_pins(database, rev) == ["1.1.0", "1.2.1"]
    run(s, rev)
    assert snapshot(s, database, rev) == review
    # a child draft of a design frozen before the range was published
    t = old_install(database)
    var, parent = setup(t, headroom=-0.1, resolved=False)
    run(t, parent)
    t.call("POST", f"/revisions/{parent}:submit", 200)
    freeze(t, parent)
    publish(t, "params.core@1.2.0")
    child = t.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": parent})["revision_id"]
    before_child = snapshot(t, database, child)
    out = run(t, child)
    assert out["assessment"] == "INCOMPLETE" and snapshot(t, database, child) == before_child
    assert params_core_pins(database, child) == ["1.1.0"]
    # KB-6 seam: the frozen parent still reads only its own pins (S1 T2-01): its replay reproduces
    rp = t.call("POST", f"/revisions/{parent}:replay", 201)
    assert rp["outcome"] == "REPRODUCED" and params_core_pins(database, parent) == ["1.1.0"]


# ------------------------------------------------------------------ KB-2
def test_draft_run_still_checks_the_newer_range(database):
    """KB-2 (PR-S2ST-013): without the pin the DRAFT run still reads the newer range: headroom -0.1 is ERROR
    PARAM_RANGE_VIOLATION and the verdict INCOMPLETE, as on main; the plan and inputs are those of a run after submit
    has recorded the package (same range read, AC-2)."""
    s = old_install(database)
    _, rev = setup(s, headroom=-0.1, resolved=False)
    publish(s, "params.core@1.2.0")
    out = run(s, rev)
    assert params_core_pins(database, rev) == ["1.1.0"]                   # read without being recorded
    r = tc05(results(s, out["id"]))
    assert (out["status"], out["assessment"], out["assessment_reasons"]) == \
        ("COMPLETED_WITH_FINDINGS", "INCOMPLETE", [RANGE_ERROR])
    assert (r["result"], r["code"], r["margin"]) == ("ERROR", "PARAM_RANGE_VIOLATION", None)
    assert f"{HEADROOM} = -0.1 is outside its declared validity range (>= 0)" in r["explanation"]["trace"][0]
    s.call("POST", f"/revisions/{rev}:submit", 200)
    assert params_core_pins(database, rev) == ["1.1.0", "1.2.0"]
    recorded = run(s, rev)                                                # reads the pinned 1.2.0
    assert (recorded["plan_hash"], recorded["input_snapshot_hash"], recorded["assessment"]) == \
        (out["plan_hash"], out["input_snapshot_hash"], out["assessment"])
    assert recorded["output_hash"] == out["output_hash"]


# ------------------------------------------------------------------ KB-3
def test_submit_after_run_keeps_run_current_and_freeze_passes(database):
    """KB-3 (PR-S2ST-003): a DRAFT run with the newer range unrecorded, then submit records the package: the run stays
    current (the range is in the plan, the lockfile is not part of the staleness key); the release check passes P7 and
    P8 and has no parameter-package finding in P1; a WORKING freeze (P1–P7) passes on that run and the replay
    reproduces it (AC-3)."""
    s = old_install(database)
    _, rev = setup(s, headroom=0.05)
    publish(s, "params.core@1.2.0")
    out = run(s, rev)
    assert (out["status"], out["assessment"]) == ("COMPLETED", "FEASIBLE")
    assert params_core_pins(database, rev) == ["1.1.0"]                   # the run recorded nothing
    s.call("POST", f"/revisions/{rev}:submit", 200)
    assert params_core_pins(database, rev) == ["1.1.0", "1.2.0"]          # submit did
    st = s.call("GET", f"/runs/{out['id']}", 200)["staleness"]
    assert (st["current"], st["stale_outputs"], st["stale_constraint_results"]) == (True, 0, 0)
    rc = s.call("GET", f"/revisions/{rev}/release-check", 200)
    assert [pre(rc, p)["passed"] for p in ("P7", "P8")] == [True, True]
    # P1 of RELEASE has only the DR-056 finding (FIXTURE method still DRAFT), nothing about parameter packages
    assert [f for f in pre(rc, "P1")["findings"] if "is DRAFT; a RELEASE freeze needs PUBLISHED methods" not in f] == []
    fz = freeze(s, rev)
    assert (fz["passed"], fz["assessment"], fz["run_id"], fz["run_current"]) == (True, "PASS", out["id"], True)
    assert [pre(fz, p)["passed"] for p in ("P1", "P7")] == [True, True]                 # WORKING: P1–P7
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED" and rp["runs"][0]["replay_output_hash"] == out["output_hash"]


# ------------------------------------------------------------------ KB-4
def test_allocation_and_submit_still_record_the_package(database):
    """KB-4 (DR-064 item 13): an allocation still records the package of the newer range and raises the version; a run
    does not; submit records it and raises the version (AC-4)."""
    s = old_install(database)
    _, rev = setup(s, headroom=0.05, allocate=False)
    publish(s, "params.core@1.2.0")
    v0, *_ = snapshot(s, database, rev)
    r = s.client.post(f"/api/v1/revisions/{rev}/allocations", json=DIRECT)
    assert r.status_code == 201, r.text
    v1, etag1, packages, _, _ = snapshot(s, database, rev)
    assert params_core_pins(database, rev) == ["1.1.0", "1.2.0"] and v1 > v0 and r.headers["ETag"] == etag1
    assert ("params.core", "1.2.0") in {(p["package_id"], p["version"]) for p in packages}
    # submit: a second design, run first (records nothing), then submit records the package
    t = old_install(database)
    _, rev3 = setup(t, headroom=0.05)
    publish(t, "params.core@1.2.0")
    run(t, rev3)
    w0, *_ = snapshot(t, database, rev3)
    assert params_core_pins(database, rev3) == ["1.1.0"]
    t.call("POST", f"/revisions/{rev3}:submit", 200)
    w1, *_ = snapshot(t, database, rev3)
    assert params_core_pins(database, rev3) == ["1.1.0", "1.2.0"] and w1 > w0


# ------------------------------------------------------------------ KB-5
def test_run_findings_about_unrecorded_ranges(database):
    """KB-5: a DRAFT run states each newer range it checks that the design has not recorded, in the Q1 (a) words, on
    every run until submit or an allocation records it; never the old "recorded in lockfile section A" line; no note
    when nothing is unrecorded; an IN_REVIEW run and its release check carry one blocking finding per unrecorded range, with the corrected
    wording, and no note (AC-5; PR-S4QC-002)."""
    s = old_install(database)
    _, rev = setup(s, headroom=-0.1, resolved=False)
    _, rev2 = setup(s, headroom=-0.1, resolved=False)
    s.call("POST", f"/revisions/{rev2}:submit", 200)
    publish(s, "params.core@1.2.0")
    notes = [unrecorded(HEADROOM, ">= 0"), unrecorded(V_REQ, "> 0 V")]
    for _ in range(2):                                                     # Q2 (a): still unrecorded on the next run
        out = run(s, rev)
        assert [f for f in out["findings"] if f.startswith("NOTE: ") and "permitted range" in f] == notes
        assert not [f for f in out["findings"] if "lockfile section A" in f or "now applies" in f]
    # IN_REVIEW: blocking, corrected wording, no note
    review = run(s, rev2)
    assert review["revision_state"] == "IN_REVIEW"
    blocks = [blocking(HEADROOM, ">= 0"), blocking(V_REQ, "> 0 V")]                  # every range, not the first only
    assert [f for f in review["findings"] if "declares a permitted range" in f] == blocks
    assert not [f for f in review["findings"] if "is checked here" in f or "or a run records" in f]
    p1 = pre(s.call("GET", f"/revisions/{rev2}/release-check", 200), "P1")["findings"]
    assert [f for f in p1 if "declares a permitted range" in f] == blocks
    # recorded by submit: no note any more (back in draft)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    s.call("POST", f"/revisions/{rev}:return", 200, json={"comments": "FIXTURE: continue in draft"})
    after = run(s, rev)
    assert not [f for f in after["findings"] if "permitted range" in f]
    # recorded by an allocation: no note
    t = old_install(database)
    _, rev3 = setup(t, headroom=0.05, allocate=False, resolved=False)
    publish(t, "params.core@1.2.0")
    assert t.client.post(f"/api/v1/revisions/{rev3}/allocations", json=DIRECT).status_code == 201
    assert not [f for f in run(t, rev3)["findings"] if "permitted range" in f]


# ------------------------------------------------------------------ KB-6
def test_frozen_revision_reads_only_its_pins(database):
    """KB-6 (S1 T2-01; PR-S2ST-013 plant B; PR-S4QC-001): a design frozen on params.core 1.1.0 (no ranges) with a value
    the later range forbids (headroom -0.1) keeps reading only its own pins after params.core 1.2.0 is published: its
    replay reproduces the frozen run's output, nothing is pinned, and the newer range does not reach it (no finding).
    A frozen revision that read like a draft would take 1.2.0's range and the replay would differ."""
    s = old_install(database)
    _, rev = setup(s, headroom=-0.1, resolved=False)
    out = run(s, rev)
    r = tc05(results(s, out["id"]))
    assert r["code"] != "PARAM_RANGE_VIOLATION"                           # 1.1.0 declares no range
    s.call("POST", f"/revisions/{rev}:submit", 200)
    assert freeze(s, rev)["passed"] is True
    publish(s, "params.core@1.2.0")
    before = params_core_pins(database, rev)
    assert before == ["1.1.0"]
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED"
    assert [x["replay_output_hash"] for x in rp["runs"]] == [out["output_hash"]]
    assert params_core_pins(database, rev) == before
