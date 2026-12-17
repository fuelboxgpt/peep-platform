"""WP5 analysis plan and method resolution (Part D D.11.1; S2-METH, DR-055).

The plan of a design revision is the engineer's explicit list of analyses, each an analysis key that the topology of an
instantiated stage binds (DR-055 item 3). Resolving one analysis records which method answers it and why, and pins it
in lockfile section C through WP2's lockfile port; the method package and its closure go into section A.

Resolution modes (D.11.1):

* FIXED_BY_TOPOLOGY — the topology's binding names exactly one method (one ``method`` candidate); the highest version
  in its range that applies to the stage's root object type is taken (S2M-N-04);
* AUTO_SINGLE_CANDIDATE — the binding's candidates resolve to exactly one method;
* ENGINEER_SELECTED — several candidates: the engineer names one (``method``), recorded with the actor; without a
  selection the call is refused with METHOD_BINDING_UNRESOLVED and the candidates (N-11).

No candidate is METHOD_BINDING_UNRESOLVED as well. Capability candidates (``capability``) match no method yet: method
manifests declare no capabilities in S2-METH. Methods with status RETIRED are not candidates; DRAFT methods are (the
owner publishes them, DR-055 item 2; RELEASE checks come with S2-REL, S2M-N-05). A method's applicability expression is
not evaluated here, and not yet by the run planner either (D.11.2 evaluate_applicability; RC-090): a resolved method
whose manifest declares one fails the run with APPLICABILITY_NOT_EVALUATED and is a P1 freeze finding
(``runs.applicability_not_evaluated``, PR-S3PLAN-004); no shipped manifest declares one. Every write is a DRAFT edit with the N-115 version check, and
an AI actor may not write (N-01: AI only proposes).
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg

from peep.db.session import as_module, unit_of_work
from peep.revision import lockfile as wp2_lockfile
from peep.revision import state_port as wp2
from peep.shared.actors import ActorKind
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

#: Version of the analysis planner and method resolution (D.11.1), pinned in lockfile section E (DR-062; S2REL-N-02).
# 1.1.0 (S2-ST): the plan covers structural findings, validity ranges, coverage. 2.0.0 (S3-PLAN, DR-065): methods run in
# dependency order (peep.analysis.planner), plan document version 2, status propagation per D.11.3. 2.1.0 (S3-ST,
# PR-S3ST-001): every planned method output that is not OK makes the assessment INCOMPLETE (DR-064 item 12, OI-075 b,
# APPROVED); the plan document is unchanged, so a frozen design replays in its own format and lists the version.
PLANNER_VERSION = "2.1.0"

_SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def _ver(s: str) -> tuple[int, int, int]:
    m = _SEMVER.match(s)
    if not m:
        raise ValueError(f"not a semantic version: {s!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def in_range(version: str, spec: str | None) -> bool:
    """``spec``: absent (any), ``x.y.z`` (exact), ``^x.y`` / ``^x.y.z`` (same major, at least x.y[.z]) (S2M-N-04)."""
    if spec is None:
        return True
    v = _ver(version)
    if spec.startswith("^"):
        parts = [int(p) for p in spec[1:].split(".")]
        lo = tuple(parts + [0] * (3 - len(parts)))
        return v[0] == lo[0] and v >= lo
    return v == _ver(spec)


@dataclass(frozen=True)
class MethodInfo:
    method: str
    version: str
    status: str
    kind: str
    fidelity: str
    object_type: str
    package_id: str
    package_version: str
    method_hash: str
    fixture: bool
    manifest: dict[str, Any]


@dataclass(frozen=True)
class ResolutionInfo:
    method: str
    resolution_mode: str
    candidate_set_hash: str
    selected_by: UUID | None


@dataclass(frozen=True)
class AnalysisInfo:
    stage_path: str
    topology: str
    analysis: str
    required: bool
    candidates: tuple[dict[str, str], ...]
    requested: bool
    resolution: ResolutionInfo | None
    binding_key: str


class AnalysisServiceImpl:
    """WP5's analysis plan service. Role ``peep_wp5``; WP2 and WP4A data only through their ports or knowledge grants."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp5", self.tenant)

    # ------------------------------------------------------------------ reads
    def list_methods(self, ctx: CallContext) -> list[MethodInfo]:
        ctx.with_budget(5).check("list_methods")
        with self._uow() as c:
            return _methods(c)

    def list_analyses(self, ctx: CallContext, revision: UUID) -> list[AnalysisInfo]:
        """Every analysis the instantiated stages' topologies bind, with the plan flag and the resolution."""
        ctx.with_budget(5).check("list_analyses")
        with self._uow() as c:
            self._visible(c, revision)
            return self._analyses(c, revision)

    # ------------------------------------------------------------------ writes
    def set_plan(self, ctx: CallContext, revision: UUID, items: Sequence[tuple[str, str]]) -> list[AnalysisInfo]:
        """Replace the plan with ``items`` ((stage path, analysis key)); removed analyses lose their resolution and pin."""
        ctx.with_budget(10).check("set_plan")
        self._human(ctx)
        wanted = sorted(set(items))
        with self._uow() as c:
            self._editable(c, revision, ctx)
            available = {(a.stage_path, a.analysis): a for a in self._analyses(c, revision)}
            for sp, key in wanted:
                self._check_available(available, sp, key)
            current = {(sp, key): rid for rid, sp, key in c.execute(
                "SELECT id, stage_path, analysis_key FROM wp5.analysis_request WHERE design_revision_id = %s",
                (revision,)).fetchall()}
            for (sp, key), rid in sorted(current.items()):
                if (sp, key) not in wanted:
                    with as_module(c, "peep_wp2"):
                        wp2_lockfile.unpin_method(c, revision, f"{sp}::{key}")
                    c.execute("DELETE FROM wp5.analysis_request WHERE id = %s", (rid,))
            for sp, key in wanted:
                if (sp, key) not in current:
                    rid = uuid.uuid4()
                    self._register(c, "ANALYSIS_REQUEST", rid, revision)
                    c.execute("INSERT INTO wp5.analysis_request (tenant_id, id, design_revision_id, stage_path, analysis_key) "
                              "VALUES (%s,%s,%s,%s,%s)", (self.tenant, rid, revision, sp, key))
            return self._analyses(c, revision)

    def resolve(self, ctx: CallContext, revision: UUID, stage_path: str, analysis: str,
                method: str | None = None) -> AnalysisInfo:
        """D.11.1 resolution of one analysis of the plan; pins it in lockfile section C."""
        ctx.with_budget(10).check("resolve")
        self._human(ctx)
        with self._uow() as c:
            self._editable(c, revision, ctx)
            available = {(a.stage_path, a.analysis): a for a in self._analyses(c, revision)}
            info = self._check_available(available, stage_path, analysis)
            if not info.requested:
                raise PortError("RESOURCE_NOT_FOUND", f"{stage_path}::{analysis} is not in the analysis plan; add it first")
            object_type = self._root_type(c, revision, stage_path)
            mode, cands = _candidates(_methods(c), info.candidates, object_type)
            binding_key = info.binding_key
            chosen, selected_by = self._choose(ctx, mode, cands, method, binding_key)
            if mode != "FIXED_BY_TOPOLOGY":
                mode = "AUTO_SINGLE_CANDIDATE" if len(cands) == 1 else "ENGINEER_SELECTED"
            cset = sha256_hex(sorted(f"{m.method}@{m.version}#{m.method_hash}" for m in cands))
            (rid,), = c.execute("SELECT id FROM wp5.analysis_request WHERE design_revision_id = %s AND stage_path = %s "
                                "AND analysis_key = %s", (revision, stage_path, analysis)).fetchall()
            c.execute("DELETE FROM wp5.method_resolution WHERE analysis_request_id = %s", (rid,))
            mid = uuid.uuid4()
            self._register(c, "METHOD_RESOLUTION", mid, revision)
            (mv_id, pv_id), = c.execute(
                "SELECT v.id, v.package_version_id FROM wp5.method_version v JOIN wp2.package_version p ON "
                "p.id = v.package_version_id WHERE v.method_key = %s AND v.semver = %s AND p.package_id = %s "
                "AND p.version = %s ORDER BY (v.tenant_id IS NULL) LIMIT 1",
                (chosen.method, chosen.version, chosen.package_id, chosen.package_version)).fetchall()
            c.execute("INSERT INTO wp5.method_resolution (tenant_id, id, design_revision_id, analysis_request_id, "
                      "method_version_id, resolution_mode, candidate_set_hash, selected_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, mid, revision, rid, mv_id, mode, cset, selected_by))
            with as_module(c, "peep_wp2"):
                wp2_lockfile.pin_method(c, self.tenant, revision, mid, binding_key, mv_id, pv_id, chosen.method_hash, mode)
            return {(a.stage_path, a.analysis): a for a in self._analyses(c, revision)}[(stage_path, analysis)]

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _human(ctx: CallContext) -> None:
        if ctx.actor.kind == ActorKind.AI:                       # N-01
            raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot change the analysis plan; it may only propose")

    @staticmethod
    def _visible(c, revision: UUID) -> None:
        with as_module(c, "peep_wp2"):
            if wp2.revision_state(c, revision) is None:
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")

    @staticmethod
    def _editable(c, revision: UUID, ctx: CallContext) -> None:
        with as_module(c, "peep_wp2"):                          # WP2 owns the revision state (PR-S1-104)
            wp2.require_draft(c, revision)
            wp2.require_author(c, revision, ctx.actor.id, "changing the analysis plan")          # A-30, A-38
            wp2.claim_edit(c, revision, ctx.expected_version)   # N-115 edit check

    def _register(self, c, kind: str, rid: UUID, revision: UUID) -> None:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,%s,true,'CONTENT',%s)", (self.tenant, rid, kind, revision))

    @staticmethod
    def _check_available(available: dict, stage_path: str, analysis: str) -> AnalysisInfo:
        if not any(sp == stage_path for sp, _ in available):
            raise PortError("PATH_NOT_FOUND", f"no instantiated stage at {stage_path}")
        info = available.get((stage_path, analysis))
        if info is None:
            raise PortError("RESOURCE_NOT_FOUND", f"the topology of {stage_path} binds no analysis {analysis}")
        return info

    @staticmethod
    def _stages(c, revision: UUID) -> list[tuple[str, UUID]]:
        with as_module(c, "peep_wp2"):
            return wp2_lockfile.topology_pins(c, revision)

    def _root_type(self, c, revision: UUID, stage_path: str) -> str:
        tr = dict(self._stages(c, revision))[stage_path]
        (key,), = c.execute("SELECT o.key FROM wp4a.topology_revision r JOIN wp4a.object_type o ON o.id = r.root_object_type_id "
                            "WHERE r.id = %s", (tr,)).fetchall()
        return key

    def _analyses(self, c, revision: UUID) -> list[AnalysisInfo]:
        stages = self._stages(c, revision)
        if not stages:
            return []
        tops = {r[0]: r[1:] for r in c.execute(
            "SELECT r.id, d.key || '/' || v.variant_key || '@' || r.semver, r.method_bindings FROM wp4a.topology_revision r "
            "JOIN wp4a.topology_variant v ON v.id = r.variant_id JOIN wp4a.topology_definition d ON d.id = v.definition_id "
            "WHERE r.id = ANY(%s)", ([tr for _, tr in stages],)).fetchall()}
        requested = {(sp, key): rid for rid, sp, key in c.execute(
            "SELECT id, stage_path, analysis_key FROM wp5.analysis_request WHERE design_revision_id = %s", (revision,))}
        resolved = {rid: ResolutionInfo(f"{mk}@{mv}", mode, h.strip(), sel) for rid, mk, mv, mode, h, sel in c.execute(
            "SELECT m.analysis_request_id, v.method_key, v.semver, m.resolution_mode, m.candidate_set_hash, m.selected_by "
            "FROM wp5.method_resolution m JOIN wp5.method_version v ON v.id = m.method_version_id "
            "WHERE m.design_revision_id = %s", (revision,))}
        out = []
        for sp, tr in stages:
            ref, bindings = tops[tr]
            for b in sorted(bindings, key=lambda x: x["analysis"]):
                rid = requested.get((sp, b["analysis"]))
                out.append(AnalysisInfo(sp, ref, b["analysis"], bool(b.get("required")), tuple(b["candidates"]),
                                        rid is not None, resolved.get(rid) if rid else None, f"{sp}::{b['analysis']}"))
        return out

    @staticmethod
    def _choose(ctx: CallContext, mode: str, cands: list[MethodInfo], method: str | None,
                binding_key: str) -> tuple[MethodInfo, UUID | None]:
        names = [f"{m.method}@{m.version}" for m in cands]
        if not cands:
            raise PortError("METHOD_BINDING_UNRESOLVED", f"no method answers {binding_key}",
                            details={"binding_key": binding_key, "candidates": []})
        if method is not None:
            pick = [m for m in cands if f"{m.method}@{m.version}" == method or (m.method == method and len(cands) == 1)]
            if not pick:
                raise PortError("METHOD_BINDING_UNRESOLVED", f"{method} is not a candidate for {binding_key}",
                                details={"binding_key": binding_key, "candidates": names})
            return pick[0], (ctx.actor.id if len(cands) > 1 else None)
        if len(cands) > 1:
            raise PortError("METHOD_BINDING_UNRESOLVED", f"{binding_key} has {len(cands)} candidates; select one",
                            details={"binding_key": binding_key, "candidates": names})
        return cands[0], None


def _methods(c) -> list[MethodInfo]:
    """Visible method versions, the tenant's own first where SYSTEM and TENANT define the same key and version."""
    from peep.knowledge.shipped import is_fixture
    rows = c.execute(
        "SELECT v.method_key, v.semver, v.status, v.kind, v.fidelity, v.object_type, p.package_id, p.version, "
        "v.method_hash, v.manifest, p.content, (v.tenant_id IS NULL) FROM wp5.method_version v "
        "JOIN wp2.package_version p ON p.id = v.package_version_id "
        "ORDER BY v.method_key, v.semver, (v.tenant_id IS NULL)").fetchall()
    # The same key@version as a TENANT and a SYSTEM row with different content (possible when the SYSTEM package is
    # published after the tenant's, whose rows the SYSTEM publisher cannot see) is a conflict: neither is used, so a
    # tenant method never silently hides a SYSTEM one (review PR-S2METH-013; S2M-N-19).
    hashes: dict[tuple[str, str], set[str]] = {}
    for r in rows:
        hashes.setdefault((r[0], r[1]), set()).add(r[8].strip())
    seen: set[tuple[str, str]] = set()
    out = []
    for mk, mv, st, kind, fid, ot, pkg, pver, mh, manifest, content, _system in rows:
        if (mk, mv) in seen or len(hashes[(mk, mv)]) > 1:
            continue
        seen.add((mk, mv))
        out.append(MethodInfo(mk, mv, st, kind, fid, ot, pkg, pver, mh.strip(), is_fixture(content.get("label")), manifest))
    return out


def _candidates(methods: list[MethodInfo], candidates: Sequence[dict[str, str]],
                object_type: str) -> tuple[str, list[MethodInfo]]:
    """(mode hint, candidate methods) for a binding's candidate list on a stage of ``object_type``."""
    usable = [m for m in methods if m.status != "RETIRED" and m.object_type == object_type]
    picked: dict[tuple[str, str], MethodInfo] = {}
    for cand in candidates:
        if "method" in cand:
            try:
                match = [m for m in usable if m.method == cand["method"] and in_range(m.version, cand.get("version"))]
            except ValueError:            # a range the loader would refuse today (PR-S2METH-003): no candidate
                match = []
            if match:
                best = max(match, key=lambda m: _ver(m.version))       # highest version in range (S2M-N-04)
                picked[(best.method, best.version)] = best
        # capability candidates match nothing yet: no manifest declares capabilities (S2-METH)
    mode = "FIXED_BY_TOPOLOGY" if len(candidates) == 1 and "method" in candidates[0] else "CANDIDATES"
    return mode, sorted(picked.values(), key=lambda m: (m.method, m.version))
