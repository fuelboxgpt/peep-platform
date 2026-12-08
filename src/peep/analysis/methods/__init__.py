"""MOD-06 method kernels: the in-repo implementations named by METHOD packages (Part D D.3; S2-METH).

A kernel is a pure function over arrays (one entry per operating context) that returns its outputs and a status per
context. It never reads the database, files, the network or the clock; the method manifest binds it by module path
and source SHA-256.
"""

from .base import STATUS_OK, KernelResult, source_sha256

__all__ = ["STATUS_OK", "KernelResult", "source_sha256"]
