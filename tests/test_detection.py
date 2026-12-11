"""Instrument-type detection (ported from zts-massive shared/symbol/tests/test_detection.py)."""

from __future__ import annotations

import pytest

from security_universe.detection import (
    InstrumentType,
    detect_instrument_type,
    is_cryptocurrency,
    is_equity,
    is_equity_option,
    is_future,
    is_future_option,
    is_futures_contract,
    is_futures_root,
    is_index,
    looks_like_occ_option,
)
from security_universe.symbol_classes import KNOWN_INDEXES


class TestLooksLikeOCCOption:
    def test_valid_occ_call(self) -> None:
        assert looks_like_occ_option("AAPL  250117C00150000") is True

    def test_valid_occ_put(self) -> None:
        assert looks_like_occ_option("SPY   250321P00500000") is True

    def test_too_short(self) -> None:
        assert looks_like_occ_option("AAPL") is False
        assert looks_like_occ_option("AAPL250117C") is False

    def test_does_not_end_with_digit(self) -> None:
        assert looks_like_occ_option("AAPL  250117C0015000X") is False

    def test_no_call_or_put(self) -> None:
        assert looks_like_occ_option("XYZ   2501170015000") is False


class TestDetectInstrumentType:
    def test_equity(self) -> None:
        assert detect_instrument_type("AAPL") is InstrumentType.EQUITY
        assert detect_instrument_type("BRK/A") is InstrumentType.EQUITY
        assert detect_instrument_type("GOOGL") is InstrumentType.EQUITY

    def test_equity_option(self) -> None:
        assert (
            detect_instrument_type("AAPL  250117C00150000")
            is InstrumentType.EQUITY_OPTION
        )
        assert (
            detect_instrument_type("SPY   250321P00500000")
            is InstrumentType.EQUITY_OPTION
        )

    def test_future(self) -> None:
        assert detect_instrument_type("/ESZ4") is InstrumentType.FUTURE
        assert detect_instrument_type("/CLZ4") is InstrumentType.FUTURE
        assert detect_instrument_type("/6AM25") is InstrumentType.FUTURE

    def test_future_option(self) -> None:
        assert (
            detect_instrument_type("./ESZ4 EW4A4 241220C6000")
            is InstrumentType.FUTURE_OPTION
        )

    def test_cryptocurrency(self) -> None:
        assert detect_instrument_type("BTC/USD") is InstrumentType.CRYPTOCURRENCY
        assert detect_instrument_type("ETH/USD") is InstrumentType.CRYPTOCURRENCY

    def test_index_with_dollar(self) -> None:
        assert detect_instrument_type("$SPX.X") is InstrumentType.INDEX
        assert detect_instrument_type("$VIX.X") is InstrumentType.INDEX
        assert detect_instrument_type("$NDX") is InstrumentType.INDEX

    def test_index_without_dollar(self) -> None:
        assert detect_instrument_type("SPX") is InstrumentType.INDEX
        assert detect_instrument_type("VIX") is InstrumentType.INDEX

    @pytest.mark.parametrize("ticker", sorted(KNOWN_INDEXES))
    def test_every_known_index_detects_as_index(self, ticker: str) -> None:
        """KNOWN_INDEXES is the only gate for a bare ticker.

        Regression (zts-massive, to 2026-08-01): VIX1D, VIX9D, VIX3M, VVIX, SKEW and VXD sat
        on the watchlist but outside the detection gate, resolved to ``equity:*``, and their
        quote hashes stayed empty — indexes are book-less, so a Quote alone carries no price.
        """
        assert detect_instrument_type(ticker) is InstrumentType.INDEX

    @pytest.mark.parametrize(
        "ticker",
        ["TRIN", "DVOL", "MOVE", "NQX", "MID", "VXN", "SOX", "TICK", "PCC", "S5TH"],
    )
    def test_tickers_outside_known_indexes_stay_equity(self, ticker: str) -> None:
        """TRIN/DVOL: the feed serves an equity (probe 2026-08-01); MOVE: a listed stock;
        the rest: no probe shows an index under the bare ticker."""
        assert detect_instrument_type(ticker) is InstrumentType.EQUITY

    def test_valid_hint_wins(self) -> None:
        assert (
            detect_instrument_type("AAPL", hint="Equity Option")
            is InstrumentType.EQUITY_OPTION
        )
        assert (
            detect_instrument_type("SPX", hint=InstrumentType.EQUITY)
            is InstrumentType.EQUITY
        )

    def test_invalid_hint_is_ignored(self) -> None:
        assert (
            detect_instrument_type("AAPL", hint="InvalidType") is InstrumentType.EQUITY
        )


class TestPredicates:
    def test_is_equity(self) -> None:
        assert is_equity("AAPL") is True
        assert is_equity("/ESZ4") is False

    def test_is_equity_option(self) -> None:
        assert is_equity_option("AAPL  250117C00150000") is True
        assert is_equity_option("AAPL") is False

    def test_is_future(self) -> None:
        assert is_future("/ESZ4") is True
        assert is_future("/CLZ4") is True
        assert is_future("AAPL") is False

    def test_is_future_option(self) -> None:
        assert is_future_option("./ESZ4 EW4A4 241220C6000") is True
        assert is_future_option("/ESZ4") is False

    def test_is_cryptocurrency(self) -> None:
        assert is_cryptocurrency("BTC/USD") is True
        assert is_cryptocurrency("ETH/USD") is True
        assert is_cryptocurrency("AAPL") is False

    def test_is_index(self) -> None:
        assert is_index("$SPX.X") is True
        assert is_index("SPX") is True
        assert is_index("AAPL") is False


class TestFuturesRootAndContract:
    @pytest.mark.parametrize(
        "root", ["/ES", "/NQ", "/CL", "/GC", "/6E", "/ZB", "/RTY", "/MES"]
    )
    def test_roots(self, root: str) -> None:
        assert is_futures_root(root) is True
        assert is_futures_contract(root) is False

    @pytest.mark.parametrize(
        "contract",
        ["/ESM6", "/NQH5", "/CLZ4", "/GCJ5", "/6EZ25", "/ZBM26"]
        + [f"/ES{month}6" for month in "FGHJKMNQUVXZ"],
    )
    def test_contracts(self, contract: str) -> None:
        assert is_futures_contract(contract) is True
        assert is_futures_root(contract) is False

    @pytest.mark.parametrize("symbol", ["SPY", "AAPL", "GOOGL", "ESM6"])
    def test_equities_are_neither(self, symbol: str) -> None:
        assert is_futures_root(symbol) is False
        assert is_futures_contract(symbol) is False

    def test_future_option_is_neither(self) -> None:
        assert is_futures_root("./ESM6 EW4M6 250620C6000") is False
        assert is_futures_contract("./ESM6 EW4M6 250620C6000") is False
