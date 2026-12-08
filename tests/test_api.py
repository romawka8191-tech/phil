import tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
from qti_engine.api import create_app
from qti_engine.storage import HistoricalStore
class DashboardApiTests(unittest.TestCase):
 def test_status_requires_token_and_reports_paper_risk(self):
  with tempfile.TemporaryDirectory() as d:
   app=create_app(Path(d)/"history.db",token="test-secret")
   client=TestClient(app)
   self.assertEqual(client.get("/api/health").status_code,200)
   self.assertEqual(client.get("/api/status").status_code,401)
   result=client.get("/api/status",headers={"Authorization":"Bearer test-secret"})
   self.assertEqual(result.status_code,200)
   self.assertFalse(result.json()["real_trading_enabled"])
   self.assertEqual(result.json()["risk_per_trade_usdt"],90)
 def test_dashboard_and_manifest_are_served(self):
  with tempfile.TemporaryDirectory() as d:
   client=TestClient(create_app(Path(d)/"history.db",token="x"))
   self.assertEqual(client.get("/").status_code,200)
   self.assertEqual(client.get("/manifest.webmanifest").status_code,200)
if __name__=="__main__": unittest.main()
