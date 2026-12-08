"""Scout feature snapshot. Read-only context; deliberately does not emit trade signals."""
from datetime import datetime, timezone
import math
from .indicators import (ema, rsi, atr, vwap, volume_zscore, macd, bollinger,
                         donchian, obv, mfi)
from .orderflow import (order_book_metrics, detect_liquidity_walls,
                        trade_delta, cumulative_delta, large_trade_alerts)

def _parse_time(value):
    dt=datetime.fromisoformat(value.replace("Z","+00:00"))
    if dt.tzinfo is None:
        dt=dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)

def build_snapshot(symbol, timeframe, bars, data_received_at, orderbook=None,
                   trades=None, max_age_seconds=120):
    """Build a reproducible snapshot from already-fetched, timestamped market data."""
    if not symbol or not timeframe or len(bars)<50:
        raise ValueError("symbol/timeframe and at least 50 OHLCV bars are required")
    if not math.isfinite(max_age_seconds) or max_age_seconds<=0:
        raise ValueError("max_age_seconds must be finite and positive")
    received=_parse_time(data_received_at)
    age=(datetime.now(timezone.utc)-received).total_seconds()
    if age < -5 or age > max_age_seconds:
        raise ValueError("market data is stale or future-dated")
    required=("timestamp","open","high","low","close","volume")
    previous=None
    for bar in bars:
        if any(k not in bar for k in required):
            raise ValueError("incomplete OHLCV bar")
        ts=_parse_time(bar["timestamp"])
        if previous is not None and ts<=previous:
            raise ValueError("OHLCV bars must be strictly chronological")
        previous=ts
        o,h,l,c,v=(float(bar[k]) for k in ("open","high","low","close","volume"))
        if not all(math.isfinite(x) for x in (o,h,l,c,v)) or min(o,h,l,c)<=0 or v<0:
            raise ValueError("invalid OHLCV values")
        if h<max(o,l,c) or l>min(o,c):
            raise ValueError("inconsistent OHLC values")
    closes=[float(x["close"]) for x in bars]
    volumes=[float(x["volume"]) for x in bars]
    latest=closes[-1]
    ema20=ema(closes,20); ema50=ema(closes,50)
    atr14=atr(bars,14)
    atr_pct=(atr14/latest*100) if atr14 is not None else None
    if atr_pct is not None and atr_pct>=2.0:
        regime="high_volatility"
    elif ema20 is not None and ema50 is not None and ema20>ema50:
        regime="uptrend_context"
    elif ema20 is not None and ema50 is not None and ema20<ema50:
        regime="downtrend_context"
    else:
        regime="unclassified"
    features={
        "ema20":ema20,"ema50":ema50,"rsi14":rsi(closes,14),
        "atr14":atr14,"atr_pct":atr_pct,"vwap":vwap(bars),
        "volume_zscore20":volume_zscore(volumes,20),
        "macd":macd(closes),"bollinger20":bollinger(closes,20),
        "donchian20":donchian(bars,20),"obv":obv(bars),"mfi14":mfi(bars,14)
    }
    flow={}
    if orderbook is not None:
        if not orderbook.get("timestamp"):
            raise ValueError("order book timestamp is required")
        book_age=(datetime.now(timezone.utc)-_parse_time(orderbook["timestamp"])).total_seconds()
        if book_age < -5 or book_age > max_age_seconds:
            raise ValueError("order book snapshot is stale or future-dated")
        flow["book_age_seconds"]=round(book_age,3)
        flow["book"]=order_book_metrics(orderbook["bids"],orderbook["asks"])
        flow["bid_walls"]=detect_liquidity_walls(orderbook["bids"],"bid")
        flow["ask_walls"]=detect_liquidity_walls(orderbook["asks"],"ask")
        flow["book_timestamp"]=orderbook.get("timestamp")
    if trades is not None:
        if trades:
            if any(not t.get("timestamp") for t in trades):
                raise ValueError("trade timestamps are required")
            newest=max(_parse_time(t["timestamp"]) for t in trades)
            trade_age=(datetime.now(timezone.utc)-newest).total_seconds()
            if trade_age < -5:
                raise ValueError("trade snapshot is future-dated")
            flow["trade_age_seconds"]=round(trade_age,3)
            if trade_age > max_age_seconds:
                flow["trades_status"]="STALE_SKIPPED"
            else:
                flow["delta"]=trade_delta(trades)
                flow["cvd"]=cumulative_delta(trades)
                flow["large_prints"]=large_trade_alerts(trades)
        else:
            flow["trades_status"]="NO_TRADES"
    return {
        "symbol":symbol.upper(),"timeframe":timeframe,
        "as_of":received.isoformat(),"data_age_seconds":round(age,3),
        "bar_timestamp":bars[-1]["timestamp"],"last_price":latest,
        "regime_context":regime,"features":features,"orderflow":flow,
        "decision":"CONTEXT_ONLY_NO_EXECUTABLE_SIGNAL",
        "warning":"Indicators and regime labels are descriptive features, not a forecast or validated trading edge."
    }
