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
