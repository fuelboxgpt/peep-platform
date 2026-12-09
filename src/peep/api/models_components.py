"""Request and response bodies of the component library, assignment and rule-instance routes (task S3-COMP, DR-066)."""

from __future__ import annotations

import datetime as _dt
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StrictFloat, StrictInt

from peep.api.models import Strict


class QuantityIn(Strict):
    value: float
    unit: str = ""


class ManufacturerIn(Strict):
    key: str = Field(pattern=r"^[A-Z0-9][A-Z0-9_-]{1,39}$")
    name: str = Field(min_length=1, max_length=200)
    fixture: bool = Field(description="FIXTURE: an illustrative manufacturer, never a real one (S3-Q2 a)")


class ManufacturerOut(BaseModel):
    id: UUID
    key: str
    name: str
    fixture: bool


class ManufacturerList(BaseModel):
    items: list[ManufacturerOut]


class ComponentIn(Strict):
    manufacturer: str = Field(min_length=2, description="manufacturer key")
    mpn: str = Field(min_length=1, max_length=100)
    component_class: Literal["POWER_SEMICONDUCTOR", "CAPACITOR", "MAGNETIC", "GATE_DRIVER", "SENSOR", "CONTROLLER",
                             "PROTECTION", "INTERCONNECT"]
    component_type: str = Field(min_length=2, max_length=40)
    description: str | None = Field(None, min_length=1, max_length=1000)


class ComponentRevisionSummary(BaseModel):
    id: UUID
    spec_revision: str
    state: str
    approval: str
    version: int


class ComponentOut(BaseModel):
    id: UUID
    manufacturer: str
    mpn: str
    mpn_normalised: str
    component_class: str
    component_type: str
    description: str | None
    fixture: bool
    ordering_codes: list[str]
    revisions: list[ComponentRevisionSummary]


class ComponentPage(BaseModel):
    items: list[ComponentOut]
    next_cursor: str | None


class OrderingCodeIn(Strict):
    code: str = Field(min_length=1, max_length=100)


class OrderingCodeOut(BaseModel):
    component_id: UUID
    code_normalised: str


class DatasheetIn(Strict):
    revision_label: str = Field(min_length=1, max_length=60)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$", description="SHA-256 of the datasheet PDF (H.3)")
    retrieved_on: _dt.date
    source_url: str | None = Field(None, min_length=1, max_length=2000)


class IdOut(BaseModel):
    id: UUID


class RevisionIn(Strict):
    spec_revision: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")
    datasheet_id: UUID


class FactIn(Strict):
    key: str = Field(min_length=1, max_length=64, description="spec-fact key of peep.components.vocabulary")
    designator: Literal["MIN", "TYP", "MAX", "NOM"]
    value: StrictInt | StrictFloat = Field(description="a JSON number; text and true/false are refused (PR-S3COMP-013)")
    unit: str = ""
    conditions: dict[str, QuantityIn] = Field(default_factory=dict, description="typed test conditions (H.2)")
    source: dict[str, Any] = Field(description="datasheet page (required), table or figure, region, note (H.3)")


class FactOut(BaseModel):
    id: UUID
    key: str
    designator: str
    value: float
    unit: str
    conditions: dict[str, Any]
    source: dict[str, Any]
    status: str


class CurveIn(Strict):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    curve: dict[str, Any] = Field(description="D.8 curve: axes [{name, unit, interpolation, values}], value {name, "
                                              "unit, values}, extrapolation (default FORBIDDEN), designator, "
                                              "conditions, source, digitisation")


class CurveOut(BaseModel):
    id: UUID
    key: str
    document: dict[str, Any]
    status: str


class ComponentRevisionOut(BaseModel):
    id: UUID
    component_id: UUID
    reference: str = Field(description="mfr:MPN#spec_revision (B.8)")
    spec_revision: str
    datasheet: dict[str, Any]
    state: str
    approval: str
    content_hash: str | None
    version: int
    fixture: bool
    component_type: str
    component_class: str
    facts: list[FactOut]
    curves: list[CurveOut]


class EntryOut(BaseModel):
    id: UUID
    version: int


class ReviewIn(Strict):
    target_kind: Literal["fact", "curve"]
    target_id: UUID
    status: Literal["REVIEW_REQUIRED", "VERIFIED_FROM_DATASHEET", "CHARACTERIZED"]
    note: str | None = Field(None, min_length=1, max_length=2000)
    evidence_ref: str | None = Field(None, min_length=1, max_length=500)


class CurvePointIn(Strict):
    point: dict[str, QuantityIn]


class CurvePointOut(BaseModel):
    value: float | None
    unit: str
    status: str = Field(description="OK or OUT_OF_MODEL_RANGE (D.8: extrapolation FORBIDDEN unless declared)")
    note: str | None


class AssignmentIn(Strict):
    path: str = Field(min_length=1, description="element path of a leaf position, e.g. sys/inverter[1]/leg[A]/S_hi")
    component_revision_id: UUID
    multiplicity: int = Field(1, ge=1, le=1000, description="equal parallel devices (OD-08 a)")


class AssignmentOut(BaseModel):
    id: UUID
    path: str
    object_type: str
    component_role: str | None
    component_revision_id: UUID
    component_revision: str
    multiplicity: int
    current_sharing: str
    approval: str
    fixture: bool
    content_hash: str


class AssignmentList(BaseModel):
    items: list[AssignmentOut]


class RuleInstanceIn(Strict):
    stage_path: str = Field(min_length=1)
    constraint_key: str = Field(pattern=r"^TC-[0-9]{2}$|^[a-z][a-z0-9_.]*$")


class RuleInstanceOut(BaseModel):
    id: UUID
    constraint_key: str
    stage_path: str
    object_path: str
    definition_hash: str


class RuleInstanceList(BaseModel):
    items: list[RuleInstanceOut]
