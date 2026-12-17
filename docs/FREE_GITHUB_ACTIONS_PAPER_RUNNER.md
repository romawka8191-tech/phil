# Free GitHub Actions paper runner

This is a no-card, scheduled alternative to a continuously running cloud VM.

## What it does

- Runs every 15 minutes, for up to 4 minutes per run.
- Reads public Bybit Spot market data only.
- Scans the 50 highest-turnover USDT-quoted spot instruments returned by the exchange.
- Uses 5-minute candles; order book and public trades are collected for up to 30 leading symbols.
- Runs the existing Scout, Lab, Shield, Pilot, Journal and AdaptiveLearning handlers.
- Paper auto-trading is enabled only behind the existing Lab and Shield checks. The kill switch is disabled only for this isolated paper simulator; live execution remains absent and forbidden.
- Restores SQLite market history and the append-only paper journal from a GitHub Actions cache before each run, then saves them after the run.

## Important limits

- This is periodic scanning, not a 24/7 process. GitHub scheduled jobs can start late or be skipped, and each run is short.
- Cache is best-effort persistence, not a database or backup. It can expire or be evicted. Do not treat it as an immutable financial ledger.
- The scanner is limited to 50 instruments per run to fit the free runner window; it is not literally every market or every symbol.
- A 15-minute schedule with 4-minute jobs uses roughly 8 hours of runner time per day if every run executes. Public repositories get free standard-runner usage; private repositories are subject to the account's included Actions minutes and storage limits. Check current billing settings before relying on it.
- No dashboard URL is hosted by this workflow. It produces logs and cached state; it does not create a persistent web app.
- Real orders, exchange signing keys, withdrawals and live execution adapters are not included.

## Enable it

1. Open the repository's Actions tab.
2. If GitHub asks, enable Actions for the repository.
3. Open the workflow named Trader Brain — scheduled paper market scan.
4. Choose Run workflow once to start the first scan.
5. Open that run and inspect the Bybit public scan job log. A successful run prints a JSON summary with status ok, bar/event counts, mode paper_only and real_trading_enabled false.

The workflow is also scheduled every 15 minutes, but GitHub only runs scheduled workflows from the repository default branch. This project currently lives on the trader-brain-v1 branch. For automatic scheduled scans, set trader-brain-v1 as the repository default branch in Settings → General → Default branch. Until then, the push trigger (after commits to this branch) and manual Run workflow remain available. GitHub may delay scheduled starts; it does not guarantee exact timing or continuous uptime.

## Risk boundary

Reference equity is 4,500 USDT. The Shield policy caps simulated risk at 2% (90 USDT) per trade, open risk and daily loss. Spot short entries are rejected. The workflow never places real orders.
