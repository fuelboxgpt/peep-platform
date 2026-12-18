"""MM-16.02 capability matcher: which registered adapter version may run an operation (task S6-INTEG, ADR-096).

A requirement (from a simulation template, a KiCad sync, a CI build …) names the operation, the tool and the tool
version range it was written for, and optionally an adapter version range. An adapter version matches when

* it declares the operation in its capability manifest,
* its own version is inside the requirement's adapter range (if given),
* the installed tool version is inside the requirement's tool range **and** inside the adapter's supported range.

No match: ADAPTER_CAPABILITY_MISSING (N.9: "an unsupported operation fails explicitly"). The tool not installed or not
found: BLOCKED_TOOL_UNAVAILABLE (a job status, N.7), raised here as ``ToolUnavailable``. Among several matches the
highest adapter version wins.

Version ranges are comma-separated comparators ``>=8.0,<9`` (operators ``>= > <= < == !=``) over dotted integer
versions of up to four parts; a missing part is 0. Anything else is refused (REQ_SCHEMA_INVALID), never guessed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from peep.shared.errors import PortError

_VERSION = re.compile(r"^[0-9]+(\.[0-9]+){0,3}$")
_CMP = re.compile(r"^(>=|<=|==|!=|>|<)\s*([0-9]+(?:\.[0-9]+){0,3})$")


def parse_version(text: Any, what: str = "version") -> tuple[int, ...]:
    if not isinstance(text, str) or not _VERSION.match(text.strip()):
        raise PortError("REQ_SCHEMA_INVALID", f"{what} {text!r} is not a dotted version such as 8.0.4",
                        details={"field": what})
    parts = tuple(int(p) for p in text.strip().split("."))
    return parts + (0,) * (4 - len(parts))


def parse_range(text: Any, what: str = "version_range") -> list[tuple[str, tuple[int, ...]]]:
    if not isinstance(text, str) or not text.strip() or len(text) > 200:
        raise PortError("REQ_SCHEMA_INVALID", f"{what} is a comparator list such as '>=8.0,<9'", details={"field": what})
    out = []
    for part in text.split(","):
        m = _CMP.match(part.strip())
        if not m:
            raise PortError("REQ_SCHEMA_INVALID", f"{what}: {part.strip()!r} is not a comparator such as '>=8.0'",
                            details={"field": what})
        out.append((m.group(1), parse_version(m.group(2), what)))
    return out


def satisfies(version: str, rng: str) -> bool:
    v = parse_version(version)
    for op, bound in parse_range(rng):
        ok = {">=": v >= bound, ">": v > bound, "<=": v <= bound, "<": v < bound, "==": v == bound,
              "!=": v != bound}[op]
        if not ok:
            return False
    return True


@dataclass(frozen=True)
class Requirement:
    operation: str
    tool: str
    tool_version_range: str
    adapter_version_range: str | None = None

    def check(self) -> None:
        from peep.integration.sdk import OPERATION
        if not isinstance(self.operation, str) or not OPERATION.match(self.operation):
            raise PortError("REQ_SCHEMA_INVALID", "operation is of the form area.name", details={"field": "operation"})
        if not isinstance(self.tool, str) or not re.match(r"^[a-z][a-z0-9_-]{1,39}$", self.tool):
            raise PortError("REQ_SCHEMA_INVALID", "tool is a registry key such as 'kicad'", details={"field": "tool"})
        parse_range(self.tool_version_range, "tool_version_range")
        if self.adapter_version_range is not None:
            parse_range(self.adapter_version_range, "adapter_version_range")

    def as_dict(self) -> dict[str, Any]:
        return {"operation": self.operation, "tool": self.tool, "tool_version_range": self.tool_version_range,
                "adapter_version_range": self.adapter_version_range}


@dataclass(frozen=True)
class Match:
    tool_id: UUID
    adapter_version_id: UUID
    adapter_key: str
    adapter_version: str
    tool_version: str
    lossy_fields: tuple[str, ...]


class ToolUnavailable(Exception):
    def __init__(self, tool: str, why: str) -> None:
        super().__init__(why)
        self.tool = tool


def match(c, requirement: Requirement) -> Match:
    """Resolve a requirement against the registry rows visible in ``c`` (peep_integ, tenant set)."""
    requirement.check()
    tool = c.execute("SELECT id, install_status, installed_version FROM integ.tool WHERE key = %s",
                     (requirement.tool,)).fetchone()
    if tool is None:
        raise ToolUnavailable(requirement.tool, f"tool {requirement.tool} is not registered on this install")
    tool_id, status, installed = tool
    if status != "AVAILABLE":
        raise ToolUnavailable(requirement.tool, f"tool {requirement.tool} is not installed or was not found")
    rows = c.execute("SELECT a.id, a.adapter_key, a.version, a.tool_version_range, cap.lossy_fields "
                     "FROM integ.adapter_version a JOIN integ.capability cap ON cap.adapter_version_id = a.id "
                     "WHERE a.tool_id = %s AND cap.operation = %s", (tool_id, requirement.operation)).fetchall()
    best = None
    why = [] if rows else [f"no registered adapter of {requirement.tool} declares {requirement.operation}"]
    for aid, key, version, adapter_range, lossy in rows:
        if requirement.adapter_version_range and not satisfies(version, requirement.adapter_version_range):
            why.append(f"{key}@{version} is outside the adapter range {requirement.adapter_version_range}")
            continue
        if not satisfies(installed, requirement.tool_version_range):
            why.append(f"installed {requirement.tool} {installed} is outside the required range "
                       f"{requirement.tool_version_range}")
            continue
        if not satisfies(installed, adapter_range):
            why.append(f"{key}@{version} supports {requirement.tool} {adapter_range}, installed is {installed}")
            continue
        if best is None or parse_version(version) > parse_version(best[2]):
            best = (aid, key, version, lossy)
    if best is None:
        adapter = rows[0][1] if rows else requirement.tool
        raise PortError("ADAPTER_CAPABILITY_MISSING", "; ".join(why),
                        details={"adapter": adapter, "operation": requirement.operation, "reasons": why})
    return Match(tool_id, best[0], best[1], best[2], installed, tuple(best[3]))
