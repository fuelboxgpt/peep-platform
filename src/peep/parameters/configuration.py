"""WP3 stage configuration records (GB-04, APPROVED; PR-S1-010b) — WP3's port for WP4A.

GB-04: the configuration options (for example ``config.reverse_path_impl``) are owned by WP3 and read by WP4A
applicability at instantiation. WP4A calls these functions inside its own transaction after switching to ``peep_wp3``
(``peep.db.session.as_module``); it never touches ``wp3.stage_configuration`` itself.
"""

from __future__ import annotations

import uuid
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb


def record_stage_configuration(c, tenant: UUID, revision: UUID, stage_object_id: UUID,
                               configuration: dict[str, Any]) -> UUID:
    """Store the configuration used to instantiate a stage (or the system root) as a registered WP3 CONTENT row."""
    cid = uuid.uuid4()
    c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
              "VALUES (%s,%s,'STAGE_CONFIGURATION',true,'CONTENT',%s)", (tenant, cid, revision))
    c.execute("INSERT INTO wp3.stage_configuration (tenant_id, id, design_revision_id, stage_object_id, configuration) "
              "VALUES (%s,%s,%s,%s,%s)", (tenant, cid, revision, stage_object_id, Jsonb(configuration)))
    return cid


def stage_configurations(c, revision: UUID) -> dict[UUID, dict[str, Any]]:
    """Configuration per stage-root (and system-root) design object id."""
    return {r[0]: r[1] for r in c.execute(
        "SELECT stage_object_id, configuration FROM wp3.stage_configuration WHERE design_revision_id = %s",
        (revision,)).fetchall()}
