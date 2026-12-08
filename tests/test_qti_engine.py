import unittest
from datetime import datetime, timezone
from qti_engine.models import InstrumentSpec, TradeIntent
from qti_engine.shield import Shield, RiskPolicy
from qti_engine.paper import PaperEngine
from qti_engine.indicators import ema, rsi, vwap

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.spec = InstrumentSpec("BTCUSDT", "BYBIT", "crypto", qty_step=0.001,
                                   min_qty=0.001, min_notional=5, fee_rate=0.001)
        now = datetime.now(timezone.utc).isoformat()
        self.intent = TradeIntent("sig-1", "BTCUSDT", "long", 50000, 49500, 51000,
                                  "M5", "test", "0.1", now, now)
    def test_kill_switch_is_default(self):
        approval = Shield().approve(self.intent, self.spec)
        self.assertFalse(approval.approved)
        self.assertEqual(approval.reason, "KILL_SWITCH_ON")
    def test_risk_sizing_and_paper_fill(self):
        shield = Shield(RiskPolicy(kill_switch=False))
        approval = shield.approve(self.intent, self.spec)
        self.assertTrue(approval.approved)
        self.assertLessEqual(approval.planned_risk_usdt, 45.0)
        self.assertGreater(approval.planned_risk_usdt, 44.0)
        position = PaperEngine().open_position(self.intent, self.spec, approval)
        self.assertGreater(position.entry_fill, self.intent.entry)
        self.assertEqual(position.status, "open")
    def test_approval_cannot_be_reused_for_another_signal(self):
        shield=Shield(RiskPolicy(kill_switch=False))
        approval=shield.approve(self.intent,self.spec)
        other=TradeIntent(**{**self.intent.to_dict(),"signal_id":"different-signal"})
        with self.assertRaises(ValueError): PaperEngine().open_position(other,self.spec,approval)
    def test_position_cannot_close_with_changed_contract_spec(self):
        shield=Shield(RiskPolicy(kill_switch=False))
        approval=shield.approve(self.intent,self.spec)
        position=PaperEngine().open_position(self.intent,self.spec,approval)
        changed=InstrumentSpec("BTCUSDT","BYBIT","crypto",qty_step=0.001,min_qty=0.001,
                               min_notional=5,fee_rate=0.0001)
        with self.assertRaises(ValueError): PaperEngine.close_position(position,50100,changed,"test")
    def test_approval_rejects_changed_contract_cost_spec(self):
        shield=Shield(RiskPolicy(kill_switch=False))
        approval=shield.approve(self.intent,self.spec)
        changed=InstrumentSpec("BTCUSDT","BYBIT","crypto",qty_step=0.001,min_qty=0.001,
                               min_notional=5,fee_rate=0.0001)
        with self.assertRaises(ValueError): PaperEngine().open_position(self.intent,changed,approval)
    def test_stale_data_rejected(self):
        old = TradeIntent(**{**self.intent.to_dict(), "data_timestamp":"2000-01-01T00:00:00+00:00"})
        approval = Shield(RiskPolicy(kill_switch=False)).approve(old, self.spec)
        self.assertFalse(approval.approved)
        self.assertEqual(approval.reason, "STALE_OR_FUTURE_DATA")
    def test_daily_loss_and_portfolio_risk_limits(self):
        shield=Shield(RiskPolicy(kill_switch=False))
        daily=shield.approve(self.intent,self.spec,daily_realized_pnl_usdt=-90)
        self.assertFalse(daily.approved)
        self.assertEqual(daily.reason,"DAILY_LOSS_LIMIT")
        portfolio=shield.approve(self.intent,self.spec,open_risk_usdt=46)
        self.assertFalse(portfolio.approved)
        self.assertEqual(portfolio.reason,"PORTFOLIO_OPEN_RISK_LIMIT")
    def test_prices_must_match_instrument_tick(self):
        bad=TradeIntent(**{**self.intent.to_dict(),"entry":50000.00005})
        approval=Shield(RiskPolicy(kill_switch=False)).approve(bad,self.spec)
        self.assertFalse(approval.approved)
        self.assertEqual(approval.reason,"PRICE_NOT_ON_TICK")
    def test_shield_rejects_policy_escalation_and_bad_portfolio_state(self):
        escalated=Shield(RiskPolicy(kill_switch=False,risk_per_trade_pct=0.02))
        self.assertEqual(escalated.approve(self.intent,self.spec).reason,"INVALID_RISK_POLICY")
        invalid=Shield(RiskPolicy(kill_switch=False)).approve(self.intent,self.spec,open_risk_usdt=-1)
        self.assertEqual(invalid.reason,"INVALID_PORTFOLIO_STATE")
    def test_shield_rejects_policy_loosened_beyond_hard_caps(self):
        for policy in (RiskPolicy(kill_switch=False,risk_per_trade_pct=0.02),
                       RiskPolicy(kill_switch=False,equity_usdt=5000),
                       RiskPolicy(kill_switch=False,max_data_age_seconds=1000)):
            approval=Shield(policy).approve(self.intent,self.spec)
            self.assertFalse(approval.approved)
            self.assertEqual(approval.reason,"INVALID_RISK_POLICY" if policy.equity_usdt==4500 else "INVALID_EQUITY")
    def test_bad_stop_rejected(self):
        bad = TradeIntent(**{**self.intent.to_dict(), "stop":50100})
        approval = Shield(RiskPolicy(kill_switch=False)).approve(bad, self.spec)
        self.assertFalse(approval.approved)
        self.assertEqual(approval.reason, "INVALID_LONG_LEVELS")
    def test_indicators(self):
        self.assertIsNotNone(ema(list(range(1, 31)), 10))
        self.assertGreater(rsi(list(range(1, 20))), 99)
        bars=[{"high":2,"low":1,"close":2,"volume":10}]
        self.assertAlmostEqual(vwap(bars), 5/3)


    def test_extended_indicators(self):
        from qti_engine.indicators import macd, bollinger, donchian, obv, mfi, classify_regime
        closes=[float(100+i) for i in range(40)]
        bars=[{"open":x,"high":x+1,"low":x-1,"close":x,"volume":10} for x in closes]
        self.assertIsNotNone(macd(closes))
        self.assertGreater(bollinger(closes)["upper"],bollinger(closes)["lower"])
        self.assertEqual(donchian(bars,10)["upper"],140.0)
        self.assertGreater(obv(bars),0)
        self.assertEqual(mfi(bars),100.0)
        self.assertEqual(classify_regime(30,0.5),"trend")

if __name__ == "__main__":
    unittest.main()
