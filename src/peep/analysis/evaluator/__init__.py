"""MOD-06 production expression evaluator (I-6): PEEP's own engine over the neutral AST (OD-01b, DR-050, DR-053).

- ``PeepEvaluator``: implements ``peep.analysis.ports.Evaluator`` (type-check, compile, evaluate).
- ``check_constraint`` / ``check_scope``: the S1 §4.8 constraint layer with margins and the governing context.
"""

from .constraint import ConstraintResult, check_constraint, check_scope
from .engine import DESIGN_WIDE, EVALUATOR_VERSION, Compiled, PeepEvaluator, compile_ast

__all__ = ["DESIGN_WIDE", "EVALUATOR_VERSION", "Compiled", "ConstraintResult", "PeepEvaluator", "check_constraint",
           "check_scope", "compile_ast"]
