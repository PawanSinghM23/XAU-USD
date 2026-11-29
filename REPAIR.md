<!-- coderabbit-ai-generated:v1 -->

# Historical replay repair
## Operator procedure
Use Windows x64 and CPython 3.11.9. From the extracted root, run the following in PowerShell:
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -c "import sys; assert sys.version_info[:3]==(3,11,9)"
.\.venv\Scripts\python.exe -m pip install -r requirements-windows.lock
.\.venv\Scripts\python.exe tools/verify_release.py
Copy-Item .env.example .env -ErrorAction Stop
```
Keep DEMO and LIVE execution disabled. Fill the private DEMO identity and path for the logged-in GOLD terminal. With AutoTrading off during an active trading session run:
```powershell
.\tools\xm_readonly.ps1 *> xm-readonly-local.txt
```
Check both attachments. The probe checks the account, terminal, M5/M15/H1/H4 rates against position-based completed bars, historical ticks, price geometry, and non-submitting margin/profit/order checks. A gap in the latest two bars or a stale quote blocks acceptance. Do not publish private terminal logs.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:a347bdbe636c54ebf4a7c8f0c2c1a8f18c3077e07149d1063be8400231a9a81d -->

## Pip convention

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:755c861e1cb5fea4abb47bb8147e801b3bdf8aa8ef3b85767c84998caa64053f -->

MT5 publishes point and tick size. Pips are a broker convention. Set `data.reviewed_pip_sizes` in settings.yaml to a mapping from the exact server name to the exact symbol name to its reviewed numeric pip size. Without it the dashboard still shows the spread in price units and leaves pip units unavailable. Existing strategy configuration retains its legacy point/digits convention unless a reviewed value is supplied. An import profile can specify `symbol_spec.pip_size` explicitly.

<!-- /coderabbit-ai-generated:v1 -->

## Historical assumptions

<!-- /coderabbit-ai-generated:v1 -->
<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:74aaed715109a474184905bed5b4929b2ff6d3596fed78def524416c99b3bf7d -->

For the operator-tested XMGlobal-MT5 2 connection, live ticks and returned rates use Europe/Nicosia. Historical tick requests and results use UTC. The rate request boundary represents the Nicosia wall clock at the requested UTC instant, encoded with a UTC tag for the SDK. The offset follows IANA rules. Ambiguous and nonexistent wall times fail closed. The operator subsequently confirmed Europe/Nicosia separately for position, order and deal fields on this exact server.

<!-- /coderabbit-ai-generated:v1 -->

Historical research reuses the production signal analyzers with a time-bounded provider. A plan may expire, invalidate or fail reconfirmation before admission. OHLC data cannot reveal the order of intrabar touches. At a holding deadline, an existing protective stop at the executable opening quote takes precedence, then the target (at its limit), then TIME_LIMIT. The first tick or next available OHLC opening at or after the deadline is used; a market closure can extend elapsed time. For an ordinary OHLC bar that touches both stop and target, the stop wins. End-of-data liquidation remains separately identified. Weekend forced closure remains disabled.

Base OHLC spread converts bid data to midpoint once. Adverse execution widens the spread around that midpoint and scales adverse slippage and commission. Observed tick quotes are never widened; only the latter two assumptions change. Spread and slippage are execution-price attribution and must not be subtracted from net P/L again. Commission and financing are booked on realized volume. Stress can change eligibility, exits and position sizes, so portfolio results need not be monotonic across different trade paths.

Session buckets use the configured trading session schedule; overlapping names form one exclusive portfolio bucket. For validation, use the development and rolling forward results separately from the final holdout. A run with zero trades provides no estimate of trading edge.

Use Backtesting to import a reviewed source profile and prices, select periods/strategies/costs, start a worker and export report.json, ledger.csv, summary.csv, summary.html and summary.pdf. The JSON is the authoritative reproducibility record. Native execution quality, partial entry liquidity and profitability are not established by offline replay.
