# Base Engine Static Audit

Date: 2026-12-08
Branch: quantum-trading-intelligence
Scope: static review of the upstream Phil code before adapting it into Quantum Trading Intelligence.

## Executive result

The repository is a Polymarket prediction-market research and paper-trading application. It is not a multi-asset trading engine and must not be treated as one. Its market model, scanner, order-book adapter, forecast schema, ledger and settlement logic are built around Polymarket questions, outcomes and CLOB token IDs.

No trading loop, broker connection, live order, workflow dispatch or test execution was performed as part of this audit. Findings below are from source inspection only.

## Safety findings

### Current branch configuration

- `config/protected.json` currently sets `real_trading_enabled` to `false`.
- `core/real.py::load_protected()` exits unless `real_trading_enabled is True`, which is a fail-closed check for the current configuration.
- `loop.sh` supports an explicit `--real` option. If the Pearl Connect signer is healthy and doctor checks pass, the loop appends `REAL.md` to its agent prompt.
- The CI validator does **not** require `real_trading_enabled` to remain false. In `core/validate.py`, true is accepted when the real-mode caps are present and within their configured ceilings. Therefore, a future config change could re-enable the upstream real path.
- `core/test_real.py` is a large stub-oriented test suite for the upstream real settlement/connect pathway. Its presence does not establish that the real path is disabled by policy.

### Runner and branch hazard

- `loop.sh` contains hard-coded operations against `main`: it fetches `origin main`, checks out `main`, and pushes `origin main`.
- Running this script from the feature branch is unsafe: it can switch the checkout to `main` and direct pushes there.
- Do not run `loop.sh` from this project branch. Do not invoke `loop.sh --real`, `core/real.py`, Pearl Connect or any upstream execution pathway during adaptation.
- The existing CI workflow is configured for pushes to `main` and pull requests. A normal push to this feature branch does not, by itself, trigger that push workflow.

## Domain mismatch

The following modules are Polymarket-specific and are not reusable as-is for Bybit, XAUUSD, XAGUSD, FX or other conventional markets:

- `core/scan.py`: Gamma market discovery, question/outcome parsing, market end dates and Polymarket token IDs.
- `core/pmapi.py`: Polymarket Gamma and CLOB API access.
- `core/ledger.py`: prediction outcome positions, outcome tokens, market question and resolution-style settlement.
- `core/forecast.py`: probability estimates for binary/multi-outcome prediction questions against displayed outcome prices.
- `core/resolve.py` and the real settlement pathway: resolution and redemption semantics tied to Polymarket positions.

The existing score/calibration concepts may inform a generic research journal, but the schemas and metrics need a separate design for directional trades, partial fills, stops, targets, funding, contract multipliers and market-specific fees.

## Useful upstream concepts to preserve only after redesign

- Append-only, auditable event and forecast journals.
- Explicit strategy version identifiers.
- Historical scoring and calibration reports.
- Shadow testing of candidate estimation rules.
- Experiment records and rollback discipline.
- Offline integrity validation and CI checks.
- Lease/collision prevention as a concept for concurrent workers.

These are design patterns, not proof that the upstream implementation can support the new markets.

## CI and test status

The existing CI workflow runs integrity validation and a collection of offline tests, including the real-settlement stub suite, screener, forecast, scoring, fills and experiment checks. Static inspection confirms the workflow definitions and commands. The tests have **not** been executed in this audit, so no passing test result is claimed.

The current workflow only runs its push trigger on `main`; pull requests also trigger it. Before relying on CI for this branch, add an explicit branch-aware workflow or validate via a pull request. Do not change the protected upstream core merely to make CI green.

## Required changes before any live-capable design

1. Keep all execution pathways disconnected. The first deliverable is a read-only market-data and paper-simulation system.
2. Add a stronger policy invariant that rejects any configuration where real trading is enabled in this project, and add tests proving that invariant. This requires a carefully reviewed change to the protected core/CI boundary; do not make a casual config-only change.
3. Do not reuse the upstream Polymarket `loop.sh` as the runner. Create a separate branch-safe coordinator/worker runner that cannot checkout or push `main` and has no live execution option.
4. Build a normalized instrument and market-data layer. Keep Bybit spot and derivatives as distinct product types; metals/FX require separate, explicitly named data providers.
5. Build an independent paper execution simulator with bid/ask spread, fees, slippage, tick/lot constraints, contract multiplier, partial fills, funding where applicable, stop/target behavior and auditable fills.
6. Implement Shield as a deterministic risk gate. For the current project settings, the capital reference is 4,500 USDT and the maximum planned risk is 1% (45 USDT) per trade. These limits must be validated against instrument specifications and cannot be changed by adaptive learning.
7. Only after the above exists should Scout, Lab, Shield, Journal and Coordinator be connected into a running paper workflow.

## Decision

Keep this repository as a source of reusable research, audit, experiment and journaling patterns. Do not use its current scanner, ledger, resolver, loop runner or Pearl Connect path as the execution foundation for the multi-asset Bybit project.
