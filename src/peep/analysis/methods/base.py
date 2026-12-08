"""Shared kernel result type and helpers (S2-METH).

Status per context (D.11.3, Part G item 10): ``OK`` (value computed), ``UNKNOWN_INPUT`` (a required input is UNKNOWN;
never defaulted), ``INVALID_INPUT`` (NaN or infinite), ``PARAM_RANGE_VIOLATION``, ``MODEL_NOT_APPLICABLE``, an
upstream status passed through, and ``OUT_OF_MODEL_RANGE`` (value kept but flagged, never clamped).
"""

from __future__ import annotations

import hashlib
import importlib
import inspect
from dataclasses import dataclass, field
from typing import Any

STATUS_OK = "OK"


@dataclass(frozen=True)
class KernelResult:
    outputs: dict[str, tuple[float | None, ...]]      # one value per context; None where no value was computed
    status: tuple[str, ...]                           # one status per context
    notes: tuple[str, ...] = field(default_factory=tuple)


def source_sha256(entry: str) -> str:
    """SHA-256 of the source file of the module named in an ``implementation.entry`` (``module:function``)."""
    module = importlib.import_module(entry.split(":", 1)[0])
    return hashlib.sha256(inspect.getsource(module).encode("utf-8")).hexdigest()


def resolve_entry(entry: str):
    module, fn = entry.split(":", 1)
    return getattr(importlib.import_module(module), fn)


def n_contexts(inputs: dict[str, Any]) -> int:
    lengths = {len(v) for v in inputs.values()}
    if len(lengths) != 1:
        raise ValueError("every input needs one value per context")
    return lengths.pop()
