"""WP3 parameter definitions from PARAMETER packages (task CL-11d, R-01).

Validation of the package's meaning (the schema is checked first by the loader) and projection into
``wp3.parameter_definition_version`` and ``wp3.operating_variable``. The projection runs as ``peep_wp3`` inside the
publishing transaction; the scope trigger seals it to that transaction.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from peep.parameters.units import UnitError, parse_unit

_NUMERIC = {"SCALAR", "INTERVAL"}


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
        if d["behaviour"] in ("DERIVED", "MEASURED") and d["configurability"] != "NOT_SETTABLE":
            errs.append((path + ".configurability", f"{d['behaviour']} parameters are NOT_SETTABLE (Rev 1.1 §8.3)"))
        if d["configurability"] == "FIXED":
            errs.append((path + ".configurability", "FIXED needs a fixed level, which definitions do not carry in S1"))
    return errs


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
