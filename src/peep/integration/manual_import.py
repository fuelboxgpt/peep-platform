"""MM-16.05 governed manual import (N.10; task S6-INTEG, ADR-096).

PEEP writes an **input package** record (``integ.manual_import_package``): the operation, the tool and its version
range, the files the engineer must return, and a checklist; its manifest carries the package id. The engineer runs the
tool by hand and uploads the **output package** (a ZIP with ``manifest.json`` and the output files) through
``POST /uploads`` with operation ``manual_import.package``. After the Q.5 checks, ``validate_output`` checks it against
the input package (N.10 "hashes, expected files present, … tool version within range, and input-package ID match"):

* the input package exists in this tenant, and the manifest's operation (if given) is the package's;
* every expected file is present — else MANUAL_IMPORT_FILE_MISSING (T-SCH-12 / T-SIM-04 pattern);
* the declared tool is the package's tool and its version is inside the range — else MANUAL_IMPORT_INVALID;
* the engineer's attestation is present (schema) and every hash the manifest declares matches the file — else
  MANUAL_IMPORT_HASH_MISMATCH (an engineer's package error; ARTIFACT_HASH_MISMATCH stays the CRITICAL stored-artefact
  integrity code, PR-S6-INTEG-008).

An accepted package is an ACCEPTED upload linked to its input package. The evidence reference with status
IMPORTED_MANUAL (``wp2.evidence``, tied to a design revision and a producer) is written by the consuming module when it
imports the results (S8-SIM, S8-VV; OI-229); the parsed-metrics schema is that module's import operation.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from peep.db.session import unit_of_work
from peep.integration.matcher import parse_range, satisfies
from peep.integration.sandbox import _unsafe_name
from peep.integration.sdk import OPERATION
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

ROLE = "peep_integ"
MAX_FILES = 100

#: JSON Schema of the parsed output package (parsers.manual_import_package "result").
OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object", "required": ["manifest", "files"],
    "properties": {
        "manifest": {
            "type": "object", "required": ["input_package_id", "tool", "attestation"],
            "properties": {
                "input_package_id": {"type": "string", "format": "uuid",
                                     "pattern": "^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"},
                "operation": {"type": "string"},
                "tool": {"type": "object", "required": ["key", "version"],
                         "properties": {"key": {"type": "string"}, "version": {"type": "string"}}},
                "attestation": {"type": "string", "minLength": 1, "maxLength": 2000},
                "files": {"type": "object", "additionalProperties": {"type": "string",
                                                                     "pattern": "^[0-9a-f]{64}$"}},
            },
        },
        "files": {"type": "array"},
    },
}


@dataclass(frozen=True)
class PackageInfo:
    id: UUID
    operation: str
    tool_key: str
    tool_version_range: str
    expected_files: tuple[str, ...]
    manifest: dict[str, Any]
    manifest_hash: str


class ManualImportServiceImpl:
    def __init__(self, conn, tenant: UUID) -> None:
        self.conn = conn
        self.tenant = tenant

    def create_input_package(self, ctx: CallContext, operation: str, tool_key: str, tool_version_range: str,
                             expected_files: list[str], checklist: list[str] | None = None) -> PackageInfo:
        if not isinstance(operation, str) or not OPERATION.match(operation):
            raise PortError("REQ_SCHEMA_INVALID", "operation is of the form area.name", details={"field": "operation"})
        if not isinstance(tool_key, str) or not 2 <= len(tool_key) <= 40:
            raise PortError("REQ_SCHEMA_INVALID", "tool_key is a registry key", details={"field": "tool_key"})
        parse_range(tool_version_range, "tool_version_range")
        if not isinstance(expected_files, list) or not 1 <= len(expected_files) <= MAX_FILES:
            raise PortError("REQ_SCHEMA_INVALID", f"expected_files: 1 to {MAX_FILES} file names",
                            details={"field": "expected_files"})
        for f in expected_files:
            if not isinstance(f, str) or _unsafe_name(f) or f == "manifest.json" or f.endswith("/"):
                raise PortError("REQ_SCHEMA_INVALID", f"expected file {f!r} is not a safe relative name",
                                details={"field": "expected_files"})
        if len(set(expected_files)) != len(expected_files):
            raise PortError("REQ_SCHEMA_INVALID", "expected_files has duplicates", details={"field": "expected_files"})
        checklist = [str(x)[:500] for x in (checklist or [])][:50]
        pid = uuid.uuid4()
        manifest = {"package_id": str(pid), "operation": operation,
                    "tool": {"key": tool_key, "version_range": tool_version_range},
                    "expected_outputs": sorted(expected_files), "checklist": checklist,
                    "return": "a ZIP with manifest.json {input_package_id, operation, tool {key, version}, attestation, "
                              "files {name: sha256}} and the expected output files"}
        mhash = sha256_hex(manifest)
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            c.execute("INSERT INTO integ.manual_import_package (tenant_id, id, operation, tool_key, tool_version_range, "
                      "expected_files, manifest, manifest_hash, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, pid, operation, tool_key, tool_version_range, Jsonb(sorted(expected_files)),
                       Jsonb(manifest), mhash, ctx.actor.id))
        return PackageInfo(pid, operation, tool_key, tool_version_range, tuple(sorted(expected_files)), manifest, mhash)


def validate_output(c, tenant: UUID, result: dict[str, Any]) -> tuple[str, str] | None:
    """N.10 validation of a parsed output package; None = valid, else (code, reason)."""
    m = result["manifest"]
    row = c.execute("SELECT operation, tool_key, tool_version_range, expected_files FROM integ.manual_import_package "
                    "WHERE tenant_id = %s AND id = %s", (tenant, m["input_package_id"])).fetchone()
    if row is None:
        return "MANUAL_IMPORT_INVALID", f"input package {m['input_package_id']} is not known on this install"
    operation, tool_key, rng, expected = row
    if m.get("operation") not in (None, operation):
        return "MANUAL_IMPORT_INVALID", f"the manifest names operation {m['operation']}; the input package {operation}"
    present = {e["name"]: e["sha256"] for e in result["files"]}
    missing = sorted(set(expected) - set(present))
    if missing:
        return "MANUAL_IMPORT_FILE_MISSING", f"expected output files missing: {', '.join(missing)}"
    if m["tool"]["key"] != tool_key:
        return "MANUAL_IMPORT_INVALID", f"the manifest names tool {m['tool']['key']!r}; the input package {tool_key!r}"
    try:
        inside = satisfies(m["tool"]["version"], rng)
    except PortError:
        return "MANUAL_IMPORT_INVALID", f"tool version {m['tool']['version']!r} is not a dotted version"
    if not inside:
        return "MANUAL_IMPORT_INVALID", f"tool version {m['tool']['version']} is outside {rng}"
    for name, declared in sorted((m.get("files") or {}).items()):
        if name not in present:
            return "MANUAL_IMPORT_FILE_MISSING", f"the manifest lists {name}, which is not in the package"
        if present[name] != declared:
            return "MANUAL_IMPORT_HASH_MISMATCH", f"{name}: the manifest's sha256 does not match the file"
    return None
