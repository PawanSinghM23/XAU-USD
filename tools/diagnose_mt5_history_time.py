
"""
Read-only MT5 timestamp diagnostic.

Purpose:
1. Verify the connected XM DEMO account and terminal.
2. Confirm AutoTrading is OFF.
3. Request historical ticks using UTC-aware boundaries.
4. Compare historical timestamps interpreted as UTC versus Europe/Nicosia.
5. Inspect the live tick using the configured timestamp timezone.

This script never submits, modifies, or closes an order.
"""

import json
import math
import os
import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta

from dotenv import load_dotenv


# ---------------------------------------------------------------------
# 1. Project setup
# ---------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Load the project's environment variables before importing config.
load_dotenv(ROOT / ".env", override=False)


# ---------------------------------------------------------------------
# 2. Project and MT5 imports
# ---------------------------------------------------------------------

import MetaTrader5 as mt5

from src.config_loader import config
from src.mt5_time import decode_pair


# ---------------------------------------------------------------------
# 3. Helpers
# ---------------------------------------------------------------------

def utc_iso(value):
    """Return an ISO-8601 UTC string."""
    if value is None:
        return None

    return value.astimezone(timezone.utc).isoformat()


def safe_float(value):
    """Convert a value to a finite float suitable for JSON."""
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


def safe_last_error():
    """Return the MT5 SDK's last error without raising another exception."""
    try:
        return repr(mt5.last_error())
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"


# ---------------------------------------------------------------------
# 4. Read-only historical tick analysis
# ---------------------------------------------------------------------

def inspect_historical_ticks(rows, start_utc, end_utc):
    """
    Compare two interpretations of the returned MT5 timestamps:

    UTC:
        Treat the raw Unix epoch as UTC.

    Europe/Nicosia:
        Test whether the raw numeric timestamp represents a
        Europe/Nicosia wall-clock value.

    The function does not decide which interpretation is correct.
    It only reports the observed results.
    """

    if rows is None:
        return {
            "available": False,
            "count": None,
            "error": safe_last_error(),
        }

    count = len(rows)

    utc_values = []
    nicosia_values = []

    samples = []
    ordering_errors = []
    inconsistent_timestamps = []

    utc_decode_errors = []
    nicosia_decode_errors = []

    previous_milliseconds = None

    sample_indices = (
        set(range(min(3, count)))
        | set(range(max(0, count - 3), count))
    )

    for index, row in enumerate(rows):

        seconds = int(row["time"])
        milliseconds = int(row["time_msc"])

        # Check the order of the original raw millisecond values.
        if (
            previous_milliseconds is not None
            and milliseconds < previous_milliseconds
        ):
            ordering_errors.append(index)

        previous_milliseconds = milliseconds

        # Interpret the raw Unix epoch directly as UTC.
        try:
            direct_utc = datetime.fromtimestamp(
                milliseconds / 1000,
                timezone.utc,
            )
        except (ValueError, OverflowError, OSError) as exc:
            direct_utc = None
            utc_decode_errors.append({
                "index": index,
                "error": f"{type(exc).__name__}: {exc}",
            })

        # MT5 seconds and milliseconds should describe the same second.
        consistent = milliseconds // 1000 == seconds

        if not consistent:
            inconsistent_timestamps.append(index)

        decoded_utc = None
        decoded_nicosia = None

        # Only decode pairs that pass the raw consistency check.
        if consistent:

            try:
                decoded_utc = decode_pair(
                    seconds,
                    milliseconds,
                    "history_tick",
                    {"history_tick": "UTC"},
                )

                utc_values.append(decoded_utc)

            except Exception as exc:
                utc_decode_errors.append({
                    "index": index,
                    "error": f"{type(exc).__name__}: {exc}",
                })

            try:
                decoded_nicosia = decode_pair(
                    seconds,
                    milliseconds,
                    "history_tick",
                    {"history_tick": "Europe/Nicosia"},
                )

                nicosia_values.append(decoded_nicosia)

            except Exception as exc:
                nicosia_decode_errors.append({
                    "index": index,
                    "error": f"{type(exc).__name__}: {exc}",
                })

        # Keep samples from the beginning and end of the returned history.
        if index in sample_indices:
            samples.append({
                "index": index,
                "raw_seconds": seconds,
                "raw_milliseconds": milliseconds,
                "seconds_milliseconds_consistent": consistent,

                "direct_epoch_utc": utc_iso(direct_utc),
                "decoded_utc": utc_iso(decoded_utc),
                "decoded_nicosia": utc_iso(decoded_nicosia),

                "bid": safe_float(row["bid"]),
                "ask": safe_float(row["ask"]),
            })

    return {
        "available": True,
        "count": count,
        "decoded_count": len(utc_values),

        "query_start_utc": utc_iso(start_utc),
        "query_end_utc": utc_iso(end_utc),

        "utc_inside_interval": sum(
            start_utc <= value <= end_utc
            for value in utc_values
        ),

        "nicosia_inside_interval": sum(
            start_utc <= value <= end_utc
            for value in nicosia_values
        ),

        "utc_first": (
            utc_iso(utc_values[0]) if utc_values else None
        ),
        "utc_last": (
            utc_iso(utc_values[-1]) if utc_values else None
        ),

        "nicosia_first": (
            utc_iso(nicosia_values[0]) if nicosia_values else None
        ),
        "nicosia_last": (
            utc_iso(nicosia_values[-1]) if nicosia_values else None
        ),

        "ordering_errors": len(ordering_errors),
        "ordering_error_indices": ordering_errors[:10],

        "seconds_ms_errors": len(inconsistent_timestamps),
        "seconds_ms_error_indices": inconsistent_timestamps[:10],

        "utc_decode_errors": utc_decode_errors[:10],
        "nicosia_decode_errors": nicosia_decode_errors[:10],

        "samples": samples,
    }


# ---------------------------------------------------------------------
# 5. Main diagnostic
# ---------------------------------------------------------------------

def main():

    result = {
        "status": "STARTING",
        "diagnostic": "MT5 read-only timestamp investigation",
        "project_root": str(ROOT),
        "checked_at_utc": utc_iso(datetime.now(timezone.utc)),
    }

    initialized = False
    exit_code = 0

    try:

        # -------------------------------------------------------------
        # Read and validate environment settings
        # -------------------------------------------------------------

        required_variables = (
            "DEMO_MT5_LOGIN",
            "DEMO_MT5_SERVER",
            "DEMO_MT5_PATH",
        )

        missing = [
            name
            for name in required_variables
            if not os.environ.get(name, "").strip()
        ]

        if missing:
            raise RuntimeError(
                "Missing environment variables: "
                + ", ".join(missing)
            )

        login_text = os.environ["DEMO_MT5_LOGIN"].strip()
        server = os.environ["DEMO_MT5_SERVER"].strip()
        path = os.environ["DEMO_MT5_PATH"].strip()

        if not login_text.isascii() or not login_text.isdecimal():
            raise RuntimeError("DEMO_MT5_LOGIN must be a numeric login.")

        login = int(login_text)

        if login <= 0:
            raise RuntimeError("DEMO_MT5_LOGIN must be positive.")

        symbol = "GOLD"

        data_config = config.data
        trading_mode = str(config.trading.mode)

        timestamp_zones = dict(
            data_config.timestamp_zones or {}
        )

        profile_server = data_config.timestamp_profile_server

        result["configuration"] = {
            "configured_server": server,
            "configured_trading_mode": trading_mode,
            "timestamp_profile_server": profile_server,
            "timestamp_zones": timestamp_zones,
            "profile_server_matches": (
                profile_server == server
                if profile_server
                else None
            ),
            "symbol": symbol,
        }

        # -------------------------------------------------------------
        # Require DEMO configuration
        # -------------------------------------------------------------

        if trading_mode.upper() != "DEMO":
            raise RuntimeError(
                "Configured trading mode is not DEMO. "
                "Diagnostic stopped."
            )

        # -------------------------------------------------------------
        # Attach to the already logged-in MT5 terminal
        # -------------------------------------------------------------

        if not mt5.initialize(
            path=path,
            timeout=15000,
        ):
            raise RuntimeError(
                "MT5 initialization failed: "
                + safe_last_error()
            )

        initialized = True

        # -------------------------------------------------------------
        # Verify account and terminal identity
        # -------------------------------------------------------------

        account = mt5.account_info()
        terminal = mt5.terminal_info()

        identity = {
            "connected": bool(
                terminal and terminal.connected
            ),

            "autotrading_off": bool(
                terminal and not terminal.trade_allowed
            ),

            "login_matches": bool(
                account and int(account.login) == login
            ),

            "server_matches": bool(
                account and account.server == server
            ),

            "demo_account": bool(
                account
                and account.trade_mode
                == mt5.ACCOUNT_TRADE_MODE_DEMO
            ),

            "hedging_account": bool(
                account
                and account.margin_mode
                == mt5.ACCOUNT_MARGIN_MODE_RETAIL_HEDGING
            ),
        }

        result["identity"] = identity

        if not all(identity.values()):
            raise RuntimeError(
                "Identity verification failed. "
                "Confirm the correct DEMO account is connected "
                "and AutoTrading is OFF."
            )

        # -------------------------------------------------------------
        # Verify symbol availability
        # -------------------------------------------------------------

        info = mt5.symbol_info(symbol)

        if info is None:
            raise RuntimeError(
                f"MT5 could not retrieve symbol information for {symbol}."
            )

        result["symbol_info"] = {
            "name": info.name,
            "visible": bool(info.visible),
            "trade_mode": int(info.trade_mode),
            "digits": int(info.digits),
            "point": safe_float(info.point),
            "trade_tick_size": safe_float(info.trade_tick_size),
            "trade_contract_size": safe_float(info.trade_contract_size),
            "volume_min": safe_float(info.volume_min),
            "volume_max": safe_float(info.volume_max),
            "volume_step": safe_float(info.volume_step),
        }

        # -------------------------------------------------------------
        # Historical tick query
        #
        # Important:
        # The request boundaries are explicitly UTC-aware.
        # -------------------------------------------------------------

        end_utc = datetime.now(timezone.utc)
        start_utc = end_utc - timedelta(minutes=5)

        result["historical_tick_query"] = {
            "symbol": symbol,
            "start_utc": utc_iso(start_utc),
            "end_utc": utc_iso(end_utc),
            "requested_timezone": "UTC",
            "requested_interval_minutes": 5,
        }

        rows = mt5.copy_ticks_range(
            symbol,
            start_utc,
            end_utc,
            mt5.COPY_TICKS_INFO,
        )

        result["historical_ticks"] = inspect_historical_ticks(
            rows,
            start_utc,
            end_utc,
        )

        # -------------------------------------------------------------
        # Inspect the current live tick
        # -------------------------------------------------------------

        tick = mt5.symbol_info_tick(symbol)

        if tick is None:
            result["live_tick"] = {
                "available": False,
                "error": safe_last_error(),
            }

        else:

            live_zone = timestamp_zones.get("tick", "UTC")
            live_now = datetime.now(timezone.utc)

            raw_seconds = int(tick.time)
            raw_milliseconds = int(tick.time_msc)

            live_direct_utc = datetime.fromtimestamp(
                raw_milliseconds / 1000,
                timezone.utc,
            )

            live = {
                "available": True,
                "raw_time": raw_seconds,
                "raw_time_msc": raw_milliseconds,
                "configured_timezone": live_zone,
                "direct_epoch_utc": utc_iso(live_direct_utc),
                "direct_epoch_age_seconds": round(
                    (live_now - live_direct_utc).total_seconds(),
                    3,
                ),
                "bid": safe_float(tick.bid),
                "ask": safe_float(tick.ask),
                "seconds_milliseconds_consistent": (
                    raw_milliseconds // 1000 == raw_seconds
                ),
            }

            try:

                normalized_live = decode_pair(
                    raw_seconds,
                    raw_milliseconds,
                    "tick",
                    {"tick": live_zone},
                )

                live["normalized_utc"] = utc_iso(
                    normalized_live
                )

                live["normalized_age_seconds"] = round(
                    (live_now - normalized_live).total_seconds(),
                    3,
                )

            except Exception as exc:

                live["normalization_error"] = (
                    f"{type(exc).__name__}: {exc}"
                )

            result["live_tick"] = live

        # -------------------------------------------------------------
        # Complete
        # -------------------------------------------------------------

        result["status"] = "DIAGNOSTIC_COMPLETE"

    except Exception as exc:

        result["status"] = "BLOCKED"
        result["error"] = (
            f"{type(exc).__name__}: {exc}"
        )

        exit_code = 1

    finally:

        # Shutdown only if this script successfully initialized MT5.
        if initialized:
            try:
                mt5.shutdown()
                result["mt5_shutdown"] = True
            except Exception as exc:
                result["mt5_shutdown"] = False
                result["shutdown_error"] = (
                    f"{type(exc).__name__}: {exc}"
                )
        else:
            result["mt5_shutdown"] = False

    # -----------------------------------------------------------------
    # Print the final JSON report
    # -----------------------------------------------------------------

    result["finished_at_utc"] = utc_iso(
        datetime.now(timezone.utc)
    )

    print(
        json.dumps(
            result,
            indent=2,
            allow_nan=False,
        )
    )

    return exit_code


# ---------------------------------------------------------------------
# 6. Entry point
# ---------------------------------------------------------------------

if __name__ == "__main__":
    raise SystemExit(main())
