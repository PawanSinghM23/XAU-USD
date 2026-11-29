# MT5 / XM clock correction (operator-controlled profile)

## Evidence from the supplied Windows terminal

The read-only probe on 2026-11-27 reported:

- Configured server: `XMGlobal-MT5 2`
- Host UTC sample: `2026-11-27T16:26:23.439320+00:00`
- Raw `tick.time`: `1795803983`
- Raw `tick.time_msc`: `1795803983573`
- Same raw value decoded as UTC: `2026-11-27T18:26:23.573000+00:00`
- Raw age: `-7200.133680` seconds
- Bid/ask: `3623.20 / 3623.69`
- `time` and `time_msc` agreed to the same second

This is strong evidence that the observed numeric tick field is a broker wall-clock value represented in an epoch-shaped number, not an absolute UTC instant. The prior Windows M5 observations showed the same approximately +02:00 winter display displacement.

## Selected server profile

XM publishes a server display clock that changes between GMT+2 standard time and GMT+3 daylight time. Its current trading-hours material describes the European seasonal transition dates. `Europe/Nicosia` models those transitions with the IANA timezone database.

Because the API documentation and community clarifications have not always described returned timestamp semantics consistently, this project does **not** silently apply the profile to every broker. It is opt-in and bound to the exact account server.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:f5ac17acc97ded9582f2c8ac87d101aa6961f4f67ae9c21dc497c91859eda4b0 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:74aaed715109a474184905bed5b4929b2ff6d3596fed78def524416c99b3bf7d -->

For the operator-tested XMGlobal-MT5 2 connection, live ticks and returned rates use Europe/Nicosia. Historical tick requests and results use UTC. The rate request boundary represents the Nicosia wall clock at the requested UTC instant, encoded with a UTC tag for the SDK. The offset follows IANA rules. Ambiguous and nonexistent wall times fail closed. The operator subsequently confirmed Europe/Nicosia separately for position, order and deal fields on this exact server.

<!-- /coderabbit-ai-generated:v1 -->

Private configuration for this server only:

```dotenv
MT5_TIMESTAMP_PROFILE_SERVER=XMGlobal-MT5 2
MT5_TICK_TIMEZONE=Europe/Nicosia
MT5_HISTORY_TICK_TIMEZONE=UTC
MT5_RATE_TIMEZONE=Europe/Nicosia
```

<!-- /coderabbit-ai-generated:v1 -->

## Re-test procedure

1. Keep MT5 AutoTrading OFF.
2. Preserve the existing `.env`; add only the profile lines above.
3. Start from the extracted candidate directory with the matching `.env`.
4. Run the read-only probe:

```powershell
.\.venv\Scripts\python.exe -m tools.mt5_readonly --symbol GOLD --max-age 60
```

5. Check both attachment reports. The tick must normalize to current UTC, have a nonnegative effective age no greater than 60 seconds, and show the exact profile server and `Europe/Nicosia` source zone.
6. Review historical tick and M5 bar checks. If they disagree with the configured profile or cannot be interpreted unambiguously, keep entries blocked and collect the raw fields for broker confirmation.
7. Do not turn AutoTrading on based solely on a successful quote check. This patch does not clear the previously observed 24 unrelated Windows test failures or constitute full DEMO/LIVE acceptance.

## References

- XMTrading, Trading Hours & Rollover (server time GMT+2/GMT+3 and seasonal schedule): https://fxplus.xmtrading.com/en/trading-hours/
- MetaQuotes `copy_ticks_range` reference (UTC-aware request parameters): https://www.mql5.com/en/docs/python_metatrader5/mt5copyticksrange_py
- MetaQuotes `copy_rates_range` reference (UTC-aware request parameters): https://www.mql5.com/en/docs/python_metatrader5/mt5copyratesrange_py
- MQL5 moderator clarification discussing UTC request parameters and broker-server-time returned data: https://www.mql5.com/en/forum/516531

The native terminal must still validate this exact server profile, especially around spring and autumn clock transitions. This is an engineering correction candidate, not a statement that the bot is approved for unattended trading.
