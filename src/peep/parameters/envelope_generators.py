"""Envelope generators (MM-05.06; task S3-ENV, DR-071 PROPOSED) — pure functions, no database.

Rev 3.0 E.6: "An envelope holds variable ranges, generators and named points. The generators are: CORNERS: the 2^n
combinations of range bounds, filtered by declared exclusions …; SWEEP: a grid over selected variables; NAMED: explicit
points; PROFILE: a weighted mission profile …" and "Each generated context records its generator and parent envelope
version. Re-generation with the same envelope version and generator settings gives identical context keys".

**Specification** (``normalise``)::

    {"ranges": {"<operating variable>": {"lo": <number|null>, "hi": <number|null>, "unit": "<unit>",
                                         "binds": {"definition": "<key>", "path": "<element path>"}}},   # binds optional
     "generators": [{"key": "C", "kind": "CORNERS", "variables": [...], "exclude": [{"<var>": "lo"|"hi"}]},
                    {"key": "G", "kind": "SWEEP", "variables": {"<var>": {"steps": n} | {"values": [...]}},
                     "exclude": [{"<var>": <number>}]},
                    {"key": "N", "kind": "NAMED", "points": {"<NAME>": {"<var>": <number|null>}}}],
     "max_points": <1…1000>}                                                                           # optional

``null`` is an UNKNOWN bound or value: never defaulted (B.5 "An UNKNOWN variable makes every dependent evaluation at
that point UNKNOWN"; CLAUDE.md). A corner at an UNKNOWN bound has that variable UNKNOWN; a grid needs both bounds
(``ENVELOPE_RANGE_UNKNOWN``).

**Keys** (PROPOSED, DR-071 item 2). CORNERS and SWEEP: ``<ENVELOPE>/<GENERATOR>-<12 hex>``, the hex being the first 48
bits of the SHA-256 of the generator key and the point's coordinates in SI (12 significant digits; an UNKNOWN corner as
``UNKNOWN@lo`` / ``UNKNOWN@hi``). So the same coordinates always give the same key, whatever the order of ranges,
generators or values and whatever unit a range is entered in; adding a range or a generator renames nothing; a point
whose coordinates change is a different point. NAMED: ``<ENVELOPE>/<NAME>``.
"""

from __future__ import annotations

import itertools
import math
import re
from dataclasses import dataclass, field
from typing import Any

from peep.parameters.definitions import version_form_error
from peep.parameters.units import UnitError, parse_unit, to_si
from peep.shared.canonical import non_finite_path, sha256_hex
from peep.shared.errors import PortError

GENERATOR_VERSION = "1.0.0"
MAX_POINTS = 1000                      # per envelope, all generators together (DR-071 item 3)
MAX_ENUMERATION = 100_000              # points before exclusions; nothing larger is materialised
MAX_STEPS = 1000
KINDS = ("CORNERS", "SWEEP", "NAMED")
NOT_BUILT = {"PROFILE": "PROFILE (weighted mission profile, E.6) is not built in S3 (OI-130)"}
_GEN_KEY = re.compile(r"^[A-Z][A-Z0-9_]{0,15}$")
_NAME = re.compile(r"^[A-Z][A-Z0-9_-]*$")
_VAR = re.compile(r"^[a-z][a-z0-9_]*$")


def _bad(field_: str, msg: str) -> PortError:
    return PortError("REQ_SCHEMA_INVALID", f"{field_}: {msg}", details={"field": field_})


def _number(v: Any, where: str, *, nullable: bool = True) -> float | None:
    if v is None and nullable:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise _bad(where, "a number" + (" or null (UNKNOWN)" if nullable else "") + f" is required, not {v!r}")
    if not math.isfinite(float(v)):
        raise _bad(where, f"{v} is not a finite number")
    return float(v)


def _canon(x: float) -> str:
    """12 significant digits: grid arithmetic noise (0.8 + 2 × 0.1) does not create a new point."""
    s = f"{x:.12g}"
    return "0" if s in ("-0", "0") else s


def _round(x: float) -> float:
    return float(_canon(x))


@dataclass(frozen=True)
class Range:
    name: str
    lo: float | None
    hi: float | None
    unit: str
    binds: dict[str, str] | None = None


@dataclass(frozen=True)
class Coordinate:
    value: float | None                # None: UNKNOWN at this point
    at: str                            # "lo" | "hi" | "lo=hi" | "step i/n" | "value" | "named"


@dataclass(frozen=True)
class Point:
    key: str
    generator: str
    kind: str
    coordinates: dict[str, Coordinate] = field(default_factory=dict)


# ---------------------------------------------------------------------- specification
def normalise(raw: Any) -> dict[str, Any]:
    """The specification in its stored form (keys sorted, numbers as floats, generators by key), or REQ_SCHEMA_INVALID
    naming the field. Semantic checks that need the database (operating variables, bindings) are the service's."""
    if not isinstance(raw, dict):
        raise _bad("generation", "a JSON object {ranges, generators, max_points?} is required")
    bad = non_finite_path(raw, "generation")
    if bad:
        raise _bad(bad, "not a finite number (NaN and Infinity are refused)")
    extra = sorted(set(raw) - {"ranges", "generators", "max_points"})
    if extra:
        raise _bad(f"generation.{extra[0]}", "unknown field")
    ranges_raw = raw.get("ranges", {})
    if not isinstance(ranges_raw, dict):
        raise _bad("generation.ranges", "an object of variable ranges is required")
    ranges: dict[str, Any] = {}
    for name in sorted(ranges_raw):
        r, where = ranges_raw[name], f"generation.ranges.{name}"
        if not _VAR.match(name):
            raise _bad(where, "a range is named by an operating variable (lower case)")
        if not isinstance(r, dict) or set(r) - {"lo", "hi", "unit", "binds"} or "unit" not in r:
            raise _bad(where, "a range is {\"lo\", \"hi\", \"unit\", \"binds\"?}; lo and hi may be null (UNKNOWN)")
        if not isinstance(r["unit"], str):
            raise _bad(f"{where}.unit", "a unit string is required ('' for a dimensionless variable)")
        try:
            parse_unit(r["unit"])
        except UnitError as e:
            raise _bad(f"{where}.unit", str(e)) from e
        lo, hi = _number(r.get("lo"), f"{where}.lo"), _number(r.get("hi"), f"{where}.hi")
        if lo is not None and hi is not None and lo > hi:
            raise _bad(where, f"lo {lo:g} is above hi {hi:g}")
        out: dict[str, Any] = {"lo": lo, "hi": hi, "unit": r["unit"]}
        if r.get("binds") is not None:
            b = r["binds"]
            if not isinstance(b, dict) or set(b) - {"definition", "path", "version"} or not {"definition", "path"} <= set(b) \
                    or not all(isinstance(b[k], str) and 0 < len(b[k]) <= 400 for k in b):
                raise _bad(f"{where}.binds", "a binding is {\"definition\": <key or key@version>, \"path\": <element path>}")
            if "version" in b:                           # the stored form: key and version apart
                b = {"definition": f"{b['definition']}@{b['version']}", "path": b["path"]}
            if (bad_ver := version_form_error(b["definition"])):          # PR-S3ENV-016 (shared with entered values)
                raise _bad(f"{where}.binds.definition", bad_ver)
            key_, _, ver = b["definition"].partition("@")
            out["binds"] = {"definition": key_, "path": b["path"]} | ({"version": ver} if ver else {})
        ranges[name] = out
    if "generators" not in raw:                          # PR-S3ENV-004: {} must not clear the envelope by accident
        raise _bad("generation.generators", "at least one generator is required; send \"generators\": [] to remove "
                   "every generated point, or no body to regenerate the stored specification")
    gens_raw = raw["generators"]
    if not isinstance(gens_raw, list):
        raise _bad("generation.generators", "a list of generators is required")
    gens: list[dict[str, Any]] = []
    seen: set[str] = set()
    for i, g in enumerate(gens_raw):
        where = f"generation.generators[{i}]"
        if not isinstance(g, dict):
            raise _bad(where, "a generator is an object {key, kind, …}")
        key, kind = g.get("key"), g.get("kind")
        if not isinstance(key, str) or not _GEN_KEY.match(key):
            raise _bad(f"{where}.key", "a generator key is 1 to 16 characters A-Z, 0-9, _ starting with a letter")
        if key in seen:
            raise _bad(f"{where}.key", f"generator key {key} is used twice")
        seen.add(key)
        if kind in NOT_BUILT:
            raise _bad(f"{where}.kind", NOT_BUILT[kind])
        if kind not in KINDS:
            raise _bad(f"{where}.kind", f"kind is one of {', '.join(KINDS)}")
        gens.append(_generator(g, key, kind, where, ranges))
    mp = raw.get("max_points", MAX_POINTS)
    if isinstance(mp, bool) or not isinstance(mp, int) or not 1 <= mp <= MAX_POINTS:
        raise _bad("generation.max_points", f"an integer from 1 to {MAX_POINTS} (the platform limit)")
    return {"ranges": ranges, "generators": sorted(gens, key=lambda x: x["key"]), "max_points": mp}


def _generator(g: dict[str, Any], key: str, kind: str, where: str, ranges: dict[str, Any]) -> dict[str, Any]:
    allowed = {"CORNERS": {"key", "kind", "variables", "exclude"}, "SWEEP": {"key", "kind", "variables", "exclude"},
               "NAMED": {"key", "kind", "points"}}[kind]
    extra = sorted(set(g) - allowed)
    if extra:
        raise _bad(f"{where}.{extra[0]}", f"not a field of a {kind} generator")

    def known(var: str, w: str) -> None:
        if var not in ranges:
            raise _bad(w, f"{var} has no range in this specification")

    if kind == "NAMED":
        pts = g.get("points")
        if not isinstance(pts, dict) or not pts:
            raise _bad(f"{where}.points", "a NAMED generator needs points {\"<NAME>\": {\"<variable>\": <number|null>}}")
        points = {}
        for name in sorted(pts):
            w = f"{where}.points.{name}"
            if not _NAME.match(name):
                raise _bad(w, "a point name is A-Z, 0-9, _ and - starting with a letter")
            if not isinstance(pts[name], dict):
                raise _bad(w, "a point is an object of variable values")
            for var in pts[name]:
                known(var, f"{w}.{var}")
            points[name] = {var: _number(pts[name][var], f"{w}.{var}") for var in sorted(pts[name])}
        return {"key": key, "kind": kind, "points": points}
    variables = g.get("variables")
    if kind == "CORNERS":
        if not isinstance(variables, list) or not variables or not all(isinstance(v, str) for v in variables) \
                or len(set(variables)) != len(variables):
            raise _bad(f"{where}.variables", "CORNERS needs the list of the variables it combines (each once)")
        for var in variables:
            known(var, f"{where}.variables")
        spec_vars: Any = sorted(variables)
    else:
        if not isinstance(variables, dict) or not variables:
            raise _bad(f"{where}.variables", "SWEEP needs {\"<variable>\": {\"steps\": n} or {\"values\": [...]}}")
        spec_vars = {}
        for var in sorted(variables):
            w, s = f"{where}.variables.{var}", variables[var]
            known(var, w)
            if not isinstance(s, dict) or len(s) != 1 or not ({"steps", "values"} & set(s)):
                raise _bad(w, "exactly one of {\"steps\": n} or {\"values\": [...]}")
            if "steps" in s:
                n = s["steps"]
                if isinstance(n, bool) or not isinstance(n, int) or not 2 <= n <= MAX_STEPS:
                    raise _bad(f"{w}.steps", f"an integer from 2 to {MAX_STEPS}")
                spec_vars[var] = {"steps": n}
            else:
                vals = s["values"]
                if not isinstance(vals, list) or not vals:
                    raise _bad(f"{w}.values", "a non-empty list of numbers")
                nums = sorted(_number(x, f"{w}.values", nullable=False) for x in vals)
                if len({_canon(x) for x in nums}) != len(nums):
                    raise _bad(f"{w}.values", "each value once")
                spec_vars[var] = {"values": nums}
    exclude = g.get("exclude", [])
    if not isinstance(exclude, list):
        raise _bad(f"{where}.exclude", "a list of points to leave out")
    ex = []
    for j, e in enumerate(exclude):
        w = f"{where}.exclude[{j}]"
        if not isinstance(e, dict) or not e:
            raise _bad(w, "an exclusion is an object {\"<variable>\": …}")
        for var, val in e.items():
            if var not in (spec_vars if kind == "CORNERS" else spec_vars.keys()):
                raise _bad(f"{w}.{var}", f"{var} is not a variable of generator {key}")
            if kind == "CORNERS" and val not in ("lo", "hi"):
                raise _bad(f"{w}.{var}", "a CORNERS exclusion names the bound: \"lo\" or \"hi\"")
            if kind == "SWEEP":
                _number(val, f"{w}.{var}", nullable=False)
        ex.append({var: (e[var] if kind == "CORNERS" else float(e[var])) for var in sorted(e)})
    return {"key": key, "kind": kind, "variables": spec_vars, "exclude": ex}


def version(spec: dict[str, Any]) -> str:
    """The envelope version (E.6 "parent envelope version"): SHA-256 of the normalised specification."""
    return sha256_hex(spec)


# ---------------------------------------------------------------------- points
def _si(value: float, unit: str) -> str:
    return _canon(to_si(value, unit))


def point_key(envelope: str, generator: str, coords: dict[str, Coordinate], ranges: dict[str, Any]) -> str:
    vec = {v: (_si(c.value, ranges[v]["unit"]) if c.value is not None else f"UNKNOWN@{c.at}") for v, c in coords.items()}
    return f"{envelope}/{generator}-{sha256_hex({'generator': generator, 'coordinates': vec})[:12].upper()}"


def _bounds(var: str, r: dict[str, Any]) -> list[Coordinate]:
    lo, hi = r["lo"], r["hi"]
    if lo is not None and hi is not None and _canon(lo) == _canon(hi):
        return [Coordinate(lo, "lo=hi")]
    return [Coordinate(lo, "lo"), Coordinate(hi, "hi")]


def _axis(var: str, s: dict[str, Any], r: dict[str, Any], gen: str) -> list[Coordinate]:
    lo, hi = r["lo"], r["hi"]
    if lo is None or hi is None:
        raise PortError("ENVELOPE_RANGE_UNKNOWN",
                        f"generator {gen}: the range of {var} has an UNKNOWN bound; a grid cannot be placed in it "
                        "(an UNKNOWN bound is never defaulted)", details={"generator": gen, "variable": var})
    if "steps" in s:
        n = s["steps"]
        if _canon(lo) == _canon(hi):
            raise _bad(f"generator {gen}.variables.{var}.steps", f"the range of {var} is a single value; steps need lo < hi")
        return [Coordinate(lo if i == 0 else hi if i == n - 1 else _round(lo + (hi - lo) * i / (n - 1)),
                           f"step {i + 1}/{n}") for i in range(n)]
    out = []
    for x in s["values"]:
        if x < lo or x > hi:
            raise PortError("PARAM_RANGE_VIOLATION",
                            f"generator {gen}: value {x:g} of {var} is outside the envelope range "
                            f"[{lo:g}, {hi:g}] {r['unit']}".rstrip(),
                            details={"generator": gen, "variable": var, "value": x, "lo": lo, "hi": hi})
        out.append(Coordinate(x, "value"))
    return out


def counts(spec: dict[str, Any]) -> dict[str, int]:
    """Points per generator before exclusions."""
    out = {}
    for g in spec["generators"]:
        if g["kind"] == "NAMED":
            out[g["key"]] = len(g["points"])
        elif g["kind"] == "CORNERS":
            out[g["key"]] = math.prod(len(_bounds(v, spec["ranges"][v])) for v in g["variables"])
        else:
            out[g["key"]] = math.prod(s["steps"] if "steps" in s else len(s["values"]) for s in g["variables"].values())
    return out


def _limit(n: int, limit: int, by: dict[str, int], before: bool) -> PortError:
    return PortError("GENERATOR_POINT_LIMIT",
                     f"the generators would create {n} operating points{' before exclusions' if before else ''}; the "
                     f"limit is {limit}" + ("" if limit == MAX_POINTS else f" (max_points; platform limit {MAX_POINTS})"),
                     details={"points": n, "limit": limit, "by_generator": by})


def points(envelope: str, spec: dict[str, Any]) -> list[Point]:
    """Every point of the normalised specification, by key. Deterministic. GENERATOR_POINT_LIMIT above the limit,
    ENVELOPE_RANGE_UNKNOWN for a grid over an UNKNOWN bound, PARAM_RANGE_VIOLATION for a value outside its range."""
    ranges = spec["ranges"]
    by = counts(spec)
    total = sum(by.values())
    if total > MAX_ENUMERATION:
        raise _limit(total, spec["max_points"], by, True)
    out: dict[str, Point] = {}
    for g in spec["generators"]:
        gk, kind = g["key"], g["kind"]
        if kind == "NAMED":
            for name, vals in g["points"].items():
                coords = {}
                for var, x in vals.items():
                    r = ranges[var]
                    if x is not None and ((r["lo"] is not None and x < r["lo"]) or (r["hi"] is not None and x > r["hi"])):
                        raise PortError("PARAM_RANGE_VIOLATION",
                                        f"generator {gk}: point {name} has {var} = {x:g}, outside the envelope range "
                                        f"[{'UNKNOWN' if r['lo'] is None else format(r['lo'], 'g')}, "
                                        f"{'UNKNOWN' if r['hi'] is None else format(r['hi'], 'g')}] {r['unit']}".rstrip(),
                                        details={"generator": gk, "point": name, "variable": var, "value": x})
                    coords[var] = Coordinate(x, "named")
                key = f"{envelope}/{name}"
                if key in out:
                    raise PortError("RESOURCE_EXISTS", f"two generated points have the key {key}",
                                    details={"kind": "operating point", "key": key})
                out[key] = Point(key, gk, kind, coords)
            continue
        names = list(g["variables"]) if kind == "CORNERS" else sorted(g["variables"])
        axes = [_bounds(v, ranges[v]) if kind == "CORNERS" else _axis(v, g["variables"][v], ranges[v], gk) for v in names]
        for combo in itertools.product(*axes):
            coords = dict(zip(names, combo, strict=True))
            if any(all((coords[v].at in (val, "lo=hi")) if kind == "CORNERS" else
                       (coords[v].value is not None and _canon(coords[v].value) == _canon(val))
                       for v, val in e.items()) for e in g["exclude"]):
                continue
            key = point_key(envelope, gk, coords, ranges)
            if key in out:                                   # 48-bit digest collision or duplicate coordinates
                raise PortError("RESOURCE_EXISTS", f"two generated points have the key {key}",
                                details={"kind": "operating point", "key": key})
            out[key] = Point(key, gk, kind, coords)
    if len(out) > spec["max_points"]:
        raise _limit(len(out), spec["max_points"], by, False)
    return [out[k] for k in sorted(out)]


def record(envelope: str, env_version: str, spec: dict[str, Any], p: Point) -> tuple[dict[str, Any], dict[str, Any]]:
    """(context variables, generation record) of one point. Variables carry the coordinate value in the range's unit,
    or "UNKNOWN"; the generation record carries generator, kind, envelope version, software version and coordinates
    with unit, position and binding (E.6 "records its generator and parent envelope version")."""
    variables = {v: ("UNKNOWN" if c.value is None else c.value) for v, c in p.coordinates.items()}
    coords = {v: {"value": c.value, "unit": spec["ranges"][v]["unit"], "at": c.at,
                  "binds": spec["ranges"][v].get("binds")} for v, c in p.coordinates.items()}
    return variables, {"envelope": envelope, "envelope_version": env_version, "generator": p.generator, "kind": p.kind,
                       "generator_version": GENERATOR_VERSION, "coordinates": coords}


def reasons(old_spec: dict[str, Any] | None, new_spec: dict[str, Any], added: list[str], removed: list[str],
            gen_of: dict[str, str]) -> dict[str, str]:
    """The recorded reason of every added and removed point (DR-071 item 2: no point is renamed or dropped without one).
    ``gen_of``: point key -> generator key, for old and new points."""
    old = {g["key"]: g for g in (old_spec or {}).get("generators", [])}
    new = {g["key"]: g for g in new_spec["generators"]}

    def used(spec, g):
        return [] if g["kind"] == "NAMED" else list(g["variables"])

    def why(key: str, verb: str) -> str:
        gk = gen_of[key]
        if gk not in old:
            return f"{verb}: generator {gk} added"
        if gk not in new:
            return f"{verb}: generator {gk} removed"
        o, n = old[gk], new[gk]
        if o["kind"] != n["kind"]:
            return f"{verb}: generator {gk} changed kind ({o['kind']} → {n['kind']})"
        if sorted(used(old_spec, o)) != sorted(used(new_spec, n)):
            return (f"{verb}: generator {gk} now combines {', '.join(sorted(used(new_spec, n)))} "
                    f"(was {', '.join(sorted(used(old_spec, o)))})")
        changed = sorted(v for v in used(new_spec, n)
                         if (old_spec or {}).get("ranges", {}).get(v, {}) != new_spec["ranges"].get(v, {})
                         and {k: x for k, x in old_spec["ranges"].get(v, {}).items() if k != "binds"}
                         != {k: x for k, x in new_spec["ranges"][v].items() if k != "binds"})
        parts = []
        if changed:
            parts.append("range of " + ", ".join(changed) + " changed")
        if o != n:
            parts.append(f"settings of generator {gk} changed")
        return f"{verb}: " + ("; ".join(parts) if parts else f"coordinates of generator {gk} changed")

    return {k: why(k, "added") for k in added} | {k: why(k, "removed") for k in removed}
