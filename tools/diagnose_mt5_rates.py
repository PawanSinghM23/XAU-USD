"""Read-only MT5 M5 rate timestamp diagnostic for the configured DEMO account.

This script does not place, modify, or close orders. It compares recent M5 bars
returned by copy_rates_from_pos and copy_rates_range, preserving raw epoch values
and showing both direct UTC and the project's configured rate-time decoding.
"""

import json
import math
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env", override=False)

import MetaTrader5 as mt5
from src.config_loader import config
from src.mt5_time import decode

SYMBOL = "GOLD"
TIMEFRAME_SECONDS = 300  # M5


def iso(value):
    return value.astimezone(timezone.utc).isoformat() if value else None


def finite(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError, OverflowError):
        return None


def last_error():
    try:
        return repr(mt5.last_error())
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"


def rate_row(row, array_index, now_utc, zones, current_open_epoch):
    raw_time = int(row["time"])
    direct_utc = datetime.fromtimestamp(raw_time, timezone.utc)

    decoded_utc = None
    decode_error = None
    try:
        decoded_utc = decode(raw_time, "rate", zones)
    except Exception as exc:
        decode_error = f"{type(exc).__name__}: {exc}"

    return {
        "array_index": array_index,
        "raw_time_epoch_seconds": raw_time,
        "direct_epoch_utc": iso(direct_utc),
        "configured_rate_timezone": zones.get("rate", "UTC"),
        "configured_decoded_utc": iso(decoded_utc),
        "decode_error": decode_error,
        "age_seconds_direct_utc": round((now_utc - direct_utc).total_seconds(), 3),
        "seconds_from_expected_current_m5_open": raw_time - current_open_epoch,
        "is_m5_aligned_epoch": raw_time % TIMEFRAME_SECONDS == 0,
        "open": finite(row["open"]),
        "high": finite(row["high"]),
        "low": finite(row["low"]),
        "close": finite(row["close"]),
        "tick_volume": int(row["tick_volume"]),
        "spread": int(row["spread"]),
        "real_volume": int(row["real_volume"]),
    }


def main():
    result = {
        "status": "STARTING",
        "diagnostic": "Read-only MT5 M5 rates investigation",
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
            raise RuntimeError("Identity failed; confirm matching DEMO hedging account and AutoTrading OFF")

        info = mt5.symbol_info(SYMBOL)
        if info is None:
            raise RuntimeError(f"symbol_info({SYMBOL}) failed: {last_error()}")

        now_epoch = datetime.now(timezone.utc).timestamp()
        now_utc = datetime.fromtimestamp(now_epoch, timezone.utc)
        current_open_epoch = int(now_epoch // TIMEFRAME_SECONDS) * TIMEFRAME_SECONDS
        expected_last_closed = current_open_epoch - TIMEFRAME_SECONDS
        expected_previous_closed = current_open_epoch - 2 * TIMEFRAME_SECONDS

        result["clock_and_expectations"] = {
            "checked_at_utc": iso(now_utc),
            "system_epoch": now_epoch,
            "timeframe": "M5",
            "timeframe_seconds": TIMEFRAME_SECONDS,
            "expected_current_m5_open_utc": iso(
                datetime.fromtimestamp(current_open_epoch, timezone.utc)
            ),
            "expected_last_closed_m5_open_utc": iso(
                datetime.fromtimestamp(expected_last_closed, timezone.utc)
            ),
            "expected_previous_closed_m5_open_utc": iso(
                datetime.fromtimestamp(expected_previous_closed, timezone.utc)
            ),
        }

        # Position 0 is the current/forming bar. Request extra rows so missing,
        # delayed, or non-contiguous bars are visible rather than inferred.
        by_position = mt5.copy_rates_from_pos(SYMBOL, mt5.TIMEFRAME_M5, 0, 8)
        if by_position is None:
            result["copy_rates_from_pos"] = {
                "available": False,
                "error": last_error(),
            }
        else:
            pos_rows = [
                rate_row(row, index, now_utc, zones, current_open_epoch)
                for index, row in enumerate(by_position)
            ]
            raw_times = [int(row["time"]) for row in by_position]
            result["copy_rates_from_pos"] = {
                "available": True,
                "count": len(by_position),
                "raw_times_strictly_increasing": all(
                    raw_times[i] < raw_times[i + 1]
                    for i in range(len(raw_times) - 1)
                ),
                "raw_times_in_returned_order": raw_times,
                "gaps_seconds_between_returned_rows": [
                    raw_times[i + 1] - raw_times[i]
                    for i in range(len(raw_times) - 1)
                ],
                "rows": pos_rows,
            }

        # Request a wider UTC date range too, allowing us to compare the two
        # MT5 retrieval methods and see whether the chart history has gaps.
        range_start_epoch = current_open_epoch - (60 * 60)
        range_start = datetime.fromtimestamp(range_start_epoch, timezone.utc)
        range_end = now_utc
        by_range = mt5.copy_rates_range(
            SYMBOL,
            mt5.TIMEFRAME_M5,
            range_start,
            range_end,
        )
        if by_range is None:
            result["copy_rates_range"] = {
                "available": False,
                "request_start_utc": iso(range_start),
                "request_end_utc": iso(range_end),
                "error": last_error(),
            }
        else:
            range_rows = [
                rate_row(row, index, now_utc, zones, current_open_epoch)
                for index, row in enumerate(by_range)
            ]
            range_times = [int(row["time"]) for row in by_range]
            result["copy_rates_range"] = {
                "available": True,
                "request_start_utc": iso(range_start),
                "request_end_utc": iso(range_end),
                "count": len(by_range),
                "raw_times_strictly_increasing": all(
                    range_times[i] < range_times[i + 1]
                    for i in range(len(range_times) - 1)
                ),
                "raw_times_in_returned_order": range_times,
                "gaps_seconds_between_returned_rows": [
                    range_times[i + 1] - range_times[i]
                    for i in range(len(range_times) - 1)
                ],
                "rows": range_rows,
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
