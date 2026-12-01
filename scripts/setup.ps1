$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Desktop = Join-Path $Root "desktop"
if (!(Test-Path "$Backend\.venv")) { py -3 -m venv "$Backend\.venv" }
& "$Backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
& "$Backend\.venv\Scripts\python.exe" -m pip install -r "$Backend\requirements.txt"
Push-Location $Desktop
try { npm install } finally { Pop-Location }
if (!(Test-Path "$Backend\.env")) { Copy-Item "$Backend\.env.example" "$Backend\.env" }
Write-Host "NOVA 3.0 setup complete. Load Granite in LM Studio, then run .\scripts\start.ps1" -ForegroundColor Green
