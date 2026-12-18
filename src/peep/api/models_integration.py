"""Response bodies of the integration gateway routes (MOD-16, Q.5; task S6-INTEG, ADR-096). NEW, PROPOSED."""

from __future__ import annotations

import datetime as _dt
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class UploadOut(BaseModel):
    id: UUID
    operation: str
    filename: str = Field(description="The client's file name, last path part only; a label, never a path")
    sha256: str = Field(description="SHA-256 of the received bytes (never of the name), Q.5 step 1")
    size_bytes: int
    detected_type: str = Field(description="Content type identified from the bytes (Q.5 step 2), e.g. JSON, ZIP")
    status: Literal["ACCEPTED", "REJECTED"]
    reason_code: str | None = Field(description="Catalogued code of a rejection; null when ACCEPTED")
    reason: str | None
    scan_status: Literal["SCAN_NOT_CONFIGURED", "NOT_RUN", "CLEAN", "INFECTED"] = Field(
        description="Q.5 step 3. SCAN_NOT_CONFIGURED: no malware scanner is configured (engine TBD, R.3) — the file "
                    "was not scanned; this is never a pass")
    scan_engine: str | None
    sandbox: dict[str, Any] = Field(description="Isolation the parser worker reached and the limits it ran under "
                                                "(network NAMESPACE+GUARD or GUARD; seccomp and read-only root not "
                                                "built: false)")
    parsed: dict[str, Any] | None = Field(description="Parser summary of an ACCEPTED file")
    artifact_id: UUID | None = Field(description="Artefact (artefact store of WP2) the ACCEPTED bytes were promoted to")
    manual_package_id: UUID | None
    uploaded_by: UUID
    created_at: _dt.datetime


class UploadPage(BaseModel):
    items: list[UploadOut]
    next_cursor: str | None


class OperationOut(BaseModel):
    name: str
    allowed_types: list[str]
    max_bytes: int
    description: str


class AdapterOut(BaseModel):
    id: UUID
    adapter_key: str
    version: str
    tool_version_range: str
    operations: dict[str, list[str]] = Field(description="operation -> lossy fields (fields the adapter does not keep)")


class ToolOut(BaseModel):
    id: UUID
    key: str
    name: str
    licence_model: str = Field(description="Declared by the adapter: OPEN_SOURCE, FREEWARE, COMMERCIAL or UNKNOWN")
    licence_status: str = Field(description="Observed at discovery or execution (N.9), never assumed: UNKNOWN, "
                                            "NOT_REQUIRED, LICENSED, UNLICENSED. The licence audit is the owner's "
                                            "(OD-006)")
    licence_observed_at: _dt.datetime | None
    install_status: Literal["AVAILABLE", "UNAVAILABLE"]
    installed_version: str | None
    discovered_at: _dt.datetime
    fixture: bool
    adapters: list[AdapterOut]


class ToolList(BaseModel):
    items: list[ToolOut]
    operations: list[OperationOut] = Field(description="Import operations the upload route accepts")


class ExecutionEventOut(BaseModel):
    seq: int
    state: str
    reason_code: str | None
    reason: str | None
    licence_status: str | None
    outputs: list[dict[str, Any]] | None
    at: _dt.datetime


class ToolExecutionOut(BaseModel):
    id: UUID
    operation: str
    state: str = Field(description="N.6 state of the newest event")
    reason_code: str | None
    requirement: dict[str, Any]
    tool_id: UUID | None
    adapter_version_id: UUID | None
    tool_version: str | None
    inputs: list[dict[str, Any]]
    parameters_hash: str
    requested_by: UUID
    created_at: _dt.datetime
    events: list[ExecutionEventOut]
