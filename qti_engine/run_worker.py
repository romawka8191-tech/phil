"""Run the read-only Bybit public data collector as a long-lived process."""
import asyncio
import os
import signal
from .worker import run_bybit_stream,run_twelvedata_polling

async def main():
    symbols=[x.strip().upper() for x in os.getenv("QTI_BYBIT_SYMBOLS","BTCUSDT,ETHUSDT").split(",") if x.strip()]
    interval=os.getenv("QTI_BYBIT_INTERVAL","5")
    category=os.getenv("QTI_BYBIT_CATEGORY","linear")
    stop=asyncio.Event()
    loop=asyncio.get_running_loop()
    for sig in (signal.SIGINT,signal.SIGTERM):
        try: loop.add_signal_handler(sig,stop.set)
        except NotImplementedError: pass
    tasks=[asyncio.create_task(run_bybit_stream(s,interval,category,stop_event=stop))
           for s in symbols]
    refs=[x.strip() for x in os.getenv("QTI_REFERENCE_SYMBOLS","XAU/USD,XAG/USD,EUR/USD,GBP/USD,USD/JPY").split(",") if x.strip()]
    if os.getenv("TWELVEDATA_API_KEY") and refs:
        tasks.append(asyncio.create_task(run_twelvedata_polling(refs,
            os.getenv("QTI_REFERENCE_INTERVAL","5min"),stop_event=stop)))
    try:
        await asyncio.gather(*tasks)
    finally:
        stop.set()
        for task in tasks:
            if not task.done(): task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)

if __name__=="__main__":
    try: asyncio.run(main())
    except KeyboardInterrupt: pass
