import unittest
from qti_engine.models import InstrumentSpec
from qti_engine.walkforward import run_walk_forward
class WalkForwardTests(unittest.TestCase):
 def setUp(self):
  self.bars=[]
  for i in range(100):
   o=100.0+i
   self.bars.append({"open":o,"high":o+3,"low":o-1,"close":o+0.5,"volume":100})
  self.spec=InstrumentSpec("TEST","SIM","test",qty_step=0.01,min_qty=0.01,min_notional=1,
                           fee_rate=0.0005,slippage_bps=1,price_tick=0.01)
 def test_train_selection_and_oos_are_separate(self):
  def long_setup(history):
   if not history:return None
   p=history[-1]["close"]
   return {"side":"long","stop":p-1.0,"target":p+1.5}
  result=run_walk_forward(self.bars,{"simple":long_setup},self.spec,
                          train_bars=30,test_bars=10,min_train_trades=2)
  self.assertGreaterEqual(len(result["folds"]),2)
  self.assertEqual(result["selected_strategies"],["simple"]*len(result["selected_strategies"]))
  self.assertGreater(result["oos_trade_count"],0)
  self.assertIn("historical estimates",result["warning"])
 def test_requires_enough_history(self):
  with self.assertRaises(ValueError):
   run_walk_forward(self.bars[:20],{"x":lambda _:None},self.spec,train_bars=15,test_bars=10)
if __name__=="__main__": unittest.main()
