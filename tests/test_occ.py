"""The OCC grammar: build and parse (ported from zts-massive shared/symbol/tests/test_occ.py)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from security_universe import OptionType
from security_universe.occ import (
    build_occ_symbol,
    option_type_of,
    parse_occ_symbol,
    strike_to_milli,
)


class TestBuildOCCSymbol:
    def test_basic_call(self) -> None:
        assert (
            build_occ_symbol("AAPL", date(2025, 1, 17), "C", 150)
            == "AAPL  250117C00150000"
        )

    def test_basic_put(self) -> None:
        assert (
            build_occ_symbol("SPY", date(2025, 3, 21), "P", 500)
            == "SPY   250321P00500000"
        )

    def test_fractional_strike(self) -> None:
        assert (
            build_occ_symbol("AAPL", date(2025, 1, 17), "C", Decimal("150.50"))
            == "AAPL  250117C00150500"
        )

    def test_large_strike(self) -> None:
        assert (
            build_occ_symbol("SPX", date(2026, 1, 2), "C", 6890)
            == "SPX   260102C06890000"
        )

    def test_weekly_root_is_the_callers(self) -> None:
        # The root is the OCC option root; SPXW is passed, never derived from SPX.
        assert (
            build_occ_symbol("SPXW", date(2026, 2, 3), "P", 6810)
            == "SPXW  260203P06810000"
        )

    @pytest.mark.parametrize("right", ["CALL", "call", "c", OptionType.CALL])
    def test_call_spellings(self, right: str | OptionType) -> None:
        assert (
            build_occ_symbol("AAPL", date(2025, 1, 17), right, 150)
            == "AAPL  250117C00150000"
        )

    @pytest.mark.parametrize("right", ["PUT", "put", "p", OptionType.PUT])
    def test_put_spellings(self, right: str | OptionType) -> None:
        assert (
            build_occ_symbol("AAPL", date(2025, 1, 17), right, 150)
            == "AAPL  250117P00150000"
        )

    def test_lowercase_root_is_normalized(self) -> None:
        assert (
            build_occ_symbol("aapl", date(2025, 1, 17), "C", 150)
            == "AAPL  250117C00150000"
        )

    def test_invalid_option_type(self) -> None:
        with pytest.raises(ValueError, match="Invalid option type"):
            build_occ_symbol("AAPL", date(2025, 1, 17), "X", 150)

    def test_short_root_padded_to_six(self) -> None:
        result = build_occ_symbol("A", date(2025, 1, 17), "C", 100)
        assert result == "A     250117C00100000"
        assert len(result) == 21

    def test_float_strike_is_refused(self) -> None:
        # 0.29 * 1000 is 289.99999999999997 as a float; the strike never passes through one.
        with pytest.raises(TypeError):
            build_occ_symbol("AAPL", date(2025, 1, 17), "C", 0.29)  # type: ignore[arg-type]

    def test_sub_milli_strike_is_refused(self) -> None:
        with pytest.raises(ValueError, match="thousandths"):
            build_occ_symbol("AAPL", date(2025, 1, 17), "C", Decimal("150.0005"))

    def test_strike_over_eight_digits_is_refused(self) -> None:
        with pytest.raises(ValueError, match="8 digits"):
            build_occ_symbol("AAPL", date(2025, 1, 17), "C", 100_000)

    @pytest.mark.parametrize("root", ["", "TOOLONG", "1ABC", "AB CD"])
    def test_invalid_root_is_refused(self, root: str) -> None:
        with pytest.raises(ValueError, match="option root"):
            build_occ_symbol(root, date(2025, 1, 17), "C", 100)


class TestParseOCCSymbol:
    def test_basic_call(self) -> None:
        result = parse_occ_symbol("AAPL  250117C00150000")
        assert result.option_root == "AAPL"
        assert result.expiry == date(2025, 1, 17)
        assert result.option_type is OptionType.CALL
        assert result.strike_milli == 150_000
        assert result.strike == Decimal("150")

    def test_basic_put(self) -> None:
        result = parse_occ_symbol("SPY   250321P00500000")
        assert result.option_root == "SPY"
        assert result.option_type is OptionType.PUT
        assert result.strike == Decimal("500")

    def test_fractional_strike(self) -> None:
        result = parse_occ_symbol("AAPL  250117C00150500")
        assert result.strike_milli == 150_500
        assert result.strike == Decimal("150.5")

    def test_unpadded_symbol(self) -> None:
        result = parse_occ_symbol("AAPL250117C00150000")
        assert result.option_root == "AAPL"
        assert result.strike == Decimal("150")

    def test_normalizes_spaces_and_case(self) -> None:
        parsed = parse_occ_symbol(" spxw 260619 c06100000 ")
        assert parsed.option_root == "SPXW"
        assert parsed.expiry == date(2026, 6, 19)
        assert parsed.option_type is OptionType.CALL
        assert parsed.strike == Decimal("6100")

    def test_rejects_non_occ_symbol(self) -> None:
        with pytest.raises(ValueError, match="Invalid OCC option symbol"):
            parse_occ_symbol("SPX-2026-06-19-C-6100")

    def test_rejects_letters_in_strike(self) -> None:
        with pytest.raises(ValueError, match="Invalid OCC option symbol"):
            parse_occ_symbol("AAPL  250117XABCDEFGH")

    def test_rejects_impossible_date(self) -> None:
        with pytest.raises(ValueError, match="expiry"):
            parse_occ_symbol("AAPL  251332C00150000")  # month 13


class TestRoundTrip:
    @pytest.mark.parametrize(
        ("root", "expiry", "right", "strike"),
        [
            ("AAPL", date(2025, 1, 17), OptionType.CALL, Decimal("150")),
            ("AAPL", date(2025, 1, 17), OptionType.PUT, Decimal("150.75")),
            ("SPX", date(2026, 1, 2), OptionType.CALL, Decimal("6890")),
            ("XSP", date(2026, 7, 6), OptionType.CALL, Decimal("732.5")),
            ("ABC", date(2026, 6, 19), OptionType.PUT, Decimal("0.125")),
        ],
    )
    def test_build_then_parse(
        self, root: str, expiry: date, right: OptionType, strike: Decimal
    ) -> None:
        parsed = parse_occ_symbol(build_occ_symbol(root, expiry, right, strike))
        assert (parsed.option_root, parsed.expiry, parsed.option_type) == (
            root,
            expiry,
            right,
        )
        assert parsed.strike == strike


def test_option_type_of_accepts_the_enum() -> None:
    assert option_type_of(OptionType.PUT) is OptionType.PUT


def test_strike_to_milli_is_exact() -> None:
    assert strike_to_milli(Decimal("0.29")) == 290
    assert strike_to_milli(6810) == 6_810_000
    with pytest.raises(ValueError):
        strike_to_milli(Decimal("-1"))
