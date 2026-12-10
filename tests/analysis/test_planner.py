"""S3-PLAN: the pure planner (D.11.2 from the graph on) — edges by produced binding, Tarjan, order, ties, cycles.

FIXTURE manifests: only the fields the planner reads.
"""

import itertools
import random

import pytest

from peep.analysis import planner

STAGE = "sys/inverter[1]"


def man(inputs, outputs):
    def io(x):
        d, _, bind = x.partition("@")
        return {"name": d.replace(".", "_"), "definition": d, "bind": bind or "self"}
    return {"inputs": [io(x) for x in inputs], "outputs": [io(x) for x in outputs],
            "implementation": {"source_sha256": "0" * 64}}


def node(key, inputs, outputs, stage=STAGE):
    return (f"{stage}::{key}", stage, f"fixture.{key.lower()}@1.0.0", man(inputs, outputs))


def order(rows):
    return [n.binding_key.split("::")[1] for n in planner.plan(planner.nodes_of(rows)).order]


CHAIN = [node("A_ESR", ["x.ripple@port:DC_IN", "x.esr@port:DC_IN"], ["x.p_esr@port:DC_IN"]),
         node("B_RIPPLE", ["x.i@port:AC_OUT", "x.m", "x.pf@port:AC_OUT"], ["x.ripple@port:DC_IN"]),
         node("C_MOD", ["x.v_ll@port:AC_OUT", "x.v_dc@port:DC_IN"], ["x.m"]),
         node("D_CURRENT", ["x.p@port:AC_OUT", "x.v_ll@port:AC_OUT", "x.pf@port:AC_OUT"], ["x.i@port:AC_OUT"])]


def test_dependency_order_whatever_the_key_order_and_the_input_order():
    """Keys sort A < B < C < D, the dependencies run D, C → B → A."""
    for rows in itertools.permutations(CHAIN):
        assert order(rows) == ["C_MOD", "D_CURRENT", "B_RIPPLE", "A_ESR"]
    p = planner.plan(planner.nodes_of(CHAIN))
    assert p.cycles == () and p.conflicts == () and {s.kind for s in p.steps} == {"METHOD"}
    assert [(a.split("::")[1], b.split("::")[1], k) for a, b, k in p.edges] == [
        ("B_RIPPLE", "A_ESR", f"x.ripple@{STAGE}:DC_IN"), ("C_MOD", "B_RIPPLE", f"x.m@{STAGE}"),
        ("D_CURRENT", "B_RIPPLE", f"x.i@{STAGE}:AC_OUT")]
    doc = planner.order_document(p)
    assert [(d["binding_key"].split("::")[1], [x.split("::")[1] for x in d["depends_on"]]) for d in doc] == [
        ("C_MOD", []), ("D_CURRENT", []), ("B_RIPPLE", ["C_MOD", "D_CURRENT"]), ("A_ESR", ["B_RIPPLE"])]


def test_independent_methods_run_in_binding_key_order():
    rows = [node(k, [f"in.{k.lower()}"], [f"out.{k.lower()}"]) for k in ("ZETA", "ALPHA", "MID")]
    assert order(rows) == ["ALPHA", "MID", "ZETA"]


def test_an_edge_needs_the_same_bindable_not_only_the_same_definition():
    """The same definition on another stage or another port is not produced by this method: no edge."""
    rows = [node("B_USE", ["x.v@port:DC_IN"], ["x.out"]), node("C_MAKE", [], ["x.v@port:AC_OUT"]),
            node("A_MAKE", [], ["x.v@port:DC_IN"], stage="sys/other[1]")]
    p = planner.plan(planner.nodes_of(rows))
    assert p.edges == () and [n.binding_key for n in p.order] == sorted(r[0] for r in rows)


def test_an_undeclared_cycle_is_reported_with_its_members_sorted():
    rows = [node("LOOP_B", ["x.a"], ["x.b"]), node("LOOP_A", ["x.b"], ["x.a"]), node("FREE", [], ["x.c"]),
            node("AFTER", ["x.a"], ["x.d"])]
    p = planner.plan(planner.nodes_of(rows))
    assert p.cycles == ((f"{STAGE}::LOOP_A", f"{STAGE}::LOOP_B"),)
    assert [(s.kind, len(s.members)) for s in p.steps] == [("METHOD", 1), ("CYCLE", 2), ("METHOD", 1)]


def test_a_method_that_reads_its_own_output_is_a_cycle():
    p = planner.plan(planner.nodes_of([node("SELF", ["x.a"], ["x.a"])]))
    assert p.cycles == ((f"{STAGE}::SELF",),)


def test_three_member_cycle_and_two_cycles_are_all_named():
    rows = [node("P", ["x.r"], ["x.p"]), node("Q", ["x.p"], ["x.q"]), node("R", ["x.q"], ["x.r"]),
            node("U", ["x.w"], ["x.u"]), node("W", ["x.u"], ["x.w"])]
    assert planner.plan(planner.nodes_of(rows)).cycles == (
        tuple(f"{STAGE}::{k}" for k in "PQR"), tuple(f"{STAGE}::{k}" for k in "UW"))


def test_two_producers_of_one_binding_are_a_conflict():
    p = planner.plan(planner.nodes_of([node("ONE", [], ["x.a"]), node("TWO", [], ["x.a"])]))
    assert p.conflicts == ((f"x.a@{STAGE}", (f"{STAGE}::ONE", f"{STAGE}::TWO")),)


def test_no_declared_solver_group_yet():
    """The seam for S3-THERM: every cycle is undeclared until ``declared_group`` knows solver groups."""
    assert planner.declared_group(planner.nodes_of(CHAIN)) is None and planner.PLAN_VERSION == 2


def test_random_acyclic_graphs_are_ordered_topologically_and_deterministically():
    rng = random.Random(20261209)                       # FIXTURE seed
    for _ in range(50):
        n = rng.randint(1, 12)
        names = [f"N{i:02d}" for i in range(n)]
        rng.shuffle(names)                              # the dependency direction is independent of the key order
        rows = [node(k, [f"x.{d.lower()}" for d in names[:i] if rng.random() < 0.35], [f"x.{k.lower()}"])
                for i, k in enumerate(names)]
        got = order(rows)
        assert sorted(got) == sorted(names)
        for i, k in enumerate(names):
            for d in rows[i][3]["inputs"]:
                assert got.index(d["definition"][2:].upper()) < got.index(k)
        shuffled = rows[:]
        rng.shuffle(shuffled)
        assert order(shuffled) == got


@pytest.mark.parametrize("bind, path", [("self", STAGE), ("port:DC_IN", f"{STAGE}:DC_IN")])
def test_binding_key_of_a_manifest_io(bind, path):
    assert planner.binding(STAGE, {"definition": "x.v", "bind": bind}) == f"x.v@{path}"


def test_the_order_document_carries_each_kernel_hash_so_the_plan_hash_covers_the_kernels():
    """PR-S3PLAN-003 (c): the format-2 plan document replaces the S2 ``methods`` list by the order document; the run
    docstring states that the plan hash covers the kernel hashes. Every row carries its method's kernel hash, and a
    changed kernel hash alone (same methods, same order, same edges) changes the document and so the plan hash."""
    from peep.shared.canonical import sha256_hex
    rows = [(b, sp, m, dict(mn, implementation={"source_sha256": f"{i:064x}"})) for i, (b, sp, m, mn) in enumerate(CHAIN)]
    doc = planner.order_document(planner.plan(planner.nodes_of(rows)))
    by_key = {b: mn["implementation"]["source_sha256"] for b, _, _, mn in rows}
    assert [d["kernel_sha256"] for d in doc] == [by_key[d["binding_key"]] for d in doc]
    changed = [r if r[0] != CHAIN[1][0] else (*r[:3], dict(r[3], implementation={"source_sha256": "f" * 64}))
               for r in rows]
    doc2 = planner.order_document(planner.plan(planner.nodes_of(changed)))
    assert [(d["binding_key"], d["depends_on"]) for d in doc2] == [(d["binding_key"], d["depends_on"]) for d in doc]
    assert sha256_hex(doc2) != sha256_hex(doc)
