"""Single-service mobile dashboard plus long-running read-only market worker."""
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from .api import create_app
from .run_worker import run
from .agents.defaults import build_agent_team
from .journal import Journal
from .shield import Shield,RiskPolicy
import os

@asynccontextmanager
async def lifespan(app: FastAPI):
    stop=asyncio.Event()
    app.state.worker_error=None
    app.state.worker_result=None
    paper_kill_switch=os.getenv("QTI_PAPER_KILL_SWITCH","true").lower() not in ("0","false","no")
    app.state.coordinator=build_agent_team(
        journal=Journal(),shield=Shield(RiskPolicy(kill_switch=paper_kill_switch)))
    async def worker_task():
        try:
            app.state.worker_result=await run(stop,coordinator=app.state.coordinator)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            app.state.worker_error=type(exc).__name__
    task=asyncio.create_task(worker_task())
    app.state.market_worker=task
    yield
    stop.set()
    if not task.done():
        task.cancel()
    await asyncio.gather(task,return_exceptions=True)

app=create_app()
app.router.lifespan_context=lifespan

@app.get("/api/worker-health")
def worker_health():
    task=getattr(app.state,"market_worker",None)
    return {
        "worker_started":task is not None,
        "worker_running":task is not None and not task.done(),
        "worker_error":getattr(app.state,"worker_error",None),
        "worker_result":getattr(app.state,"worker_result",None),
        "real_trading_enabled":False,
        "mode":"paper_only"
    }

@app.get("/api/agents")
def agents_status():
    coordinator=getattr(app.state,"coordinator",None)
    if coordinator is None:
        return {"status":"starting","agents":[],"real_trading_enabled":False}
    return {**coordinator.status(),"status":"ready"}
