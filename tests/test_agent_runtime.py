import unittest
from qti_engine.agents.runtime import AgentBus,CoordinatorRuntime
class AgentRuntimeTests(unittest.TestCase):
 def test_coordinator_routes_to_registered_agent(self):
  bus=AgentBus(); bus.register("Scout",lambda m:{"seen":m.kind})
  self.assertEqual(CoordinatorRuntime(bus).request("Scout","scan",{})["seen"],"scan")
 def test_agent_cannot_bypass_role_permissions(self):
  bus=AgentBus(); bus.register("Shield",lambda m:{"ok":True})
  with self.assertRaises(PermissionError): bus.send("Scout","Shield","approve",{})
 def test_status_is_paper_only(self):
  status=CoordinatorRuntime(AgentBus()).status()
  self.assertFalse(status["real_trading_enabled"]); self.assertEqual(status["mode"],"paper_only")
if __name__=="__main__": unittest.main()
