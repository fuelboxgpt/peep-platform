"""WP5's port for WP2's revision operations: copy, serialisation and freeze check of the analysis plan (S2-METH)
and of the requirement allocations with their constraint instances (S2-RUN-a).

WP2 calls these inside its own transaction under ``as_module(c, "peep_wp5")``. They are the only code that reads or
writes WP5's revision tables on WP2's behalf (CLAUDE.md module ownership).
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from peep.analysis.methods.base import verify_kernel
from peep.db.copying import copy_registry, copy_table

COPY_TABLES: tuple[tuple[str, str], ...] = (
    ("wp5.analysis_request", "id"),
    ("wp5.method_resolution", "id"),
    ("req.requirement_allocation", "id"),      # S2-RUN-a: after WP2's requirements (FK)
    ("wp5.constraint_instance", "id"),
)


def copy_rows(c, tenant: UUID, source: UUID, target: UUID, id_map: dict[UUID, UUID]) -> None:
    copy_registry(c, tenant, source, target, id_map, "WP5")
    for table, order in COPY_TABLES:
        copy_table(c, table, order, source, target, id_map)


def serialise_allocations(c, revision: UUID) -> list[dict[str, Any]]:
    from peep.analysis.allocations import serialise as ser
    return ser(c, revision)


def allocation_findings(c, revision: UUID) -> tuple[list[str], list[str]]:
    from peep.analysis.allocations import allocation_findings as af
    return af(c, revision)


def serialise(c, revision: UUID) -> dict[str, Any]:
    """The plan by stage path and analysis key, with the resolved method (no revision-row UUIDs)."""
    rows = c.execute(
        "SELECT r.stage_path, r.analysis_key, v.method_key, v.semver, m.resolution_mode, m.candidate_set_hash "
        "FROM wp5.analysis_request r LEFT JOIN wp5.method_resolution m ON m.analysis_request_id = r.id "
        "LEFT JOIN wp5.method_version v ON v.id = m.method_version_id WHERE r.design_revision_id = %s "
        "ORDER BY r.stage_path, r.analysis_key", (revision,)).fetchall()
    return {"analysis_plan": [
        {"stage_path": sp, "analysis": key,
         "method": None if mk is None else f"{mk}@{mv}", "resolution_mode": mode,
         "candidate_set_hash": None if h is None else h.strip()}
        for sp, key, mk, mv, mode, h in rows]}


def plan_findings(c, revision: UUID) -> list[str]:
    """Freeze findings of the plan: analyses without a method resolution (METHOD_BINDING_UNRESOLVED; D.11.1, N-11),
    and resolved methods whose frozen kernel file no longer has the pinned hash (review PR-S2METH-001)."""
    out = [f"{sp}::{key} has no method resolution (METHOD_BINDING_UNRESOLVED)" for sp, key in c.execute(
        "SELECT r.stage_path, r.analysis_key FROM wp5.analysis_request r LEFT JOIN wp5.method_resolution m "
        "ON m.analysis_request_id = r.id WHERE r.design_revision_id = %s AND m.id IS NULL "
        "ORDER BY r.stage_path, r.analysis_key", (revision,)).fetchall()]
    for sp, key, manifest in c.execute(
            "SELECT r.stage_path, r.analysis_key, v.manifest FROM wp5.analysis_request r JOIN wp5.method_resolution m "
            "ON m.analysis_request_id = r.id JOIN wp5.method_version v ON v.id = m.method_version_id "
            "WHERE r.design_revision_id = %s ORDER BY r.stage_path, r.analysis_key", (revision,)).fetchall():
        problem = verify_kernel(manifest["implementation"])
        if problem:
            out.append(f"{sp}::{key}: {problem}")
    return out


def resolutions(c, revision: UUID) -> dict[str, UUID]:
    """binding key -> method resolution id (WP2 compares this with section C at freeze)."""
    return {f"{sp}::{key}": mid for sp, key, mid in c.execute(
        "SELECT r.stage_path, r.analysis_key, m.id FROM wp5.analysis_request r JOIN wp5.method_resolution m "
        "ON m.analysis_request_id = r.id WHERE r.design_revision_id = %s", (revision,)).fetchall()}


def unpublished_methods(c, revision: UUID) -> list[str]:
    """Resolved methods that are not PUBLISHED: DRAFT methods serve WORKING freezes, a RELEASE needs PUBLISHED
    (S2M-N-05, DR-056; checked by WP2's RELEASE P1, S2-REL)."""
    return [f"{sp}::{key}: method {mk}@{mv} is {st}; a RELEASE freeze needs PUBLISHED methods (DR-056)"
            for sp, key, mk, mv, st in c.execute(
                "SELECT r.stage_path, r.analysis_key, v.method_key, v.semver, v.status FROM wp5.analysis_request r "
                "JOIN wp5.method_resolution m ON m.analysis_request_id = r.id JOIN wp5.method_version v "
                "ON v.id = m.method_version_id WHERE r.design_revision_id = %s AND v.status <> 'PUBLISHED' "
                "ORDER BY r.stage_path, r.analysis_key", (revision,)).fetchall()]
