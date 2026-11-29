"""Read-only attachment for a bounded historical export. No trading connector mutations."""
from zoneinfo import ZoneInfo
import csv
import sys
from datetime import datetime,timedelta,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.mt5_time import decode,decode_pair,query_time,XM_SERVER,XM_ZONE


def fetch(sdk,symbol,frame,start,end,server,login,out):
    def identity():
        account=sdk.account_info()
        terminal=sdk.terminal_info()
        if not (account and terminal and terminal.connected and not terminal.trade_allowed and
                account.login==login and account.server==server==XM_SERVER and
                account.trade_mode==sdk.ACCOUNT_TRADE_MODE_DEMO and account.margin_mode==sdk.ACCOUNT_MARGIN_MODE_RETAIL_HEDGING):
            raise ValueError("Require the configured XM hedging DEMO terminal with AutoTrading OFF")
    identity()
    if symbol!="GOLD" or frame not in ("tick","m1","m5","m15","m30","h1","h4"):
        raise ValueError("Unsupported contract or timeframe")
    zones={"rate":XM_ZONE,"history_tick":"UTC"}
    tick=frame=="tick"
    fields=["bid","ask"] if tick else ["open","high","low","close","tick_volume"]
    out.writerow(["time",*fields])
    cursor=start
    total=0
    while cursor<end:
        stop=min(end,cursor+(timedelta(minutes=15) if tick else timedelta(days=7)))
        identity()
        if tick:
            rows=sdk.copy_ticks_range(symbol,cursor,stop,sdk.COPY_TICKS_ALL)
        else:
            boundaries=[query_time(t,"rate",zones,server=server) for t in (cursor,stop)]
            rows=sdk.copy_rates_range(symbol,getattr(sdk,"TIMEFRAME_"+frame.upper()),*boundaries)
        if rows is None: raise ValueError(f"Broker history query failed: {cursor.isoformat()} to {stop.isoformat()}")
        for row in rows:
            t=decode_pair(row["time"],row["time_msc"],"history_tick",zones) if tick else decode(row["time"],"rate",zones)
            if cursor<=t<stop:
                total+=1
                if total>250000:raise ValueError("Export exceeds 250000 records; shorten interval")
                out.writerow([t.astimezone(timezone.utc if tick else ZoneInfo(XM_ZONE)).replace(tzinfo=None).isoformat(timespec="microseconds"),*[row[k] for k in fields]])
        cursor=stop
    identity()
    if not total:raise ValueError(f"No broker history: {start.isoformat()} to {end.isoformat()}")


if __name__=="__main__":
    if sys.platform!="win32":sys.exit("Native Windows MT5 terminal required")
    import MetaTrader5 as sdk
    from tools.mt5_readonly import environment
    try:
        login,server,path=environment(ROOT)
        if not sdk.initialize(path=path,timeout=10000):sys.exit("Terminal attachment failed")
        fetch(sdk,"GOLD",sys.argv[1],datetime.fromisoformat(sys.argv[2]),datetime.fromisoformat(sys.argv[3]),server,login,csv.writer(sys.stdout))
    except ValueError as exc:
        sys.exit(str(exc))
    finally:sdk.shutdown()
