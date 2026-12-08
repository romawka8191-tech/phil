"""Paper research worker: consume Bybit public streams and persist normalized events."""
from datetime import datetime,timezone
from .adapters.bybit_ws import BybitWebSocket
from .storage import HistoricalStore

def _iso_ms(value):
    return datetime.fromtimestamp(int(value)/1000,tz=timezone.utc).isoformat()

async def run_bybit_stream(symbol,interval="5",category="linear",*,store=None,stop_event=None):
    """Run one public symbol stream until stop_event is set; no order capabilities."""
    import asyncio
    store=store or HistoricalStore()
    stop_event=stop_event or asyncio.Event()
    topics=BybitWebSocket.topics_for(symbol,interval)
    def persist(message):
        topic=message.get("topic","")
        data=message.get("data",[])
        ts=message.get("ts") or message.get("cts")
        if topic.startswith("kline.") and isinstance(data,list):
            closed=[]
            for row in data:
                if row.get("confirm") is True:
                    closed.append({"timestamp":_iso_ms(row["start"]),
                        "open":float(row["open"]),"high":float(row["high"]),
                        "low":float(row["low"]),"close":float(row["close"]),
                        "volume":float(row["volume"]),"source":"bybit_v5_ws"})
            if closed:
                store.upsert_bars("BYBIT",symbol,interval,closed)
        store.record_event("bybit_ws:"+topic,{"message":message},
                           venue="BYBIT",symbol=symbol,
                           timestamp=_iso_ms(ts) if ts else None)
    client=BybitWebSocket(category,topics,persist)
    await client.run_forever(stop_event)
    return {"symbol":symbol.upper(),"reconnect_count":client.reconnect_count,
            "last_message_at":client.last_message_at,"last_error":client.last_error}
