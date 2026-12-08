# QTI engine v0.1 — first isolated core

This package is deliberately separate from the protected upstream `core/` folder. It is a venue-neutral foundation for multi-asset research and paper simulation. It does not call broker order endpoints.

## Implemented
- Normalized instrument and trade-intent models, including contract multiplier, exchange tick/quantity steps, minimum quantity/notional, fees and slippage.
- Paginated discovery of active Bybit spot/linear instruments and public instrument metadata; fee tier must be explicitly supplied before sizing.
- Shield risk gate: kill switch ON by default; 4,500 USDT reference equity; maximum 1% planned risk per trade (45 USDT); 2% aggregate open-risk ceiling; 2% daily-loss stop; stale/future data rejection; stop geometry and instrument minimum checks.
- Cost-aware quantity sizing that includes estimated fees and adverse slippage.
- Deterministic paper entry/exit accounting with fees and slippage.
- Read-only Bybit V5 public REST adapter for klines, ticker, order book, recent trades, open interest, funding history and long/short account ratio; no API keys or trading permissions.
- Secondary Yahoo Finance chart adapter for XAUUSD/XAGUSD/FX and macro-context symbols; it is not an execution-price guarantee and requires independent freshness checks.
- Scout feature snapshot that combines technical indicators, order-book depth, trade delta/CVD and large-print alerts while explicitly refusing to emit an unvalidated trade signal.
- PaperWorkflow orchestration: intent -> Shield -> paper simulator -> Journal, with rejection reasons journaled.
- EMA, RSI, ATR, VWAP, volume z-score, MACD, Bollinger Bands, Donchian Channels, OBV, MFI and heuristic regime labels.
- Order-book imbalance, spread, relative liquidity-wall detection, trade delta, cumulative volume delta and large exchange-print alerts (not on-chain wallet labels).
- Timestamp-aligned cross-asset return correlation with minimum-overlap checks.
- Conservative OHLCV replay Lab: next-bar entries, fees/slippage, stop-first handling when stop and target touch in one candle, and exclusion of unresolved end-of-data trades.
- Offline unit tests and a dedicated branch CI workflow.

## Not implemented yet
- Bybit WebSocket streaming, reconnect logic, heartbeat and feed freshness monitor.
- XAUUSD/XAGUSD/FX/DXY data providers and macro calendar.
- Absorption validation, open interest, funding, liquidations, Coinbase premium, Fear & Greed and news classification.
- Tick-level replay, partial fills, funding accrual, latency modelling and walk-forward orchestration.
- Bybit WebSocket streaming, reconnect logic, heartbeat and feed freshness monitor.
- XAUUSD/XAGUSD/FX/DXY provider symbol registry and macro calendar.
- Absorption validation, liquidation heatmaps, Coinbase premium, Fear & Greed and news classification.
- Tick-level replay, partial fills, funding accrual, latency modelling and walk-forward orchestration.
- Historical data store, autonomous agent runtime, scheduler and user-facing UI. Role prompts are drafted under `docs/agents/` but are not yet running agents. Role prompts are drafted under `docs/agents/` but are not yet running agents.

## Safety
No exchange credentials, signing service, wallet, live order endpoint or live execution adapter exists in this package. The Shield kill switch defaults ON. Turning it OFF in a unit test only allows simulated paper calculations; it does not enable exchange trading.

## Run offline tests
`python -m unittest discover -s tests -p 'test_*.py' -v`
