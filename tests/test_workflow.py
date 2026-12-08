import json
import tempfile
import unittest
from datetime import datetime,timezone
from pathlib import Path
from qti_engine.models import InstrumentSpec,TradeIntent
from qti_engine.shield import Shield,RiskPolicy
from qti_engine.journal import Journal
from qti_engine.workflow import PaperWorkflow
class WorkflowTests(unittest.TestCase):
    class FakeNotifier:
        def __init__(self): self.messages=[]
        def send(self,message): self.messages.append(message)
    def setUp(self):
        now=datetime.now(timezone.utc).isoformat()
        self.intent=TradeIntent("wf-1","BTCUSDT","long",50000,49500,51000,"M5","demo","1",now,now)
        self.spec=InstrumentSpec("BTCUSDT","BYBIT","crypto",qty_step=0.001,min_qty=0.001,
                                 min_notional=5,fee_rate=0.001,price_tick=0.1)
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.journal=Journal(Path(self.tmp.name)/"events.jsonl")
    def test_default_kill_switch_rejects_and_journals(self):
        result=PaperWorkflow(journal=self.journal).process(self.intent,self.spec)
        self.assertEqual(result["status"],"rejected")
        rows=[json.loads(x) for x in self.journal.path.read_text().splitlines()]
        self.assertEqual([x["event_type"] for x in rows],["signal_received","shield_decision","paper_rejected"])
    def test_approved_intent_opens_only_paper_position(self):
        notifier=self.FakeNotifier()
        workflow=PaperWorkflow(shield=Shield(RiskPolicy(kill_switch=False)),journal=self.journal,notifier=notifier)
        result=workflow.process(self.intent,self.spec)
        self.assertEqual(result["status"],"paper_opened")
        self.assertEqual(result["position"].symbol,"BTCUSDT")
        self.assertEqual(len(notifier.messages),1)
        self.assertIn("Реальные ордера отключены",notifier.messages[0])
        rows=[json.loads(x) for x in self.journal.path.read_text().splitlines()]
        self.assertEqual(rows[-1]["event_type"],"paper_position_opened")
if __name__=="__main__": unittest.main()
