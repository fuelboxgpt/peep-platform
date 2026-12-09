"""TR-5 (S1 §6.3, P-02): audit every write rejected because the revision is frozen — task CL-11e R-09.

A trigger cannot record the rejection (its own write would roll back with the failed transaction), so the writer
records it in a separate transaction after the rollback. ``audits_frozen_writes`` wraps the public write operations of
the module services (WP4A structure, WP3 parameters); the record is written through WP2's role (WP2 owns the audit
trail for design revisions).
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable
from typing import Any, TypeVar
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.shared.context import CallContext
from peep.shared.errors import PortError

F = TypeVar("F", bound=Callable[..., Any])
log = logging.getLogger(__name__)


def record_rejected_frozen_write(conn: psycopg.Connection, tenant: UUID, ctx: CallContext, revision: UUID,
                                 operation: str) -> None:
    """Write the audit event ``REJECTED_FROZEN_WRITE:<operation>`` in its own transaction (N-82)."""
    with unit_of_work(conn, "peep_wp2", tenant) as c:
        c.execute("INSERT INTO platform.audit_event (tenant_id, actor_id, actor_kind, action, object_kind, object_id, "
                  "correlation_id, chain_seq, row_hash) VALUES (%s,%s,%s,%s,'DESIGN_REVISION',%s,%s,0,'')",
                  (tenant, ctx.actor.id, ctx.actor.kind.value, f"REJECTED_FROZEN_WRITE:{operation}"[:120], revision,
                   ctx.correlation_id))


def audits_frozen_writes(revision_of: Callable[..., UUID] | None = None) -> Callable[[F], F]:
    """Decorate a service write ``method(self, ctx, revision, …)``; ``revision_of(self, *args)`` finds it otherwise.

    On PortError REVISION_FROZEN the rejection is audited, then the original error is re-raised unchanged. A failure to
    write the audit event is logged and does not mask the original error. Scratch services (verification replay) are
    skipped: they never write to a frozen revision.
    """
    def wrap(fn: F) -> F:
        @functools.wraps(fn)
        def inner(self, ctx: CallContext, *args, **kwargs):
            try:
                return fn(self, ctx, *args, **kwargs)
            except PortError as e:
                if e.code == "REVISION_FROZEN" and not getattr(self, "scratch", False):
                    try:
                        revision = revision_of(self, *args) if revision_of else args[0]
                    except Exception:                            # the audit must not mask the caller's error
                        log.exception("TR-5 could not determine the revision")
                        raise e from None
                    try:
                        record_rejected_frozen_write(self.conn, self.tenant, ctx, revision, fn.__name__)
                    except Exception:                            # never hide the caller's error
                        log.exception("TR-5 audit of a rejected frozen write failed")
                raise
        return inner  # type: ignore[return-value]
    return wrap


def record_security_event(conn: psycopg.Connection, tenant: UUID, ctx: CallContext, revision: UUID, code: str,
                          subject: str) -> None:
    """Write the audit event ``SECURITY:<code>:<subject>`` in its own transaction (S3-SEL PR-S3SEL-003: a selection
    report whose artefact or record rows were changed). A failure to write it is logged; the caller's error stands."""
    try:
        with unit_of_work(conn, "peep_wp2", tenant) as c:
            c.execute("INSERT INTO platform.audit_event (tenant_id, actor_id, actor_kind, action, object_kind, object_id, "
                      "correlation_id, chain_seq, row_hash) VALUES (%s,%s,%s,%s,'DESIGN_REVISION',%s,%s,0,'')",
                      (tenant, ctx.actor.id, ctx.actor.kind.value, f"SECURITY:{code}:{subject}"[:120], revision,
                       ctx.correlation_id))
    except Exception:                                    # never hide the caller's error
        log.exception("security audit event %s failed", code)
