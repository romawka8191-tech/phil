"""Read-only Yahoo Finance chart adapter for metals, FX and macro context.
This is a secondary context source, not a broker execution-price guarantee."""
import json
from datetime import datetime, timezone
from urllib.parse import quote
from urllib.request import Request, urlopen
from .bybit_public import MarketDataError

BASE_URL="https://query1.finance.yahoo.com/v8/finance/chart"
_ALLOWED_INTERVALS={"1m","2m","5m","15m","30m","60m","90m","1h","1d","5d","1wk","1mo","3mo"}
_ALLOWED_RANGES={"1d","5d","1mo","3mo","6mo","1y","2y","5y","10y","ytd","max"}

class YahooChartData:
    def __init__(self,base_url=BASE_URL,timeout=10):
        self.base_url=base_url.rstrip("/"); self.timeout=timeout
    def bars(self,symbol,interval="5m",range_="5d"):
        if not symbol or interval not in _ALLOWED_INTERVALS or range_ not in _ALLOWED_RANGES:
            raise ValueError("invalid Yahoo symbol, interval or range")
        url=f"{self.base_url}/{quote(symbol,safe='')}?interval={interval}&range={range_}"
        req=Request(url,headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"})
        try:
            with urlopen(req,timeout=self.timeout) as response:
                payload=json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise MarketDataError(f"Yahoo chart request failed: {type(exc).__name__}") from exc
        try:
            result=payload["chart"]["result"][0]
            timestamps=result["timestamp"]
            quote_data=result["indicators"]["quote"][0]
        except (KeyError,IndexError,TypeError) as exc:
            error=payload.get("chart",{}).get("error") if isinstance(payload,dict) else None
            raise MarketDataError(f"Yahoo chart data unavailable: {error or 'malformed response'}") from exc
        bars=[]
        for i,ts in enumerate(timestamps):
            try:
                o=quote_data["open"][i]; h=quote_data["high"][i]; low=quote_data["low"][i]
                c=quote_data["close"][i]; vol=quote_data["volume"][i]
                if None in (o,h,low,c):
                    continue
                vol=0.0 if vol is None else vol
                o,h,low,c,vol=map(float,(o,h,low,c,vol))
                if min(o,h,low,c)<=0 or vol<0 or h<max(o,low,c) or low>min(o,c):
                    raise ValueError("invalid OHLCV")
                bars.append({"timestamp":datetime.fromtimestamp(int(ts),tz=timezone.utc).isoformat(),
                             "open":o,"high":h,"low":low,"close":c,"volume":vol,
                             "source":"yahoo_chart","symbol":symbol})
            except (IndexError,TypeError,ValueError,OverflowError) as exc:
                raise MarketDataError("Malformed Yahoo OHLCV row") from exc
        if not bars:
            raise MarketDataError("Yahoo returned no complete OHLCV bars")
        return bars
