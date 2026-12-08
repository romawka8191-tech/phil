"""Default deterministic handlers for the five QTI agent roles."""
from dataclasses import asdict
from ..models import InstrumentSpec,TradeIntent
from ..scout import build_snapshot
from ..lab import run_backtest
from ..walkforward import run_walk_forward
from ..shield import Shield
from ..journal import Journal
from .runtime import AgentBus,CoordinatorRuntime

def build_agent_team(*,journal=None,shield=None,strategies=None):
    journal=journal or Journal()
    shield=shield or Shield()
    strategies=strategies or {}
    bus=AgentBus(journal=journal)
    def scout(message):
        p=message.payload
        return build_snapshot(p["symbol"],p["timeframe"],p["bars"],
            p["data_received_at"],p.get("orderbook"),p.get("trades"),
            p.get("max_age_seconds",120))
    def lab(message):
        p=message.payload
        name=p.get("strategy_id")
        if name not in strategies:
            return {"status":"NO_REGISTERED_STRATEGY","strategy_id":name}
        spec=InstrumentSpec(**p["instrument_spec"])
        if p.get("walk_forward"):
            return run_walk_forward(p["bars"],{name:strategies[name]},spec,
                train_bars=p.get("train_bars",500),test_bars=p.get("test_bars",100),
                step_bars=p.get("step_bars"),starting_equity=p.get("starting_equity",4500),
                risk_pct=p.get("risk_pct",0.02))
        return run_backtest(p["bars"],strategies[name],spec,
            p.get("starting_equity",4500),p.get("risk_pct",0.02))
    def risk(message):
        p=message.payload
        approval=shield.approve(TradeIntent(**p["intent"]),
                                InstrumentSpec(**p["instrument_spec"]),
                                p.get("open_risk_usdt",0),
                                p.get("daily_realized_pnl_usdt",0))
        return asdict(approval)
    def journal_handler(message):
        p=message.payload
        return journal.record(p.get("event_type","agent_note"),p.get("payload",{}))
    def adaptive(message):
        proposal={"status":"PROPOSAL_ONLY","hypothesis":message.payload,
                  "requires_lab_validation":True,"requires_operator_approval":True,
                  "may_change_shield":False,"may_enable_live_trading":False}
        journal.record("adaptive_learning_proposal",proposal)
        return proposal
    for role,handler in (("Scout",scout),("Lab",lab),("Shield",risk),
                         ("Journal",journal_handler),("AdaptiveLearning",adaptive)):
        bus.register(role,handler)
    return CoordinatorRuntime(bus)
