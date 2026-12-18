"""MOD-15 universal review workflow: review rounds, findings and approval records (migrations 0028, 0029) — PH-05
WP-05-001-CORE.

ADR-089 §2 (FND ids, severities; an accepting verdict has no Blocker or Major finding), §4 (I3 independence), §8
(a sign-off rests on the latest round with an accepting verdict); T.2 OD-TEN-4 / RK-17 (Mode A self-approval);
ADR-092 §2.2 (OWNER-ANSWERS-R1 A-02, A-18, A-24).

The caller of ``create_review`` is the reviewer; the caller of ``create_approval`` is the approver. Every row is a
RECORD (append-only). The authors of a subject are **derived**: the users recorded as having created, changed or
inherited it, or written a change of its ASIL (``wp2.work_product_author``, MOD-14's author port; the ASIL writer since
migration 0031, owner answer A-53); the client names no author. The database (0029
triggers) is the authority; the rules are checked here first so the refusal names the rule before any row is written:

* Mode B (the revision's pinned profile, or UNKNOWN on a variant that is or has been Mode B): a subject without a
  recorded author cannot be reviewed (409 REVIEW_AUTHOR_UNKNOWN); a reviewer or approver among the authors is refused
  (403 REVIEW_INDEPENDENCE_VIOLATION); the reviewer holds REVIEWER or SAFETY_MANAGER; an approval rests on a review round,
  is never SELF_APPROVED and the approver holds the role signed with (403 APPROVAL_POLICY_VIOLATION); reviewer and
  approver are accounts recorded as people (A-26). A round records the ASIL it judged; a later ASIL change makes the
  round and its sign-offs STALE (A-25).
* Mode A (GENERAL_PE): no role is needed and an author may review (the round is then not independent); an author
  approving records SELF_APPROVED, which never counts as independent.

A round stored before 0029 keeps its declared author (``author_basis`` DECLARED) and is never independent (A-18).
For the gate the newest record of each approval role counts (a later REJECTED cancels that role's earlier APPROVED;
review FND-008).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.identity import rbac
from peep.revision import state_port as wp2
from peep.revision import trace
from peep.shared.actors import ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError

MODE_B = trace.MODE_B
ACCEPTING = ("ACCEPT", "ACCEPT_WITH_OBSERVATIONS")
APPROVAL_ROLES = ("APPROVER", "SAFETY_MANAGER")
_REVIEW_COLS = ("id, design_revision_id, subject_kind, subject_id, subject_fingerprint, round, review_ref, author_id, "
                "author_ids, reviewer_id, verdict, summary, reviewed_at, subject_asil")
_APPROVAL_COLS = ("a.id, a.design_revision_id, a.subject_kind, a.subject_id, a.review_id, a.approver_id, "
                  "a.approval_role, a.decision, a.rationale, a.decided_at")


@dataclass(frozen=True)
class Finding:
    finding_id: str
    severity: str
    statement: str
    required_fix: str | None = None


@dataclass(frozen=True)
class ReviewRound:
    id: UUID
    revision_id: UUID
    subject_kind: str
    subject_id: UUID
    subject_fingerprint: str
    round: int
    review_ref: str | None
    author_ids: tuple[UUID, ...]
    author_basis: str                       # DERIVED, or DECLARED for a round stored before migration 0029
    reviewer_id: UUID
    verdict: str
    summary: str | None
    reviewed_at: datetime
    findings: tuple[Finding, ...] = ()
    subject_asil: str | None = None         # the tag's ASIL the round judged (A-25); None: untagged or no ASIL
    independent_now: bool = False           # independent, and the reviewer is not among the subject's authors now

    def asil_changed(self, current: str | None) -> bool:
        """A-25: the subject's ASIL now differs from the one this round judged. Only a DERIVED round recorded it (a
        DECLARED round is never independent anyway, A-18)."""
        return self.author_basis == "DERIVED" and current != self.subject_asil

    @property
    def independent(self) -> bool:
        """A-18: only a DERIVED round with at least one author, none of them the reviewer, is independent."""
        return self.author_basis == "DERIVED" and bool(self.author_ids) and self.reviewer_id not in self.author_ids

    def independent_given(self, authors_now: frozenset[UUID]) -> bool:
        """A-53 (N-03; task review r1 PR-002): independent as recorded, and the reviewer is not among the subject's
        derived authors now — a reviewer who later wrote the subject's content or its ASIL (even if changed back, so
        the round is not stale), or a round recorded before migration 0031 by the writer of its ASIL. The stored
        ``independent`` is kept; the Mode B gate and the review list (``independent_now``) both ask this."""
        return self.independent and self.reviewer_id not in authors_now


@dataclass(frozen=True)
class Approval:
    id: UUID
    revision_id: UUID
    subject_kind: str
    subject_id: UUID
    review_id: UUID | None
    approver_id: UUID
    approval_role: str
    decision: str
    rationale: str | None
    decided_at: datetime
    stale: bool
    counts_now: bool = False                # the Mode B gate counts this sign-off now (SubjectState.counts; N-15)
    needed_for_release: bool = False        # the Mode B gate needs this record (SubjectState.reads + vmodel; PR-007)


@dataclass(frozen=True)
class SubjectState:
    """Review state of one subject (``ReviewState`` of the API contract) and what the Mode B gate needs of it."""

    state: str
    latest_round: int | None
    latest: ReviewRound | None = None
    stale: bool = False
    newest_by_role: dict[str, Approval] = field(default_factory=dict)   # newest record per approval role, latest round
    authors: frozenset[UUID] = frozenset()                               # the subject's derived authors now

    @property
    def independent_now(self) -> bool:
        """The latest round is independent (A-18) and its reviewer is not among the subject's authors now (A-53: a round
        recorded before migration 0031 by the writer of the subject's ASIL change stored authors without that writer)."""
        rv = self.latest
        return rv is not None and rv.independent_given(self.authors)

    def reads(self, a: Approval) -> bool:
        """The gate reads the sign-off ``a``: the newest record of its role resting on the latest round (an older record
        of that role, or a record of an earlier round, is replaced)."""
        newest = self.newest_by_role.get(a.approval_role)     # taken from the records resting on the latest round
        return newest is not None and newest.id == a.id and self.latest is not None

    def counts(self, a: Approval) -> bool:
        """The sign-off ``a`` counts for the Mode B gate now: it is the newest record of its role on the latest round,
        APPROVED, not stale, by someone who is not an author (then or now), and the round is independent now — what
        NO_INDEPENDENT_APPROVAL / NO_SAFETY_APPROVAL ask for. The gate (``approved_by``) and the sign-off list
        (``counts_now``, owner answer (a) to N-15, 2026-12-18) both ask this. A stale approval on the latest round comes
        with a stale round, which the gate reports first; the check here is kept so the function is right on its own
        (stage review R1 FND-017, N-07)."""
        rv = self.latest
        return (self.reads(a) and rv is not None
                and self.independent_now and a.decision == "APPROVED" and not a.stale
                and a.approver_id not in rv.author_ids and a.approver_id not in self.authors)

    def approved_by(self, role: str) -> bool:
        """The newest record of ``role`` on the latest round counts now (``counts``)."""
        a = self.newest_by_role.get(role)
        return a is not None and self.counts(a)

    def rejected_roles(self) -> list[str]:
        return [r for r in APPROVAL_ROLES if r in self.newest_by_role and self.newest_by_role[r].decision == "REJECTED"]


def _round(r, findings: tuple[Finding, ...], authors_now: frozenset[UUID]) -> ReviewRound:
    declared = r[8] is None
    authors = (r[7],) if declared else tuple(r[8])
    rv = ReviewRound(r[0], r[1], r[2], r[3], r[4].strip(), r[5], r[6], authors, "DECLARED" if declared else "DERIVED",
                     r[9], r[10], r[11], r[12], findings, r[13])
    return replace(rv, independent_now=rv.independent_given(authors_now))


def _asils(c, revision: UUID) -> dict[UUID, str | None]:
    """The current ASIL of every tagged work product of the revision (MOD-14's tag table, same module owner)."""
    return dict(c.execute("SELECT entity_id, asil FROM wp2.work_product_tag WHERE design_revision_id = %s",
                          (revision,)).fetchall())


def _rounds(c, revision: UUID, subject: UUID | None = None) -> list[ReviewRound]:
    sql = f"SELECT {_REVIEW_COLS} FROM wp2.review WHERE design_revision_id = %s"
    args: list = [revision]
    if subject is not None:
        sql += " AND subject_id = %s"
        args.append(subject)
    rows = c.execute(sql + " ORDER BY subject_id, round", args).fetchall()
    items: dict[UUID, list[Finding]] = {}
    for rid, fid, sev, statement, fix in c.execute(
            "SELECT review_id, finding_id, severity, statement, required_fix FROM wp2.review_item "
            "WHERE design_revision_id = %s ORDER BY review_id, finding_id", (revision,)).fetchall():
        items.setdefault(rid, []).append(Finding(fid, sev, statement, fix))
    now = trace.authors_by_item(c, revision)
    return [_round(r, tuple(items.get(r[0], ())), now.get(r[3], frozenset())) for r in rows]


def _approvals(c, revision: UUID, subject: UUID | None = None) -> list[Approval]:
    sql = (f"SELECT {_APPROVAL_COLS}, r.subject_fingerprint, r.subject_asil, r.author_ids IS NOT NULL "
           "FROM wp2.approval_record a "
           "LEFT JOIN wp2.review r ON r.id = a.review_id WHERE a.design_revision_id = %s")
    args: list = [revision]
    if subject is not None:
        sql += " AND a.subject_id = %s"
        args.append(subject)
    out, current = [], {}
    asils = _asils(c, revision)
    for r in c.execute(sql + " ORDER BY a.decided_at, a.id", args).fetchall():
        key = (r[2], r[3])
        if key not in current:
            current[key] = trace.fingerprint(c, revision, r[2], r[3])
        # P.2 ST-6: stale when the subject no longer has the content the review judged (or no longer exists); A-25: or
        # its ASIL is no longer the one a derived round judged
        stale = current[key] is None or (r[10] is not None and r[10].strip() != current[key]) \
            or (r[4] is not None and bool(r[12]) and asils.get(r[3]) != r[11])
        out.append(Approval(*r[:10], stale))
    return out


# ---------------------------------------------------------------------- MOD-15's port (MOD-14 board and gate)
def subject_states(c, revision: UUID) -> dict[UUID, SubjectState]:
    """Review state of every reviewed or approved subject of the revision. Call as ``peep_wp2``.

    The latest round decides: content, or the tag's ASIL (A-25), changed since → STALE; REWORK_REQUIRED → IN_REWORK; REJECT → REJECTED; an
    accepting verdict → ACCEPTED, then the newest record of each approval role resting on that round: any REJECTED →
    REJECTED, else any APPROVED → APPROVED, else SELF_APPROVED. With no round, the newest approval decides (Mode A).
    """
    latest: dict[UUID, ReviewRound] = {}
    for r in _rounds(c, revision):
        latest[r.subject_id] = r                                  # ordered by round: the last one wins
    by_subject: dict[UUID, list[Approval]] = {}
    for a in _approvals(c, revision):
        by_subject.setdefault(a.subject_id, []).append(a)
    out: dict[UUID, SubjectState] = {}
    asils = _asils(c, revision)
    for subject in set(latest) | set(by_subject):
        rv = latest.get(subject)
        resting = [a for a in by_subject.get(subject, []) if a.review_id == (rv.id if rv else None)]
        newest = {a.approval_role: a for a in resting}            # ordered by time: the newest per role wins
        authors = frozenset(trace.authors(c, revision, subject))
        if rv is None:
            state = resting[-1].decision if resting else "NOT_REVIEWED"
            if resting and resting[-1].stale:
                state = "STALE"
            out[subject] = SubjectState(state, None, None, bool(resting and resting[-1].stale), newest, authors)
            continue
        if (trace.fingerprint(c, revision, rv.subject_kind, subject) != rv.subject_fingerprint
                or rv.asil_changed(asils.get(subject))):                           # A-25: an ASIL change is a change
            out[subject] = SubjectState("STALE", rv.round, rv, True, newest, authors)
            continue
        if rv.verdict not in ACCEPTING:
            state = "IN_REWORK" if rv.verdict == "REWORK_REQUIRED" else "REJECTED"
            out[subject] = SubjectState(state, rv.round, rv, False, newest, authors)
            continue
        decisions = {a.decision for a in newest.values()}
        state = ("REJECTED" if "REJECTED" in decisions else "APPROVED" if "APPROVED" in decisions
                 else "SELF_APPROVED" if "SELF_APPROVED" in decisions else "ACCEPTED")
        out[subject] = SubjectState(state, rv.round, rv, False, newest, authors)
    return out


class ReviewServiceImpl:
    """Role ``peep_wp2``; one transaction per operation."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp2", self.tenant)

    # ------------------------------------------------------------------ reads
    def list_reviews(self, ctx: CallContext, revision: UUID, subject_id: UUID | None = None) -> list[ReviewRound]:
        """Review rounds with their findings, by subject and round. Timeout: 5 s. Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(5).check("list_reviews")
        with self._uow() as c:
            _visible(c, revision)
            return _rounds(c, revision, subject_id)

    def list_approvals(self, ctx: CallContext, revision: UUID, subject_id: UUID | None = None) -> list[Approval]:
        """Approval records, oldest first, each with its stale flag and whether the gate counts it now. Timeout: 5 s.
        Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(5).check("list_approvals")
        with self._uow() as c:
            _visible(c, revision)
            return _counted(c, self.tenant, revision, _approvals(c, revision, subject_id))

    # ------------------------------------------------------------------ writes (RECORD rows)
    def create_review(self, ctx: CallContext, revision: UUID, subject_kind: str, subject_id: UUID, round_no: int,
                      verdict: str, findings: list[Finding], review_ref: str | None = None,
                      summary: str | None = None) -> ReviewRound:
        """Record one review round and its findings in one transaction; the caller is the reviewer, the authors are
        derived.

        Timeout: 10 s. Errors: REVISION_NOT_FOUND, RESOURCE_NOT_FOUND (the subject is not an entity of the revision),
        REQ_SCHEMA_INVALID (a finding id given twice), REVIEW_ROUND_INVALID (not the next round),
        REVIEW_VERDICT_INCONSISTENT (accepting verdict with a Blocker or Major finding); Mode B: REVIEW_AUTHOR_UNKNOWN,
        REVIEW_INDEPENDENCE_VIOLATION, APPROVAL_POLICY_VIOLATION (reviewer role); STATUS_NOT_PERMITTED (AI actor).
        """
        ctx.with_budget(10).check("create_review")
        _human(ctx, "review")
        ids = [f.finding_id for f in findings]
        if len(set(ids)) != len(ids):
            raise PortError("REQ_SCHEMA_INVALID", "each finding id is given once per review round",
                            details={"field": "findings"})
        reviewer = ctx.actor.id
        rid = uuid.uuid4()
        with self._uow() as c:
            _visible(c, revision)
            fp = trace.fingerprint(c, revision, subject_kind, subject_id)
            if fp is None:
                raise _no_subject(subject_kind, subject_id)
            if trace.revision_mode_b(c, self.tenant, revision):
                authors = trace.authors(c, revision, subject_id)
                if not trace.content_author_known(c, revision, subject_id):     # writers of its ASIL only: N-04
                    raise PortError("REVIEW_AUTHOR_UNKNOWN", f"no author of the content is recorded for {subject_kind} "
                                    f"{subject_id}; it cannot be reviewed in Mode B", details={"subject": str(subject_id)})
                if reviewer in authors:
                    raise _independence(reviewer, subject_id, "review")
                rbac.require_role(c, self.tenant, reviewer, ("REVIEWER", "SAFETY_MANAGER"), "reviewing (Mode B)")
                rbac.require_person(c, reviewer, "reviewing")                                            # A-26
            c.execute("INSERT INTO wp2.review (tenant_id, id, design_revision_id, subject_kind, subject_id, "
                      "subject_fingerprint, round, review_ref, author_id, author_ids, reviewer_id, verdict, summary) "
                      "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,NULL,'{}',%s,%s,%s)",
                      (self.tenant, rid, revision, subject_kind, subject_id, fp, round_no, review_ref, reviewer,
                       verdict, summary))
            for f in findings:
                c.execute("INSERT INTO wp2.review_item (tenant_id, design_revision_id, review_id, finding_id, "
                          "severity, statement, required_fix) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, revision, rid, f.finding_id, f.severity, f.statement, f.required_fix))
            _audit(c, self.tenant, ctx, "RECORD_REVIEW", "REVIEW", rid)
        with self._uow() as c:                                    # the verdict rule is checked at commit; read back after
            return next(r for r in _rounds(c, revision, subject_id) if r.id == rid)

    def create_approval(self, ctx: CallContext, revision: UUID, subject_kind: str, subject_id: UUID,
                        review_id: UUID | None, approval_role: str, decision: str,
                        rationale: str | None = None) -> Approval:
        """Record a sign-off; the caller is the approver.

        Timeout: 10 s. Errors: REVISION_NOT_FOUND, RESOURCE_NOT_FOUND (subject, or review round, not in the revision),
        APPROVAL_POLICY_VIOLATION (not the latest round, a non-accepting round, another subject's round; Mode B: no
        round, SELF_APPROVED, the role is not held; Mode A: APPROVED without a round or by an author),
        REVIEW_INDEPENDENCE_VIOLATION (Mode B: the approver is among the round's or the subject's authors),
        STATUS_NOT_PERMITTED (AI actor).
        """
        ctx.with_budget(10).check("create_approval")
        _human(ctx, "approve")
        approver = ctx.actor.id
        aid = uuid.uuid4()
        with self._uow() as c:
            _visible(c, revision)
            if not trace.entity_exists(c, revision, subject_kind, subject_id):
                raise _no_subject(subject_kind, subject_id)
            authors = set(trace.authors(c, revision, subject_id))
            if review_id is not None:
                rv = next((r for r in _rounds(c, revision, subject_id) if r.id == review_id), None)
                if rv is None and c.execute("SELECT 1 FROM wp2.review WHERE id = %s AND design_revision_id = %s",
                                            (review_id, revision)).fetchone() is None:
                    raise PortError("RESOURCE_NOT_FOUND", f"review round {review_id} not found in this revision",
                                    details={"kind": "review", "id": str(review_id)})
                if rv is not None:
                    authors |= set(rv.author_ids)
            if trace.revision_mode_b(c, self.tenant, revision):
                if review_id is None:
                    raise PortError("APPROVAL_POLICY_VIOLATION", "an approval rests on a review round (Mode B)")
                if decision == "SELF_APPROVED":
                    raise PortError("APPROVAL_POLICY_VIOLATION", "SELF_APPROVED is refused in Mode B (ADR-089 §4)")
                if approver in authors:
                    raise _independence(approver, subject_id, "approve")
                rbac.require_role(c, self.tenant, approver, (approval_role,), f"signing off as {approval_role} (Mode B)")
                rbac.require_person(c, approver, "signing off")                                          # A-26
            c.execute("INSERT INTO wp2.approval_record (tenant_id, id, design_revision_id, subject_kind, subject_id, "
                      "review_id, approver_id, approval_role, decision, rationale) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, aid, revision, subject_kind, subject_id, review_id, approver, approval_role,
                       decision, rationale))
            _audit(c, self.tenant, ctx, f"RECORD_APPROVAL_{decision}", "APPROVAL_RECORD", aid)
            return next(a for a in _counted(c, self.tenant, revision, _approvals(c, revision, subject_id)) if a.id == aid)


# ---------------------------------------------------------------------- helpers
def _counted(c, tenant: UUID, revision: UUID, approvals: list[Approval]) -> list[Approval]:
    """Each approval with ``counts_now`` from the gate's own rule (``SubjectState.counts``; N-15) and
    ``needed_for_release``: the gate reads this record (``SubjectState.reads``) and needs a sign-off of its role on its
    subject (MOD-14's ``vmodel.sign_offs_needed``, the rule ``_blockers`` applies; task review r2 PR-007, owner answer
    (a) of 2026-12-18) — false in Mode A, on an UNKNOWN design of a variant that never was Mode B, for SAFETY_MANAGER
    on an item that is not ASIL A–D, and for a replaced record."""
    # MOD-14's gate port; imported here because vmodel imports this module
    from peep.revision import vmodel
    states = subject_states(c, revision)
    needed = vmodel.sign_offs_needed(c, tenant, revision)
    out = []
    for a in approvals:
        st = states.get(a.subject_id)
        out.append(replace(a, counts_now=st is not None and st.counts(a),
                           needed_for_release=st is not None and st.reads(a)
                           and a.approval_role in needed.get(a.subject_id, ())))
    return out


def _human(ctx: CallContext, what: str) -> None:
    if ctx.actor.kind == ActorKind.AI:                            # ADR-089 §8: the Human Gate is a person's
        raise PortError("STATUS_NOT_PERMITTED", f"an AI actor cannot {what} through this route")


def _visible(c, revision: UUID) -> None:
    if wp2.revision_state(c, revision) is None:
        raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")


def _no_subject(kind: str, subject: UUID) -> PortError:
    return PortError("RESOURCE_NOT_FOUND", f"subject {kind} {subject} is not an entity of this revision",
                     details={"kind": kind, "id": str(subject)})


def _independence(user: UUID, subject: UUID, what: str) -> PortError:
    return PortError("REVIEW_INDEPENDENCE_VIOLATION", f"I3 independence: user {user} created or changed {subject} and "
                     f"cannot {what} it (ADR-089 §4)", details={"user": str(user), "subject": str(subject)})


def _audit(c, tenant: UUID, ctx: CallContext, action: str, kind: str, object_id: UUID) -> None:
    c.execute("INSERT INTO platform.audit_event (tenant_id, actor_id, actor_kind, action, object_kind, object_id, "
              "correlation_id, chain_seq, row_hash) VALUES (%s,%s,%s,%s,%s,%s,%s,0,'')",
              (tenant, ctx.actor.id, ctx.actor.kind.value, action, kind, object_id, ctx.correlation_id))
