# Quantum Trading Intelligence — engine v0.1

This package is isolated from the upstream Polymarket application in `core/`. It is a venue-neutral foundation for multi-asset research and paper simulation. It has no broker order endpoint, exchange signing key or wallet integration.

## Implemented

- Normalized instrument and trade-intent models, including contract multiplier, exchange tick/quantity steps, minimum quantity/notional, fees and slippage.
- Read-only Bybit V5 public REST adapter for klines, ticker, order book, recent trades, open interest, funding history and long/short account ratio.
- Paginated discovery of active Bybit spot and linear instruments, plus public lot/tick metadata. Fee tier must be explicitly supplied before sizing. Inverse contract sizing is not supported.
- Secondary Yahoo Finance chart adapter for metals, FX and macro context. It is not an execution-price guarantee.
- Technical features: EMA, RSI, ATR, VWAP, volume z-score, MACD, Bollinger Bands, Donchian Channels, OBV and MFI.
- Order-flow features: order-book imbalance, spread, relative liquidity-wall detection, trade delta, cumulative volume delta and large exchange-print alerts. These alerts are exchange prints, not identified on-chain wallets.
- Timestamp-aligned cross-asset return correlations with minimum-overlap checks.
- Scout snapshot combines technical and order-flow context and rejects stale or malformed data. It explicitly does not produce an executable signal or claim a validated forecast.
- Shield risk gate: kill switch ON by default; reference equity 4,500 USDT; maximum 1% risk per trade (45 USDT); maximum aggregate open risk 2%; daily-loss stop 2%; feed freshness checks; tick/lot and instrument minimum checks. Risk caps cannot be raised through a runtime policy object.
- Cost-aware quantity sizing includes estimated fees and adverse slippage.
- Paper simulator applies adverse slippage and exchange tick rounding; approvals are bound to the exact signal and instrument specification.
- PaperWorkflow routes intent through Shield before the paper simulator and Journal. Rejections and errors are recorded.
- Append-only JSONL Journal.
- Conservative OHLCV replay Lab: next-bar entries, fees/slippage, lot/tick rounding, stop-first handling when stop and target touch in one candle, and exclusion of unresolved end-of-data trades.
- Offline unit tests and a dedicated branch CI workflow.

## Not implemented yet

- Bybit WebSocket streaming, reconnect logic, heartbeat and continuous feed monitoring.
- Verified symbol registry and dedicated XAUUSD/XAGUSD/FX/DXY feeds; Yahoo is currently a secondary context source only.
- Macro calendar, news classification, absorption validation, liquidation heatmaps, Coinbase Premium and Fear & Greed feeds.
- Tick-level replay, partial fills, funding accrual, latency modelling and walk-forward orchestration.
- Historical data store, autonomous agent runtime, scheduler and user-facing UI. The role prompts in `docs/agents/` are specifications, not running agents.

## Safety

The protected upstream setting `real_trading_enabled` remains false. The QTI policy is `paper_only`; its kill switch defaults ON and `live_execution_adapter` is null. The QTI package has no real order implementation. Do not use the upstream Polymarket real-execution pathway.

Disabling the Shield kill switch in a unit test only allows a simulated paper calculation; it does not enable exchange trading.

## Offline tests

```bash
python -m unittest discover -s tests -p 'test_*.py' -v
```
