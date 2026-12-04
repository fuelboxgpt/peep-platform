"""MOD-14 revision and lockfile ports (S1 §7.2 I-1). Protocols only (CL-07)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Protocol

from peep.shared.actors import Actor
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


@dataclass(frozen=True)
class VerificationReport:
    revision: DesignRevisionId
    lockfile_hash_ok: bool
    package_hashes_ok: bool
    structure_hashes_ok: bool
    mismatches: tuple[str, ...] = ()


class RevisionService(Protocol):
    def create_draft(self, variant: VariantId, actor: Actor,
                     parent: DesignRevisionId | None = None) -> DesignRevisionId:
        """New DRAFT; with a parent (FROZEN or SUPERSEDED) runs the S1 §6.3 copy.

        Errors: REVISION_CONFLICT, COPY_VERIFICATION_FAILED, FORBIDDEN
        """
        ...

    def submit(self, revision: DesignRevisionId, actor: Actor) -> RevisionState:
        """DRAFT → IN_REVIEW. Errors: ILLEGAL_TRANSITION"""
        ...

    def return_to_draft(self, revision: DesignRevisionId, comments: str, actor: Actor) -> RevisionState:
        """IN_REVIEW → DRAFT. Errors: ILLEGAL_TRANSITION"""
        ...

    def reject(self, revision: DesignRevisionId, reason: str, actor: Actor) -> RevisionState:
        """IN_REVIEW → REJECTED (terminal). Errors: ILLEGAL_TRANSITION"""
        ...

    def request_freeze(self, revision: DesignRevisionId, freeze_class: FreezeClass, actor: Actor,
                       idempotency_key: str) -> FreezeEvaluation:
        """Evaluate P1…P5 (WORKING) or P1…P9 (RELEASE); the evaluation is stored either way.

        Errors: FREEZE_POLICY_UNMET, STRUCTURE_HASH_MISMATCH, ILLEGAL_TRANSITION,
        APPROVAL_POLICY_VIOLATION, IDEMPOTENCY_KEY_REUSED
        """
        ...

    def get_lockfile(self, revision: DesignRevisionId) -> dict[str, Any]:
        """Lockfile as ``contracts/schemas/domain/lockfile.schema.json``. Errors: PATH_NOT_FOUND"""
        ...

    def verify_lockfile(self, revision: DesignRevisionId) -> VerificationReport:
        """Recompute all hashes; re-instantiate for instantiated_structure_hash (Rev 1.1 §7.2).

        Errors: LOCKFILE_INTEGRITY_FAILURE, STRUCTURE_HASH_MISMATCH
        """
        ...

    def record_milestone(self, revision: DesignRevisionId, lock_stage: str, actor: Actor) -> None:
        """S2. Errors: LOCK_STAGE_PASSED, REVISION_NOT_EDITABLE"""
        ...
