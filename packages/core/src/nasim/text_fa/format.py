"""Small Persian formatters for user-facing weather values."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from nasim.text_fa.digits import to_persian_digits


def format_temperature_fa(celsius: float) -> str:
    """Format a temperature for Persian output, e.g. «۸٫۴ درجه».

    Rounds decimal ties away from zero, trims «٫۰», uses Persian digits and
    the Persian decimal mark (٫). Negative values get «منفی» instead of a
    Latin minus sign.
    """
    # Round the decimal the provider sent, not its closest binary float.
    value = Decimal(str(celsius))
    if not value.is_finite():
        raise ValueError("Temperature must be finite")
    rounded = value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    text = format(abs(rounded), "f").removesuffix(".0").replace(".", "٫")
    sign = "منفی " if rounded < 0 else ""
    return f"{sign}{to_persian_digits(text)} درجه"


def format_wind_fa(kmh: float) -> str:
    """Format wind speed for Persian output, e.g. «۱۴ کیلومتر بر ساعت»."""
    rounded = round(kmh)
    return f"{to_persian_digits(str(rounded))} کیلومتر بر ساعت"
