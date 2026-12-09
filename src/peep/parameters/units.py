"""Units and dimensions with Pint at the boundary (OD-02 / GB-01, APPROVED: Pint at the boundaries, SI floats inside).

Values are never auto-cast: a write in a unit of another dimension is UNIT_DIMENSION_MISMATCH. Kernels later read the
SI magnitude through ``to_si``.
"""

from __future__ import annotations

from functools import cache

import pint


class UnitError(ValueError):
    pass


@cache
def registry() -> pint.UnitRegistry:
    return pint.UnitRegistry(autoconvert_offset_to_baseunit=True)


@cache
def parse_unit(text: str) -> pint.Unit:
    """'' and '1' mean dimensionless."""
    try:
        return registry().Unit(text.strip() or "dimensionless")
    except Exception as e:
        raise UnitError(f"unknown unit {text!r}") from e


def same_dimension(given: str | None, canonical: str) -> bool:
    try:
        return parse_unit(given or "").dimensionality == parse_unit(canonical).dimensionality
    except UnitError:
        return False


def to_si(value: float, unit: str) -> float:
    q = registry().Quantity(value, parse_unit(unit))
    return float(q.to_base_units().magnitude)


def convert(value: float, unit: str | None, canonical: str) -> float:
    """``value`` given in ``unit`` as a magnitude in ``canonical`` (same dimension; UnitError otherwise)."""
    try:
        return float(registry().Quantity(value, parse_unit(unit or "")).to(parse_unit(canonical)).magnitude)
    except pint.errors.PintError as e:
        raise UnitError(f"{unit!r} cannot be converted to {canonical!r}") from e
