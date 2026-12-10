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


def fact_candidates(info: RevisionInfo, key: str, designator: str | None = None,
                    conditions: dict[str, Any] | None = None) -> list:
    """Every fact ``key`` of a component revision that matches ``designator`` (None: any) and carries ``conditions``
    (typed, canonical units; a fact may carry further conditions). The caller uses a fact only when exactly one matches:
    never a choice by designator order or text order (PR-S3COMP-002, DR-066 item 8)."""
    want = conditions or {}
    return [f for f in info.facts if f.key == key and (designator is None or f.designator == designator)
            and all(f.conditions.get(n) == q for n, q in want.items())]


def show_fact(f) -> str:
    cond = ", ".join(f"{n} = {q['value']:g} {q['unit']}" for n, q in sorted(f.conditions.items()))
    return f"{f.key} {f.designator} = {f.value:g} {f.unit}" + (f" at {cond}" if cond else "")


def curve_candidates(c, revision_id: UUID, key: str, conditions: dict[str, Any] | None = None,
                     designator: str | None = None) -> list[dict[str, Any]]:
    """Every stored curve document ``key`` of a component revision whose conditions include ``conditions`` and, when
    ``designator`` is given, whose designator is ``designator`` (a document without one is TYP, as entered)."""
    info = load_revision(c, revision_id)
    want = conditions or {}
    return [x.document for x in info.curves
            if x.key == key and (designator is None or x.document.get("designator", "TYP") == designator)
            and all(x.document.get("conditions", {}).get(n) == q for n, q in want.items())]


def curve(c, revision_id: UUID, key: str, conditions: dict[str, Any] | None = None,
          designator: str | None = None) -> dict[str, Any] | None:
    """The one curve ``key`` whose conditions include ``conditions`` (and of ``designator``, when given), for a caller
    that evaluates it with ``curve_value``. The rule is the one for facts (DR-066 item 8, PR-S3COMP-018): exactly one
    match is returned; no match returns None; several matches raise PortError MISSING_COMPONENT_DATA whose details list
    the candidates (key, designator, conditions), so the caller writes the finding. A choice among candidates is never
    made by order. The positional signature of S3-COMP round 1 is kept (``designator`` is a new trailing keyword)."""
    found = curve_candidates(c, revision_id, key, conditions, designator)
    if len(found) > 1:
        cands = sorted(({"key": key, "designator": d.get("designator", "TYP"), "conditions": d.get("conditions", {})}
                        for d in found), key=lambda x: (x["designator"], repr(sorted(x["conditions"].items()))))
        raise PortError("MISSING_COMPONENT_DATA",
                        f"{len(found)} curves {key}" + (f" {designator}" if designator else "")
                        + " match and the caller does not say which one to read",
                        details={"key": key, "designator": designator, "candidates": cands})
    return found[0] if found else None


def curve_value(document: dict[str, Any], point: dict[str, float]) -> C.CurveValue:
    """D.8 evaluation (interpolation; extrapolation FORBIDDEN unless declared): see ``peep.components.curves``."""
    return C.evaluate(document, point)
