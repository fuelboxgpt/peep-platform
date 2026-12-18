"""PH-05 routes of WT-2: versioned standard packages (iso26262, aspice) — ADR-089 §4, ADR-090 items 6 and 7.

Read-only. The packages are published by ``python -m peep.knowledge.standards`` (never through the API, like every
other knowledge package); these routes list them and return one package in the locked bodies of
``peep.api.models_ph05``. The file format is ``contracts/schemas/domain/standard_package.schema.json``.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter

from peep.api.deps import PageDep, SessionDep, paginate
from peep.api.models_ph05 import (
    FmedaTargetOut,
    StandardClauseOut,
    StandardOut,
    StandardPage,
    StandardSummaryOut,
    StandardWorkProductOut,
    TailoringRowOut,
)
from peep.knowledge.standards import StandardCatalogueImpl, StandardSummary

router = APIRouter(tags=["standards"])
WT2 = "(PH-05 WT-2; NEW, PH-05-CONTRACT)"


def _summary(x: StandardSummary) -> dict:
    return {"package_id": x.package_id, "version": x.version, "title": x.title, "edition": x.edition,
            "content_hash": x.content_hash}


@router.get("/standards", response_model=StandardPage, summary=f"List the loaded standard packages {WT2}")
def list_standards(p: PageDep, s: SessionDep) -> StandardPage:
    rows = StandardCatalogueImpl(s.conn, s.tenant).list_standards(s.ctx)
    items, nxt = paginate(rows, lambda x: (x.package_id, x.version), p)
    return StandardPage(items=[StandardSummaryOut(**_summary(x)) for x in items], next_cursor=nxt)


@router.get("/standards/{package_id}/{version}", response_model=StandardOut,
            summary=f"Read one standard package: clauses, work products, tailoring, FMEDA targets {WT2}")
def get_standard(package_id: Literal["iso26262", "aspice"], version: str, s: SessionDep) -> StandardOut:
    std = StandardCatalogueImpl(s.conn, s.tenant).get_standard(s.ctx, package_id, version)
    c = std.content
    return StandardOut(
        **_summary(std.summary),
        clauses=[StandardClauseOut(clause_id=x["clause_id"], title=x["title"],
                                   work_products=std.work_products_of(x["clause_id"])) for x in c["clauses"]],
        work_products=[StandardWorkProductOut(work_product_id=x["work_product_id"], name=x["name"],
                                              clause_refs=x["clause_refs"], process_group=x.get("process_group"))
                       for x in c["work_products"]],
        tailoring=[TailoringRowOut(**x) for x in c["tailoring"]],
        fmeda_targets=[FmedaTargetOut(asil=x["asil"], spfm_min_pct=x.get("spfm_min_pct"),
                                      lfm_min_pct=x.get("lfm_min_pct"), pmhf_max_fit=x.get("pmhf_max_fit"),
                                      source_ref=x["source_ref"], verification=x["verification"])
                       for x in c["fmeda_targets"]])
