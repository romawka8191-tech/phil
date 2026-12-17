"""Read-only Bybit V5 public WebSocket feed with heartbeat and reconnects.
No authentication, wallet, order or private-channel support is implemented.
"""
import asyncio
import json
import random
from datetime import datetime, timezone

_PUBLIC_URLS = {
    "spot": "wss://stream.bybit.com/v5/public/spot",
    "linear": "wss://stream.bybit.com/v5/public/linear",
    "inverse": "wss://stream.bybit.com/v5/public/inverse",
}

class BybitWebSocket:
    def __init__(self, category, topics, on_message, *,
                 connector=None, heartbeat_seconds=20, min_backoff=1,
                 max_backoff=30, random_source=None):
        if category not in _PUBLIC_URLS:
            raise ValueError("category must be spot, linear or inverse")
        if not topics or any(not isinstance(x,str) or not x for x in topics):
            raise ValueError("at least one non-empty public topic is required")
        if heartbeat_seconds <= 0 or min_backoff <= 0 or max_backoff < min_backoff:
            raise ValueError("invalid heartbeat or reconnect policy")
        self.category=category
        self.topics=list(dict.fromkeys(topics))
        self.on_message=on_message
        self.connector=connector
        self.heartbeat_seconds=heartbeat_seconds
        self.min_backoff=min_backoff
        self.max_backoff=max_backoff
        self.random_source=random_source or random.random
        self.reconnect_count=0
        self.last_message_at=None
        self.last_error=None

    async def _connect(self):
        if self.connector is not None:
            return await self.connector(_PUBLIC_URLS[self.category])
        try:
            from websockets.asyncio.client import connect
        except ImportError:
            try:
                from websockets.legacy.client import connect
            except ImportError as exc:
                raise RuntimeError("Install requirements.txt to enable Bybit WebSocket") from exc
        return await connect(_PUBLIC_URLS[self.category], ping_interval=20,
                             ping_timeout=20,
                             close_timeout=5, max_queue=1000)

    async def _heartbeat(self, ws):
        while True:
            await asyncio.sleep(self.heartbeat_seconds)
            await ws.send(json.dumps({"op":"ping"}))

    async def run_forever(self, stop_event):
        delay=self.min_backoff
        while not stop_event.is_set():
            heartbeat=None
            try:
                async with await self._connect() as ws:
                    for offset in range(0,len(self.topics),10):
                        await ws.send(json.dumps({"op":"subscribe","args":self.topics[offset:offset+10]}))
                        await asyncio.sleep(0.1)
                    heartbeat=asyncio.create_task(self._heartbeat(ws))
                    delay=self.min_backoff
                    async for raw in ws:
                        if stop_event.is_set():
                            break
                        message=json.loads(raw)
                        if not isinstance(message,dict):
                            raise ValueError("Bybit WebSocket message must be an object")
                        if message.get("op") in ("pong","subscribe"):
                            continue
                        message["_received_at"]=datetime.now(timezone.utc).isoformat()
                        self.last_message_at=message["_received_at"]
                        result=self.on_message(message)
                        if asyncio.iscoroutine(result):
                            await result
                    if not stop_event.is_set():
                        self.reconnect_count+=1
                        self.last_error="connection_closed"
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.last_error=type(exc).__name__
                self.reconnect_count+=1
            finally:
                if heartbeat is not None:
                    heartbeat.cancel()
                    try:
                        await heartbeat
                    except asyncio.CancelledError:
                        pass
            if stop_event.is_set():
                break
            jitter=0.8+0.4*float(self.random_source())
            wait=min(self.max_backoff,delay)*jitter
            try:
                await asyncio.wait_for(stop_event.wait(),timeout=wait)
            except asyncio.TimeoutError:
                pass
            delay=min(self.max_backoff,delay*2)

    @staticmethod
    def topics_for(symbol, interval="5", orderbook_depth=50, include_orderbook=True, include_trades=True):
        if not symbol or not symbol.isalnum():
            raise ValueError("invalid symbol")
        topics=[f"kline.{interval}.{symbol.upper()}"]
        if include_orderbook:
            topics.append(f"orderbook.{orderbook_depth}.{symbol.upper()}")
        if include_trades:
            topics.append(f"publicTrade.{symbol.upper()}")
        return topics
