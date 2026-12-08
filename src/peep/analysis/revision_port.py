"""WP5's port for WP2's revision operations: copy, serialisation and freeze check of the analysis plan (S2-METH).

WP2 calls these inside its own transaction under ``as_module(c, "peep_wp5")``. They are the only code that reads or
writes WP5's revision tables on WP2's behalf (CLAUDE.md module ownership).
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from peep.db.copying import copy_registry, copy_table

COPY_TABLES: tuple[tuple[str, str], ...] = (
    ("wp5.analysis_request", "id"),
    ("wp5.method_resolution", "id"),
)


def copy_rows(c, tenant: UUID, source: UUID, target: UUID, id_map: dict[UUID, UUID]) -> None:
    copy_registry(c, tenant, source, target, id_map, "WP5")
    for table, order in COPY_TABLES:
        copy_table(c, table, order, source, target, id_map)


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
    """Analyses of the plan that have no method resolution: METHOD_BINDING_UNRESOLVED at freeze (D.11.1; N-11)."""
    return [f"{sp}::{key} has no method resolution (METHOD_BINDING_UNRESOLVED)" for sp, key in c.execute(
        "SELECT r.stage_path, r.analysis_key FROM wp5.analysis_request r LEFT JOIN wp5.method_resolution m "
        "ON m.analysis_request_id = r.id WHERE r.design_revision_id = %s AND m.id IS NULL "
        "ORDER BY r.stage_path, r.analysis_key", (revision,)).fetchall()]


def resolutions(c, revision: UUID) -> dict[str, UUID]:
    """binding key -> method resolution id (WP2 compares this with section C at freeze)."""
    return {f"{sp}::{key}": mid for sp, key, mid in c.execute(
        "SELECT r.stage_path, r.analysis_key, m.id FROM wp5.analysis_request r JOIN wp5.method_resolution m "
        "ON m.analysis_request_id = r.id WHERE r.design_revision_id = %s", (revision,)).fetchall()}
