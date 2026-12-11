"""The ``security_id`` grammar — parse and render the platform's contract key.

A ``security_id`` is the one key a quote, a demand request, the tape, a decision-time read
and an order leg carry. Its forms (the resolvers in ``security_universe.resolvers`` produce
them; this module reads them back)::

    equity:{TICKER}                                         equity:AAPL
    index:{TICKER}                                          index:SPX
    future:{ROOT}:{MONTH}{YEAR}                             future:ES:M6
    future:{ROOT}:active                                    future:ES:active
    future:{ROOT}                                           future:ES        (continuous)
    option:{ROOT}:{YYYY-MM-DD}:{call|put}:{STRIKE}          option:SPXW:2026-11-20:call:6800
    future_option:{ROOT}:{SERIES}:{YYYY-MM-DD}:{call|put}:{STRIKE}
                                                            future_option:ES:U6:2026-07-01:call:6325
    crypto:{BASE}-{QUOTE}                                   crypto:BTC-USD

``ROOT`` of an option is the OCC option root (``SPXW``, not the underlying ``SPX``); of a
future option it is the futures product root (``ES``) and ``SERIES`` the dated contract
(``U6``). ``STRIKE`` is written in dollars at its shortest exact form (``6800``, ``72.5``)
and read as an exact ``Decimal``, never a float. An option's strike is whole thousandths
(``strike_milli``, what OCC carries); a futures option's can be finer (``/6J``'s
``0.006775``), so only the ``option`` family enforces thousandths.

:func:`parse_security_id` is strict: it accepts only the canonical spelling, so
``render_security_id(parse_security_id(s)) == s`` for every ``s`` it accepts.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from security_universe.models import OptionType
from security_universe.occ import OPTION_ROOT_RE, strike_to_milli
from security_universe.resolvers.crypto import crypto_security_id
from security_universe.resolvers.equity import equity_security_id
from security_universe.resolvers.future import (
    FUTURE_ROOT_RE,
    FUTURE_SERIES_RE,
    future_active_security_id,
    future_continuous_security_id,
    future_security_id,
)
from security_universe.resolvers.future_option import future_option_security_id
from security_universe.resolvers.index import index_security_id
from security_universe.resolvers.occ import option_security_id

ACTIVE_SERIES = "active"

# Matched with ``fullmatch``.
_TICKER_RE = re.compile(r"[^\s:]+")
_CRYPTO_RE = re.compile(r"[A-Z0-9]+(?:-[A-Z0-9]+)?")
_EXPIRY_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_STRIKE_RE = re.compile(r"\d+(?:\.\d+)?")


class SecurityIdFamily(StrEnum):
    """The ``security_id`` prefix. ``EQUITY`` covers both ``SecurityType.STOCK`` and ``ETF``."""

    EQUITY = "equity"
    INDEX = "index"
    FUTURE = "future"
    OPTION = "option"
    FUTURE_OPTION = "future_option"
    CRYPTO = "crypto"


@dataclass(frozen=True)
class ParsedSecurityId:
    """The parts of a ``security_id``.

    * ``root`` — the ticker (equity, index), the futures root (future, future option), the
      OCC option root (option), or the ``BASE-QUOTE`` pair (crypto).
    * ``series`` — futures only: the dated contract (``M6``), ``active``, or ``None`` for a
      continuous series; future options: the dated contract (``U6``). ``None`` otherwise.
    * ``expiry``, ``option_type``, ``strike`` — options and future options only. ``strike``
      is exact; :attr:`strike_milli` is its value in whole thousandths.
    """

    family: SecurityIdFamily
    root: str
    series: str | None = None
    expiry: date | None = None
    option_type: OptionType | None = None
    strike: Decimal | None = None

    @property
    def strike_milli(self) -> int | None:
        """The strike in whole thousandths of a dollar, or ``None`` without a strike.

        Raises ``ValueError`` when the strike is finer than a thousandth — possible only
        for a futures option (``future_option:6J:U5:2025-09-05:put:0.006775``).
        """
        if self.strike is None:
            return None
        return strike_to_milli(self.strike)

    @property
    def is_option(self) -> bool:
        return self.family in (SecurityIdFamily.OPTION, SecurityIdFamily.FUTURE_OPTION)


def parse_security_id(security_id: str) -> ParsedSecurityId:
    """Parse a canonical ``security_id`` into its parts.

    Raises ``ValueError`` when the family is unknown, a part is missing or malformed, or the
    spelling is not canonical (lower-case root, ``755.0`` for ``755``, a non-ISO date, ...).
    """
    family_text, _, rest = security_id.partition(":")
    try:
        family = SecurityIdFamily(family_text)
    except ValueError:
        raise ValueError(f"Unknown security_id family: {security_id!r}") from None
    fields = rest.split(":")
    parsed = _PARSERS[family](security_id, fields)
    if render_security_id(parsed) != security_id:
        raise ValueError(f"Not a canonical security_id: {security_id!r}")
    return parsed


def render_security_id(parsed: ParsedSecurityId) -> str:
    """Render the canonical ``security_id`` for ``parsed``.

    Raises ``ValueError`` when a part its family needs is missing.
    """
    family = parsed.family
    if family is SecurityIdFamily.EQUITY:
        return equity_security_id(parsed.root)
    if family is SecurityIdFamily.INDEX:
        return index_security_id(parsed.root)
    if family is SecurityIdFamily.CRYPTO:
        base, _, quote = parsed.root.partition("-")
        return crypto_security_id(base, quote or None)
    if family is SecurityIdFamily.FUTURE:
        if parsed.series is None:
            return future_continuous_security_id(parsed.root)
        if parsed.series == ACTIVE_SERIES:
            return future_active_security_id(parsed.root)
        return future_security_id(parsed.root, parsed.series[:1], parsed.series[1:])

    if parsed.expiry is None or parsed.option_type is None or parsed.strike is None:
        raise ValueError(
            f"{family} security_id needs expiry, option_type and strike: {parsed!r}"
        )
    if family is SecurityIdFamily.OPTION:
        return option_security_id(
            parsed.root, parsed.expiry, parsed.option_type, parsed.strike
        )
    if parsed.series is None:
        raise ValueError(f"future_option security_id needs a series: {parsed!r}")
    return future_option_security_id(
        parsed.root, parsed.series, parsed.expiry, parsed.option_type, parsed.strike
    )


def _fail(security_id: str, what: str) -> ValueError:
    return ValueError(f"Malformed security_id {security_id!r}: {what}")


def _expect(security_id: str, fields: list[str], count: int) -> None:
    if len(fields) != count:
        raise _fail(
            security_id, f"expected {count} part(s) after the family, got {len(fields)}"
        )


def _match(security_id: str, pattern: re.Pattern[str], text: str, what: str) -> str:
    if not pattern.fullmatch(text):
        raise _fail(security_id, f"bad {what} {text!r}")
    return text


def _parse_contract_tail(
    security_id: str, expiry_text: str, right_text: str, strike_text: str
) -> tuple[date, OptionType, Decimal]:
    _match(security_id, _EXPIRY_RE, expiry_text, "expiry")
    try:
        expiry = date.fromisoformat(expiry_text)
    except ValueError:
        raise _fail(security_id, f"bad expiry {expiry_text!r}") from None
    try:
        option_type = OptionType(right_text)
    except ValueError:
        raise _fail(security_id, f"bad right {right_text!r}") from None
    _match(security_id, _STRIKE_RE, strike_text, "strike")
    return expiry, option_type, Decimal(strike_text)


_Parser = Callable[[str, list[str]], ParsedSecurityId]


def _parse_ticker(family: SecurityIdFamily) -> _Parser:
    def parse(security_id: str, fields: list[str]) -> ParsedSecurityId:
        _expect(security_id, fields, 1)
        return ParsedSecurityId(
            family, _match(security_id, _TICKER_RE, fields[0], "ticker")
        )

    return parse


def _parse_crypto(security_id: str, fields: list[str]) -> ParsedSecurityId:
    _expect(security_id, fields, 1)
    return ParsedSecurityId(
        SecurityIdFamily.CRYPTO, _match(security_id, _CRYPTO_RE, fields[0], "pair")
    )


def _parse_future(security_id: str, fields: list[str]) -> ParsedSecurityId:
    if len(fields) not in (1, 2):
        raise _fail(
            security_id, f"expected 1 or 2 parts after the family, got {len(fields)}"
        )
    root = _match(security_id, FUTURE_ROOT_RE, fields[0], "futures root")
    series = fields[1] if len(fields) == 2 else None
    if series is not None and series != ACTIVE_SERIES:
        _match(security_id, FUTURE_SERIES_RE, series, "series")
    return ParsedSecurityId(SecurityIdFamily.FUTURE, root, series=series)


def _parse_option(security_id: str, fields: list[str]) -> ParsedSecurityId:
    _expect(security_id, fields, 4)
    root = _match(security_id, OPTION_ROOT_RE, fields[0], "option root")
    expiry, option_type, strike = _parse_contract_tail(security_id, *fields[1:])
    try:
        strike_to_milli(
            strike
        )  # an option's strike is whole thousandths (OCC's 8 digits)
    except ValueError:
        raise _fail(
            security_id, f"option strike {strike} is not whole thousandths"
        ) from None
    return ParsedSecurityId(
        SecurityIdFamily.OPTION,
        root,
        expiry=expiry,
        option_type=option_type,
        strike=strike,
    )


def _parse_future_option(security_id: str, fields: list[str]) -> ParsedSecurityId:
    _expect(security_id, fields, 5)
    root = _match(security_id, FUTURE_ROOT_RE, fields[0], "futures root")
    series = _match(security_id, FUTURE_SERIES_RE, fields[1], "series")
    expiry, option_type, strike = _parse_contract_tail(security_id, *fields[2:])
    return ParsedSecurityId(
        SecurityIdFamily.FUTURE_OPTION,
        root,
        series=series,
        expiry=expiry,
        option_type=option_type,
        strike=strike,
    )


_PARSERS: dict[SecurityIdFamily, _Parser] = {
    SecurityIdFamily.EQUITY: _parse_ticker(SecurityIdFamily.EQUITY),
    SecurityIdFamily.INDEX: _parse_ticker(SecurityIdFamily.INDEX),
    SecurityIdFamily.FUTURE: _parse_future,
    SecurityIdFamily.OPTION: _parse_option,
    SecurityIdFamily.FUTURE_OPTION: _parse_future_option,
    SecurityIdFamily.CRYPTO: _parse_crypto,
}
