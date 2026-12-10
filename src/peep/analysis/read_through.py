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

from peep.analysis.methods.curve_input import curve_digest, is_curve_input
from peep.analysis.planner import binding, method_bind, resolve_bind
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


def bind_component_curves(c, revision: UUID, resolutions, curves: dict[str, Any], sources: dict[str, Any],
                          findings: list[str]) -> None:
    """Component curves read by the resolved methods (D.3.1 ``source: component_curve``; S3-LOSS, DR-068).

    For every curve input of every resolved method: the position it binds, the component revision assigned there
    (WP4A's port) and exactly one curve of that revision with the input's key and designator (MOD-07's port). The
    curve document (canonical units; no row ids) goes into ``curves[binding]``, its source — provenance DATASHEET, the
    component revision reference, the section D content hash of the position, the curve key, the curve digest — into
    ``sources[binding]``, so the run's input snapshot, its plan document and its evidence record exactly which curve was
    used, and replay re-checks it through section D (tamper → INTEGRITY_FAILURE and quarantine, S3-COMP). None or
    several matching curves bind MISSING_COMPONENT_DATA with a finding listing them; a position without an assignment
    binds nothing (UNKNOWN, never defaulted). Call as ``peep_wp5``."""
    wanted: dict[str, tuple[str, str, str]] = {}            # binding -> (element path, curve key, designator)
    for _, stage, _, man in resolutions:
        for io in man.get("inputs", []):
            if is_curve_input(io):
                wanted.setdefault(binding(stage, io), (resolve_bind(stage, method_bind(io.get("bind", "self"))),
                                                       io["curve"], io.get("designator", "TYP")))
    if not wanted:
        return
    with as_module(c, "peep_wp4a"):
        at = {a.path: a for a in wp4a_port.assignments(c, revision)}
    with as_module(c, "peep_wp2"):
        pins = {p: h for p, _, _, h in wp2_lockfile.component_pins(c, revision)}
    infos: dict[UUID, Any] = {}
    for key in sorted(wanted):
        path, curve, designator = wanted[key]
        a = at.get(path)
        if a is None:
            continue                                        # no component at the position: UNKNOWN
        if a.component_revision_id not in infos:
            with as_module(c, "peep_wp6"):
                infos[a.component_revision_id] = comp_port.revision(c, a.component_revision_id)
        info = infos[a.component_revision_id]
        found = [x for x in info.curves if x.key == curve and x.document.get("designator", "TYP") == designator]
        src: dict[str, Any] = {"provenance": "DATASHEET", "component_revision": info.reference,
                               "content_hash": pins.get(path), "multiplicity": a.multiplicity, "curve": curve,
                               "designator": designator}
        if info.fixture:
            src["fixture"] = True
        if len(found) != 1:
            curves[key] = {"status": MISSING}
            others = sorted(f"{x.key} {x.document.get('designator', 'TYP')}" for x in info.curves if x.key == curve)
            findings.append(f"{MISSING}: {key}: {info.reference} has "
                            + (f"{len(found)} curves {curve} {designator} and the method does not say which one to read"
                               if found else f"no curve {curve} {designator}"
                               + (f" (it has: {', '.join(others)})" if others else "")))
        else:
            doc = found[0].document
            stored = {k: v for k, v in doc.items() if k != "source"} | {
                "source": {k: v for k, v in (doc.get("source") or {}).items() if k != "datasheet"}}
            curves[key] = {"document": stored}
            src["curve_sha256"] = curve_digest(curve, doc)
        sources[key] = src
