"""Read-only Bybit V5 public market data adapter; no keys and no order methods."""
import json
import math
from datetime import datetime, timezone, timedelta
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
        result=payload.get("result", {})
        if isinstance(result, dict):
            result["_server_time_ms"]=payload.get("time")
        return result

    @staticmethod
    def _candle_end(start, interval):
        if interval.isdigit() and int(interval) in (1,3,5,15,30,60,120,240,360,720):
            return start+timedelta(minutes=int(interval))
        if interval=="D": return start+timedelta(days=1)
        if interval=="W": return start+timedelta(days=7)
        if interval=="M":
            year=start.year+(1 if start.month==12 else 0)
            month=1 if start.month==12 else start.month+1
            return datetime(year,month,1,tzinfo=timezone.utc)
        raise ValueError("unsupported Bybit kline interval")

    def klines(self, symbol, interval="5", category="spot", limit=200, include_open_candle=False):
        if category not in _ALLOWED:
            raise ValueError("category must be spot, linear or inverse")
        if interval not in {"1","3","5","15","30","60","120","240","360","720","D","W","M"}:
            raise ValueError("unsupported Bybit kline interval")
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
                start = datetime.fromtimestamp(int(row[0]) / 1000, tz=timezone.utc)
                if not include_open_candle and datetime.now(timezone.utc) < self._candle_end(start,interval):
                    continue
                ts = start.isoformat()
                o, h, low, c, volume = map(float, row[1:6])
            except (TypeError, ValueError, OverflowError) as exc:
                raise MarketDataError("Non-numeric candle data") from exc
            if min(o, h, low, c) <= 0 or volume < 0 or h < max(o, c, low) or low > min(o, c):
                raise MarketDataError("Invalid OHLCV values")
            bars.append({"timestamp": ts, "open": o, "high": h, "low": low,
                         "close": c, "volume": volume, "source": "bybit_v5"})
        if not bars:
            raise MarketDataError("No closed Bybit candles available")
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
        try:
            server_time=datetime.fromtimestamp(int(result["_server_time_ms"])/1000,tz=timezone.utc).isoformat()
        except (KeyError,TypeError,ValueError,OverflowError) as exc:
            raise MarketDataError("Ticker response has no valid exchange timestamp") from exc
        return {"symbol": symbol.upper(), "bid": bid, "ask": ask, "last": last,
                "timestamp": server_time, "received_at": datetime.now(timezone.utc).isoformat(),
                "source": "bybit_v5"}

    @staticmethod
    def _require_derivative(category):
        if category not in ("linear", "inverse"):
            raise ValueError("this endpoint requires linear or inverse category")

    def orderbook(self, symbol, category="spot", limit=50):
        if category not in _ALLOWED or not symbol or not symbol.isalnum():
            raise ValueError("invalid category or symbol")
        result=self._get("/v5/market/orderbook", {"category":category,"symbol":symbol.upper(),"limit":int(limit)})
        try:
            bids=[(float(x[0]),float(x[1])) for x in result["b"]]
            asks=[(float(x[0]),float(x[1])) for x in result["a"]]
            ts=datetime.fromtimestamp(int(result["ts"])/1000,tz=timezone.utc).isoformat()
        except (KeyError,TypeError,ValueError,IndexError) as exc:
            raise MarketDataError("Malformed order-book snapshot") from exc
        if not bids or not asks or bids[0][0] >= asks[0][0] or any(p<=0 or q<0 for p,q in bids+asks):
            raise MarketDataError("Invalid or crossed order book")
        return {"symbol":symbol.upper(),"bids":bids,"asks":asks,"timestamp":ts,"source":"bybit_v5"}

    def recent_trades(self, symbol, category="spot", limit=100):
        if category not in _ALLOWED or not symbol or not symbol.isalnum():
            raise ValueError("invalid category or symbol")
        result=self._get("/v5/market/recent-trade", {"category":category,"symbol":symbol.upper(),"limit":int(limit)})
        rows=result.get("list")
        if not isinstance(rows,list):
            raise MarketDataError("Malformed recent-trades response")
        trades=[]
        try:
            for x in rows:
                trades.append({"price":float(x["price"]),"qty":float(x["size"]),
                               "side":x["side"],"timestamp":datetime.fromtimestamp(int(x["time"])/1000,tz=timezone.utc).isoformat()})
        except (KeyError,TypeError,ValueError) as exc:
            raise MarketDataError("Malformed recent trade") from exc
        if any(t["price"]<=0 or t["qty"]<0 or t["side"] not in ("Buy","Sell") for t in trades):
            raise MarketDataError("Invalid recent trade values")
        return trades

    def open_interest(self, symbol, category="linear", interval="5min", limit=50):
        self._require_derivative(category)
        result=self._get("/v5/market/open-interest", {"category":category,"symbol":symbol.upper(),
                                                       "intervalTime":interval,"limit":int(limit)})
        rows=result.get("list")
        if not isinstance(rows,list) or not rows:
            raise MarketDataError("Open-interest history unavailable")
        try:
            return [{"timestamp":datetime.fromtimestamp(int(x["timestamp"])/1000,tz=timezone.utc).isoformat(),
                     "open_interest":float(x["openInterest"])} for x in reversed(rows)]
        except (KeyError,TypeError,ValueError) as exc:
            raise MarketDataError("Malformed open-interest history") from exc

    def funding_history(self, symbol, category="linear", limit=50):
        self._require_derivative(category)
        result=self._get("/v5/market/funding/history", {"category":category,"symbol":symbol.upper(),"limit":int(limit)})
        rows=result.get("list")
        if not isinstance(rows,list) or not rows:
            raise MarketDataError("Funding history unavailable")
        try:
            return [{"timestamp":datetime.fromtimestamp(int(x["fundingRateTimestamp"])/1000,tz=timezone.utc).isoformat(),
                     "funding_rate":float(x["fundingRate"])} for x in reversed(rows)]
        except (KeyError,TypeError,ValueError) as exc:
            raise MarketDataError("Malformed funding history") from exc

    def long_short_ratio(self, symbol, category="linear", period="5min", limit=50):
        self._require_derivative(category)
        result=self._get("/v5/market/account-ratio", {"category":category,"symbol":symbol.upper(),
                                                      "period":period,"limit":int(limit)})
        rows=result.get("list")
        if not isinstance(rows,list) or not rows:
            raise MarketDataError("Long/short ratio unavailable")
        try:
            out=[{"timestamp":datetime.fromtimestamp(int(x["timestamp"])/1000,tz=timezone.utc).isoformat(),
                  "buy_ratio":float(x["buyRatio"]),"sell_ratio":float(x["sellRatio"])} for x in reversed(rows)]
        except (KeyError,TypeError,ValueError) as exc:
            raise MarketDataError("Malformed long/short ratio") from exc
        if any(x["buy_ratio"]<0 or x["sell_ratio"]<0 for x in out):
            raise MarketDataError("Negative long/short ratio")
        return out


    def tickers(self, category="spot"):
        """Return public 24h turnover metadata for all active symbols in a category."""
        if category not in _ALLOWED:
            raise ValueError("category must be spot, linear or inverse")
        result=self._get("/v5/market/tickers", {"category":category})
        rows=result.get("list")
        if not isinstance(rows,list):
            raise MarketDataError("Malformed Bybit ticker catalog")
        output=[]
        try:
            for row in rows:
                symbol=row["symbol"]
                turnover=float(row.get("turnover24h",0) or 0)
                volume=float(row.get("volume24h",0) or 0)
                last=float(row.get("lastPrice",0) or 0)
                if symbol and turnover>=0 and volume>=0 and last>=0:
                    output.append({"symbol":symbol,"turnover_24h":turnover,
                                   "volume_24h":volume,"last_price":last})
        except (KeyError,TypeError,ValueError) as exc:
            raise MarketDataError("Malformed ticker row") from exc
        return sorted(output,key=lambda x:x["turnover_24h"],reverse=True)

    def instrument_spec(self, symbol, category="spot", fee_rate=None, slippage_bps=2.0):
        """Fetch exchange lot/tick limits. Fee rate must be supplied from the user's fee tier."""
        if category not in ("spot", "linear"):
            raise ValueError("paper sizing supports only spot and linear instruments")
        if not symbol or not symbol.isalnum() or fee_rate is None:
            raise ValueError("symbol and explicit fee_rate are required")
        try:
            fee_rate=float(fee_rate); slippage_bps=float(slippage_bps)
        except (TypeError,ValueError) as exc:
            raise ValueError("fee and slippage assumptions must be numeric") from exc
        if not math.isfinite(fee_rate) or not math.isfinite(slippage_bps) or fee_rate < 0 or slippage_bps < 0:
            raise ValueError("fee and slippage assumptions must be finite and non-negative")
        result=self._get("/v5/market/instruments-info", {"category":category,"symbol":symbol.upper()})
        rows=result.get("list")
        if not isinstance(rows,list) or len(rows)!=1:
            raise MarketDataError("Instrument specification missing or ambiguous")
        row=rows[0]
        if row.get("status") != "Trading":
            raise MarketDataError("Instrument is not currently trading")
        try:
            lot=row["lotSizeFilter"]; price=row["priceFilter"]
            tick=float(price["tickSize"])
            if category=="spot":
                qty_step=float(lot["basePrecision"])
                # Bybit marks spot minOrderQty as deprecated; minOrderAmt is authoritative.
                min_qty=qty_step
                min_notional=float(lot["minOrderAmt"])
            else:
                qty_step=float(lot["qtyStep"])
                min_qty=float(lot["minOrderQty"])
                min_notional=float(lot["minNotionalValue"])
        except (KeyError,TypeError,ValueError) as exc:
            raise MarketDataError("Incomplete instrument lot/tick metadata") from exc
        if not all(math.isfinite(x) and x>0 for x in (tick,qty_step,min_qty,min_notional)):
            raise MarketDataError("Invalid instrument lot/tick metadata")
        from ..models import InstrumentSpec
        return InstrumentSpec(symbol=symbol.upper(),venue="BYBIT",
                              asset_class="crypto",market_type=category,
                              contract_multiplier=1.0,qty_step=qty_step,
                              min_qty=min_qty,min_notional=min_notional,
                              fee_rate=float(fee_rate),slippage_bps=float(slippage_bps),
                              price_tick=tick)

    def instruments(self, category="spot", limit=1000, max_pages=10):
        """Enumerate active Bybit spot/linear symbols using public pagination."""
        if category not in ("spot","linear") or not 1<=int(limit)<=1000 or not 1<=int(max_pages)<=100:
            raise ValueError("invalid instrument catalog parameters")
        cursor=None; output=[]; pages=0
        while pages<max_pages:
            params={"category":category}
            if category!="spot":
                params["limit"]=int(limit)
                if cursor: params["cursor"]=cursor
            result=self._get("/v5/market/instruments-info",params)
            rows=result.get("list")
            if not isinstance(rows,list):
                raise MarketDataError("Malformed Bybit instrument catalog")
            for row in rows:
                if row.get("status")!="Trading":
                    continue
                try:
                    output.append({"symbol":row["symbol"],"base_coin":row.get("baseCoin"),
                                   "quote_coin":row.get("quoteCoin"),
                                   "tick_size":float(row["priceFilter"]["tickSize"]),
                                   "market_type":category,"venue":"BYBIT"})
                except (KeyError,TypeError,ValueError) as exc:
                    raise MarketDataError("Malformed Bybit instrument metadata") from exc
            pages+=1
            if category=="spot":
                cursor=None
                break
            cursor=result.get("nextPageCursor")
            if not cursor: break
        if not output:
            raise MarketDataError("No active Bybit instruments found")
        return {"category":category,"instruments":output,"pages_read":pages,
                "complete":not bool(cursor)}
