"""Deterministic paper fill simulator. This module has no network or live-order code."""
import math
from uuid import uuid4
from .models import InstrumentSpec, PaperPosition, TradeIntent, utc_now_iso

class PaperEngine:
    def open_position(self, intent: TradeIntent, spec: InstrumentSpec, approval):
        if not approval.approved:
            raise ValueError("Shield approval required before paper fill")
        if approval.signal_id != intent.signal_id or approval.symbol != intent.symbol or spec.symbol != intent.symbol or approval.spec_fingerprint != spec.fingerprint():
            raise ValueError("Shield approval does not match this signal and instrument")
        if not math.isfinite(approval.quantity) or approval.quantity <= 0 or approval.planned_risk_usdt <= 0:
            raise ValueError("Invalid Shield-approved paper quantity or risk")
        slip = spec.slippage_bps / 10000.0
        raw_fill = intent.entry * (1 + slip if intent.side == "long" else 1 - slip)
        tick=spec.price_tick
        fill = (math.ceil(raw_fill/tick-1e-12)*tick if intent.side == "long"
                else math.floor(raw_fill/tick+1e-12)*tick)
        notional = approval.quantity * fill * spec.contract_multiplier
        fees = notional * spec.fee_rate
        return PaperPosition(
            position_id=str(uuid4()), signal_id=intent.signal_id, symbol=intent.symbol,
            side=intent.side, quantity=approval.quantity, entry_fill=fill,
            stop=intent.stop, target=intent.target, fees_paid=fees,
            planned_risk_usdt=approval.planned_risk_usdt,
            opened_at=utc_now_iso(), spec_fingerprint=spec.fingerprint())

    @staticmethod
    def close_position(position: PaperPosition, exit_price: float, spec: InstrumentSpec,
                       reason: str):
        if position.status != "open" or not math.isfinite(exit_price) or exit_price <= 0:
            raise ValueError("Position is not open or exit price is invalid")
        if (position.symbol != spec.symbol or position.spec_fingerprint != spec.fingerprint()
                or not math.isfinite(spec.fee_rate) or spec.fee_rate < 0):
            raise ValueError("Exit instrument or fee specification mismatch")
        tick=spec.price_tick
        slip=spec.slippage_bps/10000.0
        exit_price=exit_price*(1-slip if position.side=="long" else 1+slip)
        exit_price=(math.floor(exit_price/tick+1e-12)*tick if position.side=="long"
                    else math.ceil(exit_price/tick-1e-12)*tick)
        gross = ((exit_price - position.entry_fill) if position.side == "long"
                 else (position.entry_fill - exit_price)) * position.quantity * spec.contract_multiplier
        exit_fee = position.quantity * exit_price * spec.contract_multiplier * spec.fee_rate
        position.fees_paid += exit_fee
        position.status = "closed"
        return {"position_id": position.position_id, "exit_price": exit_price,
                "gross_pnl_usdt": gross, "fees_usdt": position.fees_paid,
                "net_pnl_usdt": gross - position.fees_paid, "exit_reason": reason,
                "closed_at": utc_now_iso()}
