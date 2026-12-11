# API Contract

This document defines the intended public Python API.

Concrete implementation may split classes across modules, but these names
should be exported from `security_universe`.

## Enums

```python
class SecurityType(StrEnum):
    STOCK = "stock"
    ETF = "etf"
    FUTURE = "future"
    OPTION = "option"
    CRYPTO = "crypto"
    FX = "fx"
    BOND = "bond"
    OTC = "otc"
    UNKNOWN = "unknown"


class UniverseType(StrEnum):
    WATCHLIST = "watchlist"
    WHITELIST = "whitelist"
    BLACKLIST = "blacklist"
    RESTRICTED = "restricted"
    BOT_INPUT = "bot_input"
    INDEX = "index"
    SCREENER_RESULT = "screener_result"
    PORTFOLIO = "portfolio"
    CUSTOM = "custom"


class SourceType(StrEnum):
    STATIC = "static"
    QUERY = "query"
    API = "api"
    BOT = "bot"
    MANUAL = "manual"
    IMPORT = "import"


class OptionType(StrEnum):
    CALL = "call"
    PUT = "put"


class ExpirationSession(StrEnum):
    AM = "am"
    PM = "pm"
    UNKNOWN = "unknown"


class SettlementType(StrEnum):
    CASH = "cash"
    PHYSICAL = "physical"
    UNKNOWN = "unknown"
```

## Security

```python
class Security(BaseModel):
    symbol: str
    security_type: SecurityType = SecurityType.UNKNOWN

    security_id: str | None = None
    short_name: str | None = None

    exchange: str | None = None
    currency: str | None = None

    underlying: str | None = None
    root_symbol: str | None = None
    option_root: str | None = None

    expiry: date | None = None
    strike: Decimal | None = None
    option_type: OptionType | None = None

    expiration_session: ExpirationSession | None = None
    settlement_type: SettlementType | None = None
    contract_multiplier: Decimal | None = None

    deliverable_type: str | None = None
    deliverable_description: str | None = None
    deliverable: dict[str, Any] = Field(default_factory=dict)

    metadata: dict[str, Any] = Field(default_factory=dict)
```

## Universe

```python
class Universe(BaseModel):
    name: str
    universe_type: UniverseType = UniverseType.CUSTOM

    description: str | None = None
    enabled: bool = True
    source_type: SourceType = SourceType.MANUAL
    definition: dict[str, Any] = Field(default_factory=dict)

    tags: set[str] = Field(default_factory=set)
    metadata: dict[str, Any] = Field(default_factory=dict)

    created_at: datetime | None = None
    updated_at: datetime | None = None
```

## UniverseMember

```python
class UniverseMember(BaseModel):
    universe_name: str
    security: Security

    member_id: str | None = None
    weight: Decimal | None = None
    active: bool = True

    added_at: datetime | None = None
    added_by: str | None = None
    expires_at: datetime | None = None

    source: str | None = None
    reason: str | None = None
    tags: set[str] = Field(default_factory=set)
    metadata: dict[str, Any] = Field(default_factory=dict)
```

## SecurityIdResolver

```python
class SecurityIdResolver(Protocol):
    def resolve(self, security: Security) -> Security: ...
```

Resolvers return a copied/enriched `Security` and must not mutate the input.

## Symbol Identity

Pure and offline. Carried in 0.2.0 from zts-massive `shared/symbol`
(`identity`, `detection`, `constants`, `types`, `occ`, `products`).

### `security_universe.security_id`

```python
class SecurityIdFamily(StrEnum):
    EQUITY = "equity"; INDEX = "index"; FUTURE = "future"
    OPTION = "option"; FUTURE_OPTION = "future_option"; CRYPTO = "crypto"

@dataclass(frozen=True)
class ParsedSecurityId:
    family: SecurityIdFamily
    root: str                       # ticker; futures root; OCC option root; BASE-QUOTE pair
    series: str | None = None       # future: "M6" | "active" | None (continuous); future option: "U6"
    expiry: date | None = None      # options and future options
    option_type: OptionType | None = None
    strike: Decimal | None = None   # dollars, exact; options and future options
    strike_milli: int | None        # property: strike in whole thousandths; ValueError if finer
    is_option: bool                 # property

def parse_security_id(security_id: str) -> ParsedSecurityId: ...
def render_security_id(parsed: ParsedSecurityId) -> str: ...
```

Forms: `equity:{TICKER}`, `index:{TICKER}`, `future:{ROOT}:{MONTH}{YEAR}`,
`future:{ROOT}:active`, `future:{ROOT}` (continuous),
`option:{ROOT}:{YYYY-MM-DD}:{call|put}:{STRIKE}`,
`future_option:{ROOT}:{SERIES}:{YYYY-MM-DD}:{call|put}:{STRIKE}`,
`crypto:{BASE}-{QUOTE}` (or `crypto:{BASE}`). `ROOT` of a future or future
option is 1-4 characters and `SERIES` a month code plus a 1-2 digit year, the
same fragments as `resolvers.future.FUTURE_RE`; an option `ROOT` is
`occ.OPTION_ROOT_RE`. An `option` strike must be whole thousandths (what OCC
carries); a `future_option` strike may be finer (`/6J`'s `0.006775`), so
`strike_milli` raises for it. `parse_security_id` raises `ValueError` on an
unknown family, a missing or malformed part, an option strike finer than a
thousandth, or a non-canonical spelling: it accepts `s` only when
`render_security_id(parse_security_id(s)) == s`. A CME series code in the
series place (`future_option:ES:E3DJ:…`) is refused. Rendering goes through the
resolvers' own `*_security_id` builders, so the resolvers and the grammar
cannot drift.

### `security_universe.occ`

```python
@dataclass(frozen=True)
class ParsedOCCSymbol:
    option_root: str
    expiry: date
    option_type: OptionType
    strike_milli: int
    strike: Decimal                 # property

OPTION_ROOT_RE: re.Pattern[str]                                 # 1-6 chars, leading letter
OCC_RE: re.Pattern[str]                                         # built on OPTION_ROOT_RE
def parse_occ_symbol(symbol: str) -> ParsedOCCSymbol: ...      # padded or not; any case
def build_occ_symbol(option_root: str, expiry: date,
                     option_type: OptionType | str, strike: Decimal | int) -> str: ...
def option_type_of(value: OptionType | str) -> OptionType: ...  # C/P/CALL/PUT
def strike_to_milli(strike: Decimal | int) -> int: ...          # refuses floats
```

### `security_universe.detection`

`InstrumentType` (tastytrade's `instrument-type` strings), `detect_instrument_type(symbol, hint=None)`,
`looks_like_occ_option` (the `OCC_RE` shape), `is_equity`, `is_equity_option`,
`is_future`, `is_future_option`, `is_cryptocurrency`, `is_index`,
`is_futures_root`, `is_futures_contract`, `FUTURES_ROOT_PATTERN`. An index is
`symbol_classes.is_index_symbol`: a `$`-prefixed spelling or a
`symbol_classes.KNOWN_INDEXES` ticker.

### `security_universe.identity`

```python
def resolve_security(tt_symbol: str, instrument_type: str | InstrumentType | None = None) -> Security: ...
def security_id_for(tt_symbol: str, instrument_type: str | InstrumentType | None = None) -> str | None: ...
def tt_symbol_for(security_id: str) -> str | None: ...           # None for future options, continuous futures, a strike beyond OCC's 8 digits, malformed ids
def underlying_security_id(leg_security_id: str) -> str | None: ...
def routing_key(security_id: str) -> str: ...                    # ValueError if not a security_id
```

### `security_universe.symbol_classes`

`KNOWN_INDEXES` (only tickers zts-massive's DXLink path resolved as indexes on a
measurement), `INDEX_PREFIX`, `is_index_symbol`, `FUTURES_PRODUCTS`,
`IndexOptionRoot`, `index_option_roots()`, `is_index_option_root`,
`get_index_underlying`, `get_expiration_session`, `is_index_option`,
`is_known_index`, `is_known_futures_product`, `validate_product_symbol`,
`validate_equity_symbol`. The index option roots come from
`resolvers/data/index_option_rules.yaml`, the table the OCC resolver reads.

## UniverseStore

```python
class UniverseStore(Protocol):
    def create_universe(self, universe: Universe) -> Universe: ...
    def delete_universe(self, name: str) -> None: ...
    def get_universe(self, name: str) -> Universe | None: ...
    def list_universes(self) -> list[Universe]: ...

    def add_member(self, member: UniverseMember) -> UniverseMember: ...
    def remove_member(self, universe_name: str, security: Security | str) -> None: ...
    def list_members(self, universe_name: str, *, active_only: bool = True) -> list[UniverseMember]: ...
    def contains(self, universe_name: str, security: Security | str) -> bool: ...
```

## UniverseRegistry

Minimum public API:

```python
class UniverseRegistry:
    def create_universe(...): ...
    def delete_universe(...): ...
    def get_universe(...): ...
    def list_universes(...): ...

    def add_member(...): ...
    def remove_member(...): ...
    def contains(...): ...

    def resolve(...): ...
```

Recommended concrete shape:

```python
class UniverseRegistry:
    def __init__(
        self,
        store: UniverseStore | None = None,
        security_id_resolver: SecurityIdResolver | None = None,
    ) -> None: ...

    @classmethod
    def memory(
        cls,
        *,
        security_id_resolver: SecurityIdResolver | None = None,
    ) -> "UniverseRegistry": ...

    @classmethod
    def sqlite(
        cls,
        path: str | Path,
        *,
        security_id_resolver: SecurityIdResolver | None = None,
    ) -> "UniverseRegistry": ...

    def create_universe(
        self,
        name: str,
        *,
        universe_type: UniverseType | str = UniverseType.CUSTOM,
        description: str | None = None,
        enabled: bool = True,
        tags: set[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Universe: ...

    def delete_universe(self, name: str) -> None: ...
    def get_universe(self, name: str) -> Universe | None: ...
    def list_universes(self) -> list[Universe]: ...

    def add_member(
        self,
        universe_name: str,
        security: Security | str,
        *,
        security_type: SecurityType | str = SecurityType.UNKNOWN,
        weight: Decimal | None = None,
        source: str | None = None,
        reason: str | None = None,
        added_by: str | None = None,
        expires_at: datetime | None = None,
        tags: set[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> UniverseMember: ...

    def remove_member(self, universe_name: str, security: Security | str) -> None: ...
    def contains(self, universe_name: str, security: Security | str) -> bool: ...

    def list_members(
        self,
        universe_name: str,
        *,
        active_only: bool = True,
    ) -> list[UniverseMember]: ...

    def resolve(
        self,
        *,
        include: list[str],
        exclude: list[str] | None = None,
    ) -> list[Security]: ...
```

## Resolver Configuration Example

```python
resolver = OCCSecurityIdResolver.from_yaml("my_index_option_rules.yaml")

registry = UniverseRegistry.sqlite(
    "universe.db",
    security_id_resolver=resolver,
)
```
