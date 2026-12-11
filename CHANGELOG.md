# Changelog

## 0.2.0
- Carried the pure parts of zts-massive `shared/symbol` (source commit `5ff9270a`) with
  their tests:
  - `security_universe.security_id`: the `security_id` grammar, `parse_security_id` /
    `render_security_id` with `ParsedSecurityId` and `SecurityIdFamily` (top-level
    exports). Strict: only canonical spellings parse. `ParsedSecurityId.strike` is an
    exact `Decimal`; `strike_milli` is a property that raises when the strike is finer than
    a thousandth. Only `option` ids must be whole thousandths: a `future_option` strike can
    be finer (`/6J`'s `0.006775`). A CME series code in the series place
    (`future_option:ES:E3DJ:…`) is refused.
  - `security_universe.occ`: the one OCC parser and renderer (`parse_occ_symbol`,
    `build_occ_symbol`). `ParsedOCCSymbol` now carries `strike_milli: int`; `strike` is a
    property. `symbology.occ_symbol` and the OCC resolver use it.
  - `security_universe.detection`: tastytrade `InstrumentType` and symbol-shape detection.
  - `security_universe.identity`: `resolve_security`, `security_id_for`, `tt_symbol_for`,
    `underlying_security_id`, `routing_key`.
  - `security_universe.symbol_classes`: `KNOWN_INDEXES`, `FUTURES_PRODUCTS`, the index
    option roots, `validate_equity_symbol`, `validate_product_symbol`.
- `KNOWN_INDEXES` holds only the tickers zts-massive's DXLink path resolved as indexes on
  a measurement (its `INDEX_STREAMER_MAP` gate): SPX, XSP, OEX, NDX, RUT, DJX, VIX, VVIX,
  VIX1D, VIX9D, VIX3M, VXD, SKEW. With the `$` prefix it is the one index-spelling rule,
  `symbol_classes.is_index_symbol`. MOVE is out (a listed stock), beside TRIN and DVOL.
  Unprobed, so equities until a probe shows an index under the bare ticker: NQX, MID,
  VXN, SOX, TICK, PCC, S5TH (zts-massive's `products.KNOWN_INDEXES` listed them).
- `index_option_rules.yaml` gains XSP, RUT, RUTW, VIX, VIXW and DJX and a `description`;
  it is the one index option root table. VIXW is am-settled (cboe.com, 2026-12-11).
- Added `future_continuous_security_id`; `crypto_security_id` accepts a missing quote.
- The futures grammar's fragments (`FUTURE_ROOT_RE`, `FUTURE_MONTH_RE`, `FUTURE_YEAR_RE`,
  `FUTURE_SERIES_RE`) are built once in `resolvers.future`; `FUTURE_RE`, the future-option
  head, detection and the `security_id` grammar derive from them. The futures resolver
  gives no id to an undated root outside them (`/ABCDE`), so every id it writes parses.
- `occ.OPTION_ROOT_RE` is the one option-root rule; `detection.looks_like_occ_option` is
  the `OCC_RE` shape (zts-massive's was a length-and-letter heuristic).
- Breaking: `parse_occ_symbol` and `ParsedOCCSymbol` are no longer exported from
  `security_universe.resolvers` (import them from `security_universe.occ`).

## 0.1.0
- Implemented core `Security`, `Universe`, and `UniverseMember` models.
- Added OCC option resolver with packaged option-root rule data.
- Added in-memory and SQLite stores.
- Added `UniverseRegistry` with resolver-aware membership and include/exclude resolution.
- Added JSON and CSV universe member import/export.
- Added `securities` CLI.
- Added executable examples, tests, CI workflow, TestPyPI workflow, and PyPI
  release workflow.
