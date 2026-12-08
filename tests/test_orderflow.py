import unittest
from qti_engine.orderflow import order_book_metrics, detect_liquidity_walls, trade_delta, cumulative_delta, large_trade_alerts
class OrderFlowTests(unittest.TestCase):
    def test_book_imbalance_and_spread(self):
        m=order_book_metrics([[100,10],[99,5]],[[101,5],[102,5]])
        self.assertAlmostEqual(m["order_book_imbalance"],0.2)
        self.assertGreater(m["spread_bps"],0)
    def test_walls_are_relative_to_median(self):
        walls=detect_liquidity_walls([[100,2],[99,2],[98,20]],"bid",3)
        self.assertEqual(len(walls),1)
        self.assertEqual(walls[0]["price"],98.0)
    def test_delta(self):
        d=trade_delta([{"side":"Buy","qty":7},{"side":"Sell","qty":3}])
        self.assertEqual(d["delta"],4)
    def test_cvd_and_large_trade_alerts(self):
        trades=[{"timestamp":"2","side":"Sell","qty":2,"price":100},
                {"timestamp":"1","side":"Buy","qty":3,"price":1000}]
        cvd=cumulative_delta(trades)
        self.assertEqual(cvd[-1]["cvd"],1)
        alerts=large_trade_alerts(trades,thresholds=(100,500,5000,10000))
        self.assertEqual(alerts[0]["size_class"],"large")
    def test_crossed_book_rejected(self):
        with self.assertRaises(ValueError): order_book_metrics([[101,1]],[[100,1]])
if __name__=="__main__": unittest.main()
