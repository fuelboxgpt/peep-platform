"""The production evaluator behind I-6 (``peep.analysis.ports.Evaluator``): PEEP's own engine over the neutral AST.

From GD-01 candidate A (``spikes/gd01/engine_a``, DR-050). The spike walked the AST on every evaluation; here the AST
is compiled once into a tree of Python closures (``compile_ast``), and each evaluation converts every binding value at
most once (``values.Bindings``) — the two speed steps DR-050 names. Semantics are unchanged against the spike except
for the DR-053 items and the proposed items listed in ``values`` and ``tasks/S2-EVAL/RESULT_r2.md``. The engine is total: ``evaluate`` never raises; every fault is ERROR with a
catalogue code (MM-06.05 row 14). It never reads files, the network or the clock other than the CPU budget.

Binding keys (GD01-N-01): ``<parameter>@<element>``. Inside a lambda over objects the bound object's path is used.
``__self__`` names the object a scoped rule is checked for; a bind of ``self`` (or ``self:<port>``, ``self#<net>``)
then reads that object's path. Without ``__self__`` the bind stays the literal ``self`` (GD-01 corpus form).
``bindings`` may be a raw mapping or a ``values.Bindings`` prepared once per calculation run (``prepare_bindings``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from peep.analysis.ports import Evaluation, TypedAst
from peep.shared.context import CallContext

from . import values as V
from .typecheck import typecheck as _typecheck

#: Pinned in lockfile section E (DR-062). 1.1.0 (S3-PLAN, OI-064): the governing context is the first envelope
#: aggregation of the logic branches that decided the result; 1.0.0 named the first one evaluated.
EVALUATOR_VERSION = "1.1.0"
LEGACY_EVALUATOR_VERSION = "1.0.0"       # behaviour kept for the replay of runs stored by evaluator 1.0.0
DESIGN_WIDE = "DESIGN_WIDE"

Fn = Callable[["_Run", "V.Ctx | None", dict], Any]


class _Run:
    __slots__ = ("b", "budget", "deciding", "gov", "obj_depth", "self_path", "trace", "track")

    def __init__(self, b: V.Bindings, trace: list[str], track: bool = True):
        self.b = b
        self.trace = trace
        self.budget = V.Budget()
        self.gov: list[str] = []           # governing contexts of the top-level aggregations that still decide
        self.deciding: list[str] = []      # deciding-branch record (OI-064)
        self.track = track                 # False: evaluator 1.0.0 behaviour (every evaluated branch counts)
        self.obj_depth = 0                 # > 0 inside any lambda (over objects or over contexts)
        self.self_path = b.self_path


@dataclass(frozen=True)
class Compiled:
    """An expression compiled once; evaluate it any number of times (thread-safe: closures hold no state)."""

    ast: dict[str, Any]
    fn: Fn | None
    limit: V.Err | None          # static-limit fault found before compiling (nothing is evaluated)


def compile_ast(ast: Any) -> Compiled:
    lim = V.static_limits(ast)
    if lim is not None:
        return Compiled(ast=ast, fn=None, limit=lim)
    return Compiled(ast=ast, fn=_c(ast), limit=None)


class PeepEvaluator:
    """Implements ``peep.analysis.ports.Evaluator`` (I-6)."""

    def __init__(self, deciding_branches: bool = True):
        """``deciding_branches=False`` gives the 1.0.0 behaviour (governing context = the first top-level envelope
        aggregation evaluated, whatever branch decided); used only to replay runs that evaluator 1.0.0 stored."""
        self.deciding_branches = deciding_branches
        self.version = EVALUATOR_VERSION if deciding_branches else LEGACY_EVALUATOR_VERSION

    def typecheck(self, ctx: CallContext | None, ast: dict[str, Any], signature: Mapping[str, str]) -> TypedAst:
        return _typecheck(ast, signature)

    def compile(self, ast: TypedAst | dict[str, Any]) -> Compiled:
        return compile_ast(ast.ast if isinstance(ast, TypedAst) else ast)

    def evaluate(self, ctx: CallContext | None, ast: TypedAst | Compiled | dict[str, Any],
                 bindings: Mapping[str, Any] | V.Bindings, context_key: str = DESIGN_WIDE) -> Evaluation:
        trace: list[str] = []
        try:
            comp = ast if isinstance(ast, Compiled) else self.compile(ast)
            if comp.limit is not None:
                return V.to_evaluation(comp.limit, trace)
            b = V.prepare_bindings(bindings)
            run = _Run(b, trace, self.deciding_branches)
            cx: V.Ctx | None = None
            if context_key != DESIGN_WIDE:
                if context_key not in b.contexts:
                    return V.to_evaluation(V.Err(V.TYPE, f"context {context_key!r} is not bound"), trace)
                cx = V.Ctx(context_key)
            v = comp.fn(run, cx, {})
        except V.ResourceLimit as e:
            return V.to_evaluation(V.Err("EXPR_RESOURCE_LIMIT", str(e)), trace)
        except RecursionError:
            return V.to_evaluation(V.Err("EXPR_RESOURCE_LIMIT", "recursion limit"), trace)
        except Exception as e:  # noqa: BLE001 - totality (MM-06.05 row 14): nothing escapes
            return V.to_evaluation(V.Err(V.TYPE, f"internal fault: {type(e).__name__}"), trace)
        return V.to_evaluation(v, trace, run.gov[0] if run.gov else None, tuple(run.deciding))


# ------------------------------------------------------------------------------------------------ compiler
def _const(v: Any) -> Fn:
    def f(run: _Run, cx, env):
        run.budget.tick()
        return v
    return f


def _err(code: str, msg: str) -> Fn:
    return _const(V.Err(code, msg))


def _c(n: Any) -> Fn:
    if not isinstance(n, dict):
        return _err(V.TYPE, "node is not an object")
    lit = V.literal(n)
    if lit is not None:
        return _const(lit)
    if "param" in n:
        return _param(n)
    if "interval" in n:
        iv = n["interval"] if isinstance(n["interval"], dict) else {}
        lo, hi = _c(iv.get("lo")), _c(iv.get("hi"))

        def f_iv(run, cx, env):
            run.budget.tick()
            return V.interval(lo(run, cx, env), hi(run, cx, env))
        return f_iv
    if "var" in n:
        name = n["var"]

        def f_var(run, cx, env):
            run.budget.tick()
            return env.get(name, V.Err(V.TYPE, f"unbound variable {name!r}"))
        return f_var
    if "op" in n:
        return _op(n)
    if "call" in n:
        return _call(n)
    return _err(V.TYPE, f"unrecognised node {sorted(n)}")


def _self_key(param: str, bind: str, self_path: str | None) -> str:
    if self_path is not None and (bind == "self" or bind.startswith(("self:", "self#"))):
        return f"{param}@{self_path}{bind[4:]}"
    return f"{param}@{bind}"


def _param(n: dict) -> Fn:
    param, bind = n["param"], n.get("bind", "")
    if isinstance(bind, dict):
        var = bind.get("var")

        def f_bound(run, cx, env):
            run.budget.tick()
            target = env.get(var)
            if not isinstance(target, str):
                return V.Err(V.TYPE, f"bind variable {var!r} is not an object")
            return run.b.lookup(f"{param}@{target}", cx, run.trace)
        return f_bound
    if not isinstance(bind, str):
        return _err(V.TYPE, "bind must be an element path or a variable")
    fixed = f"{param}@{bind}"
    is_self = bind == "self" or bind.startswith(("self:", "self#"))

    def f_param(run, cx, env):
        run.budget.tick()
        key = _self_key(param, bind, run.self_path) if is_self else fixed
        return run.b.lookup(key, cx, run.trace)
    return f_param


_LOGIC = {"and": V.k3_and, "or": V.k3_or}


def _decided(op: str, truths: list[Any], result: Any) -> list[int]:
    """Indices of the arguments of ``and`` / ``or`` that decided ``result`` (Kleene logic with an absorbing error):
    an error is decided by the erroneous arguments; ``and`` = F by the false ones, ``or`` = T by the true ones; UNKNOWN
    by the unknown ones; otherwise (``and`` = T, ``or`` = F) every argument was needed."""
    if type(result) is V.Err:
        return [i for i, t in enumerate(truths) if type(t) is V.Err]
    if result is V.UNK:
        return [i for i, t in enumerate(truths) if t is V.UNK]
    short = V.F if op == "and" else V.T
    if result is short:
        return [i for i, t in enumerate(truths) if t is short]
    return list(range(len(truths)))


def _logic(run: _Run, cx, env, fs: list[Fn], op: str, name: str) -> Any:
    """Evaluate ``and`` / ``or`` / ``implies`` (as ``or(not a, b)``) without short-circuit (E absorbs, S1 §4.8 G5) and
    keep, of the governing contexts found in the arguments, only those of the arguments that decided the result
    (OI-064: an aggregation in a branch that did not decide is not named)."""
    vals, spans = [], []
    for f in fs:
        a = len(run.gov)
        vals.append(f(run, cx, env))
        spans.append((a, len(run.gov)))
    truths = [V.as_truth(v) for v in vals]
    if name == "implies":
        if len(truths) != 2:
            return V.Err(V.TYPE, "implies needs two")
        truths = [V.k3_not(truths[0]), truths[1]]
    result = _LOGIC[op](truths)
    if run.track and run.obj_depth == 0:
        keep = _decided(op, truths, result)
        # recorded only where it matters for the governing context: some argument holds an envelope aggregation
        if len(keep) < len(fs) and any(e > a for a, e in spans):
            run.gov[spans[0][0]:] = [g for i in keep for g in run.gov[spans[i][0]:spans[i][1]]]
            run.deciding.append(f"{name} = {V.show(result)}: decided by argument{'s' if len(keep) != 1 else ''} "
                                f"{', '.join(str(i + 1) for i in keep)} of {len(fs)}")
    return result


def _op(n: dict) -> Fn:
    op, args = n.get("op"), n.get("args")
    if not isinstance(op, str) or op not in V.OPS:
        return _err("EXPR_UNKNOWN_FUNCTION", f"operator {op!r} is not in the fixed list")
    if not isinstance(args, list) or not V.arity_ok(op, len(args)):
        return _err(V.TYPE, f"{op}: wrong number of arguments")
    fs = [_c(a) for a in args]

    def ev(run, cx, env) -> list[Any]:
        return [f(run, cx, env) for f in fs]          # no short-circuit: E absorbs (S1 §4.8 G5)

    if op in _LOGIC:
        def f_logic(run, cx, env):
            run.budget.tick()
            return _logic(run, cx, env, fs, op, op)
        return f_logic
    if op == "not":
        def f_not(run, cx, env):
            run.budget.tick()
            return V.k3_not(ev(run, cx, env)[0])
        return f_not
    if op == "implies":
        def f_imp(run, cx, env):
            run.budget.tick()
            return _logic(run, cx, env, fs, "or", "implies")
        return f_imp
    if op in ("eq", "ne", "lt", "le", "gt", "ge"):
        a, b = fs

        def f_cmp(run, cx, env):
            run.budget.tick()
            return V.compare(op, a(run, cx, env), b(run, cx, env))
        return f_cmp
    if op in ("add", "sub", "mul", "div", "neg"):
        def f_ar(run, cx, env):
            run.budget.tick()
            return V.arith(op, ev(run, cx, env))
        return f_ar
    g2 = V.member_in if op == "in" else V.subset_of

    def f_set(run, cx, env):
        run.budget.tick()
        return g2(*ev(run, cx, env))
    return f_set


def _lambda(node: Any, as_ctx: bool) -> Callable[[_Run, Any, dict, tuple[str, ...]], list[Any]]:
    if not isinstance(node, dict) or not isinstance(node.get("lambda"), dict):
        def bad(run, cx, env, items):
            return [V.Err(V.TYPE, "expected a lambda")]
        return bad
    var, body = node["lambda"].get("var"), _c(node["lambda"].get("body"))
    if as_ctx:
        def over_ctx(run, cx, env, items):
            run.obj_depth += 1
            try:
                return [body(run, V.Ctx(k), env) for k in items]
            finally:
                run.obj_depth -= 1
        return over_ctx

    def over_obj(run, cx, env, items):
        run.obj_depth += 1
        try:
            return [body(run, cx, {**env, var: p}) for p in items]
        finally:
            run.obj_depth -= 1
    return over_obj


def _call(n: dict) -> Fn:
    name, args, filt = n.get("call"), n.get("args", []), n.get("filter")
    if not isinstance(name, str) or name not in V.FUNCTIONS:
        return _err("EXPR_UNKNOWN_FUNCTION", f"function {name!r} is not in the fixed list")
    if not isinstance(args, list):
        return _err(V.TYPE, f"{name}: args must be a list")
    if name in ("objects", "children", "port", "net"):
        def f_sel(run, cx, env):
            run.budget.tick()
            return V.select(name, filt, run.b, run.trace)
        return f_sel
    if name == "path_crosses_barrier":
        def f_bar(run, cx, env):
            run.budget.tick()
            return V.barrier(filt, run.b, run.trace)
        return f_bar
    if name == "assigned_type":
        var = args[0]["var"] if args and isinstance(args[0], dict) and "var" in args[0] else None

        def f_at(run, cx, env):
            run.budget.tick()
            path = env.get(var) if var is not None else (run.self_path or run.b.scope)
            return run.b.lookup(f"assigned_type@{path}", None, run.trace)
        return f_at
    if name in ("forall", "exists"):
        return _quant(name, args)
    if name in ("max_over", "min_over"):
        return _agg(name, args)
    fs = [_c(a) for a in args]
    if name == "count":
        def f_count(run, cx, env):
            run.budget.tick()
            vals = [f(run, cx, env) for f in fs]
            return V.count(vals[0]) if len(vals) == 1 else V.Err(V.TYPE, "count needs one set")
        return f_count
    if name == "k_mod":
        def f_kmod(run, cx, env):
            run.budget.tick()
            vals = [f(run, cx, env) for f in fs]
            return V.k_mod(vals[0]) if len(vals) == 1 else V.Err(V.TYPE, "k_mod needs one argument")
        return f_kmod
    if name == "implies":
        def f_impl(run, cx, env):
            run.budget.tick()
            return _logic(run, cx, env, fs, "or", "implies")
        return f_impl

    def f_math(run, cx, env):
        run.budget.tick()
        return V.math_fn(name, [f(run, cx, env) for f in fs])
    return f_math


def _quant(name: str, args: list) -> Fn:
    if not args:
        return _err(V.TYPE, f"{name} needs a set")
    sf = _c(args[0])
    if len(args) == 1 and name == "exists":
        def f_ne(run, cx, env):
            run.budget.tick()
            return V.nonempty(sf(run, cx, env))
        return f_ne
    if len(args) != 2:
        def f_bad(run, cx, env):
            run.budget.tick()
            sf(run, cx, env)
            return V.Err(V.TYPE, f"{name} needs (set, lambda)")
        return f_bad
    lam = _lambda(args[1], False)

    def f_q(run, cx, env):
        run.budget.tick()
        sv = sf(run, cx, env)
        return V.fold(name, sv, lam(run, cx, env, V.members(sv)))
    return f_q


def _agg(name: str, args: list) -> Fn:
    if len(args) == 1:
        lam = _lambda(args[0], True)

        def f_env(run, cx, env):
            run.budget.tick()
            keys = run.b.context_keys()
            v, g = V.aggregate(name, keys, lam(run, cx, env, keys))
            if g is not None:
                run.trace.append(f"governing_context={g} ({name})")
                # the field: the first envelope aggregation outside every lambda (S2E-N-01). Inside a per-object or
                # per-context lambda there is no single governing context; those stay in the trace, and check_scope
                # reports one per scope object (PR-S2EVAL-004, -022). An aggregation in a logic branch that did not
                # decide the result is dropped again by ``_logic`` (OI-064).
                if run.obj_depth == 0:
                    run.gov.append(g)
            return v
        return f_env
    if len(args) == 2:
        sf, lam2 = _c(args[0]), _lambda(args[1], False)

        def f_set(run, cx, env):
            run.budget.tick()
            sv = sf(run, cx, env)
            if V.is_bad(sv):
                return sv
            if not isinstance(sv, V.ObjSet):
                return V.Err(V.TYPE, f"{name} needs a set")
            v, g = V.aggregate(name, sv.paths, lam2(run, cx, env, sv.paths))
            if g is not None:
                run.trace.append(f"governing_object={g} ({name})")
            return v
        return f_set
    return _err(V.TYPE, f"{name} needs (lambda) or (set, lambda)")
