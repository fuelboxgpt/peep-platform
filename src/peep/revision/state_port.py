"""WP2 port: the state of a design revision, for the edit checks of the other modules (PR-S1-104).

WP2 owns ``wp2.design_revision``. WP3 and WP4A call these functions inside their own transaction under
``as_module(c, "peep_wp2")``; they hold no grant on the table themselves (migration 0007).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import UUID

from peep.shared.errors import PortError

# Versions raised by claim_edit in the current request, revision -> version (read by the API for the ETag header).
_CLAIMED: ContextVar[dict[UUID, int] | None] = ContextVar("peep_claimed_versions", default=None)


def revision_state(c, revision: UUID) -> str | None:
    """The revision's lifecycle state, or None when it does not exist (or is not visible to the tenant)."""
    row = c.execute("SELECT state FROM wp2.design_revision WHERE id = %s", (revision,)).fetchone()
    return row[0] if row else None


def revision_version(c, revision: UUID) -> int:
    """The revision's edit-check version (N-115), read without a lock (S3-SEL: the selection's design snapshot)."""
    row = c.execute("SELECT version FROM wp2.design_revision WHERE id = %s", (revision,)).fetchone()
    if row is None:
        raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
    return row[0]


def require_draft(c, revision: UUID) -> str:
    """REVISION_NOT_FOUND, REVISION_FROZEN (FROZEN or SUPERSEDED) or REVISION_NOT_EDITABLE unless the revision is a DRAFT."""
    state = revision_state(c, revision)
    if state is None:
        raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
    if state in ("FROZEN", "SUPERSEDED"):
        raise PortError("REVISION_FROZEN", f"revision {revision} is {state}")
    if state != "DRAFT":
        raise PortError("REVISION_NOT_EDITABLE", f"revision {revision} is {state}")
    return state


def require_author(c, revision: UUID, user: UUID, what: str) -> None:
    """A-30, A-38: in Mode B every content write of a revision — create, edit, tag, link, delete, in any module — needs
    the AUTHOR role. APPROVAL_POLICY_VIOLATION (``details.required_roles`` ``["AUTHOR"]``) when the revision applies the
    Mode B rules (``platform.revision_mode_b``) and the user's membership lacks AUTHOR; nothing in Mode A. Call inside
    the writing transaction, as ``peep_wp2``, next to ``require_draft``."""
    row = c.execute("SELECT platform.revision_mode_b(r.tenant_id, r.id) AND NOT platform.has_role(r.tenant_id, %s, 'AUTHOR') "
                    "FROM wp2.design_revision r WHERE r.id = %s", (user, revision)).fetchone()
    if row is not None and row[0]:
        raise PortError("APPROVAL_POLICY_VIOLATION", f"{what} in Mode B needs the AUTHOR role (OWNER-ANSWERS-R1 A-30, A-38)",
                        details={"required_roles": ["AUTHOR"]})


def lock_for_run(c, revision: UUID, *, check: bool = True) -> tuple[str, int]:
    """(state, version) of a revision a calculation run may use, locked FOR SHARE so no edit or transition commits while
    the run reads its inputs. With ``check`` the state must allow a new run (``runnable``)."""
    row = c.execute("SELECT state, version FROM wp2.design_revision WHERE id = %s FOR SHARE", (revision,)).fetchone()
    if row is None:
        raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
    if check:
        runnable(revision, row[0])
    return row[0], row[1]


def runnable(revision: UUID, state: str) -> None:
    """New runs are allowed in DRAFT and IN_REVIEW only (DR-058 Q-17; S2-RUN-b)."""
    if state in ("FROZEN", "SUPERSEDED"):
        raise PortError("REVISION_FROZEN", f"revision {revision} is {state}; runs happen in DRAFT or IN_REVIEW "
                        "(replay of a frozen revision comes with S2-REL)")
    if state not in ("DRAFT", "IN_REVIEW"):
        raise PortError("REVISION_NOT_EDITABLE", f"revision {revision} is {state}")


def claim_edit(c, revision: UUID, expected: int | None, *, raise_version: bool = True) -> int:
    """N-115 edit check: raise the revision's version once per transaction and return it.

    ``raise_version=False`` only compares (and locks the row): used by a freeze request, which raises the version only
    when the freeze passes (owner answer, tasks/UI-01/DECISIONS.md, 2026-12-08: a refused freeze changes nothing).

    ``expected`` is the version the caller last read (``If-Match``); None skips the check. A stale value is
    REVISION_CONFLICT (N.2, 409). The row is locked, so two writers on one revision are serialised and the second one
    sees the first one's version. Several edits inside one transaction raise the version once (``version_tx``), and the
    check compares against the version the transaction started from. Call it inside the writing transaction, as
    ``peep_wp2``, after the state check.
    """
    row = c.execute("SELECT version, version_tx IS NOT DISTINCT FROM pg_current_xact_id() FROM wp2.design_revision "
                    "WHERE id = %s FOR UPDATE", (revision,)).fetchone()
    if row is None:
        raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
    version, mine = row
    base = version - 1 if mine else version
    if expected is not None and expected != base:
        raise PortError("REVISION_CONFLICT", f"revision {revision} is at version {base}, the request expected {expected}",
                        details={"current_version": base, "expected_version": expected})
    if not raise_version:
        return base
    if not mine:
        version = c.execute("UPDATE wp2.design_revision SET version = version + 1, version_tx = pg_current_xact_id() "
                            "WHERE id = %s RETURNING version", (revision,)).fetchone()[0]
    claimed = _CLAIMED.get()
    if claimed is not None:
        claimed[revision] = version
    return version


@contextmanager
def capture_versions() -> Iterator[dict[UUID, int]]:
    """Collect the versions raised by claim_edit inside the block (same thread and context)."""
    token = _CLAIMED.set({})
    try:
        yield _CLAIMED.get()
    finally:
        _CLAIMED.reset(token)
