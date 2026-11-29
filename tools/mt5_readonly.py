
"""Read-only verification of an already logged-in DEMO terminal. No order mutation API."""

import argparse
import json
import math
import os
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from src.quote_health import snapshot
from src.mt5_time import decode_pair, decode, query_time


class ProbeFailure(RuntimeError):
    """Only operator-safe messages may enter the native CLI failure report."""

    def __init__(self, reason, health=None):
        super().__init__(reason)
        self.health = health


def probe(
    sdk,
    expected_login,
    server,
    symbol,
    max_age,
    now=time.time,
    zones=None,
    profile_server=None,
):
    """Run a read-only MT5 acceptance probe against an already logged-in DEMO terminal."""
    zones = zones or {}

    if not 0 < max_age <= 60:
        raise ValueError("Maximum quote age must be within (0, 60]")

    from datetime import datetime, timedelta, timezone

    def identity():
        account_info = sdk.account_info()
        terminal_info = sdk.terminal_info()

        checks = {
            "account unavailable": account_info is not None,
            "terminal disconnected": terminal_info and terminal_info.connected,
            "AutoTrading must be OFF": terminal_info and not terminal_info.trade_allowed,
            "account identity mismatch": account_info and account_info.login == expected_login,
            "server identity mismatch": account_info and account_info.server == server,
            "account is not DEMO": account_info and account_info.trade_mode == sdk.ACCOUNT_TRADE_MODE_DEMO,
            "account is not hedging": account_info and account_info.margin_mode == sdk.ACCOUNT_MARGIN_MODE_RETAIL_HEDGING,
        }
        failures = [reason for reason, ok in checks.items() if not ok]
        if failures:
            raise ProbeFailure("Require matching connected hedging DEMO terminal with AutoTrading OFF: " + "; ".join(failures))

        return account_info

    # Verify identity before reading symbol or market data.
    account = identity()

    names = sdk.symbols_get()
    if names is None or sum(item.name == symbol for item in names) != 1:
        raise ProbeFailure("Exact symbol missing or ambiguous")

    # Use one captured wall-clock sample for quote health and history boundaries.
    sampled_epoch = float(now())
    if not math.isfinite(sampled_epoch) or sampled_epoch <= 0:
        raise ProbeFailure("System clock returned an invalid timestamp")

    sampled_at_utc = datetime.fromtimestamp(sampled_epoch, timezone.utc)

    started = time.monotonic()
    info = sdk.symbol_info(symbol)
    tick = sdk.symbol_info_tick(symbol)
    terminal = sdk.terminal_info()

    report = snapshot(
        symbol,
        tick,
        info,
        terminal,
        account,
        sampled_at_utc,
        zones,
        max_age,
        profile_server=profile_server,
    )
    report["sample_elapsed_seconds"] = time.monotonic() - started

    if not report["ok"] or info is None or info.name != symbol:
        raise ProbeFailure("Read-only quote health failed", report)

    age = report["age_seconds"]
    comparison = None
    if server == "XMGlobal-MT5 2" and profile_server == server:
        from tools.rate_consistency import compare
        try:
            comparison = compare(sdk,symbol,zones,server,decode_pair(tick.time,tick.time_msc,"tick",zones))
        except ValueError as exc:
            raise ProbeFailure(str(exc),report) from exc

    # -------------------------------------------------------------
    # Historical ticks
    #
    # MT5 tick-range request boundaries have second-level resolution,
    # while returned tick timestamps have millisecond resolution.
    # Request a complete five-minute window ending at the previous
    # completed Unix second. This avoids fractional-second boundary
    # mismatches and excludes the currently incomplete second.
    # -------------------------------------------------------------

    history_end_epoch = int(sampled_epoch) - 1
    history_start_epoch = history_end_epoch - (5 * 60)

    history_start_utc = datetime.fromtimestamp(
        history_start_epoch,
        timezone.utc,
    )
    history_end_utc = datetime.fromtimestamp(
        history_end_epoch,
        timezone.utc,
    )
    history_end_exclusive_utc = datetime.fromtimestamp(
        history_end_epoch + 1,
        timezone.utc,
    )

    request_start = query_time(
        history_start_utc,
        "history_tick",
        zones,
    )
    request_end = query_time(
        history_end_utc,
        "history_tick",
        zones,
    )

    history = sdk.copy_ticks_range(
        symbol,
        request_start,
        request_end,
        sdk.COPY_TICKS_INFO,
    )

    if history is None or len(history) == 0:
        raise ProbeFailure(
            "No recent historical bid/ask ticks",
            report,
        )

    previous = None
    violations = []
    decode_errors = []
    inconsistent_timestamps = []

    for index, row in enumerate(history):
        raw_seconds = int(row["time"])
        raw_milliseconds = int(row["time_msc"])

        # The seconds and milliseconds fields must refer to the same second.
        if raw_milliseconds // 1000 != raw_seconds:
            inconsistent_timestamps.append(
                {
                    "index": index,
                    "raw_seconds": raw_seconds,
                    "raw_milliseconds": raw_milliseconds,
                }
            )
            continue

        try:
            stamp = decode_pair(
                raw_seconds,
                raw_milliseconds,
                "history_tick",
                zones,
            )
        except Exception as exc:
            decode_errors.append(
                {
                    "index": index,
                    "raw_seconds": raw_seconds,
                    "raw_milliseconds": raw_milliseconds,
                    "error_type": type(exc).__name__,
                }
            )
            continue

        outside_interval = not (
            history_start_utc <= stamp < history_end_exclusive_utc
        )
        out_of_order = previous is not None and stamp < previous

        if outside_interval or out_of_order:
            violations.append(
                {
                    "index": index,
                    "raw_seconds": raw_seconds,
                    "raw_milliseconds": raw_milliseconds,
                    "decoded_utc": stamp.isoformat(),
                    "outside_interval": outside_interval,
                    "out_of_order": out_of_order,
                }
            )

        previous = stamp

    if violations or decode_errors or inconsistent_timestamps:
        diagnostics = {
            "tick_count": len(history),
            "configured_history_tick_timezone": zones.get(
                "history_tick", "UTC"
            ),
            "request_start_utc": request_start.isoformat(),
            "request_end_utc": request_end.isoformat(),
            "validated_start_utc": history_start_utc.isoformat(),
            "validated_end_exclusive_utc": (
                history_end_exclusive_utc.isoformat()
            ),
            "boundary_resolution": (
                "whole Unix seconds; previous complete second"
            ),
            "violation_count": len(violations),
            "first_violations": violations[:5],
            "decode_error_count": len(decode_errors),
            "first_decode_errors": decode_errors[:5],
            "inconsistent_timestamp_count": len(inconsistent_timestamps),
            "first_inconsistent_timestamps": inconsistent_timestamps[:5],
        }

        raise ProbeFailure(
            "Historical tick validation diagnostics: "
            + json.dumps(diagnostics, separators=(",", ":")),
            report,
        )

    # -------------------------------------------------------------
    # Closed M5 candle validation
    # -------------------------------------------------------------

    rates = sdk.copy_rates_from_pos(
        symbol,
        sdk.TIMEFRAME_M5,
        1,
        2,
    )

    if (
        rates is None
        or len(rates) != 2
        or rates[0]["time"] >= rates[1]["time"]
    ):
        raise ProbeFailure(
            "Closed M5 candles unavailable or unordered",
            report,
        )

    times = [
        decode(row["time"], "rate", zones)
        for row in rates
    ]

    boundary = int(sampled_epoch // 300) * 300
    expected_candle_times = [boundary - 600, boundary - 300]

    if [int(value.timestamp()) for value in times] != expected_candle_times:
        raise ProbeFailure(
            "Latest two completed contiguous M5 candles required",
            report,
        )

    # -------------------------------------------------------------
    # Read-only pricing calculations
    # -------------------------------------------------------------

    margin = sdk.order_calc_margin(
        sdk.ORDER_TYPE_BUY,
        symbol,
        info.volume_min,
        tick.ask,
    )

    loss = sdk.order_calc_profit(
        sdk.ORDER_TYPE_BUY,
        symbol,
        info.volume_min,
        tick.ask,
        tick.ask - info.trade_tick_size,
    )

    if not (
        margin is not None
        and math.isfinite(margin)
        and margin > 0
        and loss is not None
        and math.isfinite(loss)
        and loss < 0
    ):
        raise ProbeFailure(
            "Terminal pricing calculations unavailable",
            report,
        )

    # order_check is a non-submitting native API. No order_send call is made.
    fill = (
        sdk.ORDER_FILLING_FOK
        if info.filling_mode & 1
        else sdk.ORDER_FILLING_IOC
        if info.filling_mode & 2
        else None
    )

    if fill is None:
        raise ProbeFailure(
            "No supported market filling policy",
            report,
        )

    # Recheck account/terminal identity immediately before order_check.
    identity()

    checked = sdk.order_check(
        {
            "action": sdk.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "type": sdk.ORDER_TYPE_BUY,
            "volume": info.volume_min,
            "price": tick.ask,
            "type_filling": fill,
        }
    )

    if checked is None or checked.retcode != 0:
        raise ProbeFailure(
            "Native order_check did not succeed",
            report,
        )

    # Confirm the terminal is still the expected DEMO session after checking.
    identity()

    return {
        "rate_method_agreement":comparison,
        "readonly_check_retcode": int(checked.retcode),
        "ticks_read": len(history),
        "historical_query_start_utc": history_start_utc.isoformat(),
        "historical_query_end_utc": history_end_utc.isoformat(),
        "historical_validation_end_exclusive_utc": (
            history_end_exclusive_utc.isoformat()
        ),
        "mode": "DEMO",
        "hedging": True,
        "account_verified": True,
        "currency": account.currency,
        "symbol": symbol,
        "sdk_version": sdk.__version__,
        "terminal_build": sdk.terminal_info().build,
        "quote_age_seconds": age,
        "quote_health": report,
        "minimum_lot_margin": margin,
        "one_tick_loss": loss,
        "contract": {
            key: getattr(info, key)
            for key in (
                "digits",
                "point",
                "volume_min",
                "volume_max",
                "volume_step",
                "trade_contract_size",
                "trade_tick_size",
                "trade_tick_value",
                "trade_stops_level",
                "trade_freeze_level",
                "filling_mode",
                "trade_exemode",
            )
        },
    }


def environment(root):
    from dotenv import load_dotenv

    load_dotenv(root / ".env", override=False)
    settings = {
        key: os.environ.get("DEMO_MT5_" + key, "").strip()
        for key in ("LOGIN", "SERVER", "PATH")
    }

    missing = [key for key, value in settings.items() if not value]
    if missing:
        raise ValueError(
            "Missing DEMO_MT5_ settings: " + ", ".join(missing)
        )

    login = settings["LOGIN"]
    server = settings["SERVER"]
    path = settings["PATH"]

    if not login.isascii() or not login.isdecimal() or int(login) <= 0:
        raise ValueError("Invalid DEMO_MT5_LOGIN")

    return int(login), server, path


def attachments(
    sdk,
    login,
    server,
    path,
    symbol,
    max_age,
    zones,
    profile_server=None,
):
    """Prove the read-only attach/probe/shutdown path twice independently."""
    results = []

    for _ in range(2):
        try:
            if not sdk.initialize(path=path, timeout=15000):
                raise ProbeFailure(
                    "Cannot attach to the selected DEMO terminal"
                )

            results.append(
                probe(
                    sdk,
                    int(login),
                    server,
                    symbol,
                    max_age,
                    zones=zones,
                    profile_server=profile_server,
                )
            )
        finally:
            sdk.shutdown()

    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--symbol", required=True)
    ap.add_argument("--max-age", type=float, required=True)
    args = ap.parse_args()

    if (
        sys.platform != "win32"
        or sys.version_info[:3] != (3, 11, 9)
        or struct.calcsize("P") != 8
    ):
        ap.error("Requires native Windows x64 CPython 3.11.9")

    if not math.isfinite(args.max_age) or not 0 < args.max_age <= 60:
        ap.error("Set the approved maximum quote age in seconds")

    import MetaTrader5 as sdk

    try:
        login, server, path = environment(ROOT)
    except ValueError as exc:
        ap.error(str(exc))

    from src.config_loader import config

    if config.trading.mode != "DEMO":
        ap.error("Read-only acceptance requires DEMO configuration")

    if args.symbol != config.trading.symbol:
        ap.error("Symbol differs from configured approved symbol")

    try:
        data_config = config.data
        results = attachments(
            sdk,
            login,
            server,
            path,
            args.symbol,
            min(args.max_age, data_config.max_tick_age_seconds),
            data_config.timestamp_zones,
            data_config.timestamp_profile_server,
        )
    except Exception as exc:
        # SDK exception strings can contain terminal paths or private account data.
        safe = isinstance(exc, ProbeFailure)
        print(
            json.dumps(
                {
                    "status": "BLOCKED",
                    "reason": str(exc)
                    if safe
                    else "SDK data unavailable or invalid",
                    "error_type": type(exc).__name__,
                    "quote_health": exc.health if safe else None,
                },
                allow_nan=False,
            ),
            file=sys.stderr,
        )
        raise SystemExit(1) from None

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
