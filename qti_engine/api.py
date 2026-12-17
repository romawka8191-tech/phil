"""Read-only API for the mobile paper-trading dashboard."""
import hmac
import json
import os
import re
from pathlib import Path
from fastapi import FastAPI,Header,HTTPException,Query
from fastapi.responses import FileResponse
from .storage import HistoricalStore

def create_app(store_path=None,token=None):
    app=FastAPI(title="Quantum Trading Intelligence",version="0.2")
    store=HistoricalStore(store_path or os.getenv("QTI_HISTORY_DB","data/qti_history.sqlite3"))
    dashboard=Path(__file__).resolve().parents[1]/"dashboard"/"index.html"
    expected=token if token is not None else os.getenv("QTI_DASHBOARD_TOKEN","")
    def authorize(value):
        if not expected:
            raise HTTPException(503,"Dashboard API token is not configured")
        if not value or not hmac.compare_digest(value,expected):
            raise HTTPException(401,"Unauthorized")
    @app.get("/")
    def home():
        return FileResponse(dashboard)
    @app.get("/manifest.webmanifest")
    def manifest():
        return FileResponse(dashboard.parent/"manifest.webmanifest",media_type="application/manifest+json")
    @app.get("/service-worker.js")
    def service_worker():
        return FileResponse(dashboard.parent/"service-worker.js",media_type="application/javascript")
    @app.get("/api/health")
    def health():
        return {"ok":True,"service":"qti-dashboard-api"}
    @app.get("/api/status")
    def status(authorization:str|None=Header(default=None)):
        authorize(authorization.removeprefix("Bearer ") if authorization else None)
        cfg=json.loads((dashboard.parent.parent/"config"/"qti_paper_policy.json").read_text())
        return {"mode":cfg["mode"],"real_trading_enabled":False,
                "kill_switch_default":cfg["kill_switch_default"],
                "equity_usdt":cfg["reference_equity_usdt"],
                "risk_per_trade_pct":cfg["risk_per_trade_pct"],
                "risk_per_trade_usdt":cfg["reference_equity_usdt"]*cfg["risk_per_trade_pct"],
                "max_open_risk_pct":cfg["max_open_risk_pct"],
                "max_daily_loss_pct":cfg["max_daily_loss_pct"],
                "registered_data_store":True}
    @app.get("/api/bars")
    def bars(symbol:str,timeframe:str="5",venue:str="BYBIT",limit:int=300,
             authorization:str|None=Header(default=None)):
        authorize(authorization.removeprefix("Bearer ") if authorization else None)
        if not re.fullmatch(r"[A-Za-z0-9/._-]{1,32}",symbol) or not 1<=limit<=1000: raise HTTPException(400,"Invalid query")
        return {"bars":store.load_bars(venue,symbol,timeframe,limit)}
    @app.get("/api/candidates")
    def candidates(limit:int=Query(default=50,ge=1,le=200),
                   authorization:str|None=Header(default=None)):
        authorize(authorization.removeprefix("Bearer ") if authorization else None)
        wanted={"scout_candidate","lab_walk_forward_verdict","paper_auto_decision",
                "paper_position_opened","paper_position_closed","shield_decision"}
        rows=store.list_events(500)
        return {"events":[x for x in rows if x["event_type"] in wanted][:limit]}
    @app.get("/api/events")
    def events(limit:int=Query(default=100,ge=1,le=500),
               authorization:str|None=Header(default=None)):
        authorize(authorization.removeprefix("Bearer ") if authorization else None)
        return {"events":store.list_events(limit)}
    return app

app=create_app()
