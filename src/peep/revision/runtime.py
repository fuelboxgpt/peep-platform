"""Lockfile section E — runtime pins (OD-06, DR-062; AIB Rev 1.1 §7.1; Rev 3.0 M_data ``wp2.lockfile_runtime_pin``).

Section E records which PEEP software produced a revision's numbers: the evaluator, the unit library, the instantiation
engine, the planner, the Python version and the numeric packages (DR-062 item 1). WP2 writes it with the lockfile
header at submit; it is part of the lockfile hash. Revisions submitted before DR-062 have no E and stay valid; their
replay reports "no runtime pins (frozen before OD-06)".

The container image digest is information only (DR-062 item 1): it is read from ``PEEP_IMAGE_DIGEST`` when the
deployment sets it (``sha256:<64 hex>``) and is absent otherwise, for example on the owner's Windows install. It is
part of the stored section, but a difference in it never fails a replay (S2REL-N-03).

``compare`` lists every difference between a stored section E and the running software (DR-062 item 2: replay on a
different runtime runs and reports). ``run_runtime_differences`` compares a run's runtime manifest with section E:
Rev 3.0 E ("a result is current if and only if its input snapshot hash, method version and runtime pins equal those of
the current state") makes such a run stale (S2REL-N-04).
"""

from __future__ import annotations

import os
import platform as _platform
import re
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

#: Numeric packages pinned in ``numeric_stack`` (the runtime dependencies that compute or convert numbers)
NUMERIC_PACKAGES: tuple[str, ...] = ("numpy", "pint", "scipy")
#: Pinned fields compared on replay; ``container_image_digest`` is information only
PINNED_FIELDS: tuple[str, ...] = ("evaluator", "unit_library", "instantiation_engine", "planner", "python", "numeric_stack")
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


def _package_version(name: str) -> str:
    from importlib.metadata import PackageNotFoundError, version
    try:
        return version(name)
    except PackageNotFoundError:                 # never defaulted: an absent package is stated as absent
        return "NOT_INSTALLED"


def current() -> dict[str, Any]:
    """Section E of the running software (the document shape of contracts/schemas/domain/lockfile.schema.json E)."""
    import pint

    from peep.analysis.evaluator.engine import EVALUATOR_VERSION
    from peep.analysis.plan import PLANNER_VERSION
    from peep.design_model.structure import INSTANTIATION_ENGINE_VERSION

    e: dict[str, Any] = {"evaluator": f"peep-evaluator {EVALUATOR_VERSION}",
                         "unit_library": f"pint {pint.__version__}",   # as the run manifest names it
                         "instantiation_engine": f"peep-instantiation {INSTANTIATION_ENGINE_VERSION}",
                         "planner": f"peep-planner {PLANNER_VERSION}",
                         "python": _platform.python_version(),
                         "numeric_stack": {p: _package_version(p) for p in NUMERIC_PACKAGES}}
    digest = os.environ.get("PEEP_IMAGE_DIGEST", "").strip()
    if _DIGEST.match(digest):
        e["container_image_digest"] = digest
    return e


def write(c, tenant: UUID, revision: UUID, e: dict[str, Any]) -> None:
    """Store section E ``e`` for a DRAFT revision (called by ``lockfile.write_header`` after the header row exists)."""
    c.execute("INSERT INTO wp2.lockfile_runtime_pin (tenant_id, design_revision_id, evaluator_version, unit_library_version, "
              "instantiation_engine_version, planner_version, python_version, numeric_stack, container_image_digest) "
              "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
              (tenant, revision, e["evaluator"], e["unit_library"], e["instantiation_engine"], e["planner"], e["python"],
               Jsonb(e["numeric_stack"]), e.get("container_image_digest")))


def stored(c, revision: UUID) -> dict[str, Any] | None:
    """Section E as stored, or None for a revision without runtime pins (submitted before DR-062, or not submitted)."""
    row = c.execute("SELECT evaluator_version, unit_library_version, instantiation_engine_version, planner_version, "
                    "python_version, numeric_stack, container_image_digest FROM wp2.lockfile_runtime_pin "
                    "WHERE design_revision_id = %s", (revision,)).fetchone()
    if row is None:
        return None
    e: dict[str, Any] = {"evaluator": row[0], "unit_library": row[1], "instantiation_engine": row[2], "planner": row[3],
                         "python": row[4], "numeric_stack": dict(row[5])}
    if row[6]:
        e["container_image_digest"] = row[6]
    return e


def compare(pinned: dict[str, Any], now: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(differences in pinned fields, information-only differences) between a stored section E and ``now``."""
    diffs: list[str] = []
    for f in PINNED_FIELDS:
        if f == "numeric_stack":
            a, b = pinned.get(f, {}), now.get(f, {})
            for p in sorted(set(a) | set(b)):
                if a.get(p) != b.get(p):
                    diffs.append(f"numeric_stack.{p}: pinned {a.get(p, 'absent')}, now {b.get(p, 'absent')}")
        elif pinned.get(f) != now.get(f):
            diffs.append(f"{f}: pinned {pinned.get(f)}, now {now.get(f)}")
    info = []
    if pinned.get("container_image_digest") != now.get("container_image_digest"):
        info.append(f"container_image_digest (information only): pinned {pinned.get('container_image_digest', 'absent')}, "
                    f"now {now.get('container_image_digest', 'absent')}")
    return diffs, info


def run_runtime_differences(manifest: dict[str, Any], pinned: dict[str, Any], label: str = "pinned") -> list[str]:
    """Differences between a calculation run's runtime manifest (evaluator, unit library, Python) and section E.

    The run manifest (S2-RUN-b) names the evaluator by its bare version and the unit library as ``pint <version>``;
    from S3-PLAN on it also names the planner by its bare version."""
    out = []
    ev = pinned["evaluator"].removeprefix("peep-evaluator ")
    if manifest.get("evaluator") != ev:
        out.append(f"evaluator: run {manifest.get('evaluator')}, {label} {ev}")
    if manifest.get("unit_library") != pinned["unit_library"]:
        out.append(f"unit_library: run {manifest.get('unit_library')}, {label} {pinned['unit_library']}")
    if manifest.get("python") != pinned["python"]:
        out.append(f"python: run {manifest.get('python')}, {label} {pinned['python']}")
    # runs name the planner from S3-PLAN on (DR-065); a run stored before carries none and is not compared
    pl = pinned["planner"].removeprefix("peep-planner ")
    if "planner" in manifest and manifest["planner"] != pl:
        out.append(f"planner: run {manifest['planner']}, {label} {pl}")
    return out
