"""MOD-10 firmware API bodies of S7-CAT: the MCU device catalogue (MM-10.01) and the toolchain registry (MM-10.09).

Read-only. Values of the catalogue are facts ``{value, prov}`` or ``{unknown: true}`` exactly as the package file holds
them (``contracts/schemas/domain/mcu_catalogue.schema.json``): the API adds nothing and defaults nothing.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from peep.api.models import Strict


class McuDeviceOut(Strict):
    package_id: str
    version: str
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    fixture: bool = Field(description="True when the package label says that (part of) its content is FIXTURE test data")
    family_key: str
    vendor: str | None = Field(description="None when the vendor is UNKNOWN in the package")
    family_name: str | None
    device_key: str
    part_number: str | None = Field(description="None when UNKNOWN in the package")
    silicon_revisions: list[str]


class McuDevicePage(Strict):
    items: list[McuDeviceOut]
    next_cursor: str | None


class McuDeviceDetailOut(McuDeviceOut):
    revision: dict[str, Any] = Field(description="The silicon revision asked for, with its errata (and no other revision's)")
    device: dict[str, Any] = Field(description="The device as the package holds it, without the silicon_revisions list")


class ToolchainOut(Strict):
    toolchain_id: UUID
    name: str
    version: str
    target: str
    flags: list[str]
    flags_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    linker: str | None
    sdk_version: str | None
    analyzer_versions: dict[str, str]
    container_image_digest: str | None
    licence_status: Literal["UNKNOWN", "LICENSED", "OPEN_SOURCE", "EVALUATION", "RESTRICTED"]
    fixture: bool
    registered_at: datetime
    runtime_link: Literal["MATCH", "MISMATCH", "NOT_APPLICABLE", "UNKNOWN"] | None = Field(
        description="Only when revision_id is given: the image digest against that revision's lockfile section E")


class ToolchainPage(Strict):
    items: list[ToolchainOut]
    next_cursor: str | None
