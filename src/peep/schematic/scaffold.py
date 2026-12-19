"""MM-09.08 scaffold generator (Rev 3.0 I.10, DR-021 APPROVED by owner answer A-72) — task S6-SCH.

PEEP generates scaffolds only, never complete designs: the hierarchical block structure from topology objects, symbol
placeholders bound to the assigned components, net names from the topology nets with their isolation group, the net
classes and power domains of nets that already realise them, and refdes reservations. Neither power-stage layout nor
auxiliary circuitry (gate-drive supplies, sensing conditioning, protection) is generated (I.10).

A scaffold is an artefact of maturity GENERATED and status NOT_ELECTRICALLY_REVIEWED, recorded as an ``SCH_SCAFFOLD``
RECORD. It is never evidence: a trace link that cites it (EVIDENCED_BY, VERIFIED_BY, SATISFIED_BY) is refused with
EVIDENCE_NOT_REVIEWED by the database for every writer (migration 0042, T-SCH-10, KB-4). The content is canonical JSON
with no timestamps, so the same design gives the same bytes and the same content-addressed artefact.

Refdes prefixes of the placeholders (S6SCH-N-08, PROPOSED): by component role, the usual reference-designator letters
(Q switch, D diode, C capacitor bank, L inductor); any other role U. Reservations are the next free numbers in the
design at generation time; they are written into the scaffold only, not held in the design.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg

from peep.components import pinmap as comp_pinmap
from peep.db.session import as_module, unit_of_work
from peep.design_model import revision_port as wp4a_port
from peep.revision import evidence as wp2_evidence
from peep.schematic.service import REFDES, ROLE, design_row, human, schema_error
from peep.shared.canonical import canonical_json
from peep.shared.context import CallContext
from peep.shared.errors import PortError

FORMAT = "peep-scaffold/0.1"
MATURITY = "GENERATED"
REVIEW_STATUS = "NOT_ELECTRICALLY_REVIEWED"
NOTICE = ("SCAFFOLD ONLY (DR-021): generated structure, placeholders and net names; not electrically reviewed and not "
          "evidence. Complete and review it in the EDA tool, then re-import it into PEEP.")
ROLE_PREFIX = {"CONTROLLED_SWITCH": "Q", "REVERSE_PATH_DIODE": "D", "CLAMP_PATH": "D", "CAPACITOR_BANK": "C",
               "OUTPUT_INDUCTOR": "L", "CORE_CANDIDATE": "L"}
MAX_PATHS = 200


@dataclass(frozen=True)
class Scaffold:
    id: UUID
    electrical_design_id: UUID
    artifact_id: UUID
    sha256: str
    maturity: str
    review_status: str
    from_paths: tuple[str, ...]
    content: dict[str, Any]


def _segment(path: str, root: str) -> str:
    """Block instance path of a topology object below ``root``: ``sys/inverter[1]/leg[A]/S_hi`` → ``/inverter[1]/leg[A]/S_hi``."""
    rel = path.removeprefix("sys")
    return re.sub(r"\[([^\]]*)\]", lambda m: "[" + re.sub(r"[^A-Za-z0-9_]", "_", m.group(1)) + "]", rel) or "/"


def build(c, ed: UUID, revision: UUID, from_paths: list[str]) -> dict[str, Any]:
    """The scaffold document (call as ``peep_sch``)."""
    objects: dict[str, tuple[str, str | None, str]] = {}
    with as_module(c, "peep_wp4a"):
        for p in from_paths:
            rows = wp4a_port.subtree_objects(c, revision, p)
            if not rows:
                raise PortError("PATH_NOT_FOUND", f"{p} is not a design object of revision {revision}",
                                details={"element_path": p, "revision": str(revision)})
            for path, tkey, role, kind in rows:
                objects[path] = (tkey, role, kind)
        assigned = {a.path: a.component_revision_id for a in wp4a_port.assignments(c, revision)}
        leaves = sorted(p for p, (_, _, k) in objects.items() if k == "LEAF")
        tnets = wp4a_port.terminal_nets(c, revision, sorted(objects))
        topo = wp4a_port.topology_nets(c, revision)
    used: dict[str, int] = {}
    for (refdes,) in c.execute("SELECT DISTINCT refdes FROM sch.symbol_instance WHERE electrical_design_id = %s", (ed,)):
        m = REFDES.match(refdes)
        used[m.group(1)] = max(used.get(m.group(1), 0), int(m.group(2)))
    blocks = [{"instance_path": _segment(p, "sys"), "block": tkey, "realises": p}
              for p, (tkey, _, kind) in sorted(objects.items()) if kind != "LEAF"]
    symbols = []
    for p in leaves:
        tkey, role, _ = objects[p]
        if role is None:
            continue
        prefix = ROLE_PREFIX.get(role, "U")
        used[prefix] = used.get(prefix, 0) + 1
        comp = assigned.get(p)
        ref = None
        if comp is not None:
            with as_module(c, "peep_wp6"):
                ref = comp_pinmap.reference(c, comp)
        symbols.append({"refdes_reservation": f"{prefix}{used[prefix]}", "realises": p, "object_type": tkey,
                        "component_role": role, "component": ref or "UNASSIGNED", "placeholder": True})
    realised = {r[0]: (r[1], r[2], r[3]) for r in c.execute(
        "SELECT n.topology_net_id, n.name, nc.name, pd.name FROM sch.net n LEFT JOIN sch.net_class nc "
        "ON nc.id = n.net_class_id LEFT JOIN sch.power_domain pd ON pd.id = n.power_domain_id "
        "WHERE n.electrical_design_id = %s AND n.topology_net_id IS NOT NULL", (ed,)).fetchall()}
    nets: dict[str, dict[str, Any]] = {}
    for (opath, term), nid in sorted(tnets.items()):
        t = topo[nid]
        entry = nets.setdefault(t.active_path, {"name": t.active_path, "isolation_group": t.isolation_group,
                                                "domain_kind": t.domain_kind, "members": [],
                                                "net_class": None, "power_domain": None})
        entry["members"].append(f"{opath}.{term}")
        for tid, (_, ncls, pd) in realised.items():
            if tid in topo and topo[tid].active_id == t.active_id:
                entry["net_class"], entry["power_domain"] = ncls, pd
    for e in nets.values():
        e["members"].sort()
    return {"format": FORMAT, "maturity": MATURITY, "review_status": REVIEW_STATUS, "notice": NOTICE,
            "from_paths": sorted(from_paths), "blocks": blocks, "symbols": symbols,
            "nets": [nets[k] for k in sorted(nets)],
            "not_generated": ["power-stage layout", "gate-drive supplies", "sensing conditioning", "protection",
                              "wire geometry and placement (EDA-owned, DR-022)"]}


class ScaffoldServiceImpl:
    """I-15 ``generate_scaffold``; one transaction as ``peep_sch``."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def generate(self, ctx: CallContext, ed: UUID, from_topology_paths: list[str]) -> Scaffold:
        """Generate a scaffold of the topology objects at ``from_topology_paths`` (and below) for an electrical design.
        The result is a RECORD (allowed while the revision is not REJECTED). Timeout: 30 s.
        Errors: RESOURCE_NOT_FOUND, PATH_NOT_FOUND, REQ_SCHEMA_INVALID, REVISION_NOT_EDITABLE, STATUS_NOT_PERMITTED."""
        ctx.with_budget(30).check("generate_scaffold")
        human(ctx, "generate a scaffold")
        if (not isinstance(from_topology_paths, list) or not from_topology_paths or len(from_topology_paths) > MAX_PATHS
                or not all(isinstance(p, str) and p for p in from_topology_paths)
                or len(set(from_topology_paths)) != len(from_topology_paths)):
            raise schema_error("from_topology_paths", f"from_topology_paths: 1 to {MAX_PATHS} distinct design object paths")
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            revision, _ = design_row(c, ed)
            doc = build(c, ed, revision, from_topology_paths)
            doc["electrical_design"] = design_row(c, ed)[1]
            content = canonical_json(doc)
            with as_module(c, "peep_wp2"):
                artifact, sha = wp2_evidence.store_artifact(c, self.tenant, content, wp2_evidence.MEDIA_JSON)
            sid = uuid.uuid4()
            c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                      "design_revision_id) VALUES (%s,%s,'SCH_SCAFFOLD',true,'RECORD',%s)", (self.tenant, sid, revision))
            c.execute("INSERT INTO sch.scaffold (tenant_id, id, design_revision_id, electrical_design_id, artifact_id, "
                      "sha256, from_paths, actor_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, sid, revision, ed, artifact, sha, sorted(from_topology_paths), ctx.actor.id))
            return Scaffold(sid, ed, artifact, sha, MATURITY, REVIEW_STATUS, tuple(sorted(from_topology_paths)), doc)

    def list_scaffolds(self, ctx: CallContext, ed: UUID) -> list[Scaffold]:
        """Timeout: 10 s. Errors: RESOURCE_NOT_FOUND, ARTIFACT_HASH_MISMATCH."""
        ctx.with_budget(10).check("list_scaffolds")
        import json
        out = []
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            design_row(c, ed)
            for sid, art, sha, mat, rs, paths in c.execute(
                    "SELECT id, artifact_id, sha256, maturity, review_status, from_paths FROM sch.scaffold "
                    "WHERE electrical_design_id = %s ORDER BY created_at, id", (ed,)).fetchall():
                with as_module(c, "peep_wp2"):
                    content, _, _ = wp2_evidence.read_artifact(c, art)
                out.append(Scaffold(sid, ed, art, sha.strip(), mat, rs, tuple(paths), json.loads(content)))
        return out
