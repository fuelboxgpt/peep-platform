"""WP5 method knowledge: semantic checks and projection of METHOD packages (Part D D.3; S2-METH, DR-055).

Called by the package loader (``peep.knowledge.loader``) for ``package_type`` METHOD, inside its transaction:
``semantic_errors`` before publication (problems are reported together as PACKAGE_SCHEMA_INVALID), ``project`` after
the ``wp2.package_version`` row exists, with the module role ``peep_wp5`` (or ``peep_release`` for SYSTEM).

Checks at load (D.3.2, D.4): every input and output names a definition of a required PARAMETER package, binds to the
kind the definition binds to, and works in a unit of the definition's dimension; enum values are the definition's;
outputs are DERIVED; listed errors are catalogued; the implementation entry resolves and its source hash matches;
every test vector passes through the kernel (D.10: the vectors are the method's own acceptance).

S3-LOSS (DR-068): an input may read a component curve (``source: component_curve``, D.3.1; ``curve_input``): it
names no definition, binds ``self`` or ``child:<slot path>`` (a design object), names its curve key, its typed axes and
value in their canonical units, and the typed test conditions it reads. Its test vectors give the curve by the name of
an entry of the method's ``vector_curves`` (checked as the library checks a curve); any other text is a status.
"""

from __future__ import annotations

import json
import math
import re
import uuid
from pathlib import Path
from typing import Any

from peep.analysis.evaluator import values as V
from peep.components.curves import MAX_AXES
from peep.components.vocabulary import DESIGNATORS, QUANTITIES
from peep.parameters.units import UnitError
from peep.shared.canonical import sha256_hex
from peep.shared.errors import PortError

from .base import STATUS_OK, KernelError, resolve_entry, verify_kernel
from .curve_input import is_curve_input, vector_curve

ROOT = Path(__file__).resolve().parents[4]
_BIND_KIND = {"self": "DESIGN_OBJECT", "parent": "DESIGN_OBJECT", "port": "PORT_INSTANCE", "net": "NET_INSTANCE",
              "child": "DESIGN_OBJECT"}           # child:<slot path> (D.3.2; S3-COMP, DR-066)


def _catalogue() -> set[str]:
    doc = json.loads((ROOT / "contracts" / "errors" / "error_codes.json").read_text(encoding="utf-8"))
    return {c["code"] for c in doc["codes"]}


def _dimension(unit: str | None):
    return V.unit_info(unit if unit else "dimensionless")[2]


def method_hash(manifest: dict[str, Any]) -> str:
    """SHA-256 of the manifest's canonical JSON (lockfile section C ``method_hash``)."""
    return sha256_hex(manifest)


def semantic_errors(pkg: dict[str, Any], required: dict[str, dict]) -> list[tuple[str, str]]:
    errs: list[tuple[str, str]] = []

    def err(path: str, msg: str) -> None:
        errs.append((path, msg))

    defs: dict[str, dict] = {}
    for i, r in enumerate(pkg.get("requires", [])):
        content = required.get(f"{r['package_id']}@{r['version']}")
        if content is None:
            err(f"$.requires[{i}]", f"required package {r['package_id']}@{r['version']} is not published")
        elif content.get("package_type") != "PARAMETER":
            err(f"$.requires[{i}]", f"{r['package_id']} is not a PARAMETER package")
        else:
            defs.update({d["key"]: d for d in content.get("definitions", [])})
    codes = _catalogue()
    seen: set[tuple[str, str]] = set()
    for mi, m in enumerate(pkg.get("methods", [])):
        mp = f"$.methods[{mi}]"
        ident = (m["method"], m["version"])
        if ident in seen:
            err(mp, f"duplicate method {m['method']}@{m['version']}")
        seen.add(ident)
        names: set[str] = set()
        for side in ("inputs", "outputs"):
            for ii, io in enumerate(m.get(side, [])):
                _check_io(io, side, f"{mp}.{side}[{ii}]", defs, m, names, err)
        _check_solver_group(m, mp, err)
        for code in m.get("errors", []):
            if code not in codes:
                err(f"{mp}.errors", f"{code} is not in the error catalogue")
        problem = verify_kernel(m["implementation"])
        if problem:
            err(f"{mp}.implementation", problem)
            continue
        try:
            kernel = resolve_entry(m["implementation"]["entry"])
        except (KernelError, ImportError, AttributeError, ValueError) as e:
            err(f"{mp}.implementation.entry", f"does not resolve: {e}")
            continue
        for vi, vec in enumerate(m.get("test_vectors", [])):
            problem = run_vector(kernel, m, vec)
            if problem:
                err(f"{mp}.test_vectors[{vi}]", f"{vec['id']}: {problem}")
    return errs


def _check_solver_group(m, mp, err) -> None:
    """D.3.2 solver requirements of a group owner (S3-THERM, DR-069): the group is one the method declares, the
    unknowns are its own outputs, the initial guess reads one of its inputs."""
    sg = m.get("solver_group")
    own = {io.get("coupling") for side in ("inputs", "outputs") for io in m.get(side, [])} - {None}
    if len(own) > 1:
        err(f"{mp}", f"declares several solver groups {sorted(own)}; a method takes part in one")
    if sg is None:
        return
    if sg["group"] not in own:
        err(f"{mp}.solver_group.group", f"{sg['group']} is not declared by any coupling of the method's inputs or outputs")
    outs = {o["name"] for o in m.get("outputs", [])}
    for u in sg["unknowns"]:
        if u not in outs:
            err(f"{mp}.solver_group.unknowns", f"{u} is not an output of the method")
    if sg["initial_guess"]["input"] not in {i["name"] for i in m.get("inputs", [])}:
        err(f"{mp}.solver_group.initial_guess", f"{sg['initial_guess']['input']} is not an input of the method")


def _check_curve_io(io, side, path, err) -> None:
    """A component-curve input (D.3.1 ``source: component_curve``; S3-LOSS, DR-068)."""
    if side != "inputs":
        err(path, "a component curve can only be an input")
    if io.get("definition") is not None:
        err(path, "a component-curve input names no parameter definition (it reads the assigned component's curve)")
    if io.get("form") != "CURVE":
        err(path, "a component-curve input has the form CURVE")
    bind = io.get("bind", "self")
    if _BIND_KIND.get(bind.split(":", 1)[0]) != "DESIGN_OBJECT" or bind == "parent":
        err(path, f"bind {bind} does not reach a component position (self or child:<slot path>)")
    if not re.match(r"^[a-z][a-z0-9_]{0,63}$", io.get("curve") or ""):
        err(path, "curve: the key of the component curve to read")
    for field, size in (("axes", (1, MAX_AXES)), ("value", (1, 1))):
        named = io.get(field)
        if not isinstance(named, dict) or not size[0] <= len(named) <= size[1]:
            err(path, f"{field}: {size[0]} to {size[1]} typed quantities with their units")
            continue
        for q, unit in named.items():
            if QUANTITIES.get(q) is None:
                err(path, f"{field}: {q!r} is not a typed quantity ({', '.join(sorted(QUANTITIES))})")
            elif unit != QUANTITIES[q]:
                err(path, f"{field}: {q} is given to kernels in its canonical unit {QUANTITIES[q]!r}, not {unit!r}")
    for q in io.get("conditions", []):
        if QUANTITIES.get(q) is None:
            err(path, f"conditions: {q!r} is not a typed quantity")
    if io.get("designator", "TYP") not in DESIGNATORS:
        err(path, f"designator {io.get('designator')!r} is not one of {', '.join(DESIGNATORS)}")


def _check_io(io, side, path, defs, m, names, err) -> None:
    if io["name"] in names:
        err(path, f"duplicate input/output name {io['name']}")
    names.add(io["name"])
    if is_curve_input(io):
        _check_curve_io(io, side, path, err)
        return
    if io.get("form") == "CURVE":
        err(path, "the form CURVE needs source component_curve")
        return
    key = io.get("definition")
    if key is None:
        err(path, "names no parameter definition (global keys are not allowed, C-4)")
        return
    d = defs.get(key)
    if d is None:
        err(path, f"definition {key} is not in a required PARAMETER package")
        return
    bind = io.get("bind", "self")
    want = _BIND_KIND[bind.split(":", 1)[0]]
    if d["bindable_kind"] != want:
        err(path, f"bind {bind} reaches a {want}, but {key} binds to {d['bindable_kind']}")
    if want == "DESIGN_OBJECT" and bind == "self" and m["applies_to"]["object_type"] not in d["applies_to"]:
        err(path, f"{key} does not apply to {m['applies_to']['object_type']}")
    if io["form"] == "ENUM":
        if "ENUM" not in d["value_forms"]:
            err(path, f"{key} has no ENUM value form")
        elif not set(io.get("enum_values", [])) <= set(d.get("enum_values", [])):
            err(path, f"enum values {sorted(set(io.get('enum_values', [])) - set(d.get('enum_values', [])))} "
                      f"are not values of {key}")
    else:
        try:
            if _dimension(io.get("unit")) != _dimension(d.get("unit")):
                err(path, f"unit {io.get('unit')!r} has another dimension than {key} ({d.get('unit')!r})")
        except UnitError as e:
            err(path, f"unit not accepted: {e}")
    if side == "outputs" and d["behaviour"] != "DERIVED":
        err(path, f"output {key} must be a DERIVED definition, not {d['behaviour']}")


def vector_inputs(m: dict, vec: dict) -> dict[str, list[Any]]:
    """The kernel inputs of one test vector as one context. A component-curve input names an entry of the method's
    ``vector_curves``, given to the kernel as the run gives a curve (``curve_input.CurveInput``); any other value
    (a status name, None) is passed as it is."""
    curves = m.get("vector_curves") or {}
    out: dict[str, list[Any]] = {}
    for io in m["inputs"]:
        x = vec["inputs"].get(io["name"])
        if is_curve_input(io) and isinstance(x, str) and x in curves:
            x = vector_curve(curves[x])
        out[io["name"]] = [x]
    return out


def run_vector(kernel, m: dict, vec: dict) -> str | None:
    """Run one test vector as a single context; None when it matches."""
    try:
        inputs = vector_inputs(m, vec)
    except PortError as e:
        return f"vector curve refused: {e.message}"
    try:
        res = kernel(inputs)
    except Exception as e:  # noqa: BLE001 - a kernel fault is a load problem, reported, not raised
        return f"kernel raised {type(e).__name__}: {e}"
    status = res.status[0]
    exp = vec["expect"]
    if "status" in exp and status != exp["status"]:
        return f"status {status} != {exp['status']}"
    for name, want in exp.get("outputs", {}).items():
        if status != STATUS_OK:
            return f"status {status}, expected outputs"
        got = res.outputs.get(name, (None,))[0]
        tol = vec.get("tolerance_abs", m["numerical_policy"]["tolerance"]["abs"])
        if got is None or not math.isclose(got, want, rel_tol=0.0, abs_tol=tol):
            return f"{name} = {got} != {want} ± {tol}"
    return None


def project(conn, pkg: dict[str, Any], package_version_id: uuid.UUID) -> list[uuid.UUID]:
    """Insert one ``wp5.method_version`` row per method (scope and tenant follow the package, trigger tr05).

    A method version (key@version) is defined by exactly one package: a key@version already visible from another package,
    or with other content, is refused as PACKAGE_SCHEMA_INVALID, so a tenant can neither redefine nor hide a SYSTEM
    method; the same package in the other scope (N-30 copies) is allowed (review PR-S2METH-002; S2M-N-13).
    """
    ids = []
    for m in pkg["methods"]:
        # the same package published again in the other scope (SYSTEM and TENANT copies, N-30) is not a clash
        clash = conn.execute("SELECT p.package_id, p.version FROM wp5.method_version v JOIN wp2.package_version p "
                             "ON p.id = v.package_version_id WHERE v.method_key = %s AND v.semver = %s "
                             "AND ((p.package_id, p.version) <> (%s, %s) OR v.method_hash <> %s)",
                             (m["method"], m["version"], pkg["package"], pkg["version"], method_hash(m))).fetchone()
        if clash:
            raise PortError("PACKAGE_SCHEMA_INVALID", f"method {m['method']}@{m['version']} is already defined by "
                            f"{clash[0]}@{clash[1]}; a changed or moved method needs a new method version",
                            details={"problems": [("$.methods", f"{m['method']}@{m['version']} already defined")]})
        mid = uuid.uuid4()
        conn.execute(
            "INSERT INTO wp5.method_version (id, package_version_id, method_key, semver, status, kind, fidelity, "
            "object_type, manifest, method_hash) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (mid, package_version_id, m["method"], m["version"], m["status"], m["kind"], m["fidelity"],
             m["applies_to"]["object_type"], json.dumps(m), method_hash(m)))
        ids.append(mid)
    return ids
