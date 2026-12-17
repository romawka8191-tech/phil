"""Append-only JSONL journal for signals, Shield decisions and paper fills."""
import json
from pathlib import Path
import os
from .models import utc_now_iso

class Journal:
    def __init__(self, path=None):
        self.path = Path(path or os.getenv("QTI_JOURNAL_PATH","journal/qti_events.jsonl"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
    def record(self, event_type, payload):
        row = {"ts": utc_now_iso(), "event_type": event_type, "payload": payload}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True, default=str) + "\n")
        return row
