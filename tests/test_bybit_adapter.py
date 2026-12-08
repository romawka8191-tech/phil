import unittest
from unittest.mock import patch
from qti_engine.adapters.bybit_public import BybitPublicData, MarketDataError

class Response:
    def __init__(self, payload): self.payload=payload
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self):
        import json
        return json.dumps(self.payload).encode()

class BybitAdapterTests(unittest.TestCase):
    @patch("qti_engine.adapters.bybit_public.urlopen")
    def test_kline_converts_exchange_order_to_oldest_first(self, mock_open):
        mock_open.return_value=Response({"retCode":0,"result":{"list":[
            ["2000","2","3","1","2.5","10"],["1000","1","2","0.5","1.5","8"]]}})
        bars=BybitPublicData().klines("BTCUSDT")
        self.assertEqual(len(bars),2)
        self.assertEqual(bars[0]["open"],1.0)
        self.assertEqual(bars[-1]["close"],2.5)
    @patch("qti_engine.adapters.bybit_public.urlopen")
    def test_exchange_error_fails_closed(self, mock_open):
        mock_open.return_value=Response({"retCode":10001,"retMsg":"bad request","result":{}})
        with self.assertRaises(MarketDataError): BybitPublicData().ticker("BTCUSDT")
    def test_rejects_unknown_market_category(self):
        with self.assertRaises(ValueError): BybitPublicData().klines("BTCUSDT",category="options")

if __name__ == "__main__": unittest.main()
