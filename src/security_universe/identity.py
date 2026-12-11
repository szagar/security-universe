"""``security_id`` identity at the broker edge: tastytrade symbol ↔ ``security_id``.

Given a tastytrade-native symbol (and optionally its ``instrument-type``, e.g. from a
position payload), :func:`resolve_security` classifies the family with
:func:`security_universe.detection.detect_instrument_type`, maps it to a ``SecurityType`` and
resolves a ``Security`` carrying its ``security_id`` through the pure, offline
``ResolverChain.default()``. A bare futures root (``/ES``) resolves to the
``future:ES:active`` sentinel: no live front-month lookup here.

The reverse edges read a ``security_id`` with :func:`security_universe.security_id.parse_security_id`:
:func:`tt_symbol_for` (the tastytrade symbol, where one is computable from the key),
:func:`underlying_security_id` and :func:`routing_key`. The ``Security``-based inverse is
``security_universe.symbology.to_tt``.
"""

from __future__ import annotations

from functools import cache

from security_universe.detection import InstrumentType, detect_instrument_type
from security_universe.models import Security, SecurityType
from security_universe.occ import build_occ_symbol
from security_universe.resolvers.chain import ResolverChain
from security_universe.security_id import (
    ACTIVE_SERIES,
    ParsedSecurityId,
    SecurityIdFamily,
    parse_security_id,
    render_security_id,
)
from security_universe.symbol_classes import get_index_underlying

# tastytrade instrument type → SecurityType. STOCK and ETF share the equity resolver
# (``equity:{TICKER}``); options self-detect from the symbol, so EQUITY_OPTION is a hint.
_INSTRUMENT_TO_SECURITY_TYPE: dict[InstrumentType, SecurityType] = {
    InstrumentType.EQUITY: SecurityType.STOCK,
    InstrumentType.INDEX: SecurityType.INDEX,
    InstrumentType.FUTURE: SecurityType.FUTURE,
    InstrumentType.EQUITY_OPTION: SecurityType.OPTION,
    InstrumentType.FUTURE_OPTION: SecurityType.FUTURE_OPTION,
    InstrumentType.CRYPTOCURRENCY: SecurityType.CRYPTO,
    InstrumentType.UNKNOWN: SecurityType.UNKNOWN,
}


@cache
def _default_chain() -> ResolverChain:
    return ResolverChain.default()


def resolve_security(
    tt_symbol: str,
    instrument_type: str | InstrumentType | None = None,
) -> Security:
    """Resolve a tastytrade-native symbol to a ``Security`` with a ``security_id``.

    ``instrument_type`` is an optional hint (a tastytrade ``instrument-type`` string such as
    ``"Equity Option"``, or an :class:`InstrumentType`). It disambiguates a bare ticker
    (index, equity or futures root); option and future-option symbols self-detect.
    """
    detected = detect_instrument_type(tt_symbol, hint=instrument_type)
    security_type = _INSTRUMENT_TO_SECURITY_TYPE[detected]
    return _default_chain().resolve(
        Security(symbol=tt_symbol, security_type=security_type)
    )


def security_id_for(
    tt_symbol: str,
    instrument_type: str | InstrumentType | None = None,
) -> str | None:
    """The ``security_id`` for a tastytrade-native symbol, or ``None`` if it does not resolve."""
    return resolve_security(tt_symbol, instrument_type).security_id


def underlying_security_id(leg_security_id: str) -> str | None:
    """The ``security_id`` of an option leg's underlying; ``None`` for anything else.

    * ``future_option:{ROOT}:{SERIES}:…`` → ``future:{ROOT}:{SERIES}`` — the explicit dated
      contract, never rolled to the active one.
    * ``option:{OPTROOT}:…`` → the underlying's typed ``security_id``: the option root maps to
      its index through the index option roots (``SPXW`` → ``SPX``; an equity is its own root)
      and re-resolves, so ``option:SPXW:…`` → ``index:SPX`` and ``option:AAPL:…`` →
      ``equity:AAPL``.

    A string that is not a ``security_id``, or one of another family, returns ``None``.
    """
    try:
        parsed = parse_security_id(leg_security_id)
    except ValueError:
        return None
    if parsed.family is SecurityIdFamily.FUTURE_OPTION:
        return render_security_id(
            ParsedSecurityId(SecurityIdFamily.FUTURE, parsed.root, series=parsed.series)
        )
    if parsed.family is SecurityIdFamily.OPTION:
        return security_id_for(get_index_underlying(parsed.root) or parsed.root)
    return None


def tt_symbol_for(security_id: str) -> str | None:
    """The tastytrade-native symbol for a ``security_id`` — the reverse of :func:`security_id_for`.

    * ``equity:AAPL`` / ``index:SPX`` → ``AAPL`` / ``SPX``
    * ``option:XSP:2026-07-06:call:755`` → ``XSP   260706C00755000`` (padded OCC)
    * ``future:ES:M6`` → ``/ESM6``; ``future:ES:active`` → ``/ES``
    * ``crypto:BTC-USD`` → ``BTC/USD``

    ``None`` for a ``future_option`` (its tastytrade symbol carries a CME series code the key
    does not hold: it is carried as ``Security.order_symbol``, from the chain), a continuous
    future (no tastytrade spelling), an option whose strike does not fit OCC's 8 digits, or a
    string that is not a canonical ``security_id``. Wire surfaces receive ``security_id``s and
    must never feed them to a symbol resolver.
    """
    try:
        parsed = parse_security_id(security_id)
    except ValueError:
        return None
    family = parsed.family
    if family in (SecurityIdFamily.EQUITY, SecurityIdFamily.INDEX):
        return parsed.root
    if family is SecurityIdFamily.OPTION:
        assert parsed.expiry and parsed.option_type and parsed.strike is not None
        try:
            return build_occ_symbol(
                parsed.root, parsed.expiry, parsed.option_type, parsed.strike
            )
        except ValueError:  # the strike does not fit OCC's 8 digits
            return None
    if family is SecurityIdFamily.FUTURE and parsed.series is not None:
        series = "" if parsed.series == ACTIVE_SERIES else parsed.series
        return f"/{parsed.root}{series}"
    if family is SecurityIdFamily.CRYPTO:
        return parsed.root.replace("-", "/")
    return None


def routing_key(security_id: str) -> str:
    """The stable affinity key for underlying-aware quote-service placement.

    * ``equity:AAPL`` / ``index:SPX`` / ``crypto:BTC-USD`` → ``AAPL`` / ``SPX`` / ``BTC-USD``
    * ``option:SPXW:…`` → ``SPXW`` (the option root, distinct from ``SPX``)
    * ``future:ES:M6`` and ``future_option:ES:M6:…`` → ``ESM6`` (the contract)
    * ``future:ES:active`` and ``future:ES`` → ``ES`` (the product)

    Raises ``ValueError`` for a string that is not a ``security_id``, so a mis-keyed
    identifier surfaces at once rather than silently mis-routing.
    """
    parsed = parse_security_id(security_id)
    if parsed.family in (SecurityIdFamily.FUTURE, SecurityIdFamily.FUTURE_OPTION):
        if parsed.series is None or parsed.series == ACTIVE_SERIES:
            return parsed.root
        return f"{parsed.root}{parsed.series}"
    return parsed.root
