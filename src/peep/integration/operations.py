"""Built-in import operations of the Q.5 pipeline (task S6-INTEG, ADR-096). Other modules register their own with
``peep.integration.sdk.register_operation`` (one new file per module; never edit this list for another module).

* ``kicad.erc_report`` — a ``kicad-cli sch erc --format json`` report, ingested by S6-SCH (MM-09.06). The schema checks
  only the shape S6-SCH relies on (tool version, sheets with violations); S6-SCH reads the report from the artefact.
* ``kicad.schematic`` — one ``.kicad_sch`` file (S-expression); the KiCad model itself is S6-KICAD's.
* ``kicad.project_archive`` — a ZIP of a KiCad project (members listed and hashed; the model is S6-KICAD's).
* ``manual_import.package`` — the N.10 output package of a governed manual import (MM-16.05).
"""

from __future__ import annotations

from peep.integration.manual_import import OUTPUT_SCHEMA, validate_output
from peep.integration.sdk import ImportOperation, Limits, register_operation

ERC_SCHEMA = {
    "type": "object", "required": ["kicad_version", "sheets"],
    "properties": {
        "kicad_version": {"type": "string", "minLength": 1},
        "source": {"type": "string"},
        "sheets": {"type": "array", "items": {
            "type": "object", "required": ["violations"],
            "properties": {"violations": {"type": "array", "items": {
                "type": "object", "required": ["severity", "type"],
                "properties": {"severity": {"type": "string"}, "type": {"type": "string"}}}}}}},
    },
}

KICAD_ERC_REPORT = register_operation(ImportOperation(
    name="kicad.erc_report", allowed_types=frozenset({"JSON"}), parser="peep.integration.parsers:kicad_erc_report",
    schema=ERC_SCHEMA, limits=Limits(max_bytes=16 << 20),
    description="KiCad ERC report (kicad-cli sch erc --format json); ingested by S6-SCH"))

KICAD_SCHEMATIC = register_operation(ImportOperation(
    name="kicad.schematic", allowed_types=frozenset({"KICAD_SCH"}), parser="peep.integration.parsers:kicad_sexpr",
    schema={"type": "object", "required": ["head"], "properties": {"head": {"const": "kicad_sch"}}},
    limits=Limits(max_bytes=32 << 20), description="One KiCad schematic file (.kicad_sch)"))

KICAD_PROJECT_ARCHIVE = register_operation(ImportOperation(
    name="kicad.project_archive", allowed_types=frozenset({"ZIP"}), parser="peep.integration.parsers:zip_listing",
    limits=Limits(max_bytes=32 << 20, max_expanded_bytes=256 << 20, max_entries=2000),
    description="A ZIP of a KiCad project"))

MANUAL_IMPORT_PACKAGE = register_operation(ImportOperation(
    name="manual_import.package", allowed_types=frozenset({"ZIP"}),
    parser="peep.integration.parsers:manual_import_package", schema=OUTPUT_SCHEMA, validator=validate_output,
    # reply cap sized to the entry limit (PR-S6-INTEG-016): 2000 members, each listed with name, size and hash, and
    # the manifest declaring them again — about 4 MiB at names of about 900 characters
    limits=Limits(max_bytes=64 << 20, max_expanded_bytes=512 << 20, max_output_bytes=4 << 20),
    description="Output package of a governed manual import (N.10)"))
