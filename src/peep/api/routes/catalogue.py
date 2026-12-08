"""MOD-05 knowledge catalogue read for the web UI: ``GET /topologies`` (NEW N-120, task UI-01b; owner answer
"New read-only topology list from the loaded packages", APPROVED 2026-12-08, tasks/UI-01/DECISIONS.md). The answer
also lists the system-root types, which the "add the system root" form needs; see ``peep.design_model.catalogue``."""

from __future__ import annotations

from fastapi import APIRouter

from peep.api.deps import PageDep, SessionDep, paginate
from peep.api.models import ConfigOptionOut, IndexDomainOut, RootTypeOut, TopologyOut, TopologyPage
from peep.design_model.catalogue import TopologyCatalogueImpl

router = APIRouter(tags=["catalogue"])


def _domains(ds) -> list[IndexDomainOut]:
    return [IndexDomainOut(key=d.key, default_values=d.default_values) for d in ds]


@router.get("/topologies", response_model=TopologyPage,
            summary="List the topologies of the loaded packages with the options each needs, and the system-root types "
            "(NEW N-120, APPROVED owner 2026-12-08)")
def list_topologies(p: PageDep, s: SessionDep) -> TopologyPage:
    cat = TopologyCatalogueImpl(s.conn, s.tenant)
    items, nxt = paginate(cat.list_topologies(s.ctx), lambda t: (t.key, t.variant, t.revision), p)
    roots = cat.list_root_types(s.ctx)
    return TopologyPage(
        items=[TopologyOut(**{**t.__dict__, "index_domains": _domains(t.index_domains),
                              "config_options": [ConfigOptionOut(name=o.name, values_named=o.values_named)
                                                 for o in t.config_options]}) for t in items],
        next_cursor=nxt,
        system_root_types=[RootTypeOut(**{**r.__dict__, "index_domains": _domains(r.index_domains)}) for r in roots])
