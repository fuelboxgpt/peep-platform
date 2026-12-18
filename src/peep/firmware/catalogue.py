"""MM-10.01 device capability catalogue: read side of the MCU_CATALOGUE packages (Rev 3.0 J.2; task S7-CAT, ADR-114).

The packages are published by ``python -m peep.knowledge.mcu_catalogue`` (``peep.knowledge.mcu_catalogue``), never
through the API. This module lists the devices of the loaded catalogues and returns one device read at one silicon
revision. Errata change usable capability, so a device is never read without a stated revision: an unknown revision is
refused as DEVICE_REVISION_UNKNOWN and never replaced by the latest or the first one (LS-10). Runs as ``peep_wp2``
(owner of the package store; row-level security limits the rows to the tenant's own packages and SYSTEM ones).
"""

from __future__ import annotations

import copy
import uuid
from dataclasses import dataclass
from typing import Any

import psycopg

from peep.db.session import unit_of_work
from peep.firmware.toolchain import untranslatable
from peep.knowledge.mcu_catalogue import PACKAGE_TYPE
from peep.knowledge.shipped import is_fixture
from peep.shared.context import CallContext
from peep.shared.errors import PortError


def fact_value(fact: dict[str, Any] | None) -> Any:
    """The value of a fact, or None when the fact is UNKNOWN or absent (never a default)."""
    return None if not fact or fact.get("unknown") else fact.get("value")


@dataclass(frozen=True)
class DeviceSummary:
    package_version_id: uuid.UUID
    package_id: str
    version: str
    content_hash: str
    fixture: bool
    family_key: str
    vendor: str | None
    family_name: str | None
    device_key: str
    part_number: str | None
    silicon_revisions: list[str]


@dataclass(frozen=True)
class DeviceAtRevision:
    summary: DeviceSummary
    revision: dict[str, Any]          # the one silicon revision asked for, with its errata
    device: dict[str, Any]            # the device document without the silicon_revisions list


class McuCatalogueImpl:
    _SELECT = ("SELECT id, package_id, version, content_hash, coalesce(content->>'label', ''), content "
               "FROM wp2.package_version WHERE package_type = %s")

    def __init__(self, conn: psycopg.Connection, tenant_id: uuid.UUID):
        self.conn = conn
        self.tenant = tenant_id

    @staticmethod
    def _summaries(row) -> list[DeviceSummary]:
        pv, package_id, version, digest, label, content = row
        fam = content["family"]
        return [DeviceSummary(pv, package_id, version, digest.strip(), is_fixture(label), fam["key"],
                              fact_value(fam["vendor"]), fact_value(fam["name"]), d["device_key"],
                              fact_value(d.get("part_number")), [r["revision"] for r in d["silicon_revisions"]])
                for d in content["devices"]]

    def list_devices(self, ctx: CallContext) -> list[DeviceSummary]:
        """Every device of every loaded catalogue version. Timeout: 5 s. Errors: DEADLINE_EXCEEDED, OPERATION_CANCELLED."""
        ctx.with_budget(5).check("list_devices")
        with unit_of_work(self.conn, "peep_wp2", self.tenant) as c:
            # the tenant's own package hides a SYSTEM package of the same id and version (N-30)
            rows = c.execute(self._SELECT + " ORDER BY package_id, version, (tenant_id IS NULL)", (PACKAGE_TYPE,)).fetchall()
        seen: set[tuple[str, str]] = set()
        out: list[DeviceSummary] = []
        for r in rows:
            if (r[1], r[2]) in seen:
                continue
            seen.add((r[1], r[2]))
            out.extend(self._summaries(r))
        return out

    def get_device(self, ctx: CallContext, package_id: str, version: str, device_key: str, revision: str) -> DeviceAtRevision:
        """One device read at one silicon revision (its errata only).

        Timeout: 5 s. Errors: RESOURCE_NOT_FOUND (package or device), DEVICE_REVISION_UNKNOWN, DEADLINE_EXCEEDED,
        OPERATION_CANCELLED."""
        ctx.with_budget(5).check("get_device")
        if untranslatable([package_id, version, device_key, revision]):   # REV-S7-CAT-R2 FND-009 / LS-12: no such row can exist
            raise PortError("RESOURCE_NOT_FOUND", "MCU catalogue, device or revision not found (text cannot be stored)",
                            details={"package_id": package_id[:64], "version": version[:64]})
        with unit_of_work(self.conn, "peep_wp2", self.tenant) as c:
            row = c.execute(self._SELECT + " AND package_id = %s AND version = %s ORDER BY (tenant_id IS NULL) LIMIT 1",
                            (PACKAGE_TYPE, package_id, version)).fetchone()
        if not row:
            raise PortError("RESOURCE_NOT_FOUND", f"MCU catalogue {package_id}@{version} is not loaded",
                            details={"package_id": package_id, "version": version})
        content = row[5]
        dev = next((d for d in content["devices"] if d["device_key"] == device_key), None)
        if dev is None:
            raise PortError("RESOURCE_NOT_FOUND", f"device {device_key} is not in {package_id}@{version}",
                            details={"package_id": package_id, "version": version, "device_key": device_key})
        known = [r["revision"] for r in dev["silicon_revisions"]]
        chosen = next((r for r in dev["silicon_revisions"] if r["revision"] == revision), None)
        if chosen is None:
            raise PortError("DEVICE_REVISION_UNKNOWN", f"device {device_key} has no silicon revision {revision!r}",
                            details={"device_key": device_key, "revision": revision, "known_revisions": known})
        doc = copy.deepcopy(dev)
        del doc["silicon_revisions"]
        summary = next(s for s in self._summaries(row) if s.device_key == device_key)
        return DeviceAtRevision(summary, copy.deepcopy(chosen), doc)

    def resolve(self, ctx: CallContext, package_id: str, version: str) -> uuid.UUID:
        """The package version to pin in lockfile section A when that pin is built (S7-ALLOC, OI-273).

        Timeout: 5 s. Errors: RESOURCE_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED."""
        ctx.with_budget(5).check("resolve_catalogue")
        with unit_of_work(self.conn, "peep_wp2", self.tenant) as c:
            row = c.execute("SELECT id FROM wp2.package_version WHERE package_type = %s AND package_id = %s AND version = %s "
                            "ORDER BY (tenant_id IS NULL) LIMIT 1", (PACKAGE_TYPE, package_id, version)).fetchone()
        if not row:
            raise PortError("RESOURCE_NOT_FOUND", f"MCU catalogue {package_id}@{version} is not loaded",
                            details={"package_id": package_id, "version": version})
        return row[0]
