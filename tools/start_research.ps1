$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
  & .\.venv\Scripts\python.exe -c "import os,uvicorn;os.environ.update(RESEARCH_DASHBOARD='1',TRADING_MODE='BACKTEST',LIVE_TRADING_ENABLED='false',DEMO_TRADING_ENABLED='false');[os.environ.__setitem__('MT5_'+s+'_TIMEZONE','') for s in ('RATE','TICK','HISTORY_TICK','POSITION','ORDER','DEAL')];uvicorn.run('dashboard.backend.main:app',host='127.0.0.1',port=8000)"
  if ($LASTEXITCODE) { throw 'Research dashboard exited with an error' }
} finally { Pop-Location }
