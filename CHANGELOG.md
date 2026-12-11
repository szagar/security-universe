# Changelog

## 0.2.0
- Carried the pure parts of zts-massive `shared/symbol` (source commit `5ff9270a`) with
  their tests:
  - `security_universe.security_id`: the `security_id` grammar, `parse_security_id` /
    `render_security_id` with `ParsedSecurityId` and `SecurityIdFamily` (top-level
    exports). Strict: only canonical spellings parse; strikes read as `strike_milli`.
  - `security_universe.occ`: the one OCC parser and renderer (`parse_occ_symbol`,
    `build_occ_symbol`). `ParsedOCCSymbol` now carries `strike_milli: int`; `strike` is a
    property. `symbology.occ_symbol` and the OCC resolver use it.
  - `security_universe.detection`: tastytrade `InstrumentType` and symbol-shape detection.
  - `security_universe.identity`: `resolve_security`, `security_id_for`, `tt_symbol_for`,
    `underlying_security_id`, `routing_key`.
  - `security_universe.symbol_classes`: `KNOWN_INDEXES`, `FUTURES_PRODUCTS`, the index
    option roots, `validate_equity_symbol`, `validate_product_symbol`.
- `KNOWN_INDEXES` is the one gate that makes a bare ticker an index. NQX, MID, VXN, MOVE,
  SOX, TICK, PCC and S5TH now detect as `index:*` (zts-massive's detection gate held only
  the DXLink-streamed subset and resolved them to `equity:*`).
- `index_option_rules.yaml` gains XSP, RUT, RUTW, VIX, VIXW and DJX and a `description`;
  it is the one index option root table. VIXW is am-settled (cboe.com, 2026-12-11).
- Added `future_continuous_security_id`; `crypto_security_id` accepts a missing quote.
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
