import unittest
from qti_engine.lab import run_backtest
from qti_engine.models import InstrumentSpec

class LabTests(unittest.TestCase):
    def setUp(self):
        self.spec=InstrumentSpec("BTCUSDT","BYBIT","crypto",qty_step=0.001,min_qty=0.001,
                                min_notional=5,fee_rate=0.001,slippage_bps=2)
        self.bars=[{"open":100,"high":101,"low":99,"close":100,"volume":1},
                   {"open":100,"high":111,"low":99,"close":109,"volume":1},
                   {"open":109,"high":110,"low":108,"close":109,"volume":1}]
    def test_enters_on_next_bar_and_takes_target(self):
        def strategy(history):
            return {"side":"long","stop":95,"target":110,"signal_id":"a"} if len(history)==1 else None
        result=run_backtest(self.bars,strategy,self.spec)
        self.assertEqual(result["trade_count"],1)
        self.assertEqual(result["trades"][0]["entry_index"],1)
        self.assertEqual(result["trades"][0]["exit_reason"],"target")
    def test_ambiguous_bar_is_resolved_as_stop(self):
        bars=[self.bars[0],{"open":100,"high":111,"low":94,"close":105,"volume":1},self.bars[2]]
        def strategy(history):
            return {"side":"long","stop":95,"target":110} if len(history)==1 else None
        result=run_backtest(bars,strategy,self.spec)
        self.assertEqual(result["trades"][0]["exit_reason"],"stop_ambiguous_bar")
        self.assertLess(result["net_pnl"],0)
    def test_quantity_respects_step_and_prices_respect_tick(self):
        spec=InstrumentSpec("BTCUSDT","BYBIT","crypto",qty_step=0.1,min_qty=0.1,
                            min_notional=5,fee_rate=0.001,slippage_bps=2,price_tick=0.5)
        result=run_backtest(self.bars,lambda h: {"side":"long","stop":95,"target":110} if len(h)==1 else None,spec)
        trade=result["trades"][0]
        self.assertAlmostEqual(trade["quantity"]/0.1,round(trade["quantity"]/0.1))
        self.assertAlmostEqual(trade["entry"]/0.5,round(trade["entry"]/0.5))
        self.assertAlmostEqual(trade["exit"]/0.5,round(trade["exit"]/0.5))
    def test_unclosed_final_trade_is_not_scored(self):
        quiet={"open":100,"high":105,"low":99,"close":102,"volume":1}
        bars=[self.bars[0],quiet,quiet]
        result=run_backtest(bars,lambda h: {"side":"long","stop":95,"target":110},self.spec)
        self.assertEqual(result["trade_count"],0)
if __name__=="__main__": unittest.main()
