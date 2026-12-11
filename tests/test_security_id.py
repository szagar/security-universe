"""The security_id grammar: parse_security_id / render_security_id."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from security_universe import (
    OptionType,
    ParsedSecurityId,
    Security,
    SecurityIdFamily,
    SecurityType,
    parse_security_id,
    render_security_id,
)
from security_universe.resolvers import ResolverChain

F = SecurityIdFamily


@pytest.mark.parametrize(
    ("security_id", "expected"),
    [
        ("equity:AAPL", ParsedSecurityId(F.EQUITY, "AAPL")),
        ("equity:BRK/B", ParsedSecurityId(F.EQUITY, "BRK/B")),
        ("index:SPX", ParsedSecurityId(F.INDEX, "SPX")),
        ("future:ES:M6", ParsedSecurityId(F.FUTURE, "ES", series="M6")),
        ("future:6E:Z25", ParsedSecurityId(F.FUTURE, "6E", series="Z25")),
        ("future:ES:active", ParsedSecurityId(F.FUTURE, "ES", series="active")),
        ("future:ES", ParsedSecurityId(F.FUTURE, "ES")),
        (
            "option:SPXW:2026-11-20:call:6800",
            ParsedSecurityId(
                F.OPTION,
                "SPXW",
                expiry=date(2026, 11, 20),
                option_type=OptionType.CALL,
                strike_milli=6_800_000,
            ),
        ),
        (
            "option:XSP:2026-07-06:put:732.5",
            ParsedSecurityId(
                F.OPTION,
                "XSP",
                expiry=date(2026, 7, 6),
                option_type=OptionType.PUT,
                strike_milli=732_500,
            ),
        ),
        (
            "future_option:ES:U6:2026-07-01:call:6325",
            ParsedSecurityId(
                F.FUTURE_OPTION,
                "ES",
                series="U6",
                expiry=date(2026, 7, 1),
                option_type=OptionType.CALL,
                strike_milli=6_325_000,
            ),
        ),
        ("crypto:BTC-USD", ParsedSecurityId(F.CRYPTO, "BTC-USD")),
        ("crypto:BTC", ParsedSecurityId(F.CRYPTO, "BTC")),
    ],
)
def test_parse_and_render_round_trip(
    security_id: str, expected: ParsedSecurityId
) -> None:
    parsed = parse_security_id(security_id)
    assert parsed == expected
    assert render_security_id(parsed) == security_id


def test_strike_is_exact_decimal() -> None:
    parsed = parse_security_id("option:ABC:2026-06-19:call:0.125")
    assert parsed.strike_milli == 125
    assert parsed.strike == Decimal("0.125")
    assert parse_security_id("equity:AAPL").strike is None


def test_is_option() -> None:
    assert parse_security_id("future_option:ES:U6:2026-07-01:call:6325").is_option
    assert not parse_security_id("future:ES:U6").is_option


@pytest.mark.parametrize(
    "symbol, security_type",
    [
        ("AAPL", SecurityType.STOCK),
        ("SPX", SecurityType.INDEX),
        ("/ESM6", SecurityType.FUTURE),
        ("/ES", SecurityType.FUTURE),
        ("@ES", SecurityType.FUTURE),
        ("SPXW  260203P06810000", SecurityType.OPTION),
        ("SPY   260117C00072500", SecurityType.OPTION),
        ("./ESU6 E1CN6 260701C6325", SecurityType.FUTURE_OPTION),
        ("./MESU5EXQ5  250829P6430", SecurityType.FUTURE_OPTION),
        ("BTC/USD", SecurityType.CRYPTO),
        ("BTC", SecurityType.CRYPTO),
    ],
)
def test_every_resolver_output_parses_and_re_renders(
    symbol: str, security_type: SecurityType
) -> None:
    """The resolvers write security_ids; the grammar must read back every one they write."""
    security_id = (
        ResolverChain.default()
        .resolve(Security(symbol=symbol, security_type=security_type))
        .security_id
    )
    assert security_id is not None
    assert render_security_id(parse_security_id(security_id)) == security_id


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "AAPL",  # no family
        "stock:AAPL",  # unknown family
        "equity:",
        "equity:aapl",  # not canonical: roots are upper-case
        "equity:AAPL:extra",
        "future:ES:",
        "future:ES:M",
        "future:ES:A6",  # A is not a month code
        "option:SPXW",
        "option:SPXW:2026-11-20:call",
        "option:SPXW:garbage:call:6800",
        "option:SPXW:20261120:call:6800",  # not ISO-dashed
        "option:SPXW:2026-02-30:call:6800",  # no such day
        "option:SPXW:2026-11-20:straddle:6800",
        "option:SPXW:2026-11-20:CALL:6800",
        "option:SPXW:2026-11-20:call:6800.0",  # not canonical
        "option:SPXW:2026-11-20:call:06800",  # not canonical
        "option:SPXW:2026-11-20:call:-5",
        "option:SPXW:2026-11-20:call:1e3",
        "option:SPXW:2026-11-20:call:0.0001",  # finer than a thousandth
        "option:TOOLONGROOT:2026-11-20:call:6800",
        "future_option:ES:active:2026-07-01:call:6325",  # a future option's series is dated
        "future_option:ES:2026-07-01:call:6325",
        "crypto:BTC/USD",
    ],
)
def test_parse_rejects_malformed_or_non_canonical(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_security_id(bad)


def test_render_refuses_an_option_without_its_contract_parts() -> None:
    with pytest.raises(ValueError, match="expiry"):
        render_security_id(ParsedSecurityId(F.OPTION, "SPXW"))
    with pytest.raises(ValueError, match="series"):
        render_security_id(
            ParsedSecurityId(
                F.FUTURE_OPTION,
                "ES",
                expiry=date(2026, 7, 1),
                option_type=OptionType.CALL,
                strike_milli=6_325_000,
            )
        )
