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
