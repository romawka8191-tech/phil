# Quantum Trading Intelligence — build status

Date: 2026-12-08

## Implemented in feature branch
- Venue-neutral `qti_engine/` isolated from the upstream Polymarket core.
- Bybit V5 public REST adapter for closed candles, tickers, order book, recent trades, open interest, funding, long/short ratio and instrument metadata.
- Bybit public WebSocket client with heartbeat, capped exponential reconnect and a worker that persists confirmed candles and raw market events.
- SQLite historical OHLCV/event store with ordered retrieval and idempotent candle upserts.
- Conservative replay Lab plus rolling train/validation-free walk-forward evaluation with chronological training and out-of-sample windows.
- Twelve Data read-only adapter for XAU/USD, XAG/USD and FX; requires a provider API key and plan supporting the requested symbols/intervals. Yahoo remains secondary context.
- Technical features: EMA, RSI, ATR, VWAP, MACD, Bollinger, Donchian, OBV, MFI, volume z-score; order-flow imbalance, walls, delta/CVD and large-print alerts.
- Permission-scoped agent message bus, Coordinator entry point, role prompts and optional JSON-only OpenAI-compatible LLM adapter.
- Shield-gated paper workflow, append-only journal and optional Telegram notifications on paper decisions/fills.
- Responsive iPhone dashboard and token-protected read-only FastAPI endpoints.

## Risk policy
- Reference equity: 4,500 USDT.
- Risk per trade: 2% = 90 USDT.
- Aggregate open-risk cap: 2% = 90 USDT, so one full-risk position at a time.
- Daily realized-loss cap: 2% = 90 USDT.
- Kill switch defaults ON. Real execution remains disabled.

## Validation and deployment status
- Latest offline GitHub Actions run: 68 tests passed. CI installs runtime dependencies and runs all tests in `tests/`.
- The new WebSocket, storage, walk-forward, agent-bus, dashboard and notification additions have test coverage; the latest full CI result: success, 68 tests.
- No live market feed has been connected or observed by this assistant session. No provider API key, Telegram token or LLM key is stored in the repository.
- The WebSocket worker and dashboard API are implemented but not running on a persistent server. The dashboard has not been deployed.
- Twelve Data access depends on the selected subscription and a configured key; provider prices are reference quotes, not broker execution quotes.
- The agent bus can route deterministic handlers. Model-driven reasoning remains optional until an LLM API key/provider is configured.
- No profitability, forecast-accuracy or live-readiness claim is made.

## Remaining before continuous paper operation
1. Configure a persistent worker host, database backup and process supervision.
2. Add verified Bybit instrument metadata refresh and stream sequence/gap monitoring.
3. Configure and validate Twelve Data access or an approved broker feed for metals/FX.
4. Configure model-provider credentials only if desired; register role-specific handlers and test outputs.
5. Configure Telegram bot credentials and alert thresholds.
6. Secure the dashboard behind HTTPS/private access and deploy the frontend/API.
7. Run continuous paper observation across independent regimes, then review costs, drawdown, calibration and walk-forward stability.

Live execution is not part of this branch and remains prohibited unless the operator later makes a separate explicit decision.
