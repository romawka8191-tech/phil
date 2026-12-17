"""Default deterministic handlers for the QTI agent team."""
from dataclasses import asdict
from ..models import InstrumentSpec,TradeIntent
from ..scout import build_snapshot
from ..lab import run_backtest
from ..walkforward import run_walk_forward
from ..shield import Shield
from ..journal import Journal
from ..paper import PaperEngine
from .runtime import AgentBus,CoordinatorRuntime

def build_agent_team(*,journal=None,shield=None,strategies=None):
    journal=journal or Journal()
    shield=shield or Shield()
    if strategies is None:
        from ..strategies import ema_atr_breakout
        strategies={"ema_atr_breakout_v1":ema_atr_breakout}
    paper=PaperEngine()
    positions={}
    specs={}
    bus=AgentBus(journal=journal)
    def scout(message):
        p=message.payload
        snapshot=build_snapshot(p["symbol"],p["timeframe"],p["bars"],
            p["data_received_at"],p.get("orderbook"),p.get("trades"),
            p.get("max_age_seconds",120))
        from ..strategies import ema_atr_breakout
        candidate=ema_atr_breakout(p["bars"])
        return {"snapshot":snapshot,"candidate":candidate,
                "decision":"REQUIRES_LAB_AND_SHIELD" if candidate else "NO_SETUP",
                "execution_allowed":False}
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
        result=asdict(approval)
        journal.record("shield_decision",result)
        return result
    def pilot(message):
        p=message.payload
        action=p.get("action","open")
        if action=="open":
            intent=TradeIntent(**p["intent"])
            spec=InstrumentSpec(**p["instrument_spec"])
            approval=shield.approve(intent,spec,p.get("open_risk_usdt",0),
                                    p.get("daily_realized_pnl_usdt",0))
            journal.record("shield_decision",asdict(approval))
            if not approval.approved:
                return {"status":"REJECTED_BY_SHIELD","reason":approval.reason,
                        "real_order_sent":False}
            position=paper.open_position(intent,spec,approval)
            positions[position.position_id]=position
            specs[position.position_id]=spec
            journal.record("paper_position_opened",{
                "position":asdict(position),"real_order_sent":False,
                "execution_mode":"paper_only","shield_approval":asdict(approval)})
            return {"status":"PAPER_OPENED","real_order_sent":False,
                    "position":asdict(position),"approval":asdict(approval)}
        if action=="close":
            position_id=p["position_id"]
            if position_id not in positions:
                return {"status":"POSITION_NOT_FOUND","real_order_sent":False}
            position=positions[position_id]
            result=paper.close_position(position,float(p["exit_price"]),
                                        specs[position_id],p.get("reason","manual_paper_close"))
            journal.record("paper_position_closed",{**result,"real_order_sent":False})
            return {"status":"PAPER_CLOSED","real_order_sent":False,**result}
        return {"status":"UNKNOWN_PILOT_ACTION","real_order_sent":False}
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
                         ("Pilot",pilot),("Journal",journal_handler),
                         ("AdaptiveLearning",adaptive)):
        bus.register(role,handler)
    return CoordinatorRuntime(bus)
