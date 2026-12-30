param([ValidateRange(1024,65535)][int]$Port=8765)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8='1'
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Run setup.ps1 first.' }
& $python -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Missing Python packages. Run setup.ps1.' }
& $python -m backend.doctor --port $Port
exit $LASTEXITCODE
