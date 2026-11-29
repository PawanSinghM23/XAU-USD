$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
  # Child process only: private account identity is read from the operator environment.
  & .\.venv\Scripts\python.exe -c "import os,runpy,sys; os.environ.update(TRADING_MODE='DEMO',LIVE_TRADING_ENABLED='false',DEMO_TRADING_ENABLED='false',MT5_TIMESTAMP_PROFILE_SERVER='XMGlobal-MT5 2',MT5_TICK_TIMEZONE='Europe/Nicosia',MT5_HISTORY_TICK_TIMEZONE='UTC',MT5_RATE_TIMEZONE='Europe/Nicosia'); sys.argv=['mt5_readonly','--symbol','GOLD','--max-age','60']; runpy.run_module('tools.mt5_readonly',run_name='__main__')"
  if ($LASTEXITCODE -ne 0) {throw 'Read-only acceptance failed; see diagnostics above.'}
} finally { Pop-Location }
