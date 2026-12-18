"""MOD-10 firmware routes (task S7-CAT, ADR-114): MCU device catalogue and toolchain registry. Read-only.

* ``GET /mcu-devices`` — the devices of the loaded MCU_CATALOGUE packages, with their silicon revisions (MM-10.01);
* ``GET /mcu-devices/{package_id}/{version}/{device_key}?revision=`` — one device read at one silicon revision; the
  revision is required and never defaulted (DEVICE_REVISION_UNKNOWN);
* ``GET /toolchains`` — the registered toolchains (MM-10.09); with ``revision_id`` each carries its link to the
  revision's lockfile section E.

Catalogues are published by ``python -m peep.knowledge.mcu_catalogue`` and toolchains registered by
``python -m peep.firmware.toolchain``, never through the API (N-110 rule for knowledge).
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from peep.api.deps import PageDep, SessionDep, paginate
from peep.api.models_firmware import (
    McuDeviceDetailOut,
    McuDeviceOut,
    McuDevicePage,
    ToolchainOut,
    ToolchainPage,
)
from peep.firmware.catalogue import DeviceSummary, McuCatalogueImpl
from peep.firmware.toolchain import ToolchainRegistryImpl, runtime_link

router = APIRouter(tags=["firmware"])
S7CAT = "(S7-CAT; NEW, ADR-114)"


def _device(d: DeviceSummary) -> dict:
    return {"package_id": d.package_id, "version": d.version, "content_hash": d.content_hash, "fixture": d.fixture,
            "family_key": d.family_key, "vendor": d.vendor, "family_name": d.family_name, "device_key": d.device_key,
            "part_number": d.part_number, "silicon_revisions": d.silicon_revisions}


@router.get("/mcu-devices", response_model=McuDevicePage, summary=f"List the devices of the loaded MCU catalogues {S7CAT}")
def list_mcu_devices(p: PageDep, s: SessionDep) -> McuDevicePage:
    rows = McuCatalogueImpl(s.conn, s.tenant).list_devices(s.ctx)
    items, nxt = paginate(rows, lambda d: (d.package_id, d.version, d.device_key), p)
    return McuDevicePage(items=[McuDeviceOut(**_device(d)) for d in items], next_cursor=nxt)


@router.get("/mcu-devices/{package_id}/{version}/{device_key}", response_model=McuDeviceDetailOut,
            summary=f"Read one device at one silicon revision, with that revision's errata {S7CAT}")
def get_mcu_device(package_id: str, version: str, device_key: str, s: SessionDep,
                   revision: Annotated[str, Query(min_length=1, max_length=64,
                                                  description="Silicon revision; required, never defaulted")]) -> McuDeviceDetailOut:
    r = McuCatalogueImpl(s.conn, s.tenant).get_device(s.ctx, package_id, version, device_key, revision)
    return McuDeviceDetailOut(**_device(r.summary), revision=r.revision, device=r.device)


@router.get("/toolchains", response_model=ToolchainPage, summary=f"List the registered toolchains {S7CAT}")
def list_toolchains(p: PageDep, s: SessionDep, revision_id: UUID | None = None) -> ToolchainPage:
    svc = ToolchainRegistryImpl(s.conn, s.tenant)
    rows = svc.list_toolchains(s.ctx)
    e = svc.section_e(s.ctx, revision_id) if revision_id is not None else None
    items, nxt = paginate(rows, lambda t: (t.name, t.version, t.target, t.flags_hash), p)
    return ToolchainPage(items=[ToolchainOut(
        toolchain_id=t.toolchain_id, name=t.name, version=t.version, target=t.target, flags=t.flags, flags_hash=t.flags_hash,
        linker=t.linker, sdk_version=t.sdk_version, analyzer_versions=t.analyzer_versions,
        container_image_digest=t.container_image_digest, licence_status=t.licence_status, fixture=t.fixture,
        registered_at=t.registered_at, runtime_link=None if revision_id is None else runtime_link(t.container_image_digest, e))
        for t in items], next_cursor=nxt)
