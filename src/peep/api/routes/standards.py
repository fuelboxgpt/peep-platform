"""PH-05 locked routes of WT-2: versioned standard packages (iso26262, aspice) — task PH-05-CONTRACT (ADR-089 §4).

Contract only: both routes answer 501 NOT_IMPLEMENTED until WT-2 builds the loader (tasks/PH-05/STAGE_PLAN.md). The
package file format is ``contracts/schemas/domain/standard_package.schema.json``; the response bodies are in
``peep.api.models_ph05``. WT-2 replaces the bodies, never the paths, parameters or bodies.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter

from peep.api.deps import PageDep, SessionDep
from peep.api.models_ph05 import StandardOut, StandardPage
from peep.shared.errors import PortError

router = APIRouter(tags=["standards"])
WT2 = "(PH-05 WT-2; NEW, PH-05-CONTRACT)"


def _todo(operation: str):
    raise PortError("NOT_IMPLEMENTED", f"{operation} is part of the locked PH-05 contract; WT-2 builds it",
                    details={"operation": operation})


@router.get("/standards", response_model=StandardPage, summary=f"List the loaded standard packages {WT2}")
def list_standards(p: PageDep, s: SessionDep) -> StandardPage:
    _todo("list_standards")


@router.get("/standards/{package_id}/{version}", response_model=StandardOut,
            summary=f"Read one standard package: clauses, work products, tailoring, FMEDA targets {WT2}")
def get_standard(package_id: Literal["iso26262", "aspice"], version: str, s: SessionDep) -> StandardOut:
    _todo("get_standard")
