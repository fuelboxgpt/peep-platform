"""S6-INTEG: the codes MOD-16 raises are catalogued; the built-in import operations are well formed (no database).

PR-S6-INTEG-013 (review round 1): a cheap contract check beside the DB tests of tests/db/test_s6integ_api.py.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import jsonschema

from peep.integration import operations as builtin
from peep.integration.pipeline import refusal_code
from peep.integration.sdk import MAX_UPLOAD_BYTES, operations

ROOT = Path(__file__).resolve().parents[2]
CATALOGUE = {c["code"]: c for c in json.loads((ROOT / "contracts/errors/error_codes.json").read_text("utf-8"))["codes"]}
SOURCES = sorted((ROOT / "src/peep/integration").glob("*.py")) + [ROOT / "src/peep/api/routes/integration.py"]
# a code literal: raised as PortError / ParseRefused / AdapterError, or returned by a validator as (code, reason)
RAISED = re.compile(r"""(?:PortError|ParseRefused|AdapterError|reject)\(\s*"([A-Z][A-Z0-9_]+)"|return\s+"([A-Z][A-Z0-9_]+)",""")


def test_every_code_raised_by_the_integration_module_is_a_catalogued_request_code():
    found = set()
    for path in SOURCES:
        for m in RAISED.finditer(path.read_text("utf-8")):
            found.add(m.group(1) or m.group(2))
    assert {"UPLOAD_PARSE_FAILED", "MANUAL_IMPORT_HASH_MISMATCH", "UPLOAD_SCAN_FAILED"} <= found
    missing = sorted(c for c in found if c not in CATALOGUE or CATALOGUE[c]["surface"] != "REQUEST")
    assert missing == []


def test_manual_import_hash_mismatch_is_a_user_error_not_the_integrity_alert():
    """PR-S6-INTEG-008: the engineer's package error is 422 ERROR; ARTIFACT_HASH_MISMATCH stays CRITICAL."""
    mine, integrity = CATALOGUE["MANUAL_IMPORT_HASH_MISMATCH"], CATALOGUE["ARTIFACT_HASH_MISMATCH"]
    assert (mine["http_status"], mine["severity"]) == (422, "ERROR") and "{reason}" in mine["user_message"]
    assert integrity["severity"] == "CRITICAL"


def test_refusal_codes_are_the_catalogued_upload_families_only():
    assert refusal_code("UPLOAD_SCHEMA_INVALID") == "UPLOAD_SCHEMA_INVALID"
    assert refusal_code("MANUAL_IMPORT_HASH_MISMATCH") == "MANUAL_IMPORT_HASH_MISMATCH"
    for bad in ("UPLOAD_NOT_A_CATALOGUED_CODE", "SANDBOX_WHATEVER", "AUTH_FORBIDDEN", "ARTIFACT_HASH_MISMATCH", "",
                None, 7, "upload_empty"):
        assert refusal_code(bad) is None, bad


def test_builtin_operations_are_well_formed():
    names = [o.name for o in operations()]
    assert len(names) == len(set(names))
    for op in (builtin.KICAD_ERC_REPORT, builtin.KICAD_SCHEMATIC, builtin.KICAD_PROJECT_ARCHIVE,
               builtin.MANUAL_IMPORT_PACKAGE):
        assert op.name in names and op.limits.max_bytes <= MAX_UPLOAD_BYTES
        cap = 4 << 20 if op is builtin.MANUAL_IMPORT_PACKAGE else 1 << 20  # bounded reply (PR-001; PR-016)
        assert op.limits.max_output_bytes == cap
        if op.schema is not None:
            jsonschema.Draft202012Validator.check_schema(op.schema)
