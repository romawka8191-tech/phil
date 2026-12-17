"""Unvalidated candidate strategy used only for Scout/Lab research."""
from .indicators import ema, rsi, atr

STRATEGY_ID="ema_atr_breakout_v1"
STRATEGY_VERSION="0.1.0"

def ema_atr_breakout(bars):
    """20-bar breakout with EMA trend and RSI confirmation; no execution authority."""
    if len(bars)<60:
        return None
    closes=[float(x["close"]) for x in bars]
    fast=ema(closes,20); slow=ema(closes,50)
    volatility=atr(bars,14); momentum=rsi(closes,14)
    if fast is None or slow is None or volatility is None or momentum is None or volatility<=0:
        return None
    current=bars[-1]
    previous=bars[-21:-1]
    if len(previous)!=20:
        return None
    prior_high=max(float(x["high"]) for x in previous)
    prior_low=min(float(x["low"]) for x in previous)
    close=float(current["close"])
    if close>prior_high and fast>slow and 50.0<=momentum<=72.0:
        side="long"
    elif close<prior_low and fast<slow and 28.0<=momentum<=50.0:
        side="short"
    else:
        return None
    distance=1.5*volatility
    reward=2.0*distance
    return {
        "side":side,
        "stop":close-distance if side=="long" else close+distance,
        "target":close+reward if side=="long" else close-reward,
        "strategy_id":STRATEGY_ID,
        "strategy_version":STRATEGY_VERSION,
        "signal_id":STRATEGY_ID+":"+str(current.get("timestamp","")),
        "entry_condition":"20-bar breakout + EMA20/EMA50 trend + RSI filter",
        "warning":"RESEARCH CANDIDATE ONLY; not validated or approved for trading"
    }
