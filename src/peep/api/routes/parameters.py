"""MOD-05 parameter routes. N.2: ``PUT /revisions/{id}/parameters`` (batch upsert by (path, definition, context)),
``POST /revisions/{id}/envelopes``. NEW: ``POST /revisions/{id}/contexts`` (N-100; the DESIGN_WIDE context, GB-03).
``POST /envelopes/{id}:generate`` is not served: S1 has no generator (owner question, RESULT CL-07b)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Response

from peep.api.deps import RevisionWriteDep, Session, edited
from peep.api.models import (
    ContextIn,
    ContextsOut,
    EntityOut,
    EnvelopeIn,
    ParameterItemIn,
    ParametersIn,
    ParametersOut,
    ValueIn,
    WrittenOut,
)
from peep.design_model.ports import ParameterAttributes, ParameterValue, ParameterWrite
from peep.parameters.service import ParameterServiceImpl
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


@router.put("/revisions/{revision_id}/parameters", response_model=ParametersOut,
            summary="Batch upsert of parameter values by (path, definition, context), one transaction (N.2)")
def put_parameters(revision_id: UUID, body: ParametersIn, s: RevisionWriteDep, response: Response) -> ParametersOut:
    with edited(response, revision_id):
        items = [_write(x, i) for i, x in enumerate(body.values)]
        refs = _svc(s).set_parameters(s.ctx, DesignRevisionId(revision_id), items)
    return ParametersOut(written=[WrittenOut(instance_id=r.id, path=x.path, definition=x.definition, context=x.context)
                                  for r, x in zip(refs, body.values, strict=True)])
