"""Independent paper-trade risk gate. Fails closed on invalid or stale inputs."""
from dataclasses import dataclass
from datetime import datetime, timezone
import math
from .models import RiskApproval, TradeIntent, InstrumentSpec

@dataclass(frozen=True)
class RiskPolicy:
    equity_usdt: float = 4500.0
    risk_per_trade_pct: float = 0.02
    max_open_risk_pct: float = 0.02
    max_daily_loss_pct: float = 0.02
    max_data_age_seconds: int = 120
    kill_switch: bool = True  # ON by default; only paper test harness may turn it off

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
                daily_realized_pnl_usdt=0.0):
        p = self.policy
        def reject(reason):
            return RiskApproval(False, reason)
        if p.kill_switch:
            return reject("KILL_SWITCH_ON")
        if not math.isfinite(p.equity_usdt) or not 0 < p.equity_usdt <= 4500.0:
            return reject("INVALID_EQUITY")
        if (not math.isfinite(p.risk_per_trade_pct) or not 0 < p.risk_per_trade_pct <= 0.02
                or not math.isfinite(p.max_open_risk_pct) or not 0 < p.max_open_risk_pct <= 0.02
                or not math.isfinite(p.max_daily_loss_pct) or not 0 < p.max_daily_loss_pct <= 0.02
                or not math.isfinite(p.max_data_age_seconds)
                or not 0 < p.max_data_age_seconds <= 120):
            return reject("INVALID_RISK_POLICY")
        if intent.symbol != spec.symbol:
            return reject("INSTRUMENT_MISMATCH")
        if intent.side not in ("long", "short"):
            return reject("INVALID_SIDE")
        if spec.market_type == "spot" and intent.side == "short":
            return reject("SHORT_NOT_ALLOWED_ON_SPOT")
        nums = (intent.entry, intent.stop, intent.target, spec.contract_multiplier,
                spec.qty_step, spec.min_qty, spec.min_notional, spec.price_tick)
        if not all(math.isfinite(x) and x > 0 for x in nums):
            return reject("INVALID_NUMERIC_INPUT")
        if not math.isfinite(spec.fee_rate) or spec.fee_rate < 0 or not math.isfinite(spec.slippage_bps) or spec.slippage_bps < 0:
            return reject("INVALID_COST_MODEL")
        for level in (intent.entry,intent.stop,intent.target):
            units=level/spec.price_tick
            if abs(units-round(units))>1e-7:
                return reject("PRICE_NOT_ON_TICK")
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
        if (not math.isfinite(open_risk_usdt) or open_risk_usdt < 0
                or not math.isfinite(daily_realized_pnl_usdt)):
            return reject("INVALID_PORTFOLIO_STATE")
        if daily_realized_pnl_usdt <= -(p.equity_usdt * p.max_daily_loss_pct):
            return reject("DAILY_LOSS_LIMIT")
        risk_budget = p.equity_usdt * p.risk_per_trade_pct
        if open_risk_usdt + risk_budget > p.equity_usdt * p.max_open_risk_pct + 1e-9:
            return reject("PORTFOLIO_OPEN_RISK_LIMIT")
        # Include adverse entry/stop slippage and both-side fees in sizing.
        multiplier = spec.contract_multiplier
        slip = spec.slippage_bps / 10000.0
        stop_distance = abs(intent.entry - intent.stop) * multiplier
        estimated_cost_per_unit = ((intent.entry + intent.stop) * multiplier
                                   * (spec.fee_rate + slip))
        risk_per_unit = stop_distance + estimated_cost_per_unit
        if not math.isfinite(risk_per_unit) or risk_per_unit <= 0:
            return reject("INVALID_RISK_DISTANCE")
        raw_qty = risk_budget / risk_per_unit
        qty = math.floor((raw_qty + 1e-12) / spec.qty_step) * spec.qty_step
        notional = qty * intent.entry * multiplier
        if qty < spec.min_qty or notional < spec.min_notional:
            return reject("BELOW_INSTRUMENT_MINIMUM")
        planned_risk = qty * risk_per_unit
        return RiskApproval(True, "APPROVED_PAPER_ONLY", qty, planned_risk, notional,
                            intent.signal_id, intent.symbol, spec.fingerprint())
