"""Port error type (S1 §7.1): {code, message, element_path?, details}.

Codes are stable strings from ``contracts/errors/error_codes.json``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(eq=False)
class PortError(Exception):
    """Not frozen: Python sets ``__traceback__`` on exceptions as they propagate (for example through a
    context manager), which a frozen dataclass forbids (found in CL-11b, self-finding CL-11b-001)."""

    code: str
    message: str
    element_path: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"
