"""Append-only JSONL journal with optional SQLite mirror for the dashboard."""
import json
from pathlib import Path
import os
from .models import utc_now_iso

class Journal:
    def __init__(self, path=None, store=None):
        self.path = Path(path or os.getenv("QTI_JOURNAL_PATH","journal/qti_events.jsonl"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.store = store
        db_path=os.getenv("QTI_HISTORY_DB")
        if self.store is None and db_path:
            from .storage import HistoricalStore
            self.store=HistoricalStore(db_path)

    def read_all(self):
        if not self.path.exists():
            return []
        rows=[]
        with self.path.open("r",encoding="utf-8") as f:
            for line in f:
                line=line.strip()
                if line:
                    rows.append(json.loads(line))
        return rows

    def record(self, event_type, payload):
        row = {"ts": utc_now_iso(), "event_type": event_type, "payload": payload}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True, default=str) + "\n")
        if self.store is not None:
            self.store.record_event(event_type,payload,timestamp=row["ts"])
        return row
