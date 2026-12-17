"""Durable local SQLite store for normalized market history and audit events."""
import json
import sqlite3
import os
from pathlib import Path
from .models import utc_now_iso

_SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS bars (
 venue TEXT NOT NULL, symbol TEXT NOT NULL, timeframe TEXT NOT NULL,
 timestamp TEXT NOT NULL, open REAL NOT NULL, high REAL NOT NULL,
 low REAL NOT NULL, close REAL NOT NULL, volume REAL NOT NULL,
 source TEXT NOT NULL, received_at TEXT NOT NULL,
 PRIMARY KEY (venue,symbol,timeframe,timestamp)
);
CREATE INDEX IF NOT EXISTS idx_bars_time ON bars(symbol,timeframe,timestamp);
CREATE TABLE IF NOT EXISTS market_events (
 id INTEGER PRIMARY KEY AUTOINCREMENT, event_type TEXT NOT NULL,
 venue TEXT, symbol TEXT, timestamp TEXT NOT NULL,
 received_at TEXT NOT NULL, payload_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_symbol_time ON market_events(symbol,timestamp);
"""

class HistoricalStore:
    def __init__(self,path=None):
        path=path or os.getenv("QTI_HISTORY_DB","data/qti_history.sqlite3")
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self._connect() as db:
            db.executescript(_SCHEMA)

    def _connect(self):
        db=sqlite3.connect(self.path,timeout=15)
        db.row_factory=sqlite3.Row
        return db

    def upsert_bars(self,venue,symbol,timeframe,bars):
        received=utc_now_iso()
        rows=[]
        for b in bars:
            values=(b["open"],b["high"],b["low"],b["close"],b["volume"])
            if any(float(x)<0 for x in values) or min(map(float,values[:4]))<=0:
                raise ValueError("invalid OHLCV row")
            rows.append((venue.upper(),symbol.upper(),timeframe,b["timestamp"],
                         *map(float,values),b.get("source","unknown"),received))
        with self._connect() as db:
            db.executemany("""INSERT INTO bars VALUES(?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(venue,symbol,timeframe,timestamp) DO UPDATE SET
                open=excluded.open,high=excluded.high,low=excluded.low,
                close=excluded.close,volume=excluded.volume,source=excluded.source,
                received_at=excluded.received_at""",rows)
        return len(rows)

    def load_bars(self,venue,symbol,timeframe,limit=10000,start=None,end=None):
        if limit<1 or limit>1000000:
            raise ValueError("limit must be between 1 and 1000000")
        sql="SELECT * FROM bars WHERE venue=? AND symbol=? AND timeframe=?"
        args=[venue.upper(),symbol.upper(),timeframe]
        if start is not None: sql+=" AND timestamp>=?"; args.append(start)
        if end is not None: sql+=" AND timestamp<=?"; args.append(end)
        sql+=" ORDER BY timestamp DESC LIMIT ?"; args.append(limit)
        with self._connect() as db:
            rows=db.execute(sql,args).fetchall()
        return [dict(x) for x in reversed(rows)]

    def record_event(self,event_type,payload,venue=None,symbol=None,timestamp=None):
        with self._connect() as db:
            cur=db.execute("""INSERT INTO market_events
                (event_type,venue,symbol,timestamp,received_at,payload_json)
                VALUES(?,?,?,?,?,?)""",
                (event_type,venue,symbol,timestamp or utc_now_iso(),utc_now_iso(),
                 json.dumps(payload,ensure_ascii=False,sort_keys=True,default=str)))
            return cur.lastrowid

    def list_events(self,limit=100):
        if not 1<=limit<=500: raise ValueError("limit must be 1..500")
        with self._connect() as db:
            rows=db.execute("SELECT id,event_type,venue,symbol,timestamp,received_at,payload_json FROM market_events ORDER BY id DESC LIMIT ?",(limit,)).fetchall()
        return [{"id":r["id"],"event_type":r["event_type"],"venue":r["venue"],
                 "symbol":r["symbol"],"timestamp":r["timestamp"],"received_at":r["received_at"],
                 "payload":json.loads(r["payload_json"])} for r in rows]

    def count_bars(self,venue,symbol,timeframe):
        with self._connect() as db:
            row=db.execute("SELECT COUNT(*) AS n FROM bars WHERE venue=? AND symbol=? AND timeframe=?",
                           (venue.upper(),symbol.upper(),timeframe)).fetchone()
        return int(row["n"])
