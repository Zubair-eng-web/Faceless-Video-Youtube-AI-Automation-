# Chalane ka tareeqa: powershell -ExecutionPolicy Bypass -File scripts\run_all.ps1
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Virtual environment nahi mila. Pehle environment setup karein."
    exit 1
}

$dashboardListener = Get-NetTCPConnection -State Listen -LocalPort 8501 -ErrorAction SilentlyContinue
if ($dashboardListener) {
    Write-Error "Port 8501 pehle se use ho raha hai. Purane dashboard terminal mein Ctrl+C dabayein, phir ye script dobara chalayein."
    exit 1
}

$apiPort = 8001
$apiUrl = "http://127.0.0.1:$apiPort"
$listener = Get-NetTCPConnection -State Listen -LocalPort $apiPort -ErrorAction SilentlyContinue
if ($listener) {
    try {
        $health = Invoke-RestMethod -Uri "$apiUrl/health" -TimeoutSec 3
        if ($health.status -ne "ok") { throw "unexpected health response" }
        Write-Host "Faceless Video AI API pehle se chal rahi hai: $apiUrl"
    } catch {
        Write-Error "Port $apiPort kisi aur service ke paas hai ya API sehatmand nahi. Us service ko band karein, phir dobara chalayein."
        exit 1
    }
} else {
    Start-Process -FilePath $py -WorkingDirectory $root `
        -ArgumentList "-m","uvicorn","app.api.main:create_app","--factory","--port","$apiPort"
    $ready = $false
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Seconds 1
        try {
            $health = Invoke-RestMethod -Uri "$apiUrl/health" -TimeoutSec 2
            if ($health.status -eq "ok") { $ready = $true; break }
        } catch { }
    }
    if (-not $ready) {
        Write-Error "API port $apiPort par start nahi hui. logs\api.err.log ya API terminal dekhein."
        exit 1
    }
}

$env:API_URL = $apiUrl
Write-Host "Dashboard: http://localhost:8501  | API: $apiUrl  (band karne ke liye Ctrl+C)"
& $py -m streamlit run dashboard\streamlit_app.py --server.port 8501
