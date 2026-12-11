"""security_id identity at the broker edge (ported from zts-massive
shared/symbol/tests/test_security_id_identity.py and the pure part of
test_watchlist_classification.py).

Every family the platform trades must resolve to a stable, non-None ``security_id`` and
round-trip back to its tastytrade symbol: once ``security_id`` is the key, a wrong id is a
wrong key everywhere at once.
"""

from __future__ import annotations

import pytest

from security_universe import to_tt
from security_universe.detection import InstrumentType
from security_universe.identity import (
    resolve_security,
    routing_key,
    security_id_for,
    tt_symbol_for,
    underlying_security_id,
)
from security_universe.symbol_classes import KNOWN_INDEXES

# (tt_symbol, instrument_type hint, expected security_id). Options and future options
# self-detect, so their hint is None.
BATTERY: list[tuple[str, InstrumentType | None, str]] = [
    ("AAPL", InstrumentType.EQUITY, "equity:AAPL"),
    ("SPY", InstrumentType.EQUITY, "equity:SPY"),
    ("QQQ", InstrumentType.EQUITY, "equity:QQQ"),
    ("SPX", InstrumentType.INDEX, "index:SPX"),
    ("XSP", InstrumentType.INDEX, "index:XSP"),
    ("VIX", InstrumentType.INDEX, "index:VIX"),
    ("/ES", InstrumentType.FUTURE, "future:ES:active"),
    ("/ESM6", InstrumentType.FUTURE, "future:ES:M6"),
    ("/VX", InstrumentType.FUTURE, "future:VX:active"),
    ("AAPL  260117C00150000", None, "option:AAPL:2026-01-17:call:150"),
    ("SPXW  260203P06810000", None, "option:SPXW:2026-02-03:put:6810"),
    ("SPY   260117C00505000", None, "option:SPY:2026-01-17:call:505"),
    ("./ESU6 E1CN6 260701C6325", None, "future_option:ES:U6:2026-07-01:call:6325"),
]


@pytest.mark.parametrize("tt_symbol, hint, expected_id", BATTERY)
def test_security_id_is_stable_and_non_none(
    tt_symbol: str, hint: InstrumentType | None, expected_id: str
) -> None:
    assert security_id_for(tt_symbol, hint) == expected_id


@pytest.mark.parametrize("tt_symbol, hint, expected_id", BATTERY)
def test_round_trips_to_tt(
    tt_symbol: str, hint: InstrumentType | None, expected_id: str
) -> None:
    sec = resolve_security(tt_symbol, hint)
    assert sec.security_id is not None
    assert to_tt(sec) == tt_symbol


def test_string_hint_from_a_tt_payload_is_accepted() -> None:
    assert security_id_for("SPX", "Index") == "index:SPX"
    assert security_id_for("AAPL", "Equity") == "equity:AAPL"


@pytest.mark.parametrize("ticker", sorted(KNOWN_INDEXES))
def test_every_known_index_resolves_to_the_index_family_without_a_hint(
    ticker: str,
) -> None:
    """Hint-less callers (a watchlist's active set) depend on KNOWN_INDEXES alone."""
    assert security_id_for(ticker) == f"index:{ticker}"


def test_tickers_outside_known_indexes_resolve_as_equities() -> None:
    # TRIN/DVOL serve an equity on DXLink; MOVE is a listed stock.
    for ticker in ("TRIN", "DVOL", "MOVE"):
        assert security_id_for(ticker) == f"equity:{ticker}"


class TestTtSymbolFor:
    @pytest.mark.parametrize(
        ("security_id", "tt_symbol"),
        [
            ("option:XSP:2026-07-06:call:755", "XSP   260706C00755000"),
            ("option:SPXW:2026-07-06:put:7400", "SPXW  260706P07400000"),
            ("option:XSP:2026-07-06:call:732.5", "XSP   260706C00732500"),
            ("equity:SPY", "SPY"),
            ("index:SPX", "SPX"),
            ("future:ES:M6", "/ESM6"),
            ("future:ES:active", "/ES"),
            ("crypto:BTC-USD", "BTC/USD"),
        ],
    )
    def test_round_trips(self, security_id: str, tt_symbol: str) -> None:
        assert tt_symbol_for(security_id) == tt_symbol
        assert security_id_for(tt_symbol) == security_id

    def test_future_option_is_not_reconstructable(self) -> None:
        assert tt_symbol_for("future_option:ES:M6:2026-06-15:put:7355") is None

    def test_continuous_future_has_no_tt_symbol(self) -> None:
        assert tt_symbol_for("future:ES") is None

    def test_strike_beyond_occs_eight_digits_returns_none(self) -> None:
        # A valid option security_id whose strike (100,000) does not fit 8 digits of
        # thousandths: no OCC spelling, so None rather than an exception.
        assert tt_symbol_for("option:SPX:2026-07-06:call:100000") is None

    @pytest.mark.parametrize(
        "bad",
        [
            "option:XSP:garbage:call:755",
            "option:XSP:2026-07-06:straddle:755",
            "option:XSP:2026-07-06:call:755.0",
            "bogus:XYZ",
            "",
            "option:XSP",
        ],
    )
    def test_malformed_returns_none(self, bad: str) -> None:
        assert tt_symbol_for(bad) is None


class TestUnderlyingSecurityId:
    @pytest.mark.parametrize(
        ("leg", "underlying"),
        [
            ("option:SPXW:2026-02-03:put:6810", "index:SPX"),
            ("option:XSP:2026-07-06:call:755", "index:XSP"),
            ("option:AAPL:2026-01-17:call:150", "equity:AAPL"),
            ("future_option:ES:U6:2026-07-01:call:6325", "future:ES:U6"),
        ],
    )
    def test_option_legs(self, leg: str, underlying: str) -> None:
        assert underlying_security_id(leg) == underlying

    @pytest.mark.parametrize("other", ["equity:AAPL", "future:ES:M6", "AAPL", ""])
    def test_non_option_returns_none(self, other: str) -> None:
        assert underlying_security_id(other) is None


class TestRoutingKey:
    @pytest.mark.parametrize(
        ("security_id", "key"),
        [
            ("equity:AAPL", "AAPL"),
            ("index:SPX", "SPX"),
            ("option:AAPL:2026-01-17:call:150", "AAPL"),
            ("option:SPXW:2026-02-03:put:6810", "SPXW"),
            ("future:ES:M6", "ESM6"),
            ("future:ES:active", "ES"),
            ("future:ES", "ES"),
            ("future_option:ES:M6:2026-06-15:put:7355", "ESM6"),
            ("crypto:BTC-USD", "BTC-USD"),
        ],
    )
    def test_keys(self, security_id: str, key: str) -> None:
        assert routing_key(security_id) == key

    @pytest.mark.parametrize("bad", ["bogus:XYZ", "AAPL", ""])
    def test_unknown_raises(self, bad: str) -> None:
        with pytest.raises(ValueError):
            routing_key(bad)
