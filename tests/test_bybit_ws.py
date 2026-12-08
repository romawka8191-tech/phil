import asyncio,json,unittest
from qti_engine.adapters.bybit_ws import BybitWebSocket
class FakeSocket:
 def __init__(self): self.sent=[]
 async def __aenter__(self): return self
 async def __aexit__(self,*args): return False
 async def send(self,value): self.sent.append(json.loads(value))
 def __aiter__(self):
  async def gen():
   yield json.dumps({"topic":"publicTrade.BTCUSDT","data":[{"p":"1"}]})
  return gen()
class WebSocketTests(unittest.IsolatedAsyncioTestCase):
 async def test_subscribe_and_dispatch_public_message(self):
  sock=FakeSocket(); stopped=asyncio.Event(); received=[]
  async def connect(url): return sock
  def callback(message): received.append(message); stopped.set()
  client=BybitWebSocket("linear",["publicTrade.BTCUSDT"],callback,connector=connect)
  await client.run_forever(stopped)
  self.assertEqual(sock.sent[0],{"op":"subscribe","args":["publicTrade.BTCUSDT"]})
  self.assertEqual(len(received),1); self.assertIn("_received_at",received[0])
 def test_topic_builder(self):
  self.assertEqual(BybitWebSocket.topics_for("BTCUSDT"),
   ["kline.5.BTCUSDT","orderbook.50.BTCUSDT","publicTrade.BTCUSDT"])
  with self.assertRaises(ValueError): BybitWebSocket("private",["x"],lambda _:None)
if __name__=="__main__": unittest.main()
