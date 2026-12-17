"""Default deterministic handlers for the QTI agent team."""
from dataclasses import asdict
from datetime import datetime,timezone
from ..models import InstrumentSpec,TradeIntent,PaperPosition,utc_now_iso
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
    daily_pnl=0.0
    pnl_day=utc_now_iso()[:10]

    # Rebuild open paper positions and today's realized P&L after a service restart.
    for row in journal.read_all():
        event=row.get("event_type")
        payload=row.get("payload",{})
        if event=="paper_position_opened":
            position_data=payload.get("position")
            spec_data=payload.get("instrument_spec")
            if position_data and spec_data:
                position=PaperPosition(**position_data)
                positions[position.position_id]=position
                specs[position.position_id]=InstrumentSpec(**spec_data)
        elif event=="paper_position_closed":
            position_id=payload.get("position_id")
            if position_id:
                positions.pop(position_id,None)
                specs.pop(position_id,None)
            if str(row.get("ts","")).startswith(pnl_day):
                daily_pnl+=float(payload.get("net_pnl_usdt",0.0))

    def reset_daily_pnl():
        nonlocal daily_pnl,pnl_day
        today=utc_now_iso()[:10]
        if today!=pnl_day:
            daily_pnl=0.0
            pnl_day=today

    def close_paper_position(position,exit_price,reason):
        nonlocal daily_pnl
        result=paper.close_position(position,float(exit_price),specs[position.position_id],reason)
        daily_pnl+=result["net_pnl_usdt"]
        journal.record("paper_position_closed",{**result,"real_order_sent":False})
        return result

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
        nonlocal daily_pnl
        reset_daily_pnl()
        p=message.payload
        action=p.get("action","open")
        if action=="open":
            intent=TradeIntent(**p["intent"])
            spec=InstrumentSpec(**p["instrument_spec"])
            open_risk=sum(x.planned_risk_usdt for x in positions.values() if x.status=="open")
            approval=shield.approve(intent,spec,open_risk,daily_pnl)
            journal.record("shield_decision",asdict(approval))
            if not approval.approved:
                return {"status":"REJECTED_BY_SHIELD","reason":approval.reason,
                        "real_order_sent":False}
            position=paper.open_position(intent,spec,approval)
            positions[position.position_id]=position
            specs[position.position_id]=spec
            journal.record("paper_position_opened",{
                "position":asdict(position),"instrument_spec":asdict(spec),
                "real_order_sent":False,"execution_mode":"paper_only",
                "shield_approval":asdict(approval)})
            return {"status":"PAPER_OPENED","real_order_sent":False,
                    "position":asdict(position),"approval":asdict(approval)}
        if action=="close":
            position_id=p["position_id"]
            if position_id not in positions or positions[position_id].status!="open":
                return {"status":"POSITION_NOT_FOUND","real_order_sent":False}
            result=close_paper_position(positions[position_id],p["exit_price"],
                                        p.get("reason","manual_paper_close"))
            return {"status":"PAPER_CLOSED","real_order_sent":False,**result}
        if action=="update_bar":
            symbol=p["symbol"].upper()
            bar=p["bar"]
            op=float(bar["open"]); high=float(bar["high"]); low=float(bar["low"])
            closed=[]
            for position in list(positions.values()):
                if position.status!="open" or position.symbol!=symbol:
                    continue
                exit_price=None; reason=None
                if position.side=="long":
                    if op<=position.stop: exit_price=op; reason="stop_gap"
                    elif low<=position.stop: exit_price=position.stop; reason="stop"
                    elif op>=position.target: exit_price=position.target; reason="target_gap"
                    elif high>=position.target: exit_price=position.target; reason="target"
                else:
                    if op>=position.stop: exit_price=op; reason="stop_gap"
                    elif high>=position.stop: exit_price=position.stop; reason="stop"
                    elif op<=position.target: exit_price=position.target; reason="target_gap"
                    elif low<=position.target: exit_price=position.target; reason="target"
                if exit_price is not None:
                    result=close_paper_position(position,exit_price,reason)
                    closed.append(result)
            return {"status":"PAPER_BAR_PROCESSED","closed_positions":closed,
                    "real_order_sent":False}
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
