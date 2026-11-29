<!-- coderabbit-ai-generated:v1 -->

# Operating the XAU/USD dashboard

## Choose the host

After the installation and host checks in the README, open PowerShell at the extracted project root. For historical research run ` .\tools\start_research.ps1 ` and open http://127.0.0.1:8000. Sign in with the dashboard token set on the host. Research never attaches a trading agent. Its workspace receipts and reports are stored in `data/historical/operator.db`; replay inputs, jobs and published studies retain their existing separate storage.

For a supervised DEMO session, configure the intended DEMO account and independently enable DEMO on the host. Run `.\tools\start_operator.ps1`; it opens a loopback control server. Sign in and choose **Start DEMO agent**. Startup is queued until the agent registers. The existing startup checks, terminal identity validation and single-instance lock still apply. The older `start_demo.ps1` starts the agent with its supervisor immediately. Neither launcher grants LIVE authority. Never run both for the same session. Use the separate console procedure for supervised LIVE; this release was not accepted on a native terminal.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:92de6af9bcf9fbaf173f969c7c5ec07103cf104196d22f8494dd837a5ee20064 -->

Changing engine settings requires restarting the **operator host**, not just stopping and starting the attached agent within the same host. Supported controls include shared SMC minima, per-strategy H1 confirmation, quote/candle age, session entry switches, slippage and spread limits, and daily Telegram reports. Disabling the daily report does not disable risk or emergency alerts. The [feature matrix](OPERATOR_FEATURE_MATRIX.csv) lists the API, storage and evidence for each page.

## Accounts and access

<!-- /coderabbit-ai-generated:v1 -->

The primary dashboard token is the local operator. Optionally point `DASHBOARD_USERS_FILE` to a private file outside the application tree. Its JSON is an array of objects with `name`, `role` and `sha256` (lowercase SHA-256 of an independently generated high-entropy token). Provision each person separately. A viewer can query data; an analyst can annotate, acknowledge, save views and generate snapshots; an operator can request trading commands. A valid primary dashboard secret must also be configured. The API enforces roles independently of the browser. Keep the token and accounts file outside release archives. Journal records identify local credential holders; the journal is not tamper-proof.

## Operating the pages

| Page | Workflow |
|---|---|
| Dashboard | Refresh account and market observations. Pause stops new entries. Resume rechecks the gate. Shutdown requests graceful termination; an approved request is not proof the host exited. Emergency stop is a separate flattening procedure with a reconciliation result. Expand **Agent command history** to inspect receipts. |
| Positions | Inspect the last snapshot and its ticket events. Expand **Manage**, enter lots for a partial closure, or a price for SL/TP; confirm the ticket. Full close also uses the observed position version. **Pending orders** can cancel a verified owned ticket. An uncertain outcome needs reconciliation. |
| History | Search by ticket, direction or strategy and filter by UTC dates or outcome. Open the ticket timeline or a trade review. Add notes/tags or mark it reviewed. **Save records for export** freezes the filtered selection; open Reports for the download. No edit changes a broker fill. |
| Performance | Apply dates, strategy, direction and session to the local trade journal. Choose an analytics series and save the applied view by name. Inspect contributing trades or create a saved report with its own explicit dates. Account equity is unavailable for strategy/direction/session subsets. |
| Historical Data and Backtesting | Upload reviewed prices, inspect quality, launch or cancel background work and reopen completed studies. Use the illustrated [backtesting guide](BACKTESTING_USER_GUIDE.md). Flat Parquet files decode locally to CSV before the same import validation. The original Parquet digest is recorded in the reviewed profile. For timezone-adjusted timestamps declare UTC. |
| Strategies | Set BUY and SELL permissions separately; disabling both blocks new entries. Re-enabling requires a fresh market-data health check. Load strategy history to see plan outcomes and net results. A per-strategy lot ceiling is checked again at final entry admission. |
| Trade plans | Expand the plan and review evidence. Endorsing evidence is an annotation. Reject/cancel invalidates a waiting plan; confirm expiry only after its deadline. None of these actions submits an order. |
| Execution journal | Search requests by status, time, symbol or ticket. Inspect ticket events, add investigation notes, link existing plan/trade row IDs and acknowledge an alert. Acknowledgement does not resolve execution uncertainty. |
| Reports | Generate a snapshot of closed trades for a UTC date range, strategy and direction. Preview, download JSON/CSV/HTML/PDF, or archive it. Saved trade and request selections are also available here. Archiving removes a report from the list and retains its audit record. |
| Settings | Change the History row limit immediately. Set additional lot ceilings for future admissions. In **Engine settings**, enter allowed values, validate and preview, then save for the next startup. Running, reviewed and requested values are shown separately. Discard abandons unsaved changes; restoring defaults needs a save and restart. |

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:75b8e1e4692c66e9f641f17418b6f1a46bde0def5155adcb0afa0f5783ae7e6a -->

## Actual browser screens

These captures show the isolated synthetic account and price fixture. They are not broker performance evidence.

![Ticket controls](images/operator/synthetic-position.png)

![Settings](images/operator/synthetic-engine-settings.png)

![Journal](images/operator/synthetic-journal.png)

![Parquet preview](images/operator/parquet-preview.png)

## Limits and recovery

<!-- /coderabbit-ai-generated:v1 -->

A lost response is not evidence of failure. Inspect the command history and the terminal before acting again. Local commands compare their UUID and request fingerprint; pending cancellation and position management also preserve unresolved intents. Partial and full closure need fresh observed state. Report snapshots are immutable. Native broker fills, Forex holiday calendars and liquidity cannot be established by the included test adapter.

The engine profile is recorded transactionally for the selected account/server/symbol/magic and loaded before construction of the next trading engine. Per-trade overrides synchronize the trading and mode defaults. The independent maximum remains in force. Global strategy filters in this editor apply across strategies; per-strategy lot limits are separate. Credentials, network binding, timestamp profiles and LIVE authorizations are host-only. Pending volume, price and expiration replacement are not offered: they require a new broker and risk workflow. Trading permissions never follow a backtest selection.
