"""Twelve Data read-only adapter for XAU/USD, XAG/USD and FX context.
API key is read from TWELVEDATA_API_KEY; never hard-code credentials.
Prices are reference data, not guaranteed executable broker quotes.
"""
import json
import os
from datetime import datetime,timezone
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from .bybit_public import MarketDataError

BASE_URL="https://api.twelvedata.com"

class TwelveData:
    def __init__(self,api_key=None,base_url=BASE_URL,timeout=10):
        self.api_key=api_key or os.getenv("TWELVEDATA_API_KEY")
        self.base_url=base_url.rstrip("/")
        self.timeout=timeout
    def _get(self,path,params):
        if not self.api_key:
            raise MarketDataError("TWELVEDATA_API_KEY is not configured")
        query=dict(params); query["apikey"]=self.api_key
        request=Request(self.base_url+path+"?"+urlencode(query),
                        headers={"User-Agent":"QuantumTradingIntelligence/0.1"})
        try:
            with urlopen(request,timeout=self.timeout) as response:
                payload=json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise MarketDataError("Twelve Data request failed: "+type(exc).__name__) from exc
        if not isinstance(payload,dict) or payload.get("status")=="error" or "code" in payload:
            raise MarketDataError("Twelve Data rejected request: "+str(payload.get("message","unknown error")))
        return payload
    def quote(self,symbol,max_age_seconds=120):
        payload=self._get("/quote",{"symbol":symbol})
        try:
            price=float(payload["close"])
            stamp=datetime.fromisoformat(payload["datetime"]).replace(tzinfo=timezone.utc)
            if price<=0: raise ValueError()
        except (KeyError,TypeError,ValueError) as exc:
            raise MarketDataError("Malformed Twelve Data quote") from exc
        age=(datetime.now(timezone.utc)-stamp).total_seconds()
        if age < -5 or age > max_age_seconds:
            raise MarketDataError("Twelve Data quote is stale or future-dated")
        return {"symbol":symbol,"price":price,"timestamp":stamp.isoformat(),
                "received_at":datetime.now(timezone.utc).isoformat(),
                "age_seconds":age,"source":"twelvedata",
                "executable_quote":False}
    def bars(self,symbol,interval="5min",outputsize=500):
        if interval not in {"1min","5min","15min","30min","1h","4h","1day"}:
            raise ValueError("unsupported Twelve Data interval")
        if not 1<=int(outputsize)<=5000: raise ValueError("invalid outputsize")
        payload=self._get("/time_series",{"symbol":symbol,"interval":interval,
                                          "outputsize":int(outputsize),"timezone":"UTC"})
        values=payload.get("values")
        if not isinstance(values,list) or not values:
            raise MarketDataError("Twelve Data returned no bars")
        seconds={"1min":60,"5min":300,"15min":900,"30min":1800,"1h":3600,"4h":14400,"1day":86400}[interval]
        bars=[]
        try:
            for row in reversed(values):
                dt=datetime.fromisoformat(row["datetime"]).replace(tzinfo=timezone.utc)
                if dt.timestamp()+seconds>datetime.now(timezone.utc).timestamp():
                    continue
                o,h,l,c=map(float,(row["open"],row["high"],row["low"],row["close"]))
                volume=float(row.get("volume") or 0)
                if min(o,h,l,c)<=0 or volume<0 or h<max(o,l,c) or l>min(o,c):
                    raise ValueError("invalid OHLCV")
                bars.append({"timestamp":dt.isoformat(),"open":o,"high":h,"low":l,
                             "close":c,"volume":volume,"source":"twelvedata",
                             "symbol":symbol})
        except (KeyError,TypeError,ValueError) as exc:
            raise MarketDataError("Malformed Twelve Data OHLCV") from exc
        if not bars:
            raise MarketDataError("Twelve Data returned no closed bars")
        return bars
