"""Independent paper-trade risk gate. Fails closed on invalid or stale inputs."""
from dataclasses import dataclass
from datetime import datetime, timezone
import math
from .models import RiskApproval, TradeIntent, InstrumentSpec

@dataclass(frozen=True)
class RiskPolicy:
    equity_usdt: float = 4500.0
    risk_per_trade_pct: float = 0.01
    max_open_risk_pct: float = 0.02
    max_daily_loss_pct: float = 0.02
    max_data_age_seconds: int = 120
    kill_switch: bool = True  # remains ON until operator explicitly enables paper entries

class Shield:
    def __init__(self, policy=None):
        self.policy = policy or RiskPolicy()

    @staticmethod
    def _age_seconds(timestamp):
        value = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - value.astimezone(timezone.utc)).total_seconds()

    def approve(self, intent: TradeIntent, spec: InstrumentSpec, open_risk_usdt=0.0,
                daily_realized_pnl_usdt=0.0, now=None):
        p = self.policy
        def reject(reason):
            return RiskApproval(False, reason)
        if p.kill_switch:
            return reject("KILL_SWITCH_ON")
        if intent.symbol != spec.symbol:
            return reject("INSTRUMENT_MISMATCH")
        if intent.side not in ("long", "short"):
            return reject("INVALID_SIDE")
        nums = (intent.entry, intent.stop, intent.target, spec.contract_multiplier,
                spec.qty_step, spec.min_qty, spec.min_notional, spec.fee_rate)
        if not all(math.isfinite(x) and x > 0 for x in nums):
            return reject("INVALID_NUMERIC_INPUT")
        if intent.side == "long" and not (intent.stop < intent.entry < intent.target):
            return reject("INVALID_LONG_LEVELS")
        if intent.side == "short" and not (intent.target < intent.entry < intent.stop):
            return reject("INVALID_SHORT_LEVELS")
        try:
            age = self._age_seconds(intent.data_timestamp)
        except Exception:
            return reject("INVALID_DATA_TIMESTAMP")
        if age < -5 or age > p.max_data_age_seconds:
            return reject("STALE_OR_FUTURE_DATA")
        if daily_realized_pnl_usdt <= -(p.equity_usdt * p.max_daily_loss_pct):
            return reject("DAILY_LOSS_LIMIT")
        risk_budget = p.equity_usdt * p.risk_per_trade_pct
        if open_risk_usdt + risk_budget > p.equity_usdt * p.max_open_risk_pct + 1e-9:
            return reject("PORTFOLIO_OPEN_RISK_LIMIT")
        distance = abs(intent.entry - intent.stop) * spec.contract_multiplier
        raw_qty = risk_budget / distance
        qty = math.floor((raw_qty + 1e-12) / spec.qty_step) * spec.qty_step
        notional = qty * intent.entry * spec.contract_multiplier
        if qty < spec.min_qty or notional < spec.min_notional:
            return reject("BELOW_INSTRUMENT_MINIMUM")
        return RiskApproval(True, "APPROVED_PAPER_ONLY", qty, risk_budget, notional)
