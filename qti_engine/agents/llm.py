"""Optional OpenAI-compatible LLM adapter; disabled until an API key is configured.
Model output is advisory JSON only. This class has no broker or order tools.
"""
import json
import os
from pathlib import Path
from urllib.request import Request,urlopen

class AgentProviderError(RuntimeError): pass

class OpenAIChatAgent:
    def __init__(self,role,*,api_key=None,model=None,base_url=None,timeout=35):
        allowed={"COORDINATOR","SCOUT","LAB","SHIELD","JOURNAL","PILOT","ADAPTIVE_LEARNING"}
        role=role.upper()
        if role not in allowed: raise ValueError("unknown agent role")
        self.role=role
        self.api_key=api_key or os.getenv("OPENAI_API_KEY")
        self.model=model or os.getenv("QTI_AGENT_MODEL","gpt-4o-mini")
        self.base_url=(base_url or os.getenv("OPENAI_BASE_URL","https://api.openai.com/v1")).rstrip("/")
        self.timeout=timeout
        self.prompt_path=Path(__file__).resolve().parents[2]/"docs"/"agents"/(role+".md")
    def run(self,payload):
        if not self.api_key:
            raise AgentProviderError("OPENAI_API_KEY is not configured; agent model calls are disabled")
        if not self.prompt_path.exists():
            raise AgentProviderError("agent role prompt is missing")
        system=self.prompt_path.read_text(encoding="utf-8")
        user=json.dumps(payload,ensure_ascii=False,sort_keys=True,default=str)
        body={"model":self.model,"temperature":0,"response_format":{"type":"json_object"},
              "messages":[{"role":"system","content":system},
                          {"role":"user","content":"Return a JSON object only. Input data: "+user}]}
        request=Request(self.base_url+"/chat/completions",data=json.dumps(body).encode(),
                        headers={"Authorization":"Bearer "+self.api_key,
                                 "Content-Type":"application/json"})
        try:
            with urlopen(request,timeout=self.timeout) as response:
                result=json.loads(response.read().decode())
            content=result["choices"][0]["message"]["content"]
            parsed=json.loads(content)
            if not isinstance(parsed,dict): raise ValueError("agent response must be an object")
            return {"role":self.role,"model":self.model,"output":parsed,
                    "usage":result.get("usage",{}),"advisory_only":True}
        except Exception as exc:
            raise AgentProviderError("agent provider request or JSON validation failed: "+type(exc).__name__) from exc
