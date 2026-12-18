"""Stdlib-only parser of an uploaded ``kicad-cli sch erc --format json`` report (task S6-SCH, PR-S6-SCH-003).

Untrusted input: bounded on its own (size, nesting depth, violation and item counts, text length caps, the type of every
field read, NaN/Infinity, NUL and unpaired surrogates); every refusal is ``ErcReportInvalid`` with a reason, which
``peep.schematic.erc`` turns into the catalogued ERC_REPORT_INVALID. Only the standard library is imported, so the
module can run unchanged inside the S6-INTEG sandbox worker when the parser is registered there as the operation
``kicad.erc_report`` (S6SCH-N-09, N-22).
"""

from __future__ import annotations

import json
import re
from typing import Any

MAX_BYTES = 10 * 1024 * 1024
MAX_VIOLATIONS = 20000
SEVERITY = {"error": "ERROR", "warning": "WARNING", "exclusion": "EXCLUSION", "info": "INFO", "ignore": "INFO"}
FIRING = ("ERROR", "WARNING")
_ITEM = re.compile(r"\bSymbol\s+([A-Z]{1,4}[0-9]{1,5})\b(?:.*?\bPin\s+([A-Za-z0-9_+-]{1,16}))?", re.DOTALL)




class ErcReportInvalid(ValueError):
    """The bytes are not a kicad-cli ERC JSON report; ``reason`` says why."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _invalid(reason: str) -> ErcReportInvalid:
    return ErcReportInvalid(reason)


MAX_DEPTH = 32                   # a kicad-cli ERC report nests 6 levels; deeper input is refused before parsing
MAX_SHEETS = 2000
MAX_ITEMS = 200                  # items of one violation
#: objects in the whole report, counted while json builds it (PR-S6-SCH-018): a report with more is refused before the
#: rest is built (20 000 violations with a few located items each stay below it)
MAX_OBJECTS = 500_000
#: objects and arrays together, counted by the linear pre-scan before json runs (PR-S6-SCH-025)
MAX_CONTAINERS = 1_000_000
CAPS = {"kicad_version": 100, "$schema": 500, "source": 1000, "path": 1000, "type": 100, "description": 2000,
        "item.description": 500, "uuid": 100, "severity": 20}


_ESCAPE = re.compile(r"\\.", re.DOTALL)          # a backslash and the one character after it (fixed width: linear)
_DEPTH = {"[": 1, "{": 1, "]": -1, "}": -1}


def _scan(text: str) -> str | None:
    """Why the text is refused before ``json.loads`` runs, or None: brackets outside JSON strings nest deeper than
    ``MAX_DEPTH`` (so ``json.loads`` cannot exhaust the stack, PR-S6-SCH-003), or more than ``MAX_CONTAINERS`` objects
    and arrays (PR-S6-SCH-025). **Linear time and no recursion** (PR-S6-SCH-013: the round-2 regex restarted at every
    quote, quadratic on runs of escaped quotes): (1) every escape pair is removed in one left-to-right pass of a
    fixed-width pattern, so no quote left afterwards is escaped; (2) splitting at the quotes then alternates outside /
    inside string, the even parts being outside (an unterminated last string is counted too, which can only over-count);
    (3) the brackets of the outside parts are summed with C-level iteration. Each step touches every character once."""
    outside = "".join(_ESCAPE.sub("", text).split('"')[::2])
    depth = peak = opened = 0
    for ch in filter(_DEPTH.__contains__, outside):
        step = _DEPTH[ch]
        depth += step
        if step > 0:
            opened += 1
            if opened > MAX_CONTAINERS:
                return f"more than {MAX_CONTAINERS} JSON objects and arrays"
            if depth > peak:
                peak = depth
                if peak > MAX_DEPTH:
                    return f"nested deeper than {MAX_DEPTH} levels"
    return None


def _depth_ok(text: str) -> bool:
    """Kept for callers of round 2: True when ``_scan`` finds nothing."""
    return _scan(text) is None


def _clean(value: str) -> bool:
    """No NUL and no unpaired surrogate (PostgreSQL text holds neither)."""
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return "\x00" not in value


def _no_constant(name: str) -> Any:
    raise ValueError(f"{name} is not JSON")


def _text(value: Any, where: str, cap_key: str, *, required: bool = True) -> str | None:
    """A string field of the report: a string (never a list, number or object), at most its cap long, no NUL and no
    unpaired surrogate (LS-12; PostgreSQL text cannot hold either). Absent: None when not required."""
    if value is None and not required:
        return None
    if not isinstance(value, str):
        raise _invalid(f"{where} is not a string")
    if len(value) > CAPS[cap_key]:
        raise _invalid(f"{where} is longer than {CAPS[cap_key]} characters")
    if not _clean(value):
        raise _invalid(f"{where} contains a NUL character or an unpaired surrogate")
    return value


def parse_report(content: bytes) -> tuple[str, list[dict[str, Any]], str | None]:
    """(tool version, violations, source file) of a ``kicad-cli sch erc --format json`` report. Every hostile input is
    a catalogued refusal (PR-S6-SCH-003): size, nesting depth, NaN/Infinity, the type of every field read, NUL and
    unpaired surrogates, length caps. Errors: ERC_REPORT_INVALID."""
    if not isinstance(content, bytes | bytearray):
        raise _invalid("the report is not bytes")
    if len(content) > MAX_BYTES:
        raise _invalid(f"larger than {MAX_BYTES} bytes")
    try:
        text = bytes(content).decode("utf-8")
    except UnicodeDecodeError as e:
        raise _invalid("not UTF-8") from e
    why = _scan(text)
    if why:
        raise _invalid(why)
    count = [0]

    def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        count[0] += 1
        if count[0] > MAX_OBJECTS:
            raise ErcReportInvalid(f"more than {MAX_OBJECTS} JSON objects")
        return dict(pairs)

    try:
        doc = json.loads(text, parse_constant=_no_constant, object_pairs_hook=_object)
    except ErcReportInvalid:
        raise
    except (ValueError, RecursionError) as e:            # JSONDecodeError is a ValueError
        raise _invalid(f"not JSON ({type(e).__name__})") from e
    if not isinstance(doc, dict):
        raise _invalid("the top level is not an object")
    version = _text(doc.get("kicad_version"), "kicad_version", "kicad_version")
    if not version.strip():
        raise _invalid("kicad_version (the tool version) is missing or empty")
    schema = _text(doc.get("$schema"), "$schema", "$schema", required=False)
    if schema is not None and "erc" not in schema.lower():
        raise _invalid(f"$schema {schema!r} is not an ERC report schema")
    source = _text(doc.get("source"), "source", "source", required=False)
    sheets = doc.get("sheets")
    if not isinstance(sheets, list):
        raise _invalid("sheets is missing or not a list")
    if len(sheets) > MAX_SHEETS:
        raise _invalid(f"more than {MAX_SHEETS} sheets")
    out: list[dict[str, Any]] = []
    for i, sh in enumerate(sheets):
        if not isinstance(sh, dict) or not isinstance(sh.get("violations", []), list):
            raise _invalid(f"sheets[{i}] is not an object with a violations list")
        path = _text(sh.get("path"), f"sheets[{i}].path", "path", required=False)
        for j, v in enumerate(sh.get("violations", [])):
            where = f"sheets[{i}].violations[{j}]"
            if not isinstance(v, dict):
                raise _invalid(f"{where} is not an object")
            vtype = _text(v.get("type"), f"{where}.type", "type")
            if not vtype:
                raise _invalid(f"{where}.type is missing")
            sev = _text(v.get("severity"), f"{where}.severity", "severity")
            if sev not in SEVERITY:
                raise _invalid(f"{where}.severity {sev!r} is not one of {', '.join(SEVERITY)}")
            desc = _text(v.get("description"), f"{where}.description", "description")
            if not desc.strip():
                raise _invalid(f"{where}.description is missing")
            items = v.get("items", [])
            if not isinstance(items, list) or not all(isinstance(x, dict) for x in items):
                raise _invalid(f"{where}.items is not a list of objects")
            if len(items) > MAX_ITEMS:
                raise _invalid(f"{where} has more than {MAX_ITEMS} items")
            located = []
            for k, x in enumerate(items):
                d = _text(x.get("description"), f"{where}.items[{k}].description", "item.description",
                          required=False) or ""
                u = _text(x.get("uuid"), f"{where}.items[{k}].uuid", "uuid", required=False)
                m = _ITEM.search(d)
                located.append({"description": d, "uuid": u,
                                "refdes": m.group(1) if m else None, "pin": m.group(2) if m and m.group(2) else None})
            out.append({"code": vtype, "severity": SEVERITY[sev], "description": desc.strip(),
                        "location": {"sheet": path, "items": located}})
            if len(out) > MAX_VIOLATIONS:
                raise _invalid(f"more than {MAX_VIOLATIONS} violations")
    return version.strip(), out, source


