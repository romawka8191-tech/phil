# Quantum Trading Intelligence — build status

Date: 2026-12-08

## Built in the feature branch
- Isolated venue-neutral `qti_engine/` package; upstream Polymarket `core/` remains separate.
- Bybit V5 public read-only adapter: closed candles, ticker, order book, recent trades, open interest, funding history, long/short account ratio, active-market discovery and tick/lot metadata.
- Secondary Yahoo Finance chart adapter for metals, FX and macro-context symbols; it is context data, not a broker-grade execution quote.
- Technical features: EMA, RSI, ATR, VWAP, MACD, Bollinger, Donchian, OBV, MFI, volume z-score and heuristic regime label.
- Order-flow features: order-book imbalance, spread, relative wall detection, trade delta, CVD and large exchange-print alerts.
- Cross-asset return correlation on aligned timestamps.\n- Scout feature snapshot: combines indicators and order-flow context, rejects stale inputs and never emits an executable signal.
- Shield: 1% risk cap, fees/slippage-aware sizing, daily-loss and aggregate-open-risk limits, data freshness, stop geometry, exact signal binding and instrument-spec fingerprint.
- Paper simulator, Shield-gated paper workflow, append-only journal and conservative OHLCV replay Lab.
- Role prompts for Coordinator, Scout, Lab, Shield, Journal and Adaptive Learning.

## Validation
- Latest branch CI: all 52 isolated tests passed.\n- Dedicated GitHub Actions workflow runs the isolated offline tests under `tests/` on every feature-branch update.
- A separate full-history validation run completed successfully for upstream `core/validate.py` and the stubbed `core/test_real.py`; these checks were removed from the fast per-commit workflow to avoid repeatedly cloning the large journal history.
- Bybit and Yahoo adapters are tested with mocked responses; no external market-data request was made by CI.
- No live order, wallet, signing service or broker credential was connected.

## Not yet a deployable 24/7 trading service
- No continuously running worker, WebSocket streaming/reconnect, scheduler or alert delivery.
- No production historical data store, walk-forward Lab pipeline or full multi-asset portfolio engine.
- Metals/FX Yahoo data is provisional secondary context; a dependable broker/data vendor feed must be selected before using it for entries.
- No agent runtime/API orchestration or web/iPhone dashboard yet.
- No profitability or forecast-accuracy claim.

## Next implementation order
1. Add Bybit WebSocket feed manager, heartbeat, reconnect, sequence/freshness checks and rate-limit handling.
2. Add instrument metadata registry for Bybit spot/linear and metals/FX contract specifications.
3. Build persistent market-data store and deterministic replay/walk-forward Lab.
4. Add portfolio state, correlated-risk accounting, paper stop/target monitor and kill-switch service.
5. Connect role prompts to a Coordinator runtime with strict tool permissions; build the mobile dashboard and alerts.
6. Run paper observation over enough independent trades and market regimes; publish performance only after costs and drawdown review.

Live execution remains disabled and is not part of this plan unless the operator later makes a separate explicit decision.
