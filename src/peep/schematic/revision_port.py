"""MOD-09's port for WP2's revision operations: copy to a child draft, serialisation into the content hash, the knowledge
references of section A and the XG-1 freeze check (task S6-SCH; I.11 "An electrical design revision is CONTENT of its
design revision and is frozen with it"; S1 §6.3 copy; LS-03).

WP2 calls these inside its own transaction under ``as_module(c, "peep_sch")``. RECORD rows (ERC results, scaffolds)
are not content: they are neither copied nor hashed (S1 §4.6 "excludes … all RECORD-kind rows").
"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from peep.db.copying import copy_registry, copy_table
from peep.db.session import as_module

#: CONTENT tables in insert order (parents first); every one carries design_revision_id
COPY_TABLES: tuple[tuple[str, str], ...] = (
    ("sch.electrical_design", "name"),
    ("sch.hier_block_def", "electrical_design_id, name"),
    ("sch.hier_block_inst", "electrical_design_id, length(instance_path), instance_path"),
    ("sch.sheet", "block_def_id, page_no"),
    ("sch.net_class", "electrical_design_id, name"),
    ("sch.power_domain", "electrical_design_id, name"),
    ("sch.net", "electrical_design_id, name"),
    ("sch.symbol_instance", "electrical_design_id, refdes, unit"),
    ("sch.pin_instance", "symbol_instance_id, pin_number"),
    ("sch.net_member", "symbol_instance_id, pin_number"),
    ("sch.no_connect", "symbol_instance_id, pin_number"),
    ("sch.isolation_boundary", "electrical_design_id, group_a, group_b"),
    ("sch.isolation_barrier", "boundary_id, symbol_instance_id"),
    ("sch.sync_snapshot", "id"),
    ("sch.eda_mapping", "electrical_design_id, eda_object_uuid"),
)
#: CONTENT tables whose rows have their own id but no registry row: they need new ids in a copy
OWN_ID_TABLES = ("sch.hier_block_def", "sch.hier_block_inst", "sch.sheet", "sch.net_class", "sch.power_domain",
                 "sch.isolation_boundary", "sch.sync_snapshot")


def own_row_ids(c, revision: UUID) -> list[UUID]:
    out: list[UUID] = []
    for t in OWN_ID_TABLES:
        out += [r[0] for r in c.execute(f"SELECT id FROM {t} WHERE design_revision_id = %s", (revision,)).fetchall()]
    return out


def copy_rows(c, tenant: UUID, source: UUID, target: UUID, id_map: dict[UUID, UUID]) -> None:
    copy_registry(c, tenant, source, target, id_map, "SCH")
    for table, order in COPY_TABLES:
        copy_table(c, table, order, source, target, id_map)


def symbol_refs(c, revision: UUID) -> set[str]:
    """Symbol definitions the revision's electrical designs use (knowledge references for section A)."""
    return {r[0] for r in c.execute("SELECT DISTINCT symbol_ref FROM sch.symbol_instance WHERE design_revision_id = %s",
                                    (revision,)).fetchall()}


def serialise(c, revision: UUID) -> list[dict[str, Any]]:
    """Every electrical design of the revision by name, every reference by name, refdes, path or key — no revision-row
    UUIDs (S1 §4.6). Component revisions by their reference (MFR:MPN#REV); the realised topology net and object by
    path; the native project artefact by its sha256 and the current sync snapshot by its two hashes (PR-S6-SCH-002).
    ``tests/db/test_s6sch_api.py::test_every_content_column_changes_the_hash`` names every column of the CONTENT tables
    as hashed (with an edit that must change the serialisation) or left out (with the reason). Empty list: no
    electrical design (the content hash then keeps its earlier value)."""
    from peep.components import pinmap as comp_pinmap
    from peep.revision import evidence as wp2_evidence

    eds = c.execute("SELECT e.id, e.name, e.assembly_ref, e.native_project_artifact_id, s.native_hash, s.canonical_hash "
                    "FROM sch.electrical_design e LEFT JOIN sch.sync_snapshot s ON s.id = e.sync_snapshot_id "
                    "WHERE e.design_revision_id = %s ORDER BY e.name", (revision,)).fetchall()
    if not eds:
        return []
    comp_ref: dict[UUID, str] = {}
    native_sha: dict[UUID, str] = {}

    def comp(cid: UUID | None) -> str | None:
        if cid is None:
            return None
        if cid not in comp_ref:
            with as_module(c, "peep_wp6"):
                comp_ref[cid] = comp_pinmap.reference(c, cid)
        return comp_ref[cid]

    out = []
    for ed, name, assembly, native_artifact, snap_native, snap_canonical in eds:
        q = (ed,)
        native = None
        if native_artifact is not None:          # PR-S6-SCH-002: which native project, by its bytes (re-hashed on read)
            if native_artifact not in native_sha:          # once per artefact and call (PR-S6-SCH-020)
                with as_module(c, "peep_wp2"):
                    native_sha[native_artifact] = wp2_evidence.read_artifact(c, native_artifact)[1]
            native = native_sha[native_artifact]
        nets = {r[0]: r[1] for r in c.execute("SELECT id, name FROM sch.net WHERE electrical_design_id = %s", q)}
        syms = {r[0]: (r[1], r[2]) for r in c.execute(
            "SELECT id, refdes, unit FROM sch.symbol_instance WHERE electrical_design_id = %s", q)}

        def rows(sql: str, q: tuple = q) -> list[list[Any]]:
            return sorted((list(r) for r in c.execute(sql, q).fetchall()),
                          key=lambda r: json.dumps(r, sort_keys=True, default=str))

        doc = {
            "name": name, "assembly_ref": assembly, "native_project_sha256": native,
            "current_sync_snapshot": None if snap_native is None else [snap_native, snap_canonical],
            "blocks": rows("SELECT name, sheet_ports FROM sch.hier_block_def WHERE electrical_design_id = %s"),
            "block_instances": rows(
                "SELECT i.instance_path, d.name, p.instance_path, i.design_object_path, i.design_object_id IS NOT NULL "
                "FROM sch.hier_block_inst i "
                "JOIN sch.hier_block_def d ON d.id = i.block_def_id LEFT JOIN sch.hier_block_inst p "
                "ON p.id = i.parent_block_inst_id WHERE i.electrical_design_id = %s"),
            "sheets": rows("SELECT d.name, s.page_no, s.title FROM sch.sheet s JOIN sch.hier_block_def d "
                           "ON d.id = s.block_def_id WHERE s.electrical_design_id = %s"),
            "net_classes": rows("SELECT name, rules FROM sch.net_class WHERE electrical_design_id = %s"),
            "power_domains": rows(
                "SELECT d.name, d.v_nom, d.voltage_class, d.isolation_group, rn.name, sn.name FROM sch.power_domain d "
                "LEFT JOIN sch.net rn ON rn.id = d.reference_net_id LEFT JOIN sch.net sn ON sn.id = d.supply_net_id "
                "WHERE d.electrical_design_id = %s"),
            "nets": rows("SELECT n.name, nc.name, pd.name, n.topology_net_path, n.topology_net_id IS NOT NULL "
                         "FROM sch.net n LEFT JOIN sch.net_class nc ON nc.id = n.net_class_id "
                         "LEFT JOIN sch.power_domain pd ON pd.id = n.power_domain_id WHERE n.electrical_design_id = %s"),
            "symbols": sorted(([refdes, unit, ref, comp(cid), dnp, opath, oid_set, blk] for refdes, unit, ref, cid, dnp, opath,
                               oid_set, blk in c.execute(
                "SELECT s.refdes, s.unit, s.symbol_ref, s.component_revision_id, s.dnp, s.design_object_path, "
                "s.design_object_id IS NOT NULL, b.instance_path FROM sch.symbol_instance s LEFT JOIN sch.hier_block_inst b "
                "ON b.id = s.block_inst_id WHERE s.electrical_design_id = %s", q).fetchall()),
                key=lambda r: json.dumps(r, sort_keys=True, default=str)),
            "pins": sorted(([*syms[sid], num, pname, et, role, term] for sid, num, pname, et, role, term in c.execute(
                "SELECT symbol_instance_id, pin_number, pin_name, electrical_type, functional_role, topology_terminal "
                "FROM sch.pin_instance WHERE electrical_design_id = %s", q).fetchall()),
                key=lambda r: json.dumps(r, sort_keys=True, default=str)),
            "members": sorted(([nets[nid], *syms[sid], num] for nid, sid, num in c.execute(
                "SELECT net_id, symbol_instance_id, pin_number FROM sch.net_member WHERE electrical_design_id = %s",
                q).fetchall()), key=lambda r: json.dumps(r, sort_keys=True, default=str)),
            "no_connects": sorted(([*syms[sid], num, reason] for sid, num, reason in c.execute(
                "SELECT symbol_instance_id, pin_number, reason FROM sch.no_connect WHERE electrical_design_id = %s",
                q).fetchall()), key=lambda r: json.dumps(r, sort_keys=True, default=str)),
            "isolation_boundaries": rows(
                "SELECT b.group_a, b.group_b, b.required_insulation, b.working_voltage, "
                "coalesce((SELECT array_agg(s.refdes || '/' || s.unit ORDER BY s.refdes, s.unit) FROM sch.isolation_barrier x "
                "JOIN sch.symbol_instance s ON s.id = x.symbol_instance_id WHERE x.boundary_id = b.id), '{}') "
                "FROM sch.isolation_boundary b WHERE b.electrical_design_id = %s"),
            "sync_snapshots": rows("SELECT native_hash, canonical_hash FROM sch.sync_snapshot WHERE electrical_design_id = %s"),
            "eda_mappings": rows("SELECT m.eda_object_uuid, m.eda_kind, m.eda_name, e.kind, coalesce("
                                 "(SELECT n.name FROM sch.net n WHERE n.id = m.peep_entity_id), "
                                 "(SELECT s.refdes || '/' || s.unit FROM sch.symbol_instance s WHERE s.id = m.peep_entity_id), "
                                 "(SELECT x.name FROM sch.electrical_design x WHERE x.id = m.peep_entity_id)) "
                                 "FROM sch.eda_mapping m JOIN platform.entity e ON e.id = m.peep_entity_id "
                                 "WHERE m.electrical_design_id = %s"),
        }
        out.append(doc)
    return out


def xg1_findings(c, revision: UUID) -> tuple[bool, list[str]]:
    from peep.schematic.checks import xg1_findings as xg1
    return xg1(c, revision)
