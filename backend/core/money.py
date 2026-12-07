"""Exact MYR amounts used at pricing and payment boundaries."""

from decimal import Decimal, InvalidOperation

SEN = Decimal("0.01")


def positive_myr(value: object) -> Decimal:
    """Return a positive, finite amount with no fractional sen."""
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Invalid MYR amount") from exc
    if not amount.is_finite() or amount <= 0:
        raise ValueError("Invalid MYR amount")
    try:
        if amount != amount.quantize(SEN):
            raise ValueError("Fractional sen is not allowed")
    except InvalidOperation as exc:
        raise ValueError("Invalid MYR precision") from exc
    return amount
