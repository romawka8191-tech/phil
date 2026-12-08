"""Cross-asset context calculations on aligned, timestamped close prices."""
import math

def pct_returns(bars):
    out={}
    for b in bars:
        ts=b.get("timestamp"); price=float(b["close"])
        if not ts or not math.isfinite(price) or price <= 0 or ts in out:
            raise ValueError("invalid or duplicate timestamp/close")
        out[ts]=price
    ordered=sorted(out.items())
    return {ordered[i][0]: ordered[i][1]/ordered[i-1][1]-1
            for i in range(1,len(ordered))}

def pearson_correlation(x, y, min_observations=20):
    keys=sorted(set(x).intersection(y))
    if len(keys)<min_observations:
        return {"correlation":None,"observations":len(keys),"reason":"INSUFFICIENT_OVERLAP"}
    a=[float(x[k]) for k in keys]; b=[float(y[k]) for k in keys]
    if not all(math.isfinite(v) for v in a+b):
        raise ValueError("non-finite return series")
    ma=sum(a)/len(a); mb=sum(b)/len(b)
    va=sum((v-ma)**2 for v in a); vb=sum((v-mb)**2 for v in b)
    if va==0 or vb==0:
        return {"correlation":None,"observations":len(keys),"reason":"ZERO_VARIANCE"}
    cov=sum((u-ma)*(v-mb) for u,v in zip(a,b))
    return {"correlation":max(-1.0,min(1.0,cov/(va*vb)**0.5)),
            "observations":len(keys),"reason":None}

def cross_asset_snapshot(price_series, min_observations=20):
    returns={name:pct_returns(bars) for name,bars in price_series.items()}
    names=sorted(returns); matrix={}
    for i,a in enumerate(names):
        matrix[a]={}
        for b in names:
            matrix[a][b]=pearson_correlation(returns[a],returns[b],min_observations)
    return {"symbols":names,"correlations":matrix,
            "warning":"Correlation is context, not a directional signal or proof of causation."}
