"""WP2 port: the state of a design revision, for the edit checks of the other modules (PR-S1-104).

WP2 owns ``wp2.design_revision``. WP3 and WP4A call these functions inside their own transaction under
``as_module(c, "peep_wp2")``; they hold no grant on the table themselves (migration 0007).
"""

from __future__ import annotations

from uuid import UUID

from peep.shared.errors import PortError


def revision_state(c, revision: UUID) -> str | None:
    """The revision's lifecycle state, or None when it does not exist (or is not visible to the tenant)."""
    row = c.execute("SELECT state FROM wp2.design_revision WHERE id = %s", (revision,)).fetchone()
    return row[0] if row else None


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
