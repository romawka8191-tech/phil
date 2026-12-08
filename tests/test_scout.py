import unittest
from datetime import datetime,timezone,timedelta
from qti_engine.scout import build_snapshot

class ScoutTests(unittest.TestCase):
    def setUp(self):
        start=datetime.now(timezone.utc)-timedelta(minutes=50)
        self.bars=[]
        for i in range(50):
            close=100+i*0.2
            self.bars.append({"timestamp":(start+timedelta(minutes=i)).isoformat(),
                              "open":close-0.1,"high":close+0.5,"low":close-0.5,
                              "close":close,"volume":100+i})
    def test_builds_context_without_trade_signal(self):
        now=datetime.now(timezone.utc).isoformat()
        book={"bids":[[109.7,10],[109.6,5]],"asks":[[109.8,5],[109.9,5]],
              "timestamp":now}
        trades=[{"timestamp":now,"side":"Buy","qty":2,"price":109.8}]
        result=build_snapshot("BTCUSDT","M5",self.bars,now,book,trades)
        self.assertEqual(result["decision"],"CONTEXT_ONLY_NO_EXECUTABLE_SIGNAL")
        self.assertEqual(result["symbol"],"BTCUSDT")
        self.assertIsNotNone(result["features"]["rsi14"])
        self.assertIn("book",result["orderflow"])
        self.assertIn("cvd",result["orderflow"])
    def test_stale_data_rejected(self):
        old=(datetime.now(timezone.utc)-timedelta(minutes=5)).isoformat()
        with self.assertRaises(ValueError):
            build_snapshot("BTCUSDT","M5",self.bars,old)
    def test_stale_orderbook_rejected(self):
        now=datetime.now(timezone.utc).isoformat()
        old=(datetime.now(timezone.utc)-timedelta(minutes=5)).isoformat()
        book={"bids":[[109.7,10]],"asks":[[109.8,5]],"timestamp":old}
        with self.assertRaises(ValueError): build_snapshot("BTCUSDT","M5",self.bars,now,book)
    def test_stale_trades_are_skipped(self):
        now=datetime.now(timezone.utc).isoformat()
        old=(datetime.now(timezone.utc)-timedelta(minutes=5)).isoformat()
        trades=[{"timestamp":old,"side":"Buy","qty":2,"price":109.8}]
        result=build_snapshot("BTCUSDT","M5",self.bars,now,trades=trades)
        self.assertEqual(result["orderflow"]["trades_status"],"STALE_SKIPPED")
    def test_stale_orderbook_and_trades_rejected(self):
        now=datetime.now(timezone.utc).isoformat()
        old=(datetime.now(timezone.utc)-timedelta(minutes=5)).isoformat()
        stale_book={"bids":[[109.7,10]],"asks":[[109.8,5]],"timestamp":old}
        with self.assertRaises(ValueError): build_snapshot("BTCUSDT","M5",self.bars,now,orderbook=stale_book)
        stale_trade=[{"timestamp":old,"side":"Buy","qty":1,"price":109.8}]
        with self.assertRaises(ValueError): build_snapshot("BTCUSDT","M5",self.bars,now,trades=stale_trade)
    def test_non_chronological_bars_rejected(self):
        now=datetime.now(timezone.utc).isoformat()
        bars=list(self.bars); bars[-1]=dict(bars[-2])
        with self.assertRaises(ValueError):
            build_snapshot("BTCUSDT","M5",bars,now)
if __name__=="__main__": unittest.main()
