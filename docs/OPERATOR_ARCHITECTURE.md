<!-- coderabbit-ai-generated:v1 -->

# Operator control architecture and release notes

This release extends the existing FastAPI/React platform, journal, controller, trade manager and research workers. It does not introduce another engine.

* Authentication: loopback plus bearer credentials for HTTP; bearer authentication inside the initial WebSocket frame. Credentials never belong in a URL. Named roles are enforced by the API dependency. Backtest workers have no broker submission path.
* Commands: `dashboard/backend/operator.py` validates typed commands, verifies target/environment, and appends a receipt to `operator_records`. SQLite serializes local decisions and their resulting mutations in the same transaction. Legacy broker guards and lifecycle journals still govern actual broker operations. Before crossing an external boundary, a cancellation or controller intent is committed separately. Unknown outcomes are retained.
* Process ownership: `operator_host.py` owns only a DEMO agent it launched. Registration confirms startup; queue admission does not. The existing operating-system process lock prevents duplicate agents. A shutdown request is distinct from observing process exit. The ASGI lifespan waits for its managed agent on host shutdown.
* Immutable facts: reviews and related record IDs live outside broker tables. Only a waiting plan can be withdrawn before engine claim. Report snapshots contain whitelisted values from the selected environment; archival is another receipt. The lightweight PDF renderer uses text pages and does not execute embedded content.
* Configuration: immediate lot ceilings are read inside the same serialized transaction as the order claim. `src/operator_profile.py` validates account-specific startup overrides against the host baseline each time they are applied. Invalid values abort profile loading. Research configuration, broker identity, secrets, and independent LIVE authorization are separate.
* Storage migration: the existing additive journal migration creates the new operator table and its environment/target/time index on startup. No broker fact tables are rewritten. Back up the journal before installing or rolling back. An older release will not enforce operator ceilings; do not downgrade an active trading host.
* Research: existing SMC strategies and replay protections are reused. Flat Parquet is decoded in a dedicated browser worker with file, row, schema, expansion and time limits, then submitted to the existing CSV validator. The saved dataset hash identifies the canonical CSV.
<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:50e920bdd1a906f17993d973e5be0888d916a566427613369945776f582104cd -->

* Legacy mutations and stored-report downloads have transport receipts in the execution journal. An HTTP acknowledgement is labeled ACKNOWLEDGED; it cannot certify a fill. Emergency stop, pause and grant revocation remain available if the separate request journal is unavailable. Business results must be checked in the corresponding controller or broker journal.
* The application uses mode-specific journals, filesystem state for reviewed prices and report artifacts, and SQLite snapshots for research jobs. See the operator guide for commands and operational limitations.

<!-- /coderabbit-ai-generated:v1 -->
