"""Built-in parsers of the Q.5 pipeline; they run only inside the sandbox worker (task S6-INTEG, ADR-096).

Standard library only. Each returns ``{"summary": <small object>, "result": <object checked against the operation's
schema>}`` or raises ``ParseRefused``. XML is not parsed by any built-in operation (no XML type on an allow-list yet;
an XML parser added later must disable external entities, Q.5 step 5).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from peep.integration.sdk import ParseRefused

MAX_SUMMARY_KEYS = 50
MAX_LABEL = 200


def _text(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise ParseRefused("UPLOAD_PARSE_FAILED", f"not UTF-8 text (byte {e.start})") from None


def _no_constant(name: str) -> Any:
    raise ParseRefused("UPLOAD_PARSE_FAILED", f"{name} is not a JSON number")


def _load_json(data: bytes) -> Any:
    try:
        return json.loads(_text(data), parse_constant=_no_constant)
    except json.JSONDecodeError as e:
        raise ParseRefused("UPLOAD_PARSE_FAILED", f"not valid JSON (line {e.lineno}, column {e.colno})") from None


def json_document(data: bytes, files: dict[str, bytes] | None) -> dict[str, Any]:
    """A JSON document (UTF-8; NaN and Infinity refused). Summary: top-level kind and keys."""
    doc = _load_json(data)
    summary: dict[str, Any] = {"top_level": {dict: "object", list: "array"}.get(type(doc), "value")}
    if isinstance(doc, dict):
        summary["keys"] = [k[:MAX_LABEL] for k in sorted(doc)[:MAX_SUMMARY_KEYS]]
    elif isinstance(doc, list):
        summary["items"] = len(doc)
    return {"summary": summary, "result": doc}


def kicad_erc_report(data: bytes, files: dict[str, bytes] | None) -> dict[str, Any]:
    """A ``kicad-cli sch erc --format json`` report; the schema of the operation checks its shape. Summary: tool
    version, source, sheet and violation counts by severity (S6-SCH reads the full report from the artefact)."""
    doc = _load_json(data)
    summary: dict[str, Any] = {}
    if isinstance(doc, dict):
        for key in ("kicad_version", "source"):           # labels only, capped (PR-S6-INTEG-011)
            summary[key] = doc[key][:MAX_LABEL] if isinstance(doc.get(key), str) else None
        sheets = doc.get("sheets") if isinstance(doc.get("sheets"), list) else []
        summary["sheets"] = len(sheets)
        counts: dict[str, int] = {}
        for sh in sheets:
            for v in (sh.get("violations") or []) if isinstance(sh, dict) else []:
                sev = v.get("severity") if isinstance(v, dict) and isinstance(v.get("severity"), str) else "UNKNOWN"
                sev = sev[:MAX_LABEL]
                if sev in counts or len(counts) < MAX_SUMMARY_KEYS:
                    counts[sev] = counts.get(sev, 0) + 1
                else:
                    counts["(other)"] = counts.get("(other)", 0) + 1
        summary["violations"] = dict(sorted(counts.items()))
    return {"summary": summary, "result": doc}


def _sexpr_head(text: str) -> dict[str, Any]:
    """Check that the text is one balanced S-expression (strings with escapes honoured); return head facts."""
    depth = 0
    in_str = esc = False
    closed_at = None
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "(":
            if closed_at is not None:
                raise ParseRefused("UPLOAD_PARSE_FAILED", "more than one top-level S-expression")
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                raise ParseRefused("UPLOAD_PARSE_FAILED", f"unbalanced ')' at character {i}")
            if depth == 0:
                closed_at = i
        elif closed_at is not None and not ch.isspace():
            raise ParseRefused("UPLOAD_PARSE_FAILED", "text after the top-level S-expression")
    if in_str or depth != 0 or closed_at is None:
        raise ParseRefused("UPLOAD_PARSE_FAILED", "unbalanced S-expression")
    body = text.lstrip("\ufeff \t\r\n")
    head = body[1:].split(None, 1)[0].rstrip(")")
    facts: dict[str, Any] = {"head": head}
    for key in ("version", "generator", "generator_version"):
        marker = f"({key} "
        at = body.find(marker, 0, 4096)
        if at >= 0:
            end = body.find(")", at)
            facts[key] = body[at + len(marker):end].strip().strip('"')[:100] if end > at else None
    return facts


def kicad_sexpr(data: bytes, files: dict[str, bytes] | None) -> dict[str, Any]:
    """A KiCad S-expression file (schematic, board or symbol library): balanced, UTF-8. The full KiCad model is
    S6-KICAD's; this only checks the file and reports its head (format version, generator)."""
    facts = _sexpr_head(_text(data))
    return {"summary": facts, "result": facts}


def _listing(files: dict[str, bytes]) -> list[dict[str, Any]]:
    return [{"name": n, "size": len(b), "sha256": hashlib.sha256(b).hexdigest()} for n, b in sorted(files.items())]


def zip_listing(data: bytes, files: dict[str, bytes] | None) -> dict[str, Any]:
    """An archive whose members passed the step-4 checks; result: the member list with sizes and hashes."""
    if files is None:
        raise ParseRefused("UPLOAD_PARSE_FAILED", "not an archive")
    entries = _listing(files)
    return {"summary": {"entries": len(entries)}, "result": {"entries": entries}}


def manual_import_package(data: bytes, files: dict[str, bytes] | None) -> dict[str, Any]:
    """N.10 output package: a ZIP with ``manifest.json`` and the output files. The checks against the input package
    run afterwards with the database (``peep.integration.manual_import.validate_output``)."""
    if files is None:
        raise ParseRefused("UPLOAD_PARSE_FAILED", "a manual-import package is a ZIP archive")
    if "manifest.json" not in files:
        raise ParseRefused("MANUAL_IMPORT_FILE_MISSING", "the package has no manifest.json")
    manifest = _load_json(files["manifest.json"])
    if not isinstance(manifest, dict):
        raise ParseRefused("MANUAL_IMPORT_INVALID", "manifest.json is not a JSON object")
    entries = [e for e in _listing(files) if e["name"] != "manifest.json"]
    return {"summary": {"input_package_id": manifest.get("input_package_id"), "files": len(entries)},
            "result": {"manifest": manifest, "files": entries}}
