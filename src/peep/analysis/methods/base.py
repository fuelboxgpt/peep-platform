"""Kernel binding and result type (S2-METH; review PR-S2METH-001, -010).

A method manifest names its kernel as ``peep.analysis.methods.kernels.<file>:compute`` and pins the SHA-256 of that
file's bytes. Kernel files are frozen and import only the standard library, so the hash covers everything that runs.
``verify_kernel`` re-checks the pin; it runs when a package loads, when a revision is frozen (P1) and, from S2-RUN on,
before a kernel runs.

Status per context (D.11.3, Part G item 10): ``OK`` (value computed), ``UNKNOWN_INPUT`` (a required input is UNKNOWN;
never defaulted), ``INVALID_INPUT``, ``PARAM_RANGE_VIOLATION``, ``MODEL_NOT_APPLICABLE``, an upstream status passed
through.
"""

from __future__ import annotations

import ast
import hashlib
import importlib
import importlib.util
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

STATUS_OK = "OK"
_DYNAMIC = frozenset({"importlib", "__import__", "exec", "eval", "compile"})
ENTRY = re.compile(r"^peep\.analysis\.methods\.kernels\.[a-z][a-z0-9_]*:compute$")


@dataclass(frozen=True)
class KernelResult:
    outputs: dict[str, tuple[float | None, ...]]      # one value per context; None where no value was computed
    status: tuple[str, ...]                           # one status per context
    notes: tuple[str, ...] = field(default_factory=tuple)


class KernelError(Exception):
    """The entry is not a frozen kernel, cannot be found, or its file does not match the pinned hash."""


def _file(entry: str) -> Path:
    if not ENTRY.match(entry):
        raise KernelError(f"{entry!r} is not a frozen kernel entry (peep.analysis.methods.kernels.<file>:compute)")
    spec = importlib.util.find_spec(entry.split(":", 1)[0])
    if spec is None or spec.origin is None:
        raise KernelError(f"kernel module of {entry!r} not found")
    return Path(spec.origin)


def source_sha256(entry: str) -> str:
    """SHA-256 of the kernel file's bytes."""
    return hashlib.sha256(_file(entry).read_bytes()).hexdigest()


def foreign_imports(path: Path) -> list[str]:
    """Imports of a kernel file that are not standard-library modules (relative imports included): a kernel may import
    only the standard library, so its file hash covers everything that runs (review PR-S2METH-014)."""
    bad = []
    for node in ast.walk(ast.parse(path.read_bytes())):
        if isinstance(node, ast.Import):
            bad += [a.name for a in node.names if a.name.split(".")[0] not in sys.stdlib_module_names]
        elif isinstance(node, ast.ImportFrom) and (
                node.level or (node.module or "").split(".")[0] not in sys.stdlib_module_names):
            bad.append("." * node.level + (node.module or ""))
        elif isinstance(node, ast.Name) and node.id in _DYNAMIC:        # dynamic loading (review PR-S2METH-016)
            bad.append(node.id)
        elif isinstance(node, ast.alias) and node.name.split(".")[0] in _DYNAMIC:
            bad.append(node.name)
    return bad


def verify_kernel(implementation: Mapping[str, str]) -> str | None:
    """None when the manifest's kernel exists, imports only the standard library and has the pinned hash."""
    try:
        actual = source_sha256(implementation["entry"])
        bad = foreign_imports(_file(implementation["entry"]))
    except (KernelError, OSError, ImportError, ValueError, SyntaxError) as e:
        return str(e)
    if bad:
        return f"kernel file of {implementation['entry']} imports non-standard-library modules {bad}"
    if actual != implementation["source_sha256"]:
        return f"kernel file of {implementation['entry']} changed (sha256 {actual}, pinned {implementation['source_sha256']})"
    return None


def resolve_entry(entry: str) -> Callable[[Mapping[str, Sequence[Any]]], KernelResult]:
    _file(entry)
    module, fn = entry.split(":", 1)
    compute = getattr(importlib.import_module(module), fn)

    def run(inputs: Mapping[str, Sequence[Any]]) -> KernelResult:
        # ``(outputs, status)``, or ``(outputs, status, notes)`` with one note (or None) per context (S3-LOSS: why a
        # context is OUT_OF_MODEL_RANGE); notes enter the run's findings, never a hash
        res = compute(inputs)
        notes = tuple(n or "" for n in res[2]) if len(res) > 2 else ()
        return KernelResult(outputs=dict(res[0]), status=tuple(res[1]), notes=notes)
    return run
