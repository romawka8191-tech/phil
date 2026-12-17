# Deployment from an iPhone — Render Blueprint

This branch contains a Render Blueprint in `render.yaml`. It creates one paid web service that runs the read-only Bybit public-data worker and the Russian mobile dashboard in the same process, with a persistent disk for SQLite history.

## Deploy

1. Open [Render Blueprints](https://dashboard.render.com/blueprints).
2. Sign in with the GitHub account that can access `romawka8191-tech/phil`.
3. Create a Blueprint from that repository and select branch `trader-brain-v1`.
4. Render reads `render.yaml`. Review the service and persistent disk, then deploy.
5. Wait for the service to become Live. Open its generated `onrender.com` URL.
6. In the Render service's Environment page, reveal/copy the generated `QTI_DASHBOARD_TOKEN`. Enter it in the dashboard's access-key field.

No Bybit API key is required. The collector uses public market-data endpoints and public WebSocket streams only. Do not add a Bybit key; this build has no private account or order route.

## What starts

- The worker discovers active Bybit spot instruments through the public instruments catalog and restricts the scan to USDT-quoted pairs so position risk stays denominated in USDT.
- It subscribes to closed 5-minute candles across all active USDT-quoted spot pairs. Order-book snapshots and public trades are collected for the 30 highest-turnover pairs to keep the stream load bounded; this is a ranking, not a minimum-volume exclusion.
- At startup, the worker attempts to prefill up to 1,000 closed 5-minute candles per pair, then stores new candles on the persistent disk. Scout context snapshots and EMA/ATR breakout candidates are appended to the event store.
- The mobile dashboard shows service health, risk policy, stored candles and recent events.

## Safety and limitations

- Paper-only. `real_trading_enabled=false`; there is no live execution adapter. The Blueprint enables only the simulated paper pipeline; it does not add any Bybit private API key or order endpoint.
- Shield defaults to kill switch ON in code. The Blueprint explicitly releases that switch for the isolated paper simulator; Lab must still pass before Pilot can open a simulated position. The live-trading path remains absent.
- The configured risk ceiling is 2% of the 4,500 USDT reference equity (90 USDT), not 3%.
- The EMA/ATR breakout starts as a research candidate. Pilot can open a simulated position only after at least 3 out-of-sample walk-forward folds, at least 20 OOS trades, profit factor at least 1.2, positive OOS P&L and maximum fold drawdown at most 10%. Paper-forward results remain separate evidence; no real-money promotion is part of this build.
- The optional LLM adapter is not active unless an operator supplies a compatible API key and model configuration. The deterministic data pipeline does not depend on an LLM key.
- Render must keep the service and persistent disk running; this is not provided by the six-hour GitHub Actions workflow.
