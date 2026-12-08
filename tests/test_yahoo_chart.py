import json
import unittest
from unittest.mock import patch
from qti_engine.adapters.yahoo_chart import YahooChartData
from qti_engine.adapters.bybit_public import MarketDataError
class Response:
    def __init__(self,p): self.p=p
    def __enter__(self): return self
    def __exit__(self,*args): return False
    def read(self): return json.dumps(self.p).encode()
class YahooTests(unittest.TestCase):
    @patch("qti_engine.adapters.yahoo_chart.urlopen")
    def test_chart_bars(self,mock_open):
        mock_open.return_value=Response({"chart":{"result":[{"timestamp":[1000],
            "indicators":{"quote":[{"open":[1],"high":[3],"low":[0.5],"close":[2],"volume":[10]}]}}],"error":None}})
        bars=YahooChartData().bars("XAUUSD=X")
        self.assertEqual(len(bars),1)
        self.assertEqual(bars[0]["close"],2.0)
        self.assertEqual(bars[0]["source"],"yahoo_chart")
    @patch("qti_engine.adapters.yahoo_chart.urlopen")
    def test_index_bars_allow_missing_volume(self,mock_open):
        mock_open.return_value=Response({"chart":{"result":[{"timestamp":[1000],
            "indicators":{"quote":[{"open":[1],"high":[3],"low":[0.5],"close":[2],"volume":[None]}]}}],"error":None}})
        bars=YahooChartData().bars("^VIX")
        self.assertEqual(bars[0]["volume"],0.0)
    @patch("qti_engine.adapters.yahoo_chart.urlopen")
    def test_empty_response_fails_closed(self,mock_open):
        mock_open.return_value=Response({"chart":{"result":None,"error":{"description":"not found"}}})
        with self.assertRaises(MarketDataError): YahooChartData().bars("INVALID")
    def test_interval_validation(self):
        with self.assertRaises(ValueError): YahooChartData().bars("XAUUSD=X",interval="10m")
if __name__=="__main__": unittest.main()
