param([int]$Port = 8001)
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
New-Item -ItemType Directory -Force logs | Out-Null

# Dashboard (alag process)
Start-Process -FilePath $py -ArgumentList "-m","streamlit","run","dashboard/streamlit_app.py" `
  -RedirectStandardOutput "logs\dashboard.log" -RedirectStandardError "logs\dashboard.err" -WindowStyle Hidden

# API: crash ho to 10 second baad restart
while ($true) {
  $stamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
  Add-Content logs\api_restarts.log "$stamp API start"
  & $py -m uvicorn app.api.main:create_app --factory --port $Port *>> logs\api.log
  Add-Content logs\api_restarts.log ("{0} API band hui (exit {1}), 10s baad restart" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $LASTEXITCODE)
  Start-Sleep -Seconds 10
}
