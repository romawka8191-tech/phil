import unittest
from qti_engine.adapters.twelvedata import TwelveData
from qti_engine.notifications import TelegramNotifier
from qti_engine.adapters.bybit_public import MarketDataError
class ExternalIntegrationTests(unittest.TestCase):
 def test_twelvedata_requires_secret_key(self):
  with self.assertRaises(MarketDataError): TwelveData(api_key="").quote("XAU/USD")
 def test_telegram_notifier_is_optional_until_configured(self):
  notifier=TelegramNotifier(token="",chat_id="")
  self.assertFalse(notifier.configured)
  with self.assertRaises(RuntimeError): notifier.send("paper alert")
if __name__=="__main__": unittest.main()
