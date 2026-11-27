# Background mein (chhupi window) API aur dashboard chalata hai, logs logs\ folder mein.
# Chalane ka tareeqa: powershell -ExecutionPolicy Bypass -File scripts\run_service.ps1
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "Virtual environment nahi mila."; exit 1 }
$logs = Join-Path $root "logs"
New-Item -ItemType Directory -Force $logs | Out-Null

$dashboardListener = Get-NetTCPConnection -State Listen -LocalPort 8501 -ErrorAction SilentlyContinue
if ($dashboardListener) {
    Write-Error "Port 8501 pehle se use ho raha hai. Purana dashboard band karke dobara chalayein."
    exit 1
}

& $py -m scripts.maintenance *> (Join-Path $logs "maintenance.log")

$env:API_URL = "http://127.0.0.1:8001"
$listener = Get-NetTCPConnection -State Listen -LocalPort 8001 -ErrorAction SilentlyContinue
if ($listener) {
    try {
        $health = Invoke-RestMethod -Uri "$env:API_URL/health" -TimeoutSec 3
        if ($health.status -ne "ok") { throw "unexpected health response" }
        Write-Host "Faceless Video AI API pehle se chal rahi hai: $env:API_URL"
    } catch {
        Write-Error "Port 8001 kisi aur service ke paas hai ya API sehatmand nahi. Us service ko band karein, phir dobara chalayein."
        exit 1
    }
} else {
    Start-Process -FilePath $py -WorkingDirectory $root -WindowStyle Hidden `
        -ArgumentList "-m","uvicorn","app.api.main:create_app","--factory","--port","8001","--no-use-colors" `
        -RedirectStandardOutput (Join-Path $logs "api.log") -RedirectStandardError (Join-Path $logs "api.err.log")
    Start-Sleep -Seconds 3
    try {
        $health = Invoke-RestMethod -Uri "$env:API_URL/health" -TimeoutSec 3
        if ($health.status -ne "ok") { throw "unexpected health response" }
    } catch {
        Write-Error "API start nahi hui. $logs\api.err.log dekhein."
        exit 1
    }
}

Start-Process -FilePath $py -WorkingDirectory $root -WindowStyle Hidden `
    -ArgumentList "-m","streamlit","run","dashboard\streamlit_app.py","--server.port","8501","--server.headless","true" `
    -RedirectStandardOutput (Join-Path $logs "dashboard.log") -RedirectStandardError (Join-Path $logs "dashboard.err.log")
Write-Host "Chal gaya. Dashboard: http://localhost:8501  | Logs: $logs | Band karne ke liye: scripts\stop_service.ps1"
