"""Read-only comparison of native gold bars against an independently captured tick."""
from datetime import timedelta
from math import isfinite
from src.mt5_time import decode, query_time, XM_SERVER, XM_ZONE


def compare(sdk, symbol, zones, server, tick_utc):
    if server != XM_SERVER or zones.get("rate") != XM_ZONE or zones.get("tick") != XM_ZONE or zones.get("history_tick","UTC") != "UTC":
        raise ValueError("XM rate acceptance requires the exact XM server, Nicosia rates/live ticks and UTC historical ticks")
    result = {}
    fields = ("open","high","low","close","tick_volume","spread")
    for tf, minutes in (("M5",5),("M15",15),("H1",60),("H4",240)):
        code = getattr(sdk,"TIMEFRAME_"+tf)
        width = timedelta(minutes=minutes)
        def normalized(raw, method):
            if raw is None or len(raw)!=2:
                raise ValueError(f"{tf} {method}: expected two completed bars, got {None if raw is None else len(raw)}")
            rows=[]
            for r in raw:
                stamp=decode(r["time"],"rate",zones)
                values=tuple(float(r[k]) for k in fields)
                if not all(map(isfinite,values)) or min(values[:4])<=0 or min(values[4:])<0 or not (values[2]<=min(values[0],values[3])<=max(values[0],values[3])<=values[1]):
                    raise ValueError(f"{tf} {method}: invalid OHLC, volume or spread at {stamp.isoformat()}")
                rows.append((stamp,*values))
            if rows[1][0]-rows[0][0]!=width:
                raise ValueError(f"{tf} {method}: missing, duplicate or unordered bars")
            return rows
        pos=normalized(sdk.copy_rates_from_pos(symbol,code,1,2),"from_pos")
        left,right=pos[0][0],pos[1][0]
        if not right+width <= tick_utc < right+2*width:
            raise ValueError(f"{tf} latest completed bar {right.isoformat()} inconsistent with tick {tick_utc.isoformat()}")
        start,end=(query_time(t,"rate",zones,server=server) for t in (left,right))
        for name,raw in (("from",sdk.copy_rates_from(symbol,code,end,2)),
                         ("range",sdk.copy_rates_range(symbol,code,start,end))):
            rows=normalized(raw,name)
            for i,(a,b) in enumerate(zip(pos,rows)):
                for k,x,y in zip(("time",*fields),a,b):
                    if x!=y:
                        raise ValueError(f"{tf} {name} bar {i} {k}: {y} differs from position result {x}")
        result[tf]=dict(first_utc=left.isoformat(),last_open_utc=right.isoformat(),fields=["time",*fields],methods=3)
    return result
