"""Read-only Bybit V5 public market data adapter; no keys and no order methods."""
import json
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://api.bybit.com"
_ALLOWED = {"spot", "linear", "inverse"}

class MarketDataError(RuntimeError):
    pass

class BybitPublicData:
    def __init__(self, base_url=BASE_URL, timeout=8):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _get(self, path, params):
        url = self.base_url + path + "?" + urlencode(params)
        request = Request(url, headers={"User-Agent": "QuantumTradingIntelligence/0.1",
                                        "Accept": "application/json"})
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise MarketDataError(f"Bybit public data request failed: {type(exc).__name__}") from exc
        if payload.get("retCode") != 0:
            raise MarketDataError(f"Bybit API error: {payload.get('retCode')} {payload.get('retMsg')}")
        return payload.get("result", {})

    def klines(self, symbol, interval="5", category="spot", limit=200):
        if category not in _ALLOWED:
            raise ValueError("category must be spot, linear or inverse")
        if not symbol or not symbol.isalnum() or not (1 <= int(limit) <= 1000):
            raise ValueError("invalid symbol or limit")
        result = self._get("/v5/market/kline", {"category": category, "symbol": symbol.upper(),
                                                "interval": str(interval), "limit": int(limit)})
        rows = result.get("list")
        if not isinstance(rows, list) or not rows:
            raise MarketDataError("Bybit returned no candle rows")
        bars = []
        for row in reversed(rows):
            if not isinstance(row, list) or len(row) < 6:
                raise MarketDataError("Malformed candle row")
            try:
                ts = datetime.fromtimestamp(int(row[0]) / 1000, tz=timezone.utc).isoformat()
                o, h, low, c, volume = map(float, row[1:6])
            except (TypeError, ValueError, OverflowError) as exc:
                raise MarketDataError("Non-numeric candle data") from exc
            if min(o, h, low, c) <= 0 or volume < 0 or h < max(o, c, low) or low > min(o, c):
                raise MarketDataError("Invalid OHLCV values")
            bars.append({"timestamp": ts, "open": o, "high": h, "low": low,
                         "close": c, "volume": volume, "source": "bybit_v5"})
        return bars

    def ticker(self, symbol, category="spot"):
        if category not in _ALLOWED or not symbol or not symbol.isalnum():
            raise ValueError("invalid category or symbol")
        result = self._get("/v5/market/tickers", {"category": category, "symbol": symbol.upper()})
        rows = result.get("list")
        if not isinstance(rows, list) or len(rows) != 1:
            raise MarketDataError("Ticker missing or ambiguous")
        row = rows[0]
        try:
            bid, ask, last = float(row["bid1Price"]), float(row["ask1Price"]), float(row["lastPrice"])
        except (KeyError, TypeError, ValueError) as exc:
            raise MarketDataError("Malformed ticker") from exc
        if min(bid, ask, last) <= 0 or bid > ask:
            raise MarketDataError("Invalid bid/ask/last price")
        return {"symbol": symbol.upper(), "bid": bid, "ask": ask, "last": last,
                "timestamp": datetime.now(timezone.utc).isoformat(), "source": "bybit_v5"}
