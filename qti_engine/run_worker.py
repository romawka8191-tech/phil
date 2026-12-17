"""Run the read-only Bybit public data collector as a long-lived process."""
import asyncio
import os
import signal
from .worker import run_bybit_symbols,run_twelvedata_polling
from .adapters.bybit_public import BybitPublicData

async def run(stop,coordinator=None):
    category=os.getenv("QTI_BYBIT_CATEGORY","spot").lower()
    public=BybitPublicData()
    auto_paper=os.getenv("QTI_PAPER_AUTOTRADE","false").lower() in ("1","true","yes")
    interval=os.getenv("QTI_BYBIT_INTERVAL","5")
    if os.getenv("QTI_AUTO_DISCOVER","true").lower() in ("1","true","yes"):
        catalog=await asyncio.to_thread(public.instruments,category,1000,10)
        if not catalog.get("complete",False):
            raise RuntimeError("Bybit instrument catalog is incomplete; refusing to claim full-market coverage")
        # The risk engine is denominated in USDT; do not mix quote currencies.
        symbols=[item["symbol"] for item in catalog["instruments"]
                 if item.get("quote_coin")=="USDT"]
        ticker_rows=await asyncio.to_thread(public.tickers,category)
        turnover={row["symbol"]:row["turnover_24h"] for row in ticker_rows}
        ranked=[symbol for symbol in sorted(symbols,key=lambda s:turnover.get(s,0),reverse=True)]
    else:
        symbols=[x.strip().upper() for x in os.getenv("QTI_BYBIT_SYMBOLS","BTCUSDT,ETHUSDT").split(",") if x.strip()]
        ranked=list(symbols)
    maximum=int(os.getenv("QTI_MAX_SYMBOLS","0"))
    if maximum>0:
        symbols=symbols[:maximum]
    selected=set(symbols)
    ranked=[symbol for symbol in ranked if symbol in selected]
    if not symbols:
        raise RuntimeError("Bybit returned no active instruments")
    store_path=os.getenv("QTI_HISTORY_DB","data/qti_history.sqlite3")
    from .storage import HistoricalStore
    store=HistoricalStore(store_path)
    store.record_event("market_universe_discovered",{
        "category":category,"symbol_count":len(symbols),
        "flow_symbols":ranked[:max(0,int(os.getenv("QTI_FLOW_SYMBOLS","30"))) ]
    },venue="BYBIT")
    if os.getenv("QTI_HISTORY_PREFILL","true").lower() in ("1","true","yes"):
        semaphore=asyncio.Semaphore(max(1,int(os.getenv("QTI_PREFILL_CONCURRENCY","5"))))
        async def prefill(symbol):
            async with semaphore:
                try:
                    bars=await asyncio.to_thread(public.klines,symbol,interval,category,1000,False)
                    store.upsert_bars("BYBIT",symbol,interval,bars)
                    store.record_event("history_prefill",{"bar_count":len(bars)},
                                       venue="BYBIT",symbol=symbol,
                                       timestamp=bars[-1]["timestamp"])
                except Exception as exc:
                    store.record_event("history_prefill_error",{"error":type(exc).__name__},
                                       venue="BYBIT",symbol=symbol)
        await asyncio.gather(*(prefill(symbol) for symbol in symbols))
    tasks=[]
    flow_limit=max(0,int(os.getenv("QTI_FLOW_SYMBOLS","30")))
    flow_symbols=ranked[:flow_limit]
    flow_set=set(flow_symbols)
    candle_symbols=[symbol for symbol in symbols if symbol not in flow_set]
    candle_batch_size=100
    for offset in range(0,len(candle_symbols),candle_batch_size):
        batch=candle_symbols[offset:offset+candle_batch_size]
        tasks.append(asyncio.create_task(run_bybit_symbols(
            batch,interval,category,store=store,stop_event=stop,
            include_orderbook=False,include_trades=False,coordinator=coordinator,
            auto_paper=False,public_data=public)))
    for offset in range(0,len(flow_symbols),20):
        batch=flow_symbols[offset:offset+20]
        tasks.append(asyncio.create_task(run_bybit_symbols(
            batch,interval,category,store=store,stop_event=stop,
            include_orderbook=True,include_trades=True,coordinator=coordinator,
            auto_paper=auto_paper,public_data=public)))
    refs=[x.strip() for x in os.getenv("QTI_REFERENCE_SYMBOLS","XAU/USD,XAG/USD,EUR/USD,GBP/USD,USD/JPY").split(",") if x.strip()]
    if os.getenv("TWELVEDATA_API_KEY") and refs:
        tasks.append(asyncio.create_task(run_twelvedata_polling(refs,
            os.getenv("QTI_REFERENCE_INTERVAL","5min"),store=store,stop_event=stop)))
    try:
        await asyncio.gather(*tasks)
    finally:
        stop.set()
        for task in tasks:
            if not task.done(): task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
    return {"category":category,"symbols":len(symbols),"flow_symbols":len(flow_symbols),
            "batches":len(tasks),"stopped":True}

async def main():
    stop=asyncio.Event()
    loop=asyncio.get_running_loop()
    for sig in (signal.SIGINT,signal.SIGTERM):
        try: loop.add_signal_handler(sig,stop.set)
        except (NotImplementedError,RuntimeError): pass
    await run(stop)

if __name__=="__main__":
    try: asyncio.run(main())
    except KeyboardInterrupt: pass
