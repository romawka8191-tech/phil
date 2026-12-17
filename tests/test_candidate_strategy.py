import unittest
from qti_engine.strategies import ema_atr_breakout
from qti_engine.agents.defaults import build_agent_team
from qti_engine.models import InstrumentSpec


class CandidateStrategyTests(unittest.TestCase):
    def test_candidate_waits_for_sufficient_history(self):
        self.assertIsNone(ema_atr_breakout([]))

    def test_lab_has_registered_candidate_strategy(self):
        bars=[]
        for i in range(100):
            close=100.0+i*0.05
            bars.append({"timestamp":str(i),"open":close-0.01,
                         "high":close+0.03,"low":close-0.03,
                         "close":close,"volume":1000.0})
        spec=InstrumentSpec(symbol="BTCUSDT",venue="BYBIT",asset_class="crypto",
                            qty_step=0.001,min_qty=0.001,min_notional=5,
                            fee_rate=0.001,slippage_bps=2,price_tick=0.1)
        team=build_agent_team()
        result=team.request("Lab","backtest",{
            "strategy_id":"ema_atr_breakout_v1","bars":bars,
            "instrument_spec":spec.__dict__,"starting_equity":4500,
            "risk_pct":0.01
        })
        self.assertIn("trade_count",result)
        self.assertEqual(result["trade_count"],0)


if __name__=="__main__":
    unittest.main()
