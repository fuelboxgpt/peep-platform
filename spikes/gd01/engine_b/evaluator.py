"""Candidate B (OD-01b option B): the neutral AST compiled to CEL, with PEEP extension functions, behind I-6.

Engine: ``common-expression-language`` (PyPI, Apache-2.0), chosen in ``SCREENING.md`` (owner answer Q1).

How it works:
- Every AST node compiles to a CEL expression whose value is an integer **handle** into the evaluation's value arena.
- Every operator compiles to a registered PEEP extension function (``p_and``, ``p_cmp``, ``p_arith`` …). CEL's own
  ``&&``, ``||`` and ``!`` are not used: CEL returns ``false`` for ``false && <error>``, which breaks "E absorbs"
  (owner answer Q2; ``native_k3_gap`` measures the gap).
- Quantifiers and envelope aggregation use the CEL ``map`` macro to evaluate a lambda body per element. A PEEP fold
  or aggregate function then applies the K3 and governing-context rules.
- No string from the AST is ever spliced into CEL source. Parameter keys, filters and enum literals live in side
  tables and are referred to by integer index, so injection through the AST cannot change the CEL program.
- Type and dimension checks are the shared PEEP pre-pass (CP Rev 1.1 §2.3: "a PEEP dimensional pre-pass on the AST").

Not thread-safe: one evaluation at a time per evaluator instance (spike).
"""

from __future__ import annotations

import importlib.metadata
import json
from collections.abc import Mapping
from typing import Any

import cel

from peep.analysis.ports import Evaluation, TypedAst
from peep.shared.context import CallContext

from ..common import semantics as S
from ..common.typecheck import typecheck as _typecheck

ENGINE = "common-expression-language"
ENGINE_VERSION = importlib.metadata.version(ENGINE)


class _Program:
    __slots__ = ("cel", "consts", "source", "strings")

    def __init__(self, source: str, consts: list[Any], strings: list[Any]):
        self.source = source
        self.cel = cel.compile(source)
        self.consts = consts
        self.strings = strings


class _Compiler:
    def __init__(self) -> None:
        self.consts: list[Any] = []
        self.strings: list[Any] = []
        self.nvars = 0

    def const(self, v: Any) -> str:
        self.consts.append(v)
        return str(len(self.consts) - 1)

    def string(self, s: Any) -> int:
        self.strings.append(s)
        return len(self.strings) - 1

    def err(self, code: str, msg: str) -> str:
        return self.const(S.Err(code, msg))

    def fresh(self) -> str:
        self.nvars += 1
        return f"v{self.nvars}"

    def gen(self, n: Any, cx: str, env: dict[str, str]) -> str:
        if not isinstance(n, dict):
            return self.err("EXPR_TYPE_ERROR", "node is not an object")
        lit = S.literal(n)
        if lit is not None:
            return self.const(lit)
        if "param" in n:
            bind = n.get("bind", "")
            if isinstance(bind, dict):
                var = env.get(bind.get("var"))
                if var is None:
                    return self.err("EXPR_TYPE_ERROR", f"bind variable {bind.get('var')!r} is not an object")
                return f"p_getv({self.string(n['param'])}, {var}, {cx})"
            return f"p_get({self.string(str(n['param']) + '@' + str(bind))}, {cx})"
        if "interval" in n:
            iv = n["interval"] if isinstance(n["interval"], dict) else {}
            return f"p_iv({self.gen(iv.get('lo'), cx, env)}, {self.gen(iv.get('hi'), cx, env)})"
        if "var" in n:
            return env.get(n["var"]) or self.err("EXPR_TYPE_ERROR", f"unbound variable {n['var']!r}")
        if "op" in n:
            return self.op(n, cx, env)
        if "call" in n:
            return self.call(n, cx, env)
        return self.err("EXPR_TYPE_ERROR", f"unrecognised node {sorted(n)}")

    def op(self, n: dict, cx: str, env: dict[str, str]) -> str:
        op, args = n.get("op"), n.get("args")
        if op not in S.OPS:
            return self.err("EXPR_UNKNOWN_FUNCTION", f"operator {op!r} is not in the fixed list")
        if not isinstance(args, list) or not S.arity_ok(op, len(args)):
            return self.err("EXPR_TYPE_ERROR", f"{op}: wrong number of arguments")
        a = [self.gen(x, cx, env) for x in args]
        if op in ("and", "or"):
            return f"p_{op}([{', '.join(a)}])"
        if op == "not":
            return f"p_not({a[0]})"
        if op == "implies":
            return f"p_implies({a[0]}, {a[1]})"
        if op in ("eq", "ne", "lt", "le", "gt", "ge"):
            return f"p_cmp({self.string(op)}, {a[0]}, {a[1]})"
        if op in ("add", "sub", "mul", "div", "neg"):
            return f"p_arith({self.string(op)}, [{', '.join(a)}])"
        if op == "in":
            return f"p_in({a[0]}, {a[1]})"
        return f"p_subset({a[0]}, {a[1]})"

    def lam(self, node: Any, cx: str, env: dict[str, str], over: str, as_ctx: bool) -> str:
        if not isinstance(node, dict) or not isinstance(node.get("lambda"), dict):
            return f"[{self.err('EXPR_TYPE_ERROR', 'expected a lambda')}]"
        v = self.fresh()
        body = node["lambda"].get("body")
        inner = self.gen(body, v, env) if as_ctx else self.gen(body, cx, {**env, node["lambda"].get("var"): v})
        return f"{over}.map({v}, {inner})"

    def call(self, n: dict, cx: str, env: dict[str, str]) -> str:
        name, args, filt = n.get("call"), n.get("args", []), n.get("filter")
        if name not in S.FUNCTIONS:
            return self.err("EXPR_UNKNOWN_FUNCTION", f"function {name!r} is not in the fixed list")
        if not isinstance(args, list):
            return self.err("EXPR_TYPE_ERROR", f"{name}: args must be a list")
        if name in ("objects", "children", "port", "net"):
            return f"p_sel({self.string(name)}, {self.string(filt)})"
        if name == "path_crosses_barrier":
            return f"p_barrier({self.string(filt)})"
        if name == "assigned_type":
            if args and isinstance(args[0], dict) and "var" in args[0]:
                return f"p_assigned({env.get(args[0]['var'], '-1')})"
            return "p_assigned(-1)"
        if name in ("forall", "exists"):
            if not args:
                return self.err("EXPR_TYPE_ERROR", f"{name} needs a set")
            sv = self.gen(args[0], cx, env)
            if len(args) == 1 and name == "exists":
                return f"p_nonempty({sv})"
            if len(args) != 2:
                return self.err("EXPR_TYPE_ERROR", f"{name} needs (set, lambda)")
            return f"p_fold({self.string(name)}, {sv}, {self.lam(args[1], cx, env, f'p_members({sv})', False)})"
        if name in ("max_over", "min_over"):
            k = self.string(name)
            if len(args) == 1:
                return f"p_agg({k}, -1, p_ctxs(), {self.lam(args[0], cx, env, 'p_ctxs()', True)})"
            if len(args) == 2:
                sv = self.gen(args[0], cx, env)
                over = f"p_members({sv})"
                return f"p_agg({k}, {sv}, {over}, {self.lam(args[1], cx, env, over, False)})"
            return self.err("EXPR_TYPE_ERROR", f"{name} needs (lambda) or (set, lambda)")
        a = [self.gen(x, cx, env) for x in args]
        if name == "count":
            return f"p_count({a[0]})" if len(a) == 1 else self.err("EXPR_TYPE_ERROR", "count needs one set")
        if name == "k_mod":
            return f"p_kmod({a[0]})" if len(a) == 1 else self.err("EXPR_TYPE_ERROR", "k_mod needs one argument")
        if name == "implies":
            return f"p_implies({a[0]}, {a[1]})" if len(a) == 2 else self.err("EXPR_TYPE_ERROR", "implies needs two")
        return f"p_math({self.string(name)}, [{', '.join(a)}])"


def compile_ast(ast: Any) -> _Program:
    c = _Compiler()
    lim = S.static_limits(ast)
    src = c.const(lim) if lim is not None else c.gen(ast, "-1", {})
    return _Program(src, c.consts, c.strings)


class _Run:
    """State of one evaluation: the value arena, bindings, trace and CPU budget."""

    def __init__(self, prog: _Program, bindings: Mapping[str, Any]):
        self.vals: list[Any] = list(prog.consts)
        self.strings = prog.strings
        self.b = bindings
        self.trace: list[str] = []
        self.budget = S.Budget()
        self.limit: str | None = None
        self.ctx_handles: list[int] | None = None

    def put(self, v: Any) -> int:
        self.vals.append(v)
        return len(self.vals) - 1

    def ctx_of(self, h: int) -> S.Ctx | None:
        if h < 0:
            return None
        v = self.vals[h]
        return v if isinstance(v, S.Ctx) else None


class EvaluatorB:
    """Implements ``peep.analysis.ports.Evaluator`` with CEL as the dispatch engine."""

    name = f"B (CEL: {ENGINE})"

    def __init__(self) -> None:
        self._cache: dict[str, _Program] = {}
        self._run: _Run | None = None
        self._ctx = cel.Context()
        for fname, fn in self._functions().items():
            self._ctx.add_function(fname, self._wrap(fn))

    # ------------------------------------------------------------------ I-6
    def typecheck(self, ctx: CallContext | None, ast: dict[str, Any], signature: Mapping[str, str]) -> TypedAst:
        return _typecheck(ast, signature)

    def evaluate(self, ctx: CallContext | None, ast: TypedAst | dict[str, Any], bindings: Mapping[str, Any],
                 context_key: str = "DESIGN_WIDE") -> Evaluation:
        node = ast.ast if isinstance(ast, TypedAst) else ast
        try:
            prog = self.program(node)
        except Exception as e:  # noqa: BLE001 - totality
            return S.to_evaluation(S.Err("EXPR_TYPE_ERROR", f"compile fault: {e!r}"), [])
        run = self._run = _Run(prog, bindings)
        try:
            h = prog.cel.execute(self._ctx)
            v = run.vals[h] if isinstance(h, int) and 0 <= h < len(run.vals) else \
                S.Err("EXPR_TYPE_ERROR", f"engine returned {h!r}")
        except Exception as e:  # noqa: BLE001 - totality: CEL errors and limit aborts become ERROR
            v = S.Err("EXPR_RESOURCE_LIMIT", run.limit) if run.limit else \
                S.Err("EXPR_TYPE_ERROR", f"engine fault: {type(e).__name__}")
        finally:
            self._run = None
        return S.to_evaluation(v, run.trace)

    def program(self, node: Any) -> _Program:
        key = json.dumps(node, sort_keys=True, separators=(",", ":"), default=repr)
        prog = self._cache.get(key)
        if prog is None:
            prog = self._cache[key] = compile_ast(node)
        return prog

    # ------------------------------------------------------------------ extension functions
    def _wrap(self, fn):
        """Bind an extension to the current evaluation: tick the budget, store the result, never leak a fault."""
        returns_list = isinstance(fn, _ListFn)
        impl = fn.fn if returns_list else fn

        def f(*args):
            run = self._run
            try:
                run.budget.tick()
                out = impl(run, *args)
                return out if returns_list else run.put(out)
            except S.ResourceLimit as e:
                run.limit = str(e)
                raise
            except Exception as e:  # noqa: BLE001 - an extension fault is ERROR, never an engine crash
                return [] if returns_list else run.put(S.Err("EXPR_TYPE_ERROR", f"extension fault: {e!r}"))
        return f

    @staticmethod
    def _functions() -> dict[str, Any]:
        def val(r, h):
            return r.vals[h]

        def vals(r, hs):
            return [r.vals[h] for h in hs]

        def p_get(r, k, c):
            return S.lookup(r.b, r.strings[k], r.ctx_of(c), r.trace)

        def p_getv(r, p, var, c):
            target = val(r, var)
            if not isinstance(target, str):
                return S.Err("EXPR_TYPE_ERROR", "bind variable is not an object")
            return S.lookup(r.b, f"{r.strings[p]}@{target}", r.ctx_of(c), r.trace)

        def p_members(r, s):
            return [r.put(p) for p in S.members(val(r, s))]

        def p_ctxs(r):
            if r.ctx_handles is None:
                r.ctx_handles = [r.put(S.Ctx(k)) for k in S.context_keys(r.b)]
            return r.ctx_handles

        def p_agg(r, k, s, over, hs):
            if s >= 0:
                sv = val(r, s)
                if S.is_bad(sv):
                    return sv
                if not isinstance(sv, S.ObjSet):
                    return S.Err("EXPR_TYPE_ERROR", "aggregation needs a set")
            keys = tuple(v.key if isinstance(v, S.Ctx) else v for v in vals(r, over))
            return S.aggregate(r.strings[k], keys, vals(r, hs), r.trace)

        def p_assigned(r, var):
            path = val(r, var) if var >= 0 else r.b.get("__scope__", "")
            return S.assigned_type(r.b, path, r.trace)

        table = {
            "p_and": lambda r, hs: S.k3_and(vals(r, hs)),
            "p_or": lambda r, hs: S.k3_or(vals(r, hs)),
            "p_not": lambda r, a: S.k3_not(val(r, a)),
            "p_implies": lambda r, a, b: S.k3_implies(val(r, a), val(r, b)),
            "p_cmp": lambda r, k, a, b: S.compare(r.strings[k], val(r, a), val(r, b)),
            "p_arith": lambda r, k, hs: S.arith(r.strings[k], vals(r, hs)),
            "p_in": lambda r, a, b: S.member_in(val(r, a), val(r, b)),
            "p_subset": lambda r, a, b: S.subset_of(val(r, a), val(r, b)),
            "p_iv": lambda r, a, b: S.interval(val(r, a), val(r, b)),
            "p_get": p_get, "p_getv": p_getv,
            "p_sel": lambda r, k, f: S.select(r.strings[k], r.strings[f], r.b, r.trace),
            "p_barrier": lambda r, f: S.barrier(r.strings[f], r.b, r.trace),
            "p_assigned": p_assigned,
            "p_nonempty": lambda r, s: S.nonempty(val(r, s)),
            "p_fold": lambda r, k, s, hs: S.fold(r.strings[k], val(r, s), vals(r, hs)),
            "p_agg": p_agg,
            "p_count": lambda r, s: S.count(val(r, s)),
            "p_kmod": lambda r, a: S.k_mod(val(r, a)),
            "p_math": lambda r, k, hs: S.math_fn(r.strings[k], vals(r, hs)),
        }
        return {**table, "p_members": _ListFn(p_members), "p_ctxs": _ListFn(p_ctxs)}


class _ListFn:
    """Marker: the function returns a list of handles (CEL list), not one value."""

    def __init__(self, fn):
        self.fn = fn


def native_k3_gap() -> dict[str, Any]:
    """B-native side run (owner answer Q2): CEL's own &&, ||, ! on the K3 table, where representable.

    T -> true, F -> false, E -> (1/0 == 1) (a CEL evaluation error). U has no native CEL literal, so U rows are
    reported as not representable. Returns the rows where native CEL disagrees with the fixture.
    """
    import pathlib
    k3 = json.loads((pathlib.Path(__file__).resolve().parents[3] / "contracts" / "fixtures" /
                     "k3_truth_table.json").read_text(encoding="utf-8"))
    lit = {"T": "true", "F": "false", "E": "(1/0 == 1)"}
    ctx = cel.Context()

    def run(src: str) -> str:
        try:
            r = cel.compile(src).execute(ctx)
        except Exception:  # noqa: BLE001 - a CEL error is native ERROR
            return "E"
        return "T" if r is True else "F" if r is False else f"?{r!r}"
    rows, mism, unrep = [], [], 0
    for row in k3["binary"]:
        a, b = row["a"], row["b"]
        if "U" in (a, b):
            unrep += 3
            continue
        for op, src in (("and", f"{lit[a]} && {lit[b]}"), ("or", f"{lit[a]} || {lit[b]}"),
                        ("implies", f"!{lit[a]} || {lit[b]}")):
            got = run(src)
            rows.append((op, a, b, row[op], got))
            if got != row[op]:
                mism.append({"op": op, "a": a, "b": b, "fixture": row[op], "native_cel": got})
    for a, expect in k3["not"].items():
        if a == "U":
            unrep += 1
            continue
        got = run(f"!{lit[a]}")
        rows.append(("not", a, "", expect, got))
        if got != expect:
            mism.append({"op": "not", "a": a, "fixture": expect, "native_cel": got})
    return {"engine": ENGINE, "rows_checked": len(rows), "mismatches": mism, "rows_not_representable": unrep}
