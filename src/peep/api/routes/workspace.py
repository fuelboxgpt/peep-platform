"""MOD-02 workspace routes. N.2: ``POST /projects``, ``POST /products``, ``POST /products/{id}/variants``.
The GET routes are NEW (N-97, RESULT CL-07b): N.2 lists the principal routes only, and the UI needs to read them."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from peep.api.deps import PageDep, Session, SessionDep, paginate
from peep.api.models import (
    ProductIn,
    ProductOut,
    ProductPage,
    ProjectIn,
    ProjectOut,
    ProjectPage,
    VariantIn,
    VariantOut,
    VariantPage,
)
from peep.api.models_ph05 import CompliancePolicyIn
from peep.workspace.ports import Product, Project, Variant
from peep.workspace.service import WorkspaceServiceImpl

router = APIRouter(tags=["workspace"])


def _svc(s: Session) -> WorkspaceServiceImpl:
    return WorkspaceServiceImpl(s.conn, s.tenant)


def _project(p: Project) -> ProjectOut:
    return ProjectOut(project_id=p.id, organisation_id=p.organisation_id, project_code=p.project_code, name=p.name)


def _product(p: Product) -> ProductOut:
    return ProductOut(product_id=p.id, project_id=p.project_id, product_code=p.product_code, name=p.name)


def _variant(v: Variant) -> VariantOut:
    return VariantOut(variant_id=v.id, product_id=v.product_id, variant_code=v.variant_code,
                      compliance_profile=v.compliance_profile, asil_level=v.asil_level,
                      profile_decision_ref=v.profile_decision_ref)


@router.post("/projects", status_code=201, response_model=ProjectOut, summary="Create a project (N.2)")
def create_project(body: ProjectIn, s: SessionDep) -> ProjectOut:
    return _project(_svc(s).create_project(s.ctx, s.principal.organisation_id, body.project_code, body.name))


@router.get("/projects", response_model=ProjectPage, summary="List projects (NEW N-97)")
def list_projects(p: PageDep, s: SessionDep) -> ProjectPage:
    items, nxt = paginate(_svc(s).list_projects(s.ctx), lambda x: (x.project_code, str(x.id)), p)
    return ProjectPage(items=[_project(x) for x in items], next_cursor=nxt)


@router.get("/projects/{project_id}", response_model=ProjectOut, summary="Read a project (NEW N-97)")
def get_project(project_id: UUID, s: SessionDep) -> ProjectOut:
    return _project(_svc(s).get_project(s.ctx, project_id))


@router.post("/products", status_code=201, response_model=ProductOut, summary="Create a product (N.2)")
def create_product(body: ProductIn, s: SessionDep) -> ProductOut:
    return _product(_svc(s).create_product(s.ctx, body.project_id, body.product_code, body.name))


@router.get("/products", response_model=ProductPage, summary="List products (NEW N-97)")
def list_products(p: PageDep, s: SessionDep, project_id: Annotated[UUID | None, Query()] = None) -> ProductPage:
    items, nxt = paginate(_svc(s).list_products(s.ctx, project_id), lambda x: (x.product_code, str(x.id)), p)
    return ProductPage(items=[_product(x) for x in items], next_cursor=nxt)


@router.get("/products/{product_id}", response_model=ProductOut, summary="Read a product (NEW N-97)")
def get_product(product_id: UUID, s: SessionDep) -> ProductOut:
    return _product(_svc(s).get_product(s.ctx, product_id))


@router.post("/products/{product_id}/variants", status_code=201, response_model=VariantOut,
             summary="Create a product variant (N.2)")
def create_variant(product_id: UUID, body: VariantIn, s: SessionDep) -> VariantOut:
    return _variant(_svc(s).create_variant(s.ctx, product_id, body.variant_code, body.compliance_profile,
                                           body.asil_level))


@router.get("/products/{product_id}/variants", response_model=VariantPage, summary="List variants (NEW N-97)")
def list_variants(product_id: UUID, p: PageDep, s: SessionDep) -> VariantPage:
    items, nxt = paginate(_svc(s).list_variants(s.ctx, product_id), lambda x: (x.variant_code, str(x.id)), p)
    return VariantPage(items=[_variant(x) for x in items], next_cursor=nxt)


@router.get("/variants/{variant_id}", response_model=VariantOut, summary="Read a variant (NEW N-97)")
def get_variant(variant_id: UUID, s: SessionDep) -> VariantOut:
    return _variant(_svc(s).get_variant(s.ctx, variant_id))


@router.put("/variants/{variant_id}/compliance-profile", response_model=VariantOut,
            summary="Set a variant's compliance profile and ASIL level (NEW, PH-05-CONTRACT; ADR-089 §4, ADR-090)")
def set_compliance_profile(variant_id: UUID, body: CompliancePolicyIn, s: SessionDep) -> VariantOut:
    return _variant(_svc(s).set_compliance_profile(s.ctx, variant_id, body.compliance_profile, body.asil_level,
                                                   body.decision_ref))
