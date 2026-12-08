"""Small deterministic feature primitives; all inputs must be historical/as-of data."""
from math import sqrt

def ema(values, period):
    if period < 1 or len(values) < period:
        return None
    alpha = 2 / (period + 1)
    value = sum(values[:period]) / period
    for x in values[period:]:
        value = alpha * x + (1 - alpha) * value
    return value

def rsi(closes, period=14):
    if period < 1 or len(closes) <= period:
        return None
    changes = [closes[i] - closes[i-1] for i in range(1, len(closes))]
    gains = sum(max(x, 0) for x in changes[:period]) / period
    losses = sum(max(-x, 0) for x in changes[:period]) / period
    for x in changes[period:]:
        gains = (gains * (period - 1) + max(x, 0)) / period
        losses = (losses * (period - 1) + max(-x, 0)) / period
    if losses == 0:
        return 100.0 if gains > 0 else 50.0
    return 100 - 100 / (1 + gains / losses)

def atr(bars, period=14):
    if period < 1 or len(bars) <= period:
        return None
    trs=[]
    for i, b in enumerate(bars):
        prev = bars[i-1]["close"] if i else b["close"]
        trs.append(max(b["high"]-b["low"], abs(b["high"]-prev), abs(b["low"]-prev)))
    value = sum(trs[1:period+1]) / period
    for tr in trs[period+1:]:
        value = (value * (period - 1) + tr) / period
    return value

def vwap(bars):
    volume = sum(float(b["volume"]) for b in bars)
    if volume <= 0:
        return None
    return sum(((float(b["high"])+float(b["low"])+float(b["close"]))/3)*float(b["volume"])
               for b in bars) / volume

def volume_zscore(volumes, window=20):
    if len(volumes) < window or window < 2:
        return None
    sample = [float(x) for x in volumes[-window:]]
    mean = sum(sample)/window
    variance = sum((x-mean)**2 for x in sample)/window
    sd = sqrt(variance)
    return 0.0 if sd == 0 else (sample[-1]-mean)/sd


def _ema_series(values, period):
    if period < 1 or len(values) < period:
        return []
    alpha=2/(period+1)
    out=[float(values[0])]
    for x in values[1:]:
        out.append(alpha*float(x)+(1-alpha)*out[-1])
    return out

def macd(closes, fast=12, slow=26, signal=9):
    if fast < 1 or slow <= fast or signal < 1 or len(closes) < slow+signal-1:
        return None
    fast_line=_ema_series(closes,fast); slow_line=_ema_series(closes,slow)
    line=[fast_line[i]-slow_line[i] for i in range(slow-1,len(closes))]
    sig=_ema_series(line,signal)
    return {"macd":line[-1],"signal":sig[-1],"histogram":line[-1]-sig[-1]}

def bollinger(closes, period=20, deviations=2.0):
    if period < 2 or len(closes)<period or deviations<=0:
        return None
    values=[float(x) for x in closes[-period:]]
    mean=sum(values)/period
    sd=sqrt(sum((x-mean)**2 for x in values)/period)
    return {"middle":mean,"upper":mean+deviations*sd,"lower":mean-deviations*sd,
            "bandwidth":(4*sd/mean if mean else None)}

def donchian(bars, period=20):
    if period<1 or len(bars)<period:
        return None
    window=bars[-period:]
    return {"upper":max(float(x["high"]) for x in window),
            "lower":min(float(x["low"]) for x in window),
            "middle":(max(float(x["high"]) for x in window)+min(float(x["low"]) for x in window))/2}

def obv(bars):
    if not bars:
        return None
    total=0.0
    for i in range(1,len(bars)):
        close=float(bars[i]["close"]); prev=float(bars[i-1]["close"])
        volume=float(bars[i]["volume"])
        if close>prev: total+=volume
        elif close<prev: total-=volume
    return total

def mfi(bars, period=14):
    if period<1 or len(bars)<=period:
        return None
    positive=negative=0.0
    for i in range(len(bars)-period,len(bars)):
        cur=bars[i]; prev=bars[i-1]
        tp=(float(cur["high"])+float(cur["low"])+float(cur["close"]))/3
        prev_tp=(float(prev["high"])+float(prev["low"])+float(prev["close"]))/3
        flow=tp*float(cur["volume"])
        if tp>prev_tp: positive+=flow
        elif tp<prev_tp: negative+=flow
    if negative==0:
        return 100.0 if positive>0 else 50.0
    ratio=positive/negative
    return 100-100/(1+ratio)

def classify_regime(adx_value, atr_pct, trend_threshold=25.0, high_volatility_pct=2.0):
    """Heuristic context label only; thresholds require per-market validation."""
    if adx_value is None or atr_pct is None:
        return "unknown"
    if atr_pct>=high_volatility_pct:
        return "high_volatility"
    if adx_value>=trend_threshold:
        return "trend"
    return "range"
