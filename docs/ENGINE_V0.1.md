# QTI engine v0.1 — first isolated core

This package is deliberately separate from the protected upstream `core/` folder. It is a venue-neutral foundation for multi-asset research and paper simulation; it does not call Bybit or any broker.

## Implemented
- Normalized instrument and trade-intent models, with contract multiplier, quantity step, minimum quantity/notional, fee and slippage metadata.
- Shield risk gate: default kill switch ON; 4,500 USDT reference equity; 1% planned risk (45 USDT); 2% aggregate open-risk ceiling; 2% daily-loss stop; stale/future data rejection; stop geometry and instrument minimum checks.
- Quantity calculation from stop distance and contract multiplier.
- Deterministic paper entry/exit accounting with adverse entry slippage and fees.
- Read-only Bybit V5 public REST adapter for klines and best bid/ask/last ticker (no API keys or trading permissions).\n- Append-only JSONL event journal.
- Initial EMA, RSI, ATR, VWAP and volume z-score feature primitives.\n- Order-book imbalance, spread, relative liquidity-wall detection, and trade delta/CVD primitives.\n- Timestamp-aligned cross-asset return correlation with minimum-overlap checks.\n- Conservative OHLCV replay Lab: next-bar entries, fees/slippage, stop-first handling when stop and target touch in one candle, and exclusion of unresolved end-of-data trades.
- Offline unit tests.

## Not implemented yet
- Bybit public market-data adapter / WebSocket reconnect and freshness monitor.
- XAUUSD/XAGUSD/FX/DXY data providers and macro calendar.
- Absorption validation, open interest, funding, liquidations, Coinbase premium, Fear & Greed, news classification.\n- Tick-level replay, partial fills, funding accrual, gap-through-stop validation on real venue feeds, and walk-forward orchestration.
- Historical data store, realistic partial fills, funding accrual, gap-through-stop, latency and walk-forward Lab.
- Agent orchestration and user-facing UI.

## Safety
No exchange credentials, signing, order endpoint, or live execution adapter exists in this package. The Shield kill switch defaults ON. Turning it OFF in a local unit test only allows simulated paper calculations; it does not enable exchange trading.

## Run offline tests
`python -m unittest discover -s tests -p 'test_qti_engine.py' -v`
