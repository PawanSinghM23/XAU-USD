"""Read-only comparison of MT5 M5 rate retrieval methods.

Compares copy_rates_from_pos(), copy_rates_from(), and copy_rates_range()
using UTC and configured rate request anchors. It does not place, modify, or close orders.
"""

import json
import math
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env", override=False)

import MetaTrader5 as mt5
from src.config_loader import config
from src.mt5_time import decode, query_time

SYMBOL = "GOLD"
TF_SECONDS = 300



def iso(dt):
    return dt.astimezone(timezone.utc).isoformat() if dt else None


def finite(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


def last_error():
    try:
        return repr(mt5.last_error())
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"


def row_summary(row, index, zones):
    raw = int(row["time"])
    raw_utc = datetime.fromtimestamp(raw, timezone.utc)
    try:
        configured = decode(raw, "rate", zones)
        decode_error = None
    except Exception as exc:
        configured = None
        decode_error = f"{type(exc).__name__}: {exc}"
    try:
        nicosia = decode(raw, "rate", {"rate": "Europe/Nicosia"})
    except Exception:
        nicosia = None

    return {
        "index": index,
        "raw_epoch": raw,
        "direct_epoch_utc": iso(raw_utc),
        "configured_rate_timezone": zones.get("rate", "UTC"),
        "configured_decoded_utc": iso(configured),
        "nicosia_interpretation_utc": iso(nicosia),
        "decode_error": decode_error,
        "ohlc": {
            "open": finite(row["open"]),
            "high": finite(row["high"]),
            "low": finite(row["low"]),
            "close": finite(row["close"]),
        },
        "tick_volume": int(row["tick_volume"]),
        "spread": int(row["spread"]),
    }


def load_rows(value, name, zones):
    if value is None:
        return {"available": False, "error": last_error(), "count": None, "rows": []}
    rows = [row_summary(row, i, zones) for i, row in enumerate(value)]
    raw_times = [r["raw_epoch"] for r in rows]
    return {
        "available": True,
        "count": len(rows),
        "strictly_increasing": all(a < b for a, b in zip(raw_times, raw_times[1:])),
        "raw_epoch_gaps": [b - a for a, b in zip(raw_times, raw_times[1:])],
        "rows": rows,
    }


def fingerprint(summary_row):
    values = summary_row["ohlc"]
    return tuple(values[k] for k in ("open", "high", "low", "close"))


def compare_pos_to_other(pos, other):
    """Compare underlying OHLC only at identical raw opening epochs."""
    if not pos.get("available") or not other.get("available"):
        return {"available": False}
    rows = {r["raw_epoch"]: r for r in other["rows"]}
    return {"same_epoch_matches": [
        {"pos_epoch": p["raw_epoch"], "ohlc_equal": fingerprint(p) == fingerprint(rows[p["raw_epoch"]])}
        for p in pos["rows"] if p["raw_epoch"] in rows]}


def main():
    result = {
        "status": "STARTING",
        "diagnostic": "Read-only MT5 M5 rate-source consistency investigation",
        "project_root": str(ROOT),
        "symbol": SYMBOL,
    }
    initialized = False

    try:
        if str(config.trading.mode).upper() != "DEMO":
            raise RuntimeError("Configured trading mode is not DEMO")

        required = ("DEMO_MT5_LOGIN", "DEMO_MT5_SERVER", "DEMO_MT5_PATH")
        missing = [key for key in required if not os.environ.get(key, "").strip()]
        if missing:
            raise RuntimeError("Missing environment variables: " + ", ".join(missing))

        login_text = os.environ["DEMO_MT5_LOGIN"].strip()
        if not login_text.isascii() or not login_text.isdecimal() or int(login_text) <= 0:
            raise RuntimeError("DEMO_MT5_LOGIN must be a positive numeric login")

        expected_login = int(login_text)
        expected_server = os.environ["DEMO_MT5_SERVER"].strip()
        terminal_path = os.environ["DEMO_MT5_PATH"].strip()
        zones = dict(config.data.timestamp_zones or {})

        result["configuration"] = {
            "trading_mode": str(config.trading.mode),
            "configured_server": expected_server,
            "timestamp_profile_server": config.data.timestamp_profile_server,
            "timestamp_zones": zones,
        }

        if not mt5.initialize(path=terminal_path, timeout=15000):
            raise RuntimeError("MT5 initialization failed: " + last_error())
        initialized = True

        account = mt5.account_info()
        terminal = mt5.terminal_info()
        identity = {
            "terminal_connected": bool(terminal and terminal.connected),
            "autotrading_off": bool(terminal and not terminal.trade_allowed),
            "login_matches": bool(account and int(account.login) == expected_login),
            "server_matches": bool(account and account.server == expected_server),
            "demo_account": bool(account and account.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO),
            "hedging_account": bool(
                account and account.margin_mode == mt5.ACCOUNT_MARGIN_MODE_RETAIL_HEDGING
            ),
        }
        result["identity"] = identity
        if not all(identity.values()):
            raise RuntimeError("Identity failed; require matching DEMO hedging account and AutoTrading OFF")

        info = mt5.symbol_info(SYMBOL)
        if info is None:
            raise RuntimeError(f"symbol_info({SYMBOL}) failed: {last_error()}")

        now_utc = datetime.now(timezone.utc)
        current_open_epoch = int(now_utc.timestamp() // TF_SECONDS) * TF_SECONDS
        current_open_utc = datetime.fromtimestamp(current_open_epoch, timezone.utc)

        utc_anchor = now_utc
        def boundary(when):
            return query_time(when, "rate", zones, server=expected_server)
        shifted_anchor = boundary(now_utc)
        utc_range_start = current_open_utc - timedelta(hours=1)
        utc_range_end = now_utc
        shifted_range_start = boundary(utc_range_start)
        shifted_range_end = boundary(utc_range_end)

        result["time_windows"] = {
            "system_now_utc": iso(now_utc),
            "expected_current_m5_open_utc": iso(current_open_utc),
            "utc_anchor_for_copy_rates_from": iso(utc_anchor),
            "profile_anchor_for_copy_rates_from": iso(shifted_anchor),
            "utc_range_start": iso(utc_range_start),
            "utc_range_end": iso(utc_range_end),
            "profile_range_start": iso(shifted_range_start),
            "profile_range_end": iso(shifted_range_end),
        }

        pos_raw = mt5.copy_rates_from_pos(SYMBOL, mt5.TIMEFRAME_M5, 0, 8)
        from_utc_raw = mt5.copy_rates_from(SYMBOL, mt5.TIMEFRAME_M5, utc_anchor, 8)
        from_shifted_raw = mt5.copy_rates_from(SYMBOL, mt5.TIMEFRAME_M5, shifted_anchor, 8)
        range_utc_raw = mt5.copy_rates_range(
            SYMBOL, mt5.TIMEFRAME_M5, utc_range_start, utc_range_end
        )
        range_shifted_raw = mt5.copy_rates_range(
            SYMBOL, mt5.TIMEFRAME_M5, shifted_range_start, shifted_range_end
        )

        pos = load_rows(pos_raw, "copy_rates_from_pos", zones)
        from_utc = load_rows(from_utc_raw, "copy_rates_from UTC anchor", zones)
        from_shifted = load_rows(from_shifted_raw, "copy_rates_from profile anchor", zones)
        range_utc = load_rows(range_utc_raw, "copy_rates_range UTC window", zones)
        range_shifted = load_rows(range_shifted_raw, "copy_rates_range profile window", zones)

        result["copy_rates_from_pos"] = pos
        result["copy_rates_from_utc_anchor"] = from_utc
        result["copy_rates_from_profile_anchor"] = from_shifted
        result["copy_rates_range_utc_window"] = range_utc
        result["copy_rates_range_profile_window"] = range_shifted

        result["ohlc_comparisons"] = {
            "pos_vs_from_utc_anchor": compare_pos_to_other(pos, from_utc),
            "pos_vs_from_profile_anchor": compare_pos_to_other(pos, from_shifted),
            "pos_vs_range_utc_window": compare_pos_to_other(pos, range_utc),
            "pos_vs_range_profile_window": compare_pos_to_other(pos, range_shifted),
        }

        tick = mt5.symbol_info_tick(SYMBOL)
        if tick is not None:
            result["live_tick"] = {
                "raw_time": int(tick.time),
                "raw_time_msc": int(tick.time_msc),
                "direct_epoch_utc": iso(datetime.fromtimestamp(int(tick.time_msc) / 1000, timezone.utc)),
                "bid": finite(tick.bid),
                "ask": finite(tick.ask),
            }

        result["symbol"] = {
            "visible": bool(info.visible),
            "digits": int(info.digits),
            "point": finite(info.point),
            "trade_tick_size": finite(info.trade_tick_size),
        }
        result["status"] = "DIAGNOSTIC_COMPLETE"

    except Exception as exc:
        result["status"] = "BLOCKED"
        result["error"] = f"{type(exc).__name__}: {exc}"

    finally:
        if initialized:
            try:
                mt5.shutdown()
                result["mt5_shutdown"] = True
            except Exception as exc:
                result["mt5_shutdown"] = False
                result["shutdown_error"] = f"{type(exc).__name__}: {exc}"
        else:
            result["mt5_shutdown"] = False

    result["finished_at_utc"] = iso(datetime.now(timezone.utc))
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result["status"] == "DIAGNOSTIC_COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
