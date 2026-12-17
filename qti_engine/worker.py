"""Paper research worker: consume Bybit public streams and persist normalized events."""
import asyncio
from datetime import datetime,timezone
from .adapters.bybit_ws import BybitWebSocket
from .storage import HistoricalStore
from .scout import build_snapshot
from .strategies import ema_atr_breakout

def _iso_ms(value):
    return datetime.fromtimestamp(int(value)/1000,tz=timezone.utc).isoformat()

async def run_bybit_symbols(symbols,interval="5",category="spot",*,store=None,stop_event=None,include_orderbook=True,include_trades=True,coordinator=None):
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
    for symbol in normalized:
        topics.extend(BybitWebSocket.topics_for(symbol,interval,
            include_orderbook=include_orderbook,include_trades=include_trades))
    def persist(message):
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
                    bucket.append({"price":float(row["p"]),"qty":float(row["v"]),
                                   "side":row["S"],"timestamp":_iso_ms(trade_ts)})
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
                bars=store.load_bars("BYBIT",symbol,interval,limit=120)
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
                            snapshot=build_snapshot(symbol,interval,bars,received,orderbook=book,
                                                     trades=recent or None,max_age_seconds=120)
                            candidate=ema_atr_breakout(bars)
                            decision="REQUIRES_LAB_AND_SHIELD" if candidate else "NO_SETUP"
                        store.record_event("scout_snapshot",snapshot,venue="BYBIT",
                                           symbol=symbol,timestamp=received)
                        if candidate:
                            store.record_event("scout_candidate",{
                                "candidate":candidate,"snapshot_as_of":snapshot["as_of"],
                                "decision":decision,"execution_allowed":False
                            },venue="BYBIT",symbol=symbol,timestamp=received)
                    except Exception as exc:
                        store.record_event("scout_snapshot_error",{"error":type(exc).__name__},
                                           venue="BYBIT",symbol=symbol,timestamp=received)
        if topic.startswith("kline.") and isinstance(data,list) and symbol and closed:
            store.record_event("bybit_kline_closed",{"bars_saved":len(closed)},
                               venue="BYBIT",symbol=symbol,
                               timestamp=_iso_ms(ts) if ts else None)
    client=BybitWebSocket(category,topics,persist)
    await client.run_forever(stop_event)
    return {"symbols":normalized,"reconnect_count":client.reconnect_count,
            "last_message_at":client.last_message_at,"last_error":client.last_error}

async def run_bybit_stream(symbol,interval="5",category="spot",*,store=None,stop_event=None):
    return await run_bybit_symbols([symbol],interval,category,store=store,stop_event=stop_event)


async def run_twelvedata_polling(symbols,interval="5min",*,store=None,stop_event=None,poll_seconds=60):
    """Poll closed metals/FX bars from Twelve Data; API key and plan are operator supplied."""
    import os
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
