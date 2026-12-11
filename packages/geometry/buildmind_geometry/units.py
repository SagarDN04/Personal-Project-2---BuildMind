"""Deterministic unit parsing and conversion utilities (SI meters internal)."""

from __future__ import annotations

import math
import re

from buildmind_geometry.constants import METERS_PER_FOOT, METERS_PER_INCH, SQFT_PER_SQM

_FT_IN_PATTERN = re.compile(
    r"^\s*([+-]?\d+(?:\.\d+)?)\s*(?:ft|feet|foot|')\s*"
    r"(?:([+-]?\d+(?:\.\d+)?)\s*(?:in|inch|inches|\"))?\s*$",
    re.IGNORECASE,
)
_SINGLE_UNIT_PATTERN = re.compile(
    r"^\s*([+-]?\d+(?:\.\d+)?)\s*(m|meter|meters|mm|millimeter|millimeters|"
    r"cm|centimeter|centimeters|ft|feet|foot|'|in|inch|inches|\")?\s*$",
    re.IGNORECASE,
)


def parse_length_to_meters(raw_value: str, default_unit: str = "m") -> float:
    """Parse architectural length strings ('5 m', '5000 mm', '12 ft 6 in') into meters."""
    if not isinstance(raw_value, str) or not raw_value.strip():
        raise ValueError("Length input cannot be empty.")

    text = raw_value.strip()

    ft_in_match = _FT_IN_PATTERN.match(text)
    if ft_in_match and ft_in_match.group(2) is not None:
        feet = float(ft_in_match.group(1))
        inches = float(ft_in_match.group(2))
        if not (math.isfinite(feet) and math.isfinite(inches)):
            raise ValueError("Non-finite length value.")
        if feet < 0 or inches < 0:
            raise ValueError("Negative feet/inches values are not allowed.")
        return feet * METERS_PER_FOOT + inches * METERS_PER_INCH

    single = _SINGLE_UNIT_PATTERN.match(text)
    if not single:
        raise ValueError(f"Invalid length format: '{raw_value}'.")

    num = float(single.group(1))
    if not math.isfinite(num) or num < 0:
        raise ValueError(f"Length must be finite and non-negative: '{raw_value}'.")

    unit = (single.group(2) or default_unit).lower()
    if unit in {"m", "meter", "meters"}:
        return num
    if unit in {"mm", "millimeter", "millimeters"}:
        return num / 1000.0
    if unit in {"cm", "centimeter", "centimeters"}:
        return num / 100.0
    if unit in {"ft", "feet", "foot", "'"}:
        return num * METERS_PER_FOOT
    if unit in {"in", "inch", "inches", '"'}:
        return num * METERS_PER_INCH

    raise ValueError(f"Unsupported length unit '{unit}'.")


def meters_to_display(meters: float, unit: str) -> float:
    if unit == "m":
        return meters
    if unit == "mm":
        return meters * 1000.0
    if unit == "cm":
        return meters * 100.0
    if unit == "ft":
        return meters / METERS_PER_FOOT
    if unit == "in":
        return meters / METERS_PER_INCH
    raise ValueError(f"Unsupported unit '{unit}'.")


def sqm_to_display(sqm: float, unit: str) -> float:
    if unit == "sqm":
        return sqm
    if unit == "sqft":
        return sqm * SQFT_PER_SQM
    raise ValueError(f"Unsupported area unit '{unit}'.")
