import json
import pathlib
import unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class SafetyPolicyTests(unittest.TestCase):
    def test_upstream_real_execution_remains_disabled(self):
        cfg=json.loads((ROOT/"config/protected.json").read_text())
        self.assertIs(cfg["real_trading_enabled"],False)
    def test_qti_is_paper_only_and_kill_switch_defaults_on(self):
        cfg=json.loads((ROOT/"config/qti_paper_policy.json").read_text())
        self.assertEqual(cfg["mode"],"paper_only")
        self.assertIs(cfg["real_trading_enabled"],False)
        self.assertIs(cfg["kill_switch_default"],True)
        self.assertIsNone(cfg["live_execution_adapter"])
        self.assertEqual(cfg["reference_equity_usdt"],4500.0)
        self.assertEqual(cfg["risk_per_trade_pct"],0.01)
        self.assertEqual(cfg["max_open_risk_pct"],0.02)
        self.assertEqual(cfg["max_daily_loss_pct"],0.02)
if __name__=="__main__": unittest.main()
