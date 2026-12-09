"""WP5: component data read through into a run's bindings (task S3-COMP; B.8, E.4, I-10; DR-066 item 7).

B.8: "Component data are read through, never copied into parameter instances. A ``pos.switch.v_block_rated`` instance
is a CONSTRAINT-behaviour, NOT_SETTABLE read-through value with provenance DATASHEET." A parameter definition declares
what it reads (``read_through``, NEW in the PARAMETER package format, PROPOSED):

* ``{"fact": key, "designator": MIN|TYP|MAX|NOM (optional), "conditions": {typed} (optional),
  "parallel": "PER_DEVICE" | "SUM" | "DIVIDE"}`` — a spec fact of the assigned component revision; with ``SUM`` the
  value is multiplied by the multiplicity (capacitance, current rating of parallel devices), with ``DIVIDE`` divided by
  it (ESR, on-state resistance), equal sharing per OD-08 (a); ``PER_DEVICE`` (default) leaves it as it is. Exactly one
  fact must match the declared designator and conditions; none or several (for example ESR at two frequencies when the
  definition names no frequency) bind MISSING_COMPONENT_DATA with a finding that lists the candidates (PR-S3COMP-002);
* ``{"assignment": "multiplicity"}`` — the number of parallel devices, so a method can share currents equally.

For every component assignment (WP4A's port) and every read-through definition of a package pinned in lockfile
section A that applies to the position's object type, the binding ``definition@position`` is set in the DESIGN_WIDE
layer with source ``{"provenance": "DATASHEET", component revision reference, content hash, fact, …}`` — so the input
snapshot hash covers the pinned data and a changed assignment makes a run stale. An assignment whose revision has no
such fact binds the status MISSING_COMPONENT_DATA (C.12 MOD-07 errors); a position without an assignment binds nothing,
so the value is UNKNOWN, never defaulted (B.164: "TC-03 ... returns UNKNOWN because no component is assigned yet").
An entered value at the same binding is replaced, with a finding. Revisions without assignments get no binding.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from peep.components import ports as comp_port
from peep.components.service import conditions_of
from peep.db.session import as_module
from peep.design_model import revision_port as wp4a_port
from peep.parameters import revision_port as wp3_port
from peep.parameters.units import UnitError, convert
from peep.revision import lockfile as wp2_lockfile

MISSING = "MISSING_COMPONENT_DATA"


def _value(rt: dict[str, Any], info, multiplicity: int, unit: str) -> tuple[float | None, str | None]:
    """(value in the definition's unit, reason when missing)."""
    if rt.get("assignment") == "multiplicity":
        return float(multiplicity), None
    found = comp_port.fact_candidates(info, rt["fact"], rt.get("designator"), conditions_of(rt.get("conditions")))
    if not found:
        return None, f"{info.reference} has no fact {rt['fact']}" + (f" {rt['designator']}" if rt.get("designator") else "")
    if len(found) > 1:                       # never chosen silently (PR-S3COMP-002): the definition must say which
        return None, (f"{info.reference} has {len(found)} facts that match {rt['fact']}"
                      + (f" {rt['designator']}" if rt.get("designator") else "") + " and the definition does not say "
                      "which one to read: " + "; ".join(sorted(comp_port.show_fact(f) for f in found)))
    try:
        v = convert(found[0].value, found[0].unit, unit)
    except UnitError:
        return None, f"{info.reference} fact {rt['fact']} in {found[0].unit!r} does not convert to {unit!r}"
    mode = rt.get("parallel", "PER_DEVICE")
    return (v * multiplicity if mode == "SUM" else v / multiplicity if mode == "DIVIDE" else v), None


def bind_component_data(c, revision: UUID, raw: dict[str, Any], sources: dict[str, Any], findings: list[str]) -> None:
    """Add the read-through bindings of ``revision`` to a run's ``raw`` / ``sources`` (see the module text).
    Call as ``peep_wp5``."""
    with as_module(c, "peep_wp4a"):
        rows = wp4a_port.assignments(c, revision)
    if not rows:
        return
    with as_module(c, "peep_wp2"):
        pinned = wp2_lockfile.pinned_package_ids(c, revision)
        pins = {p: h for p, _, _, h in wp2_lockfile.component_pins(c, revision)}
    for a in rows:
        with as_module(c, "peep_wp3"):
            defs = wp3_port.read_through_definitions(c, a.object_type, pinned)
        if not defs:
            continue
        with as_module(c, "peep_wp6"):
            info = comp_port.revision(c, a.component_revision_id)
        for d in defs:
            rt = d["read_through"] or {}
            bkey = f"{d['key']}@{a.path}"
            value, why = _value(rt, info, a.multiplicity, d["unit"])
            entered = (["DESIGN_WIDE"] if bkey in raw else []) + sorted(
                k for k, layer in raw["__contexts__"].items() if bkey in layer)
            if entered:
                findings.append(f"{bkey}: the read-through value of {info.reference} replaces the entered value in "
                                f"{', '.join(entered)}")
                for layer in raw["__contexts__"].values():
                    layer.pop(bkey, None)
            src: dict[str, Any] = {"provenance": "DATASHEET", "component_revision": info.reference,
                                   "content_hash": pins.get(a.path), "multiplicity": a.multiplicity}
            src |= ({"assignment": "multiplicity"} if rt.get("assignment") else
                    {"fact": rt.get("fact"), "designator": rt.get("designator"), "parallel": rt.get("parallel", "PER_DEVICE")})
            if info.fixture:
                src["fixture"] = True
            if value is None:
                raw[bkey] = {"status": MISSING}
                findings.append(f"{MISSING}: {bkey}: {why}")
            else:
                raw[bkey] = {"qty": {"value": value, "unit": d["unit"]}}
            sources[bkey] = src
