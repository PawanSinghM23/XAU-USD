<!-- coderabbit-ai-generated:v1 -->

# Research dashboard and release audit

This guide covers the candidate based on e93212af81bca4b1536a3ba4631aaf580d9c2407. Older acceptance documents are historical evidence about other revisions. The current delivery report records tests against this candidate.

## Findings at intake

|Severity|Finding and disposition|
|---|---|
|Critical|The committed environment example contained populated broker and messaging credentials. The template now contains empty credentials, BACKTEST mode and both authorization flags disabled. The operator must rotate previously committed values. The Git history was not rewritten.|
|High|Independent BACKTEST processes requested a DEMO/LIVE server during timestamp configuration and could fail at startup. BACKTEST no longer looks up a broker profile; nonempty server-bound profiles still fail closed.|
|High|A standalone research dashboard could query tables before initialization. The BACKTEST lifespan now initializes its isolated schema. The Windows native SDK and XM terminal still require supervised acceptance.|
|Medium|The historical workspace previously required manual dataset installation and lost job state on restart. Authenticated imports publish validated files atomically; interrupted jobs are reported and the isolated worker exits when its parent pipe closes. Single dashboard process only.|
|Medium|The Windows workflow referenced an absent release archive and the inventory omitted source tools. CI now packages the verified manifest, and the inventory covers the source and built frontend.|
|Medium|Dashboard trading settings are mainly read-only and the Positions view lacks the full suite of ticket management controls. The underlying manager has protective-stop and partial-exit logic. These are not equivalent to verified operator workflows.|
|Low|Navigation was rendered outside its sidebar, the sticky footer could cover controls, and a fixed DEMO label could misstate the mode. The sidebar contains accessible links and the header displays the reported mode.|

## Architecture and research workflow

The production SMC analyzers feed a trade plan. Entries go through reconfirmation, admission, risk reservation and the connector. The account/mode journal records broker requests; uncertain results require reconciliation. BACKTEST instead supplies timestamp-limited candles and a simulated account. The file replay worker explicitly blocks SDK imports. SQLite also holds trading plans and accounting records; immutable historical reports and imported files live under data/historical. No broker history is built into the application.

In **Backtesting → Import historical dataset**, choose a new version ID, a reviewed JSON profile and its CSV/MT5 tab export. The request limit is 32 MiB. The source clock must be explicit. Mark generated data synthetic. The quality record shows file hash, source, coverage, completed candles and missing grid slots. Only dashboard imports can be deleted and a running job protects its input. Existing reports survive deletion. Preserve original files for reproduction. For larger private datasets install a local CSV/JSON pair or use the CLI in HISTORICAL.md.

Select the dataset, strategies, BUY/SELL/BOTH, limits and costs before starting. The direction filter applies before the replay plan is created. Development, chronological forward windows, holdout and stress evaluations have independent account state. View yearly returns, plan decisions, ledger and costs, or download JSON, CSV, HTML or PDF. Trade plans from the execution journal are on the separate Trade plans page, scoped to the current environment. Interrupted work must be launched again; partial output is not published. Do not use multiple ASGI workers for this application.

## Windows installation and isolated startup

Use PowerShell, Python 3.11.9 x64 and Node 24 on PATH. Verify the downloaded checksum against the independent delivery message. Start from a new private directory.

~~~powershell
$zip = '.\XAUUSD_COMPLETE_TRADING_BOT_FINAL.zip'
$expected = ((Get-Content '.\XAUUSD_COMPLETE_TRADING_BOT_FINAL.sha256' -Raw) -split '\s+')[0]
if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $expected) { throw 'Checksum mismatch' }
Expand-Archive $zip '.\XAUUSD'
Set-Location '.\XAUUSD'
python tools/verify_release.py
if ($LASTEXITCODE -ne 0) { throw 'Inventory mismatch' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\windows_acceptance.ps1
if ($LASTEXITCODE -ne 0) { throw 'Windows acceptance failed' }
Copy-Item .env.example .env
notepad .env
~~~

Set a private random DASHBOARD_SECRET_KEY in .env. Retain BACKTEST mode and both mutation flags false. Start the research dashboard from the project root:

~~~powershell
.\.venv\Scripts\python.exe -m uvicorn dashboard.backend.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
~~~

Open http://127.0.0.1:8000, sign in with the local operator token. Ctrl+C stops the research server. To generate an explicitly synthetic study profile and input CSV run .\.venv\Scripts\python.exe -m tools.replay_fixture sandbox-study. For native read-only testing follow FINAL-ACCEPTANCE.md on the actual host with Algo Trading disabled. For account binding, startup, shutdown and reconciliation use ACCOUNT-PROFILES.md, OPERATIONS.md and SUPERVISED-LIVE.md. A successful local build does not grant execution permission.

## Backup and recovery

Use tools/backup_journal.ps1 -Source PATH -Directory PRIVATE_FOLDER for a timestamped verified SQLite backup. Windows Task Scheduler can run this script daily under the dedicated operator identity; configure the source, private destination and retention for each account individually. Restore to a new destination using python -m tools.database_backup restore BACKUP NEWFILE. Verify and reconcile before reusing a journal. The SQLite backup does not archive external mutation logs, imported data or reports; back those up separately. Do not delete unresolved broker records to regain eligibility.

## Remaining acceptance work

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:0d0c654aeca4dd182b5fc4f0457914dcfa48298dcd8ab1a0f03640ff543ee875 -->

The clean extraction has no broker identity. The Strategies page applies per-strategy BUY/SELL restrictions at the durable admission claim. Only a verified broker session can edit them. These restrictions do not arm execution or cancel previously admitted orders. The Reports page aggregates journal closures for a calendar day, ISO week or month using the chosen timezone. Strategies and research jobs use separate controls.

Positions provides partial/full close, tightening SL, changing TP and applying the configured break-even or trailing rule. The new commands require the ticket, position identifier, matching volume and stops, tracked state, explicit authorization and a fresh quote. A durable action claim precedes broker I/O. Interrupted or unconfirmed actions can require independent journal reconciliation. Inspect OPERATOR_INTENT and OPERATOR_RESULT records alongside native deals and positions. Do not clear a marker based on elapsed time.

OHLC extrema have unknown order; there is no historical depth or native queue simulation. News and holiday calendars, swap schedules and currency conversions must match the evaluation period. Parameter editing beyond directional permissions, exhaustive browser checks and full Windows and XM operational acceptance remain open. The local audit trail is not tamper-proof.


<!-- /coderabbit-ai-generated:v1 -->