"""Rolling walk-forward evaluation; training selection and OOS scoring stay separate."""
from .lab import run_backtest

def run_walk_forward(bars, strategies, spec, *, train_bars=500, test_bars=100,
                     step_bars=None, starting_equity=4500.0, risk_pct=0.02,
                     min_train_trades=5):
    if not isinstance(strategies,dict) or not strategies:
        raise ValueError("strategies must be a non-empty name -> signal_fn mapping")
    if train_bars<3 or test_bars<3 or min_train_trades<1:
        raise ValueError("invalid walk-forward window sizes")
    step_bars=test_bars if step_bars is None else step_bars
    if step_bars<test_bars or len(bars)<train_bars+test_bars:
        raise ValueError("insufficient bars for at least one train/test fold")
    folds=[]; oos_trades=[]; selected=[]
    start=0
    while start+train_bars+test_bars<=len(bars):
        train=bars[start:start+train_bars]
        test=bars[start+train_bars:start+train_bars+test_bars]
        candidates=[]
        for name,signal_fn in strategies.items():
            result=run_backtest(train,signal_fn,spec,starting_equity,risk_pct)
            if result["trade_count"]>=min_train_trades:
                pf=result["profit_factor"]
                score=(result["net_pnl"]/starting_equity) - result["max_drawdown_pct"]/100
                if pf is not None and pf!=float("inf"):
                    score += min(pf,5.0)*0.001
                candidates.append((score,name,result))
        if not candidates:
            folds.append({"train_start":start,"test_start":start+train_bars,
                          "selected_strategy":None,"status":"NO_TRAIN_CANDIDATE",
                          "oos_trade_count":0})
        else:
            _,name,train_result=max(candidates,key=lambda x:(x[0],x[1]))
            test_result=run_backtest(train+test,strategies[name],spec,starting_equity,risk_pct,\n                                     start_index=len(train))
            selected.append(name); oos_trades.extend(test_result["trades"])
            folds.append({"train_start":start,"test_start":start+train_bars,
                          "selected_strategy":name,"status":"OOS_EVALUATED",
                          "train_trade_count":train_result["trade_count"],
                          "train_net_pnl":train_result["net_pnl"],
                          "oos_trade_count":test_result["trade_count"],
                          "oos_net_pnl":test_result["net_pnl"],
                          "oos_max_drawdown_pct":test_result["max_drawdown_pct"]})
        start+=step_bars
    wins=sum(1 for t in oos_trades if t["net_pnl"]>0)
    losses=sum(1 for t in oos_trades if t["net_pnl"]<0)
    gross_win=sum(t["net_pnl"] for t in oos_trades if t["net_pnl"]>0)
    gross_loss=-sum(t["net_pnl"] for t in oos_trades if t["net_pnl"]<0)
    return {"method":"rolling_walk_forward","train_bars":train_bars,
            "test_bars":test_bars,"step_bars":step_bars,"per_fold_starting_equity":starting_equity,\n            "oos_pnl_is_sum_of_independent_folds":True,"folds":folds,
            "selected_strategies":selected,"oos_trades":oos_trades,
            "oos_trade_count":len(oos_trades),
            "oos_win_rate":wins/len(oos_trades) if oos_trades else 0.0,
            "oos_profit_factor":gross_win/gross_loss if gross_loss else None,
            "oos_net_pnl":sum(t["net_pnl"] for t in oos_trades),
            "warning":"Walk-forward results are historical estimates, not a guarantee of future performance. Strategy selection uses training windows only."}
