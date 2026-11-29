$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
  & .\.venv\Scripts\python.exe -c "import os,uvicorn;os.environ.update(XAU_OPERATOR_HOST='1',TRADING_MODE='DEMO',LIVE_TRADING_ENABLED='false');from src.config_loader import config;assert config.demo_trading_enabled, 'Authorize DEMO in the host configuration first';uvicorn.run('dashboard.backend.main:app',host='127.0.0.1',port=config.dashboard.port)"
  if ($LASTEXITCODE) { throw 'Operator host exited with an error' }
} finally { Pop-Location }
