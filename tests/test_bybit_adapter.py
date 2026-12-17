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
    @patch("qti_engine.adapters.bybit_public.urlopen")
    def test_open_candle_is_excluded_by_default(self,mock_open):
        from datetime import datetime,timezone,timedelta
        now=datetime.now(timezone.utc)
        current=now.replace(minute=(now.minute//5)*5,second=0,microsecond=0)
        current_ms=str(int(current.timestamp()*1000))
        old_ms=str(int((current-timedelta(minutes=5)).timestamp()*1000))
        mock_open.return_value=Response({"retCode":0,"result":{"list":[
            [current_ms,"2","3","1","2.5","10"],[old_ms,"1","2","0.5","1.5","8"]]}})
        bars=BybitPublicData().klines("BTCUSDT",interval="5")
        self.assertEqual(len(bars),1)
        self.assertEqual(bars[0]["open"],1.0)
    @patch("qti_engine.adapters.bybit_public.urlopen")
    def test_ticker_uses_exchange_timestamp(self, mock_open):
        mock_open.return_value=Response({"retCode":0,"time":1000,"result":{"list":[
            {"bid1Price":"100","ask1Price":"101","lastPrice":"100.5"}]}})
        ticker=BybitPublicData().ticker("BTCUSDT")
        self.assertIn("1970-01-01T00:00:01",ticker["timestamp"])
        self.assertIn("received_at",ticker)
    @patch.object(BybitPublicData,"_get")
    def test_spot_instrument_catalog_does_not_send_pagination_params(self,mock_get):
        mock_get.return_value={"list":[{"symbol":"BTCUSDT","baseCoin":"BTC",
            "quoteCoin":"USDT","status":"Trading","priceFilter":{"tickSize":"0.1"},
            "lotSizeFilter":{"basePrecision":"0.000001"}}]}
        result=BybitPublicData().instruments("spot",1000,10)
        self.assertTrue(result["complete"])
        self.assertEqual(len(result["instruments"]),1)
        self.assertEqual(mock_get.call_args.args[1],{"category":"spot"})

    @patch.object(BybitPublicData,"_get")
    def test_spot_spec_uses_min_order_amount_not_deprecated_min_qty(self,mock_get):
        mock_get.return_value={"list":[{"status":"Trading",
            "lotSizeFilter":{"basePrecision":"0.001","minOrderQty":"0.000001","minOrderAmt":"5"},
            "priceFilter":{"tickSize":"0.01"}}]}
        spec=BybitPublicData().instrument_spec("BTCUSDT","spot",fee_rate=0.001)
        self.assertEqual(spec.qty_step,0.001)
        self.assertEqual(spec.min_qty,0.001)
        self.assertEqual(spec.min_notional,5.0)

    def test_rejects_unknown_market_category(self):
        with self.assertRaises(ValueError): BybitPublicData().klines("BTCUSDT",category="options")

if __name__ == "__main__": unittest.main()
