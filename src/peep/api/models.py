"""Request and response bodies of the REST API v1 (N.2) — task CL-07b.

Field names follow the port DTOs and the N.2 examples. Quantities are ``{"value": …, "unit": "…"}`` (N.2 Format).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from peep.shared.ids import TopologyRevisionRef


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ------------------------------------------------------------------ workspace (MOD-02)
class ProjectIn(Strict):
    project_code: str = Field(min_length=1)
    name: str = Field(min_length=1)


class ProjectOut(BaseModel):
    project_id: UUID
    organisation_id: UUID
    project_code: str
    name: str


class ProductIn(Strict):
    project_id: UUID
    product_code: str = Field(min_length=1)
    name: str = Field(min_length=1)


class ProductOut(BaseModel):
    product_id: UUID
    project_id: UUID
    product_code: str
    name: str


class VariantIn(Strict):
    variant_code: str = Field(min_length=1)


class VariantOut(BaseModel):
    variant_id: UUID
    product_id: UUID
    variant_code: str


class ProjectPage(BaseModel):
    items: list[ProjectOut]
    next_cursor: str | None


class ProductPage(BaseModel):
    items: list[ProductOut]
    next_cursor: str | None


class VariantPage(BaseModel):
    items: list[VariantOut]
    next_cursor: str | None


# ------------------------------------------------------------------ revisions (MOD-14)
class DraftIn(Strict):
    parent_revision_id: UUID | None = None


class RevisionStateOut(BaseModel):
    revision_id: UUID
    state: str


class PinnedPackageOut(BaseModel):
    package_id: str
    version: str
    label: str
    fixture: bool


class RevisionOut(BaseModel):
    revision_id: UUID
    variant_id: UUID
    parent_revision_id: UUID | None
    state: str
    freeze_class: str | None
    version: int = Field(description="Edit-check version (NEW N-115); send it back as If-Match: \"rev-<version>\"")
    etag: str = Field(description="The same version in ETag form, e.g. \"rev-3\"")
    created_at: datetime
    created_by: UUID
    frozen_at: datetime | None
    rejected_at: datetime | None
    content_hash: str | None
    lockfile_hash: str | None
    fixture: bool = Field(description="True when any package pinned by this revision is FIXTURE-labelled (NEW N-116)")
    packages: list[PinnedPackageOut] = Field(description="Packages pinned in lockfile section A")


class RevisionPage(BaseModel):
    items: list[RevisionOut]
    next_cursor: str | None


class ReturnIn(Strict):
    comments: str = Field(min_length=1)


class RejectIn(Strict):
    reason: str = Field(min_length=1)


class FreezeIn(Strict):
    freeze_class: Literal["WORKING", "RELEASE"]


class PreconditionOut(BaseModel):
    precondition: str
    passed: bool
    findings: list[str]


class FreezeOut(BaseModel):
    revision_id: UUID
    freeze_class: str
    passed: bool
    preconditions: list[PreconditionOut]
    content_hash: str | None
    lockfile_hash: str | None


class VerificationOut(BaseModel):
    revision_id: UUID
    lockfile_hash_ok: bool
    package_hashes_ok: bool
    structure_hashes_ok: bool
    content_hash_ok: bool
    mismatches: list[str]


# ------------------------------------------------------------------ structure (MOD-05 DS)
class SystemRootIn(Strict):
    root_type_key: str = Field(min_length=1)
    package_ref: str = Field(pattern=r"^[a-z][a-z0-9_.]*@\d+\.\d+\.\d+$")


class EntityOut(BaseModel):
    id: UUID
    kind: str
    revision_id: UUID


class StageIn(Strict):
    stage_path: str = Field(min_length=1)
    topology: str
    configuration: dict[str, Any]

    @field_validator("topology")
    @classmethod
    def _topology(cls, v: str) -> str:
        TopologyRevisionRef(v)                    # ValueError → 422 REQ_SCHEMA_INVALID
        return v


class FindingOut(BaseModel):
    code: str
    severity: str
    element_path: str | None = None
    message: str = ""


class StagePortOut(BaseModel):
    path: str
    port_type: str
    members: list[str]


class StageOut(BaseModel):
    """As ``contracts/schemas/domain/stage_instance.schema.json`` (``stage_to_json``)."""

    revision: UUID
    stage_path: str
    topology_revision: str
    outcome: str
    structure_hash: str
    instantiated_structure_hash: str | None
    counts: dict[str, int]
    ports: list[StagePortOut]
    findings: list[FindingOut]


class BindingIn(Strict):
    port_a: UUID
    port_b: UUID


class ValidationOut(BaseModel):
    revision_id: UUID
    findings: list[FindingOut]


class ElementOut(BaseModel):
    path: str | None = None
    kind: str                                    # DESIGN_OBJECT | PORT_INSTANCE | NET_INSTANCE | TERMINAL
    id: UUID | None = None                       # terminals are virtual: no id (I-2)


class ElementPage(BaseModel):
    items: list[ElementOut]
    next_cursor: str | None


# ------------------------------------------------------------------ contexts and parameters (MOD-05 PC)
class ContextIn(Strict):
    context_type: str = Field(min_length=1)
    key: str = Field(min_length=1)
    variables: dict[str, Any] = Field(default_factory=dict)


class EnvelopeIn(Strict):
    key: str = Field(min_length=1)
    variables: dict[str, Any]
    named_points: dict[str, dict[str, Any]]


class ContextsOut(BaseModel):
    contexts: list[EntityOut]


class ValueIn(Strict):
    """N.2: ``{"form": "SCALAR", "value": 415, "unit": "V"}``. INTERVAL uses ``lo``/``hi``; BOOLEAN and ENUM ``value``."""

    form: Literal["SCALAR", "INTERVAL", "BOOLEAN", "ENUM"]
    value: float | bool | str | None = None
    lo: float | None = None
    hi: float | None = None
    unit: str | None = None


class ProvenanceIn(Strict):
    kind: str = Field(min_length=1)
    ref: str | None = None


class ParameterItemIn(Strict):
    path: str = Field(min_length=1)
    definition: str = Field(min_length=1)
    context: str = Field(min_length=1)
    behaviour: str
    configurability: str
    lock_stage: str
    status: str
    provenance: ProvenanceIn
    value: ValueIn | None = None
    fixed_level: str | None = None
    missing_data_reason: str | None = None
    override_reason: str | None = None


class ParametersIn(Strict):
    values: list[ParameterItemIn] = Field(min_length=1)


class WrittenOut(BaseModel):
    instance_id: UUID
    path: str
    definition: str
    context: str


class ParametersOut(BaseModel):
    written: list[WrittenOut]


class TicketIn(Strict):
    install_key: str = Field(min_length=1)


class TicketOut(BaseModel):
    ticket: str
    expires_in: int
    login_url: str


class SessionOut(BaseModel):
    user_id: UUID
    tenant_id: UUID
    organisation_id: UUID
    display_name: str
    auth_mode: str


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    database: bool
    identity_installed: bool
    packages_complete: bool | None = Field(None, description="False when a shipped knowledge package is not loaded "
                                           "(details in GET /packages); null when the database or the local identity cannot be read (PKG-01)")


class ProblemOut(BaseModel):
    """RFC 9457 Problem Details with the N.2 members ``code``, ``correlation_id`` and ``field_errors`` (N.7 catalogue)."""

    type: str
    title: str
    status: int
    code: str
    detail: str
    correlation_id: str
    field_errors: list[dict[str, Any]]
    retryable: str
    user_message: str
    element_path: str | None = None
    details: dict[str, Any] | None = None


# ------------------------------------------------------------------ knowledge packages (MOD-04; NEW N-110, PKG-01)
class PackageOut(BaseModel):
    package_version_id: UUID
    package_id: str
    version: str
    package_type: str
    scope: str
    content_hash: str
    label: str = Field(description="The package's own label, as published")
    fixture: bool = Field(description="True when the label says that (part of) the content is FIXTURE test data")
    published_at: datetime


class ShippedProblemOut(BaseModel):
    file: str
    package: str | None
    code: str
    message: str


class PackagePage(BaseModel):
    items: list[PackageOut]
    next_cursor: str | None
    shipped_complete: bool = Field(description="False when a package shipped with PEEP is not loaded (owner decision "
                                   "'Start, but show a warning', PKG-01)")
    shipped_problems: list[ShippedProblemOut]
