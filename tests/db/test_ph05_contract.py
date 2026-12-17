"""PH-05 contract lock (migrations 0026–0029): compliance profile, RBAC roles, suspect links, reviews and I3 rules.

Task PH-05-CONTRACT; ADR-089 §2, §4, §8; ADR-090 (PROPOSED); amended by WP-05-001-CORE for migration 0029 (ADR-092:
role changes carry a platform.role_change record, Mode B needs two people, review authors are derived). Every negative test asserts the stable error code, or the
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
    """A FIXTURE person of the tenant (home tenant recorded, A-31); with ``roles`` a membership, written with its platform.role_change record (migration 0029) by
    the tenant's FIXTURE administrator, installed on first use."""
    uid = uuid.uuid4()
    sql("peep_identity", tenant, "INSERT INTO platform.user_account (user_id, display_name, auth_mode, account_kind, "
        "home_tenant_id) VALUES (%s,%s,'LOCAL_SINGLE_USER','PERSON',%s)", (uid, name, tenant))
    if roles is not None:
        grant(sql, tenant, uid, roles, admin(sql, tenant))
    return uid


def grant(sql, tenant, uid, roles, by):
    """One statement, so the role_change record and the membership share a transaction (deferred check)."""
    sql("peep_identity", tenant,
        "WITH rc AS (INSERT INTO platform.role_change (tenant_id, id, user_id, changed_by, basis, old_roles, new_roles, txid) "
        "VALUES (%s,%s,%s,%s,%s,'{}',%s,0) RETURNING 1) "
        "INSERT INTO platform.membership (tenant_id, user_id, roles) SELECT %s,%s,%s FROM rc "
        "ON CONFLICT (tenant_id, user_id) DO UPDATE SET roles = EXCLUDED.roles",
        (tenant, uuid.uuid4(), uid, by, "INSTALL" if by is None else "MEMBER", roles, tenant, uid, roles))


def admin(sql, tenant):
    held = sql("peep_identity", tenant, "SELECT user_id FROM platform.membership WHERE tenant_id = %s "
               "AND 'ADMINISTRATOR' = ANY(roles) ORDER BY user_id LIMIT 1", (tenant,), fetch=True)
    if held:
        return held[0][0]
    uid = new_user(sql, tenant, name="fixture-admin")
    grant(sql, tenant, uid, ["ADMINISTRATOR"], None)
    return uid


def two_people(sql, t):
    """Mode B needs two people (A-19, A-22): the FIXTURE administrator and one more person member."""
    new_user(sql, t["tenant"], [], name="fixture-second-person")


def set_mode_b(sql, t, asil="ASIL_D"):
    two_people(sql, t)
    sql("peep_ws", t["tenant"], "UPDATE ws.product_variant SET compliance_profile = %s, asil_level = %s "
        "WHERE variant_id = %s", (MODE_B, asil, t["variant"]))


def mode_b_revision(sql, world, label="T1", asil="ASIL_D"):
    """A DRAFT revision of a new Mode B variant: the profile is pinned when the draft is created (A-01, migration 0029),
    so a revision created before the variant moved to Mode B stays GENERAL_PE."""
    t = world.t[label]
    two_people(sql, t)
    var = uuid.uuid4()
    sql("peep_ws", t["tenant"], "INSERT INTO ws.product_variant (tenant_id, variant_id, product_id, variant_code, "
        "compliance_profile, asil_level) VALUES (%s,%s,%s,%s,%s,%s)",
        (t["tenant"], var, t["product"], f"B{var.hex[:4]}", MODE_B, asil))
    rev = uuid.uuid4()
    sql("peep_wp2", t["tenant"], "INSERT INTO wp2.design_revision (tenant_id, id, variant_id, created_by) "
        "VALUES (%s,%s,%s,%s)", (t["tenant"], rev, var, world.user))
    assert sql("peep_wp2", t["tenant"], "SELECT compliance_profile, asil_level FROM wp2.design_revision WHERE id = %s",
               (rev,), fetch=True) == [(MODE_B, asil)]
    return rev


def created(sql, t, rev, item, user):
    """The CREATED author record a requirement written through the service carries (migration 0029)."""
    sql("peep_wp2", t["tenant"], "INSERT INTO wp2.work_product_author (tenant_id, id, design_revision_id, entity_kind, "
        "entity_id, user_id, basis) VALUES (%s,%s,%s,'REQUIREMENT_REVISION',%s,%s,'CREATED')",
        (t["tenant"], uuid.uuid4(), rev, item, user))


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


def review(conn, t, rev, subject, reviewer, rnd=1, verdict="ACCEPT", findings=()):
    """A review round as the service writes it since 0029: no declared author; the trigger derives author_ids."""
    rid = uuid.uuid4()
    with unit_of_work(conn, "peep_wp2", t["tenant"]) as c:
        c.execute("INSERT INTO wp2.review (tenant_id, id, design_revision_id, subject_kind, subject_id, "
                  "subject_fingerprint, round, author_id, author_ids, reviewer_id, verdict) "
                  "VALUES (%s,%s,%s,'REQUIREMENT_REVISION',%s,%s,%s,NULL,'{}',%s,%s)",
                  (t["tenant"], rid, rev, subject, F0, rnd, reviewer, verdict))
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
def test_asil_level_is_given_exactly_in_mode_b(conn, sql, world, profile, asil):
    t = world.t["T1"]
    two_people(sql, t)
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
def test_membership_roles_are_the_five_rbac_roles(conn, sql, world):
    t = world.t["T1"]
    new_user(sql, t["tenant"], ["AUTHOR", "REVIEWER", "SAFETY_MANAGER", "APPROVER", "ADMINISTRATOR"])
    with pytest.raises(psycopg.errors.CheckViolation):
        new_user(sql, t["tenant"], ["ENGINEER"])


# ------------------------------------------------------------------ 0029 role administration and two people (A-03, A-19, A-22)
def test_the_database_refuses_a_role_change_by_a_non_holder_or_of_ones_own_roles(sql, world):
    """The database applies the rule itself (ADR-092 §2.3), so a service that skipped it is still refused."""
    t = world.t["T1"]
    tenant = t["tenant"]
    a = admin(sql, tenant)
    u = new_user(sql, tenant, ["AUTHOR", "REVIEWER", "SAFETY_MANAGER"])
    for uid, roles, by in ((a, ["ADMINISTRATOR", "AUTHOR"], a),       # own roles
                           (u, ["APPROVER"], u),                       # own roles
                           (a, ["AUTHOR"], u)):                        # u holds neither APPROVER nor ADMINISTRATOR
        with pytest.raises(PortError) as e:
            grant(sql, tenant, uid, roles, by)
        assert_code(e, "ROLE_CHANGE_REFUSED")
    with pytest.raises(PortError) as e:                                # an install grant once a holder exists
        grant(sql, tenant, new_user(sql, tenant), ["ADMINISTRATOR"], None)
    assert_code(e, "ROLE_CHANGE_REFUSED")
    approver = new_user(sql, tenant, ["APPROVER"])
    grant(sql, tenant, u, ["AUTHOR"], approver)                        # an APPROVER administers too (A-19)
    assert sql("peep_identity", tenant, "SELECT roles FROM platform.membership WHERE user_id = %s", (u,),
               fetch=True) == [(["AUTHOR"],)]
    rows = sql("peep_identity", tenant, "SELECT basis, changed_by, old_roles, new_roles FROM platform.role_change "
               "WHERE user_id = %s ORDER BY changed_at, txid", (u,), fetch=True)
    assert rows[-1] == ("MEMBER", approver, ["AUTHOR", "REVIEWER", "SAFETY_MANAGER"], ["AUTHOR"])


def test_the_database_refuses_mode_b_without_two_people(sql, world):
    """A-19, A-22: the variant trigger counts members recorded as PERSON; service and unrecorded accounts do not count."""
    t = world.t["T1"]
    tenant = t["tenant"]
    to_b = "UPDATE ws.product_variant SET compliance_profile = %s, asil_level = 'QM' WHERE variant_id = %s"

    def refused():
        with pytest.raises(PortError) as e:
            sql("peep_ws", tenant, to_b, (MODE_B, t["variant"]))
        assert_code(e, "MODE_B_NEEDS_TWO_MEMBERS")
    refused()
    a = admin(sql, tenant)                                             # one person
    refused()
    for kind in ("SERVICE", None):
        uid = uuid.uuid4()
        sql("peep_identity", tenant, "INSERT INTO platform.user_account (user_id, display_name, auth_mode, account_kind, "
            "home_tenant_id) VALUES (%s,'fixture-account','LOCAL_SINGLE_USER',%s,%s)", (uid, kind, tenant))
        grant(sql, tenant, uid, [], a)
        refused()
    new_user(sql, tenant)                                              # a person who is not a member does not count
    refused()
    new_user(sql, tenant, [])                                          # the second person member
    sql("peep_ws", tenant, to_b, (MODE_B, t["variant"]))


def test_the_database_sets_an_unknown_revision_profile_once_by_an_approver(conn, sql, world):
    """A-17, A-23 (ADR-092 §2.1): a revision created before 0029 (FIXTURE: its columns emptied around the triggers) is
    set once, by an APPROVER; GENERAL_PE on a variant that is or has been Mode B needs a decision reference."""
    t = world.t["T1"]
    tenant = t["tenant"]
    rev = mode_b_revision(sql, world)
    with conn.transaction():
        conn.execute("SET LOCAL session_replication_role = replica")
        conn.execute("UPDATE wp2.design_revision SET compliance_profile = NULL, asil_level = NULL WHERE id = %s", (rev,))
    assert sql("peep_wp2", tenant, "SELECT * FROM platform.revision_profile_of(%s, %s)", (tenant, rev),
               fetch=True) == [(None, None, "UNKNOWN")]
    author, approver = new_user(sql, tenant, ["AUTHOR"]), new_user(sql, tenant, ["APPROVER"])
    ins = ("INSERT INTO wp2.revision_profile_set (tenant_id, design_revision_id, compliance_profile, asil_level, set_by, "
           "rationale, decision_ref) VALUES (%s,%s,'GENERAL_PE',NULL,%s,'FIXTURE rationale',%s)")
    for who, ref, code in ((approver, None, "COMPLIANCE_PROFILE_CHANGE_REFUSED"),
                           (author, "ADR-999", "APPROVAL_POLICY_VIOLATION")):
        with pytest.raises(PortError) as e:
            sql("peep_wp2", tenant, ins, (tenant, rev, who, ref))
        assert_code(e, code)
    sql("peep_wp2", tenant, ins, (tenant, rev, approver, "ADR-999"))
    assert sql("peep_wp2", tenant, "SELECT * FROM platform.revision_profile_of(%s, %s)", (tenant, rev),
               fetch=True) == [("GENERAL_PE", None, "SET_EXPLICITLY")]
    with pytest.raises(PortError) as e:                                # once
        sql("peep_wp2", tenant, ins, (tenant, rev, approver, "ADR-999"))
    assert_code(e, "COMPLIANCE_PROFILE_CHANGE_REFUSED")


def test_the_database_refuses_an_assumption_of_use_outside_a_seooc_revision(conn, sql, world):
    """A-05 (ADR-092 §2.5): an assumption of use belongs to a SEooC revision and supports one of its requirements; in
    Mode B its writer holds AUTHOR (A-30, A-38; WP-05-001-CORE fix round 3)."""
    t = world.t["T1"]
    tenant = t["tenant"]
    writer = new_user(sql, tenant, ["AUTHOR"])

    def aou(rev, req, key):
        aid = uuid.uuid4()
        with unit_of_work(conn, "peep_wp2", tenant) as c:
            c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                      "design_revision_id) VALUES (%s,%s,'ASSUMPTION_OF_USE',true,'CONTENT',%s)", (tenant, aid, rev))
            c.execute("INSERT INTO wp2.assumption_of_use (tenant_id, id, design_revision_id, key, requirement_id, "
                      "statement, created_by) VALUES (%s,%s,%s,%s,%s,'FIXTURE assumption',%s)",
                      (tenant, aid, rev, key, req, writer))
    for rev in (t["rev"], mode_b_revision(sql, world)):                 # GENERAL_PE; ASIL_D
        with pytest.raises(PortError) as e:
            aou(rev, requirement(conn, t, rev, "REQ-BMS-001"), "AOU-001")
        assert_code(e, "SEOOC_ASSUMPTION_REFUSED")
    seooc = mode_b_revision(sql, world, asil="SEooC")
    req = requirement(conn, t, seooc, "REQ-BMS-001")
    with pytest.raises(PortError) as e:                                # not a requirement of this revision
        aou(seooc, requirement(conn, t, t["rev"], "REQ-BMS-002"), "AOU-001")
    assert_code(e, "SEOOC_ASSUMPTION_REFUSED")
    aou(seooc, req, "AOU-001")
    writer = new_user(sql, tenant, name="fixture-no-role")                 # a member without AUTHOR (A-38)
    with pytest.raises(PortError) as e:
        aou(seooc, req, "AOU-002")
    assert_code(e, "APPROVAL_POLICY_VIOLATION")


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
    rev = mode_b_revision(sql, world)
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
        review(conn, t, rev, s, u, rnd=2)
    assert_code(e, "REVIEW_ROUND_INVALID")
    with pytest.raises(PortError) as e:                # checked at commit: an ACCEPT with a Major finding
        review(conn, t, rev, s, u, verdict="ACCEPT", findings=("Minor", "Major"))
    assert_code(e, "REVIEW_VERDICT_INCONSISTENT")
    review(conn, t, rev, s, u, verdict="REWORK_REQUIRED", findings=("Blocker",))
    review(conn, t, rev, s, u, rnd=2, verdict="ACCEPT_WITH_OBSERVATIONS", findings=("Minor",))


def test_mode_a_self_approval_is_recorded_as_such(conn, sql, world):
    t = world.t["T1"]
    rev, u = t["rev"], new_user(sql, t["tenant"])
    s = requirement(conn, t, rev, "REQ-UPS-001")
    created(sql, t, rev, s, u)                         # u is the derived author (migration 0029)
    with pytest.raises(PortError) as e:
        approve(sql, t, rev, s, None, u, "APPROVED")
    assert_code(e, "APPROVAL_POLICY_VIOLATION")
    approve(sql, t, rev, s, None, u, "SELF_APPROVED")
    r1 = review(conn, t, rev, s, u)
    with pytest.raises(PortError) as e:
        approve(sql, t, rev, s, r1, u, "APPROVED")
    assert_code(e, "APPROVAL_POLICY_VIOLATION")
    approve(sql, t, rev, s, r1, u, "SELF_APPROVED")


def test_mode_b_review_and_approval_enforce_i3_independence(conn, sql, world):
    t = world.t["T1"]
    rev = mode_b_revision(sql, world)
    author = new_user(sql, t["tenant"], ["AUTHOR", "APPROVER", "REVIEWER"])
    reviewer = new_user(sql, t["tenant"], ["REVIEWER"])
    approver = new_user(sql, t["tenant"], ["APPROVER"])
    safety = new_user(sql, t["tenant"], ["SAFETY_MANAGER"])
    s = requirement(conn, t, rev, "REQ-BMS-001")

    with pytest.raises(PortError) as e:                # no recorded author: independence cannot be shown (A-02)
        review(conn, t, rev, s, reviewer)
    assert_code(e, "REVIEW_AUTHOR_UNKNOWN")
    created(sql, t, rev, s, author)
    with pytest.raises(PortError) as e:                # the reviewer is a derived author
        review(conn, t, rev, s, author)
    assert_code(e, "REVIEW_INDEPENDENCE_VIOLATION")
    with pytest.raises(PortError) as e:                # no REVIEWER or SAFETY_MANAGER role
        review(conn, t, rev, s, approver)
    assert_code(e, "APPROVAL_POLICY_VIOLATION")
    r1 = review(conn, t, rev, s, reviewer, verdict="REWORK_REQUIRED", findings=("Major",))
    assert sql("peep_wp2", t["tenant"], "SELECT author_id, author_ids FROM wp2.review WHERE id = %s", (r1,),
               fetch=True) == [(None, [author])]
    with pytest.raises(PortError) as e:                # verdict does not accept
        approve(sql, t, rev, s, r1, approver)
    assert_code(e, "APPROVAL_POLICY_VIOLATION")
    r2 = review(conn, t, rev, s, safety, rnd=2)

    with pytest.raises(PortError) as e:                # author approves own work
        approve(sql, t, rev, s, r2, author)
    assert_code(e, "REVIEW_INDEPENDENCE_VIOLATION")
    refused = [(None, approver, "APPROVED", "APPROVER"),          # no review round
               (r1, approver, "APPROVED", "APPROVER"),            # not the latest round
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
    rid = review(conn, t, rev, s, u)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        sql("peep_wp2", t["tenant"], "UPDATE wp2.review SET verdict = 'REJECT' WHERE id = %s", (rid,))
