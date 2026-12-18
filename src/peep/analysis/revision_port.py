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
    resolved methods whose frozen kernel file no longer has the pinned hash (review PR-S2METH-001), an undeclared
    dependency cycle between resolved methods and two methods that produce the same binding (S3-PLAN, D.11.2), and a
    resolved method that declares an applicability expression, which is not evaluated yet (PR-S3PLAN-004)."""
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
    from peep.analysis import planner, runs
    out += [f"{b}: {m}: {runs.APPLICABILITY_TEXT}" for b, _, m, man in runs._resolutions(c, revision)
            if runs.applicability_not_evaluated(man)]                         # PR-S3PLAN-004
    p = planner.plan(planner.nodes_of(runs._resolutions(c, revision)))
    if p.cycles:                                     # D.11.2: an undeclared cycle cannot be run, so not frozen either
        out.append(runs.cycle_refusal(p).message.replace("Nothing was run. ", "") + " (DEPENDENCY_CYCLE)")
    out += [f"{b} is an output of {' and '.join(ks)}; one binding has one producing method (DUPLICATE_QUANTITY_BINDING)"
            for b, ks in p.conflicts]
    from peep.analysis import rule_instances  # OBJECT-scoped topology rule instances (S3-COMP, P-16)
    out += rule_instances.findings(c, revision)
    return out


def serialise_rule_instances(c, revision: UUID) -> list[dict[str, Any]]:
    from peep.analysis.rule_instances import serialise as ser
    return ser(c, revision)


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


def method_pin_findings(c, revision: UUID, pins: dict[str, tuple[UUID, str]]) -> list[str]:
    """Verification of lockfile section C before a replay (AIB §7.2 item 3 "method … hashes"; PR-S2REL-001).

    ``pins``: binding key -> (method version id, pinned method_hash) from WP2's section C. Every pinned method's stored
    manifest must still give the pinned hash and its registered hash, and the plan's resolutions must name exactly the
    pinned method versions (the replay runs the methods the resolutions name)."""
    from peep.analysis.methods.catalogue import method_hash
    out: list[str] = []
    rows = {r[0]: r[1:] for r in c.execute(
        "SELECT id, method_key, semver, method_hash, manifest FROM wp5.method_version WHERE id = ANY(%s)",
        ([mv for mv, _ in pins.values()],)).fetchall()}
    for bk, (mv, pin_h) in sorted(pins.items()):
        if mv not in rows:
            out.append(f"method {bk}: the pinned method version does not exist")
            continue
        key, ver, reg_h, manifest = rows[mv]
        h = method_hash(manifest)
        if h != pin_h.strip() or h != reg_h.strip():
            out.append(f"method {bk} ({key}@{ver}): the stored manifest no longer gives the pinned method_hash")
    used = {f"{sp}::{k}": mv for sp, k, mv in c.execute(
        "SELECT r.stage_path, r.analysis_key, m.method_version_id FROM wp5.analysis_request r JOIN wp5.method_resolution m "
        "ON m.analysis_request_id = r.id WHERE r.design_revision_id = %s", (revision,)).fetchall()}
    if used != {bk: mv for bk, (mv, _) in pins.items()}:
        out.append("the plan's method resolutions differ from lockfile section C")
    return out


def drop_stale_cache(c, revision: UUID) -> int:
    """WP5's port for WP2's freeze (PR-S3IMP-002): delete the revision's ``wp5.stale_index`` rows in the freeze
    transaction, while the revision is still IN_REVIEW (the cache guard refuses changes once FROZEN). A frozen revision
    is never staled (P.2 ST-8), so it keeps no cache rows. Returns the number of rows deleted. Call as ``peep_wp5``."""
    return c.execute("DELETE FROM wp5.stale_index WHERE design_revision_id = %s", (revision,)).rowcount


def latest_output(c, revision: UUID, binding_key: str, output: str, context_key: str) -> dict[str, Any] | None:
    """The stored value of one method output in the revision's newest finished run (S6-BOM: a FORMULA_REF quantity,
    H.8): {"value", "unit", "status", "run_id", "definition"}, or None when no such output exists. A FAILED run is
    skipped. Call as ``peep_wp5``."""
    r = c.execute(
        "SELECT o.value, o.unit, o.status, o.run_id, o.definition FROM wp5.run_output o JOIN wp5.calculation_run r "
        "ON r.id = o.run_id WHERE o.design_revision_id = %s AND o.binding_key = %s AND o.output = %s "
        "AND o.context_key = %s AND r.status <> 'FAILED' ORDER BY r.completed_at DESC, r.id DESC LIMIT 1",
        (revision, binding_key, output, context_key)).fetchone()
    return None if r is None else {"value": r[0], "unit": r[1], "status": r[2], "run_id": r[3], "definition": r[4]}
