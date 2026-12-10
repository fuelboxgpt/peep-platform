"""Dependency edges: the authoring ban of S1 T2-20 / AIB N-15 (task S3-ST, OI-068; PROPOSED).

Rev 3.0 B.11: the *instance graph* of a revision (item 2) — which method or rule reads which value — "is computed and
cached by hash, never hand-authored"; only the *trace graph* (item 3: allocations, decisions on evidence, schematic net
realising a topology net, …) is authored (``dependency_edge`` origin AUTHORED, AIB §14.3, OD-14). S1 T2-20 / N-15:
authoring a VALUE_DEPENDENCY edge with origin AUTHORED is refused with EDGE_TYPE_NOT_AUTHORABLE.

Built here: the refusal at the API (``POST /revisions/{id}/dependency-edges``). The planner derives value dependencies
from the method and rule bindings on every run (``peep.analysis.planner``); it does not store them as edges. No
authorable edge kind exists yet: the trace graph (OD-14) is a later stage, so any other kind is refused as not
available, never stored. Nothing is written by this module.
"""

from __future__ import annotations

from typing import NoReturn
from uuid import UUID

import psycopg

from peep.db.session import as_module, unit_of_work
from peep.revision import state_port as wp2
from peep.shared.context import CallContext
from peep.shared.errors import PortError

#: Edge kinds the platform derives and never accepts from a user (B.11 item 2), with the reason given in the refusal
DERIVED_ONLY = {"VALUE_DEPENDENCY": "value dependencies are derived by the planner from the method and rule bindings "
                                    "on every run (Rev 3.0 B.11 item 2: computed and cached by hash, never "
                                    "hand-authored)"}


class DependencyEdgeServiceImpl:
    """WP5's dependency-edge service. Role ``peep_wp5``; the revision state through WP2's port."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def author(self, ctx: CallContext, revision: UUID, edge_kind: str) -> NoReturn:
        """Refuse an authored edge: EDGE_TYPE_NOT_AUTHORABLE for a derived kind (N-15), REQ_SCHEMA_INVALID for any other
        kind (no authorable kind exists before the trace graph, OD-14). An unknown revision is REVISION_NOT_FOUND."""
        ctx.with_budget(5).check("author_dependency_edge")
        with unit_of_work(self.conn, "peep_wp5", self.tenant) as c, as_module(c, "peep_wp2"):
            if wp2.revision_state(c, revision) is None:
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
        if edge_kind in DERIVED_ONLY:
            raise PortError("EDGE_TYPE_NOT_AUTHORABLE", f"a {edge_kind} edge with origin AUTHORED is refused: "
                            f"{DERIVED_ONLY[edge_kind]} (S1 T2-20, N-15)", details={"edge_kind": edge_kind})
        raise PortError("REQ_SCHEMA_INVALID", f"edge kind {edge_kind!r} cannot be authored: no authorable edge kind "
                        "exists yet (the trace graph, OD-14, is a later stage)",
                        details={"field": "edge_kind", "edge_kind": edge_kind})
