import tempfile,unittest
from pathlib import Path
from qti_engine.storage import HistoricalStore
class StorageTests(unittest.TestCase):
 def test_upsert_and_ordered_load(self):
  with tempfile.TemporaryDirectory() as d:
   store=HistoricalStore(Path(d)/"hist.db")
   bars=[{"timestamp":"2026-01-01T00:00:00+00:00","open":1,"high":2,"low":0.5,"close":1.5,"volume":10,"source":"test"},
         {"timestamp":"2026-01-01T00:05:00+00:00","open":1.5,"high":2.5,"low":1,"close":2,"volume":12,"source":"test"}]
   self.assertEqual(store.upsert_bars("bybit","btcusdt","5m",bars),2)
   self.assertEqual(store.upsert_bars("BYBIT","BTCUSDT","5m",bars[:1]),1)
   loaded=store.load_bars("BYBIT","BTCUSDT","5m")
   self.assertEqual(len(loaded),2); self.assertEqual(loaded[0]["close"],1.5)
   self.assertEqual(store.count_bars("BYBIT","BTCUSDT","5m"),2)
 def test_event_is_persisted(self):
  with tempfile.TemporaryDirectory() as d:
   store=HistoricalStore(Path(d)/"hist.db")
   self.assertGreater(store.record_event("ticker",{"price":10},symbol="BTCUSDT"),0)
   events=store.list_events(10)
   self.assertEqual(events[0]["event_type"],"ticker")
   self.assertEqual(events[0]["payload"]["price"],10)
if __name__=="__main__": unittest.main()
