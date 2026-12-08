"""Order-flow feature calculations from timestamp-aligned exchange snapshots."""
import math

def order_book_metrics(bids, asks, depth=10):
    if not bids or not asks or depth < 1:
        raise ValueError("both sides and positive depth are required")
    def levels(rows):
        out=[]
        for row in rows[:depth]:
            price, size = float(row[0]), float(row[1])
            if not math.isfinite(price) or not math.isfinite(size) or price <= 0 or size < 0:
                raise ValueError("invalid order-book level")
            out.append((price,size))
        return out
    b, a = levels(bids), levels(asks)
    if not b or not a or b[0][0] >= a[0][0]:
        raise ValueError("crossed or empty order book")
    bid_qty=sum(x[1] for x in b); ask_qty=sum(x[1] for x in a)
    total=bid_qty+ask_qty
    mid=(b[0][0]+a[0][0])/2
    spread_bps=(a[0][0]-b[0][0])/mid*10000
    imbalance=(bid_qty-ask_qty)/total if total else 0.0
    return {"best_bid":b[0][0],"best_ask":a[0][0],"mid":mid,
            "spread_bps":spread_bps,"bid_depth_qty":bid_qty,
            "ask_depth_qty":ask_qty,"order_book_imbalance":imbalance}

def detect_liquidity_walls(levels, side, multiple=3.0):
    if side not in ("bid","ask") or multiple <= 1:
        raise ValueError("side must be bid/ask and multiple > 1")
    parsed=[(float(x[0]),float(x[1])) for x in levels]
    if not parsed:
        return []
    sizes=sorted(q for _,q in parsed if q > 0)
    if not sizes:
        return []
    median=sizes[len(sizes)//2] if len(sizes)%2 else (sizes[len(sizes)//2-1]+sizes[len(sizes)//2])/2
    if median <= 0:
        return []
    return [{"side":side,"price":p,"quantity":q,"multiple_of_median":q/median}
            for p,q in parsed if q >= median*multiple]

def trade_delta(trades):
    buy=sell=0.0
    for trade in trades:
        qty=float(trade["qty"])
        if not math.isfinite(qty) or qty < 0:
            raise ValueError("invalid trade quantity")
        side=str(trade["side"]).lower()
        if side in ("buy","b"):
            buy += qty
        elif side in ("sell","s"):
            sell += qty
        else:
            raise ValueError("trade side must be buy or sell")
    return {"buy_volume":buy,"sell_volume":sell,"delta":buy-sell,
            "total_volume":buy+sell}


def cumulative_delta(trades):
    """Return timestamp-ordered cumulative signed volume (notional-free CVD)."""
    ordered=sorted(trades,key=lambda x:x["timestamp"])
    running=0.0; out=[]
    for trade in ordered:
        qty=float(trade["qty"]); side=str(trade["side"]).lower()
        if not math.isfinite(qty) or qty<0 or side not in ("buy","sell","b","s"):
            raise ValueError("invalid trade for cumulative delta")
        running += qty if side in ("buy","b") else -qty
        out.append({"timestamp":trade["timestamp"],"delta":qty if side in ("buy","b") else -qty,
                    "cvd":running})
    return out

def large_trade_alerts(trades, contract_multiplier=1.0,
                       thresholds=(100_000,500_000,1_000_000,5_000_000)):
    """Exchange-print notional alerts in quote currency; not on-chain wallet labels."""
    if contract_multiplier<=0:
        raise ValueError("contract multiplier must be positive")
    ordered=sorted(thresholds)
    if not ordered or any(x<=0 for x in ordered):
        raise ValueError("thresholds must be positive")
    labels=("notable","large","very_large","whale")
    alerts=[]
    for trade in sorted(trades,key=lambda x:x.get("timestamp","")):
        price=float(trade["price"]); qty=float(trade["qty"])
        if not math.isfinite(price) or not math.isfinite(qty) or price<=0 or qty<0:
            raise ValueError("invalid trade print")
        notional=price*qty*contract_multiplier
        idx=max((i for i,t in enumerate(ordered) if notional>=t),default=-1)
        if idx>=0:
            alerts.append({"timestamp":trade.get("timestamp"),"side":trade["side"],
                           "price":price,"quantity":qty,"notional":notional,
                           "threshold":ordered[idx],"size_class":labels[min(idx,len(labels)-1)]})
    return alerts
