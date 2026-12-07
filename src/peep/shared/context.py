"""Call context passed to every port operation (Rev 3.0 N.4; CX-CL-07-D-005).

N.4 requires every port to define timeout and cancellation behaviour and the observability
fields correlation, causation and actor. One ``CallContext`` carries all of them, so every
operation has the same rules. Semantics (NEW, PROPOSED, RESULT CL-07 N-14):

* **Actor.** Every call names its actor (S1 §7.1). Reads take the context too, for audit and
  for RLS (the tenant comes from the authenticated session, Part V.3).
* **Correlation.** ``correlation_id`` is set once at the system edge (REST request, job,
  test) and passed unchanged through every nested port call. It is written to audit rows,
  logs and the ``correlation_id`` of every event the call emits (N.5).
* **Causation.** ``causation_id`` is the command or event that caused this call; ``None``
  for a call that starts at the edge. A provider that calls another port passes
  ``ctx.child(causation_id=<its own command id>)``. Events emitted by the call carry it.
* **Deadline.** ``deadline`` is an absolute ``time.monotonic()`` value. A provider checks it
  before starting and between steps; when it has passed, the provider rolls back the
  transaction and raises ``DEADLINE_EXCEEDED``. Each operation documents its default budget
  (``Timeout:`` in its docstring), used when the edge sets no deadline.
* **Cancellation.** Cooperative (N.6): the provider checks ``cancel.is_cancelled()`` at the
  same points; when set, it rolls back and raises ``OPERATION_CANCELLED``. Nothing is
  written in either case, except the audit row of a rejected frozen-revision write (TR-5).
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field, replace
from uuid import UUID, uuid4

from peep.shared.actors import Actor
from peep.shared.errors import PortError


class CancellationToken:
    """Thread-safe flag set by the caller and polled by the provider."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    def is_cancelled(self) -> bool:
        return self._event.is_set()


@dataclass(frozen=True)
class CallContext:
    actor: Actor
    correlation_id: UUID = field(default_factory=uuid4)
    causation_id: UUID | None = None
    deadline: float | None = None                 # absolute time.monotonic() value
    cancel: CancellationToken = field(default_factory=CancellationToken)
    expected_version: int | None = None           # N-115: revision version from If-Match; None = no check

    def child(self, causation_id: UUID) -> CallContext:
        """Context for a nested port call: same actor, correlation, deadline and token."""
        return replace(self, causation_id=causation_id)

    def with_budget(self, seconds: float) -> CallContext:
        """Apply an operation's default budget when the caller set no deadline."""
        if self.deadline is not None:
            return self
        return replace(self, deadline=time.monotonic() + seconds)

    def check(self, operation: str) -> None:
        """Raise if cancelled or past the deadline. Providers call this between steps."""
        if self.cancel.is_cancelled():
            raise PortError("OPERATION_CANCELLED", f"{operation} was cancelled")
        if self.deadline is not None and time.monotonic() > self.deadline:
            raise PortError("DEADLINE_EXCEEDED", f"{operation} exceeded its deadline")
