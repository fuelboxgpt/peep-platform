"""MOD-06 evaluator port (I-6). Protocol only (CL-07).

The interchange form is the neutral JSON AST (OD-01a, APPROVED;
``contracts/schemas/domain/expression_ast.schema.json``). The engine behind this port is PEEP's own
evaluator (OD-01b, DR-050): ``peep.analysis.evaluator``. Evaluator v0 implemented it in S1 (GA-06).
Result fields: ``contracts/schemas/domain/evaluation_result.schema.json``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Any, Protocol

from peep.shared.context import CallContext


class Truth(str, Enum):
    T = "T"
    F = "F"
    U = "U"
    E = "E"


@dataclass(frozen=True)
class TypedAst:
    ast: dict[str, Any]
    result_type: str           # BOOL | QUANTITY | NUMBER | ENUM | INTERVAL
    dimension: str | None


@dataclass(frozen=True)
class Evaluation:
    truth: Truth | None        # for boolean expressions
    value: Any | None          # for value expressions, with unit
    error_code: str | None     # error channel; set when truth is E
    trace: tuple[str, ...]     # explanation trace (CP §2.6 G7)
    # operating context that decided a result taken over several contexts (max_over/min_over over the
    # envelope); ties go to the first key in sorted order; None otherwise and on ERROR (RC-072, DR-053 item 3)
    governing_context: str | None = None
    # which arguments of and / or / implies decided the result, outermost first (OI-064); empty when every
    # argument was needed
    deciding: tuple[str, ...] = ()


class Evaluator(Protocol):
    def typecheck(self, ctx: CallContext, ast: dict[str, Any], signature: Mapping[str, str]) -> TypedAst:
        """Timeout: 1 s.
        Errors: EXPR_TYPE_ERROR, EXPR_DIMENSION_ERROR, EXPR_UNKNOWN_FUNCTION, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def evaluate(self, ctx: CallContext, ast: TypedAst, bindings: Mapping[str, Any], context_key: str) -> Evaluation:
        """Deterministic and sandboxed; K3 + ERROR semantics (S1 §4.8).

        Resource limits are part of the result, not the call: an expression over its CPU or
        memory limit returns truth E with error_code EXPR_RESOURCE_LIMIT (CP OD01-N3). The call
        context deadline and cancellation apply to the call as a whole.

        Timeout: 1 s per expression (CPU limit inside the sandbox).
        Errors: DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...


class ImpactService(Protocol):
    """MOD-06 impact (I-12 ``preview_impact``; MM-06.08; task S3-IMP, DR-067 PROPOSED). Computational staleness only:
    a result is CALC_STALE when an input fingerprint it stored differs from what the revision supplies now (P.2).
    Implementation: ``peep.analysis.impact.ImpactServiceImpl``."""

    def report(self, ctx: CallContext, revision: Any) -> Any:
        """Every result of every run of the revision with its staleness and reasons; reads only.

        Timeout: 30 s.
        Errors: REVISION_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def preview(self, ctx: CallContext, revision: Any, changes: Any) -> Any:
        """Which results that are current now the changes (path, definition, context) would make stale, transitively
        and per context; writes nothing.

        Timeout: 30 s.
        Errors: REVISION_NOT_FOUND, REQ_SCHEMA_INVALID, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...
