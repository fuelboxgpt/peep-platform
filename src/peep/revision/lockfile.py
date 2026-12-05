"""WP2 lockfile pins, sections A and B (S1 §4.6, §6.4) — task CL-11c.

WP2 owns the lockfile tables. Other modules call these functions (WP2's in-process port) inside their own
transaction after switching to ``peep_wp2``; they never write the tables themselves. Header and hash computation
arrive with the freeze in CL-11e.
"""

from __future__ import annotations

from uuid import UUID


def pin_packages(c, tenant: UUID, revision: UUID, package_version_id: UUID) -> list[UUID]:
    """Section A: pin a package and its transitive closure of resolved dependencies (once each)."""
    rows = c.execute(
        "WITH RECURSIVE closure(id) AS (SELECT %s::uuid UNION SELECT d.resolved_package_version_id "
        "FROM wp2.package_dependency d JOIN closure ON d.package_version_id = closure.id) "
        "SELECT p.id, p.content_hash FROM closure JOIN wp2.package_version p ON p.id = closure.id ORDER BY p.id",
        (package_version_id,)).fetchall()
    for pid, content_hash in rows:
        c.execute("INSERT INTO wp2.lockfile_package_pin (tenant_id, design_revision_id, package_version_id, content_hash) "
                  "VALUES (%s,%s,%s,%s) ON CONFLICT (design_revision_id, package_version_id) DO NOTHING",
                  (tenant, revision, pid, content_hash))
    return [r[0] for r in rows]


def pin_topology(c, tenant: UUID, revision: UUID, stage_object_id: UUID, stage_path: str, topology_revision_id: UUID,
                 package_version_id: UUID, structure_hash: str, instantiated_structure_hash: str) -> None:
    """Section B: one entry per instantiated stage, with both hashes (S1 §4.6)."""
    c.execute("INSERT INTO wp2.lockfile_topology_pin (tenant_id, design_revision_id, stage_object_id, stage_path, "
              "topology_revision_id, package_version_id, structure_hash, instantiated_structure_hash) "
              "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
              (tenant, revision, stage_object_id, stage_path, topology_revision_id, package_version_id, structure_hash,
               instantiated_structure_hash))


def update_instantiated_hash(c, revision: UUID, stage_path: str, instantiated_structure_hash: str) -> None:
    """Section B follows the structure while the revision is DRAFT (binding changes it; CX-CL-11c-D-002)."""
    c.execute("UPDATE wp2.lockfile_topology_pin SET instantiated_structure_hash = %s "
              "WHERE design_revision_id = %s AND stage_path = %s", (instantiated_structure_hash, revision, stage_path))
