# security-universe

`security-universe` is a lightweight Python package for representing tradable
instruments as `Security` objects and organizing them into reusable named
collections called `Universe` objects.

The package is intended for trading systems, research tools, screeners,
automation, and risk/compliance workflows where the same instrument may appear
in many different contexts.

## Core Concepts

- `Security` answers: what instrument is this?
- `UniverseMember` answers: why or how is this security in this universe?
- `Universe` answers: what collection am I working with?
- `UniverseRegistry` is the main public service object.

The package separates instrument identity from universe membership. A
`Security` never owns universe-specific data such as restriction reason, index
weight, import source, expiration window, or who added it. That information
belongs on `UniverseMember`.

## Example

```python
from security_universe import Security, SecurityType, UniverseRegistry

registry = UniverseRegistry.sqlite("universe.db")

registry.create_universe("restricted", universe_type="restricted")
registry.create_universe("sp500", universe_type="index")

registry.add_member(
    "restricted",
    Security(symbol="AAPL", security_type=SecurityType.STOCK),
    reason="manual restriction",
    source="manual",
)

tradable = registry.resolve(
    include=["sp500"],
    exclude=["restricted"],
)
```

## CLI Shape

The planned CLI command is `securities`.

```bash
securities universe create restricted --type restricted
securities universe add restricted AAPL --security-type stock --reason "manual restriction"
securities universe members restricted
securities universe resolve --include sp500 --exclude restricted
```

## Symbol identity (0.2.0)

The pure symbol layer a trading platform needs at its broker edge, carried from
zts-massive's `shared/symbol` (see [API Contract](docs/api.md#symbol-identity)):

| Module | What it holds |
|---|---|
| `security_universe.security_id` | the `security_id` grammar: `parse_security_id`, `render_security_id`, `ParsedSecurityId`, `SecurityIdFamily` (also exported at the top level) |
| `security_universe.occ` | the one OCC parser and renderer: `parse_occ_symbol`, `build_occ_symbol`, `ParsedOCCSymbol` |
| `security_universe.detection` | tastytrade `InstrumentType` and `detect_instrument_type`, `is_futures_root`, `is_futures_contract`, … |
| `security_universe.identity` | tastytrade symbol ↔ `security_id`: `resolve_security`, `security_id_for`, `tt_symbol_for`, `underlying_security_id`, `routing_key` |
| `security_universe.symbol_classes` | `KNOWN_INDEXES`, `FUTURES_PRODUCTS`, the index option roots, `validate_equity_symbol`, `validate_product_symbol` |

```python
from security_universe import parse_security_id
from security_universe.identity import security_id_for, tt_symbol_for

security_id_for("SPXW  261120C06800000")      # "option:SPXW:2026-11-20:call:6800"
parsed = parse_security_id("option:SPXW:2026-11-20:call:6800")
parsed.root, parsed.strike_milli               # ("SPXW", 6800000)
tt_symbol_for("option:SPXW:2026-11-20:call:6800")  # "SPXW  261120C06800000"
```

Strikes are exact `Decimal`s, never floats; an option's strike is whole thousandths of a
dollar (`strike_milli`), a futures option's can be finer.

## Documentation Handoff

The implementation handoff starts here:

- [Documentation Index](docs/README.md)
- [Architecture](docs/architecture.md)
- [API Contract](docs/api.md)
- [Security Model](docs/security.md)
- [Resolver Contract](docs/resolver.md)
- [Storage Contract](docs/storage.md)
- [CLI Reference](docs/cli.md)
- [Implementation Plan](docs/implementation-plan.md)

## Non-Goals

This package does not fetch market data, connect to brokers, place orders,
manage portfolios, calculate risk, process corporate-action feeds, or replace
an enterprise security master.
