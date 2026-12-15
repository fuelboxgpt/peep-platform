"""MOD-15 universal review workflow: review rounds, findings and approval records (migration 0028) — PH-05 WT-1.

ADR-089 §2 (FND ids, severities; an accepting verdict has no Blocker or Major finding), §4 (I3 independence), §8
(a sign-off rests on the latest round with an accepting verdict); T.2 OD-TEN-4 / RK-17 (Mode A self-approval).

The caller of ``create_review`` is the reviewer; the caller of ``create_approval`` is the approver. Every row is a
RECORD (append-only). The rules are enforced by the database triggers of migration 0028; the Mode B rules are checked
here first so the refusal names the rule before any row is written:

* Mode B (AUTOMOTIVE_ISO26262_ASPICE): author != reviewer, author holds AUTHOR, reviewer holds REVIEWER or
  SAFETY_MANAGER; an approval rests on a review round, is never SELF_APPROVED, the approver is not the author and
  holds the role signed with.
* Mode A (GENERAL_PE): no role is needed and the author may review; an author approving their own work product records
  SELF_APPROVED, which never counts as independent.

The tables are in schema ``wp2`` and written under the role ``peep_wp2`` (grants of migration 0028).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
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
_REVIEW_COLS = ("id, design_revision_id, subject_kind, subject_id, subject_fingerprint, round, review_ref, author_id, "
                "reviewer_id, verdict, summary, reviewed_at")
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
    author_id: UUID
    reviewer_id: UUID
    verdict: str
    summary: str | None
    reviewed_at: datetime
    findings: tuple[Finding, ...] = ()

    @property
    def independent(self) -> bool:
        return self.author_id != self.reviewer_id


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


@dataclass(frozen=True)
class SubjectState:
    """Review state of one subject (``ReviewState`` of the API contract) and what the Mode B gate needs of it."""

    state: str
    latest_round: int | None
    independent_approval_roles: frozenset[str] = frozenset()   # roles of APPROVED sign-offs on the current content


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
    return [ReviewRound(r[0], r[1], r[2], r[3], r[4].strip(), r[5], r[6], r[7], r[8], r[9], r[10], r[11],
                        tuple(items.get(r[0], ()))) for r in rows]


def _approvals(c, revision: UUID, subject: UUID | None = None) -> list[Approval]:
    sql = (f"SELECT {_APPROVAL_COLS}, r.subject_fingerprint FROM wp2.approval_record a "
           "LEFT JOIN wp2.review r ON r.id = a.review_id WHERE a.design_revision_id = %s")
    args: list = [revision]
    if subject is not None:
        sql += " AND a.subject_id = %s"
        args.append(subject)
    out, current = [], {}
    for r in c.execute(sql + " ORDER BY a.decided_at, a.id", args).fetchall():
        key = (r[2], r[3])
        if key not in current:
            current[key] = trace.fingerprint(c, revision, r[2], r[3])
        # P.2 ST-6: stale when the subject no longer has the content the review judged (or no longer exists)
        stale = current[key] is None or (r[10] is not None and r[10].strip() != current[key])
        out.append(Approval(*r[:10], stale))
    return out


# ---------------------------------------------------------------------- MOD-15's port (MOD-14 board and gate)
def subject_states(c, revision: UUID) -> dict[UUID, SubjectState]:
    """Review state of every reviewed or approved subject of the revision. Call as ``peep_wp2``.

    The latest round decides: REWORK_REQUIRED → IN_REWORK, REJECT → REJECTED, an accepting verdict → ACCEPTED, then the
    newest approval resting on that round (or, with no round at all, the newest approval) → APPROVED, SELF_APPROVED or
    REJECTED. A subject whose content changed after the latest round is STALE.
    """
    latest: dict[UUID, ReviewRound] = {}
    for r in _rounds(c, revision):
        latest[r.subject_id] = r                                  # ordered by round: the last one wins
    by_subject: dict[UUID, list[Approval]] = {}
    for a in _approvals(c, revision):
        by_subject.setdefault(a.subject_id, []).append(a)
    out: dict[UUID, SubjectState] = {}
    for subject in set(latest) | set(by_subject):
        rv = latest.get(subject)
        resting = [a for a in by_subject.get(subject, []) if a.review_id == (rv.id if rv else None)]
        if rv is None:
            state = resting[-1].decision if resting else "NOT_REVIEWED"
            if resting and resting[-1].stale:
                state = "STALE"
            out[subject] = SubjectState(state, None)
            continue
        if trace.fingerprint(c, revision, rv.subject_kind, subject) != rv.subject_fingerprint:
            out[subject] = SubjectState("STALE", rv.round)
            continue
        if rv.verdict not in ACCEPTING:
            out[subject] = SubjectState("IN_REWORK" if rv.verdict == "REWORK_REQUIRED" else "REJECTED", rv.round)
            continue
        state = resting[-1].decision if resting else "ACCEPTED"
        roles = frozenset(a.approval_role for a in resting
                          if a.decision == "APPROVED" and a.approver_id != rv.author_id) if rv.independent else frozenset()
        out[subject] = SubjectState(state, rv.round, roles)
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
        """Approval records, oldest first, each with its stale flag. Timeout: 5 s. Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(5).check("list_approvals")
        with self._uow() as c:
            _visible(c, revision)
            return _approvals(c, revision, subject_id)

    # ------------------------------------------------------------------ writes (RECORD rows)
    def create_review(self, ctx: CallContext, revision: UUID, subject_kind: str, subject_id: UUID, round_no: int,
                      author_id: UUID, verdict: str, findings: list[Finding], review_ref: str | None = None,
                      summary: str | None = None) -> ReviewRound:
        """Record one review round and its findings in one transaction; the caller is the reviewer.

        Timeout: 10 s. Errors: REVISION_NOT_FOUND, RESOURCE_NOT_FOUND (the subject is not an entity of the revision,
        or the author is not a user account), REQ_SCHEMA_INVALID (a finding id given twice), REVIEW_ROUND_INVALID
        (not the next round), REVIEW_VERDICT_INCONSISTENT (accepting verdict with a Blocker or Major finding),
        APPROVAL_POLICY_VIOLATION (Mode B independence and roles), STATUS_NOT_PERMITTED (AI actor).
        """
        ctx.with_budget(10).check("create_review")
        _human(ctx, "review")
        ids = [f.finding_id for f in findings]
        if len(set(ids)) != len(ids):
            raise PortError("REQ_SCHEMA_INVALID", "each finding id is given once per review round",
                            details={"field": "findings"})
        reviewer = ctx.actor.id
        rid = uuid.uuid4()
        try:
            with self._uow() as c:
                _visible(c, revision)
                fp = trace.fingerprint(c, revision, subject_kind, subject_id)
                if fp is None:
                    raise _no_subject(subject_kind, subject_id)
                if trace.revision_profile(c, self.tenant, revision) == MODE_B:
                    if author_id == reviewer:
                        raise PortError("APPROVAL_POLICY_VIOLATION", "I3 independence: the author cannot review their "
                                        "own work product (ADR-089 §4)")
                    rbac.require_role(c, self.tenant, author_id, ("AUTHOR",), "the author of a reviewed work product (Mode B)")
                    rbac.require_role(c, self.tenant, reviewer, ("REVIEWER", "SAFETY_MANAGER"), "reviewing (Mode B)")
                c.execute("INSERT INTO wp2.review (tenant_id, id, design_revision_id, subject_kind, subject_id, "
                          "subject_fingerprint, round, review_ref, author_id, reviewer_id, verdict, summary) "
                          "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, rid, revision, subject_kind, subject_id, fp, round_no, review_ref, author_id,
                           reviewer, verdict, summary))
                for f in findings:
                    c.execute("INSERT INTO wp2.review_item (tenant_id, design_revision_id, review_id, finding_id, "
                              "severity, statement, required_fix) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                              (self.tenant, revision, rid, f.finding_id, f.severity, f.statement, f.required_fix))
                _audit(c, self.tenant, ctx, "RECORD_REVIEW", "REVIEW", rid)
        except psycopg.errors.ForeignKeyViolation as e:
            raise PortError("RESOURCE_NOT_FOUND", f"author {author_id} is not a user account",
                            details={"kind": "user", "id": str(author_id)}) from e
        with self._uow() as c:                                    # the verdict rule is checked at commit; read back after
            return next(r for r in _rounds(c, revision, subject_id) if r.id == rid)

    def create_approval(self, ctx: CallContext, revision: UUID, subject_kind: str, subject_id: UUID,
                        review_id: UUID | None, approval_role: str, decision: str,
                        rationale: str | None = None) -> Approval:
        """Record a sign-off; the caller is the approver.

        Timeout: 10 s. Errors: REVISION_NOT_FOUND, RESOURCE_NOT_FOUND (subject, or review round, not in the revision),
        APPROVAL_POLICY_VIOLATION (not the latest round, a non-accepting round, another subject's round; Mode B: no
        round, SELF_APPROVED, the approver is the author or lacks the role; Mode A: APPROVED without a round or by the
        author), STATUS_NOT_PERMITTED (AI actor).
        """
        ctx.with_budget(10).check("create_approval")
        _human(ctx, "approve")
        approver = ctx.actor.id
        aid = uuid.uuid4()
        with self._uow() as c:
            _visible(c, revision)
            if not trace.entity_exists(c, revision, subject_kind, subject_id):
                raise _no_subject(subject_kind, subject_id)
            author = None
            if review_id is not None:
                rv = c.execute("SELECT author_id FROM wp2.review WHERE id = %s AND design_revision_id = %s",
                               (review_id, revision)).fetchone()
                if rv is None:
                    raise PortError("RESOURCE_NOT_FOUND", f"review round {review_id} not found in this revision",
                                    details={"kind": "review", "id": str(review_id)})
                author = rv[0]
            if trace.revision_profile(c, self.tenant, revision) == MODE_B:
                if review_id is None:
                    raise PortError("APPROVAL_POLICY_VIOLATION", "an approval rests on a review round (Mode B)")
                if decision == "SELF_APPROVED":
                    raise PortError("APPROVAL_POLICY_VIOLATION", "SELF_APPROVED is refused in Mode B (ADR-089 §4)")
                if approver == author:
                    raise PortError("APPROVAL_POLICY_VIOLATION", "I3 independence: the author cannot approve their own "
                                    "work product (ADR-089 §4)")
                rbac.require_role(c, self.tenant, approver, (approval_role,), f"signing off as {approval_role} (Mode B)")
            c.execute("INSERT INTO wp2.approval_record (tenant_id, id, design_revision_id, subject_kind, subject_id, "
                      "review_id, approver_id, approval_role, decision, rationale) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, aid, revision, subject_kind, subject_id, review_id, approver, approval_role,
                       decision, rationale))
            _audit(c, self.tenant, ctx, f"RECORD_APPROVAL_{decision}", "APPROVAL_RECORD", aid)
            return next(a for a in _approvals(c, revision, subject_id) if a.id == aid)


# ---------------------------------------------------------------------- helpers
def _human(ctx: CallContext, what: str) -> None:
    if ctx.actor.kind == ActorKind.AI:                            # ADR-089 §8: the Human Gate is a person's
        raise PortError("STATUS_NOT_PERMITTED", f"an AI actor cannot {what} through this route")


def _visible(c, revision: UUID) -> None:
    if wp2.revision_state(c, revision) is None:
        raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")


def _no_subject(kind: str, subject: UUID) -> PortError:
    return PortError("RESOURCE_NOT_FOUND", f"subject {kind} {subject} is not an entity of this revision",
                     details={"kind": kind, "id": str(subject)})


def _audit(c, tenant: UUID, ctx: CallContext, action: str, kind: str, object_id: UUID) -> None:
    c.execute("INSERT INTO platform.audit_event (tenant_id, actor_id, actor_kind, action, object_kind, object_id, "
              "correlation_id, chain_seq, row_hash) VALUES (%s,%s,%s,%s,%s,%s,%s,0,'')",
              (tenant, ctx.actor.id, ctx.actor.kind.value, action, kind, object_id, ctx.correlation_id))
