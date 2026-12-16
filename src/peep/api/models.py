"""Request and response bodies of the REST API v1 (N.2) — task CL-07b.

Field names follow the port DTOs and the N.2 examples. Quantities are ``{"value": …, "unit": "…"}`` (N.2 Format).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, field_validator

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
    """``POST /products/{product_id}/variants``. A1 (ADR-092 §2.3, OWNER-ANSWERS-R1 A-19, A-22): Mode B
    (``AUTOMOTIVE_ISO26262_ASPICE``) needs two or more people; only members that are people count. On a tenant with
    fewer than two such members, creating a Mode B variant is refused (409 ``MODE_B_NEEDS_TWO_MEMBERS``). Built by WT-1
    in its fix round."""

    variant_code: str = Field(min_length=1)
    # PH-05-CONTRACT (ADR-089 §4, ADR-090): Mode A by default; Mode B states its ASIL level
    compliance_profile: Literal["GENERAL_PE", "AUTOMOTIVE_ISO26262_ASPICE"] = "GENERAL_PE"
    asil_level: Literal["QM", "ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D", "SEooC"] | None = None


class VariantOut(BaseModel):
    variant_id: UUID
    product_id: UUID
    variant_code: str
    compliance_profile: Literal["GENERAL_PE", "AUTOMOTIVE_ISO26262_ASPICE"]
    asil_level: Literal["QM", "ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D", "SEooC"] | None
    profile_decision_ref: str | None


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


class MilestoneIn(Strict):
    """A lock-stage milestone of the design (NEW, S2-ST; S1 §7.2 I-1 record_milestone; AIB §8.2)."""
    lock_stage: Literal["PRODUCT_CONFIGURATION", "REQUIREMENTS_BASELINE", "ARCHITECTURE_SELECTION", "DESIGN_FREEZE"]


class MilestoneOut(BaseModel):
    revision_id: UUID
    lock_stage: str
    recorded_by: UUID
    recorded_at: datetime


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
    assessment: str | None = Field(None, description="UNKNOWN / PASS / FAIL from the latest current run (NEW, S2-RUN-b)")
    assessment_basis: str | None = None
    run_id: UUID | None = Field(None, description="The revision's latest calculation run at the freeze (NEW, S2-RUN-b)")
    run_current: bool | None = None


class ReleaseCheckOut(BaseModel):
    """RELEASE conditions P1–P9 evaluated without freezing and without storing (NEW, S2-REL S2REL-N-10)."""
    revision_id: UUID
    passed: bool
    preconditions: list[PreconditionOut]


class ReplayOut(BaseModel):
    """A stored replay of a frozen revision (NEW, S2-REL; S1 I-9 ReplayReport; DR-062)."""
    id: UUID
    revision_id: UUID
    outcome: str = Field(description="REPRODUCED / REPRODUCED_WITHIN_TOLERANCE / NOT_REPRODUCED / PARTLY_REPLAYED / "
                                     "NOTHING_TO_REPLAY / INTEGRITY_FAILURE")
    lockfile_hash: str | None
    integrity: dict[str, Any]
    runtime: dict[str, Any] = Field(description="pinned section E (or null), the running software, every difference")
    runs: list[dict[str, Any]]
    created_at: datetime


class VerificationOut(BaseModel):
    revision_id: UUID
    lockfile_hash_ok: bool
    package_hashes_ok: bool
    structure_hashes_ok: bool
    content_hash_ok: bool
    method_hashes_ok: bool = Field(True, description="section C method hashes and resolutions (NEW, S2-REL)")
    component_hashes_ok: bool = Field(True, description="section D content hashes recomputed (NEW, S3-COMP)")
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


class StageRecordOut(BaseModel):
    """One recorded stage instantiation (N-122). ``counts`` is null when the stage was not built (UNDETERMINED): the
    counts of a structure that does not exist are not 0, they are absent (PR-UI01B-013)."""

    stage_path: str
    topology_revision: str
    outcome: str
    structure_hash: str
    instantiated_structure_hash: str | None
    counts: dict[str, int] | None
    findings: list[FindingOut]


class StagePage(BaseModel):
    items: list[StageRecordOut]
    next_cursor: str | None


class BindingIn(Strict):
    port_a: UUID
    port_b: UUID


class NotConnectedIn(Strict):
    """Declare one terminal NOT_CONNECTED, with the reason (NEW, task UI-02; S2ST-N-04 PROPOSED; S1 §7.2 I-8
    ``declare_not_connected``). The reason is the engineer's statement; it is never defaulted."""
    terminal_path: str = Field(min_length=1, description="Terminal path, e.g. sys/inverter[1]/leg[A]/S_hi.TH_CASE")
    reason: str = Field(min_length=1, max_length=2000, pattern=r"\S", description=(
        "Why the terminal is left unconnected; at most 2000 characters (UI02-N-21, PROPOSED); stored trimmed"))


class NotConnectedOut(BaseModel):
    id: UUID
    revision_id: UUID
    terminal_path: str
    reason: str
    declared_by: UUID


class ValidationOut(BaseModel):
    revision_id: UUID
    findings: list[FindingOut]


class ElementOut(BaseModel):
    path: str | None = None
    kind: str                                    # DESIGN_OBJECT | PORT_INSTANCE | NET_INSTANCE | TERMINAL
    id: UUID | None = None                       # terminals are virtual: no id (I-2)
    # NEW N-119 (APPROVED owner 2026-12-08): filled in the list form of GET /elements (without ?path=)
    type_key: str | None = Field(None, description="Object type key, port type key or net domain (N-119)")
    topology: str | None = Field(None, description="Stage roots: the topology reference they were instantiated from (N-119)")
    merged_into: UUID | None = Field(None, description="Nets merged by a binding: the net they now belong to (N-119)")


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
    named_points: dict[str, dict[str, Any]] = Field(min_length=1, description=(
        "At least one operating point (PR-UI02-012, PROPOSED): an envelope without points is refused"))


class ContextsOut(BaseModel):
    contexts: list[EntityOut]


class GenerationIn(Strict):
    """N.2 ``POST /envelopes/{id}:generate`` body (NEW form, S3-ENV, DR-071 PROPOSED): the envelope's generation
    specification. Checked field by field by the service (422 REQ_SCHEMA_INVALID naming the field)."""

    ranges: dict[str, dict[str, Any]] = Field(
        default_factory=dict, description='Per operating variable: {"lo": number|null, "hi": number|null, "unit": str, '
        '"binds": {"definition": key, "path": element path}?}; null is an UNKNOWN bound (never defaulted)')
    generators: list[dict[str, Any]] | None = Field(
        None, description='Required (an empty list removes every generated point; no body regenerates the stored '
        'specification). Each: {"key", "kind": "CORNERS", "variables": [...], "exclude": [{var: "lo"|"hi"}]} | '
        '{"key", "kind": "SWEEP", "variables": {var: {"steps": n} | {"values": [...]}}, "exclude": [{var: number}]} | '
        '{"key", "kind": "NAMED", "points": {NAME: {var: number|null}}}')
    max_points: int | None = Field(None, description="At most this many points (1…1000; default the platform limit 1000)")


class GeneratedPointOut(BaseModel):
    key: str
    generator: str
    kind: str
    variables: dict[str, Any]
    generation: dict[str, Any] = Field(description="generator, kind, envelope_version, generator_version, coordinates")


class EnvelopeOut(BaseModel):
    id: UUID
    revision_id: UUID
    key: str
    variables: dict[str, Any]
    generation: dict[str, Any] | None = Field(
        description="spec, version (the envelope version, E.6), generator_version, last_regeneration; null without one")
    points: list[GeneratedPointOut] = Field(description="generated operating points, by key")
    named_points: list[str] = Field(description="keys of the envelope's hand-made named points")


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


class ImpactSummaryOut(BaseModel):
    """N.2 example ``impact {stale_runs, stale_constraint_results, preview}`` (RC-088 option c; NEW, S3-IMP, PROPOSED)."""
    stale_runs: int = Field(description="runs of the revision with at least one CALC_STALE result after the save")
    stale_outputs: int
    stale_constraint_results: int
    newly_stale_outputs: int = Field(description="method outputs that this save made stale")
    newly_stale_constraint_results: int = Field(description="rule results that this save made stale")
    completeness: str = Field(description="COMPLETE, or INCOMPLETE when a run has no input fingerprints (P.4) or the "
                              "plan resolves a method that reads every context without the context_scope marker "
                              "(PR-S3ST-002); never COMPLETE when a stale result may be missing")
    preview: str = Field(description="the impact report of the revision (GET)")


class EnvelopeSummaryOut(BaseModel):
    """One envelope of a revision without its points (PR-S3ENV-007: bounded list; the points are on GET /envelopes/{id})."""
    id: UUID
    revision_id: UUID
    key: str
    variables: dict[str, Any]
    generation: dict[str, Any] | None
    generated_points: int = Field(description="number of generated operating points")
    named_points: list[str] = Field(description="keys of the envelope's hand-made named points")


class GenerationOut(BaseModel):
    """Result of ``POST /envelopes/{id}:generate`` (S3-ENV): the envelope, what changed and why, and what it made stale."""
    envelope: EnvelopeOut
    added: list[str]
    removed: list[str]
    kept: list[str]
    moved: list[str] = Field(default_factory=list, description="kept NAMED points whose coordinates changed: they keep "
                             "their key and their results go stale (NEW, S3-ST, PR-S3ST-008)")
    reasons: dict[str, str] = Field(description="point key -> why it was added, removed or moved")
    changed: bool
    impact: ImpactSummaryOut


class ParametersOut(BaseModel):
    written: list[WrittenOut]
    impact: ImpactSummaryOut | None = Field(None, description=(
        "What the save made stale (NEW, S3-IMP, PROPOSED; N.2 example, RC-088). Null only when the impact could not "
        "be computed; the save itself is committed either way"))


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


# ------------------------------------------------------------------ web UI reads (task UI-01b; NEW N-113, N-114, N-120, N-121)
class ContextOut(BaseModel):
    id: UUID
    key: str
    context_type: str
    legacy_key: str | None
    envelope_key: str | None
    variables: dict[str, Any] = Field(description="Operating variables; an undefined one is the string \"UNKNOWN\"")
    generation: dict[str, Any] | None = Field(None, description="Generation record of a generated point (S3-ENV); null "
                                              "for a hand-made context")


class ContextPage(BaseModel):
    items: list[ContextOut]
    next_cursor: str | None


class ValueOut(BaseModel):
    form: str
    value: float | bool | str | None = None
    lo: float | None = None
    hi: float | None = None
    unit: str | None = None


class ParameterOut(BaseModel):
    id: UUID
    path: str | None = Field(description="Element path; null only if it cannot be read")
    bindable_kind: str
    definition: str
    definition_version: str
    context: str
    behaviour: str
    configurability: str
    lock_stage: str
    status: str
    provenance: str
    source_ref: str | None
    fixed_level: str | None
    missing_data_reason: str | None
    override_reason: str | None
    value: ValueOut | None = Field(description="Null when the status is UNKNOWN (never 0)")


class ParameterPage(BaseModel):
    items: list[ParameterOut]
    next_cursor: str | None


class DefinitionOut(BaseModel):
    key: str
    package_id: str
    package_version: str
    bindable_kind: str
    applies_to: list[str]
    quantity_identity: str
    unit: str
    value_forms: list[str]
    enum_values: list[str] | None
    contexts: list[str]
    behaviour: str
    configurability: str
    source: str | None


class DefinitionPage(BaseModel):
    items: list[DefinitionOut]
    next_cursor: str | None


class IndexDomainOut(BaseModel):
    key: str
    default_values: list[str] | None = Field(description="The package's default values; null: none given")


class ConfigOptionOut(BaseModel):
    name: str
    values_named: list[str] = Field(description="Literals the package's applicability expressions compare this option "
                                    "against; not a complete list of allowed values")


class TopologyOut(BaseModel):
    ref: str
    key: str
    variant: str
    revision: str
    conversion_function: str
    family: str
    level_count: int | None
    isolation: str
    power_flow_capability: str
    root_type: str
    package_ref: str
    label: str
    fixture: bool
    index_domains: list[IndexDomainOut]
    config_options: list[ConfigOptionOut]


class RootTypeOut(BaseModel):
    key: str
    package_ref: str
    label: str
    fixture: bool
    index_domains: list[IndexDomainOut]


class TopologyPage(BaseModel):
    items: list[TopologyOut]
    next_cursor: str | None
    system_root_types: list[RootTypeOut] = Field(description="Object types that can be a system root: COMPOSITE types "
                                                 "that are neither a topology root nor a slot child (GC-02)")


# ------------------------------------------------------------------ S2-METH methods and analysis plan (DR-055)
class MethodOut(BaseModel):
    method: str
    version: str
    status: str
    kind: str
    fidelity: str
    object_type: str
    package_id: str
    package_version: str
    method_hash: str
    fixture: bool
    inputs: list[dict]
    outputs: list[dict]
    assumptions: list[str]
    sources: list[str]


class MethodPage(BaseModel):
    items: list[MethodOut]
    next_cursor: str | None


class ResolutionOut(BaseModel):
    method: str
    resolution_mode: str
    candidate_set_hash: str
    selected_by: UUID | None


class AnalysisOut(BaseModel):
    stage_path: str
    topology: str
    analysis: str
    binding_key: str
    required: bool
    candidates: list[dict]
    requested: bool
    resolution: ResolutionOut | None


class AnalysisPage(BaseModel):
    items: list[AnalysisOut]
    next_cursor: str | None


class AnalysisItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stage_path: str
    analysis: str


class AnalysesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    analyses: list[AnalysisItemIn]


class AnalysesOut(BaseModel):
    items: list[AnalysisOut]


class ResolveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stage_path: str
    analysis: str
    method: str | None = None


# ---------------------------------------------------------------------- requirements and allocations (S2-RUN-a)
class RequirementIn(BaseModel):
    """Fields of a requirement (FR-REQ-002 subset; S2-RUN-a). On PUT the key comes from the path.

    A1 (ADR-092 §2.2, OWNER-ANSWERS-R1 A-24): in Mode B, a write by a user without the AUTHOR role is refused (403
    ``APPROVAL_POLICY_VIOLATION``). Built by WT-1 in its fix round."""
    model_config = ConfigDict(extra="forbid")
    key: str | None = None
    statement: str
    rationale: str | None = None
    priority: str | None = None
    acceptance_criterion: str | None = None
    verification_method: str
    source: str | None = None
    relation: str
    value: StrictInt | StrictFloat | None = None
    lo: StrictInt | StrictFloat | None = None
    hi: StrictInt | StrictFloat | None = None
    unit: str | None = None
    unknown_reason: str | None = None


class RequirementOut(BaseModel):
    id: UUID = Field(description="Entity id (kind REQUIREMENT_REVISION): names the requirement as a trace end, review "
                     "subject or work product (PH-05 amendment A1, ADR-092 §2.6)")
    key: str
    statement: str
    rationale: str | None
    priority: str | None
    acceptance_criterion: str | None
    verification_method: str
    source: str
    relation: str
    value: float | None
    lo: float | None
    hi: float | None
    unit: str | None
    unknown_reason: str | None


class RequirementPage(BaseModel):
    items: list[RequirementOut]
    next_cursor: str | None


class AllocationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requirement: str
    kind: str
    stage_path: str
    input_definition: str
    input_bind: str
    constraint_key: str | None = None
    analysis_key: str | None = None
    checked_definition: str | None = None
    checked_bind: str | None = None
    comparator: str | None = None
    severity: str | None = None


class ConstraintInstanceOut(BaseModel):
    id: UUID
    constraint_key: str
    definition: dict
    inputs: dict
    definition_hash: str


class AllocationOut(AllocationIn):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    instance: ConstraintInstanceOut
    findings: list[str]
    blocking: list[bool]     # one flag per finding: true blocks the freeze (PR-S2RUNA-013)


class AllocationPage(BaseModel):
    items: list[AllocationOut]
    next_cursor: str | None


# ---------------------------------------------------------------------- calculation runs (S2-RUN-b)
class RunStalenessOut(BaseModel):
    current: bool = Field(description=("run level (S2, unchanged): the run's input snapshot and plan hash equal the "
                                       "revision's now; a run with a stale result is never current"))
    fingerprinted: bool = Field(description="the run stored input fingerprints (false: stored before S3-IMP)")
    stale_outputs: int
    stale_constraint_results: int
    revision_state: str


class StaleOutputOut(BaseModel):
    binding_key: str
    output: str
    definition: str
    context_key: str
    reasons: list[str]


class StaleResultOut(BaseModel):
    id: UUID
    constraint_instance_id: UUID
    constraint_key: str
    stage_path: str
    context_key: str | None
    reasons: list[str]


class ImpactRunOut(BaseModel):
    run_id: UUID
    status: str
    current: bool
    fingerprinted: bool
    stale_outputs: list[StaleOutputOut]
    stale_constraint_results: list[StaleResultOut]


class ImpactReportOut(BaseModel):
    """Computational impact (P.4 ``computational``; NEW, S3-IMP, PROPOSED)."""
    revision_id: UUID
    revision_state: str
    state_fingerprint: str | None = Field(description="hash of every input fingerprint the revision supplies now")
    completeness: str
    note: str | None = None
    stale_runs: int
    stale_outputs: int
    stale_constraint_results: int
    by_definition: list[dict] = Field(description="stale method outputs counted per output definition (P.4)")
    runs: list[ImpactRunOut]


class ChangeOut(BaseModel):
    path: str
    definition: str
    context: str


class ImpactPreviewOut(BaseModel):
    """What the changes would make stale among the results that are current now (P.4 ``preview_impact``; N.2
    ``GET /revisions/{id}/impact-preview``; read-only; NEW, S3-IMP, PROPOSED)."""
    revision_id: UUID
    revision_state: str
    changes: list[ChangeOut]
    completeness: str
    note: str | None = None
    would_stale_runs: int
    would_stale_outputs: int
    would_stale_constraint_results: int
    runs: list[ImpactRunOut]


class DependencyEdgeIn(Strict):
    """An authored dependency edge (AIB §14.3 ``dependency_edge`` origin AUTHORED; NEW, S3-ST, OI-068, PROPOSED). No
    kind can be authored yet: VALUE_DEPENDENCY is derived by the planner (N-15); the trace graph is OD-14."""
    edge_kind: str = Field(min_length=1, max_length=80)
    source: str = Field(min_length=1, max_length=400, description="what depends (an element path or binding)")
    target: str = Field(min_length=1, max_length=400, description="what it depends on")


class RunOut(BaseModel):
    id: UUID
    revision_id: UUID
    status: str
    idempotency_key: str
    plan_hash: str
    input_snapshot_hash: str
    lockfile_hash: str
    output_hash: str | None
    runtime_manifest: dict
    findings: list[str]
    revision_state: str
    started_at: datetime
    completed_at: datetime
    assessment: str | None
    assessment_reasons: list[str]
    counts: dict
    assessment_coverage: dict | None = Field(None, description=(
        "What the verdict covers (NEW, S2-ST, PROPOSED): scope ALLOCATED_RULES_ONLY and the HARD rules of the pinned "
        "topologies that no allocation instantiated, so they were not evaluated. Null for a FAILED run and for a run "
        "stored before migration 0014"))
    staleness: RunStalenessOut | None = Field(None, description="Filled by GET /runs/{id} (NEW, S3-IMP, PROPOSED)")


STALE_DOC = ("CALC_STALE (NEW, S3-IMP, PROPOSED; P.2): an input this result was computed from differs from what the "
             "revision supplies now, or a result it read from is stale. False for a frozen revision (ST-8)")


class RunOutputOut(BaseModel):
    binding_key: str
    method: str
    output: str
    definition: str
    context_key: str
    value: float | None
    unit: str | None
    status: str
    calc_stale: bool = Field(False, description=STALE_DOC)
    stale_reasons: list[str] = Field(default_factory=list)


class ConstraintResultOut(BaseModel):
    id: UUID
    constraint_instance_id: UUID
    constraint_key: str
    stage_path: str
    severity: str
    context_key: str | None
    result: str
    code: str | None
    margin: float | None
    margin_unit: str | None
    relative_margin: float | None
    governing_context_key: str | None
    explanation: dict
    calc_stale: bool = Field(False, description=STALE_DOC)
    stale_reasons: list[str] = Field(default_factory=list)


class RunResultsOut(BaseModel):
    run_id: UUID
    method_outputs: list[RunOutputOut]
    results: list[ConstraintResultOut]


class EvidenceLinkOut(BaseModel):
    target_kind: str = Field(description="CONSTRAINT_RESULT or METHOD_OUTPUT")
    result_id: UUID | None = None
    binding_key: str | None = None
    output: str | None = None
    definition: str | None = None
    element_path: str
    element_kind: str
    context_key: str | None = Field(None, description="null: one result over the envelope")
    governing_context_key: str | None = None


class EvidenceOut(BaseModel):
    id: UUID
    run_id: UUID
    evidence_type: str
    fidelity: str
    status: str
    artifact_id: UUID
    sha256: str
    size_bytes: int
    media_type: str
    document: dict = Field(description="The artefact (canonical JSON), re-hashed on read")
    links: list[EvidenceLinkOut] = Field(default_factory=list, description=(
        "What the evidence supports: each stored rule result and method output with its design element path and "
        "operating context (NEW, S2-ST, PROPOSED; S1 T2-11 / P-24). Empty for evidence stored before migration 0014"))
