"""Revision content_hash (S1 §4.6, NEW scope for WP4A and WP2 approval) — task CL-11e R-04, refactored in S1-R.

"All CONTENT-kind rows (§6.3) serialised by path or key, plus lockfile_hash; excludes UUIDs and all RECORD-kind rows."
Each module serialises its own CONTENT rows through its port (``peep.design_model.revision_port.serialise``,
``peep.parameters.revision_port.serialise``), called here under the owner's role (PR-S1-004); WP2 adds its own lockfile
pins. Every revision-scoped reference is replaced by the path or key of the row it points to; knowledge references by
``key@package@version``. Actor UUIDs are left out. An artefact reference (``artifact_ref``) names content outside the
revision, is not remapped by a copy, and is kept as it is (CX-CL-11e-D-001): "no UUIDs" means no revision-row UUIDs.

Copy invariance applies to the serialisation: a copy (S1 §6.3) of a revision serialises identically. The final
content_hash also covers lockfile_hash, whose header carries the revision id and generation time, so a copy's
content_hash differs from its parent's (N-84).
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from peep.analysis import revision_port as wp5_port
from peep.bom import revision_port as bom_port
from peep.db.session import as_module
from peep.design_model import revision_port as wp4a_port
from peep.parameters import revision_port as wp3_port
from peep.revision import lockfile
from peep.revision import requirements as wp2_req
from peep.schematic import revision_port as sch_port
from peep.shared.canonical import sha256_hex


def serialise(c, revision: UUID, copied_to: UUID | None = None) -> dict[str, Any]:
    """The revision's CONTENT rows by path or key (no revision-row UUIDs). Call as ``peep_wp2``. ``copied_to``: the content
    as it is when copied into that draft (only the BOM differs: an approval that does not meet the draft's mode, A-91)."""
    with as_module(c, "peep_wp4a"):
        structure = wp4a_port.serialise(c, revision)
    with as_module(c, "peep_wp3"):
        parameters = wp3_port.serialise(c, revision)
    with as_module(c, "peep_wp5"):
        plan = wp5_port.serialise(c, revision)
        allocations = wp5_port.serialise_allocations(c, revision)
        rule_instances = wp5_port.serialise_rule_instances(c, revision)
    with as_module(c, "peep_sch"):                  # S6-SCH: electrical designs (I.11 CONTENT), only when present
        schematic = sch_port.serialise(c, revision)
    with as_module(c, "peep_bom"):
        boms = bom_port.serialise(c, revision, copied_to)                    # S6-BOM (H.1): the BOM is content of the revision
    requirements = wp2_req.serialise(c, revision)
    body = lockfile.sections(c, revision)
    out = {**structure, **parameters, "lockfile_package_pins": body["A"], "lockfile_topology_pins": body["B"]}
    # WP5's plan and section C only when there is a plan, so content hashes of revisions without one keep the value
    # they had before S2-METH (S2M-N-06)
    if plan["analysis_plan"]:
        out.update(plan, lockfile_method_pins=body["C"])
    # requirements and allocations likewise only when present (S2-RUN-a, S2R-N-07)
    if requirements:
        out["requirements"] = requirements
    if allocations:
        out["allocations"] = allocations
    if rule_instances:                              # S3-COMP (P-16): only when present
        out["topology_rule_instances"] = rule_instances
    if schematic:
        out["electrical_designs"] = schematic
    if body["D"]:                                   # section D only when present (S3-COMP), as the plan above
        out["lockfile_component_pins"] = body["D"]
    if boms:                                        # S6-BOM: only when the revision has a BOM
        out.update(boms)
    return out


def content_hash(c, revision: UUID, lockfile_hash: str) -> str:
    return sha256_hex({"content": serialise(c, revision), "lockfile_hash": lockfile_hash})
