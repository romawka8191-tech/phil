"""Read-only Bybit collector, Scout/Lab pipeline and Shield-gated paper execution."""
import asyncio
import math
from datetime import datetime,timezone
from dataclasses import asdict
from .adapters.bybit_ws import BybitWebSocket
from .storage import HistoricalStore
from .scout import build_snapshot
from .strategies import ema_atr_breakout
from .models import TradeIntent

def _iso_ms(value):
    return datetime.fromtimestamp(int(value)/1000,tz=timezone.utc).isoformat()

async def run_bybit_symbols(symbols,interval="5",category="spot",*,store=None,
                            stop_event=None,include_orderbook=True,include_trades=True,
                            coordinator=None,auto_paper=False,public_data=None):
    """One read-only public connection for a bounded batch of symbols."""
    store=store or HistoricalStore()
    stop_event=stop_event or asyncio.Event()
    normalized=list(dict.fromkeys(x.strip().upper() for x in symbols if x.strip()))
    if not normalized:
        raise ValueError("at least one Bybit symbol is required")
    topics=[]
    latest_books={}
    book_states={}
    trades_by_symbol={}
    specs={}
    last_lab_eval={}
    last_snapshot_at={}
    for symbol in normalized:
        topics.extend(BybitWebSocket.topics_for(symbol,interval,
            include_orderbook=include_orderbook,include_trades=include_trades))

    async def persist(message):
        topic=message.get("topic","")
        parts=topic.split(".")
        symbol=parts[-1].upper() if len(parts)>=2 else None
        data=message.get("data",[])
        ts=message.get("ts") or message.get("cts")
        if topic.startswith("orderbook.") and isinstance(data,dict) and symbol:
            book_type=message.get("type")
            if book_type=="snapshot":
                book_states[symbol]={"bids":{},"asks":{}}
            state=book_states.get(symbol)
            if state is not None and book_type in ("snapshot","delta"):
                try:
                    for side,key in (("bids","b"),("asks","a")):
                        for price,quantity in data.get(key,[]):
                            price=float(price); quantity=float(quantity)
                            if price<=0 or quantity<0: raise ValueError("invalid order book level")
                            if quantity==0: state[side].pop(price,None)
                            else: state[side][price]=quantity
                    book_ts=message.get("ts") or data.get("ts") or message.get("cts")
                    if book_ts:
                        latest_books[symbol]={
                            "bids":sorted(state["bids"].items(),key=lambda x:x[0],reverse=True),
                            "asks":sorted(state["asks"].items(),key=lambda x:x[0]),
                            "timestamp":_iso_ms(book_ts)}
                except (TypeError,ValueError):
                    latest_books.pop(symbol,None)
                    book_states.pop(symbol,None)
        if topic.startswith("publicTrade.") and isinstance(data,list) and symbol:
            bucket=trades_by_symbol.setdefault(symbol,[])
            for row in data:
                trade_ts=row.get("T") or ts
                if trade_ts:
                    try:
                        bucket.append({"price":float(row["p"]),"qty":float(row["v"]),
                                       "side":row["S"],"timestamp":_iso_ms(trade_ts)})
                    except (KeyError,TypeError,ValueError):
                        continue
            if len(bucket)>1000:
                del bucket[:-1000]
        if topic.startswith("kline.") and isinstance(data,list) and symbol:
            closed=[]
            for row in data:
                if row.get("confirm") is True:
                    closed.append({"timestamp":_iso_ms(row["start"]),
                        "open":float(row["open"]),"high":float(row["high"]),
                        "low":float(row["low"]),"close":float(row["close"]),
                        "volume":float(row["volume"]),"source":"bybit_v5_ws"})
            if closed:
                store.upsert_bars("BYBIT",symbol,interval,closed)
                for bar in closed:
                    if coordinator is not None:
                        coordinator.request("Pilot","update_bar",{"action":"update_bar",
                            "symbol":symbol,"bar":bar})
                bars=store.load_bars("BYBIT",symbol,interval,limit=1200)
                if len(bars)>=50:
                    received=message.get("_received_at") or datetime.now(timezone.utc).isoformat()
                    book=latest_books.get(symbol)
                    if book:
                        book_age=(datetime.now(timezone.utc)-datetime.fromisoformat(book["timestamp"])).total_seconds()
                        if book_age< -5 or book_age>120: book=None
                    recent=trades_by_symbol.get(symbol,[])
                    recent=[t for t in recent if 0 <= (datetime.now(timezone.utc)-datetime.fromisoformat(t["timestamp"])).total_seconds() <= 120]
                    try:
                        payload={"symbol":symbol,"timeframe":interval,"bars":bars,
                                 "data_received_at":received,"orderbook":book,
                                 "trades":recent or None,"max_age_seconds":120}
                        if coordinator is not None:
                            scout_result=coordinator.request("Scout","scan",payload)
                            snapshot=scout_result["snapshot"]
                            candidate=scout_result["candidate"]
                            decision=scout_result["decision"]
                        else:
                            snapshot=build_snapshot(symbol,interval,bars,received,
                                orderbook=book,trades=recent or None,max_age_seconds=120)
                            candidate=ema_atr_breakout(bars)
                            decision="REQUIRES_LAB_AND_SHIELD" if candidate else "NO_SETUP"
                        now=datetime.now(timezone.utc)
                        snapshot_due=(symbol not in last_snapshot_at or
                                      (now-last_snapshot_at[symbol]).total_seconds()>=3600)
                        if candidate or snapshot_due:
                            store.record_event("scout_snapshot",snapshot,venue="BYBIT",
                                               symbol=symbol,timestamp=received)
                            last_snapshot_at[symbol]=now
                        if candidate:
                            store.record_event("scout_candidate",{
                                "candidate":candidate,"snapshot_as_of":snapshot["as_of"],
                                "decision":decision,"execution_allowed":False
                            },venue="BYBIT",symbol=symbol,timestamp=received)
                            now=datetime.now(timezone.utc)
                            lab_due=(symbol not in last_lab_eval or
                                     (now-last_lab_eval[symbol]).total_seconds()>=3600)
                            if (auto_paper and coordinator is not None and public_data is not None
                                    and len(bars)>=800 and lab_due):
                                last_lab_eval[symbol]=now
                                try:
                                    spec=specs.get(symbol)
                                    if spec is None:
                                        spec=await asyncio.to_thread(
                                            public_data.instrument_spec,symbol,category,0.001,2.0)
                                        specs[symbol]=spec
                                    lab_result=coordinator.request("Lab","backtest",{
                                        "strategy_id":candidate["strategy_id"],"walk_forward":True,
                                        "bars":bars,"instrument_spec":asdict(spec),
                                        "train_bars":500,"test_bars":100,"step_bars":100,
                                        "starting_equity":4500.0,"risk_pct":0.01})
                                    folds=[x for x in lab_result.get("folds",[])
                                           if x.get("status")=="OOS_EVALUATED"]
                                    pf=lab_result.get("oos_profit_factor")
                                    max_dd=max((x.get("oos_max_drawdown_pct",100.0)
                                                for x in folds),default=100.0)
                                    passed=(len(folds)>=3 and lab_result.get("oos_trade_count",0)>=20
                                            and pf is not None and pf>=1.2
                                            and lab_result.get("oos_net_pnl",0)>0 and max_dd<=10.0)
                                    store.record_event("lab_walk_forward_verdict",{
                                        "strategy_id":candidate["strategy_id"],
                                        "passed":passed,"folds":len(folds),
                                        "oos_trade_count":lab_result.get("oos_trade_count",0),
                                        "oos_profit_factor":pf,"oos_net_pnl":lab_result.get("oos_net_pnl",0),
                                        "max_oos_drawdown_pct":max_dd,
                                        "criteria":{"min_folds":3,"min_oos_trades":20,
                                                    "min_profit_factor":1.2,"max_drawdown_pct":10.0}
                                    },venue="BYBIT",symbol=symbol,timestamp=received)
                                    if passed:
                                        tick=spec.price_tick
                                        entry=round(float(bars[-1]["close"])/tick)*tick
                                        if candidate["side"]=="long":
                                            stop=math.floor(candidate["stop"]/tick+1e-12)*tick
                                            target=math.ceil(candidate["target"]/tick-1e-12)*tick
                                        else:
                                            stop=math.ceil(candidate["stop"]/tick-1e-12)*tick
                                            target=math.floor(candidate["target"]/tick+1e-12)*tick
                                        intent=TradeIntent(
                                            signal_id=candidate["signal_id"],symbol=symbol,
                                            side=candidate["side"],entry=entry,stop=stop,target=target,
                                            timeframe=interval,strategy_id=candidate["strategy_id"],
                                            strategy_version=candidate["strategy_version"],
                                            created_at=received,data_timestamp=received,
                                            rationale="Walk-forward passed; paper-only candidate")
                                        pilot=coordinator.request("Pilot","open",{
                                            "action":"open","intent":asdict(intent),
                                            "instrument_spec":asdict(spec)})
                                    else:
                                        pilot={"status":"NOT_PROMOTED_BY_LAB","real_order_sent":False}
                                    store.record_event("paper_auto_decision",{
                                        "lab_passed":passed,"pilot":pilot,
                                        "real_order_sent":False
                                    },venue="BYBIT",symbol=symbol,timestamp=received)
                                except Exception as exc:
                                    store.record_event("auto_paper_pipeline_error",
                                        {"error":type(exc).__name__},venue="BYBIT",
                                        symbol=symbol,timestamp=received)
                    except Exception as exc:
                        store.record_event("scout_snapshot_error",{"error":type(exc).__name__},
                                           venue="BYBIT",symbol=symbol,timestamp=received)
    client=BybitWebSocket(category,topics,persist)
    await client.run_forever(stop_event)
    return {"symbols":normalized,"reconnect_count":client.reconnect_count,
            "last_message_at":client.last_message_at,"last_error":client.last_error}

async def run_bybit_stream(symbol,interval="5",category="spot",*,store=None,stop_event=None):
    return await run_bybit_symbols([symbol],interval,category,store=store,stop_event=stop_event)

async def run_twelvedata_polling(symbols,interval="5min",*,store=None,stop_event=None,poll_seconds=60):
    """Poll closed metals/FX bars from Twelve Data; API key and plan are operator supplied."""
    store=store or HistoricalStore()
    stop_event=stop_event or asyncio.Event()
    from .adapters.twelvedata import TwelveData
    client=TwelveData()
    while not stop_event.is_set():
        for symbol in symbols:
            if stop_event.is_set(): break
            try:
                bars=await asyncio.to_thread(client.bars,symbol,interval,500)
                store.upsert_bars("TWELVEDATA",symbol,interval,bars)
                store.record_event("reference_feed_update",{"bar_count":len(bars),"source":"twelvedata"},
                                   venue="TWELVEDATA",symbol=symbol,timestamp=bars[-1]["timestamp"])
            except Exception as exc:
                store.record_event("reference_feed_error",{"error":type(exc).__name__},
                                   venue="TWELVEDATA",symbol=symbol)
        try:
            await asyncio.wait_for(stop_event.wait(),timeout=poll_seconds)
        except asyncio.TimeoutError:
            pass
    return {"symbols":list(symbols),"source":"twelvedata","stopped":True}
