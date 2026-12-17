"""Bounded GitHub Actions runner for the paper-only Trader Brain."""
import asyncio
import json
import os
from pathlib import Path

from .agents.defaults import build_agent_team
from .journal import Journal
from .run_worker import run
from .shield import RiskPolicy, Shield
from .storage import HistoricalStore


async def main():
    duration = max(60, min(int(os.getenv("QTI_RUN_SECONDS", "240")), 300))
    kill_switch = os.getenv("QTI_PAPER_KILL_SWITCH", "true").lower() not in ("0", "false", "no")
    journal = Journal()
    coordinator = build_agent_team(
        journal=journal,
        shield=Shield(RiskPolicy(kill_switch=kill_switch)),
    )
    stop = asyncio.Event()
    worker = asyncio.create_task(run(stop, coordinator=coordinator))
    timer = asyncio.create_task(asyncio.sleep(duration))
    outcome = "duration_elapsed"
    result = None
    try:
        done, _ = await asyncio.wait({worker, timer}, return_when=asyncio.FIRST_COMPLETED)
        if worker in done:
            result = worker.result()
            outcome = "worker_returned"
    finally:
        stop.set()
        timer.cancel()
        if not worker.done():
            try:
                await asyncio.wait_for(worker, timeout=30)
            except asyncio.TimeoutError:
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)
        elif not worker.cancelled():
            worker.result()

    db_path = Path(os.getenv("QTI_HISTORY_DB", "data/qti_history.sqlite3"))
    store = HistoricalStore(db_path)
    with store._connect() as db:
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
        bar_count = db.execute("SELECT COUNT(*) FROM bars").fetchone()[0]
        event_count = db.execute("SELECT COUNT(*) FROM market_events").fetchone()[0]
    if integrity != "ok":
        raise RuntimeError(f"SQLite integrity check failed: {integrity}")
    summary = {
        "status": "ok",
        "outcome": outcome,
        "duration_seconds": duration,
        "bars_stored": int(bar_count),
        "events_stored": int(event_count),
        "journal_rows": len(journal.read_all()),
        "mode": "paper_only",
        "real_trading_enabled": False,
        "kill_switch": kill_switch,
    }
    print(json.dumps(summary, sort_keys=True))
    if result is not None:
        print(json.dumps({"worker_result": result}, sort_keys=True, default=str))


if __name__ == "__main__":
    asyncio.run(main())
