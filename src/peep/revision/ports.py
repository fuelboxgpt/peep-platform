"""MOD-14 revision and lockfile ports (S1 §7.2 I-1). Protocols only (CL-07).

Every operation takes a ``CallContext`` (``peep.shared.context``) and documents its default
``Timeout:``. One call is one transaction; nothing is written on error (S1 §7.1).
"""

from __future__ import annotations

from dataclasses import dataclass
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
        """Evaluate P1…P5 (WORKING) or P1…P9 (RELEASE); the evaluation is stored either way.

        Timeout: 120 s (re-instantiation for hash checks).
        Errors: FREEZE_POLICY_UNMET, STRUCTURE_HASH_MISMATCH, ILLEGAL_TRANSITION,
        APPROVAL_POLICY_VIOLATION, IDEMPOTENCY_KEY_REUSED, DEADLINE_EXCEEDED, OPERATION_CANCELLED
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

    def record_milestone(self, ctx: CallContext, revision: DesignRevisionId, lock_stage: str) -> None:
        """S2. Timeout: 10 s.
        Errors: LOCK_STAGE_PASSED, REVISION_NOT_EDITABLE, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...
