import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from qti_engine.agents.defaults import build_agent_team
from qti_engine.journal import Journal
from qti_engine.shield import Shield, RiskPolicy


class PaperPilotTests(unittest.TestCase):
    def _payload(self):
        now=datetime.now(timezone.utc).isoformat()
        return {
            "intent": {
                "signal_id":"pilot-test-001","symbol":"BTCUSDT","side":"long",
                "entry":100000.0,"stop":99000.0,"target":102000.0,
                "timeframe":"5","strategy_id":"unit-test","strategy_version":"1",
                "created_at":now,"data_timestamp":now,"confidence":0.8,
                "rationale":"unit test only"
            },
            "instrument_spec": {
                "symbol":"BTCUSDT","venue":"BYBIT","asset_class":"crypto",
                "market_type":"spot","qty_step":0.000001,"min_qty":0.000001,
                "min_notional":5.0,"fee_rate":0.001,"slippage_bps":2.0,
                "price_tick":0.1
            }
        }

    def test_pilot_rejects_when_kill_switch_is_on(self):
        with tempfile.TemporaryDirectory() as d:
            team=build_agent_team(journal=Journal(Path(d)/"events.jsonl"))
            result=team.request("Pilot","open",self._payload())
            self.assertEqual(result["status"],"REJECTED_BY_SHIELD")
            self.assertEqual(result["reason"],"KILL_SWITCH_ON")
            self.assertIs(result["real_order_sent"],False)

    def test_shield_rejects_shorting_on_spot(self):
        with tempfile.TemporaryDirectory() as d:
            payload=self._payload()
            payload["intent"].update({"side":"short","stop":101000.0,"target":98000.0})
            team=build_agent_team(journal=Journal(Path(d)/"events.jsonl"),
                                  shield=Shield(RiskPolicy(kill_switch=False)))
            result=team.request("Pilot","open",payload)
            self.assertEqual(result["status"],"REJECTED_BY_SHIELD")
            self.assertEqual(result["reason"],"SHORT_NOT_ALLOWED_ON_SPOT")

    def test_open_paper_position_survives_restart_and_stop_closes_it(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"events.jsonl"
            shield=Shield(RiskPolicy(kill_switch=False))
            first=build_agent_team(journal=Journal(path),shield=shield)
            opened=first.request("Pilot","open",self._payload())
            self.assertEqual(opened["status"],"PAPER_OPENED")
            restarted=build_agent_team(journal=Journal(path),shield=Shield(RiskPolicy(kill_switch=False)))
            result=restarted.request("Pilot","update_bar",{
                "action":"update_bar","symbol":"BTCUSDT",
                "bar":{"open":100000.0,"high":100100.0,"low":98900.0,"close":99500.0}
            })
            self.assertEqual(result["status"],"PAPER_BAR_PROCESSED")
            self.assertEqual(len(result["closed_positions"]),1)
            self.assertIs(result["real_order_sent"],False)

    def test_pilot_opens_and_closes_paper_position_after_shield_approval(self):
        with tempfile.TemporaryDirectory() as d:
            journal=Journal(Path(d)/"events.jsonl")
            shield=Shield(RiskPolicy(kill_switch=False))
            team=build_agent_team(journal=journal,shield=shield)
            opened=team.request("Pilot","open",self._payload())
            self.assertEqual(opened["status"],"PAPER_OPENED")
            self.assertIs(opened["real_order_sent"],False)
            self.assertTrue(opened["approval"]["approved"])
            position_id=opened["position"]["position_id"]
            closed=team.request("Pilot","close",{
                "action":"close","position_id":position_id,
                "exit_price":101000.0,"reason":"unit_test"
            })
            self.assertEqual(closed["status"],"PAPER_CLOSED")
            self.assertIs(closed["real_order_sent"],False)
            self.assertGreater(closed["net_pnl_usdt"],0)
            rows=[json.loads(x) for x in (Path(d)/"events.jsonl").read_text().splitlines()]
            types=[x["event_type"] for x in rows]
            self.assertIn("shield_decision",types)
            self.assertIn("paper_position_opened",types)
            self.assertIn("paper_position_closed",types)


if __name__=="__main__":
    unittest.main()
