<!-- coderabbit-ai-generated:v1 -->

# Operator and research workspace update

This is an engineering build. Keep LIVE disabled. Start with README.md, REPAIR.md and the Windows host instructions in OPERATIONS.md. Back up the SQLite journal and historical datasets before upgrading. The application creates the new dashboard_users and dashboard_sessions tables alongside existing records. Do not remove or rewrite broker history to roll back a release.

## Operator access and settings

The existing private loopback token and named bearer credentials continue to work. To provision or rotate a password account locally, run `python -m tools.dashboard_user NAME ROLE` in the prepared host environment; roles are operator, analyst and viewer. The tool prompts twice without echoing. Keep DASHBOARD_SECRET_KEY configured. The CLI writes a salted scrypt verifier and revokes sessions belonging to that account. Protect the journal and backups with the same access controls as the private host configuration.

On the sign-in form choose Password account. The API returns a bearer session valid for one hour, stores its digest in the journal, checks the user's current role, and revokes the session on sign-out. The browser uses an Authorization header rather than cookies. Legacy operator tokens still require private host rotation. The dashboard is designed for loopback deployment; it has not been qualified as an internet-facing service.

Open Settings on a verified operator host. Edit a reviewed limit and choose Validate and preview. The backend checks the current revision and proposed values; inspect the before/after values, then Save for next startup. A successful save does not mean activation: restart the host safely and check the running value. Existing entry, emergency and broker restrictions still apply.

## Historical research

On Historical Data choose a CSV, TSV or supported flat Parquet table. Inspect the preview. Standard MT5 labels are automatic. For nonstandard labels expand Map source columns and enter the original column names, including the timestamp or separate date and time fields. Mapping changes interpretation, not CSV bytes. Tick simulations use the observed bid/ask spread; mapping an OHLC spread column does not replace the reviewed OHLC cost assumption. Dates are decoded using the declared source timezone. A decoded Parquet import keeps a source fingerprint and canonical CSV; retain the original Parquet separately.

Choose Use in backtest. Review the dataset version, strategies, account mode, direction, periods, capital, risk, costs and financing. Managed imports bind the launch request to the CSV hash that was displayed. Run Backtest launches the isolated worker. The account drawdown ceiling now also respects the emergency drawdown threshold: when that threshold is lower than the ordinary configured drawdown limit, historical admission can stop earlier than in previous releases. Defaults in the host configuration and all six strategy definitions are unchanged.

In a completed study, choose an evaluation. Open Rejected Plans to search all stored rejections, invalidations and expiries for that evaluation, with exact recorded reasons. Compare independent accounts using comparison pins; adding independent account returns does not model a portfolio. See BACKTESTING_USER_GUIDE.md for OHLC assumptions, rollover, supported source frames and gaps.

## Notifications and API

The Notifications page displays polling state, the last successful poll, daily-report activation, and recent delivery receipts. A test sends fixed content to the configured chat only after confirmation. ACKNOWLEDGED means the provider accepted the request, not that a person read it. UNKNOWN includes loss of acknowledgement. A retry with the same command key reads the existing receipt. Telegram credentials are never entered on this page.

The generated API schema is docs/openapi.json. New endpoints include POST /api/session/login and /logout (under /api/session), POST /api/operator/profile/validate, GET /api/notifications and POST /api/notifications/test. The latter accepts a UUID key. Research job status exposes the operation phase alongside the legacy supervisor state, and new jobs retain a SHA-256 of the launch configuration. The report embeds resolved simulation parameters and provenance.

For deployment architecture see OPERATOR_ARCHITECTURE.md. Native read-only terminal acceptance, provider delivery and operational drills are separate release gates. See the accompanying acceptance report for precisely what was exercised in this build.
