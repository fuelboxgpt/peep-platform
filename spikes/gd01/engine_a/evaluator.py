"""Candidate A (OD-01b option A): PEEP evaluator over the neutral AST, behind I-6.

Grown from evaluator v0 (``src/peep/analysis/evaluator_v0.py``, unchanged): recursive descent, O(nodes) (S.4 MM-06.05
row 16), now over the full AST (quantities, intervals, arithmetic, sets, the CP §2.6 function list, lambdas).
Semantics come from ``spikes.gd01.common.semantics``; type and dimension checks from ``common.typecheck``.
Total: never raises from ``evaluate``; every fault is ERROR with a catalogue code.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from peep.analysis.ports import Evaluation, TypedAst
from peep.shared.context import CallContext

from ..common import semantics as S
from ..common.typecheck import typecheck as _typecheck


class EvaluatorA:
    """Implements ``peep.analysis.ports.Evaluator``."""

    name = "A (PEEP evaluator)"

    def typecheck(self, ctx: CallContext | None, ast: dict[str, Any], signature: Mapping[str, str]) -> TypedAst:
        return _typecheck(ast, signature)

    def evaluate(self, ctx: CallContext | None, ast: TypedAst | dict[str, Any], bindings: Mapping[str, Any],
                 context_key: str = "DESIGN_WIDE") -> Evaluation:
        node = ast.ast if isinstance(ast, TypedAst) else ast
        trace: list[str] = []
        lim = S.static_limits(node)
        if lim is not None:
            return S.to_evaluation(lim, trace)
        run = _Run(bindings, trace)
        try:
            v = run.ev(node, None, {})
        except S.ResourceLimit as e:
            v = S.Err("EXPR_RESOURCE_LIMIT", str(e))
        except RecursionError:
            v = S.Err("EXPR_RESOURCE_LIMIT", "recursion limit")
        except Exception as e:  # noqa: BLE001 - totality (MM-06.05 row 14): nothing escapes
            v = S.Err("EXPR_TYPE_ERROR", f"internal fault: {e!r}")
        return S.to_evaluation(v, trace)


class _Run:
    __slots__ = ("b", "budget", "trace")

    def __init__(self, bindings: Mapping[str, Any], trace: list[str]):
        self.b = bindings
        self.trace = trace
        self.budget = S.Budget()

    def ev(self, n: Any, cx: S.Ctx | None, env: dict[str, Any]) -> Any:
        self.budget.tick()
        if not isinstance(n, dict):
            return S.Err("EXPR_TYPE_ERROR", "node is not an object")
        lit = S.literal(n)
        if lit is not None:
            return lit
        if "param" in n:
            bind = n.get("bind", "")
            if isinstance(bind, dict):
                target = env.get(bind.get("var"))
                if not isinstance(target, str):
                    return S.Err("EXPR_TYPE_ERROR", f"bind variable {bind.get('var')!r} is not an object")
                key = f"{n['param']}@{target}"
            else:
                key = f"{n['param']}@{bind}"
            return S.lookup(self.b, key, cx, self.trace)
        if "interval" in n:
            iv = n["interval"] if isinstance(n["interval"], dict) else {}
            return S.interval(self.ev(iv.get("lo"), cx, env), self.ev(iv.get("hi"), cx, env))
        if "var" in n:
            return env.get(n["var"], S.Err("EXPR_TYPE_ERROR", f"unbound variable {n['var']!r}"))
        if "op" in n:
            return self.op(n, cx, env)
        if "call" in n:
            return self.call(n, cx, env)
        return S.Err("EXPR_TYPE_ERROR", f"unrecognised node {sorted(n)}")

    def op(self, n: dict, cx, env) -> Any:
        op, args = n.get("op"), n.get("args")
        if op not in S.OPS:
            return S.Err("EXPR_UNKNOWN_FUNCTION", f"operator {op!r} is not in the fixed list")
        if not isinstance(args, list) or not S.arity_ok(op, len(args)):
            return S.Err("EXPR_TYPE_ERROR", f"{op}: wrong number of arguments")
        vals = [self.ev(a, cx, env) for a in args]          # no short-circuit: E absorbs (G5)
        if op == "and":
            return S.k3_and(vals)
        if op == "or":
            return S.k3_or(vals)
        if op == "not":
            return S.k3_not(vals[0])
        if op == "implies":
            return S.k3_implies(*vals)
        if op in ("eq", "ne", "lt", "le", "gt", "ge"):
            return S.compare(op, *vals)
        if op in ("add", "sub", "mul", "div", "neg"):
            return S.arith(op, vals)
        if op == "in":
            return S.member_in(*vals)
        return S.subset_of(*vals)

    def lam(self, node: Any, cx, env, items, as_ctx: bool) -> list[Any]:
        if not isinstance(node, dict) or not isinstance(node.get("lambda"), dict):
            return [S.Err("EXPR_TYPE_ERROR", "expected a lambda")]
        var, body = node["lambda"].get("var"), node["lambda"].get("body")
        if as_ctx:
            return [self.ev(body, S.Ctx(k), env) for k in items]
        return [self.ev(body, cx, {**env, var: p}) for p in items]

    def call(self, n: dict, cx, env) -> Any:
        name, args, filt = n.get("call"), n.get("args", []), n.get("filter")
        if name not in S.FUNCTIONS:
            return S.Err("EXPR_UNKNOWN_FUNCTION", f"function {name!r} is not in the fixed list")
        if not isinstance(args, list):
            return S.Err("EXPR_TYPE_ERROR", f"{name}: args must be a list")
        if name in ("objects", "children", "port", "net"):
            return S.select(name, filt, self.b, self.trace)
        if name == "path_crosses_barrier":
            return S.barrier(filt, self.b, self.trace)
        if name == "assigned_type":
            path = env.get(args[0]["var"]) if args and isinstance(args[0], dict) and "var" in args[0] \
                else self.b.get("__scope__", "")
            return S.assigned_type(self.b, path, self.trace)
        if name in ("forall", "exists"):
            if not args:
                return S.Err("EXPR_TYPE_ERROR", f"{name} needs a set")
            sv = self.ev(args[0], cx, env)
            if len(args) == 1 and name == "exists":
                return S.nonempty(sv)
            if len(args) != 2:
                return S.Err("EXPR_TYPE_ERROR", f"{name} needs (set, lambda)")
            return S.fold(name, sv, self.lam(args[1], cx, env, S.members(sv), False))
        if name in ("max_over", "min_over"):
            if len(args) == 1:
                keys = S.context_keys(self.b)
                return S.aggregate(name, keys, self.lam(args[0], cx, env, keys, True), self.trace)
            if len(args) == 2:
                sv = self.ev(args[0], cx, env)
                if S.is_bad(sv):
                    return sv
                if not isinstance(sv, S.ObjSet):
                    return S.Err("EXPR_TYPE_ERROR", f"{name} needs a set")
                return S.aggregate(name, sv.paths, self.lam(args[1], cx, env, sv.paths, False), self.trace)
            return S.Err("EXPR_TYPE_ERROR", f"{name} needs (lambda) or (set, lambda)")
        vals = [self.ev(a, cx, env) for a in args]
        if name == "count":
            return S.count(vals[0]) if len(vals) == 1 else S.Err("EXPR_TYPE_ERROR", "count needs one set")
        if name == "k_mod":
            return S.k_mod(vals[0]) if len(vals) == 1 else S.Err("EXPR_TYPE_ERROR", "k_mod needs one argument")
        if name == "implies":
            return S.k3_implies(*vals) if len(vals) == 2 else S.Err("EXPR_TYPE_ERROR", "implies needs two")
        return S.math_fn(name, vals)
