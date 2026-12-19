"""MOD-09 electrical design routes (task S6-SCH; Rev 3.0 I.9 interface I-15; NEW routes, PROPOSED), the symbol library
reads (MM-09.02) and the component pin-map / footprint routes (MOD-07, OI-150, I-13).

Electrical design edits are DRAFT edits of a design revision with the N-115 If-Match check (``"rev-<n>"``), refused on
a frozen revision with REVISION_FROZEN (T-SCH-11). ERC ingestion and scaffold generation write RECORDs. The ERC route is
a thin wrapper over ``ErcServiceImpl.ingest`` (file bytes + metadata); the hook-up to the S6-INTEG upload pipeline comes
when both are on dev/S6 (S6SCH-N-09). API only plus a read-only page (A-68).
"""

from __future__ import annotations

import base64
import binascii
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, Query, Response

from peep.api.deps import RevisionWriteDep, SessionDep, edited
from peep.api.models_schematic import (
    NET,
    REFDES,
    SYMBOL_REF,
    BindIn,
    BlockIn,
    BlockInstanceIn,
    BoundaryIn,
    CheckReportOut,
    DesignIn,
    DesignList,
    DesignOut,
    DesignSummaryOut,
    DomainNetsIn,
    ErcIn,
    ErcResultList,
    ErcResultOut,
    FootprintIn,
    FootprintList,
    FootprintOut,
    MemberIn,
    NetClassIn,
    NetIn,
    NetOut,
    NetPatchIn,
    NoConnectIn,
    PinMapIn,
    PinMapList,
    PinMapOut,
    PowerDomainIn,
    ProbeOut,
    ScaffoldIn,
    ScaffoldList,
    ScaffoldOut,
    SymbolIn,
    SymbolInstanceOut,
    SymbolLibraryList,
    SymbolLibraryOut,
    SymbolOut,
    Xg1Out,
)
from peep.components.pinmap import PinMapServiceImpl
from peep.knowledge.symbol_library import SymbolLibraryCatalogueImpl
from peep.schematic.checks import SemanticCheckServiceImpl
from peep.schematic.crossprobe import CrossProbeServiceImpl
from peep.schematic.erc import ErcResult, ErcServiceImpl
from peep.schematic.scaffold import Scaffold, ScaffoldServiceImpl
from peep.schematic.service import DesignView, ElectricalDesignServiceImpl
from peep.shared.errors import PortError

# Path and query parameters are checked against the name patterns (PR-S6-SCH-015, -022; LS-12): a NUL or any other character outside
# the pattern is 422 REQ_SCHEMA_INVALID before it reaches the database.
NetName = Annotated[str, Path(pattern=NET)]
DomainName = Annotated[str, Path(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")]
RefdesP = Annotated[str, Path(pattern=REFDES)]
SymbolRefP = Annotated[str, Path(pattern=SYMBOL_REF)]


router = APIRouter(tags=["schematic"])
S6 = "(NEW, S6-SCH)"


def _svc(s) -> ElectricalDesignServiceImpl:
    return ElectricalDesignServiceImpl(s.conn, s.tenant)


def _revision_of(s, ed: UUID) -> UUID:
    return _svc(s).get_design(s.ctx, ed).revision_id


def _dout(v: DesignView) -> DesignOut:
    return DesignOut(id=v.id, revision_id=v.revision_id, name=v.name, assembly_ref=v.assembly_ref,
                     net_classes=list(v.net_classes), power_domains=list(v.power_domains),
                     nets=[NetOut(**{**n.__dict__, "members": list(n.members)}) for n in v.nets],
                     symbols=[SymbolInstanceOut(**{**x.__dict__, "pins": [p.__dict__ for p in x.pins]}) for x in v.symbols],
                     isolation_boundaries=list(v.isolation_boundaries), blocks=list(v.blocks),
                     block_instances=list(v.block_instances), counts=v.counts)


def _ed_write(s, ed: UUID, response: Response, fn) -> DesignOut:
    """Run an edit of design ``ed`` and answer with the design and the revision's new ETag."""
    revision = _revision_of(s, ed)
    with edited(response, revision):
        fn()
    return _dout(_svc(s).get_design(s.ctx, ed))


# ------------------------------------------------------------------ symbol libraries (MM-09.02)
@router.get("/symbol-libraries", response_model=SymbolLibraryList, summary=f"List the symbol libraries {S6}")
def list_libraries(s: SessionDep) -> SymbolLibraryList:
    return SymbolLibraryList(items=[SymbolLibraryOut(**{**x.__dict__, "symbols": list(x.symbols)})
                                    for x in SymbolLibraryCatalogueImpl(s.conn, s.tenant).list_libraries(s.ctx)])


@router.get("/symbols/{symbol_ref}", response_model=SymbolOut,
            summary=f"Read one symbol definition package@x.y.z:SYMBOL {S6}")
def get_symbol(symbol_ref: SymbolRefP, s: SessionDep) -> SymbolOut:
    d = SymbolLibraryCatalogueImpl(s.conn, s.tenant).get_symbol(s.ctx, symbol_ref)
    return SymbolOut(ref=d.ref, key=d.key, refdes_prefix=d.refdes_prefix, units=d.units, fixture=d.fixture,
                     pins=[p.__dict__ for p in d.pins])


# ------------------------------------------------------------------ pin maps and footprints (MOD-07, OI-150)
@router.post("/component-revisions/{revision_id}/pin-maps", status_code=201, response_model=PinMapOut,
             tags=["components"], summary=f"Record the pin map of a component revision for a symbol (I-13) {S6}")
def create_pin_map(revision_id: UUID, body: PinMapIn, s: SessionDep) -> PinMapOut:
    return PinMapOut(**PinMapServiceImpl(s.conn, s.tenant).create_pin_map(s.ctx, revision_id, body.symbol_ref,
                                                                         body.pins).__dict__)


@router.get("/component-revisions/{revision_id}/pin-maps", response_model=PinMapList, tags=["components"],
            summary=f"List the pin maps of a component revision (I-13 get_pin_map) {S6}")
def list_pin_maps(revision_id: UUID, s: SessionDep) -> PinMapList:
    return PinMapList(items=[PinMapOut(**m.__dict__)
                             for m in PinMapServiceImpl(s.conn, s.tenant).list_pin_maps(s.ctx, revision_id)])


@router.post("/component-revisions/{revision_id}/footprints", status_code=201, response_model=FootprintOut,
             tags=["components"], summary=f"Record a footprint reference and its pads (I-13) {S6}")
def create_footprint(revision_id: UUID, body: FootprintIn, s: SessionDep) -> FootprintOut:
    f = PinMapServiceImpl(s.conn, s.tenant).create_footprint(s.ctx, revision_id, body.footprint_ref, body.pads)
    return FootprintOut(**{**f.__dict__, "pads": list(f.pads)})


@router.get("/component-revisions/{revision_id}/footprints", response_model=FootprintList, tags=["components"],
            summary=f"List the footprints of a component revision (I-13 get_footprint) {S6}")
def list_footprints(revision_id: UUID, s: SessionDep) -> FootprintList:
    return FootprintList(items=[FootprintOut(**{**f.__dict__, "pads": list(f.pads)})
                                for f in PinMapServiceImpl(s.conn, s.tenant).list_footprints(s.ctx, revision_id)])


# ------------------------------------------------------------------ electrical designs (I-15)
@router.post("/revisions/{revision_id}/electrical-designs", status_code=201, response_model=DesignSummaryOut,
             summary=f"Create an electrical design in a DRAFT revision (I-15 create_electrical_design) {S6}")
def create_design(revision_id: UUID, body: DesignIn, s: RevisionWriteDep, response: Response) -> DesignSummaryOut:
    with edited(response, revision_id):
        d = _svc(s).create_design(s.ctx, revision_id, body.name, body.assembly_ref)
    return DesignSummaryOut(**d.__dict__)


@router.get("/revisions/{revision_id}/electrical-designs", response_model=DesignList,
            summary=f"List the electrical designs of a revision {S6}")
def list_designs(revision_id: UUID, s: SessionDep) -> DesignList:
    return DesignList(items=[DesignSummaryOut(**d.__dict__) for d in _svc(s).list_designs(s.ctx, revision_id)])


@router.get("/electrical-designs/{design_id}", response_model=DesignOut,
            summary=f"Read an electrical design: symbols, pins, nets, domains, boundaries, hierarchy {S6}")
def get_design(design_id: UUID, s: SessionDep) -> DesignOut:
    return _dout(_svc(s).get_design(s.ctx, design_id))


@router.delete("/electrical-designs/{design_id}", status_code=204,
               summary=f"Delete an electrical design of a DRAFT revision (no ERC results or scaffolds) {S6}")
def delete_design(design_id: UUID, s: RevisionWriteDep, response: Response) -> Response:
    revision = _revision_of(s, design_id)
    with edited(response, revision):
        _svc(s).delete_design(s.ctx, design_id)
    response.status_code = 204
    return response


@router.post("/electrical-designs/{design_id}/net-classes", status_code=201, response_model=DesignOut,
             summary=f"Add a net class {S6}")
def add_net_class(design_id: UUID, body: NetClassIn, s: RevisionWriteDep, response: Response) -> DesignOut:
    return _ed_write(s, design_id, response, lambda: _svc(s).add_net_class(s.ctx, design_id, body.name, body.rules))


@router.post("/electrical-designs/{design_id}/power-domains", status_code=201, response_model=DesignOut,
             summary=f"Add a power domain; unknown values stay UNKNOWN (I.6) {S6}")
def add_power_domain(design_id: UUID, body: PowerDomainIn, s: RevisionWriteDep, response: Response) -> DesignOut:
    return _ed_write(s, design_id, response, lambda: _svc(s).add_power_domain(
        s.ctx, design_id, body.name, v_nom=body.v_nom, voltage_class=body.voltage_class,
        isolation_group=body.isolation_group, reference_net=body.reference_net, supply_net=body.supply_net))


@router.put("/electrical-designs/{design_id}/power-domains/{name}/nets", response_model=DesignOut,
            summary=f"Set the reference and supply nets of a power domain {S6}")
def set_domain_nets(design_id: UUID, name: DomainName, body: DomainNetsIn, s: RevisionWriteDep,
                    response: Response) -> DesignOut:
    return _ed_write(s, design_id, response, lambda: _svc(s).set_domain_nets(
        s.ctx, design_id, name, reference_net=body.reference_net, supply_net=body.supply_net))


@router.post("/electrical-designs/{design_id}/isolation-boundaries", status_code=201, response_model=DesignOut,
             summary=f"Declare an isolation boundary with its barrier parts (I.6) {S6}")
def add_boundary(design_id: UUID, body: BoundaryIn, s: RevisionWriteDep, response: Response) -> DesignOut:
    return _ed_write(s, design_id, response, lambda: _svc(s).add_isolation_boundary(
        s.ctx, design_id, body.group_a, body.group_b, body.barriers, body.required_insulation, body.working_voltage))


@router.post("/electrical-designs/{design_id}/blocks", status_code=201, response_model=DesignOut,
             summary=f"Add a hierarchical block definition (I.4) {S6}")
def add_block(design_id: UUID, body: BlockIn, s: RevisionWriteDep, response: Response) -> DesignOut:
    return _ed_write(s, design_id, response, lambda: _svc(s).add_block(s.ctx, design_id, body.name, body.sheet_ports))


@router.post("/electrical-designs/{design_id}/block-instances", status_code=201, response_model=DesignOut,
             summary=f"Instantiate a block at a path, optionally realising a topology object (I.4) {S6}")
def add_block_instance(design_id: UUID, body: BlockInstanceIn, s: RevisionWriteDep, response: Response) -> DesignOut:
    return _ed_write(s, design_id, response, lambda: _svc(s).add_block_instance(
        s.ctx, design_id, body.block, body.instance_path, body.design_object_path))


@router.post("/electrical-designs/{design_id}/symbols", status_code=201, response_model=SymbolInstanceOut,
             summary=f"Place a symbol; refdes allocated when absent (MM-09.02, MM-09.03) {S6}")
def add_symbol(design_id: UUID, body: SymbolIn, s: RevisionWriteDep, response: Response) -> SymbolInstanceOut:
    revision = _revision_of(s, design_id)
    with edited(response, revision):
        x = _svc(s).add_symbol(s.ctx, design_id, body.symbol_ref, refdes=body.refdes, unit=body.unit,
                               component_revision_id=body.component_revision_id, dnp=body.dnp,
                               design_object_path=body.design_object_path, block_instance=body.block_instance)
    return SymbolInstanceOut(**{**x.__dict__, "pins": [p.__dict__ for p in x.pins]})


@router.put("/electrical-designs/{design_id}/symbols/{refdes}/component", response_model=SymbolInstanceOut,
            summary=f"Bind or unbind a component revision (PIN_MAP_MISMATCH, ASSIGNMENT_MISMATCH) {S6}")
def bind_component(design_id: UUID, refdes: RefdesP, body: BindIn, s: RevisionWriteDep,
                   response: Response) -> SymbolInstanceOut:
    revision = _revision_of(s, design_id)
    with edited(response, revision):
        x = _svc(s).bind_component(s.ctx, design_id, refdes, body.component_revision_id)
    return SymbolInstanceOut(**{**x.__dict__, "pins": [p.__dict__ for p in x.pins]})


@router.delete("/electrical-designs/{design_id}/symbols/{refdes}", status_code=204,
               summary=f"Remove a part (every unit) {S6}")
def delete_symbol(design_id: UUID, refdes: RefdesP, s: RevisionWriteDep, response: Response) -> Response:
    revision = _revision_of(s, design_id)
    with edited(response, revision):
        _svc(s).delete_symbol(s.ctx, design_id, refdes)
    response.status_code = 204
    return response


@router.post("/electrical-designs/{design_id}/nets", status_code=201, response_model=NetOut,
             summary=f"Add a net, optionally realising a topology net (I.5) {S6}")
def add_net(design_id: UUID, body: NetIn, s: RevisionWriteDep, response: Response) -> NetOut:
    revision = _revision_of(s, design_id)
    with edited(response, revision):
        n = _svc(s).add_net(s.ctx, design_id, body.name, net_class=body.net_class, power_domain=body.power_domain,
                            topology_net_path=body.topology_net_path)
    return NetOut(**{**n.__dict__, "members": list(n.members)})


# A net name may hold "/" (KiCad hierarchical names, topology paths; S6SCH-N-20, PR-S6-SCH-004): the name is a
# path parameter. The two .../members routes are registered before PATCH/DELETE .../nets/{name}, so DELETE
# .../nets/X/members always means "take a pin off X"; a net name may not end in "/members" (refused at create).
@router.post("/electrical-designs/{design_id}/nets/{name:path}/members", status_code=201, response_model=NetOut,
             summary=f"Put a pin on a net; a pin is on at most one net (PIN_ALREADY_CONNECTED) {S6}")
def connect(design_id: UUID, name: NetName, body: MemberIn, s: RevisionWriteDep, response: Response) -> NetOut:
    revision = _revision_of(s, design_id)
    with edited(response, revision):
        n = _svc(s).connect(s.ctx, design_id, name, body.refdes, body.pin)
    return NetOut(**{**n.__dict__, "members": list(n.members)})


@router.delete("/electrical-designs/{design_id}/nets/{name:path}/members", status_code=204,
               summary=f"Take a pin off a net {S6}")
def disconnect(design_id: UUID, name: NetName, s: RevisionWriteDep, response: Response,
               refdes: Annotated[str, Query(pattern=r"^[A-Z]{1,4}[1-9][0-9]{0,4}$")],
               pin: Annotated[str, Query(pattern=r"^[A-Za-z0-9_+-]{1,16}$")]) -> Response:
    revision = _revision_of(s, design_id)
    with edited(response, revision):
        _svc(s).disconnect(s.ctx, design_id, name, refdes, pin)
    response.status_code = 204
    return response


@router.patch("/electrical-designs/{design_id}/nets/{name:path}", response_model=NetOut,
              summary=f"Change a net's class, power domain or realised topology net (null clears) {S6}")
def update_net(design_id: UUID, name: NetName, body: NetPatchIn, s: RevisionWriteDep, response: Response) -> NetOut:
    revision = _revision_of(s, design_id)
    with edited(response, revision):
        n = _svc(s).update_net(s.ctx, design_id, name, body.model_dump(exclude_unset=True))
    return NetOut(**{**n.__dict__, "members": list(n.members)})


@router.delete("/electrical-designs/{design_id}/nets/{name:path}", status_code=204, summary=f"Remove a net {S6}")
def delete_net(design_id: UUID, name: NetName, s: RevisionWriteDep, response: Response) -> Response:
    revision = _revision_of(s, design_id)
    with edited(response, revision):
        _svc(s).delete_net(s.ctx, design_id, name)
    response.status_code = 204
    return response


@router.post("/electrical-designs/{design_id}/no-connects", status_code=201, response_model=DesignOut,
             summary=f"Declare a pin not connected, with a reason {S6}")
def no_connect(design_id: UUID, body: NoConnectIn, s: RevisionWriteDep, response: Response) -> DesignOut:
    return _ed_write(s, design_id, response, lambda: _svc(s).declare_no_connect(s.ctx, design_id, body.refdes, body.pin,
                                                                                body.reason))


# ------------------------------------------------------------------ checks, ERC, scaffold, cross-probe
@router.post("/electrical-designs/{design_id}:check", response_model=CheckReportOut,
             summary=f"Run the PEEP semantic checks SC-01…SC-10 (I-15 run_semantic_checks; PASS = no rule fired, L0) {S6}")
def run_checks(design_id: UUID, s: SessionDep) -> CheckReportOut:
    r = SemanticCheckServiceImpl(s.conn, s.tenant).run(s.ctx, design_id)
    return CheckReportOut(electrical_design_id=r.electrical_design_id, electrical_design=r.electrical_design,
                          ruleset=r.ruleset, fidelity=r.fidelity, status=r.status,
                          rules=[x.__dict__ for x in r.rules], findings=[f.__dict__ for f in r.findings], note=r.note)


@router.post("/revisions/{revision_id}:xg1", response_model=Xg1Out,
             summary=f"XG-1 check: topology nets ⇄ schematic nets (freeze PROTOTYPE gate) {S6}")
def xg1(revision_id: UUID, s: SessionDep) -> Xg1Out:
    ok, findings = SemanticCheckServiceImpl(s.conn, s.tenant).xg1(s.ctx, revision_id)
    return Xg1Out(revision_id=revision_id, passed=ok, findings=findings)


def _eout(r: ErcResult) -> ErcResultOut:
    return ErcResultOut(**{**r.__dict__, "findings": [f.__dict__ for f in r.findings]})


@router.post("/electrical-designs/{design_id}/erc-results", status_code=201, response_model=ErcResultOut,
             summary=f"Ingest an uploaded kicad-cli ERC JSON report (I-15 ingest_erc; owner answer A-75) {S6}")
def ingest_erc(design_id: UUID, body: ErcIn, s: SessionDep) -> ErcResultOut:
    try:
        content = base64.b64decode(body.content_base64, validate=True)
    except (binascii.Error, ValueError) as e:
        raise PortError("REQ_SCHEMA_INVALID", "content_base64 is not base64", details={"field": "content_base64"}) from e
    return _eout(ErcServiceImpl(s.conn, s.tenant).ingest(s.ctx, design_id, content, source_name=body.source_name,
                                                         expected_sha256=body.sha256,
                                                         ruleset_version=body.ruleset_version))


@router.get("/electrical-designs/{design_id}/erc-results", response_model=ErcResultList,
            summary=f"List the ingested ERC results of an electrical design {S6}")
def list_erc(design_id: UUID, s: SessionDep) -> ErcResultList:
    return ErcResultList(items=[_eout(r) for r in ErcServiceImpl(s.conn, s.tenant).list_results(s.ctx, design_id)])


def _sout(x: Scaffold) -> ScaffoldOut:
    return ScaffoldOut(id=x.id, electrical_design_id=x.electrical_design_id, artifact_id=x.artifact_id, sha256=x.sha256,
                       maturity=x.maturity, review_status=x.review_status, from_paths=list(x.from_paths),
                       content=x.content)


@router.post("/electrical-designs/{design_id}:scaffold", status_code=201, response_model=ScaffoldOut,
             summary=f"Generate a scaffold (GENERATED, never evidence; DR-021) {S6}")
def generate_scaffold(design_id: UUID, body: ScaffoldIn, s: SessionDep) -> ScaffoldOut:
    return _sout(ScaffoldServiceImpl(s.conn, s.tenant).generate(s.ctx, design_id, body.from_topology_paths))


@router.get("/electrical-designs/{design_id}/scaffolds", response_model=ScaffoldList,
            summary=f"List the scaffolds of an electrical design {S6}")
def list_scaffolds(design_id: UUID, s: SessionDep) -> ScaffoldList:
    return ScaffoldList(items=[_sout(x) for x in ScaffoldServiceImpl(s.conn, s.tenant).list_scaffolds(s.ctx, design_id)])


@router.get("/revisions/{revision_id}/cross-probe", response_model=ProbeOut,
            summary=f"Cross-probe from a refdes, a net or a topology path (I-15 cross_probe, T-SCH-09) {S6}")
def cross_probe(revision_id: UUID, s: SessionDep,
                refdes: Annotated[str | None, Query(pattern=r"^[A-Z]{1,4}[1-9][0-9]{0,4}$")] = None,
                net: Annotated[str | None, Query(pattern=NET)] = None,
                path: Annotated[str | None, Query(pattern=r"^[^\x00-\x1f\x7f]{3,1000}$")] = None,
                electrical_design: Annotated[str | None, Query(pattern=r"^[A-Za-z][A-Za-z0-9_.-]{0,63}$")] = None,
                ) -> ProbeOut:
    hits = CrossProbeServiceImpl(s.conn, s.tenant).probe(s.ctx, revision_id, refdes=refdes, net=net, path=path,
                                                         electrical_design=electrical_design)
    return ProbeOut(items=[{**h.__dict__, "nets": list(h.nets)} for h in hits])
