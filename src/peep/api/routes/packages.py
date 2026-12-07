"""MOD-04 knowledge package read route: ``GET /packages`` (NEW N-110, task PKG-01; owner decision "Load them, clearly
marked FIXTURE", tasks/PKG-01/DECISIONS.md). N.2 has no package route; the UI needs to show which packages are loaded
and that they contain FIXTURE content. Publication stays off the API (installer and ``python -m peep.knowledge.shipped``).
"""

from __future__ import annotations

from fastapi import APIRouter

from peep.api.deps import PageDep, SessionDep, paginate
from peep.api.models import PackageOut, PackagePage
from peep.knowledge.catalogue import PackageCatalogueImpl

router = APIRouter(tags=["packages"])


@router.get("/packages", response_model=PackagePage,
            summary="List the knowledge packages this install can use, with their FIXTURE flag (NEW N-110)")
def list_packages(p: PageDep, s: SessionDep) -> PackagePage:
    rows = PackageCatalogueImpl(s.conn, s.tenant).list_packages(s.ctx)
    items, nxt = paginate(rows, lambda x: (x.package_id, x.version, str(x.package_version_id)), p)
    return PackagePage(items=[PackageOut(**x.__dict__) for x in items], next_cursor=nxt)
