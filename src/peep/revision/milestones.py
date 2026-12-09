"""WP2 port: lock-stage milestones of a design revision (S1 Rev 0.2 §7.2 I-1 ``record_milestone``; T2-19 / N-14).

AIB Rev 1.1 §8.2: "Lock stages are design-process milestones recorded on the design by WP2: configuration locked,
requirements baselined, architecture selected, design frozen. They are not lifecycle states. Once a milestone is
passed, values whose lock stage is at or before it can change only through a change request that creates a new draft
revision."

WP2 owns ``wp2.revision_milestone`` (migration 0014). WP3 calls ``passed`` inside its own transaction under
``as_module(c, "peep_wp2")`` before it writes a parameter value. Built to the narrowest reading (S2-ST, PROPOSED,
S2ST-N-01): a milestone is a RECORD row of one revision; it is not copied to a child draft, so a new draft from a
frozen parent is where a locked value changes until change requests exist (S3, N-12 b).

What the lock reaches (PR-S2ST-015, PROPOSED, S2ST-N-10): the value itself and a new value of the same definition and
element in another context (WP3 ``_write``); the requirement and the allocation that stand in for a locked entered
value in a run (WP5 ``allocations.locked_input``, called for allocation create and delete and, through WP5's port, for
a requirement's value change and delete).
"""

from __future__ import annotations

from uuid import UUID

#: AIB §8.2 order: configuration locked, requirements baselined, architecture selected, design frozen
ORDER = ("PRODUCT_CONFIGURATION", "REQUIREMENTS_BASELINE", "ARCHITECTURE_SELECTION", "DESIGN_FREEZE")


def passed(c, revision: UUID) -> str | None:
    """The latest milestone recorded on the revision in AIB §8.2 order, or None. Call as ``peep_wp2``."""
    rows = [r[0] for r in c.execute("SELECT lock_stage FROM wp2.revision_milestone WHERE design_revision_id = %s",
                                    (revision,)).fetchall()]
    return max(rows, key=ORDER.index) if rows else None


def locked(lock_stage: str, passed_stage: str | None) -> bool:
    """True when a value with ``lock_stage`` is locked: its lock stage is at or before the passed milestone. ``NONE``
    is never locked."""
    if passed_stage is None or lock_stage not in ORDER:
        return False
    return ORDER.index(lock_stage) <= ORDER.index(passed_stage)
