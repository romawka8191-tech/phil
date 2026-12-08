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
