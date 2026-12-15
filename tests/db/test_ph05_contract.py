"""PH-05 contract lock (migrations 0026–0028): compliance profile, RBAC roles, suspect links, reviews and I3 rules.

Task PH-05-CONTRACT; ADR-089 §2, §4, §8; ADR-090 (PROPOSED). Every negative test asserts the stable error code, or the
PostgreSQL error class for rules the database enforces natively (CHECK, privilege). Users, entities and fingerprints
are FIXTURE values.
"""

import uuid

import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.shared.errors import PortError

from .conftest import assert_code

pytestmark = pytest.mark.db
MODE_B = "AUTOMOTIVE_ISO26262_ASPICE"
F0, F1, F2 = "0" * 64, "1" * 64, "2" * 64           # FIXTURE content fingerprints


# ------------------------------------------------------------------ helpers
def new_user(sql, tenant, roles=None, name="fixture-user"):
    uid = uuid.uuid4()
    sql("peep_identity", tenant, "INSERT INTO platform.user_account (user_id, display_name, auth_mode) "
        "VALUES (%s,%s,'LOCAL_SINGLE_USER')", (uid, name))
    if roles is not None:
        sql("peep_identity", tenant, "INSERT INTO platform.membership (tenant_id, user_id, roles) VALUES (%s,%s,%s)",
            (tenant, uid, roles))
    return uid


def set_mode_b(sql, t, asil="ASIL_D"):
    sql("peep_ws", t["tenant"], "UPDATE ws.product_variant SET compliance_profile = %s, asil_level = %s "
        "WHERE variant_id = %s", (MODE_B, asil, t["variant"]))


def requirement(conn, t, rev, key):
    """A registry entity with its subtype row (REQUIREMENT_REVISION), as a trace end or review subject."""
    rid = uuid.uuid4()
    with unit_of_work(conn, "peep_wp2", t["tenant"]) as c:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                  "design_revision_id) VALUES (%s,%s,'REQUIREMENT_REVISION',true,'CONTENT',%s)", (t["tenant"], rid, rev))
        c.execute("INSERT INTO req.requirement (tenant_id, id, design_revision_id, key, statement, relation, "
                  "verification_method, source) VALUES (%s,%s,%s,%s,'FIXTURE statement','NONE','TEST','FIXTURE')",
                  (t["tenant"], rid, rev, key))
    return rid


def link(sql, t, rev, src, dst, user, fp=F0, **over):
    lid = uuid.uuid4()
    cols = {"is_suspect": False, **over}
    sql("peep_wp2", t["tenant"],
        "INSERT INTO wp2.trace_link (tenant_id, id, design_revision_id, link_type, source_kind, source_id, target_kind, "
        "target_id, source_fingerprint, is_suspect, created_by) VALUES (%s,%s,%s,'DERIVES_FROM','REQUIREMENT_REVISION',"
        "%s,'REQUIREMENT_REVISION',%s,%s,%s,%s)", (t["tenant"], lid, rev, src, dst, fp, cols["is_suspect"], user))
    return lid


def change(sql, t, rev, item, user, fp=F1):
    cid = uuid.uuid4()
    sql("peep_wp2", t["tenant"],
        "INSERT INTO wp2.trace_item_change (tenant_id, id, design_revision_id, item_kind, item_id, new_fingerprint, "
        "changed_by) VALUES (%s,%s,%s,'REQUIREMENT_REVISION',%s,%s,%s)", (t["tenant"], cid, rev, item, fp, user))
    return cid


def confirm(sql, t, rev, lid, cid, user):
    sql("peep_wp2", t["tenant"],
        "INSERT INTO wp2.trace_link_confirmation (tenant_id, id, design_revision_id, trace_link_id, change_id, "
        "confirmed_by, rationale) VALUES (%s,%s,%s,%s,%s,%s,'FIXTURE re-checked')",
        (t["tenant"], uuid.uuid4(), rev, lid, cid, user))


def link_state(sql, t, lid):
    return sql("peep_wp2", t["tenant"], "SELECT is_suspect, suspect_change_id, source_fingerprint FROM wp2.trace_link "
               "WHERE id = %s", (lid,), fetch=True)[0]


def review(conn, t, rev, subject, author, reviewer, rnd=1, verdict="ACCEPT", findings=()):
    rid = uuid.uuid4()
    with unit_of_work(conn, "peep_wp2", t["tenant"]) as c:
        c.execute("INSERT INTO wp2.review (tenant_id, id, design_revision_id, subject_kind, subject_id, "
                  "subject_fingerprint, round, author_id, reviewer_id, verdict) "
                  "VALUES (%s,%s,%s,'REQUIREMENT_REVISION',%s,%s,%s,%s,%s,%s)",
                  (t["tenant"], rid, rev, subject, F0, rnd, author, reviewer, verdict))
        for i, sev in enumerate(findings, 1):
            c.execute("INSERT INTO wp2.review_item (tenant_id, design_revision_id, review_id, finding_id, severity, "
                      "statement) VALUES (%s,%s,%s,%s,%s,'FIXTURE finding')", (t["tenant"], rev, rid, f"FND-{i:03d}", sev))
    return rid


def approve(sql, t, rev, subject, review_id, approver, decision="APPROVED", role="APPROVER"):
    sql("peep_wp2", t["tenant"],
        "INSERT INTO wp2.approval_record (tenant_id, id, design_revision_id, subject_kind, subject_id, review_id, "
        "approver_id, approval_role, decision) VALUES (%s,%s,%s,'REQUIREMENT_REVISION',%s,%s,%s,%s,%s)",
        (t["tenant"], uuid.uuid4(), rev, subject, review_id, approver, role, decision))


# ------------------------------------------------------------------ 0026 compliance profile
def test_existing_variants_default_to_general_pe_without_asil(sql, world):
    t = world.t["T1"]
    assert sql("peep_ws", t["tenant"], "SELECT compliance_profile, asil_level, profile_decision_ref "
               "FROM ws.product_variant WHERE variant_id = %s", (t["variant"],), fetch=True) == [("GENERAL_PE", None, None)]


@pytest.mark.parametrize("profile, asil", [(MODE_B, None), ("GENERAL_PE", "ASIL_B"), (MODE_B, "ASIL_E"),
                                           ("AUTOMOTIVE", "QM")])
def test_asil_level_is_given_exactly_in_mode_b(conn, world, profile, asil):
    t = world.t["T1"]
    with pytest.raises(psycopg.errors.CheckViolation), unit_of_work(conn, "peep_ws", t["tenant"]) as c:
        c.execute("UPDATE ws.product_variant SET compliance_profile = %s, asil_level = %s WHERE variant_id = %s",
                  (profile, asil, t["variant"]))


@pytest.mark.parametrize("asil", ["QM", "ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D", "SEooC"])
def test_every_asil_level_is_accepted_in_mode_b(sql, world, asil):
    set_mode_b(sql, world.t["T1"], asil)


def test_mode_b_to_mode_a_needs_a_new_owner_decision_record(sql, world):
    t = world.t["T1"]
    set_mode_b(sql, t)
    back = "UPDATE ws.product_variant SET compliance_profile = 'GENERAL_PE', asil_level = NULL, " \
           "profile_decision_ref = %s WHERE variant_id = %s"
    with pytest.raises(PortError) as e:
        sql("peep_ws", t["tenant"], back, (None, t["variant"]))
    assert_code(e, "COMPLIANCE_PROFILE_CHANGE_REFUSED")
    sql("peep_ws", t["tenant"], back, ("ADR-091", t["variant"]))
    set_mode_b(sql, t)
    with pytest.raises(PortError) as e:                 # the same record cannot be used twice
        sql("peep_ws", t["tenant"], back, ("ADR-091", t["variant"]))
    assert_code(e, "COMPLIANCE_PROFILE_CHANGE_REFUSED")


# ------------------------------------------------------------------ 0026 RBAC roles
def test_membership_roles_are_the_four_rbac_roles(conn, sql, world):
    t = world.t["T1"]
    new_user(sql, t["tenant"], ["AUTHOR", "REVIEWER", "SAFETY_MANAGER", "APPROVER"])
    with pytest.raises(psycopg.errors.CheckViolation):
        new_user(sql, t["tenant"], ["ENGINEER"])


# ------------------------------------------------------------------ 0027 suspect links
def test_a_source_change_marks_its_downstream_links_suspect(conn, sql, world):
    t = world.t["T1"]
    rev, u = t["rev"], new_user(sql, t["tenant"])
    a, b, c = (requirement(conn, t, rev, f"REQ-PLT-00{i}") for i in (1, 2, 3))
    ab, bc = link(sql, t, rev, a, b, u), link(sql, t, rev, b, c, u)
    change(sql, t, rev, a, u, fp=F0)                   # same content: nothing marked
    assert link_state(sql, t, ab)[0] is False
    cid = change(sql, t, rev, a, u)
    assert link_state(sql, t, ab) == (True, cid, F0)
    assert link_state(sql, t, bc)[0] is False          # only the direct downstream links of the changed item


def test_a_link_is_created_confirmed_and_never_edited_by_the_module(conn, sql, world):
    t = world.t["T1"]
    rev, u = t["rev"], new_user(sql, t["tenant"])
    a, b = requirement(conn, t, rev, "REQ-PLT-001"), requirement(conn, t, rev, "REQ-PLT-002")
    with pytest.raises(PortError) as e:
        link(sql, t, rev, a, b, u, is_suspect=True)
    assert_code(e, "TRACE_LINK_IMMUTABLE")
    lid = link(sql, t, rev, a, b, u)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        sql("peep_wp2", t["tenant"], "UPDATE wp2.trace_link SET is_suspect = false WHERE id = %s", (lid,))


def test_mode_a_changer_may_confirm_and_the_mark_clears(conn, sql, world):
    t = world.t["T1"]
    rev, u = t["rev"], new_user(sql, t["tenant"])
    a, b = requirement(conn, t, rev, "REQ-PLT-001"), requirement(conn, t, rev, "REQ-PLT-002")
    lid = link(sql, t, rev, a, b, u)
    first = change(sql, t, rev, a, u)
    latest = change(sql, t, rev, a, u, fp=F2)
    with pytest.raises(PortError) as e:                # answers an older change
        confirm(sql, t, rev, lid, first, u)
    assert_code(e, "TRACE_LINK_NOT_SUSPECT")
    confirm(sql, t, rev, lid, latest, u)
    assert link_state(sql, t, lid) == (False, None, F2)
    with pytest.raises(PortError) as e:
        confirm(sql, t, rev, lid, latest, u)
    assert_code(e, "TRACE_LINK_NOT_SUSPECT")


def test_mode_b_suspect_link_needs_an_independent_reviewer(conn, sql, world):
    t = world.t["T1"]
    set_mode_b(sql, t)
    rev = t["rev"]
    author = new_user(sql, t["tenant"], ["AUTHOR", "REVIEWER"])
    other_author = new_user(sql, t["tenant"], ["AUTHOR"])
    reviewer = new_user(sql, t["tenant"], ["REVIEWER"])
    a, b = requirement(conn, t, rev, "REQ-BMS-001"), requirement(conn, t, rev, "REQ-BMS-002")
    lid = link(sql, t, rev, a, b, author)
    cid = change(sql, t, rev, a, author)
    for who in (author, other_author):                 # the changer; a user without REVIEWER / SAFETY_MANAGER
        with pytest.raises(PortError) as e:
            confirm(sql, t, rev, lid, cid, who)
        assert_code(e, "APPROVAL_POLICY_VIOLATION")
    confirm(sql, t, rev, lid, cid, reviewer)
    assert link_state(sql, t, lid)[0] is False


def test_links_of_a_frozen_revision_cannot_be_created(conn, sql, world):
    t = world.t["T1"]
    rev, u = t["rev"], new_user(sql, t["tenant"])
    a, b = requirement(conn, t, rev, "REQ-PLT-001"), requirement(conn, t, rev, "REQ-PLT-002")
    world.freeze("T1", rev)
    with pytest.raises(PortError) as e:
        link(sql, t, rev, a, b, u)
    assert_code(e, "REVISION_FROZEN")


def test_trace_links_are_tenant_isolated(conn, sql, world):
    t1, t2 = world.t["T1"], world.t["T2"]
    u = new_user(sql, t1["tenant"])
    a, b = requirement(conn, t1, t1["rev"], "REQ-PLT-001"), requirement(conn, t1, t1["rev"], "REQ-PLT-002")
    link(sql, t1, t1["rev"], a, b, u)
    assert sql("peep_wp2", t2["tenant"], "SELECT count(*) FROM wp2.trace_link", fetch=True) == [(0,)]


def test_a_v_model_tag_names_a_stage_label(conn, sql, world):
    t = world.t["T1"]
    a = requirement(conn, t, t["rev"], "REQ-PLT-001")
    tag = ("INSERT INTO wp2.work_product_tag (tenant_id, design_revision_id, entity_id, entity_kind, v_stage, "
           "process_group) VALUES (%s,%s,%s,'REQUIREMENT_REVISION',%s,'SYS')")
    with pytest.raises(psycopg.errors.CheckViolation):
        sql("peep_wp2", t["tenant"], tag, (t["tenant"], t["rev"], a, "PH-05-REQ"))
    sql("peep_wp2", t["tenant"], tag, (t["tenant"], t["rev"], a, "V-REQ"))


# ------------------------------------------------------------------ 0028 reviews and approvals
def test_review_rounds_are_consecutive_and_verdicts_consistent(conn, sql, world):
    t = world.t["T1"]
    rev, u = t["rev"], new_user(sql, t["tenant"])
    s = requirement(conn, t, rev, "REQ-PLT-001")
    with pytest.raises(PortError) as e:
        review(conn, t, rev, s, u, u, rnd=2)
    assert_code(e, "REVIEW_ROUND_INVALID")
    with pytest.raises(PortError) as e:                # checked at commit: an ACCEPT with a Major finding
        review(conn, t, rev, s, u, u, verdict="ACCEPT", findings=("Minor", "Major"))
    assert_code(e, "REVIEW_VERDICT_INCONSISTENT")
    review(conn, t, rev, s, u, u, verdict="REWORK_REQUIRED", findings=("Blocker",))
    review(conn, t, rev, s, u, u, rnd=2, verdict="ACCEPT_WITH_OBSERVATIONS", findings=("Minor",))


def test_mode_a_self_approval_is_recorded_as_such(conn, sql, world):
    t = world.t["T1"]
    rev, u = t["rev"], new_user(sql, t["tenant"])
    s = requirement(conn, t, rev, "REQ-UPS-001")
    with pytest.raises(PortError) as e:
        approve(sql, t, rev, s, None, u, "APPROVED")
    assert_code(e, "APPROVAL_POLICY_VIOLATION")
    approve(sql, t, rev, s, None, u, "SELF_APPROVED")
    r1 = review(conn, t, rev, s, u, u)
    with pytest.raises(PortError) as e:
        approve(sql, t, rev, s, r1, u, "APPROVED")
    assert_code(e, "APPROVAL_POLICY_VIOLATION")
    approve(sql, t, rev, s, r1, u, "SELF_APPROVED")


def test_mode_b_review_and_approval_enforce_i3_independence(conn, sql, world):
    t = world.t["T1"]
    set_mode_b(sql, t)
    rev = t["rev"]
    author = new_user(sql, t["tenant"], ["AUTHOR", "APPROVER"])
    reviewer = new_user(sql, t["tenant"], ["REVIEWER"])
    approver = new_user(sql, t["tenant"], ["APPROVER"])
    safety = new_user(sql, t["tenant"], ["SAFETY_MANAGER"])
    s = requirement(conn, t, rev, "REQ-BMS-001")

    for a, r in ((author, author), (reviewer, reviewer), (author, approver)):   # same user; author lacks AUTHOR; no REVIEWER
        with pytest.raises(PortError) as e:
            review(conn, t, rev, s, a, r)
        assert_code(e, "APPROVAL_POLICY_VIOLATION")
    r1 = review(conn, t, rev, s, author, reviewer, verdict="REWORK_REQUIRED", findings=("Major",))
    with pytest.raises(PortError) as e:                # verdict does not accept
        approve(sql, t, rev, s, r1, approver)
    assert_code(e, "APPROVAL_POLICY_VIOLATION")
    r2 = review(conn, t, rev, s, author, safety, rnd=2)

    refused = [(None, approver, "APPROVED", "APPROVER"),          # no review round
               (r1, approver, "APPROVED", "APPROVER"),            # not the latest round
               (r2, author, "APPROVED", "APPROVER"),              # author approves own work
               (r2, approver, "SELF_APPROVED", "APPROVER"),       # SELF_APPROVED in Mode B
               (r2, approver, "APPROVED", "SAFETY_MANAGER")]      # role not held
    for rid, who, decision, role in refused:
        with pytest.raises(PortError) as e:
            approve(sql, t, rev, s, rid, who, decision, role)
        assert_code(e, "APPROVAL_POLICY_VIOLATION")
    approve(sql, t, rev, s, r2, approver)
    approve(sql, t, rev, s, r2, safety, role="SAFETY_MANAGER")


def test_review_records_are_append_only(conn, sql, world):
    t = world.t["T1"]
    rev, u = t["rev"], new_user(sql, t["tenant"])
    s = requirement(conn, t, rev, "REQ-PLT-001")
    rid = review(conn, t, rev, s, u, u)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        sql("peep_wp2", t["tenant"], "UPDATE wp2.review SET verdict = 'REJECT' WHERE id = %s", (rid,))
