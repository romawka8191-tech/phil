# QTI v0.2 operations guide

## Safety and current limits
- Paper-only. Real execution remains disabled.
- Reference equity: 4,500 USDT. Operator-approved risk per trade: 2% = 90 USDT.
- Aggregate open-risk cap: 2% = 90 USDT (one full-risk position at a time).
- Daily realized-loss cap: 2% = 90 USDT. A full-risk loss stops new entries for the day.
- Kill switch defaults ON. No trading API keys, wallet keys or order endpoints are used.

## Install
Python 3.12 recommended:
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Bybit public WebSocket collector
Set symbols and run the collector:
```bash
export QTI_BYBIT_SYMBOLS=BTCUSDT,ETHUSDT
export QTI_BYBIT_CATEGORY=linear
export QTI_BYBIT_INTERVAL=5
python -m qti_engine.run_worker
```
It reconnects with capped exponential backoff, subscribes to public kline/order-book/trade topics, and stores events plus confirmed candles in SQLite. Keep it on a persistent worker/VPS; serverless functions are unsuitable for continuous WebSockets.

## Historical storage and walk-forward
SQLite default: `data/qti_history.sqlite3`. `HistoricalStore` stores normalized OHLCV and event records. `run_walk_forward` selects a strategy using each chronological training window, then evaluates only on the following out-of-sample window. It includes fees and slippage. This is not proof of future profitability.

## Metals and FX data
`TwelveData` is an API-key-based reference feed for symbols such as `XAU/USD`, `XAG/USD`, `EUR/USD`, `GBP/USD`, and `USD/JPY`, subject to provider plan/entitlements. Set `TWELVEDATA_API_KEY` in the worker environment. Yahoo remains secondary historical/context data only. Neither provider quote is automatically treated as an executable broker quote. Validate timestamps, session gaps, spreads and broker contract specifications before signal use.

## Agent runtime
`qti_engine.agents.runtime` provides a permission-scoped message bus and Coordinator-only entry point. Role prompts live in `docs/agents/`. `OpenAIChatAgent` is optional and requires `OPENAI_API_KEY`; no model request is made unless explicitly invoked. It returns JSON advice only and has no trading tools. Without a configured model provider, deterministic routing/journaling works but autonomous AI reasoning is not active.

## iPhone dashboard and alerts
Run the read-only API:
```bash
export QTI_DASHBOARD_TOKEN='use-a-long-random-secret'
uvicorn qti_engine.api:app --host 0.0.0.0 --port 8000
```
Open `http://<server-address>:8000` on iPhone. The dashboard keeps the token only in the current browser session. Do not expose it publicly over plain HTTP. Use HTTPS and private access controls before remote use. The API has no trading or account-write routes.

Optional Telegram outbound alerts require `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`; no token is stored in the repository. Notification delivery must be connected to an explicit event policy before it is considered active.

## Hosting boundary
Use a persistent VPS/worker for WebSocket ingestion and SQLite (or migrate to managed PostgreSQL for multi-worker deployment). Vercel may host a static frontend/API facade, but must not be used as the always-on WebSocket collector or persistent SQLite store. No public deployment has been created.