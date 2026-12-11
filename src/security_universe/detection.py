"""Instrument-family detection from a tastytrade-native symbol's shape.

Classifies a broker symbol (``AAPL``, ``/ESZ4``, ``./ESZ4 EW4A4 241220C6000``,
``SPXW  260203P06810000``, ``$SPX.X``, ``BTC/USD``) into tastytrade's ``instrument-type``
vocabulary, :class:`InstrumentType`. ``security_universe.identity`` maps the result to a
``SecurityType`` and resolves the ``security_id``. Pure and offline.
"""

from __future__ import annotations

import re
from enum import StrEnum

from security_universe.resolvers.future import FUTURE_RE
from security_universe.symbol_classes import KNOWN_INDEXES

# A bare futures product: "/" + 1-4 characters (``/ES``, ``/6E``, ``/RTY``). A dated
# contract (``/ESM6``) also has this shape; :func:`is_futures_root` excludes it.
FUTURES_ROOT_PATTERN = re.compile(r"^/([A-Z0-9]{1,4})$")


class InstrumentType(StrEnum):
    """tastytrade's ``instrument-type`` strings (a position or order leg carries one)."""

    EQUITY = "Equity"
    EQUITY_OPTION = "Equity Option"
    FUTURE = "Future"
    FUTURE_OPTION = "Future Option"
    CRYPTOCURRENCY = "Cryptocurrency"
    INDEX = "Index"
    UNKNOWN = "Unknown"


def looks_like_occ_option(symbol: str) -> bool:
    """A cheap shape test for an OCC option symbol: 15+ characters, ending in a digit, with a
    ``C`` or ``P`` in it. :func:`security_universe.occ.parse_occ_symbol` is the full parse."""
    return (
        len(symbol) >= 15 and symbol[-1].isdigit() and ("P" in symbol or "C" in symbol)
    )


def detect_instrument_type(symbol: str, hint: str | None = None) -> InstrumentType:
    """Detect a tastytrade symbol's instrument type.

    A valid ``hint`` (an ``instrument-type`` string such as ``"Equity Option"``) wins; an
    unknown one is ignored. Otherwise, in order: ``./`` future option, ``/`` future, ``$``
    index, ``/USD`` crypto, the OCC shape an equity option, a :data:`KNOWN_INDEXES` ticker an
    index, and anything else an equity.
    """
    symbol = symbol.strip()

    if hint:
        try:
            return InstrumentType(hint)
        except ValueError:
            pass

    if symbol.startswith("./"):
        return InstrumentType.FUTURE_OPTION
    if symbol.startswith("/"):
        return InstrumentType.FUTURE
    if symbol.startswith("$"):
        return InstrumentType.INDEX
    if "/USD" in symbol:
        return InstrumentType.CRYPTOCURRENCY
    if looks_like_occ_option(symbol):
        return InstrumentType.EQUITY_OPTION
    if symbol in KNOWN_INDEXES:
        return InstrumentType.INDEX
    return InstrumentType.EQUITY


def is_equity(symbol: str) -> bool:
    return detect_instrument_type(symbol) is InstrumentType.EQUITY


def is_equity_option(symbol: str) -> bool:
    return detect_instrument_type(symbol) is InstrumentType.EQUITY_OPTION


def is_future(symbol: str) -> bool:
    return detect_instrument_type(symbol) is InstrumentType.FUTURE


def is_future_option(symbol: str) -> bool:
    return detect_instrument_type(symbol) is InstrumentType.FUTURE_OPTION


def is_cryptocurrency(symbol: str) -> bool:
    return detect_instrument_type(symbol) is InstrumentType.CRYPTOCURRENCY


def is_index(symbol: str) -> bool:
    return detect_instrument_type(symbol) is InstrumentType.INDEX


def is_futures_contract(symbol: str) -> bool:
    """``True`` for a dated futures contract: ``/ESM6``, ``/6EZ25``; not ``/ES``."""
    return symbol.startswith("/") and FUTURE_RE.match(symbol) is not None


def is_futures_root(symbol: str) -> bool:
    """``True`` for a bare futures product that needs an active contract: ``/ES``, ``/RTY``;
    not a dated contract (``/ESM6``), a future option or an equity."""
    return FUTURES_ROOT_PATTERN.match(symbol) is not None and not is_futures_contract(
        symbol
    )
