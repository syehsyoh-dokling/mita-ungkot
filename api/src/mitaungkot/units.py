"""Unit conversions through pint, so a figure in the wrong unit cannot slip past a comparison."""

from __future__ import annotations

import pint

ureg = pint.UnitRegistry()
Q = ureg.Quantity


def nm_from_m(metres: float) -> float:
    return float(Q(metres, "meter").to("nautical_mile").magnitude)


def nm_from(value: float, unit: str) -> float:
    return float(Q(value, unit).to("nautical_mile").magnitude)


def litres_from_rate(rate_lph: float, hours: float) -> float:
    """Litres burned at ``rate_lph`` litres per hour over ``hours`` hours (a dimensional check)."""
    return float((Q(rate_lph, "liter / hour") * Q(hours, "hour")).to("liter").magnitude)
