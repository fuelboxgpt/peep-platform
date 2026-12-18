"""MM-16.06 adapter SDK and the import-operation registry of the Q.5 file pipeline (task S6-INTEG, ADR-096).

This is the stable entry point for the other streams (S6-SCH ERC ingestion, S6-KICAD, S7-BUILD, S8-SIM, S8-VV, S8-PCB).
It imports nothing of the database or the web layer, so the sandbox worker can load it.

**Import operations (Q.5 step 2 allow-list).** Every uploaded or tool-returned file names an *operation*
(``kicad.erc_report``, ``manual_import.package`` …). The operation fixes the content types allowed (by content, never by
extension), the size and archive limits, the parser that runs in the sandbox worker and the JSON Schema of the parsed
result. A module adds its own operation once at import time::

    from peep.integration.sdk import ImportOperation, Limits, register_operation
    register_operation(ImportOperation(
        name="sim.result_csv", allowed_types=frozenset({"TEXT"}), parser="peep.simulation.parsers:result_csv",
        schema={...}, limits=Limits(max_bytes=8 << 20)))

A parser is ``def parser(data: bytes, files: dict[str, bytes] | None) -> dict`` returning ``{"summary": <small JSON
object kept on the upload record>, "result": <JSON validated against the schema>}``; ``files`` holds the checked
members of an archive (type ZIP), else None. It runs in a separate process without network, with CPU, memory, time and
output limits (``peep.integration.sandbox``), so it must use the standard library or modules importable there, and must
not open files or sockets. The schema check of the result (Q.5 step 6) runs in the same worker under the same limits.
It refuses content with ``raise ParseRefused(code, message)``; ``code`` must be a REQUEST code of
``contracts/errors/error_codes.json`` of the families UPLOAD_*, SANDBOX_*, MANUAL_IMPORT_* — any other code is recorded
as UPLOAD_PARSE_FAILED (the original code kept in the reason). The summary is at most 64 KiB of JSON. The result
reaches the API process only when the worker's reply fits in ``Limits.max_output_bytes`` (default 1 MiB); otherwise
``UploadInfo.result`` is None and the upload's ``sandbox.result_returned`` is false. **A consuming module never parses
``AcceptedFile.content`` in the API process** (untrusted bytes, LS-23): it calls ``ports.parse_sandboxed(file,
parser=...)``, which re-runs the operation's parser (or the module's own projection parser) in the sandbox worker under
the limits and returns a bounded result. An optional ``validator`` runs afterwards in the API process with the
database (``validator(conn, tenant_id, result) -> None or (code, reason)``), e.g. the N.10 manual-import checks; an
operation with a validator always needs the result, so a result over the cap is refused with SANDBOX_LIMIT_EXCEEDED.

**Adapters (N.9, MM-16.06).** An adapter wraps one external tool on this PC (owner answer A-70: no remote agents, no
job signing). Subclass ``ToolAdapter``, set ``manifest`` and implement ``discover()``; implement ``execute()`` for the
operations it runs and ``import_package()`` / ``export()`` where it converts native files. Register it with
``register_adapter``. Every file an adapter returns goes through the same Q.5 pipeline (``ExecResult.files``).
An unsupported operation fails with ADAPTER_CAPABILITY_MISSING (N.9 rule); the licence state is observed at discovery
and execution and reported, never assumed (N.9; OD-006).
"""

from __future__ import annotations

import re
import threading
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

OPERATION = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")
TYPE_NAME = re.compile(r"^[A-Z][A-Z0-9_]{1,39}$")
PARSER_REF = re.compile(r"^[A-Za-z_][\w.]*:[A-Za-z_]\w*$")
LICENCE_MODELS = frozenset({"OPEN_SOURCE", "FREEWARE", "COMMERCIAL", "UNKNOWN"})
LICENCE_STATES = frozenset({"UNKNOWN", "NOT_REQUIRED", "LICENSED", "UNLICENSED"})

#: Hard cap of one HTTP upload body (all operations); an operation's own max_bytes is at most this.
MAX_UPLOAD_BYTES = 64 << 20


class ParseRefused(Exception):
    """Raised by a parser (in the sandbox) to refuse a file with a catalogued code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


class AdapterError(Exception):
    """Raised by an adapter for an execution failure; ``code`` is catalogued (default TOOL_EXECUTION_FAILED)."""

    def __init__(self, message: str, code: str = "TOOL_EXECUTION_FAILED") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Limits:
    """Q.5 steps 4–5. Archive limits apply to a ZIP; sandbox limits to every parse."""
    max_bytes: int = 32 << 20                 # received file
    max_expanded_bytes: int = 256 << 20       # sum of the uncompressed members, nested archives included
    max_entries: int = 2000                   # members, nested archives included
    max_depth: int = 1                        # archive nesting: 1 = an archive in an archive is refused
    max_path_depth: int = 32                  # directory levels of a member name
    cpu_s: int = 10
    wall_s: float = 20.0
    memory_bytes: int = 768 << 20
    max_output_bytes: int = 1 << 20           # the worker's reply to the API process (summary + result if it fits)

    def __post_init__(self) -> None:
        ints = (self.max_bytes, self.max_expanded_bytes, self.max_entries, self.max_depth, self.max_path_depth,
                self.cpu_s, self.memory_bytes, self.max_output_bytes)
        if any(not isinstance(v, int) or isinstance(v, bool) or v < 1 for v in ints) or not self.wall_s > 0:
            raise ValueError("limits are positive integers (wall_s a positive number)")
        if self.max_bytes > MAX_UPLOAD_BYTES:
            raise ValueError(f"max_bytes is at most the upload cap {MAX_UPLOAD_BYTES}")

    def as_dict(self) -> dict[str, Any]:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


@dataclass(frozen=True)
class ImportOperation:
    name: str
    allowed_types: frozenset[str]
    parser: str                                            # "module:function", loaded in the sandbox worker
    schema: Mapping[str, Any] | None = None                # JSON Schema of the parser's "result"
    limits: Limits = field(default_factory=Limits)
    description: str = ""
    validator: Callable[[Any, Any, Any], tuple[str, str] | None] | None = None

    def __post_init__(self) -> None:
        if not OPERATION.match(self.name) or len(self.name) > 80:
            raise ValueError(f"operation {self.name!r} is not of the form area.name")
        if not self.allowed_types or not all(TYPE_NAME.match(t) for t in self.allowed_types):
            raise ValueError("allowed_types: one or more content type names such as JSON, ZIP, KICAD_SCH")
        if not PARSER_REF.match(self.parser):
            raise ValueError("parser is 'module:function'")


_lock = threading.Lock()
_operations: dict[str, ImportOperation] = {}


def register_operation(op: ImportOperation) -> ImportOperation:
    """Add an import operation. Registering the same name again with another definition is refused (stable names)."""
    with _lock:
        old = _operations.get(op.name)
        if old is not None and old != op:
            raise ValueError(f"import operation {op.name} is already registered with another definition")
        _operations[op.name] = op
    return op


def get_operation(name: str) -> ImportOperation | None:
    with _lock:
        return _operations.get(name)


def operations() -> list[ImportOperation]:
    with _lock:
        return sorted(_operations.values(), key=lambda o: o.name)


# ---------------------------------------------------------------------------------------------- adapters (N.9)
@dataclass(frozen=True)
class CapabilityManifest:
    """What an adapter version can do (N.9 "operations, tool version range, lossy fields")."""
    adapter_key: str                                       # e.g. "kicad"
    adapter_version: str                                   # semver of the adapter code, e.g. "1.0.0"
    tool_key: str                                          # registry key of the tool, e.g. "kicad"
    tool_name: str
    licence_model: str                                     # OPEN_SOURCE | FREEWARE | COMMERCIAL | UNKNOWN (declared)
    tool_version_range: str                                # tool versions this adapter supports, e.g. ">=8.0,<9"
    operations: Mapping[str, tuple[str, ...]]              # operation -> lossy fields (names of fields not kept)
    fixture: bool = False                                  # True for test doubles

    def __post_init__(self) -> None:
        if self.licence_model not in LICENCE_MODELS:
            raise ValueError(f"licence_model is one of {sorted(LICENCE_MODELS)}")
        for op in self.operations:
            if not OPERATION.match(op):
                raise ValueError(f"operation {op!r} is not of the form area.name")


@dataclass(frozen=True)
class ToolInstallation:
    """What discovery found on this PC. ``version`` None = not installed / not found (BLOCKED_TOOL_UNAVAILABLE).
    No secret values (N.9)."""
    version: str | None
    licence_status: str = "UNKNOWN"                        # observed, never assumed (N.9)

    def __post_init__(self) -> None:
        if self.licence_status not in LICENCE_STATES:
            raise ValueError(f"licence_status is one of {sorted(LICENCE_STATES)}")


@dataclass(frozen=True)
class InputFile:
    name: str
    sha256: str
    content: bytes


@dataclass(frozen=True)
class Job:
    """What the local runner gives ``execute`` (the N.9 envelope without signature: A-70)."""
    execution_id: str
    operation: str
    tool_version: str
    inputs: tuple[InputFile, ...]
    parameters: Mapping[str, Any]


@dataclass(frozen=True)
class OutputFile:
    name: str
    content: bytes
    operation: str                                         # import operation the file is checked under (Q.5)


@dataclass(frozen=True)
class ExecResult:
    files: tuple[OutputFile, ...]
    licence_status: str = "UNKNOWN"


class ToolAdapter(ABC):
    """Base class of a tool adapter (MM-16.06). Adapters never own canonical records (N.9)."""

    manifest: CapabilityManifest

    @abstractmethod
    def discover(self) -> ToolInstallation:
        """Find the tool on this PC: version and observed licence state."""

    def capabilities(self) -> Mapping[str, tuple[str, ...]]:
        """Operation -> lossy-field manifest."""
        return self.manifest.operations

    def execute(self, job: Job, workdir: str) -> ExecResult:
        """Run one operation; ``workdir`` is an empty directory removed afterwards. Raise AdapterError on failure."""
        raise AdapterError(f"adapter {self.manifest.adapter_key} does not execute {job.operation}",
                           "ADAPTER_CAPABILITY_MISSING")

    def import_package(self, operation: str, files: Mapping[str, bytes]) -> dict[str, Any]:
        """Convert native files (already through Q.5) into a neutral document; lossy fields per ``capabilities``."""
        raise AdapterError(f"adapter {self.manifest.adapter_key} does not import {operation}",
                           "ADAPTER_CAPABILITY_MISSING")

    def export(self, operation: str, document: Mapping[str, Any]) -> dict[str, bytes]:
        """Write native files from a neutral document."""
        raise AdapterError(f"adapter {self.manifest.adapter_key} does not export {operation}",
                           "ADAPTER_CAPABILITY_MISSING")


_adapters: dict[tuple[str, str], ToolAdapter] = {}


def register_adapter(adapter: ToolAdapter) -> ToolAdapter:
    m = adapter.manifest
    with _lock:
        _adapters[(m.adapter_key, m.adapter_version)] = adapter
    return adapter


def unregister_adapter(adapter_key: str, adapter_version: str) -> None:
    with _lock:
        _adapters.pop((adapter_key, adapter_version), None)


def adapters() -> list[ToolAdapter]:
    with _lock:
        return [a for _, a in sorted(_adapters.items())]


def adapter(adapter_key: str, adapter_version: str) -> ToolAdapter | None:
    with _lock:
        return _adapters.get((adapter_key, adapter_version))


class Scanner(ABC):
    """Q.5 step 3 malware-scan hook (engine TBD, R.3). ``scan`` returns (engine name, clean?)."""

    @abstractmethod
    def scan(self, data: bytes) -> tuple[str, bool]: ...
