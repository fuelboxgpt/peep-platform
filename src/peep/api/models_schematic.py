"""Request and response bodies of the electrical design (MOD-09), symbol library and pin-map routes (task S6-SCH)."""

from __future__ import annotations

import json
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StrictFloat, StrictInt, model_validator

from peep.api.models import Strict

SYMBOL_REF = r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)*@(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*):[A-Z][A-Z0-9_]{0,63}$"
REFDES = r"^[A-Z]{1,4}[1-9][0-9]{0,4}$"
PIN = r"^[A-Za-z0-9_+-]{1,16}$"
NET = r"^[A-Za-z0-9_+/~.#\[\]-]{1,128}$"
GROUP = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$"


# ------------------------------------------------------------------ symbol libraries and pin maps
class SymbolLibraryOut(BaseModel):
    package_version_id: UUID
    package_id: str
    version: str
    fixture: bool
    symbols: list[str]
    content_hash: str


class SymbolLibraryList(BaseModel):
    items: list[SymbolLibraryOut]


class SymbolPinOut(BaseModel):
    number: str
    name: str
    electrical_type: str
    functional_role: str | None
    terminal: str | None
    unit: int


class SymbolOut(BaseModel):
    ref: str
    key: str
    refdes_prefix: str
    units: int
    fixture: bool
    pins: list[SymbolPinOut]



#: free-form JSON in a request body (net-class rules, lists) is bounded at the edge (PR-S6-SCH-014): nesting depth of the
#: whole body (the body object is level 1, so a net class's ``rules`` may nest MAX_BODY_DEPTH - 1 levels; the database
#: CHECK on sch.net_class.rules allows the same) and the number of values
MAX_BODY_DEPTH = 17
MAX_BODY_NODES = 20000


def _unstorable(value: Any) -> str | None:
    """Why a request body cannot be stored, or None: a string anywhere with a NUL or an unpaired surrogate (PostgreSQL
    text and jsonb hold neither), nesting deeper than MAX_BODY_DEPTH, more than MAX_BODY_NODES values. Iterative (an
    explicit stack, no recursion), so its own cost is linear in the body and it cannot exhaust the Python stack."""
    stack: list[tuple[Any, int]] = [(value, 1)]
    nodes = 0
    while stack:
        v, depth = stack.pop()
        nodes += 1
        if nodes > MAX_BODY_NODES:
            return f"more than {MAX_BODY_NODES} values"
        if isinstance(v, str):
            try:
                v.encode("utf-8")
            except UnicodeEncodeError:
                return "text must not contain an unpaired surrogate"
            if "\x00" in v:
                return "text must not contain a NUL character"
        elif isinstance(v, dict | list):
            if depth > MAX_BODY_DEPTH:
                return f"nested deeper than {MAX_BODY_DEPTH} levels"
            items = v.items() if isinstance(v, dict) else ((None, x) for x in v)
            for k, x in items:
                if k is not None:
                    stack.append((k, depth))
                stack.append((x, depth + 1))
    return None


class SchIn(Strict):
    """Request bodies of the S6-SCH routes: no text anywhere in the body may hold a NUL or an unpaired surrogate
    (LS-12; round-2 sweep of PR-S6-SCH-003: REQ_SCHEMA_INVALID instead of a database error)."""

    @model_validator(mode="before")
    @classmethod
    def _storable_text(cls, data: Any) -> Any:
        why = _unstorable(data)
        if why:
            raise ValueError(why)
        return data

class PinMapIn(SchIn):
    symbol_ref: str = Field(pattern=SYMBOL_REF)
    pins: dict[str, str] = Field(min_length=1, max_length=2000,
                                 description="symbol pin number -> component pin (pad) name; every pin of the symbol")


class PinMapOut(BaseModel):
    component_revision_id: UUID
    symbol_ref: str
    pins: dict[str, str]
    fixture: bool


class PinMapList(BaseModel):
    items: list[PinMapOut]


class FootprintIn(SchIn):
    footprint_ref: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.@:-]{0,127}$")
    pads: list[str] = Field(min_length=1, max_length=2000)


class FootprintOut(BaseModel):
    id: UUID
    component_revision_id: UUID
    footprint_ref: str
    pads: list[str]
    fixture: bool


class FootprintList(BaseModel):
    items: list[FootprintOut]


# ------------------------------------------------------------------ electrical designs
class DesignIn(SchIn):
    name: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_.-]{0,63}$")
    assembly_ref: str | None = Field(None, min_length=1, max_length=300,
                                     description="The assembly (BOM item) the design is of; one design per assembly")


class DesignSummaryOut(BaseModel):
    id: UUID
    revision_id: UUID
    name: str
    assembly_ref: str | None


class DesignList(BaseModel):
    items: list[DesignSummaryOut]


class PinOut(BaseModel):
    number: str
    name: str
    electrical_type: str
    functional_role: str | None
    topology_terminal: str | None
    net: str | None
    no_connect: str | None


class SymbolInstanceOut(BaseModel):
    id: UUID
    refdes: str
    unit: int
    symbol_ref: str
    component_revision_id: UUID | None
    dnp: bool
    design_object_path: str | None
    design_object_current: bool
    block_instance: str | None
    pins: list[PinOut]


class NetOut(BaseModel):
    id: UUID
    name: str
    net_class: str | None
    power_domain: str | None
    topology_net_path: str | None
    topology_net_current: bool | None = Field(description="false: the realised topology net was merged or removed "
                                                          "(realisation stale, SC-04); null: no realisation")
    members: list[str]


class DesignOut(BaseModel):
    id: UUID
    revision_id: UUID
    name: str
    assembly_ref: str | None
    net_classes: list[dict[str, Any]]
    power_domains: list[dict[str, Any]]
    nets: list[NetOut]
    symbols: list[SymbolInstanceOut]
    isolation_boundaries: list[dict[str, Any]]
    blocks: list[dict[str, Any]]
    block_instances: list[dict[str, Any]]
    counts: dict[str, int]


#: the serialised size limit of net-class rules, as the database CHECK on sch.net_class.rules (PR-S6-SCH-021)
MAX_RULES_BYTES = 65536


class NetClassIn(SchIn):
    name: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_.-]{0,63}$")
    rules: dict[str, Any] = Field(default_factory=dict, description="current, voltage class, impedance target, "
                                                                    "creepage inputs reference, routing intent (I.2); "
                                                                    "at most 16 nested levels and 64 KiB")

    @model_validator(mode="after")
    def _rules_size(self) -> NetClassIn:
        # json.dumps with the default separators writes what PostgreSQL's jsonb text output writes (", ", ": ")
        if len(json.dumps(self.rules, ensure_ascii=False).encode("utf-8")) > MAX_RULES_BYTES:
            raise ValueError(f"rules: at most {MAX_RULES_BYTES} bytes as JSON")
        return self


class PowerDomainIn(SchIn):
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
    v_nom: StrictFloat | StrictInt | None = Field(None, description="volts; absent = UNKNOWN")
    voltage_class: Literal["HV", "LV"] | None = Field(None, description="absent = UNKNOWN (SC-10 reports it)")
    isolation_group: str | None = Field(None, pattern=GROUP, description="absent = UNKNOWN")
    reference_net: str | None = Field(None, pattern=NET)
    supply_net: str | None = Field(None, pattern=NET)


class DomainNetsIn(SchIn):
    reference_net: str | None = Field(None, pattern=NET)
    supply_net: str | None = Field(None, pattern=NET)


class BoundaryIn(SchIn):
    group_a: str = Field(pattern=GROUP)
    group_b: str = Field(pattern=GROUP)
    barriers: list[str] = Field(default_factory=list, max_length=500)
    required_insulation: Literal["FUNCTIONAL", "BASIC", "SUPPLEMENTARY", "REINFORCED", "DOUBLE"] | None = None
    working_voltage: StrictFloat | StrictInt | None = Field(None, gt=0, description="volts; absent = missing (SC-10)")


class BlockIn(SchIn):
    name: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
    sheet_ports: list[str] = Field(default_factory=list, max_length=500)


class BlockInstanceIn(SchIn):
    block: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
    instance_path: str = Field(min_length=2, max_length=1200)
    design_object_path: str | None = Field(None, min_length=3, max_length=1000)


class SymbolIn(SchIn):
    symbol_ref: str = Field(pattern=SYMBOL_REF)
    refdes: str | None = Field(None, pattern=REFDES, description="absent: the next free number of the symbol's prefix")
    unit: StrictInt = Field(1, ge=1, le=64)
    component_revision_id: UUID | None = None
    dnp: bool = False
    design_object_path: str | None = Field(None, min_length=3, max_length=1000,
                                           description="the topology position the symbol realises (I.4, I.5)")
    block_instance: str | None = Field(None, min_length=2, max_length=1200)


class BindIn(SchIn):
    component_revision_id: UUID | None


class NetIn(SchIn):
    name: str = Field(pattern=NET)
    net_class: str | None = None
    power_domain: str | None = None
    topology_net_path: str | None = Field(None, min_length=3, max_length=1000)


class NetPatchIn(SchIn):
    net_class: str | None = None
    power_domain: str | None = None
    topology_net_path: str | None = Field(None, min_length=3, max_length=1000)


class MemberIn(SchIn):
    refdes: str = Field(pattern=REFDES)
    pin: str = Field(pattern=PIN)


class NoConnectIn(SchIn):
    refdes: str = Field(pattern=REFDES)
    pin: str = Field(pattern=PIN)
    reason: str = Field(min_length=1, max_length=500)


# ------------------------------------------------------------------ checks, ERC, scaffold, cross-probe
class CheckFindingOut(BaseModel):
    rule: str
    code: str
    severity: str
    message: str
    net: str | None
    refdes: str | None
    pin: str | None


class RuleStatusOut(BaseModel):
    rule: str
    status: Literal["FIRED", "NOT_FIRED", "NOT_EVALUATED"]
    findings: int
    note: str | None


class CheckReportOut(BaseModel):
    electrical_design_id: UUID
    electrical_design: str
    ruleset: str
    fidelity: str
    status: Literal["PASS", "FINDINGS"]
    rules: list[RuleStatusOut]
    findings: list[CheckFindingOut]
    note: str


class Xg1Out(BaseModel):
    revision_id: UUID
    passed: bool
    findings: list[str]


class ErcIn(SchIn):
    content_base64: str = Field(min_length=4, max_length=14_000_000,
                                description="the exact bytes of the kicad-cli sch erc --format json report, base64")
    source_name: str | None = Field(None, min_length=1, max_length=255)
    sha256: str | None = Field(None, pattern=r"^[0-9a-f]{64}$",
                               description="the report's sha256 as computed on upload; a mismatch is ARTIFACT_HASH_MISMATCH")
    ruleset_version: str | None = Field(None, min_length=1, max_length=100,
                                        description="the ERC rule set (project settings) version, if known; else UNKNOWN")


class ErcFindingOut(BaseModel):
    seq: int
    code: str
    severity: str
    description: str
    location: dict[str, Any]


class ErcResultOut(BaseModel):
    id: UUID
    electrical_design_id: UUID
    tool: str
    tool_version: str
    ruleset_version: str | None
    artifact_id: UUID
    sha256: str
    source_name: str | None
    status: Literal["PASS", "VIOLATIONS"]
    summary: dict[str, Any]
    findings: list[ErcFindingOut]


class ErcResultList(BaseModel):
    items: list[ErcResultOut]


class ScaffoldIn(SchIn):
    from_topology_paths: list[str] = Field(min_length=1, max_length=200)


class ScaffoldOut(BaseModel):
    id: UUID
    kind: Literal["SCH_SCAFFOLD"] = "SCH_SCAFFOLD"
    electrical_design_id: UUID
    artifact_id: UUID
    sha256: str
    maturity: Literal["GENERATED"]
    review_status: Literal["NOT_ELECTRICALLY_REVIEWED"]
    citable_as_evidence: Literal[False] = False
    from_paths: list[str]
    content: dict[str, Any]


class ScaffoldList(BaseModel):
    items: list[ScaffoldOut]


class ProbeHitOut(BaseModel):
    electrical_design: str
    electrical_design_id: UUID
    refdes: str | None
    net: str | None
    symbol: dict[str, Any] | None
    nets: list[dict[str, Any]]
    topology: dict[str, Any]
    links: dict[str, dict[str, Any]]


class ProbeOut(BaseModel):
    items: list[ProbeHitOut]
