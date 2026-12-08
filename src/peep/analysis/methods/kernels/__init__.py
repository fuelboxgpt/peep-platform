"""Frozen method kernels: one self-contained file per method version (S2-METH, review PR-S2METH-001).

A kernel file imports only the Python standard library, so its SHA-256 covers everything that runs. A file is never
edited once a package names it: a changed kernel is a new method version in a new file (``<method>_v<x>_<y>_<z>.py``).
The test ``test_frozen_kernels_match_every_shipped_manifest`` fails if a shipped kernel file changes.
"""
