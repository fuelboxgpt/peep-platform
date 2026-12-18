"""MM-09.06 native ERC ingestion (Rev 3.0 I.7 layer 1, I.9 ``ingest_erc``) — task S6-SCH.

Owner answer A-75 (card C-2, 18 Dec 2026): KiCad's own ERC report is made on the owner's PC with
``kicad-cli sch erc --format json`` and uploaded; there is no KiCad in the CI image. This module parses the uploaded
JSON report (untrusted input: size-limited, parsed as data only, every field checked), stores the exact bytes as a
content-addressed artefact, and records an ``erc_result`` RECORD with the tool, the tool version taken from the report
(``kicad_version``) and the rule-set version when the uploader states it (UNKNOWN otherwise, never defaulted), plus one
``erc_finding`` per violation.

The service takes the file bytes and their metadata, so the S6-INTEG upload pipeline (Q.5) can call it once both
packages are on ``dev/S6`` (S6SCH-N-09); the route in ``peep.api.routes.schematic`` is a thin wrapper meanwhile.

Status (I.7): PASS when no ERC rule fired, i.e. no violation of severity error or warning (KiCad "exclusions" are
violations the engineer excluded in the project; they are kept as findings of severity EXCLUSION and do not fire).
Fidelity L0. An ERC result is a RECORD: it may be ingested on a DRAFT, IN_REVIEW or FROZEN revision (TR-3), never on a
REJECTED one.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from peep.db.session import as_module, unit_of_work
from peep.revision import evidence as wp2_evidence
from peep.schematic.service import ROLE, design_row, human
from peep.shared.context import CallContext
from peep.shared.errors import PortError

TOOL = "kicad-cli sch erc"
MAX_BYTES = 10 * 1024 * 1024
MAX_VIOLATIONS = 20000
SEVERITY = {"error": "ERROR", "warning": "WARNING", "exclusion": "EXCLUSION", "info": "INFO", "ignore": "INFO"}
FIRING = ("ERROR", "WARNING")
_ITEM = re.compile(r"\bSymbol\s+([A-Z]{1,4}[0-9]{1,5})\b(?:.*?\bPin\s+([A-Za-z0-9_+-]{1,16}))?", re.DOTALL)
_SHA = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class ErcFinding:
    seq: int
    code: str
    severity: str
    description: str
    location: dict[str, Any]


@dataclass(frozen=True)
class ErcResult:
    id: UUID
    electrical_design_id: UUID
    tool: str
    tool_version: str
    ruleset_version: str | None
    artifact_id: UUID
    sha256: str
    source_name: str | None
    status: str
    summary: dict[str, Any]
    findings: tuple[ErcFinding, ...]


def _invalid(reason: str) -> PortError:
    return PortError("ERC_REPORT_INVALID", f"the ERC report is not a kicad-cli ERC JSON report: {reason}",
                     details={"reason": reason})


def parse_report(content: bytes) -> tuple[str, list[dict[str, Any]], str | None]:
    """(tool version, violations, source file) of a ``kicad-cli sch erc --format json`` report.
    Errors: ERC_REPORT_INVALID."""
    if len(content) > MAX_BYTES:
        raise _invalid(f"larger than {MAX_BYTES} bytes")
    try:
        doc = json.loads(content.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise _invalid(f"not UTF-8 JSON ({type(e).__name__})") from e
    if not isinstance(doc, dict):
        raise _invalid("the top level is not an object")
    version = doc.get("kicad_version")
    if not isinstance(version, str) or not version.strip() or len(version) > 100:
        raise _invalid("kicad_version (the tool version) is missing or empty")
    schema = doc.get("$schema")
    if schema is not None and (not isinstance(schema, str) or "erc" not in schema.lower()):
        raise _invalid(f"$schema {schema!r} is not an ERC report schema")
    sheets = doc.get("sheets")
    if not isinstance(sheets, list):
        raise _invalid("sheets is missing or not a list")
    out: list[dict[str, Any]] = []
    for i, sh in enumerate(sheets):
        if not isinstance(sh, dict) or not isinstance(sh.get("violations", []), list):
            raise _invalid(f"sheets[{i}] is not an object with a violations list")
        path = sh.get("path") if isinstance(sh.get("path"), str) else None
        for j, v in enumerate(sh.get("violations", [])):
            where = f"sheets[{i}].violations[{j}]"
            if not isinstance(v, dict):
                raise _invalid(f"{where} is not an object")
            vtype, sev, desc = v.get("type"), v.get("severity"), v.get("description")
            if not isinstance(vtype, str) or not 0 < len(vtype) <= 100:
                raise _invalid(f"{where}.type is missing")
            if sev not in SEVERITY:
                raise _invalid(f"{where}.severity {sev!r} is not one of {', '.join(SEVERITY)}")
            if not isinstance(desc, str) or not desc.strip():
                raise _invalid(f"{where}.description is missing")
            items = v.get("items", [])
            if not isinstance(items, list) or not all(isinstance(x, dict) for x in items):
                raise _invalid(f"{where}.items is not a list of objects")
            located = []
            for x in items[:50]:
                d = x.get("description") if isinstance(x.get("description"), str) else ""
                m = _ITEM.search(d)
                located.append({"description": d[:500], "uuid": x.get("uuid") if isinstance(x.get("uuid"), str) else None,
                                "refdes": m.group(1) if m else None, "pin": m.group(2) if m and m.group(2) else None})
            out.append({"code": vtype, "severity": SEVERITY[sev], "description": desc.strip()[:2000],
                        "location": {"sheet": path, "items": located}})
            if len(out) > MAX_VIOLATIONS:
                raise _invalid(f"more than {MAX_VIOLATIONS} violations")
    source = doc.get("source") if isinstance(doc.get("source"), str) else None
    return version.strip(), out, source


def ingest_in(c, tenant: UUID, ctx: CallContext, ed: UUID, content: bytes, *, source_name: str | None = None,
              expected_sha256: str | None = None, ruleset_version: str | None = None) -> ErcResult:
    """Record one uploaded report inside the caller's transaction (call as ``peep_sch``)."""
    human(ctx, "ingest an ERC report")
    revision, _ = design_row(c, ed)
    sha = hashlib.sha256(content).hexdigest()
    if expected_sha256 is not None:
        if not _SHA.match(expected_sha256):
            raise PortError("REQ_SCHEMA_INVALID", "sha256: 64 lowercase hex digits", details={"field": "sha256"})
        if expected_sha256 != sha:
            raise PortError("ARTIFACT_HASH_MISMATCH", f"the uploaded ERC report has sha256 {sha}, the upload names "
                            f"{expected_sha256}", details={"expected": expected_sha256, "actual": sha})
    if ruleset_version is not None and not (isinstance(ruleset_version, str) and 0 < len(ruleset_version.strip()) <= 100):
        raise PortError("REQ_SCHEMA_INVALID", "ruleset_version: 1 to 100 characters, or absent (UNKNOWN)",
                        details={"field": "ruleset_version"})
    version, violations, source = parse_report(content)
    with as_module(c, "peep_wp2"):
        artifact, _ = wp2_evidence.store_artifact(c, tenant, content, wp2_evidence.MEDIA_JSON)
    counts = {s: sum(1 for v in violations if v["severity"] == s) for s in ("ERROR", "WARNING", "EXCLUSION", "INFO")}
    status = "VIOLATIONS" if counts["ERROR"] or counts["WARNING"] else "PASS"
    summary = {"violations": len(violations), **{k.lower(): v for k, v in counts.items()}, "fidelity": "L0",
               "report_source": source, "ruleset_version": ruleset_version.strip() if ruleset_version else "UNKNOWN",
               "note": "PASS means no ERC rule fired (L0), not electrical correctness (I.7)"}
    rid = uuid.uuid4()
    c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
              "VALUES (%s,%s,'ERC_RESULT',true,'RECORD',%s)", (tenant, rid, revision))
    c.execute("INSERT INTO sch.erc_result (tenant_id, id, design_revision_id, electrical_design_id, tool, tool_version, "
              "ruleset_version, artifact_id, sha256, source_name, status, summary, actor_id) "
              "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
              (tenant, rid, revision, ed, TOOL, version, ruleset_version.strip() if ruleset_version else None, artifact,
               sha, source_name, status, Jsonb(summary), ctx.actor.id))
    with c.cursor() as cur:
        cur.executemany("INSERT INTO sch.erc_finding (tenant_id, design_revision_id, erc_result_id, seq, code, severity, "
                        "description, location) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                        [(tenant, revision, rid, i, v["code"], v["severity"], v["description"], Jsonb(v["location"]))
                         for i, v in enumerate(violations, 1)])
    return load_result(c, rid)


def load_result(c, rid: UUID) -> ErcResult:
    r = c.execute("SELECT id, electrical_design_id, tool, tool_version, ruleset_version, artifact_id, sha256, source_name, "
                  "status, summary FROM sch.erc_result WHERE id = %s", (rid,)).fetchone()
    if r is None:
        raise PortError("RESOURCE_NOT_FOUND", f"ERC result {rid} not found", details={"kind": "ERC result", "id": str(rid)})
    fs = tuple(ErcFinding(*x) for x in c.execute(
        "SELECT seq, code, severity, description, location FROM sch.erc_finding WHERE erc_result_id = %s ORDER BY seq",
        (rid,)).fetchall())
    return ErcResult(r[0], r[1], r[2], r[3], r[4], r[5], r[6].strip(), r[7], r[8], r[9], fs)


class ErcServiceImpl:
    """I-15 ``ingest_erc``; one transaction as ``peep_sch``."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def ingest(self, ctx: CallContext, ed: UUID, content: bytes, *, source_name: str | None = None,
               expected_sha256: str | None = None, ruleset_version: str | None = None) -> ErcResult:
        """Ingest an uploaded ``kicad-cli sch erc`` JSON report. Timeout: 30 s.
        Errors: RESOURCE_NOT_FOUND, ERC_REPORT_INVALID, ARTIFACT_HASH_MISMATCH, REQ_SCHEMA_INVALID,
        REVISION_NOT_EDITABLE (REJECTED revision), STATUS_NOT_PERMITTED."""
        ctx.with_budget(30).check("ingest_erc")
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            return ingest_in(c, self.tenant, ctx, ed, content, source_name=source_name,
                             expected_sha256=expected_sha256, ruleset_version=ruleset_version)

    def list_results(self, ctx: CallContext, ed: UUID) -> list[ErcResult]:
        """Timeout: 10 s. Errors: RESOURCE_NOT_FOUND."""
        ctx.with_budget(10).check("list_erc_results")
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            design_row(c, ed)
            return [load_result(c, r[0]) for r in c.execute(
                "SELECT id FROM sch.erc_result WHERE electrical_design_id = %s ORDER BY created_at, id", (ed,)).fetchall()]
