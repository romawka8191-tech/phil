import unittest
from qti_engine.cross_asset import pct_returns, pearson_correlation, cross_asset_snapshot
class CrossAssetTests(unittest.TestCase):
    def test_returns_align_by_timestamp(self):
        rows=[{"timestamp":"2","close":110},{"timestamp":"1","close":100}]
        self.assertAlmostEqual(list(pct_returns(rows).values())[0],0.1)
    def test_correlation_positive(self):
        x={str(i):float(i) for i in range(25)}
        y={str(i):float(i*2) for i in range(25)}
        self.assertAlmostEqual(pearson_correlation(x,y)["correlation"],1.0)
    def test_insufficient_overlap_is_not_fabricated(self):
        self.assertIsNone(pearson_correlation({"a":1},{"a":2},20)["correlation"])
    def test_snapshot_discloses_non_predictive_context(self):
        s=cross_asset_snapshot({"A":[{"timestamp":str(i),"close":100+i} for i in range(25)],
                                "B":[{"timestamp":str(i),"close":200+i} for i in range(25)]})
        self.assertIn("not a directional signal",s["warning"])
if __name__=="__main__": unittest.main()
