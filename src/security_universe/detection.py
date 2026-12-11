"""Instrument-family detection from a tastytrade-native symbol's shape.

Classifies a broker symbol (``AAPL``, ``/ESZ4``, ``./ESZ4 EW4A4 241220C6000``,
``SPXW  260203P06810000``, ``$SPX.X``, ``BTC/USD``) into tastytrade's ``instrument-type``
vocabulary, :class:`InstrumentType`. ``security_universe.identity`` maps the result to a
``SecurityType`` and resolves the ``security_id``. Pure and offline.
"""

from __future__ import annotations

import re
from enum import StrEnum

from security_universe.occ import OCC_RE
from security_universe.resolvers.future import FUTURE_RE, FUTURE_ROOT_RE
from security_universe.symbol_classes import is_index_symbol

# A bare futures product: "/" + a futures root (``/ES``, ``/6E``, ``/RTY``). A dated
# contract (``/ESM6``) also has this shape; :func:`is_futures_root` excludes it.
FUTURES_ROOT_PATTERN = re.compile(f"^/({FUTURE_ROOT_RE.pattern})$")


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
    """``True`` when the symbol has the OCC shape (padded or not, any case) — the same
    pattern :func:`security_universe.occ.parse_occ_symbol` parses."""
    return OCC_RE.match(symbol.replace(" ", "").upper()) is not None


def detect_instrument_type(symbol: str, hint: str | None = None) -> InstrumentType:
    """Detect a tastytrade symbol's instrument type.

    A valid ``hint`` (an ``instrument-type`` string such as ``"Equity Option"``) wins; an
    unknown one is ignored. Otherwise, in order: ``./`` future option, ``/`` future, an index
    spelling (``$``-prefixed or a :data:`~security_universe.symbol_classes.KNOWN_INDEXES`
    ticker, :func:`~security_universe.symbol_classes.is_index_symbol`), ``/USD`` crypto, the
    OCC shape an equity option, and anything else an equity.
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
    if is_index_symbol(symbol):
        return InstrumentType.INDEX
    if "/USD" in symbol:
        return InstrumentType.CRYPTOCURRENCY
    if looks_like_occ_option(symbol):
        return InstrumentType.EQUITY_OPTION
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
