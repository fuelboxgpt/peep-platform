"""Load the FIXTURE component devices into a tenant's library through the library service (task S3-COMP, S3-Q2 a).

``packages/components/fixture_devices.json`` holds illustrative devices that exercise the mathematics of G-07…G-11
(see its label); nothing in it is manufacturer data. Every value is entered as a person would enter it through the API
(manual entry, REVIEW_REQUIRED), then each revision is LOCKED; none is ever reviewed or approved here (FIXTURE data is
never APPROVED_FOR_DESIGN). An existing manufacturer of the file's key that is not marked FIXTURE is refused, and every
created revision must carry the FIXTURE flag (PR-S3COMP-001). ``python -m peep.components.fixtures`` is not provided: the loader is called by tests and
by an operator from Python.
"""

from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Any
from uuid import UUID

import psycopg

from peep.components.service import ComponentLibraryImpl
from peep.shared.context import CallContext
from peep.shared.errors import PortError

FIXTURE_FILE = Path(__file__).resolve().parents[3] / "packages" / "components" / "fixture_devices.json"


def document(path: Path = FIXTURE_FILE) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load(conn: psycopg.Connection, tenant: UUID, ctx: CallContext, path: Path = FIXTURE_FILE) -> dict[str, UUID]:
    """MPN -> locked component revision id of every FIXTURE device (created once; an existing manufacturer is kept)."""
    doc = document(path)
    lib = ComponentLibraryImpl(conn, tenant)
    m = doc["manufacturer"]
    if not m.get("fixture"):
        raise PortError("REQ_SCHEMA_INVALID", "the FIXTURE device file must name a FIXTURE manufacturer")
    existing = next((x for x in lib.list_manufacturers(ctx) if x["key"] == m["key"]), None)
    if existing is None:
        lib.create_manufacturer(ctx, m["key"], m["name"], True)
    elif not existing["fixture"]:
        # PR-S3COMP-001: FIXTURE values under a manufacturer not marked FIXTURE would become approvable as real data
        raise PortError("STATUS_NOT_PERMITTED", f"manufacturer {m['key']} exists and is not marked FIXTURE; the FIXTURE "
                        "devices are never loaded under it", details={"status": "FIXTURE", "actor_kind": ctx.actor.kind.value})
    out: dict[str, UUID] = {}
    for d in doc["devices"]:
        cid = lib.create_component(ctx, m["key"], d["mpn"], d["component_class"], d["component_type"], d.get("description"))
        s = d["datasheet"]
        did = lib.create_datasheet(ctx, cid, s["revision_label"], s["sha256"], _dt.date.fromisoformat(s["retrieved_on"]),
                                   s.get("source_url"))
        rid = lib.create_revision(ctx, cid, d["spec_revision"], did)
        for f in d["facts"]:
            lib.add_fact(ctx, rid, f["key"], f["designator"], f["value"], f.get("unit", ""), f.get("conditions"), f["source"])
        for c in d["curves"]:
            lib.add_curve(ctx, rid, c["key"], c["curve"])
        if not lib.lock(ctx, rid).fixture:            # every FIXTURE revision carries the flag (PR-S3COMP-001)
            raise PortError("STATUS_NOT_PERMITTED", f"{d['mpn']} was not created as FIXTURE data",
                            details={"status": "FIXTURE", "actor_kind": ctx.actor.kind.value})
        out[d["mpn"]] = rid
    return out


SELECTION_VARIANTS_FILE = FIXTURE_FILE.with_name("fixture_selection_variants.json")


def _g(x: float) -> float:
    return float(f"{x:.12g}")


def selection_variants(path: Path = SELECTION_VARIANTS_FILE, base: Path = FIXTURE_FILE) -> list[dict[str, Any]]:
    """The FIXTURE selection candidates (S3-SEL) as full device documents: each a copy of its FIXTURE base device with
    the stated facts multiplied (``fact_scale``) or set (``fact_set``) and the stated curves' values multiplied
    (``curve_scale``); every changed source note says so. Illustrative only: never manufacturer data."""
    import copy

    doc = json.loads(path.read_text(encoding="utf-8"))
    bases = {d["mpn"]: d for d in document(base)["devices"]}
    out = []
    for v in doc["variants"]:
        d = copy.deepcopy(bases[v["base"]])
        d.update(mpn=v["mpn"], description=v["description"], spec_revision=v["spec_revision"], datasheet=v["datasheet"])
        for f in d["facts"]:
            k = f["key"]
            if k in v.get("fact_scale", {}) or k in v.get("fact_set", {}):
                old = f["value"]
                f["value"] = v["fact_set"][k] if k in v.get("fact_set", {}) else _g(old * v["fact_scale"][k])
                how = f"set to {f['value']}" if k in v.get("fact_set", {}) else f"x {v['fact_scale'][k]}"
                f["source"] = {**f["source"], "note": f"FIXTURE selection variant of {v['base']} ({k} {old} {how}, S3-SEL)"}
        for c in d["curves"]:
            k = c["key"]
            if k in v.get("curve_scale", {}):
                fac = v["curve_scale"][k]
                vals = c["curve"]["value"]["values"]
                c["curve"]["value"]["values"] = [[_g(x * fac) for x in row] if isinstance(row, list) else _g(row * fac)
                                                 for row in vals]
                c["curve"]["source"] = {**c["curve"].get("source", {}),
                                        "note": f"FIXTURE selection variant of {v['base']} (values x {fac}, S3-SEL)"}
        missing = (set(v.get("fact_scale", {})) | set(v.get("fact_set", {}))) - {f["key"] for f in d["facts"]}
        missing |= set(v.get("curve_scale", {})) - {c["key"] for c in d["curves"]}
        if missing:
            raise ValueError(f"{v['mpn']}: {sorted(missing)} not in {v['base']}")
        out.append(d)
    return out
