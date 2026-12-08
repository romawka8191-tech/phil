"""Venue-neutral models. No Polymarket types or execution credentials live here."""
from dataclasses import dataclass, asdict
import hashlib
import json
from datetime import datetime, timezone
from typing import Optional

@dataclass(frozen=True)
class InstrumentSpec:
    symbol: str
    venue: str
    asset_class: str
    market_type: str = "spot"
    contract_multiplier: float = 1.0
    qty_step: float = 0.000001
    min_qty: float = 0.000001
    min_notional: float = 5.0
    fee_rate: float = 0.001
    slippage_bps: float = 2.0
    price_tick: float = 0.0001

    def fingerprint(self):
        raw=json.dumps(asdict(self),sort_keys=True,separators=(",",":"))
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

@dataclass(frozen=True)
class TradeIntent:
    signal_id: str
    symbol: str
    side: str
    entry: float
    stop: float
    target: float
    timeframe: str
    strategy_id: str
    strategy_version: str
    created_at: str
    data_timestamp: str
    confidence: Optional[float] = None
    rationale: str = ""

    def to_dict(self):
        return asdict(self)

@dataclass(frozen=True)
class RiskApproval:
    approved: bool
    reason: str
    quantity: float = 0.0
    planned_risk_usdt: float = 0.0
    notional_usdt: float = 0.0
    signal_id: str = ""
    symbol: str = ""
    spec_fingerprint: str = ""

@dataclass
class PaperPosition:
    position_id: str
    signal_id: str
    symbol: str
    side: str
    quantity: float
    entry_fill: float
    stop: float
    target: float
    fees_paid: float
    planned_risk_usdt: float
    opened_at: str
    status: str = "open"
    spec_fingerprint: str = ""


def utc_now_iso():
    return datetime.now(timezone.utc).isoformat()
