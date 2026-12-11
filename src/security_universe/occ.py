"""OCC listed-option symbols — the one parser and the one renderer.

The OCC (Options Clearing Corporation) symbol is the broker's order-leg and position
spelling of a listed option::

    SPXW  261120C06800000
    │     │     │└─────── strike in thousandths of a dollar, 8 digits (strike_milli)
    │     │     └──────── C or P
    │     └────────────── expiry YYMMDD
    └──────────────────── option root, left-justified and space-padded to 6

The strike is carried as an integer number of thousandths (``strike_milli``), never a
float: ``6800`` is ``6800000``, ``72.5`` is ``72500``.

Pure and offline. The OCC resolver (``resolvers.occ``) and ``symbology.occ_symbol`` both
use this module, so the format has one home.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from security_universe.models import OptionType

# The OCC option root: 1-6 characters, a leading letter (``SPXW``, adjusted ``AAPL1``).
# Unanchored; ``OPTION_ROOT_RE.fullmatch(root)`` tests a whole root.
OPTION_ROOT_RE = re.compile(r"[A-Z][A-Z0-9]{0,5}")

# Root, YYMMDD, C/P, 8-digit strike_milli. Matched against the symbol with spaces
# removed, so the padded (21-char) and unpadded forms both parse.
OCC_RE = re.compile(
    f"^(?P<option_root>{OPTION_ROOT_RE.pattern})"
    r"(?P<yy>\d{2})"
    r"(?P<mm>\d{2})"
    r"(?P<dd>\d{2})"
    r"(?P<cp>[CP])"
    r"(?P<strike>\d{8})$"
)

_MAX_STRIKE_MILLI = 99_999_999

_OPTION_TYPE_ALIASES: dict[str, OptionType] = {
    "C": OptionType.CALL,
    "CALL": OptionType.CALL,
    "P": OptionType.PUT,
    "PUT": OptionType.PUT,
}


@dataclass(frozen=True)
class ParsedOCCSymbol:
    option_root: str
    expiry: date
    option_type: OptionType
    strike_milli: int

    @property
    def strike(self) -> Decimal:
        """The strike in dollars, exact (``strike_milli / 1000``)."""
        return Decimal(self.strike_milli) / Decimal(1000)


def parse_occ_symbol(symbol: str) -> ParsedOCCSymbol:
    """Parse an OCC option symbol, padded or not, case-insensitively.

    Raises ``ValueError`` when the symbol is not an OCC option symbol or its expiry is not
    a calendar date.
    """
    match = OCC_RE.match(symbol.replace(" ", "").upper())
    if not match:
        raise ValueError(f"Invalid OCC option symbol: {symbol}")

    parts = match.groupdict()
    try:
        expiry = date(2000 + int(parts["yy"]), int(parts["mm"]), int(parts["dd"]))
    except ValueError as exc:
        raise ValueError(f"Invalid OCC option symbol expiry: {symbol}") from exc

    return ParsedOCCSymbol(
        option_root=parts["option_root"],
        expiry=expiry,
        option_type=OptionType.CALL if parts["cp"] == "C" else OptionType.PUT,
        strike_milli=int(parts["strike"]),
    )


def option_type_of(value: OptionType | str) -> OptionType:
    """Normalize ``C``/``P``/``CALL``/``PUT`` (any case) or an ``OptionType``."""
    if isinstance(value, OptionType):
        return value
    try:
        return _OPTION_TYPE_ALIASES[value.strip().upper()]
    except KeyError:
        raise ValueError(
            f"Invalid option type: {value!r}. Must be 'C', 'P', 'CALL' or 'PUT'."
        ) from None


def strike_to_milli(strike: Decimal | int) -> int:
    """Convert a dollar strike to thousandths, exactly.

    Floats are refused: a strike is compared as an integer and never passes through a
    float. Raises ``ValueError`` for a negative strike or one finer than a thousandth.
    """
    if isinstance(strike, float) or isinstance(strike, bool):
        raise TypeError(f"strike must be Decimal or int, not {type(strike).__name__}")
    milli = Decimal(strike) * 1000
    if not milli.is_finite() or milli != milli.to_integral_value() or milli < 0:
        raise ValueError(
            f"Strike is not a non-negative whole number of thousandths: {strike}"
        )
    return int(milli)


def build_occ_symbol(
    option_root: str,
    expiry: date,
    option_type: OptionType | str,
    strike: Decimal | int,
) -> str:
    """Render the padded 21-char OCC symbol, e.g. ``SPXW  261120C06800000``.

    ``strike`` is in dollars (``Decimal`` or ``int``; never a float). Raises ``ValueError``
    for a root that is not 1-6 characters with a leading letter, an unknown option type, or
    a strike that does not fit 8 digits of thousandths.
    """
    root = option_root.strip().upper()
    if not OPTION_ROOT_RE.fullmatch(root):
        raise ValueError(f"Invalid OCC option root: {option_root!r}")
    cp = "C" if option_type_of(option_type) is OptionType.CALL else "P"
    strike_milli = strike_to_milli(strike)
    if strike_milli > _MAX_STRIKE_MILLI:
        raise ValueError(f"Strike does not fit the OCC symbol's 8 digits: {strike}")
    return f"{root:<6}{expiry:%y%m%d}{cp}{strike_milli:08d}"
