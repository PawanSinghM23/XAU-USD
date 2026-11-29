<!-- coderabbit-ai-generated:v1 -->

# Release acceptance: XAUUSD operator and research platform

**Decision: engineering build; production acceptance is open.** This is a complete source distribution with a compiled frontend. It exercises the existing platform against an inert broker and explicitly synthetic research data. No broker orders or external notifications were submitted. No historical performance estimate is claimed.

## Checks in this sandbox

| Check | Outcome |
|---|---|
| Backend, database and integration suite | 981 passed, 0 failed, 0 skipped in the final full run, 866 warnings. Ubuntu 26.04, Python 3.14.4. Executed with tools/offline_tests.py in a disposable checkout and the inert SDK. |
| Frontend unit tests | 2 passed, 0 failed, 0 skipped. Includes missing-value sorting and attribution of older rejected plans. |
| Production frontend | Node 24.21.0, locked npm installation, Vite production build passed. Main JS exceeds the bundler's 500 kB advisory limit. |
| Schema upgrade | Created the original revision's SQLite schema, inserted a sentinel operator receipt, ran the new migration and checked both password-session tables, the existing receipt and PRAGMA integrity_check. Passed. No customer database tested. |
| Security | Covered loopback guards, missing credentials, role restrictions, named password login, expiry, revocation and password rotation. Browser signed in as a viewer and signed out. This is regression evidence, not an independent security assessment. |
| Native MT5 | Not run: no Windows MT5 terminal or authenticated XM DEMO connection in this Linux sandbox. The source-specific time profile is retained. No new native verification is claimed. |
| Telegram network | Mock delivery acknowledgement, uncertain outcome, duplicate command and viewer rejection tested. No real token or provider delivery used. |
| Source completeness | Repository allowlist plus new application files, tests, documentation and current compiled assets. Archive verified by separate checksum, extraction and manifest comparison before delivery. |

The backend and frontend unit totals are **983 passed, 0 failed, 0 skipped**. Browser scripts, migration drill and archive checks are separate. There is no enumerated test total for unimplemented requirements; the above zero skipped does not include Windows acceptance, real historical data validation, provider delivery, load, or disaster-recovery qualification.

## Page-by-page evidence

| Dashboard section | UI | Backend | Database | Browser test | Status |
|---|---|---|---|---|---|
| Dashboard | Account, market structure, health and entry controls | Account, market, gate, controller | Snapshots, receipts | Refreshed; paused and resumed mock host | Partial: native sync, emergency and safe shutdown under outstanding broker work not qualified |
| Positions | Manage ticket, orders and event detail | Validate, modify, reconcile | Position and order journals | Mock partial close, SL, TP, full close and cancellation | Partial: pending order price/volume/expiry replacement not implemented |
| History | Search, filter, older records, notes and export | Cursor-paged closed trades and annotations | Immutable facts; separate receipts | Filtered, saved note and exported selection | Partial: historical spread/slippage cannot be reconstructed for records without the underlying fills and quotes |
| Performance | Closed-trade filters, charts, R, holding time, streaks | Calculated from records in selected environment | Closed trades and account snapshots | Applied filter; generated report | Partial: account equity cannot be attributed to an arbitrary trade subset; live Sharpe/Sortino not established for all filters |
| Backtesting | Wizard, jobs, comparison, rejection and trade ledgers | Isolated chronological replay with shared SMC strategies | Research SQLite, source files, published results | Uploaded fixture, ran wizard, waited for completion, inspected trade, pinned evaluation and downloaded PDF | Synthetic end-to-end pass; no six-strategy study on independently verified market history, no broker liquidity or partial entry-fill qualification |
| Historical Data | Import, map, preview, validate, download, native fetch | Read-only export and validated file import | Versioned CSV, profile, quality and hashes | Imported labelled synthetic CSV and selected version in wizard | Partial: native fetch not exercised; this run did not browser-test every manual mapping or Parquet codec |
| Strategies | Direction controls, lot ceilings, H1 requirements | Strategy policies and configuration revisions | Permissions and receipts | Changed BUY permission and saved lot ceiling | Partial: no per-strategy native activation/forward study |
| Reports | Generate, preview, archive and export | Snapshot and format generation | Stored snapshots and research files | Compared downloaded JSON with journal: 2 fixture trades, 8.0 net; downloaded replay PDF | Core workflows exercised; exhaustive period/filter/format combinations not browser-tested |
| Trade Plans | Inspect evidence and review waiting plans | Endorse, reject, expire and cancel within workflow | Plans plus operator receipts | Rejected fixture plan; state became INVALIDATED | Mock workflow passed; endorsement-to-live-reconfirmation sequence not natively tested |
| Execution Journal | Inspect, filter, acknowledge and link events | Journal queries and append-only annotations | Execution facts plus receipts | Acknowledged mock cancellation and linked related trade | Mock workflow passed; lost acknowledgement and disaster recovery not validated on native host |
| Settings | Validate, review diff, save and see running value | Server validates revision and allowed limits; loader applies on restart | Account-specific profile revisions | Saved a tighter risk value, restarted mock host, confirmed 0.4% effective | Core workflow passed; coverage limited to implemented fields, not every requested settings section |
| Notifications | Poll health, delivery history, daily-report settings and test action | Poller, receipts and idempotent delivery check | Notification records in operator journal | Disabled configuration displayed; no outbound provider call | Partial: real delivery unverified; history covers sends through the instrumented bot path, not all logger-generated messages |

## Browser workflows A–H

A: server-validated a change from 0.5% to 0.4%, saved, observed pending restart, restarted the disposable host and read 0.4% in the running-value cell. B: uploaded original fixture prices and profile through Historical Data; obtained a reusable dataset. C: launched a real worker from the eight-step wizard and opened its persisted evaluation. One inspected study contained five evaluation windows, including zero-trade windows; they are separate evaluations, not a combined P&L. D: mock broker position, protection and cancellation checks passed. E: changed persisted direction/lot settings for the strategy guard. F: filtered history, saved an annotation and queried filtered performance. G: generated and inspected persisted reports; checked one export against its source records. H: reviewed and rejected a waiting plan and observed its invalidation.

## Problems found during acceptance

Isolated API tests initially failed because ASGITransport did not initialize the audit table. The affected tests now create a private journal, and both focused and full-suite checks pass. Initial research upload failed because the fixture filenames did not match the smoke script contract; the same bytes under the required filenames completed the workflow. An initial password browser check selected a control before the page finished signing out; a rerun waited for the actual form, signed in as a viewer and confirmed logout. A direct link to Notifications initially returned 404; the route and direct-navigation check were repaired. A mock host missing the repository data directory returned a failed disk-health check; the final fixture includes the shipped data directory.

## Remaining production gates

Native read-only MT5 identity, clock and rate-method acceptance on the intended Windows host; independently validated historical GOLD inputs; six-strategy studies on those inputs; broker execution/partial-fill fidelity evidence; complete pending-order change workflow; extended crash recovery and backup/restore drills; representative load and large-dataset tests; complete requirements coverage and independent security review. No order placement is needed for the native read-only checks. Do not enable LIVE on the strength of this report.
