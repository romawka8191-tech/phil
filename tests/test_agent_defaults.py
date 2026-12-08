import tempfile,unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from qti_engine.agents.defaults import build_agent_team
from qti_engine.journal import Journal
class DefaultTeamTests(unittest.TestCase):
 def test_coordinator_can_request_journal_and_learning_proposal(self):
  with tempfile.TemporaryDirectory() as d:
   journal=Journal(Path(d)/"events.jsonl")
   coordinator=build_agent_team(journal=journal)
   proposal=coordinator.request("AdaptiveLearning","propose",{"idea":"test only"})
   self.assertEqual(proposal["status"],"PROPOSAL_ONLY")
   result=coordinator.request("Journal","record",{"event_type":"manual_note","payload":{"ok":True}})
   self.assertEqual(result["event_type"],"manual_note")
 def test_lab_requires_registered_strategy(self):
  with tempfile.TemporaryDirectory() as d:
   coordinator=build_agent_team(journal=Journal(Path(d)/"events.jsonl"))
   result=coordinator.request("Lab","backtest",{"strategy_id":"unknown"})
   self.assertEqual(result["status"],"NO_REGISTERED_STRATEGY")
if __name__=="__main__": unittest.main()
