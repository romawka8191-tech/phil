import unittest
from unittest.mock import patch
from qti_engine.adapters.bybit_public import BybitPublicData, MarketDataError
class BybitDerivativeTests(unittest.TestCase):
    @patch.object(BybitPublicData,"_get")
    def test_orderbook(self,mock_get):
        mock_get.return_value={"b":[["100","3"]],"a":[["101","4"]],"ts":"1000"}
        data=BybitPublicData().orderbook("BTCUSDT")
        self.assertEqual(data["bids"],[(100.0,3.0)])
        self.assertEqual(data["asks"],[(101.0,4.0)])
    @patch.object(BybitPublicData,"_get")
    def test_open_interest(self,mock_get):
        mock_get.return_value={"list":[{"timestamp":"2000","openInterest":"20"},{"timestamp":"1000","openInterest":"10"}]}
        rows=BybitPublicData().open_interest("BTCUSDT")
        self.assertEqual([x["open_interest"] for x in rows],[10.0,20.0])
    @patch.object(BybitPublicData,"_get")
    def test_instrument_spec_reads_tick_and_lot_filters(self,mock_get):
        mock_get.return_value={"list":[{"status":"Trading","lotSizeFilter":{"basePrecision":"0.001","minOrderQty":"0.001","minOrderAmt":"5"},"priceFilter":{"tickSize":"0.01"}}]}
        spec=BybitPublicData().instrument_spec("BTCUSDT",fee_rate=0.001)
        self.assertEqual(spec.qty_step,0.001)
        self.assertEqual(spec.price_tick,0.01)
        self.assertEqual(spec.min_notional,5.0)
    def test_instrument_spec_requires_explicit_fee_and_no_inverse(self):
        with self.assertRaises(ValueError): BybitPublicData().instrument_spec("BTCUSDT")
        with self.assertRaises(ValueError): BybitPublicData().instrument_spec("BTCUSD",category="inverse",fee_rate=0.001)
    def test_spot_open_interest_is_not_supported(self):
        with self.assertRaises(ValueError): BybitPublicData().open_interest("BTCUSDT",category="spot")
    @patch.object(BybitPublicData,"_get")
    def test_funding_history(self,mock_get):
        mock_get.return_value={"list":[{"fundingRateTimestamp":"1000","fundingRate":"0.0001"}]}
        self.assertAlmostEqual(BybitPublicData().funding_history("BTCUSDT")[0]["funding_rate"],0.0001)
    @patch.object(BybitPublicData,"_get")
    def test_account_ratio(self,mock_get):
        mock_get.return_value={"list":[{"timestamp":"1000","buyRatio":"0.6","sellRatio":"0.4"}]}
        self.assertAlmostEqual(BybitPublicData().long_short_ratio("BTCUSDT")[0]["buy_ratio"],0.6)
if __name__=="__main__": unittest.main()
