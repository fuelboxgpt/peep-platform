"""MOD-08 pure rules: quantities, effectivity, validation findings, diff, cost, CSV (task S6-BOM; ADR-106).

No database access here; ``peep.bom.service`` reads the rows and calls these functions, so every rule is testable on
plain data. Sources: Rev 3.0 H.7 (data model), H.8 (quantity rules, three-valued effectivity), H.9 (snapshot cost),
H.10 (diff classes and validation rules), MM-08.01 invariants.
"""

from __future__ import annotations

import csv
import io
import math
import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from peep.analysis.evaluator_v0 import UNKNOWN, EvaluatorV0, binding_key, params_of
from peep.analysis.ports import Truth
from peep.shared.errors import PortError

KINDS_GENERATED = ("ENGINEERING", "PROTOTYPE")          # RELEASED comes from S9-REL, AS_BUILT later (card B-3, A-71)
UNITS = ("EA", "m", "kg", "L")
MAX_QUANTITY = Decimal(1000000)                       # a sane cap: far above any BOM line, far below numeric(18,6)
QUANTITY_PLACES = Decimal("0.000001")
MAX_FACTOR = 100_000
SCOPES = ("ALL", "VARIANT")
IMPACT_REVIEWS = ("electrical", "thermal", "mechanical", "firmware", "compliance")   # v2.3 §6.6 (H.7 bom_alternate)
LIFECYCLE_STATES = ("PRODUCTION", "NRND", "LAST_TIME_BUY", "OBSOLETE")
DIFF_CLASSES = ("ADDED", "REMOVED", "QTY_CHANGED", "PART_CHANGED", "ALTERNATE_CHANGED", "EFFECTIVITY_CHANGED")

#: What an impact query on a part change cannot reach yet; named in every report instead of being left out (H.10).
IMPACT_NOT_COVERED = {
    "SCHEMATIC_SYMBOL_AND_PIN_COMPATIBILITY": "needs the schematic module (S6-SCH, S6-KICAD)",
    "PCB_FOOTPRINT": "needs the PCB module (S8-PCB)",
    "FIRMWARE_PARAMETERS": "needs the firmware module (S7)",
    "TESTS": "needs the verification module (S8-VV)",
}


# ------------------------------------------------------------------ quantities (H.8)
def decimal_of(value: Any, field_name: str) -> Decimal:
    """A positive finite quantity with at most six decimals, as a Decimal; the refusal names the field (LS-12)."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise PortError("REQ_SCHEMA_INVALID", f"{field_name}: a number", details={"field": field_name})
    try:
        d = Decimal(str(value)) if not isinstance(value, Decimal) else value
    except Exception as e:
        raise PortError("REQ_SCHEMA_INVALID", f"{field_name}: not a number", details={"field": field_name}) from e
    if not d.is_finite() or d <= 0:
        raise PortError("REQ_SCHEMA_INVALID", f"{field_name}: a finite number above zero", details={"field": field_name})
    if d > MAX_QUANTITY:
        raise PortError("REQ_SCHEMA_INVALID", f"{field_name}: at most {MAX_QUANTITY}", details={"field": field_name})
    if d != d.quantize(QUANTITY_PLACES, rounding=ROUND_HALF_UP):
        raise PortError("REQ_SCHEMA_INVALID", f"{field_name}: at most six decimals", details={"field": field_name})
    return d


def check_unit_count(quantity: Decimal, unit: str, field_name: str = "quantity") -> None:
    if unit not in UNITS:
        raise PortError("REQ_SCHEMA_INVALID", f"unit: one of {', '.join(UNITS)}", details={"field": "unit"})
    if unit == "EA" and quantity != quantity.to_integral_value():
        raise PortError("REQ_SCHEMA_INVALID", f"{field_name}: a count in EA is a whole number",
                        details={"field": field_name})


def factor_of(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_FACTOR:
        raise PortError("REQ_SCHEMA_INVALID", f"quantity_factor: a whole number from 1 to {MAX_FACTOR}",
                        details={"field": "quantity_factor"})
    return value


def per_parallel_count(multiplicity: Any, factor: int) -> Decimal:
    """PER_PARALLEL_COUNT (H.8): the assignment's multiplicity times a factor (for example the number of legs).
    A multiplicity that is not a whole number from 1 up is refused, never defaulted (LS-10)."""
    if isinstance(multiplicity, bool) or not isinstance(multiplicity, int) or multiplicity < 1:
        raise PortError("BOM_QUANTITY_UNKNOWN", f"the assignment multiplicity is {multiplicity!r}; PER_PARALLEL_COUNT "
                        "needs a whole number of 1 or more", details={"rule": "PER_PARALLEL_COUNT"})
    return Decimal(multiplicity * factor)


def formula_quantity(output: dict[str, Any] | None, ref: dict[str, Any], factor: int, unit: str) -> Decimal:
    """FORMULA_REF (H.8): a stored method output of the revision's latest run. A missing, non-OK or non-finite
    output is refused; a count in EA must come out whole (to 1e-9)."""
    where = f"{ref['binding_key']}/{ref['output']} ({ref['context_key']})"
    if output is None:
        raise PortError("BOM_QUANTITY_UNKNOWN", f"no stored output {where}; run the analysis first",
                        details={"rule": "FORMULA_REF", "formula_ref": where})
    value = output.get("value")
    if output.get("status") != "OK" or not isinstance(value, float) or not math.isfinite(value) or value <= 0:
        raise PortError("BOM_QUANTITY_UNKNOWN", f"output {where} is {output.get('status')} with value {value!r}; "
                        "a quantity needs an OK value above zero", details={"rule": "FORMULA_REF", "formula_ref": where})
    if unit == "EA":
        if abs(value - round(value)) > 1e-9:
            raise PortError("BOM_QUANTITY_UNKNOWN", f"output {where} = {value:g} is not a whole count for unit EA",
                            details={"rule": "FORMULA_REF", "formula_ref": where})
        return Decimal(round(value) * factor)
    return decimal_of((Decimal(repr(value)) * factor).quantize(QUANTITY_PLACES, rounding=ROUND_HALF_UP), "quantity")


# ------------------------------------------------------------------ effectivity (H.8)
EV0 = EvaluatorV0()


def check_predicate(ast: Any) -> dict[str, Any]:
    """An effectivity predicate is an AST of the evaluator language that reads configuration options only
    (``config.<name>`` bound to a stage path) and is well formed: with every option UNKNOWN it must evaluate to
    U (or to a constant), never to ERROR (LS-12). Returns the AST."""
    if not isinstance(ast, dict) or not ast:
        raise PortError("REQ_SCHEMA_INVALID", "predicate: an expression AST object", details={"field": "predicate"})
    pairs = params_of(ast)
    for param, bind in pairs:
        if not param.startswith("config.") or not bind or bind.startswith("self"):
            raise PortError("REQ_SCHEMA_INVALID", f"predicate: {param}@{bind or '?'}: effectivity reads configuration "
                            "options (config.<name>) bound to a stage path only (H.8)", details={"field": "predicate"})
    n_params = _count_params(ast)
    if n_params != len(pairs):
        raise PortError("REQ_SCHEMA_INVALID", "predicate: every parameter node needs a bind (a stage path)",
                        details={"field": "predicate"})
    ev = EV0.evaluate(None, ast, {})
    if ev.truth == Truth.E or ev.truth is None:
        raise PortError("REQ_SCHEMA_INVALID", f"predicate: not a boolean expression of the evaluator language "
                        f"({ev.error_code or 'no truth value'}: {'; '.join(ev.trace)})", details={"field": "predicate"})
    return ast


def _count_params(n: Any) -> int:
    if isinstance(n, dict):
        return (1 if "param" in n else 0) + sum(_count_params(v) for v in n.values())
    if isinstance(n, list):
        return sum(_count_params(v) for v in n)
    return 0


def evaluate_effectivity(ast: dict[str, Any] | None, config_by_path: dict[str, dict[str, Any]]) -> str:
    """T, F or U for one line (H.8 three-valued): no predicate is T; a configuration option that is not recorded is
    UNKNOWN, never a default; an evaluator ERROR is reported as E."""
    if ast is None:
        return "T"
    bindings: dict[str, Any] = {}
    for param, bind in params_of(ast):
        name = param[len("config."):]
        cfg = config_by_path.get(bind)
        bindings[binding_key(param, bind)] = cfg[name] if cfg is not None and name in cfg else UNKNOWN
    ev = EV0.evaluate(None, ast, bindings)
    return ev.truth.value if ev.truth is not None else "E"


# ------------------------------------------------------------------ validation findings (H.10)
@dataclass(frozen=True)
class Finding:
    code: str
    severity: str                  # ERROR | WARNING
    blocks_release: bool
    item_path: str | None
    message: str
    component: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {"code": self.code, "severity": self.severity, "blocks_release": self.blocks_release,
                "item_path": self.item_path, "component": self.component, "message": self.message}


def finding_order(f: Finding) -> tuple:
    return (f.code, f.item_path or "", f.component or "", f.message)


# ------------------------------------------------------------------ diff (H.10 MM-08.05)
@dataclass(frozen=True)
class LineView:
    """One BOM line as the diff and the cost see it (no row ids)."""
    item_path: str
    refdes: tuple[str, ...]
    component: str                 # reference text, e.g. MFR:MPN#spec
    component_revision_id: str
    quantity: Decimal
    unit: str
    alternates: tuple[str, ...]    # component references, sorted
    effectivity: str               # canonical text of the predicate, "" for none

    @property
    def key(self) -> tuple[str, tuple[str, ...]]:
        return (self.item_path, self.refdes)


@dataclass
class Change:
    change: str
    item_path: str
    refdes: tuple[str, ...]
    before: LineView | None
    after: LineView | None
    detail: dict[str, Any] = field(default_factory=dict)


def diff_lines(a: list[LineView], b: list[LineView]) -> list[Change]:
    """Match lines by (item path, refdes set) (H.10); several lines on one key pair up by component first, the rest by
    component order, so the result never depends on insertion order (KB-6). One line may give several classes."""
    ga: dict[tuple, list[LineView]] = {}
    gb: dict[tuple, list[LineView]] = {}
    for x in a:
        ga.setdefault(x.key, []).append(x)
    for x in b:
        gb.setdefault(x.key, []).append(x)
    out: list[Change] = []
    for key in sorted(set(ga) | set(gb)):
        la = sorted(ga.get(key, []), key=lambda v: (v.component, v.unit))
        lb = sorted(gb.get(key, []), key=lambda v: (v.component, v.unit))
        pairs: list[tuple[LineView | None, LineView | None]] = []
        rest_a, rest_b = [], []
        by_comp = {v.component: v for v in lb}
        used: set[str] = set()
        for v in la:
            m = by_comp.get(v.component)
            if m is not None and m.component not in used:
                used.add(m.component)
                pairs.append((v, m))
            else:
                rest_a.append(v)
        rest_b = [v for v in lb if v.component not in used]
        for x, y in zip(rest_a, rest_b, strict=False):
            pairs.append((x, y))
        n = min(len(rest_a), len(rest_b))
        pairs += [(x, None) for x in rest_a[n:]] + [(None, y) for y in rest_b[n:]]
        for x, y in pairs:
            path, refdes = key
            if x is None:
                out.append(Change("ADDED", path, refdes, None, y))
                continue
            if y is None:
                out.append(Change("REMOVED", path, refdes, x, None))
                continue
            if x.component != y.component:
                out.append(Change("PART_CHANGED", path, refdes, x, y,
                                  {"from": x.component, "to": y.component}))
            if x.quantity != y.quantity or x.unit != y.unit:
                out.append(Change("QTY_CHANGED", path, refdes, x, y,
                                  {"from": f"{x.quantity:f} {x.unit}", "to": f"{y.quantity:f} {y.unit}"}))
            if x.alternates != y.alternates:
                out.append(Change("ALTERNATE_CHANGED", path, refdes, x, y,
                                  {"from": list(x.alternates), "to": list(y.alternates)}))
            if x.effectivity != y.effectivity:
                out.append(Change("EFFECTIVITY_CHANGED", path, refdes, x, y,
                                  {"from": x.effectivity or None, "to": y.effectivity or None}))
    return sorted(out, key=lambda c: (c.item_path, c.refdes, DIFF_CLASSES.index(c.change),
                                      (c.after or c.before).component))  # type: ignore[union-attr]


# ------------------------------------------------------------------ cost (H.9)
def unit_price(breaks: list[dict[str, Any]], quantity: Decimal) -> Decimal | None:
    """The unit price at ``quantity``: the break with the highest quantity not above it. Below the lowest break the
    price is not stated by the snapshot, so it is None (UNKNOWN), never the lowest break's price (LS-10)."""
    best: tuple[Decimal, Decimal] | None = None
    for br in breaks:
        q, p = Decimal(str(br["qty"])), Decimal(str(br["unit_price"]))
        if q <= quantity and (best is None or q > best[0]):
            best = (q, p)
    return None if best is None else best[1]


def line_cost(breaks: list[dict[str, Any]] | None, quantity: Decimal, build_quantity: int) -> Decimal | None:
    if breaks is None:
        return None
    p = unit_price(breaks, quantity * build_quantity)
    return None if p is None else p * quantity * build_quantity


def parse_price_breaks(raw: Any, where: str) -> list[dict[str, Any]]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= 20:
        raise PortError("REQ_SCHEMA_INVALID", f"{where}: 1 to 20 price breaks", details={"field": where})
    seen: set[Decimal] = set()
    out = []
    for br in raw:
        q = decimal_of(br.get("qty") if isinstance(br, dict) else None, f"{where}.qty")
        p = br.get("unit_price") if isinstance(br, dict) else None
        if isinstance(p, bool) or not isinstance(p, (int, float, str, Decimal)):
            raise PortError("REQ_SCHEMA_INVALID", f"{where}.unit_price: a number", details={"field": where})
        try:
            pd = Decimal(str(p))
        except Exception as e:
            raise PortError("REQ_SCHEMA_INVALID", f"{where}.unit_price: not a number", details={"field": where}) from e
        if not pd.is_finite() or pd < 0 or pd > Decimal(1000000):
            raise PortError("REQ_SCHEMA_INVALID", f"{where}.unit_price: from 0 to 1000000", details={"field": where})
        if q in seen:
            raise PortError("REQ_SCHEMA_INVALID", f"{where}: break quantity {q} twice", details={"field": where})
        seen.add(q)
        out.append({"qty": format(q.normalize(), "f"), "unit_price": format(pd.normalize(), "f")})
    return sorted(out, key=lambda x: Decimal(x["qty"]))


SNAPSHOT_COLUMNS = ("manufacturer", "mpn", "qty_break", "unit_price", "stock", "lead_time_days")
MAX_CSV_BYTES = 2_000_000
MAX_CSV_ROWS = 20_000


def parse_snapshot_csv(text: str) -> dict[tuple[str, str], dict[str, Any]]:
    """MM-08.06 manual import: a header line ``manufacturer,mpn,qty_break,unit_price,stock,lead_time_days`` and one row
    per price break. The manufacturer key and the normalised MPN identify the part (H.3); stock and lead time may be
    empty (UNKNOWN) but must agree across the rows of one part. Anything else is refused with its row number."""
    if len(text.encode("utf-8")) > MAX_CSV_BYTES:
        raise PortError("REQ_SCHEMA_INVALID", f"csv: at most {MAX_CSV_BYTES} bytes", details={"field": "csv"})
    from peep.components.service import normalise_code
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or tuple(h.strip() for h in rows[0]) != SNAPSHOT_COLUMNS:
        raise PortError("REQ_SCHEMA_INVALID", f"csv: the first line is {','.join(SNAPSHOT_COLUMNS)}",
                        details={"field": "csv"})
    if len(rows) - 1 > MAX_CSV_ROWS:
        raise PortError("REQ_SCHEMA_INVALID", f"csv: at most {MAX_CSV_ROWS} rows", details={"field": "csv"})
    parts: dict[tuple[str, str], dict[str, Any]] = {}
    for n, row in enumerate(rows[1:], start=2):
        if not row or not any(x.strip() for x in row):
            continue
        if len(row) != len(SNAPSHOT_COLUMNS):
            raise PortError("REQ_SCHEMA_INVALID", f"csv row {n}: {len(SNAPSHOT_COLUMNS)} columns expected",
                            details={"field": "csv", "row": n})
        mfr, mpn, qty, price, stock, lead = (x.strip() for x in row)
        try:
            key = (mfr.upper(), normalise_code(mpn))
        except PortError as e:
            raise PortError("REQ_SCHEMA_INVALID", f"csv row {n}: {e.message}", details={"field": "csv", "row": n}) from e
        st = _opt_int(stock, f"csv row {n} stock", n)
        ld = _opt_int(lead, f"csv row {n} lead_time_days", n)
        part = parts.setdefault(key, {"breaks": [], "stock": st, "lead_time_days": ld})
        if (part["stock"], part["lead_time_days"]) != (st, ld):
            raise PortError("REQ_SCHEMA_INVALID", f"csv row {n}: stock and lead time differ from the first row of "
                            f"{mfr} {mpn}", details={"field": "csv", "row": n})
        part["breaks"].append({"qty": qty, "unit_price": price})
    if not parts:
        raise PortError("REQ_SCHEMA_INVALID", "csv: no price rows", details={"field": "csv"})
    for key, part in parts.items():
        part["breaks"] = parse_price_breaks(part["breaks"], f"csv {key[0]} {key[1]} price breaks")
    return parts


def _opt_int(text: str, where: str, row: int) -> int | None:
    if text == "":
        return None
    if not text.isdigit() or len(text) > 9:
        raise PortError("REQ_SCHEMA_INVALID", f"{where}: a whole number or empty", details={"field": "csv", "row": row})
    return int(text)


# ------------------------------------------------------------------ CSV export (MM-08.07)
EXPORT_COLUMNS = ("item_path", "item_type", "manufacturer", "mpn", "spec_revision", "quantity", "unit", "quantity_rule",
                  "source", "refdes", "effectivity", "alternates", "lifecycle", "fixture", "note")


_LEADING = re.compile("^[\\s\ufeff\u200b\u200c\u200d\u2060]+")       # white space, byte-order mark, zero-width characters
_FORMULA_START = ("=", "+", "-", "@", "\uff1d", "\uff0b", "\uff0d", "\uff20")        # ASCII and full-width


def _safe_cell(text: str) -> str:
    """A spreadsheet runs a cell that starts with = + - @ or a control character as a formula; such a cell is
    prefixed with an apostrophe (CSV injection, LS-19). Leading white space of every kind (space, no-break space,
    ideographic space, newline), a byte-order mark and zero-width characters are looked through, and the full-width
    forms of = + - @ count too: some import options trim or fold them before the formula check (PR-S6-BOM-014, -024,
    -031)."""
    return "'" + text if text[:1] in ("\t", "\r") or _LEADING.sub("", text)[:1] in _FORMULA_START else text


def export_csv(rows: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(EXPORT_COLUMNS)
    for r in rows:
        w.writerow([_safe_cell(str(r.get(c, ""))) if isinstance(r.get(c, ""), str) else r.get(c, "")
                    for c in EXPORT_COLUMNS])
    return buf.getvalue()
