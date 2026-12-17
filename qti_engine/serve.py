"""Single-service mobile dashboard plus long-running read-only market worker."""
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from .api import create_app
from .run_worker import run

@asynccontextmanager
async def lifespan(app: FastAPI):
    stop=asyncio.Event()
    app.state.worker_error=None
    app.state.worker_result=None
    async def worker_task():
        try:
            app.state.worker_result=await run(stop)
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
