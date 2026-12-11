"""Which ticker-shaped strings are indexes, futures products and index option roots.

Three classes of ticker-shaped strings meet at a trading platform's boundaries:

1. **Equities / ETFs** — bare letters: ``AAPL``, ``SPY``, ``QQQ``.
2. **Futures products** — written with a ``/`` prefix to tell them from the equity that
   shares the letters: ``/ES`` (vs Eversource Energy ``ES``), ``/CL`` (vs Colgate-Palmolive
   ``CL``), ``/VX`` (vs V2X ``VX``). Bare, they silently key into the equity's slot —
   :data:`FUTURES_PRODUCTS` and :func:`validate_product_symbol` catch that.
3. **Indexes** — a ``$``-prefixed spelling (``$SPX.X``) or a bare ticker in
   :data:`KNOWN_INDEXES` (``SPX``, ``VIX``): :func:`is_index_symbol`, the one rule detection
   (``security_universe.detection``) consults, so a missing index resolves to
   ``equity:{TICKER}``.

Pure and offline; the index option roots come from the packaged
``resolvers/data/index_option_rules.yaml``, the same table the OCC resolver reads.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from types import MappingProxyType

from security_universe.models import ExpirationSession, SettlementType
from security_universe.resolvers._rules import read_package_yaml
from security_universe.resolvers.occ import INDEX_OPTION_RULE_FILE

# The ``$`` prefix: tastytrade's spelling of an index (``$SPX.X``, ``$VIX``). Any symbol
# carrying it is an index; see :func:`is_index_symbol`.
INDEX_PREFIX = "$"

# Common CME / CBOE / NYMEX futures products, several of which share their letters with an
# equity ticker. Bare names; the ``/`` form is what a boundary should receive.
FUTURES_PRODUCTS: frozenset[str] = frozenset(
    {
        # Equity index futures
        "ES",  # E-mini S&P 500            (vs. NYSE: ES Eversource Energy)
        "MES",  # Micro E-mini S&P 500
        "NQ",  # E-mini Nasdaq-100         (vs. NYSE: NQ Northwest Bancshares)
        "MNQ",  # Micro E-mini Nasdaq-100
        "RTY",  # E-mini Russell 2000
        "M2K",  # Micro E-mini Russell 2000
        "YM",  # E-mini Dow
        "MYM",  # Micro E-mini Dow
        # Volatility
        "VX",  # CBOE VIX futures          (vs. NYSE: VX V2X Inc.)
        "VXM",  # Mini VIX futures
        # Energy
        "CL",  # WTI Crude Oil             (vs. NYSE: CL Colgate-Palmolive)
        "MCL",  # Micro WTI Crude
        "NG",  # Natural Gas               (vs. NYSE: NG NovaGold)
        "RB",  # RBOB Gasoline             (vs. NYSE: RB Ryerson Holding)
        "HO",  # Heating Oil
        # Metals
        "GC",  # Gold                      (vs. NYSE: GC formerly Garrett Motion preferred)
        "MGC",  # Micro Gold
        "SI",  # Silver                    (vs. NYSE: SI Silvergate Capital)
        "HG",  # Copper
        "PL",  # Platinum                  (vs. NYSE: PL Planet Labs)
        # Treasuries
        "ZB",  # 30-yr Treasury Bond
        "ZN",  # 10-yr Treasury Note       (vs. NYSE: ZN Zion Oil & Gas)
        "ZF",  # 5-yr Treasury Note
        "ZT",  # 2-yr Treasury Note
        # Grains
        "ZC",  # Corn
        "ZS",  # Soybeans
        "ZW",  # Wheat
        # Currencies
        "6E",  # Euro FX
        "6J",  # Japanese Yen
        "6B",  # British Pound
    }
)

# The bare tickers that are indexes. Rule: a ticker is here only where zts-massive's DXLink
# path resolved it as an index (its ``INDEX_STREAMER_MAP`` gate, `5ff9270a`) on a
# measurement: DXLink (tastytrade's quote feed) streams these under the bare ticker (``SPX``,
# not ``$SPX.X``; measured 2026-04-24, the vol complex 2026-08-01). A bare ticker outside the
# set resolves to ``equity:{TICKER}``.
#
# Kept OUT on purpose, because a listed security trades under the bare ticker and listing it
# here would read that security's price as an index level:
#   * ``TRIN``, ``DVOL`` — a 2026-08-01 DXLink probe showed a two-sided book and real traded
#     volume (TRIN: 918,918 day volume), which no index has; bare ``TRIN`` is the BDC
#     trading under that ticker, not the NYSE Arms index.
#   * ``MOVE`` — a listed stock (Corvex); the ICE BofA MOVE index is not this ticker.
#
# Not here until a probe shows the feed serving an index under the bare ticker (zts-massive's
# ``products.KNOWN_INDEXES`` listed them; its DXLink path classified them as equities):
# ``NQX``, ``MID``, ``VXN``, ``SOX``, and the TradingView-webhook symbols ``TICK``, ``PCC``,
# ``S5TH`` (DXLink cannot stream them; dxFeed Market Indicators is entitlement-gated).
KNOWN_INDEXES: frozenset[str] = frozenset(
    {
        # Broad-market
        "SPX",  # S&P 500
        "XSP",  # Mini-SPX (1/10th the size, cash-settled)
        "OEX",  # S&P 100
        "NDX",  # Nasdaq-100
        "RUT",  # Russell 2000
        "DJX",  # Dow Jones (1/100th the index)
        # Volatility
        "VIX",  # Cboe Volatility Index
        "VVIX",  # Vol of VIX
        "VIX1D",  # 1-day VIX (0DTE horizon)
        "VIX9D",  # 9-day VIX
        "VIX3M",  # 3-month VIX
        "VXD",  # DJIA vol
        "SKEW",  # Cboe SKEW index
    }
)


def is_index_symbol(symbol: str) -> bool:
    """``True`` for an index spelling: ``$``-prefixed (``$SPX.X``) or a :data:`KNOWN_INDEXES`
    ticker (``SPX``). The one index-spelling rule; detection and :func:`is_index_option`
    use it."""
    return symbol.startswith(INDEX_PREFIX) or symbol in KNOWN_INDEXES


@dataclass(frozen=True)
class IndexOptionRoot:
    """An index option root (``SPXW``) and the index its options settle on (``SPX``)."""

    root: str
    underlying: str
    expiration_session: ExpirationSession
    settlement_type: SettlementType
    description: str


@cache
def index_option_roots() -> Mapping[str, IndexOptionRoot]:
    """The index option roots, keyed by OCC option root, from the packaged rule table."""
    return MappingProxyType(
        {
            root: IndexOptionRoot(
                root=root,
                underlying=str(rule["underlying"]),
                expiration_session=ExpirationSession(rule["expiration_session"]),
                settlement_type=SettlementType(rule["settlement_type"]),
                description=str(rule.get("description", "")),
            )
            for root, rule in read_package_yaml(INDEX_OPTION_RULE_FILE).items()
        }
    )


def is_index_option_root(root_symbol: str) -> bool:
    """``True`` for an index option root (``SPX``, ``SPXW``, ``XSP``, ...)."""
    return root_symbol in index_option_roots()


def get_index_underlying(root_symbol: str) -> str | None:
    """The index an option root settles on (``SPXW`` → ``SPX``), or ``None`` if not an index root."""
    entry = index_option_roots().get(root_symbol)
    return entry.underlying if entry else None


def get_expiration_session(root_symbol: str) -> ExpirationSession:
    """The expiration session of an option root: ``AM`` for ``SPX``, ``PM`` for ``SPXW``.

    A root outside the index table is ``PM`` (listed equity options expire at the close).
    """
    entry = index_option_roots().get(root_symbol)
    return entry.expiration_session if entry else ExpirationSession.PM


def is_index_option(
    underlying_symbol: str | None = None, root_symbol: str | None = None
) -> bool:
    """``True`` if an option is on an index, by its root (checked first) or its underlying
    (an index spelling, :func:`is_index_symbol`)."""
    if root_symbol and is_index_option_root(root_symbol):
        return True
    return underlying_symbol is not None and is_index_symbol(underlying_symbol)


def is_known_futures_product(symbol: str) -> bool:
    """``True`` if ``symbol`` is a bare futures-product name (``ES``; not ``/ES``)."""
    return symbol in FUTURES_PRODUCTS


def is_known_index(symbol: str) -> bool:
    """``True`` if ``symbol`` is a known published index."""
    return symbol in KNOWN_INDEXES


def validate_product_symbol(symbol: str) -> str:
    """Reject a bare futures-product name missing its ``/`` prefix; return ``symbol`` unchanged.

    Raises ``ValueError`` when ``symbol`` is in :data:`FUTURES_PRODUCTS` — e.g. ``"ES"`` where
    ``"/ES"`` was meant — before it silently keys into the equity's slot.
    """
    if symbol in FUTURES_PRODUCTS:
        raise ValueError(
            f"Ambiguous symbol {symbol!r}: matches a known futures product "
            f"but is missing the '/' prefix. Use '/{symbol}' to disambiguate "
            f"from the equity ticker that shares these letters."
        )
    return symbol


def validate_equity_symbol(symbol: str) -> str:
    """Reject anything that is not a plain equity ticker; return ``symbol`` unchanged.

    For boundaries that handle equities only (an earnings watchlist, a stock-only router).
    Raises ``ValueError`` for a futures symbol (slashed or a bare product name) or a known
    index.
    """
    if symbol.startswith("/"):
        raise ValueError(
            f"Symbol {symbol!r} is a futures product. Equity-only contexts "
            f"should not receive futures symbols."
        )
    if symbol in FUTURES_PRODUCTS:
        raise ValueError(
            f"Symbol {symbol!r} is a bare futures-product name. Equity-only "
            f"contexts should not receive futures symbols (and a bare "
            f"futures product is also ambiguous — see validate_product_symbol)."
        )
    if symbol in KNOWN_INDEXES:
        raise ValueError(
            f"Symbol {symbol!r} is a known index, not an equity. Indexes "
            f"don't have orderbooks and shouldn't appear in equity-only "
            f"contexts (e.g. earnings-play watchlists). If your context "
            f"genuinely supports both equities and indexes, drop this check."
        )
    return symbol
