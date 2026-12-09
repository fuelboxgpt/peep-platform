"""MOD-14 revision and lockfile ports (S1 §7.2 I-1). Protocols only (CL-07).

Every operation takes a ``CallContext`` (``peep.shared.context``) and documents its default
``Timeout:``. One call is one transaction; nothing is written on error (S1 §7.1).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Protocol
from uuid import UUID

from peep.shared.context import CallContext
from peep.shared.ids import DesignRevisionId, VariantId


class RevisionState(str, Enum):
    """OD-03 lifecycle (DR-017, APPROVED)."""

    DRAFT = "DRAFT"
    IN_REVIEW = "IN_REVIEW"
    FROZEN = "FROZEN"
    REJECTED = "REJECTED"
    SUPERSEDED = "SUPERSEDED"


class FreezeClass(str, Enum):
    WORKING = "WORKING"      # author alone may freeze (GC-06)
    RELEASE = "RELEASE"      # approver must not be the author (GC-06)


@dataclass(frozen=True)
class PinnedPackage:
    package_id: str
    version: str
    label: str
    fixture: bool             # the package's own label says it holds FIXTURE test data (PKG-01)


@dataclass(frozen=True)
class RevisionInfo:
    """Read model of one design revision (NEW N-111 / N-112, task UI-01a)."""

    revision_id: DesignRevisionId
    variant_id: VariantId
    parent_revision_id: DesignRevisionId | None
    state: RevisionState
    freeze_class: FreezeClass | None
    version: int              # N-115 edit-check version; the API sends it as ETag "rev-<version>"
    created_at: Any
    created_by: Any
    frozen_at: Any
    rejected_at: Any
    content_hash: str | None
    lockfile_hash: str | None
    packages: tuple[PinnedPackage, ...]   # lockfile section A pins
    fixture: bool             # N-116: true when any pinned package is FIXTURE-labelled


@dataclass(frozen=True)
class PreconditionResult:
    precondition: str        # P1…P9 (S1 §4.9)
    passed: bool
    findings: tuple[str, ...] = ()


@dataclass(frozen=True)
class FreezeEvaluation:
    revision: DesignRevisionId
    freeze_class: FreezeClass
    passed: bool
    preconditions: tuple[PreconditionResult, ...]
    content_hash: str | None
    lockfile_hash: str | None
    assessment: str | None = None            # S1 §4.9 value, from the latest current run (S2-RUN-b)
    assessment_basis: str | None = None
    run_id: UUID | None = None               # the revision's latest calculation run at the freeze
    run_current: bool | None = None


@dataclass(frozen=True)
class VerificationReport:
    revision: DesignRevisionId
    lockfile_hash_ok: bool
    package_hashes_ok: bool
    structure_hashes_ok: bool
    mismatches: tuple[str, ...] = ()
    content_hash_ok: bool = True        # NEW (PR-S1-007, N-94): a frozen revision's stored content still hashes to content_hash
    method_hashes_ok: bool = True       # NEW (S2-REL, PR-S2REL-001): section C method hashes and resolutions (AIB §7.2 item 3)
    component_hashes_ok: bool = True    # NEW (S3-COMP, DR-066): section D content hashes recomputed from the library


@dataclass(frozen=True)
class ReplayReport:
    """One replay of a frozen revision (S1 I-9 ``replay(rev) → ReplayReport``; AIB §7.2 items 3–4; S2-REL, DR-062).

    ``outcome``: REPRODUCED (every run gave its stored output hash), REPRODUCED_WITHIN_TOLERANCE, NOT_REPRODUCED,
    PARTLY_REPLAYED (the compared runs reproduced, but a run could not be compared), NOTHING_TO_REPLAY (no calculation
    run) or INTEGRITY_FAILURE (verification failed; the revision is quarantined for
    replay and no run was re-run). ``runtime``: the pinned section E (or none), the running software and every
    difference (DR-062 item 2). ``runs``: one entry per stored run with its result and differences."""
    id: UUID
    revision: DesignRevisionId
    outcome: str
    lockfile_hash: str | None
    integrity: dict[str, Any]
    runtime: dict[str, Any]
    runs: tuple[dict[str, Any], ...]
    created_at: datetime


class RevisionService(Protocol):
    def create_draft(self, ctx: CallContext, variant: VariantId,
                     parent: DesignRevisionId | None = None) -> DesignRevisionId:
        """New DRAFT; with a parent (FROZEN or SUPERSEDED) runs the S1 §6.3 copy.

        Timeout: 60 s (copy of a parent).
        Errors: REVISION_CONFLICT, COPY_VERIFICATION_FAILED, FORBIDDEN, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def submit(self, ctx: CallContext, revision: DesignRevisionId) -> RevisionState:
        """DRAFT → IN_REVIEW. Timeout: 10 s.
        Errors: ILLEGAL_TRANSITION, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def return_to_draft(self, ctx: CallContext, revision: DesignRevisionId, comments: str) -> RevisionState:
        """IN_REVIEW → DRAFT. Timeout: 10 s.
        Errors: ILLEGAL_TRANSITION, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def reject(self, ctx: CallContext, revision: DesignRevisionId, reason: str) -> RevisionState:
        """IN_REVIEW → REJECTED (terminal). Timeout: 10 s.
        Errors: ILLEGAL_TRANSITION, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def request_freeze(self, ctx: CallContext, revision: DesignRevisionId, freeze_class: FreezeClass,
                       idempotency_key: str) -> FreezeEvaluation:
        """Evaluate P1…P7 (WORKING: P1–P5 blocking, P6–P7 reported) or P1…P9 (RELEASE, all blocking; S2-REL); the
        evaluation is stored either way.

        Timeout: 120 s (re-instantiation for hash checks).
        Errors: FREEZE_POLICY_UNMET, STRUCTURE_HASH_MISMATCH, ILLEGAL_TRANSITION,
        APPROVAL_POLICY_VIOLATION, IDEMPOTENCY_KEY_REUSED, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def release_check(self, ctx: CallContext, revision: DesignRevisionId) -> tuple[bool, list[PreconditionResult]]:
        """S2-REL: P1–P9 of an IN_REVIEW revision as a RELEASE freeze would evaluate them; nothing is stored.
        Timeout: 120 s.
        Errors: ILLEGAL_TRANSITION, REVISION_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def get_lockfile(self, ctx: CallContext, revision: DesignRevisionId) -> dict[str, Any]:
        """Lockfile as ``contracts/schemas/domain/lockfile.schema.json``. Timeout: 5 s.
        Errors: PATH_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def verify_lockfile(self, ctx: CallContext, revision: DesignRevisionId) -> VerificationReport:
        """Recompute all hashes; re-instantiate for instantiated_structure_hash (Rev 1.1 §7.2).

        Timeout: 120 s.
        Errors: LOCKFILE_INTEGRITY_FAILURE, STRUCTURE_HASH_MISMATCH, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def replay(self, ctx: CallContext, revision: DesignRevisionId) -> ReplayReport:
        """S2-REL: verify the frozen revision's integrity, then re-run every calculation run with the pinned methods and
        compare the outputs; the report is stored. An integrity failure quarantines the revision for replay, writes a
        security audit event, stores the report and then raises. Timeout: 300 s.
        Errors: LOCKFILE_INTEGRITY_FAILURE (also for a quarantined revision), STRUCTURE_HASH_MISMATCH,
        ILLEGAL_TRANSITION (the revision is not frozen), REVISION_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def get_replay(self, ctx: CallContext, report: UUID) -> ReplayReport:
        """A stored replay report. Timeout: 5 s.
        Errors: RESOURCE_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def list_replays(self, ctx: CallContext, revision: DesignRevisionId) -> list[ReplayReport]:
        """The revision's replay reports, newest first. Timeout: 5 s.
        Errors: REVISION_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def record_milestone(self, ctx: CallContext, revision: DesignRevisionId, lock_stage: str) -> None:
        """Record that the design passed a lock-stage milestone (S1 §7.2 I-1; AIB §8.2; N-14). DRAFT only. From then
        on WP3 refuses a write to a value whose lock stage is at or before it (LOCK_STAGE_PASSED). Timeout: 10 s.
        Errors: LOCK_STAGE_PASSED (this or a later milestone is already recorded), REVISION_NOT_EDITABLE,
        REVISION_FROZEN, REVISION_NOT_FOUND, REVISION_CONFLICT, REQ_SCHEMA_INVALID, STATUS_NOT_PERMITTED,
        DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...
