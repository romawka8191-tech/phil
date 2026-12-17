import unittest
from qti_engine.serve import app
from qti_engine.adapters.bybit_ws import BybitWebSocket


class ServiceSmokeTests(unittest.TestCase):
    def test_mobile_api_and_agent_routes_are_registered(self):
        paths={route.path for route in app.routes}
        self.assertIn("/",paths)
        self.assertIn("/api/health",paths)
        self.assertIn("/api/worker-health",paths)
        self.assertIn("/api/agents",paths)
        self.assertIn("/api/candidates",paths)

    def test_market_data_topics_can_be_bounded(self):
        candle_only=BybitWebSocket.topics_for(
            "BTCUSDT","5",include_orderbook=False,include_trades=False)
        self.assertEqual(candle_only,["kline.5.BTCUSDT"])
        deep=BybitWebSocket.topics_for("BTCUSDT","5")
        self.assertEqual(len(deep),3)


if __name__=="__main__":
    unittest.main()
