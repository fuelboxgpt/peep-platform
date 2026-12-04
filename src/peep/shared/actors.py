"""Actor passed to every state-changing call (S1 §7.1; N.5)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from peep.shared.ids import ActorId


class ActorKind(str, Enum):
    USER = "USER"
    SERVICE = "SERVICE"
    AI = "AI"      # AI identities may propose but never write parameter_instance (N-01)


@dataclass(frozen=True)
class Actor:
    id: ActorId
    kind: ActorKind
