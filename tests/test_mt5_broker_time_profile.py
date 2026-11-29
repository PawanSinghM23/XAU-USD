from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from src.mt5_time import decode, decode_pair, query_time
from src.quote_health import snapshot
from types import SimpleNamespace as NS

PROFILE = {
    source: "Europe/Nicosia"
    for source in ("tick", "history_tick", "rate", "position", "order", "deal")
}

def pseudo_epoch(wall):
    # MT5 server wall fields are represented as a numeric epoch with the
    # wall-clock components interpreted as UTC; decode then applies the zone.
    return wall.replace(tzinfo=timezone.utc).timestamp()

@pytest.mark.parametrize(
    "wall, expected_utc",
    [
        (datetime(2026, 11, 27, 18, 26, 23), datetime(2026, 11, 27, 16, 26, 23, tzinfo=timezone.utc)),
        (datetime(2026, 7, 15, 18, 26, 23), datetime(2026, 7, 15, 15, 26, 23, tzinfo=timezone.utc)),
        (datetime(2026, 3, 27, 12, 0), datetime(2026, 3, 27, 10, 0, tzinfo=timezone.utc)),
        (datetime(2026, 3, 30, 12, 0), datetime(2026, 3, 30, 9, 0, tzinfo=timezone.utc)),
        (datetime(2026, 10, 23, 12, 0), datetime(2026, 10, 23, 9, 0, tzinfo=timezone.utc)),
        (datetime(2026, 10, 26, 12, 0), datetime(2026, 10, 26, 10, 0, tzinfo=timezone.utc)),
    ],
)
def test_xm_wall_clock_profile_decodes_seasonally(wall, expected_utc):
    assert decode(pseudo_epoch(wall), "tick", PROFILE) == expected_utc

def test_seconds_and_milliseconds_pair_preserves_precision():
    wall = datetime(2026, 11, 27, 18, 26, 23, 573000)
    seconds = int(pseudo_epoch(wall))
    millis = int(pseudo_epoch(wall) * 1000)
    result = decode_pair(seconds, millis, "tick", PROFILE)
    assert result == datetime(2026, 11, 27, 16, 26, 23, 573000, tzinfo=timezone.utc)

@pytest.mark.parametrize("source", ["tick", "history_tick", "rate", "position", "order", "deal"])
def test_each_mt5_returned_source_uses_the_explicit_server_profile(source):
    wall = datetime(2026, 11, 27, 18, 26, 23)
    assert decode(pseudo_epoch(wall), source, PROFILE) == datetime(2026, 11, 27, 16, 26, 23, tzinfo=timezone.utc)

def test_unconfigured_source_remains_utc():
    wall = datetime(2026, 11, 27, 18, 26, 23)
    assert decode(pseudo_epoch(wall), "deal", {}) == wall.replace(tzinfo=timezone.utc)

def test_mt5_query_boundaries_remain_utc_even_when_results_have_server_zone():
    instant = datetime(2026, 11, 27, 16, 0, tzinfo=timezone.utc)
    result = query_time(instant, "history_tick", PROFILE)
    assert result == instant
    assert result.tzinfo is timezone.utc

def test_naive_query_boundary_is_rejected():
    with pytest.raises(ValueError, match="Naive"):
        query_time(datetime(2026, 11, 27, 16, 0), "rate", PROFILE)

def test_ambiguous_fall_back_wall_time_fails_closed():
    wall = datetime(2026, 10, 25, 3, 30)
    with pytest.raises(ValueError, match="Ambiguous or nonexistent"):
        decode(pseudo_epoch(wall), "tick", PROFILE)

def test_subsecond_broker_clock_skew_is_bounded_not_a_stale_override():
    now = datetime(2026, 11, 27, 16, 26, 23, 439320, tzinfo=timezone.utc)
    wall = datetime(2026, 11, 27, 18, 26, 23, 573000)
    millis = int(pseudo_epoch(wall) * 1000)
    seconds = int(millis // 1000)
    info = NS(select=True, visible=True, trade_mode=4, point=.01, trade_tick_size=.01,
              trade_tick_value=1., trade_contract_size=100., volume_min=.01,
              volume_max=50., volume_step=.001)
    report = snapshot(
        "GOLD", NS(time=seconds, time_msc=millis, bid=3623.2, ask=3623.69),
        info, NS(connected=True, trade_allowed=False), NS(trade_allowed=True),
        now, PROFILE, 60, profile_server="XMGlobal-MT5 2",
    )
    assert report["ok"]
    assert report["age_seconds"] == 0.0
    assert report["raw_age_seconds"] == pytest.approx(-0.13368, abs=0.001)
    assert report["timestamp_profile_server"] == "XMGlobal-MT5 2"
    assert report["future_clock_skew_tolerance_seconds"] == 1.0

def test_more_than_one_second_future_remains_blocked():
    now = datetime(2026, 11, 27, 16, 26, 23, tzinfo=timezone.utc)
    wall = datetime(2026, 11, 27, 18, 26, 25)
    millis = int(pseudo_epoch(wall) * 1000)
    info = NS(select=True, visible=True, trade_mode=4, point=.01, trade_tick_size=.01,
              trade_tick_value=1., trade_contract_size=100., volume_min=.01,
              volume_max=50., volume_step=.001)
    report = snapshot(
        "GOLD", NS(time=millis // 1000, time_msc=millis, bid=3623.2, ask=3623.69),
        info, NS(connected=True, trade_allowed=False), NS(trade_allowed=True),
        now, PROFILE, 60, profile_server="XMGlobal-MT5 2",
    )
    assert not report["ok"]
    assert "FUTURE_DATED_TICK" in report["reasons"]

def test_environment_profile_is_bound_to_exact_selected_server(monkeypatch):
    from src.config_loader import config
    monkeypatch.setenv("MT5_TIMESTAMP_PROFILE_SERVER", "TEST")
    monkeypatch.setenv("MT5_TICK_TIMEZONE", "Europe/Nicosia")
    monkeypatch.delenv("MT5_RATE_TIMEZONE", raising=False)
    profile = config.data
    assert profile.timestamp_profile_server == "TEST"
    assert profile.timestamp_zones == {"tick": "Europe/Nicosia"}


def test_environment_profile_refuses_wrong_selected_server(monkeypatch):
    from src.config_loader import config
    monkeypatch.setenv("MT5_TIMESTAMP_PROFILE_SERVER", "SOME-OTHER-SERVER")
    monkeypatch.setenv("MT5_TICK_TIMEZONE", "Europe/Nicosia")
    with pytest.raises(ValueError, match="exact match"):
        _ = config.data


def test_blank_profile_variables_keep_default_utc(monkeypatch):
    from src.config_loader import config
    for key in (
        "MT5_TIMESTAMP_PROFILE_SERVER", "MT5_TICK_TIMEZONE",
        "MT5_HISTORY_TICK_TIMEZONE", "MT5_RATE_TIMEZONE",
        "MT5_POSITION_TIMEZONE", "MT5_ORDER_TIMEZONE", "MT5_DEAL_TIMEZONE",
    ):
        monkeypatch.delenv(key, raising=False)
    profile = config.data
    assert profile.timestamp_zones == {}
    assert profile.timestamp_profile_server is None
