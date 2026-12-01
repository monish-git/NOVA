$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root "backend\.venv\Scripts\python.exe"
$Backend = Join-Path $Root "backend"
$Desktop = Join-Path $Root "desktop"
if (!(Test-Path $Python)) { Write-Host "Run .\scripts\setup.ps1 first." -ForegroundColor Yellow; exit 1 }
try {
  $models = Invoke-RestMethod -Uri "http://127.0.0.1:1234/v1/models" -TimeoutSec 3
  if (!$models.data -or $models.data.Count -eq 0) { throw "No model loaded." }
} catch { Write-Host "Open LM Studio, load IBM Granite, and start its Local Server at 127.0.0.1:1234." -ForegroundColor Yellow; exit 1 }
# Stop only a previous NOVA backend on port 8765 so the updated source is loaded.
try {
  $listener = Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($listener) {
    $oldProcess = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)" -ErrorAction SilentlyContinue
    if ($oldProcess -and $oldProcess.CommandLine -match "uvicorn nova.main:app") {
      Stop-Process -Id $listener.OwningProcess -Force -ErrorAction SilentlyContinue
      Start-Sleep -Seconds 1
    }
  }
} catch {}
$env:PYTHONPATH = $Backend
$logDir = Join-Path $Backend "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
Start-Process -FilePath $Python -ArgumentList "-m uvicorn nova.main:app --host 127.0.0.1 --port 8765" -WorkingDirectory $Backend -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir "server.log") -RedirectStandardError (Join-Path $logDir "server-error.log")
$ready = $false
for ($i=0; $i -lt 20; $i++) {
  Start-Sleep -Milliseconds 500
  try { Invoke-RestMethod -Uri "http://127.0.0.1:8765/api/health" -TimeoutSec 2 | Out-Null; $ready=$true; break } catch {}
}
if (!$ready) { Write-Host "Backend did not start. Check backend\logs\server-error.log" -ForegroundColor Red; exit 1 }
Push-Location $Desktop
try { if (!(Test-Path "node_modules")) { npm install }; npm start } finally { Pop-Location }
