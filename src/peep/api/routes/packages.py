"""MOD-04 knowledge package read route: ``GET /packages`` (NEW N-110, task PKG-01; owner decision "Load them, clearly
marked FIXTURE", and N-110 APPROVED, tasks/PKG-01/DECISIONS.md). N.2 has no package route; the UI needs to show which packages are loaded
and that they contain FIXTURE content. Publication stays off the API (installer and ``python -m peep.knowledge.shipped``).
"""

from __future__ import annotations

from fastapi import APIRouter

from peep.api.deps import PageDep, SessionDep, paginate
from peep.api.models import PackageOut, PackagePage, ShippedProblemOut
from peep.knowledge.catalogue import PackageCatalogueImpl

router = APIRouter(tags=["packages"])


@router.get("/packages", response_model=PackagePage,
            summary="List the knowledge packages this install can use, with their FIXTURE flag and whether the shipped "
            "set is complete (NEW N-110, APPROVED owner 2026-12-07)")
def list_packages(p: PageDep, s: SessionDep) -> PackagePage:
    cat = PackageCatalogueImpl(s.conn, s.tenant)
    rows = cat.list_packages(s.ctx)
    problems = cat.shipped_problems()
    items, nxt = paginate(rows, lambda x: (x.package_id, x.version, str(x.package_version_id)), p)
    return PackagePage(items=[PackageOut(**x.__dict__) for x in items], next_cursor=nxt,
                       shipped_complete=not problems, shipped_problems=[ShippedProblemOut(**x.__dict__) for x in problems])
