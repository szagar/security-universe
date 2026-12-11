"""Resolver implementations and packaged resolver data."""

from security_universe.resolvers.chain import ResolverChain
from security_universe.resolvers.crypto import (
    CryptoSecurityIdResolver,
    ParsedCryptoSymbol,
    crypto_security_id,
    parse_crypto_symbol,
)
from security_universe.resolvers.equity import (
    EquitySecurityIdResolver,
    equity_security_id,
)
from security_universe.resolvers.index import (
    IndexSecurityIdResolver,
    index_security_id,
)
from security_universe.resolvers.future import (
    FutureSecurityIdResolver,
    ParsedFutureSymbol,
    future_active_security_id,
    future_continuous_security_id,
    future_security_id,
    future_short_name,
    parse_future_symbol,
)
from security_universe.resolvers.future_option import (
    FutureOptionSecurityIdResolver,
    ParsedFutureOption,
    future_option_security_id,
    future_option_short_name,
    load_default_future_option_rules,
    parse_future_option_symbol,
)
from security_universe.resolvers.occ import (
    OCCSecurityIdResolver,
    format_strike,
    load_default_option_rules,
    option_security_id,
    option_short_name,
)
from security_universe.resolvers.tastytrade import TastytradeActiveContractLookup

__all__ = [
    # composite
    "ResolverChain",
    # options (OCC; the OCC grammar itself is security_universe.occ)
    "OCCSecurityIdResolver",
    "format_strike",
    "load_default_option_rules",
    "option_security_id",
    "option_short_name",
    # equities
    "EquitySecurityIdResolver",
    "equity_security_id",
    # indices
    "IndexSecurityIdResolver",
    "index_security_id",
    # futures
    "FutureSecurityIdResolver",
    "ParsedFutureSymbol",
    "TastytradeActiveContractLookup",
    "future_active_security_id",
    "future_continuous_security_id",
    "future_security_id",
    "future_short_name",
    "parse_future_symbol",
    # future options
    "FutureOptionSecurityIdResolver",
    "ParsedFutureOption",
    "future_option_security_id",
    "future_option_short_name",
    "load_default_future_option_rules",
    "parse_future_option_symbol",
    # crypto
    "CryptoSecurityIdResolver",
    "ParsedCryptoSymbol",
    "crypto_security_id",
    "parse_crypto_symbol",
]
