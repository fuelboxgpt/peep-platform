"""Request and response bodies of the BOM, lifecycle and sourcing routes (task S6-BOM, ADR-106, ADR-107; NEW routes, PROPOSED)."""

from __future__ import annotations

import datetime as _dt
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StrictFloat, StrictInt

from peep.api.models import Strict

Kind = Literal["ENGINEERING", "PROTOTYPE", "RELEASED", "AS_BUILT"]


class BomGenerateIn(Strict):
    kind: Literal["ENGINEERING", "PROTOTYPE"] = Field(
        description="ENGINEERING or PROTOTYPE; RELEASED is generated at release (S9-REL), AS_BUILT later (A-71)")


class FormulaRefIn(Strict):
    binding_key: str = Field(min_length=1, max_length=300, description="a run's binding key, <stage path>::<ANALYSIS>")
    output: str = Field(min_length=1, max_length=300, description="the method output name")
    context_key: str = Field("DESIGN_WIDE", min_length=1, max_length=300)


class BomLineIn(Strict):
    item_path: str = Field(min_length=1, max_length=500, description="an item of the BOM, or a new item under an existing one")
    component_revision_id: UUID
    quantity_rule: Literal["FIXED", "FORMULA_REF", "PER_REFDES", "PER_PARALLEL_COUNT"] = "FIXED"
    quantity: StrictInt | StrictFloat | str | None = Field(None, description="FIXED: above zero, at most six decimals, a whole number for EA")
    unit: Literal["EA", "m", "kg", "L"] = "EA"
    formula_ref: FormulaRefIn | None = None
    quantity_factor: int = Field(1, ge=1, le=100000)
    note: str | None = Field(None, min_length=1, max_length=500)


class BomLinePatch(Strict):
    quantity: StrictInt | StrictFloat | str | None = None
    quantity_factor: int | None = Field(None, ge=1, le=100000)
    component_revision_id: UUID | None = None
    note: str | None = Field(None, min_length=1, max_length=500)


class EffectivityIn(Strict):
    predicate: dict[str, Any] = Field(description="expression AST of the evaluator language over config.<option> "
                                                  "bound to a stage path (H.8)")


class AlternateIn(Strict):
    alternate_component_revision_id: UUID
    scope: Literal["ALL", "VARIANT"] = "ALL"
    proposal_id: UUID | None = None


class ProposalIn(Strict):
    alternate_component_revision_id: UUID
    scope: Literal["ALL", "VARIANT"] = "ALL"
    rationale: str = Field(min_length=1, max_length=2000)


class AlternateApproveIn(Strict):
    impact_review: dict[str, str] = Field(description="electrical, thermal, mechanical, firmware, compliance: one "
                                                      "statement each (H.7, v2.3 §6.6)")
    impact_review_ref: str | None = Field(None, min_length=1, max_length=500)


class WaiverIn(Strict):
    component_revision_id: UUID
    reason: str = Field(min_length=1, max_length=2000)


class AlternateOut(BaseModel):
    id: UUID
    line_id: UUID
    component_revision_id: UUID
    component: str
    scope: str
    status: str
    approval_record_id: UUID | None
    impact_review_ref: str | None
    proposal_id: UUID | None
    part_approval: str
    lifecycle: str


class EffectivityOut(BaseModel):
    predicate: dict[str, Any]
    truth: Literal["T", "F", "U", "E"]


class BomLineOut(BaseModel):
    id: UUID
    item_path: str
    item_type: str
    component_revision_id: UUID
    component: str
    quantity: str
    unit: str
    quantity_rule: str
    quantity_factor: int
    formula_ref: dict[str, Any] | None
    source: str
    assignment_path: str | None
    note: str | None
    effectivity: EffectivityOut | None
    alternates: list[AlternateOut]
    part_approval: str
    lifecycle: str
    lifecycle_since: str | None
    fixture: bool


class BomItemOut(BaseModel):
    id: UUID
    item_path: str
    item_type: str
    parent_path: str | None


class BomOut(BaseModel):
    id: UUID
    revision_id: UUID
    kind: str
    root_path: str
    inputs_hash: str
    stale: bool
    stale_reasons: list[str]
    generated_at: _dt.datetime
    items: list[BomItemOut]
    lines: list[BomLineOut]


class BomSummaryOut(BaseModel):
    id: UUID
    kind: str
    root_path: str
    line_count: int
    stale: bool


class BomList(BaseModel):
    items: list[BomSummaryOut]


class FindingOut(BaseModel):
    code: str
    severity: str
    blocks_release: bool
    item_path: str | None
    component: str | None
    message: str


class ValidationOut(BaseModel):
    revision_id: UUID
    kind: str
    stale: bool
    blocks_release: bool
    findings: list[FindingOut]


class ProposalOut(BaseModel):
    id: UUID
    item_path: str
    component: str
    alternate_component: str
    scope: str
    rationale: str
    proposed_by: UUID
    proposed_by_kind: str


class ProposalList(BaseModel):
    items: list[ProposalOut]


class WaiverOut(BaseModel):
    id: UUID
    component_revision_id: UUID
    component: str
    reason: str
    approver_id: UUID


class WaiverList(BaseModel):
    items: list[WaiverOut]


class DiffOut(BaseModel):
    revision_a: UUID
    revision_b: UUID
    kind: str
    changes: list[dict[str, Any]]
    cost: dict[str, Any] | None
    impact: list[dict[str, Any]]


class SnapshotIn(Strict):
    label: str = Field(min_length=1, max_length=120)
    retrieved_at: _dt.datetime = Field(description="when the prices were taken (time-stamped, H.9)")
    currency: str = Field(min_length=3, max_length=3, pattern=r"^[A-Z]{3}$")
    fixture: bool = Field(description="true for illustrative prices (FIXTURE), false for real ones")
    csv: str = Field(min_length=1, max_length=2_000_000,
                     description="manufacturer,mpn,qty_break,unit_price,stock,lead_time_days with a header line")
    upload_ref: str | None = Field(None, min_length=1, max_length=500, description="the S6-INTEG upload it came from")


class SnapshotOut(BaseModel):
    id: UUID
    label: str
    provider: str
    retrieved_at: _dt.datetime
    currency: str
    fixture: bool
    source_sha256: str
    upload_ref: str | None
    parts: int
    unmatched: list[str]


class SnapshotList(BaseModel):
    items: list[SnapshotOut]


class LifecycleEventIn(Strict):
    lifecycle_status: Literal["PRODUCTION", "NRND", "LAST_TIME_BUY", "OBSOLETE"]
    effective_on: _dt.date
    source_note: str = Field(min_length=1, max_length=500)


class LifecycleEventOut(BaseModel):
    id: UUID
    component_id: UUID
    lifecycle_status: str
    effective_on: _dt.date
    source_note: str
    fixture: bool
    recorded_by: UUID
    created_at: _dt.datetime


class LifecycleList(BaseModel):
    current_status: str
    current_since: _dt.date | None
    items: list[LifecycleEventOut]
