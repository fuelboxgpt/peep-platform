"""WP2 lockfile: pins (sections A and B, CL-11c; C, S2-METH), header and lockfile_hash (CL-11e) — S1 §4.6, §6.4.

WP2 owns the lockfile tables. Other modules call these functions (WP2's in-process port) inside their own
transaction after switching to ``peep_wp2``; they never write the tables themselves.

lockfile_hash (SRC Rev 1.1 §7.2): SHA-256 over canonical JSON of all sections except the hash itself. The header
fields other than the hash are part of the hashed text. Section C follows GC-01 (APPROVED): exactly the method
resolutions of the analysis plan, empty while the plan is empty; the plan is the engineer's explicit list (DR-055
item 3) and WP5 pins its resolutions through ``pin_method`` / ``unpin_method``. D (S3-COMP, DR-066; I-10) holds one
pin per component assignment — the assigned path, the component revision reference ``mfr:MPN#spec_revision``, the
multiplicity and the component revision's content hash — written by WP4A's assignment service through
``pin_component`` / ``unpin_component``; it is empty without assignments, so older lockfiles keep their hash. Section E (runtime pins, OD-06 APPROVED by DR-062) is written with the header at submit by
``peep.revision.runtime``; a lockfile with E is ``peep-lockfile/0.2``. Lockfiles generated before DR-062 are
``peep-lockfile/0.1`` without E and keep their hash: the hash covers E only when E is present.

Compliance pin (PH-05 amendment A1, ADR-092 §2.1; WP-05-001-CORE): ``write_header`` writes ``peep-lockfile/0.3`` with
``header.compliance_profile`` and ``header.asil_level`` (null exactly in GENERAL_PE) when the revision has both values
(taken from the variant when the draft was created, or set by an APPROVER), and ``peep-lockfile/0.2`` without a pin
while they are UNKNOWN (a revision created before migration 0029 and not set yet; OWNER-ANSWERS-R1 A-21). Nothing is
defaulted into the hashed header.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from peep import __version__
from peep.shared.canonical import sha256_hex

LOCKFILE_SCHEMA = "peep-lockfile/0.3"          # with section E and the compliance pin (ADR-092)
UNPINNED_SCHEMA = "peep-lockfile/0.2"          # with section E, no pin: the revision's profile is UNKNOWN (A-21)
WITH_E = ("peep-lockfile/0.2", "peep-lockfile/0.3")   # 0.1 = before DR-062, no E
GENERATOR_VERSION = f"peep {__version__}"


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


def topology_pins(c, revision: UUID) -> list[tuple[str, UUID]]:
    """Section B as (stage path, topology revision id), for WP5's analysis plan (S2-METH)."""
    return [(r[0], r[1]) for r in c.execute(
        "SELECT stage_path, topology_revision_id FROM wp2.lockfile_topology_pin WHERE design_revision_id = %s "
        "ORDER BY stage_path", (revision,)).fetchall()]


def pinned_package_ids(c, revision: UUID) -> set[UUID]:
    """Section A as package-version ids, for WP5's definition lookups (S2-RUN-a, PR-S2RUNA-005)."""
    return {r[0] for r in c.execute("SELECT package_version_id FROM wp2.lockfile_package_pin WHERE design_revision_id = %s",
                                    (revision,)).fetchall()}


def pin_method(c, tenant: UUID, revision: UUID, method_resolution_id: UUID, binding_key: str, method_version_id: UUID,
               package_version_id: UUID, method_hash: str, resolution_mode: str) -> None:
    """Section C: one entry per resolved analysis of the plan; the method package (and its closure) goes into A first."""
    pin_packages(c, tenant, revision, package_version_id)
    c.execute("DELETE FROM wp2.lockfile_method_pin WHERE design_revision_id = %s AND binding_key = %s",
              (revision, binding_key))
    c.execute("INSERT INTO wp2.lockfile_method_pin (tenant_id, design_revision_id, method_resolution_id, binding_key, "
              "method_version_id, package_version_id, method_hash, resolution_mode) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
              (tenant, revision, method_resolution_id, binding_key, method_version_id, package_version_id, method_hash,
               resolution_mode))


def unpin_method(c, revision: UUID, binding_key: str) -> None:
    c.execute("DELETE FROM wp2.lockfile_method_pin WHERE design_revision_id = %s AND binding_key = %s",
              (revision, binding_key))


def method_pins(c, revision: UUID) -> dict[str, UUID]:
    """binding key -> method resolution id of every section C pin (for WP2's freeze check)."""
    return {r[0]: r[1] for r in c.execute(
        "SELECT binding_key, method_resolution_id FROM wp2.lockfile_method_pin WHERE design_revision_id = %s",
        (revision,)).fetchall()}


def pin_component(c, tenant: UUID, revision: UUID, path: str, component_revision_id: UUID, multiplicity: int,
                  content_hash: str, package_version_ids: list[UUID] | tuple[UUID, ...] = ()) -> None:
    """Section D: the pin of one assignment (replaced when the path is re-assigned). The PARAMETER packages whose
    read-through definitions the assignment uses go into section A first (S3-COMP, DR-066)."""
    for pid in package_version_ids:
        pin_packages(c, tenant, revision, pid)
    c.execute("DELETE FROM wp2.lockfile_component_pin WHERE design_revision_id = %s AND assignment_path = %s",
              (revision, path))
    c.execute("INSERT INTO wp2.lockfile_component_pin (tenant_id, design_revision_id, assignment_path, "
              "component_revision_id, multiplicity, content_hash) VALUES (%s,%s,%s,%s,%s,%s)",
              (tenant, revision, path, component_revision_id, multiplicity, content_hash))


def unpin_component(c, revision: UUID, path: str) -> None:
    c.execute("DELETE FROM wp2.lockfile_component_pin WHERE design_revision_id = %s AND assignment_path = %s",
              (revision, path))


def component_pins(c, revision: UUID) -> list[tuple[str, UUID, int, str]]:
    """Section D as (assignment path, component revision id, multiplicity, content hash), by path."""
    return [(r[0], r[1], r[2], r[3].strip()) for r in c.execute(
        "SELECT assignment_path, component_revision_id, multiplicity, content_hash FROM wp2.lockfile_component_pin "
        "WHERE design_revision_id = %s ORDER BY assignment_path", (revision,)).fetchall()]


def section_d(c, revision: UUID) -> list[dict[str, Any]]:
    """Section D in the shape of contracts/schemas/domain/lockfile.schema.json (references from MOD-07's port)."""
    pins = component_pins(c, revision)
    if not pins:
        return []
    from peep.components import ports as comp_port
    from peep.db.session import as_module
    from peep.shared.errors import PortError
    out = []
    missing = []
    with as_module(c, "peep_wp6"):
        for path, rid, n, h in pins:
            try:
                ref = comp_port.pinnable(c, rid).reference
            except PortError as e:                  # gone or unreadable: an integrity failure, never a 404 (PR-S3COMP-003)
                if e.code != "RESOURCE_NOT_FOUND":
                    raise
                missing.append(f"section D {path}: pinned component revision {rid} no longer exists (content hash {h})")
                continue
            out.append({"assignment_path": path, "component_revision": ref, "multiplicity": n, "content_hash": h})
    if missing:
        raise PortError("LOCKFILE_INTEGRITY_FAILURE", "; ".join(missing),
                        details={"revision": str(revision), "mismatches": missing})
    return out


def update_instantiated_hash(c, revision: UUID, stage_path: str, instantiated_structure_hash: str) -> None:
    """Section B follows the structure while the revision is DRAFT (binding changes it; CX-CL-11c-D-002)."""
    c.execute("UPDATE wp2.lockfile_topology_pin SET instantiated_structure_hash = %s "
              "WHERE design_revision_id = %s AND stage_path = %s", (instantiated_structure_hash, revision, stage_path))


# ------------------------------------------------------------------------------------------- header (CL-11e R-03)
def referenced_packages(c, revision: UUID) -> set[UUID]:
    """Packages the revision's content references, from the owners' ports (PR-S1-004). Call as ``peep_wp2``."""
    from peep.db.session import as_module
    from peep.design_model import revision_port as wp4a_port
    from peep.parameters import revision_port as wp3_port
    with as_module(c, "peep_wp4a"):
        refs = wp4a_port.referenced_packages(c, revision)
    with as_module(c, "peep_wp3"):
        refs |= wp3_port.referenced_packages(c, revision)
    # the parameter definitions the rules and allocations read, in the version a draft is to use: pinned at submit,
    # and P1 refuses a freeze while one is missing (PR-S2ST-013)
    from peep.analysis import allocations as wp5_alloc
    with as_module(c, "peep_wp5"):
        refs |= wp5_alloc.referenced_packages(c, revision)
    # S6-SCH: the symbol libraries the electrical designs use (SYMBOL_LIBRARY knowledge, MM-09.02)
    from peep.knowledge import symbol_library as symlib
    from peep.schematic import revision_port as sch_port
    with as_module(c, "peep_sch"):
        sym_refs = sch_port.symbol_refs(c, revision)
    refs |= {symlib.symbol_definition(c, r).package_version_id for r in sorted(sym_refs)}
    return refs


def pin_referenced_packages(c, tenant: UUID, revision: UUID) -> None:
    """Section A covers every package the revision's content references (P1 "every knowledge reference resolves").

    Topology packages are pinned at instantiation; this adds the packages of every object type in the structure (the
    system root's package included) and of every parameter definition used, each with its dependency closure.
    """
    for pid in sorted(referenced_packages(c, revision)):
        pin_packages(c, tenant, revision, pid)


def _iso(ts: datetime) -> str:
    return ts.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def sections(c, revision: UUID) -> dict[str, Any]:
    """Sections A–D as stored (sorted, no UUIDs), in the shape of contracts/schemas/domain/lockfile.schema.json."""
    pins = c.execute(
        "SELECT p.id, p.package_id, p.version, l.content_hash, p.package_type FROM wp2.lockfile_package_pin l "
        "JOIN wp2.package_version p ON p.id = l.package_version_id WHERE l.design_revision_id = %s", (revision,)).fetchall()
    deps: dict[UUID, list[dict[str, str]]] = {}
    for pid, dep_id, dep_ver in c.execute(
            "SELECT d.package_version_id, r.package_id, r.version FROM wp2.package_dependency d "
            "JOIN wp2.package_version r ON r.id = d.resolved_package_version_id WHERE d.package_version_id = ANY(%s)",
            ([p[0] for p in pins],)).fetchall():
        deps.setdefault(pid, []).append({"package_id": dep_id, "semver": dep_ver})
    a = sorted(({"package_id": pkg, "version": ver, "content_hash": h.strip(), "package_type": ptype,
                 "depends_on": sorted(deps.get(pid, []), key=lambda d: (d["package_id"], d["semver"]))}
                for pid, pkg, ver, h, ptype in pins), key=lambda x: (x["package_id"], x["version"]))
    b = [{"stage_path": sp, "topology_package": {"package_id": pkg, "semver": ver},
          "topology_revision": f"{dkey}/{vkey}@{sem}", "structure_hash": sh.strip(),
          "instantiated_structure_hash": ih.strip()}
         for sp, pkg, ver, dkey, vkey, sem, sh, ih in c.execute(
            "SELECT t.stage_path, p.package_id, p.version, d.key, v.variant_key, r.semver, t.structure_hash, "
            "t.instantiated_structure_hash FROM wp2.lockfile_topology_pin t JOIN wp2.package_version p ON p.id = t.package_version_id "
            "JOIN wp4a.topology_revision r ON r.id = t.topology_revision_id JOIN wp4a.topology_variant v ON v.id = r.variant_id "
            "JOIN wp4a.topology_definition d ON d.id = v.definition_id WHERE t.design_revision_id = %s ORDER BY t.stage_path",
            (revision,)).fetchall()]
    c_ = [{"binding_key": bk, "method": f"{mk}@{mv}", "method_hash": mh.strip(),
           "method_package": {"package_id": pkg, "semver": ver}, "resolution_mode": mode}
          for bk, mk, mv, mh, pkg, ver, mode in c.execute(
            "SELECT m.binding_key, v.method_key, v.semver, m.method_hash, p.package_id, p.version, m.resolution_mode "
            "FROM wp2.lockfile_method_pin m JOIN wp5.method_version v ON v.id = m.method_version_id "
            "JOIN wp2.package_version p ON p.id = m.package_version_id WHERE m.design_revision_id = %s "
            "ORDER BY m.binding_key", (revision,)).fetchall()]
    return {"A": a, "B": b, "C": c_, "D": section_d(c, revision)}


def lockfile_hash(header: dict[str, Any], body: dict[str, Any]) -> str:
    """SHA-256 of canonical JSON of the header (without lockfile_hash) and the sections in ``body`` (A–D, and E when the
    lockfile has one; C since S2-METH)."""
    head = {k: v for k, v in header.items() if k != "lockfile_hash"}
    return sha256_hex({"header": head, **body})


def body(doc: dict[str, Any]) -> dict[str, Any]:
    """The hashed sections of a lockfile document: A–D, plus E when present (DR-062)."""
    return {k: doc[k] for k in ("A", "B", "C", "D", "E") if k in doc}


def write_header(c, tenant: UUID, revision: UUID) -> dict[str, Any]:
    """(Re)generate the header of a DRAFT revision: refresh section A, pin the runtime (section E, DR-062), compute and
    store lockfile_hash."""
    from peep.revision import runtime
    pin_referenced_packages(c, tenant, revision)
    c.execute("DELETE FROM wp2.lockfile WHERE design_revision_id = %s", (revision,))      # cascades to section E
    profile, level = own_profile(c, revision)
    schema = LOCKFILE_SCHEMA if profile is not None else UNPINNED_SCHEMA
    generated_at = c.execute("SELECT date_trunc('microseconds', clock_timestamp())").fetchone()[0]
    header = {"lockfile_schema": schema, "design_revision_id": str(revision), "generated_at": _iso(generated_at),
              "generator_version": GENERATOR_VERSION}
    if profile is not None:
        header |= {"compliance_profile": profile, "asil_level": level}
    secs = {**sections(c, revision), "E": runtime.current()}
    header["lockfile_hash"] = lockfile_hash(header, secs)
    c.execute("INSERT INTO wp2.lockfile (tenant_id, design_revision_id, lockfile_schema, generated_at, generator_version, "
              "lockfile_hash, compliance_profile, asil_level) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
              (tenant, revision, schema, generated_at, GENERATOR_VERSION, header["lockfile_hash"], profile, level))
    runtime.write(c, tenant, revision, secs["E"])                     # the hashed E is the stored E
    return {"header": header, **secs}


def own_profile(c, revision: UUID) -> tuple[str | None, str | None]:
    """The revision's own (profile, ASIL level): the variant's values when the draft was created (migration 0029), or
    the values an APPROVER set on a revision created before 0029; (None, None) while UNKNOWN. Never the lockfile pin
    and never the variant's current values. Call as ``peep_wp2``."""
    row = c.execute("SELECT r.compliance_profile, r.asil_level, s.compliance_profile, s.asil_level "
                    "FROM wp2.design_revision r LEFT JOIN wp2.revision_profile_set s ON s.design_revision_id = r.id "
                    "WHERE r.id = %s", (revision,)).fetchone()
    if row is None:
        return None, None
    return (row[0], row[1]) if row[0] is not None else (row[2], row[3])


def stored_document(c, revision: UUID) -> dict[str, Any] | None:
    """The lockfile as stored: header row plus the current sections (None if no header exists)."""
    row = c.execute("SELECT lockfile_schema, generated_at, generator_version, lockfile_hash, compliance_profile, "
                    "asil_level FROM wp2.lockfile WHERE design_revision_id = %s", (revision,)).fetchone()
    if not row:
        return None
    from peep.revision import runtime
    header = {"lockfile_schema": row[0], "design_revision_id": str(revision), "generated_at": _iso(row[1]),
              "generator_version": row[2]}
    if row[0] == LOCKFILE_SCHEMA:
        header |= {"compliance_profile": row[4], "asil_level": row[5]}
    header["lockfile_hash"] = row[3].strip()
    doc = {"header": header, **sections(c, revision)}
    e = runtime.stored(c, revision)
    if e is not None:
        doc["E"] = e
    return doc
