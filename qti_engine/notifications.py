"""Optional Telegram notifier. Outbound alerts only; no trading controls."""
import json
import os
from urllib.request import Request,urlopen

class TelegramNotifier:
    def __init__(self,token=None,chat_id=None,timeout=8):
        self.token=token or os.getenv("TELEGRAM_BOT_TOKEN")
        self.chat_id=chat_id or os.getenv("TELEGRAM_CHAT_ID")
        self.timeout=timeout
    @property
    def configured(self):
        return bool(self.token and self.chat_id)
    def send(self,text):
        if not self.configured:
            raise RuntimeError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are required")
        body=json.dumps({"chat_id":self.chat_id,"text":str(text)[:4000],
                         "disable_web_page_preview":True}).encode()
        request=Request("https://api.telegram.org/bot"+self.token+"/sendMessage",
                        data=body,headers={"Content-Type":"application/json"})
        try:
            with urlopen(request,timeout=self.timeout) as response:
                result=json.loads(response.read().decode())
        except Exception as exc:
            raise RuntimeError("Telegram notification failed: "+type(exc).__name__) from exc
        if not result.get("ok"):
            raise RuntimeError("Telegram rejected notification")
        return True
