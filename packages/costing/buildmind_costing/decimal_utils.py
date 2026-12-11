"""Fixed-precision Decimal arithmetic and INR paise utilities for BuildMind Costing."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

TWO_DP = Decimal("0.01")
FOUR_DP = Decimal("0.0001")
HUNDRED = Decimal("100")


def to_decimal(value: Decimal | int | float | str) -> Decimal:
    """Safely convert numeric or string values to Decimal without float binary drift."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    try:
        return Decimal(value)
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"Invalid decimal amount: {value!r}") from exc


def round_inr(amount: Decimal) -> Decimal:
    """Round monetary INR amount using HALF_UP to 2 decimal places (paise precision)."""
    return amount.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def round_qty_decimal(val: Decimal) -> Decimal:
    return val.quantize(FOUR_DP, rounding=ROUND_HALF_UP)


def to_paise(amount: Decimal) -> int:
    """Convert INR Decimal amount into exact integer paise."""
    return int((round_inr(amount) * HUNDRED).to_integral_value(rounding=ROUND_HALF_UP))


def paise_to_inr(paise: int) -> Decimal:
    return (Decimal(paise) / HUNDRED).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def fmt_inr(amount: Decimal) -> str:
    return f"{round_inr(amount):.2f}"
