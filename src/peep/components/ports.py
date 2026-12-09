"""MOD-07's port (I-10: component revision pins, curve read-through) for the other modules (task S3-COMP, DR-066).

Callers switch to ``peep_wp6`` with ``peep.db.session.as_module`` inside their own transaction; these functions are the
only code that reads ``comp.*`` on their behalf (CLAUDE.md module ownership).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from peep.components import curves as C
from peep.components.service import RevisionInfo, content_hash, load_revision
from peep.shared.errors import PortError


@dataclass(frozen=True)
class Pinnable:
    """What an assignment and lockfile section D need of a component revision."""
    id: UUID
    reference: str
    state: str
    approval: str
    content_hash: str | None
    fixture: bool
    component_type: str
    component_class: str


def pinnable(c, revision: UUID) -> Pinnable:
    i = load_revision(c, revision)
    return Pinnable(i.id, i.reference, i.state, i.approval, i.content_hash, i.fixture, i.component_type, i.component_class)


def recomputed_hash(c, revision: UUID) -> str | None:
    """The content hash recomputed from the stored rows (None when the revision is not visible); for the lockfile
    verification of section D (tamper → quarantine, as S2-ST)."""
    try:
        return content_hash(load_revision(c, revision))
    except PortError:
        return None


def revision(c, revision_id: UUID) -> RevisionInfo:
    return load_revision(c, revision_id)


def fact_value(info: RevisionInfo, key: str, designator: str | None = None,
               conditions: dict[str, Any] | None = None) -> tuple[float, str] | None:
    """(value, canonical unit) of the fact ``key`` of a component revision, or None when it has none.

    ``designator``: required designator, or None for the first of NOM, TYP, MAX, MIN present. ``conditions``: typed
    conditions the fact must carry with equal values (canonical units); a fact with other conditions is not used. When
    several facts match, the one with the fewest conditions is used, then the smallest condition hash (deterministic)."""
    want = conditions or {}
    order = (designator,) if designator else ("NOM", "TYP", "MAX", "MIN")
    for d in order:
        found = [f for f in info.facts if f.key == key and f.designator == d
                 and all(f.conditions.get(n) == q for n, q in want.items())]
        if found:
            f = min(found, key=lambda x: (len(x.conditions), sorted(x.conditions.items()).__repr__()))
            return f.value, f.unit
    return None


def curve(c, revision_id: UUID, key: str, conditions: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """The stored curve document ``key`` of a component revision whose conditions include ``conditions`` (S3-LOSS reads
    E_on/E_off/V_CE curves through this and evaluates them with ``curve_value``)."""
    info = load_revision(c, revision_id)
    want = conditions or {}
    for x in info.curves:
        if x.key == key and all(x.document.get("conditions", {}).get(n) == q for n, q in want.items()):
            return x.document
    return None


def curve_value(document: dict[str, Any], point: dict[str, float]) -> C.CurveValue:
    """D.8 evaluation (interpolation; extrapolation FORBIDDEN unless declared): see ``peep.components.curves``."""
    return C.evaluate(document, point)
