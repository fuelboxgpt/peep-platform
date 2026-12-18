"""MM-16.01 tool registry (task S6-INTEG, ADR-096; OD-006).

``discover`` asks every adapter registered in this process (``sdk.register_adapter``) to find its tool on this PC and
records the result: one ``integ.tool`` row per tool key (refreshed on each discovery: install status, installed version,
observed licence state), one ``integ.adapter_version`` row per adapter version with its capability manifest. A
registered adapter version's manifest never changes (ADAPTER_MANIFEST_CHANGED: give the adapter a new version).

Licence (N.9, OD-006): the state is what the adapter observed — UNKNOWN unless it reported one — and is shown with the
time it was observed; nothing is assumed in advance. The licence audit itself is the owner's (OD-006).
"""

from __future__ import annotations

import datetime as _dt
import uuid
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from peep.db.session import unit_of_work
from peep.integration.matcher import parse_range, parse_version
from peep.integration.sdk import ToolAdapter, ToolInstallation, adapters
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

ROLE = "peep_integ"


@dataclass(frozen=True)
class AdapterInfo:
    id: UUID
    adapter_key: str
    version: str
    tool_version_range: str
    operations: dict[str, list[str]]           # operation -> lossy fields


@dataclass(frozen=True)
class ToolInfo:
    id: UUID
    key: str
    name: str
    licence_model: str
    licence_status: str
    licence_observed_at: Any
    install_status: str
    installed_version: str | None
    discovered_at: Any
    fixture: bool
    adapters: tuple[AdapterInfo, ...]


def manifest_document(a: ToolAdapter) -> dict[str, Any]:
    m = a.manifest
    return {"adapter_key": m.adapter_key, "adapter_version": m.adapter_version, "tool_key": m.tool_key,
            "tool_name": m.tool_name, "licence_model": m.licence_model, "tool_version_range": m.tool_version_range,
            "operations": {op: sorted(lossy) for op, lossy in sorted(m.operations.items())}, "fixture": m.fixture}


def _installation(a: ToolAdapter) -> ToolInstallation:
    try:
        inst = a.discover()
        if not isinstance(inst, ToolInstallation):
            raise TypeError("discover() must return a ToolInstallation")
        if inst.version is not None:
            parse_version(inst.version, "installed version")
        return inst
    except Exception:  # noqa: BLE001 — a failing discovery means "not found", never "available"
        return ToolInstallation(None, "UNKNOWN")


class ToolRegistryImpl:
    def __init__(self, conn, tenant: UUID) -> None:
        self.conn = conn
        self.tenant = tenant

    def discover(self, ctx: CallContext, only: list[ToolAdapter] | None = None) -> list[ToolInfo]:
        now = _dt.datetime.now(_dt.UTC)
        for a in (only if only is not None else adapters()):
            m = a.manifest
            parse_version(m.adapter_version, "adapter_version")
            parse_range(m.tool_version_range, "tool_version_range")
            inst = _installation(a)
            doc = manifest_document(a)
            mhash = sha256_hex(doc)
            observed = now if inst.licence_status != "UNKNOWN" else None
            with unit_of_work(self.conn, ROLE, self.tenant) as c:
                tool_id = c.execute(
                    "INSERT INTO integ.tool (tenant_id, id, key, name, licence_model, licence_status, licence_observed_at, "
                    "install_status, installed_version, discovered_at, fixture) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                    "ON CONFLICT (tenant_id, key) DO UPDATE SET name = EXCLUDED.name, "
                    "licence_model = EXCLUDED.licence_model, licence_status = EXCLUDED.licence_status, "
                    "licence_observed_at = EXCLUDED.licence_observed_at, install_status = EXCLUDED.install_status, "
                    "installed_version = EXCLUDED.installed_version, discovered_at = EXCLUDED.discovered_at, "
                    "fixture = EXCLUDED.fixture RETURNING id",
                    (self.tenant, uuid.uuid4(), m.tool_key, m.tool_name, m.licence_model, inst.licence_status, observed,
                     "AVAILABLE" if inst.version else "UNAVAILABLE", inst.version, now, m.fixture)).fetchone()[0]
                aid = uuid.uuid4()
                row = c.execute(
                    "INSERT INTO integ.adapter_version (tenant_id, id, tool_id, adapter_key, version, tool_version_range, "
                    "manifest_hash) VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (tenant_id, adapter_key, version) "
                    "DO NOTHING RETURNING id",
                    (self.tenant, aid, tool_id, m.adapter_key, m.adapter_version, m.tool_version_range, mhash)).fetchone()
                if row is None:
                    old = c.execute("SELECT manifest_hash, tool_id FROM integ.adapter_version WHERE tenant_id = %s "
                                    "AND adapter_key = %s AND version = %s",
                                    (self.tenant, m.adapter_key, m.adapter_version)).fetchone()
                    if old[0].strip() != mhash or old[1] != tool_id:
                        raise PortError("ADAPTER_MANIFEST_CHANGED",
                                        f"adapter {m.adapter_key}@{m.adapter_version} is registered with another "
                                        "capability manifest; give the changed adapter a new version",
                                        details={"adapter": f"{m.adapter_key}@{m.adapter_version}"})
                else:
                    for op, lossy in sorted(m.operations.items()):
                        c.execute("INSERT INTO integ.capability (tenant_id, adapter_version_id, operation, lossy_fields) "
                                  "VALUES (%s,%s,%s,%s)", (self.tenant, aid, op, Jsonb(sorted(lossy))))
        return self.list(ctx)

    def observe_licence(self, c, tool_id: UUID, status: str) -> None:
        """Record a licence state observed at execution (N.9), inside the caller's peep_integ transaction."""
        if status == "UNKNOWN":
            return
        c.execute("UPDATE integ.tool SET licence_status = %s, licence_observed_at = now() WHERE id = %s AND tenant_id = %s",
                  (status, tool_id, self.tenant))

    def list(self, ctx: CallContext) -> list[ToolInfo]:
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            tools = c.execute("SELECT id, key, name, licence_model, licence_status, licence_observed_at, install_status, "
                              "installed_version, discovered_at, fixture FROM integ.tool WHERE tenant_id = %s "
                              "ORDER BY key", (self.tenant,)).fetchall()
            caps = c.execute("SELECT a.tool_id, a.id, a.adapter_key, a.version, a.tool_version_range, cap.operation, "
                             "cap.lossy_fields FROM integ.adapter_version a JOIN integ.capability cap "
                             "ON cap.adapter_version_id = a.id WHERE a.tenant_id = %s "
                             "ORDER BY a.adapter_key, a.version, cap.operation", (self.tenant,)).fetchall()
        by_adapter: dict[UUID, dict[str, Any]] = {}
        for tool_id, aid, key, version, rng, op, lossy in caps:
            e = by_adapter.setdefault(aid, {"tool": tool_id, "key": key, "version": version, "range": rng, "ops": {}})
            e["ops"][op] = list(lossy)
        out = []
        for r in tools:
            ads = tuple(AdapterInfo(aid, e["key"], e["version"], e["range"], e["ops"])
                        for aid, e in by_adapter.items() if e["tool"] == r[0])
            out.append(ToolInfo(*r, adapters=ads))
        return out
