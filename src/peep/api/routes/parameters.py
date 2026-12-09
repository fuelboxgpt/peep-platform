"""MOD-05 parameter routes. N.2: ``PUT /revisions/{id}/parameters`` (batch upsert by (path, definition, context)),
``POST /revisions/{id}/envelopes``. NEW: ``POST /revisions/{id}/contexts`` (N-100; the DESIGN_WIDE context, GB-03).
``POST /envelopes/{id}:generate`` (N.2) is served from S3-ENV (DR-071, PROPOSED; was not served in S1, CL-07b OQ-3),
with the NEW read ``GET /envelopes/{id}``.
NEW reads for the web UI (task UI-01b, APPROVED owner 2026-12-08): ``GET /revisions/{id}/contexts`` (N-113),
``GET /revisions/{id}/parameters`` (N-114), ``GET /parameter-definitions`` (N-121).
NEW (task S3-IMP, DR-067, PROPOSED; N.2 example, RC-088 option c): the ``PUT /parameters`` response carries ``impact``,
what the save made stale (WP5's impact service, before and after the save)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from peep.analysis.impact import ImpactServiceImpl
from peep.api.deps import PageDep, RevisionWriteDep, Session, SessionDep, edited, paginate
from peep.api.models import (
    ContextIn,
    ContextOut,
    ContextPage,
    ContextsOut,
    DefinitionOut,
    DefinitionPage,
    EntityOut,
    EnvelopeIn,
    EnvelopeOut,
    EnvelopeSummaryOut,
    GeneratedPointOut,
    GenerationIn,
    GenerationOut,
    ImpactSummaryOut,
    ParameterItemIn,
    ParameterOut,
    ParameterPage,
    ParametersIn,
    ParametersOut,
    ValueIn,
    ValueOut,
    WrittenOut,
)
from peep.design_model.ports import ParameterAttributes, ParameterValue, ParameterWrite
from peep.parameters.generation import EnvelopeGenerationImpl, EnvelopeView
from peep.parameters.service import ParameterReadsImpl, ParameterRow, ParameterServiceImpl
from peep.shared.errors import PortError
from peep.shared.ids import DesignRevisionId

router = APIRouter(tags=["parameters"])


def _svc(s: Session) -> ParameterServiceImpl:
    return ParameterServiceImpl(s.conn, s.tenant)


def _value(v: ValueIn | None, i: int) -> ParameterValue | None:
    if v is None:
        return None

    def bad(msg: str) -> PortError:
        return PortError("REQ_SCHEMA_INVALID", msg, details={"index": i, "field": f"values[{i}].value"})

    if v.form == "SCALAR":
        if v.lo is not None or v.hi is not None or isinstance(v.value, (bool, str)):
            raise bad("a SCALAR value is {\"form\": \"SCALAR\", \"value\": <number>, \"unit\": …}")
        return ParameterValue("SCALAR", num=v.value, unit=v.unit)
    if v.form == "INTERVAL":
        if v.value is not None:
            raise bad("an INTERVAL value has lo and hi, not value")
        return ParameterValue("INTERVAL", lo=v.lo, hi=v.hi, unit=v.unit)
    if v.lo is not None or v.hi is not None or v.unit is not None:
        raise bad(f"a {v.form} value has no lo, hi or unit")
    if v.form == "BOOLEAN":
        if v.value is not None and not isinstance(v.value, bool):
            raise bad("a BOOLEAN value is true or false")
        return ParameterValue("BOOLEAN", bool_val=v.value)
    if v.value is not None and not isinstance(v.value, str):
        raise bad("an ENUM value is a string")
    return ParameterValue("ENUM", enum_val=v.value)


def _write(item: ParameterItemIn, i: int) -> ParameterWrite:
    attrs = ParameterAttributes(behaviour=item.behaviour, configurability=item.configurability, lock_stage=item.lock_stage,
                                epistemic_status=item.status, provenance=item.provenance.kind, fixed_level=item.fixed_level,
                                source_ref=item.provenance.ref, missing_data_reason=item.missing_data_reason)
    return ParameterWrite(item.path, item.definition, item.context, attrs, _value(item.value, i), item.override_reason)


@router.post("/revisions/{revision_id}/contexts", status_code=201, response_model=EntityOut,
             summary="Create an operating context, e.g. DESIGN_WIDE (NEW N-100)")
def create_context(revision_id: UUID, body: ContextIn, s: RevisionWriteDep, response: Response) -> EntityOut:
    with edited(response, revision_id):
        r = _svc(s).create_context(s.ctx, DesignRevisionId(revision_id), body.context_type, body.key, body.variables)
    return EntityOut(id=r.id, kind=r.kind.value, revision_id=r.revision)


@router.post("/revisions/{revision_id}/envelopes", status_code=201, response_model=ContextsOut,
             summary="Create an operating envelope with its named operating points (N.2)")
def create_envelope(revision_id: UUID, body: EnvelopeIn, s: RevisionWriteDep, response: Response) -> ContextsOut:
    with edited(response, revision_id):
        refs = _svc(s).create_envelope(s.ctx, DesignRevisionId(revision_id), body.key, body.variables, body.named_points)
    return ContextsOut(contexts=[EntityOut(id=r.id, kind=r.kind.value, revision_id=r.revision) for r in refs])


def _envelope_out(v: EnvelopeView) -> EnvelopeOut:
    return EnvelopeOut(id=v.id, revision_id=v.revision, key=v.key, variables=v.variables, generation=v.generation,
                       points=[GeneratedPointOut(**p.__dict__) for p in v.points], named_points=v.named_points)


@router.post("/envelopes/{envelope_id}:generate", response_model=GenerationOut,
             summary="Store the envelope's generation specification and (re)generate its operating points (N.2; S3-ENV)")
def generate_envelope(envelope_id: UUID, s: RevisionWriteDep, response: Response,
                      body: GenerationIn | None = None) -> GenerationOut:
    gen = EnvelopeGenerationImpl(s.conn, s.tenant)
    revision = gen.revision_of(s.ctx, envelope_id)             # 404 for an unknown or another tenant's envelope
    impact = ImpactServiceImpl(s.conn, s.tenant)               # WP5 (S3-IMP): staleness before and after
    before = impact.before_save(s.ctx, revision)
    with edited(response, revision):
        r = gen.generate(s.ctx, envelope_id, None if body is None else {k: x for k, x in body.model_dump(exclude_unset=True).items() if not (k == 'max_points' and x is None)})
    summary = impact.after_save(s.ctx, revision, before, f"/api/v1/revisions/{revision}/impact")
    return GenerationOut(envelope=_envelope_out(r.envelope), added=r.added, removed=r.removed, kept=r.kept,
                         moved=r.moved, reasons=r.reasons, changed=r.changed, impact=ImpactSummaryOut(**summary))


@router.get("/revisions/{revision_id}/envelopes", response_model=list[EnvelopeSummaryOut],
            summary="The revision's operating envelopes by key, with specification and point count (NEW S3-ENV)")
def list_envelopes(revision_id: UUID, s: SessionDep) -> list[EnvelopeSummaryOut]:
    return [EnvelopeSummaryOut(id=v.id, revision_id=v.revision, key=v.key, variables=v.variables, generation=v.generation,
                               generated_points=len(v.points), named_points=v.named_points)
            for v in EnvelopeGenerationImpl(s.conn, s.tenant).list(s.ctx, revision_id)]


@router.get("/envelopes/{envelope_id}", response_model=EnvelopeOut,
            summary="An operating envelope with its generation specification and generated points (NEW S3-ENV)")
def get_envelope(envelope_id: UUID, s: SessionDep) -> EnvelopeOut:
    return _envelope_out(EnvelopeGenerationImpl(s.conn, s.tenant).get(s.ctx, envelope_id))


@router.put("/revisions/{revision_id}/parameters", response_model=ParametersOut,
            summary="Batch upsert of parameter values by (path, definition, context), one transaction (N.2)")
def put_parameters(revision_id: UUID, body: ParametersIn, s: RevisionWriteDep, response: Response) -> ParametersOut:
    items = [_write(x, i) for i, x in enumerate(body.values)]
    impact = ImpactServiceImpl(s.conn, s.tenant)               # WP5 (S3-IMP): staleness before and after the save
    before = impact.before_save(s.ctx, revision_id)
    with edited(response, revision_id):
        refs = _svc(s).set_parameters(s.ctx, DesignRevisionId(revision_id), items)
    summary = impact.after_save(s.ctx, revision_id, before, f"/api/v1/revisions/{revision_id}/impact")
    return ParametersOut(written=[WrittenOut(instance_id=r.id, path=x.path, definition=x.definition, context=x.context)
                                  for r, x in zip(refs, body.values, strict=True)],
                         impact=ImpactSummaryOut(**summary))


def _reads(s: Session) -> ParameterReadsImpl:
    return ParameterReadsImpl(s.conn, s.tenant)


@router.get("/revisions/{revision_id}/contexts", response_model=ContextPage,
            summary="List the revision's operating contexts, DESIGN_WIDE first (NEW N-113, APPROVED owner 2026-12-08)")
def list_contexts(revision_id: UUID, p: PageDep, s: SessionDep) -> ContextPage:
    rows = _reads(s).list_contexts(s.ctx, DesignRevisionId(revision_id))
    items, nxt = paginate(rows, lambda x: ("0" if x.context_type == "DESIGN_WIDE" else "1", x.key, str(x.id)), p)
    return ContextPage(items=[ContextOut(**x.__dict__) for x in items], next_cursor=nxt)


def _param(r: ParameterRow) -> ParameterOut:
    a, v = r.attributes, r.value
    val = None
    if v is not None:
        if v.value_form == "INTERVAL":
            val = ValueOut(form="INTERVAL", lo=v.lo, hi=v.hi, unit=v.unit)
        elif v.value_form == "BOOLEAN":
            val = ValueOut(form="BOOLEAN", value=v.bool_val)
        elif v.value_form == "ENUM":
            val = ValueOut(form="ENUM", value=v.enum_val)
        else:
            val = ValueOut(form=v.value_form, value=v.num, unit=v.unit)
    return ParameterOut(id=r.id, path=r.element_path, bindable_kind=r.bindable_kind, definition=r.definition,
                        definition_version=r.definition_version, context=r.context_key, behaviour=a.behaviour,
                        configurability=a.configurability, lock_stage=a.lock_stage, status=a.epistemic_status,
                        provenance=a.provenance, source_ref=a.source_ref, fixed_level=a.fixed_level,
                        missing_data_reason=a.missing_data_reason, override_reason=r.override_reason, value=val)


@router.get("/revisions/{revision_id}/parameters", response_model=ParameterPage,
            summary="List the revision's parameter values, optionally of one context (NEW N-114, APPROVED owner 2026-12-08)")
def list_parameters(revision_id: UUID, p: PageDep, s: SessionDep,
                    context: Annotated[str | None, Query(min_length=1, description="Context key, e.g. DESIGN_WIDE")] = None
                    ) -> ParameterPage:
    rows = _reads(s).list_parameters(s.ctx, DesignRevisionId(revision_id), context)
    items, nxt = paginate(rows, lambda x: (x.element_path or "", x.definition, x.context_key, str(x.id)), p)
    return ParameterPage(items=[_param(x) for x in items], next_cursor=nxt)


@router.get("/parameter-definitions", response_model=DefinitionPage,
            summary="List the parameter definitions of the loaded packages (NEW N-121, APPROVED owner 2026-12-08)")
def list_definitions(p: PageDep, s: SessionDep) -> DefinitionPage:
    rows = _reads(s).list_definitions(s.ctx)
    items, nxt = paginate(rows, lambda x: (x.key, x.package_id, x.package_version), p)
    return DefinitionPage(items=[DefinitionOut(**x.__dict__) for x in items], next_cursor=nxt)
