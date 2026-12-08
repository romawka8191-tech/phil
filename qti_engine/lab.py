"""Conservative OHLCV replay Lab. Signals are formed before the next bar opens."""
import math

def run_backtest(bars, signal_fn, spec, starting_equity=4500.0, risk_pct=0.02, start_index=1):
    if (len(bars) < 3 or not math.isfinite(starting_equity) or starting_equity <= 0\n            or not math.isfinite(risk_pct) or not 0 < risk_pct <= 0.02\n            or not isinstance(start_index,int) or not 1 <= start_index < len(bars)-1):
        raise ValueError("invalid bars, equity, risk_pct or start_index")
    required=("open","high","low","close","volume")
    for bar in bars:
        if any(k not in bar for k in required): raise ValueError("malformed OHLCV bar")
        vals=[float(bar[k]) for k in required]
        if not all(math.isfinite(x) for x in vals) or min(vals[:4]) <= 0 or vals[4] < 0:
            raise ValueError("invalid OHLCV values")
        if vals[1] < max(vals[0],vals[3],vals[2]) or vals[2] > min(vals[0],vals[3]):
            raise ValueError("inconsistent OHLC values")
    if (not math.isfinite(spec.qty_step) or spec.qty_step<=0 or not math.isfinite(spec.price_tick)
            or spec.price_tick<=0 or not math.isfinite(spec.fee_rate) or spec.fee_rate<0
            or not math.isfinite(spec.slippage_bps) or spec.slippage_bps<0
            or not math.isfinite(spec.contract_multiplier) or spec.contract_multiplier<=0\n            or not math.isfinite(spec.min_qty) or spec.min_qty<=0\n            or not math.isfinite(spec.min_notional) or spec.min_notional<=0):
        raise ValueError("invalid instrument cost or contract specification")
    equity=float(starting_equity); peak=equity; max_dd=0.0; trades=[]; i=start_index
    slip=spec.slippage_bps/10000.0; mult=spec.contract_multiplier
    while i < len(bars)-1:
        signal=signal_fn(bars[:i])
        if not signal:
            i += 1; continue
        side=signal.get("side")
        entry_ref=float(bars[i]["open"])
        stop=float(signal["stop"]); target=float(signal["target"])
        if side not in ("long","short") or min(entry_ref,stop,target) <= 0:
            i += 1; continue
        if (side=="long" and not stop < entry_ref < target) or (side=="short" and not target < entry_ref < stop):
            i += 1; continue
        raw_entry=entry_ref*(1+slip if side=="long" else 1-slip)
        tick=spec.price_tick
        entry=(math.ceil(raw_entry/tick-1e-12)*tick if side=="long"
               else math.floor(raw_entry/tick+1e-12)*tick)
        budget=equity*risk_pct
        risk_per_unit=(abs(entry_ref-stop)+((entry_ref+stop)*(spec.fee_rate+slip)))*mult
        if risk_per_unit <= 0: i += 1; continue
        qty=math.floor((budget/risk_per_unit+1e-12)/spec.qty_step)*spec.qty_step
        if qty < spec.min_qty or qty*entry*mult < spec.min_notional:
            i += 1; continue
        entry_fee=qty*entry*mult*spec.fee_rate
        exit_price=None; reason=None; exit_index=None
        for j in range(i,len(bars)):
            b=bars[j]; op=float(b["open"]); hi=float(b["high"]); lo=float(b["low"])
            if side=="long":
                if op <= stop: exit_price=op*(1-slip); reason="stop_gap"
                elif op >= target: exit_price=target*(1-slip); reason="target_gap"
                elif lo <= stop and hi >= target: exit_price=stop*(1-slip); reason="stop_ambiguous_bar"
                elif lo <= stop: exit_price=stop*(1-slip); reason="stop"
                elif hi >= target: exit_price=target*(1-slip); reason="target"
            else:
                if op >= stop: exit_price=op*(1+slip); reason="stop_gap"
                elif op <= target: exit_price=target*(1+slip); reason="target_gap"
                elif hi >= stop and lo <= target: exit_price=stop*(1+slip); reason="stop_ambiguous_bar"
                elif hi >= stop: exit_price=stop*(1+slip); reason="stop"
                elif lo <= target: exit_price=target*(1+slip); reason="target"
            if exit_price is not None:
                exit_index=j; break
        if exit_price is None:
            i += 1; continue  # open trade at dataset end is not scored
        exit_price=(math.floor(exit_price/tick+1e-12)*tick if side=="long"
                    else math.ceil(exit_price/tick-1e-12)*tick)
        gross=((exit_price-entry) if side=="long" else (entry-exit_price))*qty*mult
        exit_fee=qty*exit_price*mult*spec.fee_rate
        fees=entry_fee+exit_fee; net=gross-fees
        equity += net; peak=max(peak,equity)
        max_dd=max(max_dd,(peak-equity)/peak if peak else 0.0)
        trades.append({"signal_id":signal.get("signal_id"),"side":side,"entry_index":i,
                       "exit_index":exit_index,"entry":entry,"exit":exit_price,"quantity":qty,
                       "gross_pnl":gross,"fees":fees,"net_pnl":net,"equity_after":equity,
                       "exit_reason":reason,"strategy_version":signal.get("strategy_version")})
        i=exit_index+1
    wins=[t for t in trades if t["net_pnl"]>0]; losses=[t for t in trades if t["net_pnl"]<0]
    gross_profit=sum(t["net_pnl"] for t in wins); gross_loss=-sum(t["net_pnl"] for t in losses)
    return {"trades":trades,"trade_count":len(trades),"starting_equity":starting_equity,
            "ending_equity":equity,"net_pnl":equity-starting_equity,
            "win_rate":len(wins)/len(trades) if trades else 0.0,
            "profit_factor":gross_profit/gross_loss if gross_loss else (None if not gross_profit else float("inf")),
            "max_drawdown_pct":max_dd*100,"unclosed_at_end_excluded":True,
            "same_bar_stop_target_policy":"stop_first"}
