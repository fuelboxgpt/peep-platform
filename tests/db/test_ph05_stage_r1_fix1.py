"""PH-05-STAGE-R1-FIX1: the fix round after the PH-05 stage review, round 1 (tasks/PH-05/STAGE-REVIEW-R1.md; owner
answers A-52 … A-59 in tasks/PH-05/OWNER-ANSWERS-R1.md). Through the HTTP API, the install command and the database as
the module roles, as the PH-05 tests before it. Users, requirements, rationales and decision references are FIXTURE.

Known bug types of the brief (shared tests, written before the fix):

* K1 (FND-002, A-53) the writer of a work product's ASIL change (its tag-change record) can still review or approve it;
* K2 (FND-003, A-54) a Mode B release passes while content of a kind without change producer exists in the design;
* K3 (FND-007, A-56) the sign-in mode (``auth_mode``) of a user account can be changed after creation;
* K4 (FND-011) ``asil_basis`` reports ASSIGNED for a design whose ASIL level is UNKNOWN (API half; the contract half is
  in ``tests/api/test_ph05_stage_r1_fix1_contract.py``);
* K6 (FND-014 … FND-017) the planted defects M02, M03, M14, M18, M21 and M23 of the stage review survive.

Then the Minors: FND-006 (the A-26 check of ``install_roles`` on an install upgraded with a Mode B variant), FND-008
(``roles`` before ``administrator`` on such an install), FND-012 (``administrator`` writes its audit event).
"""

import os
import uuid

import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.identity import install, rbac
from peep.shared.errors import PortError

from . import test_wp05_001_wt1_core as core
from .test_wp05_001_core_fix1 import audits, changes, env_of
from .test_wp05_001_wt1_core import (
    MODE_B,
    REQ,
    User,
    approval_body,
    as_superuser,
    board,
    change,
    codes,
    refused_in_db,
    requirement,
    review_body,
    revision,
    roles,
    tag,
)

bare, stack, full = core.bare, core.stack, core.full          # the PH-05 fixtures (a fresh install; two people; packages)

pytestmark = pytest.mark.db
ALL = ["AUTHOR", "REVIEWER", "SAFETY_MANAGER", "APPROVER", "ADMINISTRATOR"]
REVIEW_INSERT = ("INSERT INTO wp2.review (tenant_id, id, design_revision_id, subject_kind, subject_id, subject_fingerprint, "
                 "round, author_id, author_ids, reviewer_id, verdict) VALUES (%s,%s,%s,%s,%s,%s,1,NULL,'{}',%s,'ACCEPT')")


def fingerprint(s, rev: str, item: str) -> str:
    from peep.revision import trace
    with psycopg.connect(s.dsn) as conn, unit_of_work(conn, "peep_wp2", s.tenant) as c:
        return trace.fingerprint(c, uuid.UUID(rev), REQ, uuid.UUID(item))


# ------------------------------------------------------------------ K1 (FND-002, A-53)
def test_k1_the_writer_of_an_asil_change_is_an_author_and_never_its_reviewer_or_approver(stack):
    """A-53: whoever sets or lowers the ASIL of a work product counts as one of its authors, so that person can neither
    review nor approve it in Mode B (probe S1 of the stage review: lower ASIL_D to QM, then review and approve alone)."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-PLT-001")
    tag(stack, rev, a, asil="ASIL_D")
    x = User(stack, "lowerer")
    roles(stack, x.id, "AUTHOR", "REVIEWER", "APPROVER", "SAFETY_MANAGER")
    tag(x, rev, a, asil="QM")                                                  # X (an APPROVER) lowers it (A-25)
    refused = x.call("POST", f"/revisions/{rev}/reviews", 403, json=review_body(a))
    assert refused["code"] == "REVIEW_INDEPENDENCE_VIOLATION" and x.id in refused["detail"]
    assert refused["details"] == {"user": x.id, "subject": a}           # refused by the service, before the database
    reviewer = User(stack, "reviewer")
    roles(stack, reviewer.id, "REVIEWER")
    rv = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    assert set(rv["author_ids"]) == {stack.id, x.id} and rv["independent"] is True
    refused = x.call("POST", f"/revisions/{rev}/approvals", 403, json=approval_body(a, rv["id"]))
    assert refused["code"] == "REVIEW_INDEPENDENCE_VIOLATION"
    # FND-021 (stage review R2, plant N30): refused by the service, before the database (which answers with the same
    # code but without these details)
    assert refused["details"] == {"user": x.id, "subject": a}
    assert "NO_INDEPENDENT_APPROVAL" in codes(board(stack, rev)["release_blockers"])
    # raising (setting) an ASIL makes the writer an author too
    b = requirement(stack, rev, "REQ-PLT-002")
    tag(stack, rev, b, asil=None)
    tag(x, rev, b, asil="ASIL_B")
    assert x.call("POST", f"/revisions/{rev}/reviews", 403, json=review_body(b))["code"] == "REVIEW_INDEPENDENCE_VIOLATION"


def test_k1_an_approver_who_writes_the_asil_after_the_round_is_refused_by_the_service(stack):
    """A-53 at sign-off time (task review PH-05-STAGE-R2-FIX1 r1 001; stage review R2 FND-021, plant N30 as worded
    there): the approver writes the item's ASIL after the review round was recorded, so they are not among the round's
    stored authors but are among the item's authors now. The service refuses the sign-off itself (its ``details``), not
    only the database."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-PLT-001")
    tag(stack, rev, a, asil="ASIL_D")
    reviewer = User(stack, "reviewer")
    roles(stack, reviewer.id, "REVIEWER")
    rv = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    x = User(stack, "late-writer")
    roles(stack, x.id, "AUTHOR", "APPROVER")
    assert x.id not in rv["author_ids"]
    tag(x, rev, a, asil="ASIL_C")                                              # after the round: X is an author now
    refused = x.call("POST", f"/revisions/{rev}/approvals", 403, json=approval_body(a, rv["id"]))
    assert refused["code"] == "REVIEW_INDEPENDENCE_VIOLATION"
    assert refused["details"] == {"user": x.id, "subject": a}           # the service's refusal, before the database


def test_k1_the_database_counts_the_asil_writer_among_the_authors(stack):
    """A-53 in the database (migration 0031): a review round or an approval written around the service, by the writer of
    the item's ASIL change, is refused by the 0029 checks because the writer is now a recorded author."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-PLT-001")
    tag(stack, rev, a, asil="ASIL_D")
    x = User(stack, "lowerer")
    roles(stack, x.id, "AUTHOR", "REVIEWER", "APPROVER")
    tag(x, rev, a, asil="ASIL_C")
    fp = fingerprint(stack, rev, a)
    code = refused_in_db(stack, REVIEW_INSERT, (stack.tenant, uuid.uuid4(), rev, REQ, a, fp, x.id))
    assert code == "REVIEW_INDEPENDENCE_VIOLATION"
    reviewer = User(stack, "reviewer")
    roles(stack, reviewer.id, "REVIEWER")
    rv = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    code = refused_in_db(stack, "INSERT INTO wp2.approval_record (tenant_id, id, design_revision_id, subject_kind, "
                         "subject_id, review_id, approver_id, approval_role, decision) "
                         "VALUES (%s,%s,%s,%s,%s,%s,%s,'APPROVER','APPROVED')",
                         (stack.tenant, uuid.uuid4(), rev, REQ, a, rv["id"], x.id))
    assert code == "REVIEW_INDEPENDENCE_VIOLATION"
    with psycopg.connect(stack.dsn) as conn, unit_of_work(conn, "peep_wp2", stack.tenant) as c:
        rows = c.execute("SELECT user_id::text, basis FROM wp2.work_product_author WHERE entity_id = %s ORDER BY basis",
                         (a,)).fetchall()
    assert (x.id, "ASIL_CHANGED") in rows and (stack.id, "ASIL_CHANGED") in rows and (stack.id, "CREATED") in rows


def test_k1_one_person_may_still_review_and_sign_both_roles_of_another_authors_item(stack):
    """A-53, second half: one person may hold REVIEWER, APPROVER and SAFETY_MANAGER and give all three for an item they
    did not write (as built; probe S2)."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-PLT-001")
    tag(stack, rev, a, asil="ASIL_D")
    y = User(stack, "all-roles")
    roles(stack, y.id, "REVIEWER", "APPROVER", "SAFETY_MANAGER")
    rv = y.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    y.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"]))
    y.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"], role="SAFETY_MANAGER"))
    assert board(stack, rev)["release_blockers"] == []


# ------------------------------------------------------------------ review r1 PR-002 (owner answer (a), 2026-12-18)
def item_of(b: dict, entity: str) -> dict:
    return next(i for st in b["stages"] for i in st["items"] if i["entity_id"] == entity)


def test_pr002_a_reviewer_who_writes_the_asil_after_reviewing_is_shown_not_independent_now(stack):
    """Review r1 PR-002 / probe P3 through the routes: a reviewer holding AUTHOR, REVIEWER and APPROVER reviews; another
    person signs both roles; then the reviewer raises the item's ASIL and lowers it back, so the round stays current (not
    STALE). The gate counts the round out (A-53, N-03); the review list keeps the stored ``independent`` and says
    ``independent_now`` false, in the list, for one subject, and for the earlier rounds too."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-RV-001")
    tag(stack, rev, a, asil="ASIL_B")
    r = User(stack, "reviewer")
    roles(stack, r.id, "AUTHOR", "REVIEWER", "APPROVER")
    rv = r.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    assert (rv["independent"], rv["independent_now"]) == (True, True)
    signer = User(stack, "signer")
    roles(stack, signer.id, "APPROVER", "SAFETY_MANAGER")
    signer.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"]))
    signer.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"], role="SAFETY_MANAGER"))
    assert board(stack, rev)["release_blockers"] == []
    tag(r, rev, a, asil="ASIL_C")
    tag(r, rev, a, asil="ASIL_B")                                        # back: the round is current again
    b = board(stack, rev)
    assert item_of(b, a)["review_state"] == "APPROVED"                   # the stored review state is kept
    assert codes(b["release_blockers"]) == ["NO_INDEPENDENT_APPROVAL", "NO_SAFETY_APPROVAL"], b["release_blockers"]
    listed = stack.call("GET", f"/revisions/{rev}/reviews", 200)["items"]
    assert [(x["round"], x["independent"], x["independent_now"]) for x in listed] == [(1, True, False)]
    one = stack.call("GET", f"/revisions/{rev}/reviews?subject_id={a}", 200)["items"]
    assert [(x["independent"], x["independent_now"]) for x in one] == [(True, False)]


def test_pr002_independent_now_is_never_true_for_a_round_that_was_not_independent(stack):
    """``independent_now`` implies ``independent``: Mode A, an author reviewing their own item (not independent then, not
    now); another person's review stays independent now while nobody else writes."""
    rev = revision(stack)
    a = requirement(stack, rev, "REQ-RV-002")
    own = stack.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    assert (own["independent"], own["independent_now"]) == (False, False)
    other = User(stack, "other")
    second = other.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a, rnd=2))
    assert (second["independent"], second["independent_now"]) == (True, True)
    change(other, rev, "REQ-RV-002")                                     # the second reviewer now changes the content
    listed = stack.call("GET", f"/revisions/{rev}/reviews", 200)["items"]
    assert [(x["round"], x["independent"], x["independent_now"]) for x in listed] == [(1, False, False), (2, True, False)]


# ------------------------------------------------------------------ N-15 (owner answer (a), 2026-12-18): counts_now
def signoffs(s, rev: str) -> list[tuple]:
    return [(x["approval_role"], x["decision"], x["stale"], x["counts_now"])
            for x in s.call("GET", f"/revisions/{rev}/approvals", 200)["items"]]


def test_n15_a_signer_who_writes_the_asil_after_signing_no_longer_counts_now(stack):
    """N-15 / RESULT_r2 §3.1 sweep probe through the routes: reviewer R; signer S (AUTHOR, APPROVER, SAFETY_MANAGER) signs
    both roles, then lowers the ASIL and sets it back (nothing STALE). The gate drops both sign-offs; the sign-off list
    keeps decision and stale as recorded and says ``counts_now`` false; the round stays independent now."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-SO-001")
    tag(stack, rev, a, asil="ASIL_B")
    r = User(stack, "reviewer")
    roles(stack, r.id, "REVIEWER")
    signer = User(stack, "signer")
    roles(stack, signer.id, "AUTHOR", "APPROVER", "SAFETY_MANAGER")
    rv = r.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    first = signer.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"]))
    assert first["counts_now"] is True
    signer.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"], role="SAFETY_MANAGER"))
    assert signoffs(stack, rev) == [("APPROVER", "APPROVED", False, True), ("SAFETY_MANAGER", "APPROVED", False, True)]
    assert board(stack, rev)["release_blockers"] == []
    tag(signer, rev, a, asil="ASIL_C")
    tag(signer, rev, a, asil="ASIL_B")
    assert signoffs(stack, rev) == [("APPROVER", "APPROVED", False, False), ("SAFETY_MANAGER", "APPROVED", False, False)]
    one = stack.call("GET", f"/revisions/{rev}/approvals?subject_id={a}", 200)["items"]
    assert [x["counts_now"] for x in one] == [False, False]
    b = board(stack, rev)
    assert item_of(b, a)["review_state"] == "APPROVED"
    assert codes(b["release_blockers"]) == ["NO_INDEPENDENT_APPROVAL", "NO_SAFETY_APPROVAL"], b["release_blockers"]
    listed = stack.call("GET", f"/revisions/{rev}/reviews", 200)["items"]
    assert [(x["independent"], x["independent_now"]) for x in listed] == [(True, True)]


def test_n15_a_safety_manager_who_changes_the_content_and_back_alone_stops_counting(stack):
    """The safety manager changes the requirement and changes it back: only that sign-off stops counting; the APPROVER's
    still counts; the gate reports NO_SAFETY_APPROVAL only. A newer record of a role supersedes an older one (which then
    does not count), and a REJECTED record never counts."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-SO-002", "FIXTURE original")
    tag(stack, rev, a, asil="ASIL_B")
    r = User(stack, "reviewer")
    roles(stack, r.id, "REVIEWER", "APPROVER")
    sm = User(stack, "safety")
    roles(stack, sm.id, "AUTHOR", "SAFETY_MANAGER")
    rv = r.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    r.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"], decision="REJECTED"))
    r.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"]))
    sm.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"], role="SAFETY_MANAGER"))
    change(sm, rev, "REQ-SO-002", "FIXTURE changed")
    change(sm, rev, "REQ-SO-002", "FIXTURE original")
    assert signoffs(stack, rev) == [("APPROVER", "REJECTED", False, False), ("APPROVER", "APPROVED", False, True),
                                    ("SAFETY_MANAGER", "APPROVED", False, False)]
    r.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"]))   # a newer APPROVER record
    assert signoffs(stack, rev)[1:] == [("APPROVER", "APPROVED", False, False), ("SAFETY_MANAGER", "APPROVED", False, False),
                                        ("APPROVER", "APPROVED", False, True)]               # only the newest counts
    assert codes(board(stack, rev)["release_blockers"]) == ["NO_SAFETY_APPROVAL"]


# ------------------------------------------------------------------ review r2 PR-007 (owner answer (a), 2026-12-18)
def needs(s, rev: str, subject: str | None = None) -> list[tuple]:
    """(role, decision, counts_now, needed_for_release) of each sign-off, oldest first."""
    q = f"?subject_id={subject}" if subject else ""
    return [(x["approval_role"], x["decision"], x["counts_now"], x["needed_for_release"])
            for x in s.call("GET", f"/revisions/{rev}/approvals{q}", 200)["items"]]


def test_pr007_a_safety_manager_sign_off_the_release_check_does_not_need_is_not_needed_for_release(stack):
    """Review r2 PR-007 case 1 (probe P3b) through the routes: on a QM item the release check asks for an APPROVER only;
    a SAFETY_MANAGER who signed and then changed the item and changed it back no longer counts, but the check does not
    need that sign-off, so ``needed_for_release`` is false and the release-blocker list is empty — the page marks only
    sign-offs that are needed (screen and check agree). On an ASIL B item of the same design the same sign-off is
    needed, and its loss is the one blocker. A superseded record of a role is not needed (only the newest one is read)."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True, level="QM")
    qm = requirement(stack, rev, "REQ-PR7-001", "FIXTURE original")
    tag(stack, rev, qm, asil="QM")
    b = requirement(stack, rev, "REQ-PR7-002", "FIXTURE original")
    tag(stack, rev, b, asil="ASIL_B")
    r = User(stack, "reviewer")
    roles(stack, r.id, "REVIEWER", "APPROVER")
    sm = User(stack, "safety")
    roles(stack, sm.id, "AUTHOR", "SAFETY_MANAGER")
    for item in (qm, b):
        rv = r.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(item))
        r.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(item, rv["id"]))
        out = sm.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(item, rv["id"], role="SAFETY_MANAGER"))
        assert (out["counts_now"], out["needed_for_release"]) == (True, item == b)       # the create response too
    assert board(stack, rev)["release_blockers"] == []
    for key in ("REQ-PR7-001", "REQ-PR7-002"):
        change(sm, rev, key, "FIXTURE changed")
        change(sm, rev, key, "FIXTURE original")                       # back: nothing STALE, SM now an author
    assert needs(stack, rev, qm) == [("APPROVER", "APPROVED", True, True), ("SAFETY_MANAGER", "APPROVED", False, False)]
    assert needs(stack, rev, b) == [("APPROVER", "APPROVED", True, True), ("SAFETY_MANAGER", "APPROVED", False, True)]
    blockers = board(stack, rev)["release_blockers"]
    assert codes(blockers) == ["NO_SAFETY_APPROVAL"] and "REQ-PR7-002" in blockers[0], blockers   # the QM item: none
    rv_qm = stack.call("GET", f"/revisions/{rev}/reviews?subject_id={qm}", 200)["items"][0]["id"]
    r.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(qm, rv_qm))    # a newer APPROVER record
    assert needs(stack, rev, qm) == [("APPROVER", "APPROVED", False, False), ("SAFETY_MANAGER", "APPROVED", False, False),
                                     ("APPROVER", "APPROVED", True, True)]


def test_pr007_no_sign_off_is_needed_where_the_release_check_does_not_apply(stack, database):
    """Review r2 PR-007 case 2 (probe P1) through the routes: on a design whose profile is UNKNOWN (created before 0029,
    FIXTURE) of a variant that never was Mode B, the release check does not apply (``platform.revision_mode_b`` false),
    so no sign-off is needed for release, whatever ``counts_now`` says — UNKNOWN is not taken as Mode B here; nor on a
    Mode A design. On an UNKNOWN design of a Mode B variant the check applies and the APPROVER sign-off is needed."""
    def signed(rev: str, key: str, reviewer) -> str:
        a = requirement(stack, rev, key)
        rv = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
        return other.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"]))["id"]

    other = User(stack, "other")
    rev_a = revision(stack)                                                  # a variant that never was Mode B
    as_superuser(database, "UPDATE wp2.design_revision SET compliance_profile = NULL, asil_level = NULL WHERE id = %s",
                 (rev_a,))
    signed(rev_a, "REQ-PR7-010", stack)                                      # the author reviews their own item
    assert needs(stack, rev_a) == [("APPROVER", "APPROVED", False, False)]  # not independent; not needed either
    assert board(stack, rev_a)["release_blockers"] == []
    rev_g = revision(stack)                                                  # Mode A (GENERAL_PE)
    signed(rev_g, "REQ-PR7-011", stack)
    assert needs(stack, rev_g) == [("APPROVER", "APPROVED", False, False)]
    assert board(stack, rev_g)["release_blockers"] == []
    roles(stack, stack.id, "AUTHOR")
    roles(stack, other.id, "REVIEWER", "APPROVER")
    rev_b = revision(stack, mode_b=True)                                     # UNKNOWN on a Mode B variant: the check applies
    as_superuser(database, "UPDATE wp2.design_revision SET compliance_profile = NULL, asil_level = NULL WHERE id = %s",
                 (rev_b,))
    a = requirement(stack, rev_b, "REQ-PR7-012")
    tag(stack, rev_b, a, asil="QM")
    rv = other.call("POST", f"/revisions/{rev_b}/reviews", 201, json=review_body(a))
    other.call("POST", f"/revisions/{rev_b}/approvals", 201, json=approval_body(a, rv["id"]))
    assert needs(stack, rev_b) == [("APPROVER", "APPROVED", True, True)]
    assert codes(board(stack, rev_b)["release_blockers"]) == ["PROFILE_UNKNOWN"]


def test_pr007_the_sign_off_of_an_untagged_requirement_is_needed_for_release(stack):
    """Stage review R2 FND-021 (plant N33): the Mode B release check covers every requirement, tagged or not, so the
    APPROVER sign-off of an untagged requirement is ``needed_for_release``; once its signer writes the requirement and
    back it stops counting, stays needed, and the release-blocker list names it."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True, level="QM")
    a = requirement(stack, rev, "REQ-PR7-020", "FIXTURE original")             # no tag
    r = User(stack, "reviewer")
    roles(stack, r.id, "REVIEWER")
    ap = User(stack, "approver")
    roles(stack, ap.id, "AUTHOR", "APPROVER")
    rv = r.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    out = ap.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"]))
    assert (out["counts_now"], out["needed_for_release"]) == (True, True)
    assert needs(stack, rev, a) == [("APPROVER", "APPROVED", True, True)]
    change(ap, rev, "REQ-PR7-020", "FIXTURE changed")
    change(ap, rev, "REQ-PR7-020", "FIXTURE original")                        # back: nothing STALE, approver an author
    assert needs(stack, rev, a) == [("APPROVER", "APPROVED", False, True)]
    blockers = board(stack, rev)["release_blockers"]
    assert any(b.startswith("NO_INDEPENDENT_APPROVAL") and "REQ-PR7-020" in b for b in blockers), blockers


# ------------------------------------------------------------------ K2 (FND-003, A-54)
def test_k2_a_mode_b_release_is_blocked_while_untracked_content_exists(full):
    """A-54 (A-34, A-45): a Mode B design that holds content of a kind without change producer — here a real structure
    built through the routes, nothing of it tagged or linked — is blocked, with one line per kind; requirements alone,
    approved, are not; Mode A has no gate."""
    s = full
    from .test_api import structure

    roles(s, s.id, "AUTHOR")
    rev = revision(s, mode_b=True, level="QM")
    a = requirement(s, rev, "REQ-PLT-001")
    tag(s, rev, a, asil="QM")
    y = User(s, "reviewer")
    roles(s, y.id, "REVIEWER", "APPROVER")
    rv = y.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    y.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"]))
    assert board(s, rev)["release_blockers"] == []                         # requirements only: nothing untracked
    structure(s, rev)
    blockers = board(s, rev)["release_blockers"]
    assert set(codes(blockers)) == {"CHANGE_TRACKING_MISSING"}, blockers
    kinds = {b.split()[1] for b in blockers}
    assert "DESIGN_OBJECT" in kinds and REQ not in kinds, blockers
    assert all("no change producer" in b for b in blockers)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    p1 = next(p for p in s.call("GET", f"/revisions/{rev}/release-check", 200)["preconditions"] if p["precondition"] == "P1")
    assert any("MODE_B_GATE: CHANGE_TRACKING_MISSING" in f for f in p1["findings"]), p1
    rev_a = revision(s)                                                     # Mode A: the same content, no gate
    structure(s, rev_a)
    assert board(s, rev_a)["release_blockers"] == []


def untracked_registry_kinds(s, rev: str) -> set[str]:
    """The design's registry kinds of mutability class CONTENT that no change producer covers (the A-54 set), read from
    the registry tables themselves (not through the gate's query)."""
    from peep.revision import trace
    with psycopg.connect(s.dsn) as conn, unit_of_work(conn, "peep_wp2", s.tenant) as c:
        kinds = {r[0] for r in c.execute(
            "SELECT DISTINCT e.kind FROM platform.entity e JOIN platform.entity_kind k ON k.kind = e.kind "
            "WHERE e.design_revision_id = %s AND k.mutability_class = 'CONTENT'", (rev,)).fetchall()}
    return kinds - set(trace.TRACKED_KINDS)


def test_k2_every_untracked_kind_blocks_also_in_a_design_without_tags_or_requirements(full):
    """A-54 word for word (stage review R2 FND-020, plants N07 and N08): the blocker lines name exactly the design's
    untracked content kinds (each kind once, every kind the registry holds for it, not one example), and they are
    reported for a Mode B design that has a structure and no tag and no requirement at all."""
    s = full
    from .test_api import structure

    roles(s, s.id, "AUTHOR")
    for with_requirement in (True, False):
        rev = revision(s, mode_b=True, level="QM")
        if with_requirement:
            a = requirement(s, rev, "REQ-PLT-001")
            tag(s, rev, a, asil="QM")
        structure(s, rev)
        expected = untracked_registry_kinds(s, rev)
        assert len(expected) >= 2, expected                          # the structure holds several kinds
        blockers = [b for b in board(s, rev)["release_blockers"] if b.startswith("CHANGE_TRACKING_MISSING")]
        reported = [b.split()[1] for b in blockers]
        assert sorted(reported) == sorted(expected), (with_requirement, blockers)


def test_n04_an_asil_writer_alone_does_not_make_an_untracked_item_reviewable(stack, database):
    """N-04 (seam of A-53 with REVIEW_AUTHOR_UNKNOWN, review FND-007 of WP-05-001-CORE): an item of a kind without change
    producer (FIXTURE DESIGN_OBJECT registry row) whose only recorded author is the writer of its ASIL is still not
    reviewable in Mode B — by the service and by the database — also in a child draft (the writer is copied as an ASIL
    writer, not as an inheritor of the content)."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True, level="QM")
    obj = uuid.uuid4()
    as_superuser(database, "INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                 "design_revision_id) VALUES (%s,%s,'DESIGN_OBJECT',true,'CONTENT',%s)", (stack.tenant, obj, rev))
    tag(stack, rev, str(obj), "V-DESIGN", "QM", kind="DESIGN_OBJECT")
    reviewer = User(stack, "reviewer")
    roles(stack, reviewer.id, "REVIEWER")
    body = review_body(str(obj), kind="DESIGN_OBJECT")
    r = reviewer.call("POST", f"/revisions/{rev}/reviews", 409, json=body)
    assert (r["code"], r["details"]) == ("REVIEW_AUTHOR_UNKNOWN", {"subject": str(obj)})   # the service's refusal
    code = refused_in_db(stack, REVIEW_INSERT, (stack.tenant, uuid.uuid4(), rev, "DESIGN_OBJECT", obj, "0" * 64,
                                                reviewer.id))
    assert code == "REVIEW_AUTHOR_UNKNOWN"


def test_n04_a_child_draft_keeps_the_parents_asil_writer_as_an_author(stack, database):
    """A-53 across the child-draft copy (N-04): the writer of a requirement's ASIL in the parent is copied as an ASIL
    writer (not as an inheritor of the content) and stays unable to review it in the child; the creator is INHERITED."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    a = requirement(stack, rev, "REQ-PLT-001")
    x = User(stack, "tagger")
    roles(stack, x.id, "AUTHOR", "REVIEWER")
    tag(x, rev, a, asil="ASIL_B")
    core.frozen_fixture(database, rev)
    child = stack.call("POST", f"/variants/{stack.variant}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    (copy,) = [r["id"] for r in stack.call("GET", f"/revisions/{child}/requirements", 200)["items"]]
    with psycopg.connect(stack.dsn) as conn, unit_of_work(conn, "peep_wp2", stack.tenant) as c:
        rows = c.execute("SELECT user_id::text, basis FROM wp2.work_product_author WHERE design_revision_id = %s "
                         "AND entity_id = %s ORDER BY basis", (child, copy)).fetchall()
    assert rows == [(x.id, "ASIL_CHANGED"), (stack.id, "INHERITED")]
    assert x.call("POST", f"/revisions/{child}/reviews", 403, json=review_body(copy))["code"] == \
        "REVIEW_INDEPENDENCE_VIOLATION"


# ------------------------------------------------------------------ K3 (FND-007, A-56)
def test_k3_the_sign_in_mode_of_an_account_is_recorded_once(stack):
    """A-56: the identity module's own role cannot change an account's ``auth_mode`` (probe S6: OIDC and back, then
    INSTALL_ROLES was accepted); the same value, and the other columns, still update."""
    u = stack.identity.user_id
    flip = ("UPDATE platform.user_account SET auth_mode = 'OIDC', oidc_issuer = 'https://fixture.invalid', "
            "oidc_subject = 'fixture' WHERE user_id = %s")
    assert refused_in_db(stack, flip, (u,), role="peep_identity") == "RECORD_IMMUTABLE"
    with psycopg.connect(stack.dsn) as conn, unit_of_work(conn, "peep_identity", stack.tenant) as c:
        c.execute("UPDATE platform.user_account SET auth_mode = auth_mode, display_name = display_name WHERE user_id = %s",
                  (u,))
        assert c.execute("SELECT auth_mode FROM platform.user_account WHERE user_id = %s", (u,)).fetchone() == \
            ("LOCAL_SINGLE_USER",)


def test_k3_an_account_stored_with_another_sign_in_mode_cannot_be_set_to_local(stack, database):
    """A-56, the other direction (stage review R2 FND-019, plant N04): an account stored with ``OIDC`` (FIXTURE row)
    cannot be switched to ``LOCAL_SINGLE_USER`` — the mode the INSTALL_ROLES rule of migration 0030 depends on."""
    u = uuid.uuid4()
    as_superuser(database, "INSERT INTO platform.user_account (user_id, display_name, auth_mode, oidc_issuer, oidc_subject, "
                 "account_kind, home_tenant_id) VALUES (%s,'fixture-oidc','OIDC','https://fixture.invalid',%s,'PERSON',%s)",
                 (u, f"fixture-{u}", stack.tenant))
    as_superuser(database, "INSERT INTO platform.membership (tenant_id, user_id, roles) VALUES (%s,%s,'{AUTHOR}')",
                 (stack.tenant, u))
    with psycopg.connect(stack.dsn) as conn, unit_of_work(conn, "peep_identity", stack.tenant) as c:
        assert c.execute("SELECT auth_mode FROM platform.user_account WHERE user_id = %s", (u,)).fetchone() == ("OIDC",)
    to_local = ("UPDATE platform.user_account SET auth_mode = 'LOCAL_SINGLE_USER', oidc_issuer = NULL, "
                "oidc_subject = NULL WHERE user_id = %s")
    assert refused_in_db(stack, to_local, (u,), role="peep_identity") == "RECORD_IMMUTABLE"


# ------------------------------------------------------------------ K4 (FND-011), API half
def test_k4_asil_basis_is_not_reported_while_the_asil_level_is_unknown(stack, database):
    """UNKNOWN is never defaulted: on a design whose ASIL level is UNKNOWN (created before 0029, FIXTURE) a tag's ASIL is
    neither ASSIGNED nor ASSUMED; once an APPROVER sets the level the basis follows it (probe S7)."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)
    as_superuser(database, "UPDATE wp2.design_revision SET compliance_profile = NULL, asil_level = NULL WHERE id = %s",
                 (rev,))
    a = requirement(stack, rev, "REQ-PLT-001")
    out = tag(stack, rev, a, asil="ASIL_B")
    assert (out["asil"], out["asil_basis"]) == ("ASIL_B", None)
    (item,) = board(stack, rev)["stages"][0]["items"]
    assert (item["asil"], item["asil_basis"]) == ("ASIL_B", None)
    approver = User(stack, "approver")
    roles(stack, approver.id, "APPROVER")
    approver.call("PUT", f"/revisions/{rev}/compliance-profile", 200,
                  json={"compliance_profile": MODE_B, "asil_level": "ASIL_D", "rationale": "FIXTURE"})
    (item,) = board(stack, rev)["stages"][0]["items"]
    assert (item["asil"], item["asil_basis"]) == ("ASIL_B", "ASSIGNED")


# ------------------------------------------------------------------ K6 (FND-014 … FND-017)
def test_m03_an_approver_who_changed_the_item_after_signing_no_longer_counts(stack):
    """FND-014 (M03): the approver signs, then changes the item and changes it back to the reviewed text, so the round is
    not stale; the approver is now among the item's authors and the approval no longer counts."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True, level="QM")
    a = requirement(stack, rev, "REQ-PLT-001", "FIXTURE reviewed text")
    tag(stack, rev, a, asil="QM")
    reviewer, approver = User(stack, "reviewer"), User(stack, "approver")
    roles(stack, reviewer.id, "REVIEWER")
    roles(stack, approver.id, "APPROVER", "AUTHOR")
    rv = reviewer.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    approver.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"]))
    assert board(stack, rev)["release_blockers"] == []
    change(approver, rev, "REQ-PLT-001", "FIXTURE changed by the approver")
    change(approver, rev, "REQ-PLT-001", "FIXTURE reviewed text")             # back to the reviewed content
    bd = board(stack, rev)
    assert bd["stages"][0]["items"][0]["review_state"] == "APPROVED"           # not stale: same content
    assert codes(bd["release_blockers"]) == ["NO_INDEPENDENT_APPROVAL"], bd["release_blockers"]


def test_m02_a_stale_approval_never_counts(stack):
    """FND-017 (M02): ``SubjectState.approved_by`` refuses a stale approval. Through the routes a stale approval on the
    latest round always comes with a stale round (same fingerprint and ASIL comparison), which the gate reports first
    (REVIEW_STALE), so the clause is defence in depth; this test asks the port function the gate calls (N-07)."""
    from peep.revision.vmodel import _read
    from peep.workflow import review

    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True, level="QM")
    a = requirement(stack, rev, "REQ-PLT-001")
    tag(stack, rev, a, asil="QM")
    y = User(stack, "signer")
    roles(stack, y.id, "REVIEWER", "APPROVER")
    rv = y.call("POST", f"/revisions/{rev}/reviews", 201, json=review_body(a))
    y.call("POST", f"/revisions/{rev}/approvals", 201, json=approval_body(a, rv["id"]))
    with psycopg.connect(stack.dsn) as conn, unit_of_work(conn, "peep_wp2", stack.tenant) as c:
        st = _read(c, stack.tenant, uuid.UUID(rev)).states[uuid.UUID(a)]
    assert st.approved_by("APPROVER")
    from dataclasses import replace
    stale = {r: replace(x, stale=True) for r, x in st.newest_by_role.items()}
    assert not review.SubjectState(st.state, st.latest_round, st.latest, False, stale, st.authors).approved_by("APPROVER")
    change(stack, rev, "REQ-PLT-001")                                          # the real path: round and sign-off stale
    assert codes(board(stack, rev)["release_blockers"]) == ["REVIEW_STALE"]


def test_m14_a_variant_that_left_mode_b_keeps_the_mode_b_rules_for_its_unknown_revisions(stack, database):
    """FND-016 b (M14): a revision of UNKNOWN profile on a variant that was Mode B and left it with an owner decision
    reference keeps the Mode B rules: a member without AUTHOR is refused, the board blocks (probe S10)."""
    roles(stack, stack.id, "AUTHOR", "APPROVER")
    rev = revision(stack, mode_b=True)
    as_superuser(database, "UPDATE wp2.design_revision SET compliance_profile = NULL, asil_level = NULL WHERE id = %s",
                 (rev,))
    stack.call("PUT", f"/variants/{stack.variant}/compliance-profile", 200,
               json={"compliance_profile": "GENERAL_PE", "asil_level": None, "decision_ref": "ADR-999"})
    member = User(stack, "member")
    roles(stack, member.id, "REVIEWER")
    r = member.call("POST", f"/revisions/{rev}/requirements", 403,
                    json={"key": "REQ-PLT-001", "statement": "FIXTURE", "verification_method": "TEST",
                          "source": "FIXTURE", "relation": "NONE"})
    assert (r["code"], r["details"]) == ("APPROVAL_POLICY_VIOLATION", {"required_roles": ["AUTHOR"]})
    assert codes(board(stack, rev)["release_blockers"]) == ["PROFILE_UNKNOWN"]


def test_m23_other_modules_ask_author_on_an_unknown_revision_of_a_mode_b_variant(stack, database):
    """FND-016 a (M23): ``state_port.require_author`` (the other modules' content writes, A-38) applies the Mode B rule to
    a revision whose profile is UNKNOWN while its variant is Mode B (probe U2); Mode A needs no role."""
    rev = revision(stack, mode_b=True)
    as_superuser(database, "UPDATE wp2.design_revision SET compliance_profile = NULL, asil_level = NULL WHERE id = %s",
                 (rev,))
    member = User(stack, "member")
    roles(stack, member.id, "REVIEWER")
    body = {"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"}
    r = member.call("POST", f"/revisions/{rev}/contexts", 403, json=body)
    assert (r["code"], r["details"]) == ("APPROVAL_POLICY_VIOLATION", {"required_roles": ["AUTHOR"]})
    rev_a = revision(stack)
    as_superuser(database, "UPDATE wp2.design_revision SET compliance_profile = NULL, asil_level = NULL WHERE id = %s",
                 (rev_a,))
    member.call("POST", f"/revisions/{rev_a}/contexts", 201, json=body)


def test_m18_an_ai_account_is_never_a_person(stack):
    """FND-015 (M18): an account recorded as AI is not a person: in a Mode B tenant it gets no signing role (A-26), it
    does not count toward the two people of Mode B, and the database refuses its review (A-26)."""
    roles(stack, stack.id, "AUTHOR")
    rev = revision(stack, mode_b=True)                                          # the tenant works in Mode B
    a = requirement(stack, rev, "REQ-PLT-001")
    ai = User(stack, "ai", "AI")
    for role in ("REVIEWER", "APPROVER", "SAFETY_MANAGER"):
        r = stack.call("PUT", f"/memberships/{ai.id}/roles", 403, json={"roles": [role]})
        assert r["code"] == "ROLE_CHANGE_REFUSED" and "A-26" in r["details"]["rule"]
    stack.call("PUT", f"/memberships/{ai.id}/roles", 200, json={"roles": ["AUTHOR"]})
    with psycopg.connect(stack.dsn) as conn, unit_of_work(conn, "peep_wp2", stack.tenant) as c:
        assert rbac.is_person(c, ai.identity.user_id) is False
        assert rbac.person_member_count(c, stack.tenant) == 2                   # the stack and the deputy, not the AI
    fp = fingerprint(stack, rev, a)
    assert refused_in_db(stack, REVIEW_INSERT, (stack.tenant, uuid.uuid4(), rev, REQ, a, fp, ai.id)) == \
        "APPROVAL_POLICY_VIOLATION"


def test_m21_and_fnd_008_roles_before_administrator_on_an_account_without_tenant_says_what_to_run(bare, monkeypatch,
                                                                                                    capsys):
    """FND-017 (M21) and FND-008: on an install created before 0029 the account has no recorded tenant and no
    membership; ``roles`` is refused by the command itself (not only by the 0030 database rule) and says to run
    ``administrator`` first; after it, ``roles`` works. A second account: refused by the command, with the count."""
    env_of(monkeypatch, bare)
    u = bare.identity.user_id
    as_superuser(bare.database, "UPDATE platform.user_account SET home_tenant_id = NULL WHERE user_id = %s", (u,))
    assert install.main(["roles", "--roles", ",".join(ALL)]) == 1
    err = capsys.readouterr().err
    assert "the account has no recorded tenant and is not a member yet" in err and "administrator" in err, err
    assert "INSTALL_ROLES needs" not in err                                     # the command's message, not 0030's
    assert install.main(["administrator"]) == 0
    assert install.main(["roles", "--roles", ",".join(ALL)]) == 0
    from .api_support import Stack
    foreign = Stack(bare.database, uuid.uuid4().hex[:6], publish=False).identity.user_id     # another tenant's account
    assert install.main(["roles", "--user-id", str(foreign), "--roles", "AUTHOR,ADMINISTRATOR"]) == 1
    err = capsys.readouterr().err
    assert "exactly one user account" in err and "the tenant has 1, not including this one" in err, err
    assert "INSTALL_ROLES needs" not in err                                     # refused by the command, not by 0030
    User(bare, "second")
    assert install.main(["roles", "--roles", "AUTHOR,ADMINISTRATOR"]) == 1
    err = capsys.readouterr().err
    assert "exactly one user account" in err and "the tenant has 2" in err and "INSTALL_ROLES needs" not in err, err


def test_fnd_012_the_administrator_command_writes_its_audit_event(bare, monkeypatch):
    """FND-012: both install commands record the role change and an audit event (install guide, "Every change is
    recorded"); the actor is the account itself, the person at the PC."""
    env_of(monkeypatch, bare)
    u = bare.identity.user_id
    assert install.main(["administrator"]) == 0
    assert changes(bare, u) == [("INSTALL", None, [], ["ADMINISTRATOR"])]
    assert audits(bare, u) == [(u, "USER", "SET_MEMBERSHIP_ROLES", "MEMBERSHIP")]
    assert install.main(["roles", "--roles", ",".join(ALL)]) == 0
    assert audits(bare, u) == [(u, "USER", "SET_MEMBERSHIP_ROLES", "MEMBERSHIP")] * 2


def test_fnd_006_install_roles_refuses_signing_roles_for_an_account_not_recorded_as_a_person():
    """FND-006: on an install upgraded from 0028 that already had a Mode B variant (the variant route was open before
    0029) and whose one account has no recorded kind, the A-26 check of ``install_roles`` is reached and refuses the
    signing roles with its own message; AUTHOR and ADMINISTRATOR are given; after ``account-kind PERSON`` all five."""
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
    t, user, var_b = (uuid.uuid4() for _ in range(3))
    try:
        with cluster_role_lock():
            command.upgrade(cfg, "0028")
        with psycopg.connect(dsn) as c:                       # FIXTURE rows as 0028 stored them (triggers bypassed)
            c.execute("SET session_replication_role = replica")
            c.execute("INSERT INTO platform.tenant (tenant_id, name) VALUES (%s,'FIXTURE')", (t,))
            c.execute("INSERT INTO platform.user_account (user_id, display_name, auth_mode) "
                      "VALUES (%s,'fixture-old','LOCAL_SINGLE_USER')", (user,))
            c.execute("INSERT INTO ws.product_variant (tenant_id, variant_id, product_id, variant_code, compliance_profile, "
                      "asil_level) VALUES (%s,%s,%s,'B1','AUTOMOTIVE_ISO26262_ASPICE','ASIL_D')", (t, var_b, uuid.uuid4()))
        with cluster_role_lock():
            command.upgrade(cfg, "head")
        with psycopg.connect(dsn) as conn:
            rbac.install_administrator(conn, t, user)
            with pytest.raises(PortError) as e:
                rbac.install_roles(conn, t, user, ALL)
            assert e.value.code == "ROLE_CHANGE_REFUSED"
            assert e.value.message == ("role change refused: in Mode B the roles REVIEWER, APPROVER and SAFETY_MANAGER "
                                       "are held only by an account recorded as a person (A-26)")
            assert rbac.install_roles(conn, t, user, ["AUTHOR", "ADMINISTRATOR"]).roles == ("AUTHOR", "ADMINISTRATOR")
            rbac.record_account_kind(conn, t, user, "PERSON")
            assert rbac.install_roles(conn, t, user, ALL).roles == tuple(ALL)
    finally:
        with psycopg.connect(DSN, autocommit=True) as admin:
            admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')


def test_p5_an_upgrade_from_0030_names_the_asil_writers_of_existing_tag_changes_as_authors():
    """P5 (A-53 on old data): a database at 0030 holding a tag-change record (FIXTURE, written around the triggers as
    0030 stored it), reviewed by its writer and signed by another APPROVER (probe S1 of the stage review), is upgraded:
    the writer gets one ASIL_CHANGED author row, the gate no longer counts that round (N-03), and the 0031 checks refuse
    that writer as a new reviewer. Review r1 PR-001: a tag change in a design that was then REJECTED does not stop the
    upgrade (no author row there: a REJECTED design is final and refuses records); one in a FROZEN design gets its row."""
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
    t, author, tagger, approver, var, rev, item, rid = (uuid.uuid4() for _ in range(8))
    var_r, rejected, item_r, var_f, frozen, item_f = (uuid.uuid4() for _ in range(6))
    var_i, in_review, item_i = (uuid.uuid4() for _ in range(3))
    var_s, superseded, item_s = (uuid.uuid4() for _ in range(3))
    from peep.shared.canonical import sha256_hex
    fp = sha256_hex({"kind": REQ, "id": str(item)})       # the fingerprint of a requirement entity without its row
    try:
        with cluster_role_lock():
            command.upgrade(cfg, "0030")
        with psycopg.connect(dsn) as c:
            c.execute("SET session_replication_role = replica")
            c.execute("INSERT INTO platform.tenant (tenant_id, name) VALUES (%s,'FIXTURE')", (t,))
            c.execute("INSERT INTO platform.user_account (user_id, display_name, auth_mode, account_kind, home_tenant_id) "
                      "VALUES (%s,'fixture-author','LOCAL_SINGLE_USER','PERSON',%s), "
                      "(%s,'fixture-tagger','LOCAL_SINGLE_USER','PERSON',%s), "
                      "(%s,'fixture-approver','LOCAL_SINGLE_USER','PERSON',%s)", (author, t, tagger, t, approver, t))
            c.execute("INSERT INTO platform.membership (tenant_id, user_id, roles) VALUES (%s,%s,'{AUTHOR}'), "
                      "(%s,%s,'{AUTHOR,REVIEWER,APPROVER}'), (%s,%s,'{APPROVER}')", (t, author, t, tagger, t, approver))
            c.execute("INSERT INTO ws.product_variant (tenant_id, variant_id, product_id, variant_code, compliance_profile, "
                      "asil_level) VALUES (%s,%s,%s,'B1','AUTOMOTIVE_ISO26262_ASPICE','ASIL_D')", (t, var, uuid.uuid4()))
            c.execute("INSERT INTO wp2.design_revision (tenant_id, id, variant_id, created_by, compliance_profile, "
                      "asil_level) VALUES (%s,%s,%s,%s,'AUTOMOTIVE_ISO26262_ASPICE','ASIL_D')", (t, rev, var, author))
            c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                      "design_revision_id) VALUES (%s,%s,'REQUIREMENT_REVISION',true,'CONTENT',%s)", (t, item, rev))
            c.execute("INSERT INTO wp2.work_product_author (tenant_id, id, design_revision_id, entity_kind, entity_id, "
                      "user_id, basis) VALUES (%s,%s,%s,'REQUIREMENT_REVISION',%s,%s,'CREATED')",
                      (t, uuid.uuid4(), rev, item, author))
            c.execute("INSERT INTO wp2.work_product_tag_change (tenant_id, id, design_revision_id, entity_id, entity_kind, "
                      "old_asil, new_asil, changed_by, txid) VALUES (%s,%s,%s,%s,'REQUIREMENT_REVISION','ASIL_D','QM',%s,1)",
                      (t, uuid.uuid4(), rev, item, tagger))
            # task review r2 008: a second writer of the same item's ASIL (an earlier change, by the author)
            c.execute("INSERT INTO wp2.work_product_tag_change (tenant_id, id, design_revision_id, entity_id, entity_kind, "
                      "old_asil, new_asil, changed_by, txid) VALUES (%s,%s,%s,%s,'REQUIREMENT_REVISION','ASIL_B','ASIL_D',%s,1)",
                      (t, uuid.uuid4(), rev, item, author))
            # as 0030 allowed (stage review probe S1): the tagger then reviewed it, derived authors without the tagger,
            # and another APPROVER signed — the gate showed no blocker
            c.execute("INSERT INTO wp2.work_product_tag (tenant_id, design_revision_id, entity_id, entity_kind, v_stage, asil) "
                      "VALUES (%s,%s,%s,'REQUIREMENT_REVISION','V-REQ','QM')", (t, rev, item))
            c.execute("INSERT INTO wp2.review (tenant_id, id, design_revision_id, subject_kind, subject_id, "
                      "subject_fingerprint, round, author_id, author_ids, reviewer_id, verdict, subject_asil) "
                      "VALUES (%s,%s,%s,'REQUIREMENT_REVISION',%s,%s,1,NULL,%s,%s,'ACCEPT','QM')",
                      (t, rid, rev, item, fp, [author], tagger))
            c.execute("INSERT INTO wp2.approval_record (tenant_id, id, design_revision_id, subject_kind, subject_id, "
                      "review_id, approver_id, approval_role, decision) "
                      "VALUES (%s,%s,%s,'REQUIREMENT_REVISION',%s,%s,%s,'APPROVER','APPROVED')",
                      (t, uuid.uuid4(), rev, item, rid, approver))
            # review r1 PR-001: a tag change in a design that was then submitted and REJECTED (tag in DRAFT, :submit,
            # :reject), and one in a design that was then frozen (FROZEN is not final for records: RECORD rows are still
            # written there; REJECTED refuses them, tr3_mutability)
            # stage review R2 FND-019 (plant N05): and one in a design then submitted (IN_REVIEW: reviews are written)
            for v, r, i, state in ((var_r, rejected, item_r, "REJECTED"), (var_f, frozen, item_f, "FROZEN"),
                                   (var_i, in_review, item_i, "IN_REVIEW"), (var_s, superseded, item_s, "SUPERSEDED")):
                c.execute("INSERT INTO ws.product_variant (tenant_id, variant_id, product_id, variant_code, "
                          "compliance_profile, asil_level) VALUES (%s,%s,%s,%s,'AUTOMOTIVE_ISO26262_ASPICE','ASIL_D')",
                          (t, v, uuid.uuid4(), state[:2]))
                c.execute("INSERT INTO wp2.design_revision (tenant_id, id, variant_id, created_by, compliance_profile, "
                          "asil_level) VALUES (%s,%s,%s,%s,'AUTOMOTIVE_ISO26262_ASPICE','ASIL_D')", (t, r, v, author))
                c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                          "design_revision_id) VALUES (%s,%s,'REQUIREMENT_REVISION',true,'CONTENT',%s)", (t, i, r))
                c.execute("INSERT INTO wp2.work_product_tag_change (tenant_id, id, design_revision_id, entity_id, "
                          "entity_kind, old_asil, new_asil, changed_by, txid) "
                          "VALUES (%s,%s,%s,%s,'REQUIREMENT_REVISION','ASIL_D','ASIL_B',%s,1)", (t, uuid.uuid4(), r, i, tagger))
            c.execute("UPDATE wp2.design_revision SET state = 'REJECTED', rejected_at = now() WHERE id = %s", (rejected,))
            c.execute("UPDATE wp2.design_revision SET state = 'IN_REVIEW' WHERE id = %s", (in_review,))
            # task review r1 004 (decision N-12): a SUPERSEDED design (superseded by the FROZEN one) gets its row too
            c.execute("UPDATE wp2.design_revision SET state = 'SUPERSEDED', freeze_class = 'WORKING', frozen_at = now(), "
                      "lockfile_hash = %s, content_hash = %s, superseded_by = %s WHERE id = %s",
                      ("c" * 64, "d" * 64, frozen, superseded))
            c.execute("UPDATE wp2.design_revision SET state = 'FROZEN', freeze_class = 'WORKING', frozen_at = now(), "
                      "lockfile_hash = %s, content_hash = %s WHERE id = %s", ("a" * 64, "b" * 64, frozen))
        with cluster_role_lock():
            command.upgrade(cfg, "head")                          # PR-001: aborted with REVISION_NOT_EDITABLE before
        with psycopg.connect(dsn) as c:
            rows = c.execute("SELECT user_id, basis FROM wp2.work_product_author WHERE design_revision_id = %s "
                             "ORDER BY basis", (rev,)).fetchall()
            assert sorted(rows) == sorted([(tagger, "ASIL_CHANGED"), (author, "ASIL_CHANGED"), (author, "CREATED")])
            # the FROZEN, IN_REVIEW and SUPERSEDED designs get their author rows; the REJECTED one none (final: nothing can be
            # reviewed in it)
            assert sorted(c.execute("SELECT design_revision_id, user_id, basis FROM wp2.work_product_author "
                                    "WHERE design_revision_id IN (%s, %s, %s, %s)",
                                    (rejected, frozen, in_review, superseded)).fetchall()) == \
                sorted([(frozen, tagger, "ASIL_CHANGED"), (in_review, tagger, "ASIL_CHANGED"),
                        (superseded, tagger, "ASIL_CHANGED")])
            from alembic.script import ScriptDirectory  # the head moves with every stage (PLAN-S5-S9 §6.2)
            assert c.execute("SELECT version_num FROM alembic_version").fetchone() == \
                (ScriptDirectory.from_config(cfg).get_current_head(),)
        from peep.revision import vmodel
        with psycopg.connect(dsn) as c, unit_of_work(c, "peep_wp2", t) as u:    # MOD-14's gate port (freeze, board)
            gate = vmodel.release_blockers(u, t, rev)
        assert codes(gate) == ["NO_INDEPENDENT_APPROVAL"] and "now among the authors (A-53)" in gate[0], gate
        with psycopg.connect(dsn) as c:
            with pytest.raises(PortError) as e, unit_of_work(c, "peep_wp2", t) as u:
                u.execute(REVIEW_INSERT.replace(",1,NULL,", ",2,NULL,"), (t, uuid.uuid4(), rev, REQ, item, fp, tagger))
            assert e.value.code == "REVIEW_INDEPENDENCE_VIOLATION"
    finally:
        with psycopg.connect(DSN, autocommit=True) as admin:
            admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
