"""Small deterministic agent bus. No LLM credentials or live execution are included."""
from dataclasses import dataclass,asdict
from datetime import datetime,timezone
import uuid

ROUTES={
 "Coordinator":{"Scout","Lab","Shield","Pilot","Journal","AdaptiveLearning"},
 "Scout":{"Coordinator","Lab"},
 "Lab":{"Coordinator","Shield"},
 "Shield":{"Coordinator","Journal"},
 "Pilot":{"Coordinator","Journal"},
 "Journal":{"Coordinator"},
 "AdaptiveLearning":{"Coordinator","Lab"},
}
@dataclass(frozen=True)
class AgentMessage:
    message_id:str
    sender:str
    recipient:str
    kind:str
    payload:dict
    created_at:str

class AgentBus:
    def __init__(self,journal=None):
        self.handlers={}
        self.journal=journal
    def register(self,role,handler):
        if role not in ROUTES or role in self.handlers:
            raise ValueError("unknown or duplicate agent role")
        self.handlers[role]=handler
    def send(self,sender,recipient,kind,payload):
        if recipient not in ROUTES.get(sender,set()):
            raise PermissionError("agent route is not permitted")
        if recipient not in self.handlers:
            raise RuntimeError("recipient agent is not registered")
        msg=AgentMessage(uuid.uuid4().hex,sender,recipient,kind,dict(payload),
                         datetime.now(timezone.utc).isoformat())
        if self.journal:
            self.journal.record("agent_message",asdict(msg))
        result=self.handlers[recipient](msg)
        if self.journal:
            self.journal.record("agent_response",{"message_id":msg.message_id,
                "agent":recipient,"result":result})
        return result

class CoordinatorRuntime:
    """Coordinator-only entry point; all agent actions remain paper/research scoped."""
    def __init__(self,bus):
        self.bus=bus
    def request(self,agent,kind,payload):
        if agent not in {"Scout","Lab","Shield","Pilot","Journal","AdaptiveLearning"}:
            raise ValueError("unknown agent")
        return self.bus.send("Coordinator",agent,kind,payload)
    def status(self):
        return {"registered_agents":sorted(self.bus.handlers),
                "real_trading_enabled":False,"mode":"paper_only",
                "note":"Deterministic orchestration only; an LLM provider must be configured separately for model-driven reasoning."}
