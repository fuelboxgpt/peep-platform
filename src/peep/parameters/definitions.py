"""WP3 parameter definitions from PARAMETER packages (task CL-11d, R-01).

Validation of the package's meaning (the schema is checked first by the loader) and projection into
``wp3.parameter_definition_version`` and ``wp3.operating_variable``. The projection runs as ``peep_wp3`` inside the
publishing transaction; the scope trigger seals it to that transaction.
"""

from __future__ import annotations

import json
import math
import re
import uuid
from typing import Any

from peep.parameters.units import UnitError, parse_unit

_NUMERIC = {"SCALAR", "INTERVAL"}
#: Value forms settable in S1. STRUCTURED and ARTIFACT need the artefact store (E.7) and are refused at publication (N-86).
S1_FORMS = frozenset({"SCALAR", "INTERVAL", "BOOLEAN", "ENUM"})
#: E.8 attribute relationship matrix (AIB §8.3): behaviour -> permitted configurability.
CONFIGURABILITY = {
    "INPUT": {"FIXED", "SELECTABLE", "ENTERED"},
    "DERIVED": {"NOT_SETTABLE"},
    "DESIGN_VARIABLE": {"ENTERED", "SELECTABLE"},
    "CONSTRAINT": {"FIXED", "ENTERED", "NOT_SETTABLE"},
    "MEASURED": {"NOT_SETTABLE"},
}
#: E.8 behaviour -> permitted epistemic status (DERIVED: ASSUMED only as a recorded override).
STATUSES = {
    "INPUT": {"UNKNOWN", "ASSUMED", "SPECIFIED", "VERIFIED"},
    "DERIVED": {"UNKNOWN", "CALCULATED", "SIMULATED", "VERIFIED", "ASSUMED"},
    "DESIGN_VARIABLE": {"UNKNOWN", "ASSUMED", "SPECIFIED"},
    "CONSTRAINT": {"ASSUMED", "SPECIFIED", "VERIFIED"},
    "MEASURED": {"UNKNOWN", "MEASURED", "VERIFIED"},
}


def semantic_errors(pkg: dict[str, Any]) -> list[tuple[str, str]]:
    errs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for i, d in enumerate(pkg.get("definitions", [])):
        path = f"$.definitions[{i}]"
        if d["key"] in seen:
            errs.append((path, f"duplicate {d['key']}"))
        seen.add(d["key"])
        forms = set(d["value_forms"])
        unit = d.get("unit", "")
        if forms & _NUMERIC:
            try:
                parse_unit(unit)
            except UnitError as e:
                errs.append((path + ".unit", str(e)))
        elif unit:
            errs.append((path + ".unit", "a unit is only meaningful for SCALAR or INTERVAL values"))
        if "enum_values" in d and "ENUM" not in forms:
            errs.append((path + ".enum_values", "enum_values without the ENUM value form"))
        if d["configurability"] not in CONFIGURABILITY[d["behaviour"]]:
            allowed = " or ".join(sorted(CONFIGURABILITY[d["behaviour"]]))
            errs.append((path + ".configurability",
                         f"{d['behaviour']} parameters are {allowed}, not {d['configurability']} (Rev 1.1 §8.3, E.8)"))
        if forms - S1_FORMS:
            errs.append((path + ".value_forms", f"{sorted(forms - S1_FORMS)} are not supported in S1 (artefact store, N-86)"))
        rng = d.get("validity")
        if rng is not None:                                     # NEW (S2-ST, OI-063): a range needs a numeric form
            if not forms & _NUMERIC:
                errs.append((path + ".validity", "a validity range is only meaningful for SCALAR or INTERVAL values"))
            if "min_exclusive" in rng and "min" not in rng or "max_exclusive" in rng and "max" not in rng:
                errs.append((path + ".validity", "min_exclusive / max_exclusive need their limit"))
            if "min" in rng and "max" in rng and (rng["min"] > rng["max"] or (
                    rng["min"] == rng["max"] and (rng.get("min_exclusive") or rng.get("max_exclusive")))):
                errs.append((path + ".validity", "the validity range is empty"))
        rt = d.get("read_through")
        if rt is not None:                                      # NEW (S3-COMP, DR-066): component read-through
            if d["bindable_kind"] != "DESIGN_OBJECT" or forms != {"SCALAR"} or d["configurability"] != "NOT_SETTABLE":
                errs.append((path + ".read_through", ("a read-through definition is a DESIGN_OBJECT, SCALAR, "
                                                      "NOT_SETTABLE definition (B.8: never entered)")))
            if "fact" in rt:
                from peep.components.vocabulary import fact_unit
                fu = fact_unit(rt["fact"])
                if fu is None:
                    errs.append((path + ".read_through.fact", f"{rt['fact']} is not a spec-fact key of the vocabulary"))
                else:
                    try:
                        if parse_unit(fu).dimensionality != parse_unit(unit).dimensionality:
                            errs.append((path + ".read_through.fact",
                                         f"fact {rt['fact']} is in {fu!r}, which does not convert to {unit!r}"))
                    except UnitError as e:
                        errs.append((path + ".unit", str(e)))
            elif unit:
                errs.append((path + ".unit", "the multiplicity is dimensionless"))
        if d["configurability"] == "FIXED":
            errs.append((path + ".configurability", "FIXED needs a fixed level, which definitions do not carry in S1"))
    return errs


_VERSION = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")


def version_form_error(key: str) -> str | None:
    """Why ``key@version`` has no valid version part (``key@`` or not MAJOR.MINOR.PATCH without leading zeros), else
    None; a bare key is fine (NEW, S3-ENV PR-S3ENV-016: shared by entered and generated values)."""
    if "@" not in key:
        return None
    ver = key.partition("@")[2]
    return None if _VERSION.match(ver) else f"{key!r}: a version is MAJOR.MINOR.PATCH (no leading zeros), or no '@'"


def range_violation(value: float, validity: dict[str, Any] | None) -> str | None:
    """None when ``value`` (in the definition's canonical unit) is inside the declared validity range, otherwise the
    violated limit as text (PARAM_RANGE_VIOLATION; OI-063, PR-S2ST-003). NaN is outside every range."""
    if not validity:
        return None
    if math.isnan(value):
        return "not a number"
    lo, hi = validity.get("min"), validity.get("max")
    if lo is not None and (value < lo or (value == lo and validity.get("min_exclusive"))):
        return f"{'>' if validity.get('min_exclusive') else '>='} {lo:g}"
    if hi is not None and (value > hi or (value == hi and validity.get("max_exclusive"))):
        return f"{'<' if validity.get('max_exclusive') else '<='} {hi:g}"
    return None


def show_range(validity: dict[str, Any], unit: str) -> str:
    parts = []
    if "min" in validity:
        parts.append(f"{'>' if validity.get('min_exclusive') else '>='} {validity['min']:g}")
    if "max" in validity:
        parts.append(f"{'<' if validity.get('max_exclusive') else '<='} {validity['max']:g}")
    return " and ".join(parts) + (f" {unit}" if unit else "")


def project(conn, pkg: dict[str, Any], package_version_id: uuid.UUID) -> None:
    for d in pkg["definitions"]:
        conn.execute(
            "INSERT INTO wp3.parameter_definition_version (id, scope, package_version_id, key, bindable_kind, applies_to, "
            "quantity_identity, unit, value_forms, enum_values, contexts, behaviour, configurability, content) "
            "VALUES (%s,'TENANT',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (uuid.uuid4(), package_version_id, d["key"], d["bindable_kind"], json.dumps(d["applies_to"]), d["quantity_identity"],
             d.get("unit", ""), json.dumps(d["value_forms"]), json.dumps(d["enum_values"]) if "enum_values" in d else None,
             json.dumps(d["contexts"]), d["behaviour"], d["configurability"], json.dumps(d)))
    for name in pkg.get("operating_variables", []):
        conn.execute("INSERT INTO wp3.operating_variable (scope, package_version_id, name) VALUES ('TENANT',%s,%s)",
                     (package_version_id, name))
