"""Decode raw MT5 fields exactly once; existing database dates never enter here."""
from datetime import datetime, timezone
from numbers import Real
from zoneinfo import ZoneInfo
import math

SOURCES = {"tick", "history_tick", "rate", "position", "order", "deal"}


def decode(raw, source, zones=None, *, milliseconds=False):
    if source not in SOURCES or isinstance(raw, bool) or not isinstance(raw, Real):
        raise ValueError("Expected a raw numeric MT5 time and known source")
    if not math.isfinite(raw) or raw <= 0:
        raise ValueError("Invalid MT5 time")
    value = datetime.fromtimestamp(float(raw) / (1000 if milliseconds else 1), timezone.utc)
    zone = (zones or {}).get(source, "UTC")
    if zone == "UTC":
        return value
    wall = value.replace(tzinfo=None)
    tz = ZoneInfo(zone)
    candidates = {instant for fold in (0, 1)
                  if (instant := wall.replace(tzinfo=tz, fold=fold).astimezone(timezone.utc))
                  .astimezone(tz).replace(tzinfo=None) == wall}
    if len(candidates) != 1:
        raise ValueError("Ambiguous or nonexistent broker wall time")
    return candidates.pop()


XM_SERVER = "XMGlobal-MT5 2"
XM_ZONE = "Europe/Nicosia"


def query_time(instant, source=None, zones=None, *, server=None):
    """Encode the verified XM rate request; other APIs retain UTC boundaries."""
    if not isinstance(instant, datetime) or instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("Naive history request boundary")
    utc = instant.astimezone(timezone.utc)
    if (source == "rate" and server == XM_SERVER
            and (zones or {}).get("rate") == XM_ZONE):
        encoded = utc.astimezone(ZoneInfo(XM_ZONE)).replace(tzinfo=timezone.utc)
        if decode(encoded.timestamp(), source, zones) != utc:
            raise ValueError("Rate boundary cannot round-trip through broker time")
        return encoded
    return utc


def decode_pair(seconds, milliseconds, source, zones=None):
    """Milliseconds refine one seconds field. Never reconcile conflicting broker clocks."""
    base = decode(seconds, source, zones)
    if milliseconds is None:
        return base
    precise = decode(milliseconds, source, zones, milliseconds=True)
    if int(milliseconds / 1000) != int(seconds):
        raise ValueError("Inconsistent MT5 seconds and milliseconds")
    return precise


def record_time(record, field, source, zones=None):
    """Only for SDK rows; never apply a broker profile to persisted UTC dates."""
    return decode_pair(getattr(record, field), getattr(record, field + "_msc", None), source, zones)
