"""MOD-06 method kernels: the frozen implementations named by METHOD packages (Part D D.3; S2-METH).

A kernel is a pure function over arrays (one entry per operating context) that returns its outputs and a status per
context. It never reads the database, files, the network or the clock; the method manifest binds it by entry and
file SHA-256 (``base.verify_kernel``).
"""

from .base import STATUS_OK, KernelError, KernelResult, resolve_entry, source_sha256, verify_kernel

__all__ = ["STATUS_OK", "KernelError", "KernelResult", "resolve_entry", "source_sha256", "verify_kernel"]
