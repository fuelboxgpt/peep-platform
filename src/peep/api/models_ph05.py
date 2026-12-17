"""PH-05 locked API contract: compliance profile, RBAC, trace links and suspect marks, V-model board, reviews and
approvals, versioned standards — task PH-05-CONTRACT (ADR-089 §2, §2a, §4, §8; ADR-090), amended by A1 (ADR-092:
profile pin, derived review authors, role administration, Mode B gate codes and trace gaps, SEooC assumptions of use).

These bodies are the contract the three PH-05 worktrees build against (tasks/PH-05/STAGE_PLAN.md). They change only
by a contract amendment, never inside a worktree. Value sets equal the CHECK constraints of migrations 0026–0028 and,
for the values A1 adds (role ADMINISTRATOR), of migration 0029, which WT-1 writes to ADR-092 §3. The routes that use
them are in ``routes/compliance.py`` (WT-1) and ``routes/standards.py`` (WT-2).
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, get_args
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from peep.api.models import Strict

# ------------------------------------------------------------------ value sets (migrations 0026–0028)
ComplianceProfile = Literal["GENERAL_PE", "AUTOMOTIVE_ISO26262_ASPICE"]
AsilLevel = Literal["QM", "ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D", "SEooC"]          # variant level (ADR-090)
Asil = Literal["QM", "ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D"]                        # work product (ADR-089 §4)
Role = Literal["AUTHOR", "REVIEWER", "SAFETY_MANAGER", "APPROVER", "ADMINISTRATOR"]  # ADMINISTRATOR: A1 (ADR-092)
VStage = Literal["V-REQ", "V-ARCH", "V-DESIGN", "V-IMPL", "V-UNIT", "V-INT", "V-SYS"]   # ADR-089 §2a, in V order
ProcessGroup = Literal["SYS", "HWE", "SWE"]
LinkType = Literal["DERIVES_FROM", "ALLOCATED_TO", "SATISFIED_BY", "REALISES", "IMPLEMENTS", "ALLOCATES",
                   "VERIFIED_BY", "EVIDENCED_BY", "SUPERSEDES"]                     # Rev 3.0 P.1 (PROPOSED vocabulary)
Verdict = Literal["ACCEPT", "ACCEPT_WITH_OBSERVATIONS", "REWORK_REQUIRED", "REJECT"]
Severity = Literal["Blocker", "Major", "Minor"]
Decision = Literal["APPROVED", "SELF_APPROVED", "REJECTED"]
ApprovalRole = Literal["APPROVER", "SAFETY_MANAGER"]
ReviewState = Literal["NOT_REVIEWED", "IN_REWORK", "ACCEPTED", "APPROVED", "SELF_APPROVED", "REJECTED", "STALE"]
Fingerprint = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
EntityKind = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_]{0,62}$")]
DecisionRef = Annotated[str, Field(pattern=r"^(ADR|DR)-[0-9]{3,}$")]
AsilBasis = Literal["ASSIGNED", "ASSUMED"]          # ASSUMED: the variant level is SEooC (A1, ADR-092 §2.5)
AuthorBasis = Literal["DERIVED", "DECLARED"]        # DECLARED only for rounds stored before migration 0029 (ADR-092)
ProfileBasis = Literal["DRAFT_CREATION", "SET_EXPLICITLY", "LOCKFILE_PIN", "UNKNOWN"]   # ADR-092 §2.1 (A-01, A-17)
# Mode B RELEASE blockers (A1, ADR-092 §2.4): every entry of release_blockers is one line, starts with one of these codes
# and ": ". The tuple is derived from the Literal so the two cannot drift (review A1-R2 FND-004).
ReleaseBlockerCode = Literal["PROFILE_UNKNOWN", "SUSPECT_LINK", "UNTAGGED", "ASIL_MISSING", "NOT_REVIEWED",
                             "REVIEW_NOT_ACCEPTED", "REVIEW_STALE", "NO_INDEPENDENT_APPROVAL", "NO_SAFETY_APPROVAL",
                             "APPROVAL_REJECTED", "CHANGE_TRACKING_MISSING"]
RELEASE_BLOCKER_CODES: tuple[str, ...] = get_args(ReleaseBlockerCode)
ReleaseBlocker = Annotated[str, Field(pattern=r"^(" + "|".join(RELEASE_BLOCKER_CODES) + r"): [^\r\n]+$")]
TraceGapKind = Literal["SOURCE", "DESIGN", "TEST_CASE", "EVIDENCE"]                # ADR-089 §4 bidirectional trace
AouKey = Annotated[str, Field(pattern=r"^AOU-[A-Z0-9][A-Z0-9_.-]{0,62}$")]

V_STAGES: tuple[str, ...] = ("V-REQ", "V-ARCH", "V-DESIGN", "V-IMPL", "V-UNIT", "V-INT", "V-SYS")


# ------------------------------------------------------------------ MOD-02 compliance profile (built in the lock)
class CompliancePolicyIn(Strict):
    """``PUT /variants/{variant_id}/compliance-profile``. Mode B states its ASIL level; Mode A has none. Mode B → Mode A
    needs ``decision_ref``, a new owner decision record (ADR-089 Q-4 a). A1 (ADR-092 §2.3, OWNER-ANSWERS-R1 A-19,
    A-22): Mode B needs two or more people; only members that are people count, members that are not people (service
    or AI accounts) do not. On a tenant with fewer than two such members the change to Mode B is refused (409
    ``MODE_B_NEEDS_TWO_MEMBERS``). Built by WT-1 in its fix round."""

    compliance_profile: ComplianceProfile
    asil_level: AsilLevel | None = None
    decision_ref: DecisionRef | None = None


class RevisionComplianceIn(Strict):
    """``PUT /revisions/{revision_id}/compliance-profile`` (A1, ADR-092 §2.1, OWNER-ANSWERS-R1 A-17): sets the profile
    and ASIL level of a revision created before migration 0029, whose values are UNKNOWN. Only a member holding APPROVER
    (403 ``APPROVAL_POLICY_VIOLATION``), only once and only while UNKNOWN (409 ``COMPLIANCE_PROFILE_CHANGE_REFUSED``).
    Mode B states its ASIL level; Mode A has none (422 otherwise).

    A-23: ``GENERAL_PE`` (Mode A) on a revision whose variant is or has been Mode B needs ``decision_ref``, an owner
    decision record (ADR-089 Q-4 a, as for the variant); rationale text alone is refused (409
    ``COMPLIANCE_PROFILE_CHANGE_REFUSED``). ``rationale`` and ``decision_ref`` are stored with the revision's values
    (migration 0029, ADR-092 §3 item 1) and returned in ``RevisionComplianceOut``."""

    compliance_profile: ComplianceProfile
    asil_level: AsilLevel | None = None
    rationale: str = Field(min_length=1, max_length=4000)
    decision_ref: DecisionRef | None = None


class RevisionComplianceOut(BaseModel):
    revision_id: UUID
    compliance_profile: ComplianceProfile | None = Field(description="None = UNKNOWN (created before migration 0029, "
                                                         "not set yet)")
    asil_level: AsilLevel | None
    basis: ProfileBasis
    set_by: UUID | None = Field(description="The APPROVER who set it; only for basis SET_EXPLICITLY")
    set_at: datetime | None
    rationale: str | None = Field(description="The APPROVER's rationale as stored; only for basis SET_EXPLICITLY")
    decision_ref: DecisionRef | None = Field(description="Owner decision record as stored (A-23): always present when "
                                             "Mode A was set on a revision whose variant is or has been Mode B, "
                                             "otherwise as given; only for basis SET_EXPLICITLY")


# ------------------------------------------------------------------ MOD-01 RBAC (WT-1)
class MembershipOut(BaseModel):
    user_id: UUID
    display_name: str
    roles: list[Role]


class MembershipPage(BaseModel):
    items: list[MembershipOut]
    next_cursor: str | None


class MembershipRolesIn(Strict):
    """``PUT /memberships/{user_id}/roles``: the complete role set of the member (replaces the stored set).

    A1 (ADR-092 §2.3; A-03 reading confirmed by A-19): a caller holding APPROVER or ADMINISTRATOR may change other
    members' roles, never their own; a change that
    leaves the tenant with no APPROVER or ADMINISTRATOR is refused (403 ``ROLE_CHANGE_REFUSED``). The first holder is
    set at install, not through this route."""

    roles: list[Role] = Field(max_length=5)

    @field_validator("roles")
    @classmethod
    def _distinct(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("roles must be distinct")
        return v


# ------------------------------------------------------------------ MOD-14 trace links and suspect marks (WT-1)
class TraceLinkIn(Strict):
    """A new authored trace link; both ends are entities of the revision. The server records the source's current
    content fingerprint; a new link is never suspect."""

    link_type: LinkType
    source_kind: EntityKind
    source_id: UUID
    target_kind: EntityKind
    target_id: UUID


class TraceLinkOut(BaseModel):
    id: UUID
    revision_id: UUID
    link_type: LinkType
    source_kind: str
    source_id: UUID
    target_kind: str
    target_id: UUID
    source_fingerprint: Fingerprint
    is_suspect: bool
    suspect_change_id: UUID | None
    created_by: UUID
    created_at: datetime


class TraceLinkPage(BaseModel):
    items: list[TraceLinkOut]
    next_cursor: str | None


class TraceConfirmationIn(Strict):
    """Clears a suspect mark. ``change_id`` must be the link's ``suspect_change_id``; in Mode B the caller holds REVIEWER
    or SAFETY_MANAGER and changed the source not since the link was last confirmed (A-37)."""

    change_id: UUID
    rationale: str = Field(min_length=1, max_length=4000)


class TraceConfirmationOut(BaseModel):
    id: UUID
    trace_link_id: UUID
    change_id: UUID
    confirmed_by: UUID
    rationale: str
    confirmed_at: datetime


# ------------------------------------------------------------------ V-model board (WT-1 serves, WT-3 shows)
class WorkProductTagIn(Strict):
    """``PUT /revisions/{revision_id}/work-products/{entity_id}/tag``."""

    entity_kind: EntityKind
    v_stage: VStage
    process_group: ProcessGroup | None = None
    base_practice: str | None = Field(default=None, min_length=1, max_length=40)
    asil: Asil | None = None


class WorkProductTagOut(BaseModel):
    entity_id: UUID
    entity_kind: str
    v_stage: VStage
    process_group: ProcessGroup | None
    base_practice: str | None
    asil: Asil | None
    asil_basis: AsilBasis | None = Field(description="ASSUMED when the revision's pinned ASIL level is SEooC (the tag's "
                                         "asil is the SEooC's assumed ASIL), ASSIGNED otherwise; None when asil is None, "
                                         "or while the revision's profile and ASIL level are UNKNOWN (A1, ADR-092 §2.5; "
                                         "UNKNOWN is never defaulted, PH-05 stage review R1 FND-011)")


class VModelItemOut(BaseModel):
    entity_id: UUID
    entity_kind: str
    label: str = Field(description="Human key of the item, e.g. the requirement key or the design path")
    process_group: ProcessGroup | None
    asil: Asil | None
    asil_basis: AsilBasis | None = Field(description="As WorkProductTagOut.asil_basis")
    suspect_links_in: int = Field(ge=0, description="Suspect links whose target is this item")
    suspect_links_out: int = Field(ge=0, description="Suspect links whose source is this item")
    review_state: ReviewState
    latest_round: int | None = Field(ge=1)


class VModelStageOut(BaseModel):
    v_stage: VStage
    verified_by: VStage | None = Field(description="ADR-089 §2a pairing; None for V-IMPL")
    items: list[VModelItemOut]


class TraceGapOut(BaseModel):
    """One missing trace of one item, reported per gate (ADR-089 §4 "Gaps are reported per gate"; A1, ADR-092 §2.4).
    Reported, not blocking."""

    v_stage: VStage = Field(description="The gate (stage) of the item")
    entity_id: UUID
    entity_kind: str
    label: str
    missing: TraceGapKind = Field(description="SOURCE: requirement has no trace up to its source; DESIGN: none down to "
                                  "design; TEST_CASE: none to a test case; EVIDENCE: test case has none to evidence")


class VModelBoardOut(BaseModel):
    """``GET /revisions/{revision_id}/vmodel``: always the seven stages in V order (``V_STAGES``).

    A1 (ADR-092 §2.1): ``compliance_profile`` and ``asil_level`` are the revision's own values — pinned in the lockfile
    header at freeze, and for a revision not yet frozen the variant's values when the draft was created — not the
    variant's current values. A revision created before migration 0029 has UNKNOWN values (``compliance_profile`` None)
    until an APPROVER sets them (A-17); its release is blocked with ``PROFILE_UNKNOWN``."""

    revision_id: UUID
    compliance_profile: ComplianceProfile | None
    asil_level: AsilLevel | None
    stages: list[VModelStageOut] = Field(min_length=7, max_length=7)
    suspect_link_count: int = Field(ge=0)
    release_blockers: list[ReleaseBlocker] = Field(
        description="Mode B reasons a RELEASE freeze is blocked now; each starts with a ReleaseBlockerCode and ': ' "
                    "(A1, ADR-092 §2.4). Every requirement of the revision is covered, tagged or not. Empty in Mode A")
    trace_gaps: list[TraceGapOut] = Field(description="Mode B trace gaps per gate (reported, not blocking); empty in "
                                          "Mode A (A1, ADR-092 §2.4)")


# ------------------------------------------------------------------ MOD-15 universal review and I3 (WT-1)
class ReviewFindingIn(Strict):
    finding_id: Annotated[str, Field(pattern=r"^FND-[0-9]{3,}$")]
    severity: Severity
    statement: str = Field(min_length=1, max_length=4000)
    required_fix: str | None = Field(default=None, min_length=1, max_length=4000)


class ReviewFindingOut(BaseModel):
    finding_id: str
    severity: Severity
    statement: str
    required_fix: str | None


class ReviewRoundIn(Strict):
    """One review round, written by the reviewer (the caller). The server records the subject's content fingerprint.
    An accepting verdict carries no Blocker or Major finding.

    A1 (ADR-092 §2.2): the body names no author. The server derives the authors from the recorded creators and
    changers of the subject (``wp2.work_product_author``, migration 0029); a body with ``author_id`` is refused like any
    unknown field (422 ``REQ_SCHEMA_INVALID``). Mode B: a reviewer among the authors is refused (403
    ``REVIEW_INDEPENDENCE_VIOLATION``), a subject with no recorded author is refused (409 ``REVIEW_AUTHOR_UNKNOWN``);
    the reviewer holds REVIEWER or SAFETY_MANAGER (database rule, migrations 0028 and 0029). Every derived author held
    AUTHOR when writing: Mode B content writes by a user without the AUTHOR role are refused (A-24)."""

    subject_kind: EntityKind
    subject_id: UUID
    round: int = Field(ge=1)
    review_ref: Annotated[str, Field(pattern=r"^REV-WP-[0-9]{2}-[0-9]{3,}-[A-Z0-9]+(-[A-Z0-9]+)*-R[0-9]+$")] | None = None
    verdict: Verdict
    summary: str | None = Field(default=None, min_length=1, max_length=4000)
    findings: list[ReviewFindingIn] = Field(default_factory=list)


class ReviewRoundOut(BaseModel):
    id: UUID
    revision_id: UUID
    subject_kind: str
    subject_id: UUID
    subject_fingerprint: Fingerprint
    round: int
    review_ref: str | None
    author_ids: list[UUID] = Field(description="Authors of the subject when the round was recorded: derived by the "
                                   "server from who created or changed it (A1, ADR-092 §2.2)")
    author_basis: AuthorBasis = Field(description="DERIVED; DECLARED only for rounds stored before migration 0029, "
                                      "whose author the reviewer named")
    reviewer_id: UUID
    independent: bool = Field(description="author_basis is DERIVED, author_ids is not empty and reviewer_id is not "
                              "among them; a DECLARED round is never independent (A-18)")
    independent_now: bool = Field(description="independent, and reviewer_id is not among the subject's derived authors "
                                  "now: false once the reviewer has written the subject's content or its ASIL after the "
                                  "round, even if changed back (A-53). independent keeps what was recorded with the "
                                  "round; the Mode B release gate counts the latest round only while independent_now is "
                                  "true (owner answer 2026-12-18 to task review PH-05-STAGE-R1-FIX1 r1 PR-002)")
    verdict: Verdict
    summary: str | None
    findings: list[ReviewFindingOut]
    reviewed_at: datetime


class ReviewRoundPage(BaseModel):
    items: list[ReviewRoundOut]
    next_cursor: str | None


class ApprovalIn(Strict):
    """A sign-off by the caller. Rests on the latest review round with an accepting verdict; Mode B refuses
    SELF_APPROVED and needs the role (migration 0028). A1 (ADR-092 §2.2): Mode B refuses an approver among the
    subject's derived authors (403 ``REVIEW_INDEPENDENCE_VIOLATION``); Mode A records it as SELF_APPROVED (RK-17)."""

    subject_kind: EntityKind
    subject_id: UUID
    review_id: UUID | None = None
    approval_role: ApprovalRole
    decision: Decision
    rationale: str | None = Field(default=None, min_length=1, max_length=4000)


class ApprovalOut(BaseModel):
    id: UUID
    revision_id: UUID
    subject_kind: str
    subject_id: UUID
    review_id: UUID | None
    approver_id: UUID
    approval_role: ApprovalRole
    decision: Decision
    rationale: str | None
    decided_at: datetime
    stale: bool = Field(description="The subject changed after the review the approval rests on (P.2 ST-6)")
    counts_now: bool = Field(description="The Mode B release gate counts this sign-off now: the newest record of its "
                             "role on the subject's latest review round, APPROVED, not stale, the round independent "
                             "now, and the approver not among the subject's authors then or now (false once the "
                             "approver has written the subject's content or its ASIL after signing, even if changed "
                             "back, A-53). decision and stale keep what was recorded (owner answer (a) of 2026-12-18 "
                             "to PH-05-STAGE-R1-FIX1 N-15). Computed in every mode; it matters only where "
                             "needed_for_release is true")
    needed_for_release: bool = Field(description="The Mode B release gate needs this sign-off: the gate applies to the "
                                     "revision (its profile is Mode B, or UNKNOWN on a variant that is or has been Mode "
                                     "B), the subject is a requirement or a tagged work product, the role is APPROVER, "
                                     "or SAFETY_MANAGER on a subject whose ASIL is ASIL_A to ASIL_D, and this is the "
                                     "newest record of its role on the subject's latest review round. False in Mode A, "
                                     "on an UNKNOWN revision of a variant that never was Mode B, for a SAFETY_MANAGER "
                                     "sign-off of a QM item and for a replaced record. A needed APPROVED sign-off that "
                                     "is not stale and does not count now has a release blocker (NO_INDEPENDENT_APPROVAL "
                                     "or NO_SAFETY_APPROVAL) (task review PH-05-STAGE-R1-FIX1 r2 PR-007, owner answer "
                                     "(a) of 2026-12-18)")


class ApprovalPage(BaseModel):
    items: list[ApprovalOut]
    next_cursor: str | None


# ------------------------------------------------------------------ SEooC assumptions of use (WT-1; A1, ADR-092 §2.5)
class AssumptionOfUseIn(Strict):
    """``POST /revisions/{revision_id}/assumptions-of-use`` and ``PUT …/{aou_id}``: one assumption of use of a safety
    element out of context, recorded for the safety requirement it supports (ADR-089 §4; ADR-090 Q-2). Only on a
    revision whose pinned ASIL level is SEooC (409 ``SEOOC_ASSUMPTION_REFUSED`` otherwise). Mode B: a write or delete by
    a user without the AUTHOR role is refused (403 ``APPROVAL_POLICY_VIOLATION``; A-24, A-30, ADR-092 §2.2)."""

    key: AouKey
    requirement_id: UUID = Field(description="Entity id of the REQUIREMENT_REVISION it supports (RequirementOut.id)")
    statement: str = Field(min_length=1, max_length=4000)


class AssumptionOfUseOut(BaseModel):
    id: UUID = Field(description="Entity id (kind ASSUMPTION_OF_USE)")
    revision_id: UUID
    key: str
    requirement_id: UUID
    statement: str
    created_by: UUID
    created_at: datetime
    flagged_for_review: bool = Field(description="True for an assumption of use copied into a child draft whose ASIL "
                                     "level is no longer SEooC: kept as a record, flagged for review, never changed "
                                     "there, only deleted (OWNER-ANSWERS-R1 A-32; ADR-092 §2.5)")


class AssumptionOfUsePage(BaseModel):
    items: list[AssumptionOfUseOut]
    next_cursor: str | None


# ------------------------------------------------------------------ versioned standards (WT-2)
# File format: contracts/schemas/domain/standard_package.schema.json. Content is authored from the licensed text with
# clause and edition recorded; nothing here is a standard value (CLAUDE.md).
Recommendation = Literal["++", "+", "o"]
Verification = Literal["CHECKED_AGAINST_TEXT", "OWNER_STATED"]


class StandardSummaryOut(BaseModel):
    package_id: Literal["iso26262", "aspice"]
    version: str
    title: str
    edition: str
    content_hash: Fingerprint


class StandardPage(BaseModel):
    items: list[StandardSummaryOut]
    next_cursor: str | None


class StandardClauseOut(BaseModel):
    clause_id: str
    title: str
    work_products: list[str]


class StandardWorkProductOut(BaseModel):
    work_product_id: str
    name: str
    clause_refs: list[str]
    process_group: ProcessGroup | None


class TailoringRowOut(BaseModel):
    clause_id: str
    method: str
    by_level: dict[AsilLevel, Recommendation]
    source_ref: str = Field(description="Clause / table of the licensed text the row is taken from")
    verification: Verification


class FmedaTargetOut(BaseModel):
    asil: Literal["ASIL_B", "ASIL_C", "ASIL_D"]
    spfm_min_pct: float | None = Field(ge=0, le=100)
    lfm_min_pct: float | None = Field(ge=0, le=100)
    pmhf_max_fit: float | None = Field(gt=0)
    source_ref: str
    verification: Verification


class StandardOut(StandardSummaryOut):
    clauses: list[StandardClauseOut]
    work_products: list[StandardWorkProductOut]
    tailoring: list[TailoringRowOut]
    fmeda_targets: list[FmedaTargetOut]
