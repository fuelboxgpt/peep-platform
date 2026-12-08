"""Interlock and transition checks of switching cells through the production evaluator (I-6) — task S2-REL.

Sources: S1 Rev 0.2 §3.1 C-02 (S1 loads switching states and rejects invalid interlocks; interlock and transition
evaluation arrive with the S2 evaluator, no temporary second evaluator, AP-08), test T2-23 ("Evaluate the half-bridge
interlock and transitions via I-6: SHOOT_THROUGH violates the interlock; P→Z→N and N→Z→P legal; direct P↔N fails");
AIB Rev 1.1 §17.5 and WP4A §12.2 (switching states, transitions through a TRANSITIONAL state, D-08); the cell's content
in its published topology package (``switching_states``, ``transitions``, ``interlocks`` as neutral AST, OD-01a).

Rules (S2REL-N-11):

* **State.** Every interlock is evaluated with the state's gate vector bound as ``state.gate@self/<slot>`` (enum value
  ON or OFF). A state satisfies the interlocks when every interlock is true; false is a violation; UNKNOWN or an error
  is never read as satisfied. A PROHIBITED state must violate an interlock and a VALID or TRANSITIONAL state must
  satisfy all of them; otherwise the cell definition is inconsistent and that is reported.
* **Sequence of states** (for example P→Z→N). Each step needs a declared transition (from, to). Its gate sequence is
  applied one operation at a time from the source state's gates (``on:<slot>``, ``off:<slot>``; ``wait:<time>``
  changes no gate), every intermediate gate vector must satisfy the interlocks, and the result must be the target
  state's gate vector. A PROHIBITED state anywhere in the sequence makes it illegal.
"""

from __future__ import annotations

import re
from itertools import pairwise
from typing import Any
from uuid import UUID

import psycopg

from peep.analysis.evaluator import PeepEvaluator
from peep.analysis.ports import Truth
from peep.db.session import as_module, unit_of_work
from peep.design_model import revision_port as wp4a_port
from peep.revision.state_port import revision_state
from peep.shared.context import CallContext
from peep.shared.errors import PortError

EV = PeepEvaluator()
SIGNATURE = {"state.gate": "ENUM"}
_OP = re.compile(r"^(on|off|wait):(.+)$")


def _interlocks(cell: dict[str, Any], gates: dict[str, str]) -> tuple[bool, list[dict[str, Any]]]:
    """(all interlocks true, one result per interlock) for one gate vector."""
    bindings = {f"state.gate@self/{slot}": value for slot, value in gates.items()}
    out = []
    for i, il in enumerate(cell.get("interlocks", [])):
        r = EV.evaluate(None, EV.typecheck(None, il, SIGNATURE), bindings)
        result = ("TRUE" if r.truth == Truth.T else "FALSE" if r.truth == Truth.F
                  else f"ERROR {r.error_code}" if r.error_code else "UNKNOWN")
        out.append({"interlock": i, "result": result, "trace": list(r.trace)})
    return all(x["result"] == "TRUE" for x in out), out


def check_states(cell: dict[str, Any]) -> list[dict[str, Any]]:
    states = []
    for st in cell.get("switching_states", []):
        ok, results = _interlocks(cell, st["gates"])
        expected = st["class"] != "PROHIBITED"
        states.append({"state": st["key"], "class": st["class"], "hazard": st.get("hazard"), "gates": st["gates"],
                       "interlocks_satisfied": ok, "interlocks": results,
                       "consistent": ok == expected,
                       "finding": None if ok == expected else (
                           f"{st['class']} state {st['key']} " + ("violates" if expected else "satisfies") +
                           " the interlocks")})
    return states


def check_sequence(cell: dict[str, Any], sequence: list[str]) -> dict[str, Any]:
    """Whether a sequence of states is legal for the cell, with one entry per step."""
    states = {s["key"]: s for s in cell.get("switching_states", [])}
    transitions = {(t["from"], t["to"]): t["sequence"] for t in cell.get("transitions", [])}
    steps: list[dict[str, Any]] = []
    legal = len(sequence) >= 2
    reasons: list[str] = [] if legal else ["a sequence needs at least two states"]
    for key in sequence:
        if key not in states:
            return {"sequence": sequence, "legal": False, "steps": steps, "reasons": [f"unknown state {key!r}"]}
        if states[key]["class"] == "PROHIBITED":
            legal = False
            reasons.append(f"state {key} is PROHIBITED ({states[key].get('hazard') or 'no hazard named'})")
    for a, b in pairwise(sequence):
        step: dict[str, Any] = {"from": a, "to": b, "legal": True, "reasons": [], "gate_vectors": []}
        ops = transitions.get((a, b))
        if ops is None:
            step["legal"] = False
            changed = sorted(g for g in states[a]["gates"] if states[a]["gates"][g] != states[b]["gates"].get(g))
            step["reasons"].append(f"no declared transition {a} → {b} (it would switch {', '.join(changed) or 'no gate'} "
                                   "at once; go through a TRANSITIONAL state, WP4A §12.2)")
        else:
            gates = dict(states[a]["gates"])
            for op in ops:
                m = _OP.match(op)
                if not m:
                    step["legal"] = False
                    step["reasons"].append(f"operation {op!r} is not on:, off: or wait:")
                    continue
                kind, slot = m.groups()
                if kind == "wait":
                    continue
                if slot not in gates:
                    step["legal"] = False
                    step["reasons"].append(f"operation {op!r} names no gate of the cell")
                    continue
                gates[slot] = "ON" if kind == "on" else "OFF"
                ok, results = _interlocks(cell, gates)
                step["gate_vectors"].append({"after": op, "gates": dict(gates), "interlocks_satisfied": ok})
                if not ok:
                    step["legal"] = False
                    step["reasons"].append(f"after {op} the gates {gates} do not satisfy the interlocks: "
                                           + ", ".join(r["result"] for r in results))
            if gates != states[b]["gates"]:
                step["legal"] = False
                step["reasons"].append(f"the sequence ends at {gates}, not at state {b}'s gates {states[b]['gates']}")
        legal = legal and step["legal"]
        steps.append(step)
    return {"sequence": sequence, "legal": legal, "steps": steps, "reasons": reasons}


def check_cell(cell: dict[str, Any], sequences: list[list[str]] | None = None) -> dict[str, Any]:
    """States, every declared transition and the requested sequences of one switching cell type."""
    return {"states": check_states(cell),
            "transitions": [check_sequence(cell, [t["from"], t["to"]]) for t in cell.get("transitions", [])],
            "sequences": [check_sequence(cell, s) for s in (sequences or [])]}


class SwitchingServiceImpl:
    """Switching checks of a revision's instantiated switching cells. Role ``peep_wp5``; cells through WP4A's port."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def check_revision(self, ctx: CallContext, revision: UUID, sequences: list[list[str]] | None = None
                       ) -> list[dict[str, Any]]:
        """One entry per switching cell type used in the revision (with its object paths). Timeout: 10 s."""
        ctx.with_budget(10).check("switching_checks")
        with unit_of_work(self.conn, "peep_wp5", self.tenant) as c:
            with as_module(c, "peep_wp2"):
                if revision_state(c, revision) is None:
                    raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            with as_module(c, "peep_wp4a"):
                cells = wp4a_port.switching_cells(c, revision)
        out = []
        for cell in cells:
            ctx.check("switching_checks")
            out.append({"type": cell["type"], "package": cell["package"], "objects": cell["objects"],
                        **check_cell(cell["content"], sequences)})
        return out

