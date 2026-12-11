"""Symbol classes (ported from zts-massive shared/symbol/tests/test_products.py and
test_constants.py)."""

from __future__ import annotations

import pytest

from security_universe import ExpirationSession, SettlementType
from security_universe.symbol_classes import (
    FUTURES_PRODUCTS,
    is_index_symbol,
    KNOWN_INDEXES,
    get_expiration_session,
    get_index_underlying,
    index_option_roots,
    is_index_option,
    is_index_option_root,
    is_known_futures_product,
    is_known_index,
    validate_equity_symbol,
    validate_product_symbol,
)


class TestValidateProductSymbol:
    @pytest.mark.parametrize("bare", ["ES", "NQ", "CL", "VX", "GC"])
    def test_rejects_bare_known_futures_product(self, bare: str) -> None:
        with pytest.raises(ValueError, match=f"Ambiguous symbol {bare!r}"):
            validate_product_symbol(bare)

    @pytest.mark.parametrize("ok", ["/ES", "/NQ", "/VX", "SPY", "AAPL", "SPX", "VIX"])
    def test_accepts_slash_form_equities_and_indexes(self, ok: str) -> None:
        assert validate_product_symbol(ok) == ok

    def test_error_message_includes_suggested_fix(self) -> None:
        with pytest.raises(ValueError, match=r"Use '/ES'"):
            validate_product_symbol("ES")


class TestValidateEquitySymbol:
    @pytest.mark.parametrize("equity", ["AAPL", "SPY", "QQQ", "NVDA", "IWM", "MSFT"])
    def test_accepts_plain_equities_and_etfs(self, equity: str) -> None:
        assert validate_equity_symbol(equity) == equity

    @pytest.mark.parametrize("idx", ["SPX", "VIX", "NDX", "RUT"])
    def test_rejects_known_indexes(self, idx: str) -> None:
        with pytest.raises(ValueError, match=f"Symbol {idx!r} is a known index"):
            validate_equity_symbol(idx)

    @pytest.mark.parametrize("future", ["/ES", "/CL", "/VX", "/NQ"])
    def test_rejects_slashed_futures(self, future: str) -> None:
        with pytest.raises(ValueError, match=f"Symbol {future!r} is a futures product"):
            validate_equity_symbol(future)

    @pytest.mark.parametrize("bare_future", ["ES", "CL", "VX", "NQ"])
    def test_rejects_bare_futures_products(self, bare_future: str) -> None:
        with pytest.raises(ValueError, match="bare futures-product name"):
            validate_equity_symbol(bare_future)


class TestSets:
    def test_sets_are_immutable(self) -> None:
        with pytest.raises(AttributeError):
            FUTURES_PRODUCTS.add("XX")  # type: ignore[attr-defined]
        with pytest.raises(AttributeError):
            KNOWN_INDEXES.add("FOO")  # type: ignore[attr-defined]

    def test_futures_products_are_bare_names(self) -> None:
        assert all(not s.startswith("/") for s in FUTURES_PRODUCTS)

    def test_no_symbol_is_both_index_and_futures_product(self) -> None:
        assert KNOWN_INDEXES.isdisjoint(FUTURES_PRODUCTS)

    @pytest.mark.parametrize(
        "idx",
        [
            "SPX",
            "VIX",
            "NDX",
            "RUT",
            "DJX",
            "XSP",
            "VIX1D",
            "VIX9D",
            "VIX3M",
            "VVIX",
            "SKEW",
            "VXD",
            "OEX",
        ],
    )
    def test_indexes_present(self, idx: str) -> None:
        assert is_known_index(idx)

    @pytest.mark.parametrize(
        "ticker",
        # MOVE is a listed stock; TRIN/DVOL serve an equity on DXLink; the rest are unprobed.
        ["TRIN", "DVOL", "MOVE", "NQX", "MID", "VXN", "SOX", "TICK", "PCC", "S5TH"]
        + ["SPY", "ES", "/ES"],
    )
    def test_not_indexes(self, ticker: str) -> None:
        assert not is_known_index(ticker)
        assert not is_index_symbol(ticker)

    def test_is_known_futures_product(self) -> None:
        assert is_known_futures_product("ES")
        assert is_known_futures_product("VX")
        assert not is_known_futures_product("/ES")
        assert not is_known_futures_product("SPY")
        assert not is_known_futures_product("SPX")

    def test_index_symbol_spellings(self) -> None:
        assert is_index_symbol("$SPX.X")
        assert is_index_symbol("$VIX")
        assert is_index_symbol("SPX")
        assert not is_index_symbol(
            "SPX.X"
        )  # the bare ".X" form is not a tastytrade spelling
        assert not is_index_symbol("AAPL")


class TestIndexOptionRoots:
    def test_spx_monthly_and_weekly(self) -> None:
        spx, spxw = index_option_roots()["SPX"], index_option_roots()["SPXW"]
        assert (spx.underlying, spx.expiration_session) == ("SPX", ExpirationSession.AM)
        assert (spxw.underlying, spxw.expiration_session) == (
            "SPX",
            ExpirationSession.PM,
        )
        assert "Monthly" in spx.description and "Weekly" in spxw.description
        assert spx.settlement_type is SettlementType.CASH

    def test_table_is_read_only(self) -> None:
        with pytest.raises(TypeError):
            index_option_roots()["XYZ"] = index_option_roots()["SPX"]  # type: ignore[index]

    def test_every_underlying_is_a_known_index(self) -> None:
        """The option-root table and the index set must agree, or an index option's
        underlying resolves to ``equity:*``."""
        assert {r.underlying for r in index_option_roots().values()} <= KNOWN_INDEXES

    @pytest.mark.parametrize(
        ("root", "underlying"),
        [("SPXW", "SPX"), ("VIX", "VIX"), ("NDXP", "NDX"), ("AAPL", None)],
    )
    def test_get_index_underlying(self, root: str, underlying: str | None) -> None:
        assert get_index_underlying(root) == underlying

    @pytest.mark.parametrize(
        ("root", "session"),
        [
            ("SPX", ExpirationSession.AM),
            ("NDX", ExpirationSession.AM),
            ("VIX", ExpirationSession.AM),
            ("VIXW", ExpirationSession.AM),
            ("SPXW", ExpirationSession.PM),
            ("NDXP", ExpirationSession.PM),
            ("XSP", ExpirationSession.PM),
            (
                "AAPL",
                ExpirationSession.PM,
            ),  # outside the table: equity options expire PM
        ],
    )
    def test_get_expiration_session(
        self, root: str, session: ExpirationSession
    ) -> None:
        assert get_expiration_session(root) is session

    def test_is_index_option_root(self) -> None:
        assert is_index_option_root("SPXW")
        assert not is_index_option_root("AAPL")


class TestIsIndexOption:
    def test_by_root_symbol(self) -> None:
        assert is_index_option(root_symbol="SPXW") is True
        assert is_index_option(root_symbol="SPX") is True
        assert is_index_option(root_symbol="AAPL") is False

    def test_by_underlying(self) -> None:
        assert is_index_option(underlying_symbol="SPX") is True
        assert is_index_option(underlying_symbol="$SPX.X") is True
        assert is_index_option(underlying_symbol="$VIX") is True
        assert is_index_option(underlying_symbol="AAPL") is False

    def test_root_takes_precedence(self) -> None:
        assert is_index_option(underlying_symbol="AAPL", root_symbol="SPXW") is True

    def test_none_values(self) -> None:
        assert is_index_option() is False
        assert is_index_option(underlying_symbol=None) is False
