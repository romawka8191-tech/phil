# Quantum Trading Intelligence — integration plan

## Status

This branch adapts the existing Phil repository as a starting point. It is **not yet a multi-asset trading bot** and is not approved for live execution.

- Base repository: `romawka8191-tech/phil`
- Working branch: `quantum-trading-intelligence`
- Initial mode: paper/research only
- Starting reference capital: 4,500 USDT
- Target risk budget: 2% per trade (90 USDT), subject to instrument-specific sizing and hard validation
- Primary crypto venue: Bybit
- Markets in scope: crypto, XAUUSD, XAGUSD, FX; DXY and macro instruments are context inputs
- Timeframes: M1 through D1 and higher, selected by strategy/regime
- Real orders: **FORBIDDEN**. The protected configuration sets `real_trading_enabled=false`.

## Important boundary

Phil was built for short-horizon Polymarket prediction markets. Its market discovery, odds, resolution, fill, settlement, and real-execution code are venue-specific. Do not reuse those components as if they were exchange spot/perpetual or CFD execution logic.

The existing `core/real.py` and Pearl Connect pathway are retained only as upstream code during this first safety step. They must not be invoked, wired to agents, or supplied with credentials. Any future exchange integration must be a new, separately reviewed adapter, initially paper-only.

## Target agent team

1. **Coordinator** — only user-facing agent; schedules work, consolidates reports, and routes requests.
2. **Scout** — read-only market scanning; identifies regime and candidate setups; reports entry, invalidation/stop, targets, timeframe, evidence, and uncertainty.
3. **Lab** — historical and forward testing with fees, spread, slippage, funding, borrow/financing where relevant; performs out-of-sample and walk-forward validation.
4. **Shield** — independent risk veto; validates sizing, stop distance, exposure, correlated positions, daily loss limits, data freshness, and kill switch. Cannot be edited by learning agents.
5. **Journal** — append-only records for data snapshots, signals, decisions, simulated fills, exits, costs, and performance.
6. **Adaptive Learning** — proposes strategy changes only. It cannot change Shield, protected configuration, execution permissions, or promote a model directly to live use.

## Safety invariants

- Paper mode is the only permitted operating mode.
- No API key with trading permissions; market-data-only credentials if credentials are needed.
- No live order route, no signing service, no wallet connection.
- A missing/stale market feed, invalid stop, unknown contract specification, or failed risk check means **no trade**.
- Risk is calculated from stop distance and instrument contract specifications, not a fixed lot.
- The 90 USDT target is a maximum planned loss per trade before additional portfolio/correlation caps; it is not permission to risk 45 USDT on every correlated instrument.
- Learning cannot use unresolved trades as outcomes, leak future data, or tune on the final holdout set.
- Every strategy version is immutable and reproducible; promotion requires independent tests and operator approval.
- A kill switch blocks all new simulated entries and cancels any pending paper intents.

## Work phases

### Phase 0 — secure the fork
- Keep all work on this branch.
- Disable real trading in protected configuration.
- Preserve upstream code and record any changes.
- Run the existing offline test suite and integrity validator before deeper refactoring.

### Phase 1 — domain separation
- Introduce normalized market/instrument models separate from Polymarket questions and outcome tokens.
- Define adapters for Bybit public market data and separate licensed/available feeds for XAUUSD, XAGUSD, FX, DXY, rates, and macro events.
- Keep exchange-specific contract rules and fees in adapter metadata.

### Phase 2 — paper engine
- Implement deterministic simulated orders/fills for spot and derivatives separately.
- Model bid/ask spread, fees, slippage, funding, partial fills, latency, tick size, lot size, contract multiplier, and minimum notional.
- Do not use the Polymarket ledger as a trading ledger for these instruments.

### Phase 3 — risk and agents
- Build independent Shield validation before any paper intent is accepted.
- Add Scout, Lab, Journal, Coordinator, and constrained Adaptive Learning interfaces.
- Add portfolio-wide exposure and correlated-risk checks.

### Phase 4 — validation
- Unit tests, replay tests, data-quality tests, and failure injection.
- Walk-forward and out-of-sample results by market, instrument, timeframe, and regime.
- Include costs and realistic execution assumptions.
- No claim of profitability from a small sample or a single backtest.

### Phase 5 — paper observation
- Run continuously in paper mode; compare expected and realized simulated fills.
- Publish daily and weekly reports with drawdown, expectancy, calibration, turnover, fees, and rejected signals.
- Live trading remains disabled unless the operator later makes a separate explicit decision after review.

## Initial acceptance criteria

- The protected config parses and has `real_trading_enabled=false`.
- Existing upstream tests and integrity checks pass without weakening them.
- No agent can modify protected risk code or execution permissions.
- Every accepted paper trade has a reproducible signal snapshot and Shield approval.
- Every rejected signal records the rejection reason.
- Market adapters fail closed on stale, incomplete, or malformed data.
- No live order endpoint is called in tests or runtime.

## Known limitations at start

- Existing Phil is Polymarket-specific and includes a real-execution path.
- Its current simulated bankroll, stake limits, market count, odds, and settlement model are not directly transferable to Bybit or metals/FX.
- No Bybit, metals, FX, or macro adapter is implemented by this planning commit.
- No profitability or forecast accuracy is claimed for the target markets.
