<!-- coderabbit-ai-generated:v1 -->

# GOLD backtesting dashboard
## Open research mode
On a prepared Windows installation, open PowerShell in the extracted application folder and run `.\tools\start_research.ps1`. Open http://127.0.0.1:8000 and enter your private dashboard operator token. The research launcher starts the dashboard on loopback with both execution permissions disabled. Close the window or press Ctrl+C to stop it. For first-time Python 3.11.9 installation and private configuration see REPAIR.md. Keep the private token out of screenshots and shared files.

## Get your prices
Open **Historical Data** in the sidebar. All prices are operator supplied. A synthetic dataset must be identified as synthetic at import.

![Historical dataset library](images/historical-data.png)

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:fcf349105a525b21293541a1011aeae39448e2d305cadb8ee9da0cf741708a3d -->

- **Import CSV or Parquet:** Choose a CSV or MT5 tab-separated export. Review the preview (first rows), assign a new version ID, declare the source, timestamp zone, origin, frame and price basis. Use a full IANA zone, such as UTC or Europe/Nicosia. Input bars represent opening times. Provide the actual contract terms or clearly reviewed simulation assumptions: tick value/size, point, pip size, volume bounds and increment, margin per lot, stops, freeze level and costs. Enter the evaluation boundaries as UTC ISO timestamps. Leave enough earlier history for completed H4 structure. Balance, risk and minimum reward/risk supply wizard defaults. **Validate and save** checks and installs a new dataset. CSV and tab-separated inputs are supported; convert Parquet to reviewed CSV before upload. For a flat Parquet price table, select the file in the same control, review the decoded preview, and declare the source timezone. UTC-adjusted timestamps require UTC. Original and converted dataset fingerprints identify different files.

<!-- /coderabbit-ai-generated:v1 -->
- **Import historical dataset:** If you already have a reviewed JSON profile and price export, enter a new ID and select the two files. This preserves advanced settings such as broker rollover weights. Select Import dataset. An existing ID cannot be overwritten.
- **Fetch GOLD from MT5:** On Windows, log in to the matching XMGlobal-MT5 2 DEMO hedging terminal, switch AutoTrading off and set the private DEMO login, server and terminal path. Select a frame and UTC start/end, then **Fetch prices**. Inspect the returned file and save it with the import form. Tick requests are limited to one day, rate requests to 180 days and downloads to 250,000 rows. Rate wall clocks use Europe/Nicosia; historical ticks use UTC. A closed market or unavailable history may yield no rows; the system does not fill gaps.
- **Library:** Preview shows source rows, stored profile and file size; validate rechecks the data; download exports the original input. Rename changes the dataset ID; deletion retains previous studies. Active datasets cannot be renamed or deleted. The quality report includes coverage, hash, completed bars, cutoff exclusions and missing grid slots. Grid gaps may include weekends and scheduled closures. Raw records are not forward filled. M1, M5 and bid/ask ticks can support strategy replay; standalone slower frames cannot reconstruct M5 entries.

## Configure and run
Click **Use in backtest** on a dataset, or **Backtesting → New Backtest**. Use Continue and Back to move between steps:

1. **Dataset:** Review the coverage, contract, timezone, size, hash and warnings, then acknowledge the quality check.
2. **Strategies and accounts:** Select any of the six strategies or select all. Independent accounts reset balance and risk for each strategy. Shared portfolio applies the selected strategies to one account. The default produces both. Expand deployment parameters to see the actual settings. See STRATEGIES.md for the decision rules.
3. **Trading direction:** BUY, SELL or BOTH filters eligible signals.
4. **Evaluation period:** Enter development start, forward start, final holdout start and exclusive end, in order. Dates must be timezone-aware and inside coverage. Holdout is evaluated with fixed parameters.
5. **Capital:** Enter initial balance in the reviewed contract's account currency. Starting equity equals balance. The optional leverage model requires leverage and a quote-to-account exchange rate and retains the reviewed margin floor. Change currency only with matching contract and cost values on a separately reviewed dataset.
6. **Risk:** Set risk per trade, minimum reward/risk, positions, waiting plans, trades per day, daily loss and drawdown limits, aggregate exposure, strategy cap, spread cap, minimum free margin and maximum holding hours. Portfolio and strategy rules can further restrict admission. Enable half-risk sensitivity to add a development comparison.
7. **Execution costs:** Review spread, slippage, commission, delay and stress multiplier. To charge financing, review long/short contract rates and all seven weekday rollover weights. Tick execution preserves observed bid and ask. OHLC uses assumed executable sides; both stop and target in a bar resolve to the stop first.
8. **Review and run:** Check effective settings and warnings. Choose **Run Backtest**. Jobs run in a separate process without native MT5 execution.

![Review before running](images/review.png)

## Monitor, inspect and repeat
- **Jobs** identifies the running dataset, status and progress. During evaluation, the progress record includes UTC simulation time, records, plans and closed trades for the current window. Cancel replay stops the worker. An interrupted evaluation must be started again.
- **Stored studies** reopens the reports after refresh or restart. Choose an evaluation to switch between development, train, forward, holdout, stress and optional half-risk runs. No transactions means the strategy did not execute under those inputs; no win rate can be inferred.
- **Performance chart:** choose balance and marked equity to compare cash with the value of open positions. Marked values are sampled. Closed-equity drawdown is measured at trade closures. Use monthly, directional and session series for attribution. Overlap buckets count each trade once.
- **Trade ledger:** filter by direction, outcome, dates or strategy, search by ticket or reason, and click a column heading to sort. Open a ticket for its evidence, reconfirmation, fills and partial exits. A stop in a bar that also reached the target is flagged as ambiguous. Export filtered trades downloads the matching table.
- **Plan decisions:** expand a decision to see its linked history, including invalidation, expiry or rejection. These events do not count as fills. The screen lists recent decisions; the report JSON contains them all.
- **Compare:** pin an evaluation, open another study/evaluation, then pin it. Check dataset hash, period, starting capital and execution assumptions before comparing outcomes. Different assumptions can change which trades qualified.
- **Reports:** download report.json, ledger.csv, summary.csv, summary.html or summary.pdf. The JSON carries full inputs, source hashes and event details. **Reuse configuration** returns a previous job's settings to the wizard for review. Repeated submissions receive distinct job IDs; the report fingerprint identifies identical results.
- **Failure handling:** check ordered dates, higher-timeframe warmup, symbol, contract, session eligibility and cost/risk limits. Do not relax production safeguards simply to generate trades. A completed zero-trade run is different from a failed job. Broker liquidity, partial entry fills, outages and unseen intrabar paths are not recreated by OHLC simulation.
